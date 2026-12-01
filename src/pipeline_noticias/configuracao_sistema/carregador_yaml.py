"""Carregador seguro de configuração YAML e montagem de DSN via variáveis de ambiente."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import final
from urllib.parse import quote_plus

import yaml
from pydantic import ValidationError

from pipeline_noticias.configuracao_sistema.configuracao_pipeline import ConfiguracaoPipeline
from pipeline_noticias.dominio_noticias.erros_dominio import ErroConfiguracao


@final
class CarregadorYaml:
    """Lê arquivos YAML não secretos e combina com segredos obtidos exclusivamente do ambiente."""

    def carregar_arquivo(self, caminho_arquivo: Path) -> ConfiguracaoPipeline:
        """Carrega e valida a configuração YAML do pipeline."""
        if not caminho_arquivo.is_file():
            raise ErroConfiguracao(f"Arquivo de configuração não encontrado: {caminho_arquivo}")

        try:
            conteudo_texto = caminho_arquivo.read_text(encoding="utf-8")
            dados_brutos: object = yaml.safe_load(conteudo_texto)
        except (OSError, yaml.YAMLError) as erro:
            raise ErroConfiguracao(
                f"Falha ao ler ou interpretar YAML em {caminho_arquivo}."
            ) from erro

        if not isinstance(dados_brutos, dict):
            raise ErroConfiguracao("O arquivo YAML raiz deve conter um mapeamento chave-valor.")

        try:
            return ConfiguracaoPipeline.model_validate(dados_brutos)
        except ValidationError as erro:
            raise ErroConfiguracao(f"Configuração YAML inválida: {erro}") from erro

    def construir_dsn_postgres(
        self,
        configuracao: ConfiguracaoPipeline,
        ambiente: Mapping[str, str] | None = None,
    ) -> str:
        """Monta a URL SQLAlchemy/psycopg combinando YAML não secreto e senha do ambiente."""
        variaveis = os.environ if ambiente is None else ambiente
        host = variaveis.get("ENL_POSTGRES_HOST", configuracao.banco.host).strip()
        porta_str = variaveis.get("ENL_POSTGRES_PORT", str(configuracao.banco.porta)).strip()
        banco = variaveis.get("ENL_POSTGRES_DB", configuracao.banco.nome_banco).strip()
        usuario = variaveis.get("ENL_POSTGRES_USER", configuracao.banco.usuario).strip()
        senha = variaveis.get("ENL_POSTGRES_PASSWORD", "").strip()

        if not senha:
            raise ErroConfiguracao(
                "A variável de ambiente ENL_POSTGRES_PASSWORD é obrigatória e não pode ser vazia."
            )

        try:
            porta = int(porta_str)
        except ValueError as erro:
            raise ErroConfiguracao(f"Porta PostgreSQL inválida: {porta_str!r}") from erro

        if not (1 <= porta <= 65535):
            raise ErroConfiguracao(f"Porta PostgreSQL fora do intervalo válido: {porta}")

        usuario_codificado = quote_plus(usuario)
        senha_codificada = quote_plus(senha)
        return (
            f"postgresql+psycopg://{usuario_codificado}:{senha_codificada}"
            f"@{host}:{porta}/{banco}"
        )

