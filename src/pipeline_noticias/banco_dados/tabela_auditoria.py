"""Modelo ORM da trilha de auditoria append-only do sistema."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from sqlalchemy import DateTime, Index, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaAuditoria(BaseOrm):
    """Mapeia `trilha_auditoria` registrando eventos críticos de governança."""

    __tablename__ = "trilha_auditoria"
    __table_args__ = (
        Index("ix_trilha_auditoria_entidade", "entidade_tipo", "entidade_id"),
        Index("ix_trilha_auditoria_correlacao", "correlacao_id"),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    ator: Mapped[str] = mapped_column(String(128), nullable=False)
    acao: Mapped[str] = mapped_column(String(128), nullable=False)
    entidade_tipo: Mapped[str] = mapped_column(String(64), nullable=False)
    entidade_id: Mapped[str] = mapped_column(String(128), nullable=False)
    correlacao_id: Mapped[str] = mapped_column(String(128), nullable=False)
    dados_evento: Mapped[dict[str, str | int | float | bool | None]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    registrado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )

