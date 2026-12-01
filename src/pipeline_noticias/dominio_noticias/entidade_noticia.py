"""Entidade de domínio representando uma notícia descoberta via RSS."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.enums_dominio import EstadoNoticia
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class EntidadeNoticia:
    """Notícia identificada de forma única por URL canônica e GUID opcional."""

    identificador: UUID
    url_canonica: str
    guid_rss: str | None
    titulo: str
    resumo_rss: str | None
    publicada_em: datetime | None
    estado_atual: EstadoNoticia
    criado_em: datetime
    atualizado_em: datetime

    def __post_init__(self) -> None:
        """Valida invariantes essenciais da notícia."""
        if not self.url_canonica.startswith("https://"):
            raise ErroValidacao("A URL canônica da notícia deve usar HTTPS.")
        if not self.titulo.strip():
            raise ErroValidacao("O título da notícia não pode ser vazio.")

