"""Modelo ORM da tabela de versões imutáveis de conteúdo de notícias."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaVersao(BaseOrm):
    """Mapeia `versoes_noticia` com controle de versão, hash e política de conteúdo."""

    __tablename__ = "versoes_noticia"
    __table_args__ = (
        UniqueConstraint("noticia_id", "hash_conteudo", name="uq_versoes_noticia_hash"),
        UniqueConstraint("noticia_id", "numero_versao", name="uq_versoes_noticia_numero"),
        CheckConstraint("numero_versao >= 1", name="numero_versao_positivo"),
        CheckConstraint("tamanho_caracteres >= 0", name="tamanho_caracteres_nao_negativo"),
        CheckConstraint(
            "(NOT contem_texto_integral) OR (nivel_autorizacao = 'texto_integral_autorizado')",
            name="politica_texto_integral",
        ),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    noticia_id: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("noticias.identificador", ondelete="CASCADE"),
        nullable=False,
    )
    numero_versao: Mapped[int] = mapped_column(Integer, nullable=False)
    hash_conteudo: Mapped[str] = mapped_column(String(64), nullable=False)
    nivel_autorizacao: Mapped[str] = mapped_column(String(40), nullable=False)
    contem_texto_integral: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    titulo_normalizado: Mapped[str] = mapped_column(String(512), nullable=False)
    tamanho_caracteres: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )

