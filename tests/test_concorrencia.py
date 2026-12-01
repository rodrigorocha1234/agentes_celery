"""Testes de integração PostgreSQL, migração Alembic reversível e colisão concorrente."""

from __future__ import annotations

import os
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime
from pathlib import Path
from threading import Barrier
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import create_engine, text

from pipeline_noticias.banco_dados import (
    GerenciadorSessao,
    RepositorioGovernanca,
    RepositorioNoticias,
)
from pipeline_noticias.configuracao_sistema import ConfiguracaoBanco
from pipeline_noticias.dominio_noticias import (
    EstadoDecisao,
    EstadoDocumento,
    EstadoExecucao,
    EstadoExtracao,
    NivelAutorizacao,
)


def _carregar_variaveis_env_local() -> dict[str, str]:
    """Lê variáveis do ambiente e, se ausentes, chaves de `.env` local apenas em memória."""
    variaveis: dict[str, str] = {}
    caminho_env = Path(".env")
    if caminho_env.is_file():
        for linha in caminho_env.read_text(encoding="utf-8").splitlines():
            linha_limpa = linha.strip()
            if not linha_limpa or linha_limpa.startswith("#") or "=" not in linha_limpa:
                continue
            chave, valor = linha_limpa.split("=", 1)
            variaveis[chave.strip()] = valor.strip().strip('"').strip("'")
    variaveis.update(os.environ)
    return variaveis


def _obter_dsn_integracao() -> str | None:
    """Monta DSN de teste para `enl_postgres` caso o serviço esteja acessível."""
    variaveis = _carregar_variaveis_env_local()
    host = variaveis.get("ENL_POSTGRES_HOST", "127.0.0.1")
    porta = variaveis.get("ENL_POSTGRES_PORT", "5433")
    usuario = variaveis.get("ENL_POSTGRES_USER", "enl_postgres")
    senha = variaveis.get("ENL_POSTGRES_PASSWORD", "enl_postgres_dev")
    banco = variaveis.get("ENL_POSTGRES_DB", "enl_operacional")
    dsn = f"postgresql+psycopg://{usuario}:{senha}@{host}:{porta}/{banco}"

    engine_teste = create_engine(dsn, connect_args={"connect_timeout": 3})
    try:
        with engine_teste.connect() as conexao:
            conexao.execute(text("SELECT 1"))
        return dsn
    except Exception:
        return None
    finally:
        engine_teste.dispose()


@pytest.fixture
def gerenciador_isolado() -> Iterator[GerenciadorSessao]:
    """Executa migração Alembic reversível em schema isolado de teste e limpa ao final."""
    dsn_base = _obter_dsn_integracao()
    if dsn_base is None:
        pytest.skip("PostgreSQL de integração (enl_postgres) inacessível neste ambiente.")

    nome_schema = f"teste_etapa2_{uuid4().hex[:12]}"
    engine_admin = create_engine(dsn_base, isolation_level="AUTOCOMMIT")
    with engine_admin.connect() as conexao:
        conexao.execute(text(f'CREATE SCHEMA "{nome_schema}"'))

    separador = "&" if "?" in dsn_base else "?"
    dsn_schema = f"{dsn_base}{separador}options=-csearch_path%3D{nome_schema}"

    gerenciador: GerenciadorSessao | None = None
    try:
        config_alembic = Config("alembic.ini")
        config_alembic.set_main_option("sqlalchemy.url", dsn_schema.replace("%", "%%"))
        command.upgrade(config_alembic, "head")
        command.downgrade(config_alembic, "base")
        command.upgrade(config_alembic, "head")

        gerenciador = GerenciadorSessao(
            dsn_postgres=dsn_schema,
            configuracao_banco=ConfiguracaoBanco(tamanho_pool=16, estouro_maximo_pool=16),
        )
        yield gerenciador
    finally:
        if gerenciador is not None:
            gerenciador.encerrar()
        with engine_admin.connect() as conexao:
            conexao.execute(text(f'DROP SCHEMA IF EXISTS "{nome_schema}" CASCADE'))
        engine_admin.dispose()


@pytest.mark.integracao
def test_colisao_concorrente_workers_sem_noticias_duplicadas(
    gerenciador_isolado: GerenciadorSessao,
) -> None:
    """12 workers concorrentes inserindo a mesma URL em 2 feeds geram 1 notícia e 2 vínculos."""
    repo = RepositorioNoticias(gerenciador_isolado)
    feed_brasil = repo.registrar_feed(
        codigo_feed="ficticio_brasil",
        nome_feed="Fictício Brasil",
        url_rss="https://exemplo.local/rss/brasil",
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
        ativo=True,
        intervalo_segundos=300,
    )
    feed_economia = repo.registrar_feed(
        codigo_feed="ficticio_economia",
        nome_feed="Fictício Economia",
        url_rss="https://exemplo.local/rss/economia",
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
        ativo=True,
        intervalo_segundos=300,
    )

    url_compartilhada = "https://exemplo.local/noticias/colisao-concorrente-2026"
    guid_compartilhado = "guid-colisao-2026"
    total_workers = 12
    barreira = Barrier(total_workers)

    def executar_worker(indice: int) -> tuple[str, bool]:
        feed_escolhido = feed_brasil if indice % 2 == 0 else feed_economia
        barreira.wait()
        noticia, criada = repo.registrar_noticia_concorrente(
            feed_id=feed_escolhido.identificador,
            url_canonica=url_compartilhada,
            titulo="Notícia concorrente fictícia",
            guid_rss=guid_compartilhado,
            resumo_rss="Resumo fictício de concorrência",
            publicada_em=datetime.now(UTC),
        )
        return str(noticia.identificador), criada

    with ThreadPoolExecutor(max_workers=total_workers) as executor:
        resultados = list(executor.map(executar_worker, range(total_workers)))

    ids_unicos = {item[0] for item in resultados}
    total_criacoes = sum(1 for _, criada in resultados if criada)

    assert len(ids_unicos) == 1
    assert total_criacoes == 1
    assert repo.contar_noticias_por_url(url_compartilhada) == 1

    noticia_id = next(iter(ids_unicos))
    from uuid import UUID

    assert repo.contar_vinculos_noticia(UUID(noticia_id)) == 2


@pytest.mark.integracao
def test_fluxo_completo_versao_extracao_documento_e_governanca(
    gerenciador_isolado: GerenciadorSessao,
) -> None:
    """Valida persistência transacional completa de versões, extrações, documentos e auditoria."""
    repo_noticias = RepositorioNoticias(gerenciador_isolado)
    repo_gov = RepositorioGovernanca(gerenciador_isolado)

    feed = repo_noticias.registrar_feed(
        codigo_feed="ficticio_tech",
        nome_feed="Fictício Tech",
        url_rss="https://exemplo.local/rss/tech",
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
        ativo=True,
        intervalo_segundos=300,
    )
    execucao = repo_gov.iniciar_execucao(
        etapa_pipeline="rss.discovery",
        correlacao_id="corr-teste-001",
        feed_id=feed.identificador,
    )

    noticia, criada = repo_noticias.registrar_noticia_concorrente(
        feed_id=feed.identificador,
        url_canonica="https://exemplo.local/tech/item-1",
        titulo="Lançamento fictício",
        guid_rss="guid-tech-1",
    )
    assert criada is True

    hash_v1 = "c" * 64
    versao_1 = repo_noticias.registrar_versao(
        noticia_id=noticia.identificador,
        hash_conteudo=hash_v1,
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
        contem_texto_integral=False,
        titulo_normalizado="Lançamento fictício",
        tamanho_caracteres=180,
    )
    versao_1_repetida = repo_noticias.registrar_versao(
        noticia_id=noticia.identificador,
        hash_conteudo=hash_v1,
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
        contem_texto_integral=False,
        titulo_normalizado="Lançamento fictício",
        tamanho_caracteres=180,
    )
    assert versao_1.identificador == versao_1_repetida.identificador
    assert versao_1.numero_versao == 1

    extracao = repo_noticias.registrar_extracao(
        noticia_id=noticia.identificador,
        estado=EstadoExtracao.SUCESSO,
        codigo_http=200,
        tipo_conteudo="text/html; charset=utf-8",
        bytes_recebidos=2048,
        duracao_ms=95,
    )
    assert extracao.numero_tentativa == 1

    documento = repo_noticias.registrar_documento(
        noticia_id=noticia.identificador,
        versao_id=versao_1.identificador,
        bucket_s3="g1-noticias-docx",
        chave_objeto=f"documentos/{noticia.identificador}-v1.docx",
        checksum_sha256="d" * 64,
        tamanho_bytes=5120,
    )
    assert documento.estado == EstadoDocumento.PENDENTE_UPLOAD

    confirmado = repo_noticias.confirmar_documento_armazenado(
        documento_id=documento.identificador,
        etag_s3='"abc123etag"',
        tamanho_bytes=5120,
    )
    assert confirmado.estado == EstadoDocumento.ARMAZENADO
    assert confirmado.confirmado_em is not None

    incidente = repo_gov.registrar_incidente(
        tipo_incidente="verificacao_qualidade",
        severidade="baixa",
        descricao="Incidente fictício de teste",
        noticia_id=noticia.identificador,
        documento_id=confirmado.identificador,
        detalhes_json={"origem": "teste"},
    )
    decisao = repo_gov.registrar_decisao(
        agente_origem="quality_agent",
        acao_proposta="revalidar_metadados",
        justificativa="Auditoria preventiva",
        exige_aprovacao_humana=True,
        incidente_id=incidente.identificador,
    )
    assert decisao.estado == EstadoDecisao.AGUARDANDO_APROVACAO

    decisao_aprovada = repo_gov.aprovar_decisao(
        decisao_id=decisao.identificador,
        aprovador_humano="operador_rodrigo",
    )
    assert decisao_aprovada.estado == EstadoDecisao.APROVADA
    assert decisao_aprovada.aprovador_humano == "operador_rodrigo"

    auditoria = repo_gov.registrar_auditoria(
        ator="operador_rodrigo",
        acao="aprovar_decisao",
        entidade_tipo="decisao_agente",
        entidade_id=str(decisao.identificador),
        correlacao_id="corr-teste-001",
        dados_evento={"aprovado": True},
    )
    assert auditoria.acao == "aprovar_decisao"

    execucao_final = repo_gov.finalizar_execucao(
        execucao_id=execucao.identificador,
        estado=EstadoExecucao.CONCLUIDA,
        itens_processados=1,
        itens_falha=0,
        mensagem_resumo="Fluxo de integração concluído",
    )
    assert execucao_final.estado == EstadoExecucao.CONCLUIDA
