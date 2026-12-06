from contextlib import contextmanager
import csv
import io
import os
from typing import Any, Iterator, Sequence
from sqlalchemy import Engine, URL, create_engine, inspect, text
from sqlalchemy.orm import Session, sessionmaker

from db_worker.base import BaseModel


class Database:

  def __init__(
      self,
      host: str,
      database: str,
      user: str,
      password: str,
      port: int = 5432,
  ):
    self.user = user
    url = URL.create(
        drivername="postgresql+psycopg2",
        username=user,
        password=password,
        host=host,
        port=port,
        database=database,
    )
    self._engine = create_engine(url, pool_pre_ping=True)
    self._session_factory = sessionmaker(
        bind=self._engine,
        autoflush=False,
        expire_on_commit=False,
    )

  @classmethod
  def from_env(cls) -> "Database":
    return cls(
        host=os.environ["POSTGRES_HOST"],
        port=int(os.getenv("POSTGRES_PORT", 5432)),
        database=os.environ["POSTGRES_DB"],
        user=os.environ["POSTGRES_USER"],
        password=os.environ["POSTGRES_PASSWORD"],
    )

  @property
  def engine(self) -> Engine:
    return self._engine

  def recreate_schema(self, schema_name: str | None = None) -> None:
    schema = schema_name or self.user
    with self._engine.begin() as conn:
      conn.execute(text(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE'))
      conn.execute(text(f'CREATE SCHEMA IF NOT EXISTS "{schema}"'))

  def create_tables(
      self, models: Sequence[type[BaseModel]] | None = None
  ) -> None:
    tables = [m.__table__ for m in models] if models is not None else None
    BaseModel.metadata.create_all(self._engine, tables=tables)

  def drop_tables(
      self, models: Sequence[type[BaseModel]] | None = None
  ) -> None:
    tables = [m.__table__ for m in models] if models is not None else None
    BaseModel.metadata.drop_all(self._engine, tables=tables)

  @contextmanager
  def session(self) -> Iterator[Session]:
    with self._session_factory() as session:
      try:
        yield session
        session.commit()
      except Exception:
        session.rollback()
        raise

  @staticmethod
  def copy_rows(
      session: Session,
      model: type[BaseModel],
      rows: list[dict[str, Any]],
  ) -> None:
    if not rows:
      return

    mapper = inspect(model)
    columns = [
        col.key
        for col in mapper.columns
        if col.autoincrement is not True and col.key != "pk_id"
    ]

    buf = io.StringIO()
    writer = csv.DictWriter(
        buf,
        fieldnames=columns,
        delimiter="\t",
        lineterminator="\n",
        extrasaction="ignore",
    )

    for row in rows:
      writer.writerow({k: (r"\N" if v is None else v) for k, v in row.items()})

    buf.seek(0)

    raw_conn = session.connection().connection
    cols_sql = ", ".join(f'"{c}"' for c in columns)
    sql = (
        f"COPY {model.__tablename__} ({cols_sql}) FROM STDIN WITH (FORMAT CSV,"
        r" DELIMITER E'\t', NULL '\N')"
    )

    with raw_conn.cursor() as cursor:
      cursor.copy_expert(sql, buf)