from typing import Optional
from db_worker.base import BaseModel
from sqlalchemy import BigInteger, Float, String
from sqlalchemy.orm import Mapped, mapped_column


class OsmBuilding(BaseModel):
  """Здания и адресные точки из выгрузки OpenStreetMap (Geofabrik)."""

  __tablename__ = "osm_buildings"

  pk_id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
  osm_id: Mapped[int] = mapped_column(BigInteger, index=True)
  osm_type: Mapped[str] = mapped_column(String(10))  # 'node' или 'area'
  building_type: Mapped[Optional[str]] = mapped_column(
      String(50)
  )  # apartments, house, garage...

  region: Mapped[Optional[str]] = mapped_column(String(150))
  district: Mapped[Optional[str]] = mapped_column(String(150))
  city: Mapped[Optional[str]] = mapped_column(String(150), index=True)
  suburb: Mapped[Optional[str]] = mapped_column(String(150))
  place: Mapped[Optional[str]] = mapped_column(String(150), index=True)
  street: Mapped[Optional[str]] = mapped_column(String(250), index=True)
  housenumber: Mapped[Optional[str]] = mapped_column(String(50), index=True)
  housename: Mapped[Optional[str]] = mapped_column(String(100))
  addr_full: Mapped[Optional[str]] = mapped_column(String(500))
  postcode: Mapped[Optional[str]] = mapped_column(String(20))

  lat: Mapped[float] = mapped_column(Float)
  lon: Mapped[float] = mapped_column(Float)