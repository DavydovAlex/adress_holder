from datetime import date, datetime
from typing import Any, Callable, IO, Iterator
import xml.etree.ElementTree as ET
from sqlalchemy import Boolean, Date, DateTime, Float, Integer, Numeric, inspect

from gar.models.xml_models import GarXmlModel
from gar.exceptions import GarXmlStructureError

class XmlReader:

  def __init__(self, model: type[GarXmlModel], source: IO[bytes]):
    self.model = model
    self.source = source
    self._converters, self._required_cols = self._inspect_model(model)

  @staticmethod
  def _inspect_model(
      model: type[GarXmlModel],
  ) -> tuple[dict[str, Callable[[str], Any]], set[str]]:
    mapper = inspect(model)
    converters: dict[str, Callable[[str], Any]] = {}
    required_cols: set[str] = set()

    for col in mapper.columns:
      if col.autoincrement is True or col.key == "pk_id":
        continue

      col_type = col.type
      if isinstance(col_type, Integer):
        converters[col.key] = int
      elif isinstance(col_type, DateTime):
        converters[col.key] = datetime.fromisoformat
      elif isinstance(col_type, Date):
        converters[col.key] = date.fromisoformat
      elif isinstance(col_type, Boolean):
        converters[col.key] = lambda v: v.lower() in ("1", "true", "t")
      elif isinstance(col_type, (Float, Numeric)):
        converters[col.key] = float
      else:
        converters[col.key] = str

      if not col.nullable and col.default is None:
        required_cols.add(col.key)

    return converters, required_cols

  def _parse_attrib(self, raw_attrib: dict[str, str]) -> dict[str, Any]:
    parsed: dict[str, Any] = {}

    for raw_key, raw_val in raw_attrib.items():
      key = raw_key.lower()

      converter = self._converters.get(key)
      if converter is None:
        raise GarXmlStructureError(
            f"[{self.model.__tablename__}] В XML появилось новое неизвестное"
            f" поле: '{raw_key}'"
        )

      if raw_val == "":
        parsed[key] = None
      else:
        try:
          parsed[key] = converter(raw_val)
        except ValueError as e:
          raise GarXmlStructureError(
              f"[{self.model.__tablename__}] Изменился формат данных в поле"
              f" '{raw_key}' (значение: '{raw_val}'): {e}"
          ) from e

    missing = self._required_cols - parsed.keys()
    if missing:
      raise GarXmlStructureError(
          f"[{self.model.__tablename__}] В XML отсутствуют обязательные поля:"
          f" {sorted(missing)}"
      )

    for col_name in self._converters.keys() - parsed.keys():
      parsed[col_name] = None

    return parsed

  def iter_rows(self) -> Iterator[dict[str, Any]]:
    target_tag = self.model.__xml_tag__
    matched_tags = 0
    seen_tags: set[str] = set()

    for _, elem in ET.iterparse(self.source, events=("end",)):
      if elem.tag == target_tag:
        matched_tags += 1
        yield self._parse_attrib(elem.attrib)
      else:
        if len(seen_tags) < 5:
          seen_tags.add(elem.tag)

      elem.clear()

    if matched_tags == 0 and len(seen_tags) > 1:
      raise GarXmlStructureError(
          f"[{self.model.__tablename__}] Не найден ожидаемый тег"
          f" <{target_tag}>. Встреченные теги: {sorted(seen_tags)}"
      )

  def iter_bunch(self, batch_size: int = 5000) -> Iterator[list[dict[str, Any]]]:
    bunch: list[dict[str, Any]] = []
    for row in self.iter_rows():
      bunch.append(row)
      if len(bunch) >= batch_size:
        yield bunch
        bunch = []
    if bunch:
      yield bunch