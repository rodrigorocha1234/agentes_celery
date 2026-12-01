"""Ambiente de execução de migrações Alembic sem credenciais hardcoded."""

from __future__ import annotations

import os
from logging.config import fileConfig
from pathlib import Path

from alembic import context
from sqlalchemy import engine_from_config, pool

from pipeline_noticias.banco_dados import BaseOrm
from pipeline_noticias.configuracao_sistema import CarregadorYaml

configuracao_alembic = context.config

if configuracao_alembic.config_file_name is not None:
    fileConfig(configuracao_alembic.config_file_name)

metadados_alvo = BaseOrm.metadata


def _resolver_url_banco() -> str:
    """Resolve URL PostgreSQL por variável dedicada ou YAML + variáveis de ambiente."""
    url_config = configuracao_alembic.get_main_option("sqlalchemy.url")
    if url_config:
        return url_config

    url_ambiente = os.environ.get("ALEMBIC_DATABASE_URL", "").strip()
    if url_ambiente:
        return url_ambiente

    caminho_yaml = Path(os.environ.get("ENL_CONFIG_YAML_PATH", "config/pipeline_noticias.yaml"))
    carregador = CarregadorYaml()
    configuracao = carregador.carregar_arquivo(caminho_yaml)
    return carregador.construir_dsn_postgres(configuracao)


def executar_migracoes_offline() -> None:
    """Executa geração de SQL em modo offline."""
    context.configure(
        url=_resolver_url_banco(),
        target_metadata=metadados_alvo,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        compare_type=True,
    )
    with context.begin_transaction():
        context.run_migrations()


def executar_migracoes_online() -> None:
    """Executa migrações diretamente em conexão PostgreSQL transacional."""
    secao = configuracao_alembic.get_section(configuracao_alembic.config_ini_section) or {}
    secao["sqlalchemy.url"] = _resolver_url_banco()
    conectavel = engine_from_config(
        secao,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with conectavel.connect() as conexao:
        context.configure(
            connection=conexao,
            target_metadata=metadados_alvo,
            compare_type=True,
        )
        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    executar_migracoes_offline()
else:
    executar_migracoes_online()

