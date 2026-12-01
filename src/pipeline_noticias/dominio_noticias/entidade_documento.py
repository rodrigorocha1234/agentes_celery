"""Entidade de domínio representando um documento DOCX persistido no RustFS."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.enums_dominio import EstadoDocumento
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class EntidadeDocumento:
    """Metadados de integridade e localização de um DOCX no armazenamento S3."""

    identificador: UUID
    noticia_id: UUID
    versao_id: UUID
    bucket_s3: str
    chave_objeto: str
    checksum_sha256: str
    etag_s3: str | None
    tamanho_bytes: int
    estado: EstadoDocumento
    confirmado_em: datetime | None
    criado_em: datetime
    atualizado_em: datetime

    def __post_init__(self) -> None:
        """Valida integridade de chave S3, checksum e confirmação de armazenamento."""
        if not self.bucket_s3.strip() or not self.chave_objeto.strip():
            raise ErroValidacao("Bucket e chave de objeto S3 são obrigatórios.")
        if len(self.checksum_sha256) != 64:
            raise ErroValidacao("Checksum do documento deve ser SHA-256 de 64 caracteres.")
        if self.tamanho_bytes < 0:
            raise ErroValidacao("Tamanho em bytes do documento não pode ser negativo.")
        if self.estado == EstadoDocumento.ARMAZENADO and self.confirmado_em is None:
            raise ErroValidacao(
                "Documento marcado como ARMAZENADO exige data de confirmação no RustFS."
            )

