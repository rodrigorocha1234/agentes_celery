"""Configuração não secreta do armazenamento S3-compatível (RustFS)."""

from __future__ import annotations

from typing import final

from pydantic import BaseModel, ConfigDict, Field


@final
class ConfiguracaoStorage(BaseModel):
    """Parâmetros estruturais do endpoint RustFS (credenciais sempre via ambiente)."""

    model_config = ConfigDict(frozen=True, extra="forbid")

    endpoint_url: str = Field(default="http://127.0.0.1:9010", min_length=8, max_length=512)
    regiao: str = Field(default="us-east-1", min_length=2, max_length=64)
    bucket_documentos: str = Field(default="g1-noticias-docx", min_length=3, max_length=63)
    prefixo_objetos: str = Field(default="documentos", min_length=1, max_length=128)
    usar_path_style: bool = True

