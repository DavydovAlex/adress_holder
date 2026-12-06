from contextlib import contextmanager
from pathlib import Path
import re
from typing import IO, Iterator, Sequence
import zipfile

from gar.models.xml_models import GarXmlModel
from gar.exceptions import GarArchiveStructureError

class GarArchive:
    def __init__(
            self,
            archive_path: str | Path,
            region: int | str,
            models: Sequence[type[GarXmlModel]],
    ):
        self.archive_path = Path(archive_path)
        self.region = str(region).zfill(2)
        self.models = models
        self.model_paths: dict[type[GarXmlModel], str] = {}

    def validate_structure(self) -> dict[type[GarXmlModel], str]:
        """Проверяет архив и находит пути к XML-файлам для всех переданных моделей

        без распаковки на диск.
        """
        if not self.archive_path.exists():
            raise FileNotFoundError(
                f"XML-архив не найден по пути: {self.archive_path}"
            )

        for model in self.models:
            if not getattr(model, "__xml_mask__", None) or not getattr(
                    model, "__xml_tag__", None
            ):
                raise ValueError(
                    f"В модели {model.__name__} не заданы __xml_mask__ или __xml_tag__"
                )

        with zipfile.ZipFile(self.archive_path, "r") as zf:
            candidate_files = self._get_candidate_files(zf)

        self.model_paths.clear()
        for model in self.models:
            zip_path = self._find_file(
                candidate_files, model.__xml_mask__, model.__name__
            )
            self.model_paths[model] = zip_path

        return self.model_paths

    @contextmanager
    def open_xml(self,
                 model: type[GarXmlModel]
    ) -> Iterator[IO[bytes]]:
        """Открывает бинарный поток XML-файла для конкретной модели прямо из архива."""
        if not self.model_paths:
            self.validate_structure()

        if model not in self.model_paths:
            raise KeyError(
                f"Модель {model.__name__} не была передана в GarArchive при"
                " инициализации"
            )

        zip_path = self.model_paths[model]
        with zipfile.ZipFile(self.archive_path, "r") as zf:
            with zf.open(zip_path) as stream:
                yield stream

    def _get_candidate_files(
            self,
            zf: zipfile.ZipFile
    ) -> list[tuple[str, str]]:
        """Собирает список (путь_в_архиве, имя_файла) из корня и папки региона."""
        candidates: list[tuple[str, str]] = []
        region_dir = Path(self.region)

        for file_path in zf.namelist():
            p = Path(file_path)
            if not file_path.endswith("/") and (
                    p.parent == Path("") or p.parent == region_dir
            ):
                candidates.append((file_path, p.name))

        return candidates

    def _find_file(
            self,
            filelist: list[tuple[str, str]],
            mask: str,
            model_name: str
    ) -> str:
        matched = [path for path, name in filelist if re.fullmatch(mask, name)]

        if not matched:
            raise GarArchiveStructureError(
                f"[{model_name}] В архиве не найден файл по маске '{mask}' "
                f"(регион {self.region}). Возможно, изменилась структура архива."
            )
        if len(matched) > 1:
            raise GarArchiveStructureError(
                f"[{model_name}] Найдено несколько файлов по маске '{mask}':"
                f" {matched}"
            )
        return matched[0]
