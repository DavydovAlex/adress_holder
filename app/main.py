import logging
import os
import time

from db_worker.database import Database
from gar.archive import GarArchive
from gar.exceptions import GarStructureError
from gar.models import GAR_XML_MODELS
from gar.xml_reader import XmlReader


def setup_logging() -> None:
  logging.basicConfig(
      level=logging.INFO,
      format="%(asctime)s [%(levelname)s] %(message)s",
  )


def load_gar_raw_tables(db: Database, archive_path: str, region: str) -> None:
  """Проверяет структуру архива ГАР и перезаливает все сырые таблицы в БД с нуля."""
  # 1. Проверяем архив до того, как трогать базу данных
  archive = GarArchive(
      archive_path=archive_path,
      region=region,
      models=GAR_XML_MODELS,
  )
  archive.validate_structure()
  logging.info(f"Структура архива ОК. Найдено файлов: {len(archive.model_paths)}")

  # 2. Пересоздаём схему пользователя и таблицы ГАР с нуля
  db.recreate_schema()
  db.create_tables(GAR_XML_MODELS)
  logging.info(f"Схема '{db.user}' и таблицы ГАР готовы")

  # 3. Потоково читаем XML из архива и заливаем в PostgreSQL через COPY
  total_start = time.perf_counter()

  for model in GAR_XML_MODELS:
    start_time = time.perf_counter()
    logging.info(f"Загрузка {model.__tablename__}...")

    with archive.open_xml(model) as xml_stream:
      reader = XmlReader(model=model, source=xml_stream)

      rows_count = 0
      with db.session() as session:
        for bunch in reader.iter_bunch(batch_size=50000):
          db.copy_rows(session, model, bunch)
          rows_count += len(bunch)

    elapsed = time.perf_counter() - start_time
    logging.info(
        f"Готово: {model.__tablename__} — {rows_count} строк за"
        f" {elapsed:.2f} сек."
    )

  total_elapsed = time.perf_counter() - total_start
  logging.info(f"Полная загрузка ГАР завершена за {total_elapsed:.2f} сек.")


def main() -> None:
  setup_logging()
  db = Database.from_env()

  # Этап 1: загрузка сырых таблиц из архива ГАР
  load_gar_raw_tables(
      db=db,
      archive_path=os.environ["GAR_XML_ARCHIVE"],
      region=os.environ["GAR_REGION"],
  )

  # Этап 2: сборка итоговых витрин адресов (добавим следующим шагом)
  # build_address_views(db)


if __name__ == "__main__":
  try:
    main()
  except GarStructureError as e:
    logging.error(f"[ОШИБКА СТРУКТУРЫ ГАР] {e}")
    logging.error(
        "Схема выгрузки не совпадает с моделями в gar/models/xml_models.py."
    )
    raise