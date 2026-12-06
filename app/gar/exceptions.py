class GarError(Exception):
  """Базовое исключение пакета ГАР."""


class GarStructureError(GarError):
  """Выбрасывается при изменении структуры архива или XML-файлов ГАР."""


class GarArchiveStructureError(GarStructureError):
  """Изменилась структура папок или имён файлов в ZIP-архиве ГАР."""


class GarXmlStructureError(GarStructureError):
  """Изменились теги, атрибуты или типы данных внутри XML-файла ГАР."""