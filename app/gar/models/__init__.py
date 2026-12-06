from .xml_models import (
    AddrObjParams,
    AddrObjTypes,
    AddressObject,
    AdmHierarchy,
    GarXmlModel,
    House,
    HouseTypes,
    ObjectLevel,
    ParamType,
)

GAR_XML_MODELS: tuple[type[GarXmlModel], ...] = (
    # Справочники
    AddrObjTypes,
    ObjectLevel,
    ParamType,
    HouseTypes,
    # Региональные данные
    AddressObject,
    AdmHierarchy,
    AddrObjParams,
    House,
)

__all__ = [
    "GarXmlModel",
    "GAR_XML_MODELS",
    "AddrObjParams",
    "AddrObjTypes",
    "AddressObject",
    "AdmHierarchy",
    "House",
    "HouseTypes",
    "ObjectLevel",
    "ParamType",
]