"""Configuração não secreta de conexão ao PostgreSQL."""

from __future__ import annotations

from typing import final

from pydantic import BaseModel, ConfigDict, Field


@final
class ConfiguracaoBanco(BaseModel):
    """Parâmetros estruturais de conexão PostgreSQL (senhas sempre via ambiente)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    host: str = Field(default="127.0.0.1", min_length=1, max_length=255)
    porta: int = Field(default=5433, ge=1, le=65535)
    nome_banco: str = Field(default="enl_operacional", min_length=1, max_length=128)
    usuario: str = Field(default="enl_postgres", min_length=1, max_length=128)
    tamanho_pool: int = Field(default=5, ge=1, le=50)
    estouro_maximo_pool: int = Field(default=10, ge=0, le=100)
    timeout_conexao_segundos: int = Field(default=10, ge=1, le=120)
    ecoar_sql: bool = False

