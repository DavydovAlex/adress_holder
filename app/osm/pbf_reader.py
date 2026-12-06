import logging
from pathlib import Path
from typing import Any, Iterator

import osmium
from shapely import MultiPolygon, Point, Polygon, STRtree, box
from shapely.prepared import prep


class OsmPbfReader:
  """Двухпроходный читатель адресных объектов из Geofabrik (.osm.pbf).

  1-й проход: извлекает границы региона и полигоны населённых пунктов/районов.
  2-й проход: быстро читает все здания (node + area) и обогащает их городом/районом.
  """

  # Предварительный bbox Новосибирской области для ускорения фильтрации
  NSO_BBOX = (75.0, 53.2, 85.5, 57.2)

  # Типы полигонов населённых пунктов и внутригородских территорий
  CITY_PLACES = {"city", "town", "village", "hamlet", "isolated_dwelling"}
  SUBURB_PLACES = {"suburb", "quarter", "neighbourhood", "allotments"}

  def __init__(
      self,
      pbf_path: str | Path,
      region_name: str = "Новосибирская область",
      bbox: tuple[float, float, float, float] = NSO_BBOX,
  ):
    self.pbf_path = Path(pbf_path)
    self.region_name = region_name
    self.bbox = bbox
    self._bbox_geom = box(*bbox)

    if not self.pbf_path.exists():
      raise FileNotFoundError(f"Файл Geofabrik не найден: {self.pbf_path}")

    self._region_polygon = None
    self._region_prepared = None
    self._place_geoms: list[Polygon | MultiPolygon] = []
    self._place_meta: list[tuple[str, str]] = []
    self._place_tree: STRtree | None = None

  @staticmethod
  def _area_to_shapely(area: osmium.osm.Area) -> MultiPolygon | Polygon | None:
    """Конвертирует osmium.Area в геометрию Shapely (используется только в Проходе 1)."""
    polygons: list[Polygon] = []
    for outer in area.outer_rings():
      outer_coords = [(n.lon, n.lat) for n in outer if n.location.valid()]
      if len(outer_coords) < 4:
        continue

      inner_rings = []
      for inner in area.inner_rings(outer):
        inner_coords = [(n.lon, n.lat) for n in inner if n.location.valid()]
        if len(inner_coords) >= 4:
          inner_rings.append(inner_coords)

      poly = Polygon(outer_coords, inner_rings)
      if not poly.is_valid:
        poly = poly.buffer(0)
      if not poly.is_empty:
        if isinstance(poly, Polygon):
          polygons.append(poly)
        elif isinstance(poly, MultiPolygon):
          polygons.extend(poly.geoms)

    if not polygons:
      return None
    return polygons[0] if len(polygons) == 1 else MultiPolygon(polygons)

  @staticmethod
  def _area_center(area: osmium.osm.Area) -> tuple[float, float] | None:
    """Быстро вычисляет (lon, lat) центра полигона/мультиполигона без создания Shapely-объектов."""
    total_lon = 0.0
    total_lat = 0.0
    count = 0

    for outer in area.outer_rings():
      for n in outer:
        if n.location.valid():
          total_lon += n.lon
          total_lat += n.lat
          count += 1

    if count == 0:
      return None
    return total_lon / count, total_lat / count

  def _build_spatial_index(self) -> None:
    """Проход 1: собирает границу области и полигоны городов, сёл, районов и СНТ."""
    logging.info(
        "OSM Проход 1/2: сбор границ региона и населённых пунктов..."
    )
    target_places = self.CITY_PLACES | self.SUBURB_PLACES

    fp = (
        osmium.FileProcessor(str(self.pbf_path))
        .with_areas()
        .with_filter(osmium.filter.EntityFilter(osmium.osm.AREA))
        .with_filter(osmium.filter.KeyFilter("boundary", "place"))
    )

    for obj in fp:
      tags = obj.tags
      name = tags.get("name")
      if not name:
        continue

      # Ищем границу самого региона (Новосибирская область)
      if (
          tags.get("boundary") == "administrative"
          and tags.get("admin_level") == "4"
          and name == self.region_name
      ):
        geom = self._area_to_shapely(obj)
        if geom is not None:
          self._region_polygon = geom
          self._region_prepared = prep(geom)
          logging.info(f"Найдена точная граница региона: {self.region_name}")
        continue

      # Собираем полигоны городов, посёлков, районов и СНТ
      place_type = tags.get("place")
      if place_type in target_places:
        geom = self._area_to_shapely(obj)
        if geom is not None and geom.intersects(self._bbox_geom):
          self._place_geoms.append(geom)
          self._place_meta.append((place_type, name))

    if self._place_geoms:
      self._place_tree = STRtree(self._place_geoms)

    logging.info(
        f"Пространственный индекс построен: {len(self._place_geoms)} полигонов"
        " населённых пунктов и районов."
    )

  def _resolve_location_names(
      self, pt: Point, tags: osmium.osm.TagList
  ) -> tuple[str | None, str | None, str | None]:
    """Определяет (city, place, suburb) из тегов объекта или по полигонам координат."""
    city = tags.get("addr:city")
    place = tags.get("addr:place")
    suburb = tags.get("addr:suburb")

    if (city or place) and suburb:
      return city, place, suburb

    if self._place_tree is not None:
      candidate_idxs = self._place_tree.query(pt, predicate="within")
      for idx in candidate_idxs:
        p_type, p_name = self._place_meta[idx]
        if p_type in self.CITY_PLACES and not city:
          city = p_name
        elif p_type == "allotments" and not place:
          place = p_name
        elif p_type in self.SUBURB_PLACES and not suburb:
          suburb = p_name

    return city, place, suburb

  def iter_rows(self) -> Iterator[dict[str, Any]]:
    """Проход 2: быстро читает все точки и здания региона с C++-фильтрацией."""
    if self._place_tree is None:
      self._build_spatial_index()

    logging.info("OSM Проход 2/2: чтение зданий и адресных точек...")
    min_lon, min_lat, max_lon, max_lat = self.bbox

    fp = (
        osmium.FileProcessor(str(self.pbf_path))
        .with_areas()
        .with_filter(
            osmium.filter.EntityFilter(osmium.osm.NODE | osmium.osm.AREA)
        )
        .with_filter(
            osmium.filter.KeyFilter(
                "addr:housenumber", "addr:housename", "addr:full"
            )
        )
    )

    for obj in fp:
      if obj.is_node():
        if not obj.location.valid():
          continue
        lon, lat = obj.location.lon, obj.location.lat
        osm_type = "node"
      else:
        center = self._area_center(obj)
        if center is None:
          continue
        lon, lat = center
        osm_type = "area"

      # 1. Мгновенная проверка прямоугольника (отсекает Омск, Красноярск, Алтай без Shapely)
      if not (min_lon <= lon <= max_lon and min_lat <= lat <= max_lat):
        continue

      pt = Point(lon, lat)

      # 2. Точная проверка границы Новосибирской области (отсекает Томск и Барнаул)
      if self._region_prepared is not None and not self._region_prepared.contains(pt):
        continue

      tags = obj.tags
      city, place, suburb = self._resolve_location_names(pt, tags)

      yield {
          "osm_id": obj.id,
          "osm_type": osm_type,
          "building_type": tags.get("building"),
          "name": tags.get("name"),
          "region": tags.get("addr:region") or self.region_name,
          "district": tags.get("addr:district"),
          "city": city,
          "suburb": suburb,
          "place": place,
          "street": tags.get("addr:street"),
          "housenumber": tags.get("addr:housenumber"),
          "housename": tags.get("addr:housename"),
          "unit": tags.get("addr:unit"),
          "addr_full": tags.get("addr:full"),
          "postcode": tags.get("addr:postcode"),
          "lat": round(lat, 7),
          "lon": round(lon, 7),
      }

  def iter_bunch(self, batch_size: int = 50000) -> Iterator[list[dict[str, Any]]]:
    bunch: list[dict[str, Any]] = []
    for row in self.iter_rows():
      bunch.append(row)
      if len(bunch) >= batch_size:
        yield bunch
        bunch = []
    if bunch:
      yield bunch