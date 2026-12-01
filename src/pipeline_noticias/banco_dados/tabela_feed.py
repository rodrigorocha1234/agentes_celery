"""Modelo ORM da tabela de feeds RSS monitorados."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, Integer, String, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaFeed(BaseOrm):
    """Mapeia a tabela `feeds_rss` no PostgreSQL."""

    __tablename__ = "feeds_rss"
    __table_args__ = (
        UniqueConstraint("codigo_feed", name="uq_feeds_rss_codigo_feed"),
        UniqueConstraint("url_rss", name="uq_feeds_rss_url_rss"),
        CheckConstraint("intervalo_segundos >= 30", name="intervalo_minimo"),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    codigo_feed: Mapped[str] = mapped_column(String(64), nullable=False)
    nome_feed: Mapped[str] = mapped_column(String(120), nullable=False)
    url_rss: Mapped[str] = mapped_column(String(2048), nullable=False)
    nivel_autorizacao: Mapped[str] = mapped_column(String(40), nullable=False)
    ativo: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    intervalo_segundos: Mapped[int] = mapped_column(Integer, nullable=False, default=300)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

