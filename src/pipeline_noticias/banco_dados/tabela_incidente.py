"""Modelo ORM da tabela de incidentes operacionais."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaIncidente(BaseOrm):
    """Mapeia `incidentes_operacionais` para diagnóstico e recuperação."""

    __tablename__ = "incidentes_operacionais"
    __table_args__ = (
        CheckConstraint(
            "severidade IN ('baixa', 'media', 'alta', 'critica')",
            name="severidade_permitida",
        ),
        Index("ix_incidentes_estado_severidade", "estado", "severidade"),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    tipo_incidente: Mapped[str] = mapped_column(String(64), nullable=False)
    severidade: Mapped[str] = mapped_column(String(16), nullable=False)
    estado: Mapped[str] = mapped_column(String(40), nullable=False, default="aberto")
    noticia_id: Mapped[UUID | None] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("noticias.identificador", ondelete="SET NULL"),
        nullable=True,
    )
    documento_id: Mapped[UUID | None] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("documentos_docx.identificador", ondelete="SET NULL"),
        nullable=True,
    )
    descricao: Mapped[str] = mapped_column(Text, nullable=False)
    detalhes_json: Mapped[dict[str, str | int | float | bool | None]] = mapped_column(
        JSONB, nullable=False, default=dict
    )
    aberto_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    resolvido_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

