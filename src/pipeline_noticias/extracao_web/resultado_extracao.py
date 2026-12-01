"""Modelo imutável do resultado de extração web com provenance e política de conteúdo."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final

from pipeline_noticias.dominio_noticias.enums_dominio import NivelAutorizacao
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class ResultadoExtracao:
    """Metadados, provenance e conteúdo permitido extraídos de uma página HTML."""

    url_requisitada: str
    url_final: str
    codigo_http: int
    tipo_conteudo: str
    bytes_recebidos: int
    duracao_ms: int
    titulo: str
    resumo: str | None
    autor: str | None
    publicada_em: datetime | None
    url_canonica_pagina: str | None
    nivel_autorizacao: NivelAutorizacao
    contem_texto_integral: bool
    texto_permitido: str | None
    hash_conteudo: str
    extraido_em: datetime

    def __post_init__(self) -> None:
        """Impede qualquer armazenamento de texto integral sem autorização explícita."""
        if (
            self.contem_texto_integral
            and self.nivel_autorizacao != NivelAutorizacao.TEXTO_INTEGRAL_AUTORIZADO
        ):
            raise ErroValidacao(
                "Resultado de extração não pode conter texto integral sem autorização."
            )
        if (
            self.nivel_autorizacao == NivelAutorizacao.SOMENTE_METADADOS
            and self.texto_permitido is not None
        ):
            raise ErroValidacao(
                "Em modo SOMENTE_METADADOS, `texto_permitido` deve permanecer None."
            )
        if len(self.hash_conteudo) != 64:
            raise ErroValidacao("O hash de conteúdo deve ser SHA-256 de 64 caracteres.")

