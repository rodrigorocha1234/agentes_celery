"""Testes unitários e de contrato da Etapa 4 (extração web autorizada e proteção SSRF)."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import UUID, uuid4

import httpx
import pytest

from pipeline_noticias.coleta_rss import LimitadorTaxa
from pipeline_noticias.dominio_noticias import (
    EntidadeDocumento,
    EntidadeExtracao,
    EntidadeFeed,
    EntidadeNoticia,
    EntidadeVersao,
    ErroSegurancaHttp,
    EstadoDocumento,
    EstadoExtracao,
    NivelAutorizacao,
)
from pipeline_noticias.extracao_web import (
    ClienteHttp,
    PoliticaRobots,
    ServicoExtracao,
    ValidadorSsrf,
)

HTML_FICTICIO_VALIDO = """<!DOCTYPE html>
<html lang="pt-BR">
  <head>
    <meta charset="utf-8" />
    <title>Titulo Fallback</title>
    <meta property="og:title" content="Noticia Ficticia de Economia" />
    <meta property="og:description" content="Resumo curto permitido para metadados." />
    <meta name="author" content="Redacao Ficticia" />
    <meta property="article:published_time" content="2026-11-30T14:00:00Z" />
    <link rel="canonical" href="https://exemplo.local/economia/noticia-1" />
  </head>
  <body>
    <article>
      <h1>Noticia Ficticia de Economia</h1>
      <p>Primeiro paragrafo ficticio do corpo integral.</p>
      <p>Segundo paragrafo ficticio do corpo integral.</p>
    </article>
  </body>
</html>
"""


class RepositorioExtracaoMemoria:
    """Repositório em memória para validar registro de tentativas e versões."""

    def __init__(self) -> None:
        self.extracoes: list[EntidadeExtracao] = []
        self.versoes: list[EntidadeVersao] = []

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
        raise NotImplementedError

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
        raise NotImplementedError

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
        entidade = EntidadeVersao(
            identificador=uuid4(),
            noticia_id=noticia_id,
            numero_versao=len(self.versoes) + 1,
            hash_conteudo=hash_conteudo,
            nivel_autorizacao=nivel_autorizacao,
            contem_texto_integral=contem_texto_integral,
            titulo_normalizado=titulo_normalizado,
            tamanho_caracteres=tamanho_caracteres,
            criado_em=datetime.now(UTC),
        )
        self.versoes.append(entidade)
        return entidade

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
        agora = datetime.now(UTC)
        entidade = EntidadeExtracao(
            identificador=uuid4(),
            noticia_id=noticia_id,
            numero_tentativa=len(self.extracoes) + 1,
            estado=estado,
            codigo_http=codigo_http,
            tipo_conteudo=tipo_conteudo,
            bytes_recebidos=bytes_recebidos,
            duracao_ms=duracao_ms,
            mensagem_erro=mensagem_erro,
            iniciada_em=agora,
            finalizada_em=agora,
        )
        self.extracoes.append(entidade)
        return entidade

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


def _dns_publico_fake(hostname: str) -> tuple[str, ...]:
    mapa: dict[str, tuple[str, ...]] = {
        "exemplo.local": ("93.184.216.34",),
        "interno.local": ("169.254.169.254",),
        "privado.local": ("10.0.0.12",),
        "loopback.local": ("127.0.0.1",),
        "ipv6loop.local": ("::1",),
    }
    return mapa.get(hostname, ("93.184.216.34",))


def _criar_servico(
    transporte: httpx.BaseTransport,
    *,
    politica_robots: PoliticaRobots | None = None,
    limite_bytes: int = 2 * 1024 * 1024,
    max_redirecionamentos: int = 3,
) -> tuple[ServicoExtracao, RepositorioExtracaoMemoria]:
    cliente = ClienteHttp(
        validador_ssrf=ValidadorSsrf(resolvedor_dns=_dns_publico_fake),
        limitador_taxa=LimitadorTaxa(intervalo_minimo_segundos=0.0),
        politica_robots=politica_robots,
        transporte=transporte,
        limite_bytes=limite_bytes,
        max_redirecionamentos=max_redirecionamentos,
    )
    repo = RepositorioExtracaoMemoria()
    return ServicoExtracao(cliente_http=cliente, repositorio=repo), repo


@pytest.mark.parametrize(
    ("url_proibida", "allowlist"),
    [
        ("http://exemplo.local/artigo", ("exemplo.local",)),
        ("https://127.0.0.1/admin", ("127.0.0.1",)),
        ("https://fora.dominio/artigo", ("exemplo.local",)),
        ("https://interno.local/latest/meta-data", ("interno.local",)),
        ("https://privado.local/segredo", ("privado.local",)),
        ("https://loopback.local/status", ("loopback.local",)),
        ("https://ipv6loop.local/status", ("ipv6loop.local",)),
    ],
)
def test_validador_ssrf_bloqueia_destinos_proibidos(
    url_proibida: str, allowlist: tuple[str, ...]
) -> None:
    """Bloqueia HTTP inseguro, IP literal, domínio fora da allowlist e IPs privados/metadata."""
    validador = ValidadorSsrf(resolvedor_dns=_dns_publico_fake)
    with pytest.raises(ErroSegurancaHttp):
        validador.validar_destino(url_proibida, allowlist)


def test_extracao_200_somente_metadados_nao_arquiva_texto_integral() -> None:
    """Em modo SOMENTE_METADADOS, extrai provenance e bloqueia texto integral."""
    transporte = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=HTML_FICTICIO_VALIDO,
            request=req,
        )
    )
    servico, repo = _criar_servico(transporte)
    tentativa, versao, resultado = servico.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/economia/noticia-1",
        hostnames_permitidos=("exemplo.local",),
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
    )

    assert tentativa.estado == EstadoExtracao.SUCESSO
    assert tentativa.codigo_http == 200
    assert versao is not None
    assert versao.contem_texto_integral is False
    assert resultado is not None
    assert resultado.titulo == "Noticia Ficticia de Economia"
    assert resultado.autor == "Redacao Ficticia"
    assert resultado.texto_permitido is None
    assert len(repo.versoes) == 1


def test_extracao_200_com_autorizacao_extrai_texto_integral() -> None:
    """Em modo TEXTO_INTEGRAL_AUTORIZADO, extrai parágrafos limpos e registra versão."""
    transporte = httpx.MockTransport(
        lambda req: httpx.Response(
            200,
            headers={"Content-Type": "text/html; charset=utf-8"},
            text=HTML_FICTICIO_VALIDO,
            request=req,
        )
    )
    servico, _ = _criar_servico(transporte)
    tentativa, versao, resultado = servico.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/economia/noticia-1",
        hostnames_permitidos=("exemplo.local",),
        nivel_autorizacao=NivelAutorizacao.TEXTO_INTEGRAL_AUTORIZADO,
    )

    assert tentativa.estado == EstadoExtracao.SUCESSO
    assert versao is not None
    assert versao.contem_texto_integral is True
    assert resultado is not None
    assert resultado.texto_permitido is not None
    assert "Primeiro paragrafo ficticio" in resultado.texto_permitido


def test_redirecionamento_3xx_valido_e_bloqueio_ssrf_no_salto() -> None:
    """Segue 301 dentro da allowlist, mas bloqueia 302 para host interno/proibido."""

    def handler_redirect_ok(requisicao: httpx.Request) -> httpx.Response:
        if requisicao.url.path == "/antigo":
            return httpx.Response(
                301,
                headers={"Location": "https://exemplo.local/novo"},
                request=requisicao,
            )
        return httpx.Response(
            200,
            headers={"Content-Type": "text/html"},
            text=HTML_FICTICIO_VALIDO,
            request=requisicao,
        )

    servico_ok, _ = _criar_servico(httpx.MockTransport(handler_redirect_ok))
    tentativa_ok, versao_ok, resultado_ok = servico_ok.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/antigo",
        hostnames_permitidos=("exemplo.local",),
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
    )
    assert tentativa_ok.estado == EstadoExtracao.SUCESSO
    assert versao_ok is not None
    assert resultado_ok is not None
    assert resultado_ok.url_final == "https://exemplo.local/novo"

    def handler_redirect_ssrf(requisicao: httpx.Request) -> httpx.Response:
        return httpx.Response(
            302,
            headers={"Location": "https://interno.local/latest/meta-data"},
            request=requisicao,
        )

    servico_ssrf, _ = _criar_servico(httpx.MockTransport(handler_redirect_ssrf))
    tentativa_ssrf, versao_ssrf, _ = servico_ssrf.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/armadilha",
        hostnames_permitidos=("exemplo.local", "interno.local"),
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
    )
    assert tentativa_ssrf.estado == EstadoExtracao.ERRO_PERMANENTE
    assert versao_ssrf is None
    assert tentativa_ssrf.mensagem_erro is not None
    assert "SSRF" in tentativa_ssrf.mensagem_erro


@pytest.mark.parametrize("codigo_bloqueio", [403, 429])
def test_respostas_403_e_429_classificadas_como_bloqueadas(codigo_bloqueio: int) -> None:
    """Respeita 403 e 429 sem contornar bloqueios."""
    transporte = httpx.MockTransport(
        lambda req: httpx.Response(codigo_bloqueio, request=req)
    )
    servico, _ = _criar_servico(transporte)
    tentativa, versao, _ = servico.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/restrito",
        hostnames_permitidos=("exemplo.local",),
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
    )
    assert tentativa.estado == EstadoExtracao.BLOQUEADA_HTTP
    assert tentativa.codigo_http == codigo_bloqueio
    assert versao is None


def test_politica_robots_bloqueia_caminho_proibido() -> None:
    """Respeita diretiva Disallow em robots.txt sem fazer a requisição HTTP."""
    politica = PoliticaRobots(user_agent="AgentesCeleryBot/0.1")
    politica.registrar_robots_manual(
        "https://exemplo.local",
        "User-agent: *\nDisallow: /privado/\n",
    )
    chamadas = [0]

    def handler(requisicao: httpx.Request) -> httpx.Response:
        chamadas[0] += 1
        return httpx.Response(200, text=HTML_FICTICIO_VALIDO, request=requisicao)

    servico, _ = _criar_servico(httpx.MockTransport(handler), politica_robots=politica)
    tentativa, versao, _ = servico.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/privado/artigo",
        hostnames_permitidos=("exemplo.local",),
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
    )
    assert tentativa.estado == EstadoExtracao.BLOQUEADA_ROBOTS
    assert versao is None
    assert chamadas[0] == 0


def test_erro_5xx_e_timeout_classificados_como_transitorios() -> None:
    """HTTP 503 e TimeoutException são classificados como `ERRO_TRANSITORIO`."""
    servico_503, _ = _criar_servico(
        httpx.MockTransport(lambda req: httpx.Response(503, request=req))
    )
    tentativa_503, versao_503, _ = servico_503.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/instavel",
        hostnames_permitidos=("exemplo.local",),
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
    )
    assert tentativa_503.estado == EstadoExtracao.ERRO_TRANSITORIO
    assert tentativa_503.codigo_http == 503
    assert versao_503 is None

    def handler_timeout(requisicao: httpx.Request) -> httpx.Response:
        raise httpx.ReadTimeout("Tempo limite esgotado", request=requisicao)

    servico_timeout, _ = _criar_servico(httpx.MockTransport(handler_timeout))
    tentativa_timeout, versao_timeout, _ = servico_timeout.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/lento",
        hostnames_permitidos=("exemplo.local",),
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
    )
    assert tentativa_timeout.estado == EstadoExtracao.ERRO_TRANSITORIO
    assert tentativa_timeout.codigo_http is None
    assert versao_timeout is None


def test_html_malformado_e_excesso_de_bytes_classificados_como_permanentes() -> None:
    """HTML sem estrutura/título e resposta maior que o limite falham como `ERRO_PERMANENTE`."""
    servico_html, _ = _criar_servico(
        httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                headers={"Content-Type": "text/html"},
                text="texto solto sem tags",
                request=req,
            )
        )
    )
    tentativa_html, versao_html, _ = servico_html.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/quebrado",
        hostnames_permitidos=("exemplo.local",),
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
    )
    assert tentativa_html.estado == EstadoExtracao.ERRO_PERMANENTE
    assert versao_html is None

    servico_limite, _ = _criar_servico(
        httpx.MockTransport(
            lambda req: httpx.Response(
                200,
                headers={"Content-Type": "text/html"},
                text=HTML_FICTICIO_VALIDO,
                request=req,
            )
        ),
        limite_bytes=100,
    )
    tentativa_limite, versao_limite, _ = servico_limite.processar_noticia(
        noticia_id=uuid4(),
        url_canonica="https://exemplo.local/grande",
        hostnames_permitidos=("exemplo.local",),
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
    )
    assert tentativa_limite.estado == EstadoExtracao.ERRO_PERMANENTE
    assert versao_limite is None

