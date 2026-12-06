from typing import Optional
from db_worker.base import BaseModel
from sqlalchemy import BigInteger, Boolean, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column


class AddressObjectView(BaseModel):
  """Витрина актуальных адресных элементов ГАР (регион -> город -> улица)."""

  __tablename__ = "address_objects"

  objectid: Mapped[int] = mapped_column(BigInteger, primary_key=True)
  objectguid: Mapped[str] = mapped_column(String(36), index=True)
  kladr_code: Mapped[Optional[str]] = mapped_column(String(25), index=True)

  level: Mapped[int] = mapped_column(Integer, index=True)
  typename: Mapped[str] = mapped_column(String(50))
  name: Mapped[str] = mapped_column(String(250))
  fullpath: Mapped[str] = mapped_column(Text)

  # Вспомогательные нормализованные поля для точного матчинга с OSM
  city_norm: Mapped[Optional[str]] = mapped_column(String(150), index=True)
  place_norm: Mapped[Optional[str]] = mapped_column(String(150), index=True)
  street_norm: Mapped[Optional[str]] = mapped_column(String(250), index=True)


class AddressHouseView(BaseModel):
  """Финальная витрина домов ГАР с ФИАС, КЛАДР, полным адресом, чётностью и координатами OSM."""

  __tablename__ = "address_houses"

  objectid: Mapped[int] = mapped_column(BigInteger, primary_key=True)
  objectguid: Mapped[str] = mapped_column(String(36), index=True)
  parent_objectid: Mapped[int] = mapped_column(BigInteger, index=True)
  kladr_code: Mapped[Optional[str]] = mapped_column(String(25), index=True)

  fullpath: Mapped[str] = mapped_column(Text)
  house_full: Mapped[str] = mapped_column(String(150))
  housenum: Mapped[Optional[str]] = mapped_column(String(50))
  addnum1: Mapped[Optional[str]] = mapped_column(String(50))
  addnum2: Mapped[Optional[str]] = mapped_column(String(50))

  # Чётность дома: True - чётный, False - нечётный, None - не определено (например, 'б/н')
  is_even: Mapped[Optional[bool]] = mapped_column(Boolean, index=True)

  # Координаты из выгрузки Geofabrik (OSM)
  lat: Mapped[Optional[float]] = mapped_column(Float)
  lon: Mapped[Optional[float]] = mapped_column(Float)
  osm_id: Mapped[Optional[int]] = mapped_column(BigInteger)