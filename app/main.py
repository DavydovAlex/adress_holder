import logging
import os
import time

from db_worker.database import Database
from gar.archive import GarArchive
from gar.exceptions import GarStructureError
from gar.models import GAR_XML_MODELS
from gar.view_builder import AddressViewBuilder
from gar.xml_reader import XmlReader
from medical_areas import (
    ExcelTableImporter,
    MedicalDivision,
    MedicalLpu,
    MedicalSite,
    MedicalSiteAddress,
    MedicalSiteMatcher,
)
from osm import OsmBuilding, OsmPbfReader


def setup_logging() -> None:
  logging.basicConfig(
      level=logging.INFO,
      format="%(asctime)s [%(levelname)s] %(message)s",
  )


def load_gar_raw_tables(db: Database, archive_path: str, region: str) -> None:
  """Этап 1: проверка структуры архива ГАР и перезаливка сырых таблиц с нуля."""
  archive = GarArchive(
      archive_path=archive_path,
      region=region,
      models=GAR_XML_MODELS,
  )
  archive.validate_structure()
  logging.info(f"Структура архива ОК. Найдено файлов: {len(archive.model_paths)}")

  db.recreate_schema()
  db.create_tables(GAR_XML_MODELS)
  logging.info(f"Схема '{db.user}' и таблицы ГАР готовы")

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


def load_osm_buildings(db: Database, pbf_path: str) -> None:
  """Этап 2: загрузка адресных объектов и координат из Geofabrik (.osm.pbf)."""
  start_time = time.perf_counter()
  logging.info("Подготовка таблицы osm_buildings...")

  db.drop_tables([OsmBuilding])
  db.create_tables([OsmBuilding])

  reader = OsmPbfReader(pbf_path=pbf_path)
  rows_count = 0

  with db.session() as session:
    for bunch in reader.iter_bunch(batch_size=50000):
      db.copy_rows(session, OsmBuilding, bunch)
      rows_count += len(bunch)

  elapsed = time.perf_counter() - start_time
  logging.info(
      f"Готово: osm_buildings — загружено {rows_count} домов за"
      f" {elapsed:.2f} сек."
  )


def load_and_match_medical_areas(db: Database) -> None:
  """Этап 4: импорт справочников участков из Excel и привязка домов ГАР + OSM."""
  importer = ExcelTableImporter(db)
  importer.load_many({
      MedicalLpu: os.environ["MED_LPU_PATH"],
      MedicalDivision: os.environ["MED_DIVISIONS_PATH"],
      MedicalSite: os.environ["MED_SITES_PATH"],
      MedicalSiteAddress: os.environ["MED_SITE_ADDRESS_PATH"],
  })

  MedicalSiteMatcher(db).match()


def main() -> None:
  pipeline_start = time.perf_counter()
  setup_logging()
  db = Database.from_env()

  # Этап 1: загрузка сырых таблиц ГАР (раскомментировать при обновлении архива ФНС)
  # load_gar_raw_tables(
  #     db=db,
  #     archive_path=os.environ["GAR_XML_ARCHIVE"],
  #     region=os.environ["GAR_REGION"],
  # )

  # Этап 2: загрузка домов из Geofabrik (раскомментировать при обновлении PBF)
  # load_osm_buildings(
  #     db=db,
  #     pbf_path=os.environ["OSM_ARCHIVE"],
  # )

  # Этап 3: сборка витрин address_objects и address_houses (раскомментировать после этапов 1-2)
  # AddressViewBuilder(db).build()

  # Этап 4: импорт участков из Excel и привязка домов ГАР с координатами к участкам
  load_and_match_medical_areas(db)

  total_elapsed = time.perf_counter() - pipeline_start
  logging.info(f"Весь пайплайн завершён за {total_elapsed:.2f} сек.")


if __name__ == "__main__":
  try:
    main()
  except GarStructureError as e:
    logging.error(f"[ОШИБКА СТРУКТУРЫ ГАР] {e}")
    logging.error(
        "Схема выгрузки не совпадает с моделями в gar/models/xml_models.py."
    )
    raise