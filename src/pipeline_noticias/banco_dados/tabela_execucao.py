"""Modelo ORM da tabela de execuções do pipeline."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaExecucao(BaseOrm):
    """Mapeia `execucoes_pipeline` para auditoria de execuções agendadas e manuais."""

    __tablename__ = "execucoes_pipeline"
    __table_args__ = (
        CheckConstraint("itens_processados >= 0", name="itens_processados_nao_negativos"),
        CheckConstraint("itens_falha >= 0", name="itens_falha_nao_negativos"),
        Index("ix_execucoes_pipeline_correlacao", "correlacao_id"),
        Index("ix_execucoes_pipeline_estado", "estado"),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    etapa_pipeline: Mapped[str] = mapped_column(String(64), nullable=False)
    feed_id: Mapped[UUID | None] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("feeds_rss.identificador", ondelete="SET NULL"),
        nullable=True,
    )
    correlacao_id: Mapped[str] = mapped_column(String(128), nullable=False)
    estado: Mapped[str] = mapped_column(String(40), nullable=False, default="iniciada")
    itens_processados: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    itens_falha: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mensagem_resumo: Mapped[str | None] = mapped_column(Text, nullable=True)
    iniciada_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    finalizada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

