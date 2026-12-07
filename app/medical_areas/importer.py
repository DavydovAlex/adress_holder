from datetime import date, datetime
import logging
from pathlib import Path
from typing import Any, Callable, Iterator, Mapping
import openpyxl
from sqlalchemy import Date, DateTime, Float, Integer, Numeric, inspect

from db_worker.base import BaseModel
from db_worker.database import Database


class ExcelTableImporter:
  """Универсальный потоковый импортер Excel-файлов (.xlsx) в таблицы БД через COPY."""

  def __init__(self, db: Database):
    self.db = db

  @staticmethod
  def _safe_int(val: Any) -> int | None:
    try:
      return int(float(str(val).strip()))
    except (ValueError, TypeError):
      return None

  @classmethod
  def _build_converters(
      cls,
      model: type[BaseModel],
  ) -> dict[str, Callable[[Any], Any]]:
    mapper = inspect(model)
    converters: dict[str, Callable[[Any], Any]] = {}

    for col in mapper.columns:
      if col.autoincrement is True or col.key == "pk_id":
        continue
      col_type = col.type
      if isinstance(col_type, Integer):
        converters[col.key] = cls._safe_int
      elif isinstance(col_type, (Float, Numeric)):
        converters[col.key] = lambda v: float(str(v).strip().replace(",", "."))
      elif isinstance(col_type, Date):
        converters[col.key] = lambda v: (
            v.date()
            if isinstance(v, datetime)
            else (
                v
                if isinstance(v, date)
                else date.fromisoformat(str(v).strip()[:10])
            )
        )
      elif isinstance(col_type, DateTime):
        converters[col.key] = lambda v: (
            v
            if isinstance(v, datetime)
            else datetime.fromisoformat(str(v).strip())
        )
      else:
        converters[col.key] = lambda v: str(v).strip()

    return converters

  def _iter_excel_rows(
      self, xlsx_path: Path, model: type[BaseModel]
  ) -> Iterator[dict[str, Any]]:
    converters = self._build_converters(model)
    wb = openpyxl.load_workbook(xlsx_path, read_only=True, data_only=True)
    try:
      ws = wb.active
      rows_iter = ws.iter_rows(values_only=True)
      raw_headers = next(rows_iter, None)
      if not raw_headers:
        return

      headers = [
          str(h).strip().lower() if h is not None else "" for h in raw_headers
      ]

      for raw_row in rows_iter:
        if not any(cell is not None for cell in raw_row):
          continue

        parsed: dict[str, Any] = {col_name: None for col_name in converters}
        for idx, raw_val in enumerate(raw_row):
          if idx >= len(headers):
            break
          col_name = headers[idx]
          converter = converters.get(col_name)
          if converter is None:
            continue

          if raw_val is None:
            parsed[col_name] = None
          else:
            str_val = str(raw_val).strip()
            if str_val == "" or str_val.lower() == "null":
              parsed[col_name] = None
            else:
              parsed[col_name] = converter(raw_val)

        yield parsed
    finally:
      wb.close()

  def load_table(
      self,
      model: type[BaseModel],
      file_path: str | Path,
      recreate: bool = True,
      batch_size: int = 20000,
  ) -> int:
    """Загружает один Excel-файл в указанную модель БД."""
    path = Path(file_path)
    if not path.exists():
      raise FileNotFoundError(
          f"Файл для таблицы {model.__tablename__} не найден: {path}"
      )

    if recreate:
      self.db.drop_tables([model])
      self.db.create_tables([model])

    logging.info(f"Импорт {path.name} -> {model.__tablename__}...")
    rows_count = 0
    bunch: list[dict[str, Any]] = []

    with self.db.session() as session:
      for row in self._iter_excel_rows(path, model):
        bunch.append(row)
        if len(bunch) >= batch_size:
          self.db.copy_rows(session, model, bunch)
          rows_count += len(bunch)
          bunch = []
      if bunch:
        self.db.copy_rows(session, model, bunch)
        rows_count += len(bunch)

    logging.info(f"Готово: {model.__tablename__} — {rows_count} строк.")
    return rows_count

  def load_many(
      self,
      model_files: Mapping[type[BaseModel], str | Path],
      recreate: bool = True,
      batch_size: int = 20000,
  ) -> None:
    """Загружает набор моделей из словаря {Модель: путь_к_файлу}."""
    # Сначала проверяем наличие всех файлов, чтобы не упасть на середине
    for model, file_path in model_files.items():
      if not Path(file_path).exists():
        raise FileNotFoundError(
            f"Файл для таблицы {model.__tablename__} не найден: {file_path}"
        )

    for model, file_path in model_files.items():
      self.load_table(
          model=model,
          file_path=file_path,
          recreate=recreate,
          batch_size=batch_size,
      )