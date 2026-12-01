"""Configuração tipada de um feed RSS individual."""

from __future__ import annotations

from typing import final

from pydantic import BaseModel, ConfigDict, Field, field_validator

from pipeline_noticias.dominio_noticias.enums_dominio import NivelAutorizacao


@final
class ConfiguracaoFeed(BaseModel):
    """Parâmetros de agendamento, identificação e autorização de um feed RSS."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    codigo_feed: str = Field(min_length=2, max_length=64)
    nome_feed: str = Field(min_length=2, max_length=120)
    url_rss: str = Field(min_length=10, max_length=2048)
    ativo: bool = True
    intervalo_segundos: int = Field(default=300, ge=30, le=86400)
    nivel_autorizacao: NivelAutorizacao = NivelAutorizacao.SOMENTE_METADADOS
    hostnames_permitidos: tuple[str, ...] = Field(default=("g1.globo.com",))

    @field_validator("url_rss")
    @classmethod
    def validar_esquema_url(cls, valor: str) -> str:
        """Exige protocolo HTTPS para feeds configurados."""
        url_limpa = valor.strip()
        if not url_limpa.startswith("https://"):
            raise ValueError("A URL do feed RSS deve utilizar HTTPS.")
        return url_limpa

    @field_validator("hostnames_permitidos")
    @classmethod
    def validar_hostnames(cls, valor: tuple[str, ...]) -> tuple[str, ...]:
        """Garante ao menos um hostname válido em minúsculas."""
        if not valor:
            raise ValueError("Deve haver ao menos um hostname na allowlist.")
        normalizados = tuple(item.strip().lower() for item in valor if item.strip())
        if not normalizados:
            raise ValueError("Hostnames permitidos não podem ser vazios.")
        return normalizados

