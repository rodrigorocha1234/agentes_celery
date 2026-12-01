"""Modelo ORM da tabela de documentos DOCX armazenados no RustFS."""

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
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID as UUID_PG
from sqlalchemy.orm import Mapped, mapped_column

from pipeline_noticias.banco_dados.base_orm import BaseOrm


@final
class TabelaDocumento(BaseOrm):
    """Mapeia `documentos_docx` vinculando versão da notícia ao objeto S3 no RustFS."""

    __tablename__ = "documentos_docx"
    __table_args__ = (
        UniqueConstraint("bucket_s3", "chave_objeto", name="uq_documentos_bucket_chave"),
        UniqueConstraint("versao_id", name="uq_documentos_versao_id"),
        CheckConstraint("tamanho_bytes >= 0", name="tamanho_bytes_nao_negativo"),
        CheckConstraint(
            "(estado <> 'armazenado') OR (confirmado_em IS NOT NULL)",
            name="confirmacao_obrigatoria_armazenado",
        ),
        Index("ix_documentos_docx_estado", "estado"),
    )

    identificador: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True), primary_key=True, default=uuid4
    )
    noticia_id: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("noticias.identificador", ondelete="CASCADE"),
        nullable=False,
    )
    versao_id: Mapped[UUID] = mapped_column(
        UUID_PG(as_uuid=True),
        ForeignKey("versoes_noticia.identificador", ondelete="RESTRICT"),
        nullable=False,
    )
    bucket_s3: Mapped[str] = mapped_column(String(63), nullable=False)
    chave_objeto: Mapped[str] = mapped_column(String(512), nullable=False)
    checksum_sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    etag_s3: Mapped[str | None] = mapped_column(String(128), nullable=True)
    tamanho_bytes: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    estado: Mapped[str] = mapped_column(String(40), nullable=False, default="pendente_upload")
    confirmado_em: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    criado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), nullable=False, default=lambda: datetime.now(UTC)
    )
    atualizado_em: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        default=lambda: datetime.now(UTC),
        onupdate=lambda: datetime.now(UTC),
    )

