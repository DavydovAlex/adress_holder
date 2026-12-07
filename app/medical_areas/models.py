from datetime import date
from typing import Optional
from db_worker.base import BaseModel
from sqlalchemy import BigInteger, Boolean, Date, Float, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column


class MedicalLpu(BaseModel):
  """Медицинские организации (из LPU.xlsx)."""

  __tablename__ = "med_lpu"

  id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
  lpu_code: Mapped[Optional[str]] = mapped_column(String(50), index=True)
  fullname: Mapped[Optional[str]] = mapped_column(Text)
  lpu_name: Mapped[Optional[str]] = mapped_column(String(250))


class MedicalDivision(BaseModel):
  """Подразделения МО (из divisions.xlsx)."""

  __tablename__ = "med_divisions"

  id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
  lpu: Mapped[Optional[int]] = mapped_column(BigInteger, index=True)
  div_code: Mapped[Optional[str]] = mapped_column(String(50))
  div_name: Mapped[Optional[str]] = mapped_column(String(256))
  allow_view: Mapped[Optional[int]] = mapped_column(Integer)
  phones: Mapped[Optional[str]] = mapped_column(String(200))
  address: Mapped[Optional[str]] = mapped_column(Text)
  div_name_nsi: Mapped[Optional[str]] = mapped_column(String(450))
  depart_liquidation_date: Mapped[Optional[date]] = mapped_column(Date)


class MedicalSite(BaseModel):
  """Врачебные/педиатрические участки (из SITES.xlsx)."""

  __tablename__ = "med_sites"

  id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
  lpu: Mapped[Optional[int]] = mapped_column(BigInteger, index=True)
  division: Mapped[Optional[int]] = mapped_column(BigInteger, index=True)
  site_code: Mapped[Optional[str]] = mapped_column(String(100))
  site_name: Mapped[Optional[str]] = mapped_column(String(250))
  register_purpose_code: Mapped[Optional[str]] = mapped_column(
      String(20), index=True
  )
  register_purpose_name: Mapped[Optional[str]] = mapped_column(String(160))
  site_type_code: Mapped[Optional[str]] = mapped_column(String(20))
  site_type_name: Mapped[Optional[str]] = mapped_column(String(150))


class MedicalSiteAddress(BaseModel):
  """Сырые правила прикрепления адресов к участкам (из SITE_ADDRESS.xlsx)."""

  __tablename__ = "med_site_address"

  id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
  site: Mapped[int] = mapped_column(BigInteger, index=True)

  street_full: Mapped[Optional[str]] = mapped_column(Text)
  street_kladr: Mapped[Optional[str]] = mapped_column(String(30), index=True)
  street_fias: Mapped[Optional[str]] = mapped_column(String(36), index=True)

  city_full: Mapped[Optional[str]] = mapped_column(Text)
  city_kladr: Mapped[Optional[str]] = mapped_column(String(30), index=True)
  city_fias: Mapped[Optional[str]] = mapped_column(String(36), index=True)

  house_range_begin: Mapped[Optional[int]] = mapped_column(Integer)
  house_range_end: Mapped[Optional[int]] = mapped_column(Integer)
  house: Mapped[Optional[str]] = mapped_column(String(50))
  houselit: Mapped[Optional[str]] = mapped_column(String(50))
  block: Mapped[Optional[int]] = mapped_column(Integer)
  building: Mapped[Optional[str]] = mapped_column(String(50))

  house_range_begin_lit: Mapped[Optional[str]] = mapped_column(String(50))
  house_range_end_lit: Mapped[Optional[str]] = mapped_column(String(50))
  house_range_begin_block: Mapped[Optional[int]] = mapped_column(Integer)
  house_range_end_block: Mapped[Optional[int]] = mapped_column(Integer)

  house_even: Mapped[Optional[int]] = mapped_column(Integer)
  house_even_name: Mapped[Optional[str]] = mapped_column(String(50))
  house_numbs: Mapped[Optional[str]] = mapped_column(Text)

  # Диагностические поля результата матчинга
  match_status: Mapped[Optional[str]] = mapped_column(String(50), index=True)
  matched_houses_count: Mapped[Optional[int]] = mapped_column(Integer)


class MedicalSiteHouse(BaseModel):
  """Финальная витрина: привязка домов ГАР + координат OSM к участкам, подразделениям и МО."""

  __tablename__ = "med_site_houses"

  pk_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)

  # Связь с участком, подразделением и МО
  site_id: Mapped[int] = mapped_column(BigInteger, index=True)
  site_code: Mapped[Optional[str]] = mapped_column(String(100))
  site_name: Mapped[Optional[str]] = mapped_column(String(250))
  site_type_name: Mapped[Optional[str]] = mapped_column(String(150))
  register_purpose_code: Mapped[Optional[str]] = mapped_column(
      String(20), index=True
  )
  register_purpose_name: Mapped[Optional[str]] = mapped_column(String(160))

  division_id: Mapped[Optional[int]] = mapped_column(BigInteger, index=True)
  div_name: Mapped[Optional[str]] = mapped_column(String(256))
  div_address: Mapped[Optional[str]] = mapped_column(Text)

  lpu_id: Mapped[Optional[int]] = mapped_column(BigInteger, index=True)
  lpu_code: Mapped[Optional[str]] = mapped_column(String(50))
  lpu_name: Mapped[Optional[str]] = mapped_column(String(250))

  # Данные дома из эталонной витрины ГАР + OSM
  house_objectid: Mapped[int] = mapped_column(BigInteger, index=True)
  house_objectguid: Mapped[str] = mapped_column(String(36), index=True)
  kladr_code: Mapped[Optional[str]] = mapped_column(String(25), index=True)
  fullpath: Mapped[str] = mapped_column(Text)
  house_full: Mapped[str] = mapped_column(String(150))
  is_even: Mapped[Optional[bool]] = mapped_column(Boolean, index=True)
  lat: Mapped[Optional[float]] = mapped_column(Float)
  lon: Mapped[Optional[float]] = mapped_column(Float)