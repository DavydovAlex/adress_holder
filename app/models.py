from datetime import date
from sqlalchemy.orm import DeclarativeBase
from sqlalchemy import Column, Integer, String, BigInteger, Date, Boolean, Text
from extract.extractor import ExtractedObject, Directory
from xsdreader.xsd import Xsd
from pathlib import Path
from typing import Optional
from xsdreader.xml import DataRow,DataColumn
from sqlalchemy.orm import Mapped, mapped_column



class Base(DeclarativeBase):
    __abstract__ = True
    pk_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

class Assotiator:
    _extracted_object: ExtractedObject
    _dirname: str

    @classmethod
    def associate_dir(cls, extracted_obj: ExtractedObject, dirname: str):
        cls._dirname = dirname
        cls._extracted_object = extracted_obj

    @classmethod
    def get_directory(cls) -> Directory:
        return cls._extracted_object.get_directory_by_name(cls._dirname)

    @classmethod
    def get_models(cls):
        return Assotiator.__subclasses__()

class Initiator:

    @classmethod
    def initialize(cls, rows: DataRow| list[DataRow]):
        if isinstance(rows, list):
            model_objects = []
            for row in rows:
                model_objects.append(cls(**row.to_dict()))
            return model_objects
        else:
            return [cls(**rows.to_dict())]


class AddressObject(Base, Assotiator, Initiator):
    __tablename__ = 'addr_obj'

    id: Mapped[int] = mapped_column(Integer, index=True)
    objectid: Mapped[int] = mapped_column(BigInteger, index=True)
    objectguid: Mapped[str] = mapped_column(String(36))
    changeid: Mapped[int] = mapped_column(BigInteger)
    name: Mapped[str] = mapped_column(String(250))
    typename: Mapped[str] = mapped_column(String(50))
    level: Mapped[str] = mapped_column(String(10))  # в XSD maxLength="10"
    opertypeid: Mapped[int] = mapped_column(Integer)
    previd: Mapped[Optional[int]] = mapped_column(BigInteger)
    nextid: Mapped[Optional[int]] = mapped_column(BigInteger)
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactual: Mapped[int] = mapped_column(Integer)
    isactive: Mapped[int] = mapped_column(Integer)

class AddressTypes(Base, Assotiator, Initiator):
    __tablename__ = 'addr_obj_types'

    id: Mapped[int] = mapped_column(Integer, index=True)
    level: Mapped[int] = mapped_column(Integer)
    shortname: Mapped[str] = mapped_column(String(50))
    name: Mapped[str] = mapped_column(String(250))
    desc: Mapped[Optional[str]] = mapped_column(String(250))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactive: Mapped[bool] = mapped_column(Boolean)


class AddressParams(Base, Assotiator, Initiator):
    __tablename__ = 'addr_obj_params'

    id: Mapped[int] = mapped_column(BigInteger, index=True)
    objectid: Mapped[int] = mapped_column(BigInteger, index=True)
    changeid: Mapped[Optional[int]] = mapped_column(BigInteger)
    changeidend: Mapped[int] = mapped_column(BigInteger)
    typeid: Mapped[int] = mapped_column(Integer)
    value: Mapped[str] = mapped_column(String(8000))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)

class AdmHierarchy(Base, Assotiator, Initiator):
    __tablename__ = 'adm_hierarchy'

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


class ObjectLevels(Base, Assotiator, Initiator):
    __tablename__ = 'object_levels'

    level: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(250))
    shortname: Mapped[Optional[str]] = mapped_column(String(50))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactive: Mapped[bool] = mapped_column(Boolean)

class ParamTypes(Base, Assotiator, Initiator):
    __tablename__ = 'param_types'

    id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(50))
    code: Mapped[str] = mapped_column(String(50))
    desc: Mapped[Optional[str]] = mapped_column(String(120))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactive: Mapped[bool] = mapped_column(Boolean)

class Houses(Base, Assotiator, Initiator):
    __tablename__ = "as_houses"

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
    is_even: Mapped[Optional[bool]] = mapped_column(Boolean, index=True)
    opertypeid: Mapped[int] = mapped_column(Integer)
    previd: Mapped[Optional[int]] = mapped_column(BigInteger)
    nextid: Mapped[Optional[int]] = mapped_column(BigInteger)
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)

    isactual: Mapped[int] = mapped_column(Integer)
    isactive: Mapped[int] = mapped_column(Integer)

class HouseType(Base, Assotiator, Initiator):
    __tablename__ = "as_house_types"

    id: Mapped[int] = mapped_column(Integer, index=True)
    name: Mapped[str] = mapped_column(String(50))
    shortname: Mapped[Optional[str]] = mapped_column(String(50))
    desc: Mapped[Optional[str]] = mapped_column(String(250))
    updatedate: Mapped[date] = mapped_column(Date)
    startdate: Mapped[date] = mapped_column(Date)
    enddate: Mapped[date] = mapped_column(Date)
    isactive: Mapped[bool] = mapped_column(Boolean)


class Address(Base):
    __tablename__ = 'address'

    id = Column(type_=BigInteger, primary_key=True)
    objectid = Column(type_=BigInteger)
    objectguid = Column(type_=String(36))
    kladr = Column(type_=String(100))
    name = Column(type_=String(250))
    typename = Column(type_=String(50))
    level = Column(type_=String(50))
    path = Column(type_=String)

