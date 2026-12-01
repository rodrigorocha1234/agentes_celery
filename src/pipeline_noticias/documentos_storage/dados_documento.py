"""Contrato imutável de entrada para geração de documento DOCX em memória."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.enums_dominio import NivelAutorizacao
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class DadosDocumento:
    """Metadados e conteúdo autorizado usados para gerar um DOCX sem gravação em disco."""

    noticia_id: UUID
    versao_id: UUID
    numero_versao: int
    codigo_feed: str
    nome_fonte: str
    titulo: str
    url_canonica: str
    publicada_em: datetime | None
    extraido_em: datetime
    autor: str | None
    resumo: str | None
    nivel_autorizacao: NivelAutorizacao
    texto_autorizado: str | None
    hash_conteudo: str

    def __post_init__(self) -> None:
        """Garante que texto integral jamais seja incluído sem autorização explícita."""
        if self.numero_versao < 1:
            raise ErroValidacao("Número da versão do documento deve ser >= 1.")
        if not self.titulo.strip() or not self.url_canonica.startswith("https://"):
            raise ErroValidacao("Título e URL canônica HTTPS são obrigatórios para o DOCX.")
        if len(self.hash_conteudo) != 64:
            raise ErroValidacao("Hash de conteúdo do documento deve ser SHA-256 (64 caracteres).")
        if (
            self.nivel_autorizacao != NivelAutorizacao.TEXTO_INTEGRAL_AUTORIZADO
            and self.texto_autorizado is not None
        ):
            raise ErroValidacao(
                "Texto integral não pode ser fornecido ao gerador DOCX sem autorização."
            )

