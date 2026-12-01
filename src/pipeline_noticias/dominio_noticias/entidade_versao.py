"""Entidade de domínio representando uma versão imutável do conteúdo da notícia."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.enums_dominio import NivelAutorizacao
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class EntidadeVersao:
    """Versão determinística de conteúdo identificada por hash SHA-256."""

    identificador: UUID
    noticia_id: UUID
    numero_versao: int
    hash_conteudo: str
    nivel_autorizacao: NivelAutorizacao
    contem_texto_integral: bool
    titulo_normalizado: str
    tamanho_caracteres: int
    criado_em: datetime

    def __post_init__(self) -> None:
        """Garante conformidade de direitos autorais e hash válido."""
        if self.numero_versao < 1:
            raise ErroValidacao("O número da versão deve ser maior ou igual a 1.")
        if len(self.hash_conteudo) != 64:
            raise ErroValidacao("O hash de conteúdo deve ser um SHA-256 hexadecimal de 64 chars.")
        if (
            self.contem_texto_integral
            and self.nivel_autorizacao != NivelAutorizacao.TEXTO_INTEGRAL_AUTORIZADO
        ):
            raise ErroValidacao(
                "Não é permitido marcar texto integral sem nível TEXTO_INTEGRAL_AUTORIZADO."
            )
        if self.tamanho_caracteres < 0:
            raise ErroValidacao("O tamanho em caracteres não pode ser negativo.")

