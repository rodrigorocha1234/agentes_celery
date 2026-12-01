"""Modelo ORM da tabela de tentativas de extração HTTP/HTML."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from sqlalchemy import (
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaExtracao(BaseOrm):
    """Mapeia `tentativas_extracao` para rastreabilidade e controle de retries."""

    __tablename__ = "tentativas_extracao"
    __table_args__ = (
        UniqueConstraint("noticia_id", "numero_tentativa", name="uq_extracao_noticia_tentativa"),
        CheckConstraint("numero_tentativa >= 1", name="numero_tentativa_positivo"),
        CheckConstraint("bytes_recebidos >= 0", name="bytes_nao_negativos"),
        CheckConstraint("duracao_ms >= 0", name="duracao_nao_negativa"),
        Index("ix_tentativas_extracao_estado", "estado"),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    noticia_id: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("noticias.identificador", ondelete="CASCADE"),
        nullable=False,
    )
    numero_tentativa: Mapped[int] = mapped_column(Integer, nullable=False)
    estado: Mapped[str] = mapped_column(String(40), nullable=False)
    codigo_http: Mapped[int | None] = mapped_column(Integer, nullable=True)
    tipo_conteudo: Mapped[str | None] = mapped_column(String(128), nullable=True)
    bytes_recebidos: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    duracao_ms: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    mensagem_erro: Mapped[str | None] = mapped_column(Text, nullable=True)
    iniciada_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    finalizada_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

