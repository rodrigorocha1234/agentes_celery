"""Modelo ORM da tabela de notícias descobertas via RSS."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, String, Text, UniqueConstraint, text
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaNoticia(BaseOrm):
    """Mapeia a tabela `noticias` com deduplicação forte por URL canônica e GUID."""

    __tablename__ = "noticias"
    __table_args__ = (
        UniqueConstraint("url_canonica", name="uq_noticias_url_canonica"),
        Index(
            "ix_noticias_guid_rss_unico",
            "guid_rss",
            unique=True,
            postgresql_where=text("guid_rss IS NOT NULL"),
        ),
        Index("ix_noticias_estado_atual", "estado_atual"),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    url_canonica: Mapped[str] = mapped_column(String(2048), nullable=False)
    guid_rss: Mapped[str | None] = mapped_column(String(512), nullable=True)
    titulo: Mapped[str] = mapped_column(String(512), nullable=False)
    resumo_rss: Mapped[str | None] = mapped_column(Text, nullable=True)
    publicada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    estado_atual: Mapped[str] = mapped_column(String(40), nullable=False, default="descoberta")
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

