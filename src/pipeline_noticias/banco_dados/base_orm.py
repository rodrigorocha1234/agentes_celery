"""Base declarativa SQLAlchemy 2.0 com convenção explícita de nomenclatura."""

from __future__ import annotations

from sqlalchemy import MetaData
from sqlalchemy.orm import DeclarativeBase

CONVENCAO_NOMES: dict[str, str] = {
    "ix": "ix_%(column_0_label)s",
    "uq": "uq_%(table_name)s_%(column_0_name)s",
    "ck": "ck_%(table_name)s_%(constraint_name)s",
    "fk": "fk_%(table_name)s_%(column_0_name)s_%(referred_table_name)s",
    "pk": "pk_%(table_name)s",
}


class BaseOrm(DeclarativeBase):
    """Classe base para todos os modelos relacionais PostgreSQL."""

    metadata = MetaData(naming_convention=CONVENCAO_NOMES)

