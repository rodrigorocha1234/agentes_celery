"""Modelo ORM da tabela de decisões de agentes e aprovações humanas."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from sqlalchemy import Boolean, CheckConstraint, DateTime, ForeignKey, Index, String, Text
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaDecisao(BaseOrm):
    """Mapeia `decisoes_agentes` garantindo rastreabilidade de aprovação humana."""

    __tablename__ = "decisoes_agentes"
    __table_args__ = (
        CheckConstraint(
            "(estado <> 'aprovada') OR (aprovador_humano IS NOT NULL)",
            name="aprovador_obrigatorio",
        ),
        Index("ix_decisoes_agentes_estado", "estado"),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    incidente_id: Mapped[UUID | None] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("incidentes_operacionais.identificador", ondelete="SET NULL"),
        nullable=True,
    )
    agente_origem: Mapped[str] = mapped_column(String(64), nullable=False)
    acao_proposta: Mapped[str] = mapped_column(String(128), nullable=False)
    exige_aprovacao_humana: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    estado: Mapped[str] = mapped_column(String(40), nullable=False, default="proposta")
    justificativa: Mapped[str] = mapped_column(Text, nullable=False)
    aprovador_humano: Mapped[str | None] = mapped_column(String(128), nullable=True)
    decidida_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )

