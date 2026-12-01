"""Configurações centralizadas do Enterprise News Lakehouse (ENL)."""

from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import Mapping
from urllib.parse import quote


def load_dotenv_file(path: str | Path = ".env") -> dict[str, str]:
    """Lê pares CHAVE=VALOR de um arquivo .env simples sem sobrescrever o ambiente."""
    env_path = Path(path)
    loaded: dict[str, str] = {}
    if not env_path.is_file():
        return loaded

    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key:
            loaded[key] = value
    return loaded


@dataclass(frozen=True)
class Settings:
    """Configurações dos serviços de fundação do Enterprise News Lakehouse."""

    tz: str = "America/Sao_Paulo"

    rabbitmq_host: str = "127.0.0.1"
    rabbitmq_port: int = 5673
    rabbitmq_mgmt_port: int = 15673
    rabbitmq_user: str = "enl_usuario"
    rabbitmq_password: str = "enl_senha_dev"
    rabbitmq_vhost: str = "enl_vhost"

    postgres_host: str = "127.0.0.1"
    postgres_port: int = 5433
    postgres_user: str = "enl_postgres"
    postgres_password: str = "enl_postgres_dev"
    postgres_db: str = "enl_operacional"

    storage_host: str = "127.0.0.1"
    storage_port: int = 9010
    storage_console_port: int = 9011
    storage_region: str = "us-east-1"
    storage_access_key: str = "enl_storage_admin"
    storage_secret_key: str = "enl_storage_secret"
    storage_use_ssl: bool = False

    @classmethod
    def from_env(
        cls,
        environ: Mapping[str, str] | None = None,
        dotenv_path: str | Path | None = ".env",
    ) -> "Settings":
        """Constrói Settings combinando arquivo .env (opcional) e variáveis de ambiente."""
        merged: dict[str, str] = {}
        if dotenv_path is not None:
            merged.update(load_dotenv_file(dotenv_path))
        merged.update(os.environ if environ is None else environ)

        return cls(
            tz=merged.get("TZ", "America/Sao_Paulo"),
            rabbitmq_host=merged.get("ENL_RABBITMQ_HOST", "127.0.0.1"),
            rabbitmq_port=int(merged.get("ENL_RABBITMQ_PORT", "5673")),
            rabbitmq_mgmt_port=int(merged.get("ENL_RABBITMQ_MGMT_PORT", "15673")),
            rabbitmq_user=merged.get("ENL_RABBITMQ_USER", "enl_usuario"),
            rabbitmq_password=merged.get("ENL_RABBITMQ_PASSWORD", "enl_senha_dev"),
            rabbitmq_vhost=merged.get("ENL_RABBITMQ_VHOST", "enl_vhost"),
            postgres_host=merged.get("ENL_POSTGRES_HOST", "127.0.0.1"),
            postgres_port=int(merged.get("ENL_POSTGRES_PORT", "5433")),
            postgres_user=merged.get("ENL_POSTGRES_USER", "enl_postgres"),
            postgres_password=merged.get("ENL_POSTGRES_PASSWORD", "enl_postgres_dev"),
            postgres_db=merged.get("ENL_POSTGRES_DB", "enl_operacional"),
            storage_host=merged.get("ENL_STORAGE_HOST", "127.0.0.1"),
            storage_port=int(merged.get("ENL_STORAGE_PORT", "9010")),
            storage_console_port=int(merged.get("ENL_STORAGE_CONSOLE_PORT", "9011")),
            storage_region=merged.get("ENL_STORAGE_REGION", "us-east-1"),
            storage_access_key=merged.get("ENL_STORAGE_ACCESS_KEY", "enl_storage_admin"),
            storage_secret_key=merged.get("ENL_STORAGE_SECRET_KEY", "enl_storage_secret"),
            storage_use_ssl=merged.get("ENL_STORAGE_USE_SSL", "false").lower() == "true",
        )

    @property
    def rabbitmq_amqp_url(self) -> str:
        user = quote(self.rabbitmq_user, safe="")
        password = quote(self.rabbitmq_password, safe="")
        vhost = quote(self.rabbitmq_vhost, safe="")
        return f"amqp://{user}:{password}@{self.rabbitmq_host}:{self.rabbitmq_port}/{vhost}"

    @property
    def rabbitmq_management_url(self) -> str:
        return f"http://{self.rabbitmq_host}:{self.rabbitmq_mgmt_port}"

    @property
    def postgres_dsn(self) -> str:
        user = quote(self.postgres_user, safe="")
        password = quote(self.postgres_password, safe="")
        return (
            f"postgresql://{user}:{password}"
            f"@{self.postgres_host}:{self.postgres_port}/{self.postgres_db}"
        )

    @property
    def storage_endpoint_url(self) -> str:
        scheme = "https" if self.storage_use_ssl else "http"
        return f"{scheme}://{self.storage_host}:{self.storage_port}"

