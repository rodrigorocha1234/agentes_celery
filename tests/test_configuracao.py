"""Testes unitários da configuração YAML validada por Pydantic."""

from __future__ import annotations

from pathlib import Path

import pytest

from pipeline_noticias.configuracao_sistema import CarregadorYaml, ConfiguracaoFeed
from pipeline_noticias.dominio_noticias import ErroConfiguracao, NivelAutorizacao


def test_carregar_yaml_oficial_do_repositorio() -> None:
    """Valida que `config/pipeline_noticias.yaml` carrega sem segredos e com defaults seguros."""
    carregador = CarregadorYaml()
    configuracao = carregador.carregar_arquivo(Path("config/pipeline_noticias.yaml"))

    assert len(configuracao.feeds) >= 3
    assert len(configuracao.feeds_ativos) >= 3
    assert configuracao.filas.descoberta_rss == "rss.discovery"
    assert configuracao.filas.recuperacao_incidentes == "news.recovery"
    for feed in configuracao.feeds:
        assert feed.nivel_autorizacao == NivelAutorizacao.SOMENTE_METADADOS


def test_rejeitar_url_feed_nao_https() -> None:
    """Feeds com protocolo HTTP inseguro devem ser recusados na validação."""
    with pytest.raises(ValueError, match="HTTPS"):
        ConfiguracaoFeed(
            codigo_feed="teste_http",
            nome_feed="Feed Inseguro",
            url_rss="http://exemplo.invalido/rss.xml",
        )


def test_rejeitar_feeds_duplicados_no_yaml(tmp_path: Path) -> None:
    """Códigos de feed duplicados devem falhar ao carregar o YAML."""
    arquivo_yaml = tmp_path / "duplicado.yaml"
    arquivo_yaml.write_text(
        "\n".join(
            [
                "feeds:",
                "  - codigo_feed: feed_a",
                "    nome_feed: Feed A",
                "    url_rss: https://exemplo.local/rss/a",
                "  - codigo_feed: feed_a",
                "    nome_feed: Feed A Repetido",
                "    url_rss: https://exemplo.local/rss/b",
            ]
        ),
        encoding="utf-8",
    )
    carregador = CarregadorYaml()
    with pytest.raises(ErroConfiguracao, match="duplicados"):
        carregador.carregar_arquivo(arquivo_yaml)


def test_construir_dsn_exige_senha_no_ambiente() -> None:
    """A montagem da DSN deve falhar se ENL_POSTGRES_PASSWORD não for fornecida."""
    carregador = CarregadorYaml()
    configuracao = carregador.carregar_arquivo(Path("config/pipeline_noticias.yaml"))

    with pytest.raises(ErroConfiguracao, match="ENL_POSTGRES_PASSWORD"):
        carregador.construir_dsn_postgres(configuracao, ambiente={})


def test_construir_dsn_com_override_de_ambiente() -> None:
    """Variáveis de ambiente sobrescrevem parâmetros não secretos e injetam a senha."""
    carregador = CarregadorYaml()
    configuracao = carregador.carregar_arquivo(Path("config/pipeline_noticias.yaml"))
    dsn = carregador.construir_dsn_postgres(
        configuracao,
        ambiente={
            "ENL_POSTGRES_HOST": "enl_postgres",
            "ENL_POSTGRES_PORT": "5432",
            "ENL_POSTGRES_USER": "usuario_teste",
            "ENL_POSTGRES_DB": "banco_teste",
            "ENL_POSTGRES_PASSWORD": "segredo@teste",
        },
    )
    assert dsn == "postgresql+psycopg://usuario_teste:segredo%40teste@enl_postgres:5432/banco_teste"

