"""Configuração dos nomes das filas Celery/RabbitMQ."""

from __future__ import annotations

from typing import final

from pydantic import BaseModel, ConfigDict, Field


@final
class ConfiguracaoFilas(BaseModel):
    """Define nomes configuráveis para cada fila determinística do pipeline."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    descoberta_rss: str = Field(default="rss.discovery", min_length=3, max_length=128)
    extracao_noticias: str = Field(default="news.scraping", min_length=3, max_length=128)
    validacao_noticias: str = Field(default="news.validation", min_length=3, max_length=128)
    geracao_documentos: str = Field(default="news.documents", min_length=3, max_length=128)
    armazenamento_objetos: str = Field(default="news.storage", min_length=3, max_length=128)
    recuperacao_incidentes: str = Field(default="news.recovery", min_length=3, max_length=128)

