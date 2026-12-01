"""Modelo ORM da tabela associativa entre feeds RSS e notícias."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from sqlalchemy import DateTime, ForeignKey, Index, UniqueConstraint
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaVinculo(BaseOrm):
    """Mapeia o relacionamento N:N `vinculos_feed_noticia` prevenindo duplicidade."""

    __tablename__ = "vinculos_feed_noticia"
    __table_args__ = (
        UniqueConstraint("feed_id", "noticia_id", name="uq_vinculos_feed_noticia_par"),
        Index("ix_vinculos_noticia_id", "noticia_id"),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    feed_id: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("feeds_rss.identificador", ondelete="RESTRICT"),
        nullable=False,
    )
    noticia_id: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("noticias.identificador", ondelete="CASCADE"),
        nullable=False,
    )
    descoberta_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )

