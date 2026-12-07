import logging
import time
from sqlalchemy import text

from db_worker.database import Database
from medical_areas.models import MedicalSiteHouse


class MedicalSiteMatcher:
  """Привязывает правила участков (med_site_address) к домам ГАР + OSM (address_houses)."""

  def __init__(self, db: Database):
    self.db = db

  def match(self) -> None:
    start_time = time.perf_counter()
    logging.info("Начинаем привязку домов ГАР к врачебным участкам...")

    self.db.drop_tables([MedicalSiteHouse])
    self.db.create_tables([MedicalSiteHouse])

    with self.db.engine.begin() as conn:
      self._prepare_gar_houses(conn)
      self._classify_rules(conn)
      self._match_and_insert_houses(conn)
      self._update_audit_statuses(conn)

    elapsed = time.perf_counter() - start_time
    logging.info(f"Привязка домов к участкам завершена за {elapsed:.2f} сек.")

  @staticmethod
  def _prepare_gar_houses(conn) -> None:
      """Готовит временную таблицу домов ГАР с индексами и статистикой для планировщика."""
      conn.execute(text("""
              CREATE TEMP TABLE _tmp_gar_houses ON COMMIT DROP AS
              SELECT
                  ah.objectid AS house_objectid,
                  ah.objectguid AS house_objectguid,
                  ah.parent_objectid,
                  ao.objectguid AS parent_fias_guid,
                  ah.kladr_code,
                  ah.fullpath,
                  ah.house_full,
                  ah.is_even,
                  ah.lat,
                  ah.lon,
                  substring(coalesce(ah.housenum, '') from '^[0-9]+')::int AS h_num,
                  lower(coalesce(substring(coalesce(ah.housenum, '') from '^[0-9]+([а-яa-z]+)'), '')) AS h_lit,
                  substring(coalesce(ah.addnum1, '') from '^[0-9]+')::int AS h_block_num,
                  _norm_house(concat_ws('', ah.housenum, ah.addnum1, ah.addnum2)) AS h_key_concat,
                  _norm_house(concat_ws('/', NULLIF(ah.housenum, ''), NULLIF(ah.addnum1, ''))) AS h_key_slash
              FROM address_houses ah
              JOIN address_objects ao ON ao.objectid = ah.parent_objectid;

              CREATE INDEX idx_tmp_gh_guid ON _tmp_gar_houses (parent_fias_guid);
              CREATE INDEX idx_tmp_gh_exact ON _tmp_gar_houses (parent_fias_guid, h_key_concat);
              CREATE INDEX idx_tmp_gh_slash ON _tmp_gar_houses (parent_fias_guid, h_key_slash);
              CREATE INDEX idx_tmp_gh_num ON _tmp_gar_houses (parent_fias_guid, h_num);

              ANALYZE _tmp_gar_houses;
          """))

  @staticmethod
  def _classify_rules(conn) -> None:
      """Классифицирует правила и заранее вычисляет ключи поиска."""
      conn.execute(text("""
              CREATE TEMP TABLE _tmp_classified_rules ON COMMIT DROP AS
              SELECT
                  r.id AS rule_id,
                  r.site AS site_id,
                  COALESCE(
                      NULLIF(lower(btrim(r.street_fias)), ''),
                      NULLIF(lower(btrim(r.city_fias)), '')
                  ) AS target_fias_guid,
                  _norm_house(concat_ws('', r.house, r.houselit, r.block, r.building)) AS single_key_concat,
                  _norm_house(concat_ws('/', NULLIF(r.house, ''), NULLIF(r.block::text, ''))) AS single_key_slash,
                  r.house_numbs,
                  r.house_range_begin,
                  r.house_range_end,
                  lower(btrim(coalesce(r.house_range_begin_lit, ''))) AS begin_lit,
                  lower(btrim(coalesce(r.house_range_end_lit, ''))) AS end_lit,
                  r.house_range_begin_block AS begin_block,
                  r.house_range_end_block AS end_block,
                  r.house_even,
                  CASE
                      WHEN r.house IS NOT NULL THEN 'SINGLE'
                      WHEN r.house_numbs IS NOT NULL THEN 'LIST'
                      WHEN r.house_range_begin IS NOT NULL OR r.house_range_end IS NOT NULL THEN 'RANGE'
                      ELSE 'WHOLE_STREET'
                  END AS rule_type
              FROM med_site_address r;

              CREATE INDEX idx_tmp_cr_type_guid ON _tmp_classified_rules (rule_type, target_fias_guid);
              CREATE INDEX idx_tmp_cr_single ON _tmp_classified_rules (target_fias_guid, single_key_concat) WHERE rule_type = 'SINGLE';

              ANALYZE _tmp_classified_rules;
          """))

  @staticmethod
  def _match_and_insert_houses(conn) -> None:
      """Разворачивает правила через B-tree индексы и заполняет витрину med_site_houses."""
      # Разворачиваем списки домов во временную индексированную таблицу
      conn.execute(text("""
              CREATE TEMP TABLE _tmp_exploded_list ON COMMIT DROP AS
              SELECT
                  cr.rule_id,
                  cr.site_id,
                  cr.target_fias_guid,
                  cr.house_even,
                  _norm_house(item) AS item_norm
              FROM _tmp_classified_rules cr
              CROSS JOIN LATERAL unnest(regexp_split_to_array(cr.house_numbs, '[,;]+')) AS item
              WHERE cr.rule_type = 'LIST'
                AND cr.site_id IS NOT NULL
                AND cr.target_fias_guid IS NOT NULL
                AND _norm_house(item) IS NOT NULL;

              CREATE INDEX idx_tmp_el_lookup ON _tmp_exploded_list (target_fias_guid, item_norm);
              ANALYZE _tmp_exploded_list;
          """))

      conn.execute(text("""
              CREATE TEMP TABLE _tmp_matched_pairs ON COMMIT DROP AS
              -- 1а. Одиночный дом (по склейке)
              SELECT cr.rule_id, cr.site_id, gh.house_objectid
              FROM _tmp_classified_rules cr
              JOIN _tmp_gar_houses gh
                ON gh.parent_fias_guid = cr.target_fias_guid
               AND gh.h_key_concat = cr.single_key_concat
              WHERE cr.rule_type = 'SINGLE' AND cr.site_id IS NOT NULL

              UNION

              -- 1б. Одиночный дом (через дробь)
              SELECT cr.rule_id, cr.site_id, gh.house_objectid
              FROM _tmp_classified_rules cr
              JOIN _tmp_gar_houses gh
                ON gh.parent_fias_guid = cr.target_fias_guid
               AND gh.h_key_slash = cr.single_key_slash
              WHERE cr.rule_type = 'SINGLE'
                AND cr.site_id IS NOT NULL
                AND cr.single_key_slash <> cr.single_key_concat

              UNION

              -- 2а. Список домов (по склейке)
              SELECT el.rule_id, el.site_id, gh.house_objectid
              FROM _tmp_exploded_list el
              JOIN _tmp_gar_houses gh
                ON gh.parent_fias_guid = el.target_fias_guid
               AND gh.h_key_concat = el.item_norm
              WHERE el.house_even IS NULL
                 OR el.house_even = 2
                 OR (el.house_even = 1 AND gh.is_even IS TRUE)
                 OR (el.house_even = 0 AND gh.is_even IS FALSE)

              UNION

              -- 2б. Список домов (через дробь)
              SELECT el.rule_id, el.site_id, gh.house_objectid
              FROM _tmp_exploded_list el
              JOIN _tmp_gar_houses gh
                ON gh.parent_fias_guid = el.target_fias_guid
               AND gh.h_key_slash = el.item_norm
              WHERE (el.house_even IS NULL
                     OR el.house_even = 2
                     OR (el.house_even = 1 AND gh.is_even IS TRUE)
                     OR (el.house_even = 0 AND gh.is_even IS FALSE))

              UNION

              -- 3. Диапазон домов
              SELECT cr.rule_id, cr.site_id, gh.house_objectid
              FROM _tmp_classified_rules cr
              JOIN _tmp_gar_houses gh
                ON gh.parent_fias_guid = cr.target_fias_guid
               AND gh.h_num IS NOT NULL
              WHERE cr.rule_type = 'RANGE'
                AND cr.site_id IS NOT NULL
                AND (cr.house_range_begin IS NULL OR cr.house_range_end IS NULL OR cr.house_range_begin <= cr.house_range_end)
                AND (
                    cr.house_range_begin IS NULL
                    OR gh.h_num > cr.house_range_begin
                    OR (
                        gh.h_num = cr.house_range_begin
                        AND gh.h_lit >= cr.begin_lit
                        AND (cr.begin_block IS NULL OR coalesce(gh.h_block_num, 0) >= cr.begin_block)
                    )
                )
                AND (
                    cr.house_range_end IS NULL
                    OR gh.h_num < cr.house_range_end
                    OR (
                        gh.h_num = cr.house_range_end
                        AND (cr.end_lit = '' OR gh.h_lit <= cr.end_lit)
                        AND (cr.end_block IS NULL OR coalesce(gh.h_block_num, 0) <= cr.end_block)
                    )
                )
                AND (
                    cr.house_even IS NULL
                    OR cr.house_even = 2
                    OR (cr.house_even = 1 AND gh.is_even IS TRUE)
                    OR (cr.house_even = 0 AND gh.is_even IS FALSE)
                )

              UNION

              -- 4. Вся улица целиком
              SELECT cr.rule_id, cr.site_id, gh.house_objectid
              FROM _tmp_classified_rules cr
              JOIN _tmp_gar_houses gh
                ON gh.parent_fias_guid = cr.target_fias_guid
              WHERE cr.rule_type = 'WHOLE_STREET'
                AND cr.site_id IS NOT NULL
                AND (
                    cr.house_even IS NULL
                    OR cr.house_even = 2
                    OR (cr.house_even = 1 AND gh.is_even IS TRUE)
                    OR (cr.house_even = 0 AND gh.is_even IS FALSE)
                );

              CREATE INDEX idx_tmp_mp_rule ON _tmp_matched_pairs (rule_id);
              ANALYZE _tmp_matched_pairs;
          """))

      conn.execute(text("""
              INSERT INTO med_site_houses (
                  site_id, site_code, site_name, site_type_name,
                  register_purpose_code, register_purpose_name,
                  division_id, div_name, div_address,
                  lpu_id, lpu_code, lpu_name,
                  house_objectid, house_objectguid, kladr_code,
                  fullpath, house_full, is_even, lat, lon
              )
              SELECT DISTINCT ON (mp.site_id, mp.house_objectid)
                  mp.site_id,
                  s.site_code,
                  s.site_name,
                  s.site_type_name,
                  s.register_purpose_code,
                  s.register_purpose_name,
                  d.id AS division_id,
                  d.div_name,
                  d.address AS div_address,
                  l.id AS lpu_id,
                  l.lpu_code,
                  l.lpu_name,
                  gh.house_objectid,
                  gh.house_objectguid,
                  gh.kladr_code,
                  gh.fullpath,
                  gh.house_full,
                  gh.is_even,
                  gh.lat,
                  gh.lon
              FROM _tmp_matched_pairs mp
              JOIN _tmp_gar_houses gh ON gh.house_objectid = mp.house_objectid
              LEFT JOIN med_sites s ON s.id = mp.site_id
              LEFT JOIN med_divisions d ON d.id = s.division
              LEFT JOIN med_lpu l ON l.id = COALESCE(s.lpu, d.lpu);
          """))

  @staticmethod
  def _update_audit_statuses(conn) -> None:
      """Проставляет статусы разбора и количество найденных домов в med_site_address."""
      conn.execute(text("""
              WITH rule_counts AS (
                  SELECT rule_id, count(*) AS cnt
                  FROM _tmp_matched_pairs
                  GROUP BY rule_id
              ),
              valid_fias AS (
                  SELECT DISTINCT objectguid FROM address_objects
              )
              UPDATE med_site_address r
              SET
                  matched_houses_count = COALESCE(rc.cnt, 0),
                  match_status = CASE
                      WHEN r.site IS NULL THEN 'MISSING_SITE_ID'
                      WHEN COALESCE(rc.cnt, 0) > 0 THEN 'OK'
                      WHEN cr.rule_type = 'RANGE'
                           AND cr.house_range_begin IS NOT NULL
                           AND cr.house_range_end IS NOT NULL
                           AND cr.house_range_begin > cr.house_range_end THEN 'INVALID_RANGE'
                      WHEN cr.target_fias_guid IS NULL
                           OR vf.objectguid IS NULL THEN 'STREET_NOT_FOUND_IN_FIAS'
                      ELSE 'NO_HOUSES_MATCHED'
                  END
              FROM _tmp_classified_rules cr
              LEFT JOIN rule_counts rc ON rc.rule_id = cr.rule_id
              LEFT JOIN valid_fias vf ON vf.objectguid = cr.target_fias_guid
              WHERE r.id = cr.rule_id;
          """))

      summary = conn.execute(text("""
              SELECT match_status, count(*) AS rules_cnt, COALESCE(sum(matched_houses_count), 0) AS houses_cnt
              FROM med_site_address
              GROUP BY match_status
              ORDER BY rules_cnt DESC
          """)).all()

      for row in summary:
          logging.info(
              f"Статус правил '{row.match_status}': {row.rules_cnt} правил ->"
              f" {row.houses_cnt} домов"
          )
