"""Configuração raiz do pipeline validada por Pydantic."""

from __future__ import annotations

from typing import final

from pydantic import BaseModel, ConfigDict, Field, model_validator

from pipeline_noticias.configuracao_sistema.configuracao_banco import ConfiguracaoBanco
from pipeline_noticias.configuracao_sistema.configuracao_feed import ConfiguracaoFeed
from pipeline_noticias.configuracao_sistema.configuracao_filas import ConfiguracaoFilas
from pipeline_noticias.configuracao_sistema.configuracao_storage import ConfiguracaoStorage


@final
class ConfiguracaoPipeline(BaseModel):
    """Agregador imutável de toda a configuração não secreta do sistema."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    ambiente: str = Field(default="desenvolvimento", min_length=2, max_length=64)
    fuso_horario: str = Field(default="America/Sao_Paulo", min_length=3, max_length=64)
    banco: ConfiguracaoBanco = Field(default_factory=ConfiguracaoBanco)
    storage: ConfiguracaoStorage = Field(default_factory=ConfiguracaoStorage)
    filas: ConfiguracaoFilas = Field(default_factory=ConfiguracaoFilas)
    feeds: tuple[ConfiguracaoFeed, ...] = Field(min_length=1)

    @model_validator(mode="after")
    def validar_codigos_feeds_unicos(self) -> ConfiguracaoPipeline:
        """Impede duplicidade de código ou URL de feed no YAML."""
        codigos = [feed.codigo_feed for feed in self.feeds]
        if len(codigos) != len(set(codigos)):
            raise ValueError("Existem códigos de feed duplicados na configuração YAML.")
        urls = [feed.url_rss for feed in self.feeds]
        if len(urls) != len(set(urls)):
            raise ValueError("Existem URLs RSS duplicadas na configuração YAML.")
        return self

    @property
    def feeds_ativos(self) -> tuple[ConfiguracaoFeed, ...]:
        """Retorna apenas os feeds habilitados para coleta."""
        return tuple(feed for feed in self.feeds if feed.ativo)

