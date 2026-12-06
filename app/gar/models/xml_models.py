from datetime import date
from typing import Optional, ClassVar
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy import String, BigInteger, Integer, Date, Boolean, Text

from db_worker.base import BaseModel


class GarXmlModel(BaseModel):
    __abstract__ = True
    __xml_mask__: ClassVar[str]
    __xml_tag__: ClassVar[str]

    pk_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)


class AddressObject(GarXmlModel):
    __tablename__ = 'as_addr_obj'
    __xml_mask__ = r'^AS_ADDR_OBJ_\d.+\.XML$'
    __xml_tag__ = 'OBJECT'


    id: Mapped[int] = mapped_column(Integer, index=True)
    objectid: Mapped[int] = mapped_column(BigInteger, index=True)
    objectguid: Mapped[str] = mapped_column(String(36))
    changeid: Mapped[int] = mapped_column(BigInteger)
    name: Mapped[str] = mapped_column(String(250))
    typename: Mapped[str] = mapped_column(String(50))
    level: Mapped[str] = mapped_column(String(10))
    opertypeid: Mapped[int] = mapped_column(Integer)
    previd: Mapped[Optional[int]] = mapped_column(BigInteger)
    nextid: Mapped[Optional[int]] = mapped_column(BigInteger)
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactual: Mapped[int] = mapped_column(Integer)
    isactive: Mapped[int] = mapped_column(Integer)


class AddrObjParams(GarXmlModel):
    __tablename__ = "as_addr_obj_params"
    __xml_mask__ = r'^AS_ADDR_OBJ_PARAMS_\d.+\.XML$'
    __xml_tag__ = 'PARAM'

    id: Mapped[int] = mapped_column(BigInteger, index=True)
    objectid: Mapped[int] = mapped_column(BigInteger, index=True)
    changeid: Mapped[Optional[int]] = mapped_column(BigInteger)
    changeidend: Mapped[int] = mapped_column(BigInteger)
    typeid: Mapped[int] = mapped_column(Integer)
    value: Mapped[str] = mapped_column(String(8000))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)


class AddrObjTypes(GarXmlModel):
    __tablename__ = "as_addr_obj_types"
    __xml_mask__ = r'^AS_ADDR_OBJ_TYPES_\d.+\.XML$'
    __xml_tag__ = 'ADDRESSOBJECTTYPE'

    id: Mapped[int] = mapped_column(Integer, index=True)
    level: Mapped[int] = mapped_column(Integer)
    shortname: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(250))
    desc: Mapped[Optional[str]] = mapped_column(String(250))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactive: Mapped[bool] = mapped_column(Boolean)


class AdmHierarchy(GarXmlModel):
    __tablename__ = "as_adm_hierarchy"
    __xml_mask__ = r'^AS_ADM_HIERARCHY_\d.+\.XML$'
    __xml_tag__ = 'ITEM'

    id: Mapped[int] = mapped_column(BigInteger, index=True)
    objectid: Mapped[int] = mapped_column(BigInteger, index=True)
    parentobjid: Mapped[Optional[int]] = mapped_column(BigInteger, index=True)
    changeid: Mapped[int] = mapped_column(BigInteger)
    regioncode: Mapped[Optional[str]] = mapped_column(String(4))
    areacode: Mapped[Optional[str]] = mapped_column(String(4))
    citycode: Mapped[Optional[str]] = mapped_column(String(4))
    placecode: Mapped[Optional[str]] = mapped_column(String(4))
    plancode: Mapped[Optional[str]] = mapped_column(String(4))
    streetcode: Mapped[Optional[str]] = mapped_column(String(4))
    previd: Mapped[Optional[int]] = mapped_column(BigInteger)
    nextid: Mapped[Optional[int]] = mapped_column(BigInteger)
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactive: Mapped[int] = mapped_column(Integer)
    path: Mapped[str] = mapped_column(Text)



class House(GarXmlModel):
    __tablename__ = "as_houses"
    __xml_mask__ = r'^AS_HOUSES_\d.+\.XML$'
    __xml_tag__ = 'HOUSE'

    id: Mapped[int] = mapped_column(BigInteger, index=True)
    objectid: Mapped[int] = mapped_column(BigInteger, index=True)
    objectguid: Mapped[str] = mapped_column(String(36), index=True)
    changeid: Mapped[int] = mapped_column(BigInteger)
    housenum: Mapped[Optional[str]] = mapped_column(String(50))
    addnum1: Mapped[Optional[str]] = mapped_column(String(50))
    addnum2: Mapped[Optional[str]] = mapped_column(String(50))
    housetype: Mapped[Optional[int]] = mapped_column(Integer)
    addtype1: Mapped[Optional[int]] = mapped_column(Integer)
    addtype2: Mapped[Optional[int]] = mapped_column(Integer)
    opertypeid: Mapped[int] = mapped_column(Integer)
    previd: Mapped[Optional[int]] = mapped_column(BigInteger)
    nextid: Mapped[Optional[int]] = mapped_column(BigInteger)
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactual: Mapped[int] = mapped_column(Integer)
    isactive: Mapped[int] = mapped_column(Integer)


class HouseTypes(GarXmlModel):
    __tablename__ = "as_house_types"
    __xml_mask__ = r'^AS_HOUSE_TYPES_\d.+\.XML$'
    __xml_tag__ = 'HOUSETYPE'

    id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(50))
    shortname: Mapped[Optional[str]] = mapped_column(String(50))
    desc: Mapped[Optional[str]] = mapped_column(String(250))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactive: Mapped[bool] = mapped_column(Boolean)


class ObjectLevel(GarXmlModel):

    __tablename__ = "as_object_levels"
    __xml_mask__ = r'^AS_OBJECT_LEVELS_\d.+\.XML$'
    __xml_tag__ = 'OBJECTLEVEL'

    level: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(250))
    shortname: Mapped[Optional[str]] = mapped_column(String(50))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactive: Mapped[bool] = mapped_column(Boolean)


class ParamType(GarXmlModel):
    __tablename__ = "as_param_types"
    __xml_mask__ = r'^AS_PARAM_TYPES_\d.+\.XML$'
    __xml_tag__ = 'PARAMTYPE'

    id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(50))
    code: Mapped[str] = mapped_column(String(50))
    desc: Mapped[Optional[str]] = mapped_column(String(120))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactive: Mapped[bool] = mapped_column(Boolean)