"""Testes unitários e de contrato da Etapa 3 (coleta RSS, idempotência e Celery Beat)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import pytest

from pipeline_noticias.coleta_rss import (
    NOME_TAREFA_COLETA_FEED,
    AgendadorBeat,
    LeitorRss,
    LimitadorTaxa,
    NormalizadorUrl,
    ServicoColeta,
)
from pipeline_noticias.configuracao_sistema import ConfiguracaoFeed, ConfiguracaoPipeline
from pipeline_noticias.dominio_noticias import (
    EntidadeAuditoria,
    EntidadeDocumento,
    EntidadeExecucao,
    EntidadeExtracao,
    EntidadeFeed,
    EntidadeIncidente,
    EntidadeNoticia,
    EntidadeVersao,
    ErroColetaRss,
    ErroValidacao,
    EstadoDocumento,
    EstadoExecucao,
    EstadoExtracao,
    EstadoIncidente,
    EstadoNoticia,
    NivelAutorizacao,
)

XML_RSS_FICTICIO_A = b"""<?xml version="1.0" encoding="UTF-8"?>
<rss version="2.0">
  <channel>
    <title>Feed Ficticio A</title>
    <item>
      <title>Noticia Ficticia Um</title>
      <link>https://EXEMPLO.LOCAL/noticia/um/?utm_source=rss&amp;b=2&amp;a=1#topo</link>
      <guid>guid-001</guid>
      <description><![CDATA[<p>Resumo <b>permitido</b> um.</p>]]></description>
      <pubDate>Mon, 30 Nov 2026 12:00:00 -0300</pubDate>
    </item>
    <item>
      <title>Noticia Ficticia Duplicada No Mesmo Feed</title>
      <link>https://exemplo.local/noticia/um?a=1&amp;b=2&amp;fbclid=xyz</link>
      <guid>guid-001</guid>
      <description>Resumo duplicado.</description>
      <pubDate>Mon, 30 Nov 2026 12:05:00 -0300</pubDate>
    </item>
    <item>
      <title>Noticia Fora da Allowlist</title>
      <link>https://malicioso.invalido/ataque</link>
      <guid>guid-invalido-host</guid>
    </item>
    <item>
      <title></title>
      <link>https://exemplo.local/sem-titulo</link>
    </item>
  </channel>
</rss>
"""

XML_ATOM_FICTICIO_B = b"""<?xml version="1.0" encoding="UTF-8"?>
<feed xmlns="http://www.w3.org/2005/Atom">
  <title>Feed Atom Ficticio B</title>
  <entry>
    <title>Noticia Atom Compartilhada</title>
    <link href="https://exemplo.local/noticia/um?a=1&amp;b=2" />
    <id>guid-001</id>
    <summary>Mesma noticia em outro feed.</summary>
    <updated>2026-11-30T15:00:00Z</updated>
  </entry>
  <entry>
    <title>Noticia Atom Exclusiva</title>
    <link href="https://exemplo.local/noticia/dois/" />
    <id>guid-002</id>
    <summary>Resumo curto permitido da noticia dois.</summary>
    <published>2026-11-30T16:30:00Z</published>
  </entry>
</feed>
"""


class TransporteFake:
    """Transporte HTTP em memória para fixtures locais e simulação de erros."""

    def __init__(self, respostas: dict[str, bytes | Exception]) -> None:
        self._respostas = respostas
        self.urls_requisitadas: list[str] = []

    def baixar_xml(self, url_rss: str, timeout_segundos: float, limite_bytes: int) -> bytes:
        del timeout_segundos, limite_bytes
        self.urls_requisitadas.append(url_rss)
        resposta = self._respostas.get(url_rss)
        if resposta is None:
            raise ErroColetaRss(f"Fixture ausente para {url_rss}")
        if isinstance(resposta, Exception):
            raise resposta
        return resposta


class RepositorioNoticiasMemoria:
    """Repositório fake em memória implementando o protocolo de persistência."""

    def __init__(self) -> None:
        self.feeds: dict[str, EntidadeFeed] = {}
        self.noticias_por_url: dict[str, EntidadeNoticia] = {}
        self.vinculos: set[tuple[UUID, UUID]] = set()

    def registrar_feed(
        self,
        *,
        codigo_feed: str,
        nome_feed: str,
        url_rss: str,
        nivel_autorizacao: NivelAutorizacao,
        ativo: bool,
        intervalo_segundos: int,
    ) -> EntidadeFeed:
        agora = datetime.now(UTC)
        existente = self.feeds.get(codigo_feed)
        identificador = uuid4() if existente is None else existente.identificador
        entidade = EntidadeFeed(
            identificador=identificador,
            codigo_feed=codigo_feed,
            nome_feed=nome_feed,
            url_rss=url_rss,
            nivel_autorizacao=nivel_autorizacao,
            ativo=ativo,
            intervalo_segundos=intervalo_segundos,
            criado_em=agora if existente is None else existente.criado_em,
            atualizado_em=agora,
        )
        self.feeds[codigo_feed] = entidade
        return entidade

    def registrar_noticia_concorrente(
        self,
        *,
        feed_id: UUID,
        url_canonica: str,
        titulo: str,
        guid_rss: str | None = None,
        resumo_rss: str | None = None,
        publicada_em: datetime | None = None,
    ) -> tuple[EntidadeNoticia, bool]:
        existente = self.noticias_por_url.get(url_canonica)
        if existente is not None:
            self.vinculos.add((feed_id, existente.identificador))
            return existente, False

        agora = datetime.now(UTC)
        nova = EntidadeNoticia(
            identificador=uuid4(),
            url_canonica=url_canonica,
            guid_rss=guid_rss,
            titulo=titulo,
            resumo_rss=resumo_rss,
            publicada_em=publicada_em,
            estado_atual=EstadoNoticia.DESCOBERTA,
            criado_em=agora,
            atualizado_em=agora,
        )
        self.noticias_por_url[url_canonica] = nova
        self.vinculos.add((feed_id, nova.identificador))
        return nova, True

    def registrar_versao(
        self,
        *,
        noticia_id: UUID,
        hash_conteudo: str,
        nivel_autorizacao: NivelAutorizacao,
        contem_texto_integral: bool,
        titulo_normalizado: str,
        tamanho_caracteres: int,
    ) -> EntidadeVersao:
        raise NotImplementedError

    def registrar_extracao(
        self,
        *,
        noticia_id: UUID,
        estado: EstadoExtracao,
        codigo_http: int | None,
        tipo_conteudo: str | None,
        bytes_recebidos: int,
        duracao_ms: int,
        mensagem_erro: str | None = None,
    ) -> EntidadeExtracao:
        raise NotImplementedError

    def registrar_documento(
        self,
        *,
        noticia_id: UUID,
        versao_id: UUID,
        bucket_s3: str,
        chave_objeto: str,
        checksum_sha256: str,
        tamanho_bytes: int,
        estado: EstadoDocumento = EstadoDocumento.PENDENTE_UPLOAD,
    ) -> EntidadeDocumento:
        raise NotImplementedError


class RepositorioGovernancaMemoria:
    """Repositório fake de governança para auditoria de execuções e incidentes."""

    def __init__(self) -> None:
        self.execucoes: dict[UUID, EntidadeExecucao] = {}
        self.incidentes: list[EntidadeIncidente] = []
        self.auditorias: list[EntidadeAuditoria] = []

    def iniciar_execucao(
        self,
        *,
        etapa_pipeline: str,
        correlacao_id: str,
        feed_id: UUID | None = None,
    ) -> EntidadeExecucao:
        entidade = EntidadeExecucao(
            identificador=uuid4(),
            etapa_pipeline=etapa_pipeline,
            feed_id=feed_id,
            correlacao_id=correlacao_id,
            estado=EstadoExecucao.INICIADA,
            itens_processados=0,
            itens_falha=0,
            mensagem_resumo=None,
            iniciada_em=datetime.now(UTC),
            finalizada_em=None,
        )
        self.execucoes[entidade.identificador] = entidade
        return entidade

    def finalizar_execucao(
        self,
        *,
        execucao_id: UUID,
        estado: EstadoExecucao,
        itens_processados: int,
        itens_falha: int,
        mensagem_resumo: str | None = None,
    ) -> EntidadeExecucao:
        atual = self.execucoes[execucao_id]
        atualizada = EntidadeExecucao(
            identificador=atual.identificador,
            etapa_pipeline=atual.etapa_pipeline,
            feed_id=atual.feed_id,
            correlacao_id=atual.correlacao_id,
            estado=estado,
            itens_processados=itens_processados,
            itens_falha=itens_falha,
            mensagem_resumo=mensagem_resumo,
            iniciada_em=atual.iniciada_em,
            finalizada_em=datetime.now(UTC),
        )
        self.execucoes[execucao_id] = atualizada
        return atualizada

    def registrar_incidente(
        self,
        *,
        tipo_incidente: str,
        severidade: str,
        descricao: str,
        noticia_id: UUID | None = None,
        documento_id: UUID | None = None,
        detalhes_json: dict[str, str | int | float | bool | None] | None = None,
    ) -> EntidadeIncidente:
        incidente = EntidadeIncidente(
            identificador=uuid4(),
            tipo_incidente=tipo_incidente,
            severidade=severidade,
            estado=EstadoIncidente.ABERTO,
            noticia_id=noticia_id,
            documento_id=documento_id,
            descricao=descricao,
            detalhes_json={} if detalhes_json is None else dict(detalhes_json),
            aberto_em=datetime.now(UTC),
            resolvido_em=None,
        )
        self.incidentes.append(incidente)
        return incidente

    def registrar_auditoria(
        self,
        *,
        ator: str,
        acao: str,
        entidade_tipo: str,
        entidade_id: str,
        correlacao_id: str,
        dados_evento: dict[str, str | int | float | bool | None] | None = None,
    ) -> EntidadeAuditoria:
        evento = EntidadeAuditoria(
            identificador=uuid4(),
            ator=ator,
            acao=acao,
            entidade_tipo=entidade_tipo,
            entidade_id=entidade_id,
            correlacao_id=correlacao_id,
            dados_evento={} if dados_evento is None else dict(dados_evento),
            registrado_em=datetime.now(UTC),
        )
        self.auditorias.append(evento)
        return evento


def test_normalizacao_url_canonica_e_allowlist() -> None:
    """Remove rastreadores/fragmentos, padroniza caixa e bloqueia domínios não permitidos."""
    normalizador = NormalizadorUrl()
    url_canonica = normalizador.normalizar(
        "https://EXEMPLO.LOCAL:443/economia/artigo/?utm_medium=social&z=2&a=1&fbclid=999#secao",
        ("exemplo.local",),
    )
    assert url_canonica == "https://exemplo.local/economia/artigo?a=1&z=2"

    with pytest.raises(ErroValidacao, match="allowlist"):
        normalizador.normalizar("https://outro.dominio/artigo", ("exemplo.local",))

    with pytest.raises(ErroValidacao, match="Esquema"):
        normalizador.normalizar("http://exemplo.local/artigo", ("exemplo.local",))


def test_limitador_taxa_por_hostname() -> None:
    """Aplica espera determinística por host sem bloquear hosts diferentes."""
    tempo_atual = [100.0]
    esperas: list[float] = []

    def relogio_fake() -> float:
        return tempo_atual[0]

    def esperar_fake(segundos: float) -> None:
        esperas.append(segundos)
        tempo_atual[0] += segundos

    limitador = LimitadorTaxa(
        intervalo_minimo_segundos=2.0,
        relogio=relogio_fake,
        esperar=esperar_fake,
    )

    assert limitador.aguardar_permissao("exemplo.local") == 0.0
    tempo_atual[0] += 0.5
    assert limitador.aguardar_permissao("exemplo.local") == pytest.approx(1.5)
    assert limitador.aguardar_permissao("outro.local") == 0.0
    assert len(esperas) == 1


def test_coleta_multiplos_feeds_falha_isolada_e_idempotencia() -> None:
    """Valida múltiplos feeds, itens inválidos, isolamento de erro e idempotência por reexecução."""
    config = ConfiguracaoPipeline(
        feeds=(
            ConfiguracaoFeed(
                codigo_feed="feed_a",
                nome_feed="Feed A",
                url_rss="https://exemplo.local/rss/a",
                ativo=True,
                intervalo_segundos=120,
                hostnames_permitidos=("exemplo.local",),
            ),
            ConfiguracaoFeed(
                codigo_feed="feed_b",
                nome_feed="Feed B",
                url_rss="https://exemplo.local/rss/b",
                ativo=True,
                intervalo_segundos=180,
                hostnames_permitidos=("exemplo.local",),
            ),
            ConfiguracaoFeed(
                codigo_feed="feed_falha",
                nome_feed="Feed Com Erro 429",
                url_rss="https://exemplo.local/rss/falha",
                ativo=True,
                intervalo_segundos=300,
                hostnames_permitidos=("exemplo.local",),
            ),
            ConfiguracaoFeed(
                codigo_feed="feed_inativo",
                nome_feed="Feed Desabilitado",
                url_rss="https://exemplo.local/rss/inativo",
                ativo=False,
                intervalo_segundos=300,
                hostnames_permitidos=("exemplo.local",),
            ),
        )
    )

    transporte = TransporteFake(
        {
            "https://exemplo.local/rss/a": XML_RSS_FICTICIO_A,
            "https://exemplo.local/rss/b": XML_ATOM_FICTICIO_B,
            "https://exemplo.local/rss/falha": ErroColetaRss("HTTP 429 Too Many Requests"),
        }
    )
    leitor = LeitorRss(
        limitador_taxa=LimitadorTaxa(intervalo_minimo_segundos=0.0),
        transporte=transporte,
    )
    repo_noticias = RepositorioNoticiasMemoria()
    repo_gov = RepositorioGovernancaMemoria()
    servico = ServicoColeta(config, repo_noticias, repo_gov, leitor_rss=leitor)

    primeira_rodada = servico.coletar_todos_ativos(correlacao_id="rodada-1")
    assert len(primeira_rodada) == 3

    res_a, res_b, res_falha = primeira_rodada
    assert res_a.sucesso is True
    assert res_a.novas_noticias == 1
    assert res_a.noticias_duplicadas == 1
    assert res_a.itens_invalidos == 2

    assert res_b.sucesso is True
    assert res_b.novas_noticias == 1
    assert res_b.noticias_duplicadas == 1
    assert res_b.itens_invalidos == 0

    assert res_falha.sucesso is False
    assert res_falha.mensagem_erro is not None
    assert len(repo_gov.incidentes) == 1
    assert repo_gov.execucoes[res_falha.execucao_id].estado == EstadoExecucao.FALHA

    # 2 notícias únicas no total, mas 3 vínculos (noticia/um em feed_a e feed_b + noticia/dois)
    assert len(repo_noticias.noticias_por_url) == 2
    assert len(repo_noticias.vinculos) == 3

    # Reexecução idempotente: zero novas notícias
    segunda_rodada = servico.coletar_todos_ativos(correlacao_id="rodada-2")
    assert segunda_rodada[0].novas_noticias == 0
    assert segunda_rodada[0].noticias_duplicadas == 2
    assert segunda_rodada[1].novas_noticias == 0
    assert segunda_rodada[1].noticias_duplicadas == 2
    assert len(repo_noticias.noticias_por_url) == 2
    assert len(repo_noticias.vinculos) == 3


def test_leitor_rss_rejeita_xml_corrompido() -> None:
    """XML inválido deve levantar `ErroColetaRss` encadeado."""
    leitor = LeitorRss()
    with pytest.raises(ErroColetaRss, match="malformado"):
        leitor.interpretar_xml(b"<rss><channel><item></rss>", ("exemplo.local",))


def test_agendador_celery_beat_dinamico_para_multiplos_feeds() -> None:
    """Gera agendamento para todos os feeds ativos, roteando apenas IDs para `rss.discovery`."""
    config = ConfiguracaoPipeline(
        feeds=(
            ConfiguracaoFeed(
                codigo_feed="g1_brasil",
                nome_feed="G1 Brasil",
                url_rss="https://g1.globo.com/rss/g1/brasil/",
                ativo=True,
                intervalo_segundos=180,
            ),
            ConfiguracaoFeed(
                codigo_feed="g1_economia",
                nome_feed="G1 Economia",
                url_rss="https://g1.globo.com/rss/g1/economia/",
                ativo=True,
                intervalo_segundos=240,
            ),
            ConfiguracaoFeed(
                codigo_feed="g1_pausado",
                nome_feed="G1 Pausado",
                url_rss="https://g1.globo.com/rss/g1/pausado/",
                ativo=False,
                intervalo_segundos=300,
            ),
        )
    )
    agendador = AgendadorBeat(config)
    app_celery = agendador.configurar_aplicacao_celery(broker_url="memory://")

    schedule = app_celery.conf.beat_schedule
    assert set(schedule.keys()) == {"coletar_feed_g1_brasil", "coletar_feed_g1_economia"}
    assert schedule["coletar_feed_g1_brasil"]["task"] == NOME_TAREFA_COLETA_FEED
    assert schedule["coletar_feed_g1_brasil"]["schedule"] == 180.0
    assert schedule["coletar_feed_g1_brasil"]["kwargs"] == {"codigo_feed": "g1_brasil"}
    assert schedule["coletar_feed_g1_brasil"]["options"] == {"queue": "rss.discovery"}
    assert schedule["coletar_feed_g1_economia"]["schedule"] == 240.0
    assert app_celery.conf.timezone == "America/Sao_Paulo"

