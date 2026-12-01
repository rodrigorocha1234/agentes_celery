"""Entidade de domínio representando um feed RSS monitorado."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.enums_dominio import NivelAutorizacao
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class EntidadeFeed:
    """Representa um feed RSS cadastrado e sua política de autorização."""

    identificador: UUID
    codigo_feed: str
    nome_feed: str
    url_rss: str
    nivel_autorizacao: NivelAutorizacao
    ativo: bool
    intervalo_segundos: int
    criado_em: datetime
    atualizado_em: datetime

    def __post_init__(self) -> None:
        """Valida invariantes essenciais do feed."""
        if not self.codigo_feed.strip():
            raise ErroValidacao("O código do feed não pode ser vazio.")
        if not self.url_rss.startswith("https://"):
            raise ErroValidacao("A URL do feed deve usar HTTPS.")
        if self.intervalo_segundos < 30:
            raise ErroValidacao("O intervalo de coleta deve ser de no mínimo 30 segundos.")

