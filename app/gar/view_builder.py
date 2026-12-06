import logging
import time
from sqlalchemy import text

from db_worker.database import Database
from gar.models.views import AddressHouseView, AddressObjectView


class AddressViewBuilder:
  """Собирает итоговые витрины адресов ГАР и привязывает координаты домов из OSM."""

  VIEW_MODELS = (AddressObjectView, AddressHouseView)

  def __init__(self, db: Database):
    self.db = db

  def build(self) -> None:
    total_start = time.perf_counter()
    logging.info("Начинаем сборку итоговых адресных витрин...")

    self.db.drop_tables(self.VIEW_MODELS)
    self.db.create_tables(self.VIEW_MODELS)

    with self.db.engine.begin() as conn:
      self._create_helper_functions(conn)
      self._build_address_objects(conn)
      self._build_address_houses(conn)

    total_elapsed = time.perf_counter() - total_start
    logging.info(
        f"Сборка адресных витрин завершена за {total_elapsed:.2f} сек."
    )

  @staticmethod
  def _create_helper_functions(conn) -> None:
      """Создаёт SQL-функции нормализации названий улиц и номеров домов."""
      conn.execute(text("""
             CREATE OR REPLACE FUNCTION _norm_street(raw_text text)
             RETURNS text
             LANGUAGE sql
             IMMUTABLE
             AS $$
                 SELECT NULLIF(
                     btrim(
                         regexp_replace(
                             regexp_replace(
                                 replace(lower(coalesce(raw_text, '')), 'ё', 'е'),
                                 '\\m(улица|ул|проспект|пр-кт|просп|переулок|пер|шоссе|ш|бульвар|б-р|площадь|пл|проезд|пр-д|тупик|туп|набережная|наб|микрорайон|мкр|квартал|кв-л|территория|тер|снт|днт|нтсн|поселок|пос|п|село|с|деревня|д|город|г|р-н|район)\\M\\.?',
                                 '',
                                 'g'
                             ),
                             '[^a-zа-я0-9-]+',
                             ' ',
                             'g'
                         )
                     ),
                     ''
                 );
             $$;
         """))

      conn.execute(text("""
             CREATE OR REPLACE FUNCTION _norm_house(raw_text text)
             RETURNS text
             LANGUAGE sql
             IMMUTABLE
             AS $$
                 SELECT NULLIF(
                     regexp_replace(
                         regexp_replace(
                             replace(lower(coalesce(raw_text, '')), 'ё', 'е'),
                             '\\m(дом|д|корпус|корп|к|строение|стр|с|литера|лит)\\M\\.?',
                             '',
                             'g'
                         ),
                         '[^a-zа-я0-9/]+',
                         '',
                         'g'
                     ),
                     ''
                 );
             $$;
         """))

  @staticmethod
  def _build_address_objects(conn) -> None:
      step_start = time.perf_counter()
      logging.info("Шаг 1/2: сборка справочника улиц и НП (address_objects)...")

      conn.execute(text("""
             INSERT INTO address_objects (
                 objectid, objectguid, kladr_code, level, typename, name,
                 fullpath, city_norm, place_norm, street_norm
             )
             WITH kladr_param AS (
                 SELECT id FROM as_param_types WHERE code = 'CODE' LIMIT 1
             ),
             active_kladr AS (
                 SELECT DISTINCT ON (p.objectid)
                     p.objectid,
                     p.value AS kladr_code
                 FROM as_addr_obj_params p
                 JOIN kladr_param kp ON kp.id = p.typeid
                 WHERE p.enddate >= CURRENT_DATE
                 ORDER BY p.objectid, p.updatedate DESC, p.id DESC
             ),
             active_ao AS (
                 SELECT DISTINCT ON (objectid)
                     objectid,
                     objectguid,
                     name,
                     typename,
                     level::int AS level
                 FROM as_addr_obj
                 WHERE isactual = 1 AND isactive = 1
                 ORDER BY objectid, updatedate DESC, id DESC
             ),
             active_hierarchy AS (
                 SELECT DISTINCT ON (objectid)
                     objectid,
                     path
                 FROM as_adm_hierarchy
                 WHERE isactive = 1
                 ORDER BY objectid, updatedate DESC, id DESC
             ),
             exploded_paths AS (
                 SELECT
                     ah.objectid,
                     p.elem_id::bigint AS parent_id,
                     p.ord
                 FROM active_hierarchy ah
                 CROSS JOIN LATERAL unnest(string_to_array(ah.path, '.')) WITH ORDINALITY AS p(elem_id, ord)
             )
             SELECT
                 ao.objectid,
                 ao.objectguid,
                 ak.kladr_code,
                 ao.level,
                 ao.typename,
                 ao.name,
                 string_agg(p_ao.typename || ' ' || p_ao.name, ', ' ORDER BY ep.ord) AS fullpath,
                 _norm_street(
                     COALESCE(
                         MAX(p_ao.name) FILTER (WHERE p_ao.level = 6),
                         MAX(p_ao.name) FILTER (WHERE p_ao.level = 5)
                     )
                 ) AS city_norm,
                 _norm_street(MAX(p_ao.name) FILTER (WHERE p_ao.level = 7)) AS place_norm,
                 _norm_street(MAX(p_ao.name) FILTER (WHERE p_ao.level = 8)) AS street_norm
             FROM active_ao ao
             JOIN exploded_paths ep ON ep.objectid = ao.objectid
             JOIN active_ao p_ao ON p_ao.objectid = ep.parent_id
             LEFT JOIN active_kladr ak ON ak.objectid = ao.objectid
             GROUP BY ao.objectid, ao.objectguid, ak.kladr_code, ao.level, ao.typename, ao.name;
         """))

      count = conn.execute(
          text("SELECT count(*) FROM address_objects")
      ).scalar_one()
      elapsed = time.perf_counter() - step_start
      logging.info(f"address_objects готов: {count} записей за {elapsed:.2f} сек.")

  @staticmethod
  def _build_address_houses(conn) -> None:
      step_start = time.perf_counter()
      logging.info(
          "Шаг 2/2: сборка домов и привязка координат OSM (address_houses)..."
      )

      conn.execute(text("""
              CREATE TEMP TABLE _tmp_osm_norm ON COMMIT DROP AS
              SELECT DISTINCT ON (city_key, street_key, house_key)
                  osm_id,
                  lat,
                  lon,
                  _norm_street(COALESCE(city, place)) AS city_key,
                  _norm_street(COALESCE(street, place, suburb)) AS street_key,
                  _norm_house(housenumber) AS house_key
              FROM osm_buildings
              WHERE housenumber IS NOT NULL
                AND (street IS NOT NULL OR place IS NOT NULL OR suburb IS NOT NULL)
              ORDER BY city_key, street_key, house_key, (osm_type = 'area') DESC, osm_id DESC;

              CREATE INDEX idx_tmp_osm_lookup ON _tmp_osm_norm (city_key, street_key, house_key);
          """))

      conn.execute(text("""
              INSERT INTO address_houses (
                  objectid, objectguid, parent_objectid, kladr_code,
                  fullpath, house_full, housenum, addnum1, addnum2,
                  is_even, lat, lon, osm_id
              )
              WITH kladr_param AS (
                  SELECT id FROM as_param_types WHERE code = 'CODE' LIMIT 1
              ),
              house_kladr AS (
                  SELECT DISTINCT ON (p.objectid)
                      p.objectid,
                      p.value AS kladr_code
                  FROM as_addr_obj_params p
                  JOIN kladr_param kp ON kp.id = p.typeid
                  WHERE p.enddate >= CURRENT_DATE
                  ORDER BY p.objectid, p.updatedate DESC, p.id DESC
              ),
              active_houses AS (
                  SELECT DISTINCT ON (h.objectid)
                      h.objectid,
                      h.objectguid,
                      h.housenum,
                      h.addnum1,
                      h.addnum2,
                      ht.shortname AS house_type_name,
                      CASE h.addtype1
                          WHEN 1 THEN 'корп.'
                          WHEN 2 THEN 'стр.'
                          WHEN 3 THEN 'соор.'
                          WHEN 4 THEN 'лит.'
                          ELSE NULL
                      END AS add_type1_name,
                      CASE h.addtype2
                          WHEN 1 THEN 'корп.'
                          WHEN 2 THEN 'стр.'
                          WHEN 3 THEN 'соор.'
                          WHEN 4 THEN 'лит.'
                          ELSE NULL
                      END AS add_type2_name
                  FROM as_houses h
                  LEFT JOIN as_house_types ht ON ht.id = h.housetype
                  WHERE h.isactual = 1 AND h.isactive = 1
                  ORDER BY h.objectid, h.updatedate DESC, h.id DESC
              ),
              house_parent AS (
                  SELECT DISTINCT ON (objectid)
                      objectid,
                      parentobjid
                  FROM as_adm_hierarchy
                  WHERE isactive = 1 AND parentobjid IS NOT NULL
                  ORDER BY objectid, updatedate DESC, id DESC
              ),
              prepared_houses AS (
                  SELECT
                      h.objectid,
                      h.objectguid,
                      hp.parentobjid AS parent_objectid,
                      COALESCE(hk.kladr_code, ao.kladr_code) AS kladr_code,
                      ao.fullpath AS parent_fullpath,
                      ao.city_norm,
                      COALESCE(ao.street_norm, ao.place_norm) AS street_or_place_norm,
                      h.housenum,
                      h.addnum1,
                      h.addnum2,
                      concat_ws(', ',
                          NULLIF(btrim(concat_ws(' ', COALESCE(h.house_type_name, 'д.'), h.housenum)), ''),
                          NULLIF(btrim(concat_ws(' ', h.add_type1_name, h.addnum1)), ''),
                          NULLIF(btrim(concat_ws(' ', h.add_type2_name, h.addnum2)), '')
                      ) AS house_full,
                      CASE
                          WHEN substring(coalesce(h.housenum, '') from '^[0-9]+') IS NOT NULL
                          THEN (substring(h.housenum from '^[0-9]+')::bigint % 2 = 0)
                          ELSE NULL
                      END AS is_even,
                      _norm_house(concat_ws('', h.housenum, h.addnum1, h.addnum2)) AS house_key_concat,
                      _norm_house(concat_ws('/', NULLIF(h.housenum, ''), NULLIF(h.addnum1, ''))) AS house_key_slash
                  FROM active_houses h
                  JOIN house_parent hp ON hp.objectid = h.objectid
                  JOIN address_objects ao ON ao.objectid = hp.parentobjid
                  LEFT JOIN house_kladr hk ON hk.objectid = h.objectid
              )
              SELECT
                  ph.objectid,
                  ph.objectguid,
                  ph.parent_objectid,
                  ph.kladr_code,
                  ph.parent_fullpath || ', ' || ph.house_full AS fullpath,
                  ph.house_full,
                  ph.housenum,
                  ph.addnum1,
                  ph.addnum2,
                  ph.is_even,
                  COALESCE(osm1.lat, osm2.lat) AS lat,
                  COALESCE(osm1.lon, osm2.lon) AS lon,
                  COALESCE(osm1.osm_id, osm2.osm_id) AS osm_id
              FROM prepared_houses ph
              LEFT JOIN _tmp_osm_norm osm1
                  ON osm1.city_key = ph.city_norm
                 AND osm1.street_key = ph.street_or_place_norm
                 AND osm1.house_key = ph.house_key_concat
              LEFT JOIN _tmp_osm_norm osm2
                  ON osm1.osm_id IS NULL
                 AND ph.house_key_slash <> ph.house_key_concat
                 AND osm2.city_key = ph.city_norm
                 AND osm2.street_key = ph.street_or_place_norm
                 AND osm2.house_key = ph.house_key_slash;
          """))

      stats = conn.execute(text("""
              SELECT
                  count(*) AS total,
                  count(lat) AS matched
              FROM address_houses
          """)).one()

      pct = (stats.matched / stats.total * 100) if stats.total else 0.0
      elapsed = time.perf_counter() - step_start
      logging.info(
          f"address_houses готов: всего {stats.total} актуальных домов, "
          f"с координатами OSM: {stats.matched} ({pct:.1f}%) за {elapsed:.2f}"
          " сек."
      )