"""Modelo imutável de um item extraído de um feed RSS ou Atom."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final

from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class ItemRss:
    """Metadados normalizados de um item de feed (sem texto integral da página)."""

    url_canonica: str
    guid_rss: str | None
    titulo: str
    resumo_rss: str | None
    publicada_em: datetime | None

    def __post_init__(self) -> None:
        """Valida presença de URL HTTPS e título não vazio."""
        if not self.url_canonica.startswith("https://"):
            raise ErroValidacao("A URL canônica do item RSS deve usar HTTPS.")
        if not self.titulo.strip():
            raise ErroValidacao("O título do item RSS não pode ser vazio.")

