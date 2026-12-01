"""Cliente HTTP seguro baseado em `httpx` com anti-SSRF, redirects controlados e limites."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import final
from urllib.parse import urljoin

import httpx

from pipeline_noticias.coleta_rss.limitador_taxa import LimitadorTaxa
from pipeline_noticias.dominio_noticias.erros_dominio import (
    ErroAcessoBloqueado,
    ErroExtracaoPermanente,
    ErroExtracaoTransitorio,
)
from pipeline_noticias.extracao_web.politica_robots import PoliticaRobots
from pipeline_noticias.extracao_web.validador_ssrf import ValidadorSsrf

LIMITE_BYTES_HTML_PADRAO = 2 * 1024 * 1024
TIPOS_HTML_PERMITIDOS: frozenset[str] = frozenset({"text/html", "application/xhtml+xml"})


@final
@dataclass(frozen=True, slots=True)
class RespostaHttp:
    """Resposta HTTP validada retornada em memória pelo `ClienteHttp`."""

    url_requisitada: str
    url_final: str
    codigo_http: int
    tipo_conteudo: str
    conteudo_bytes: bytes
    duracao_ms: int
    redirecionamentos: int


@final
class ClienteHttp:
    """Executa requisições GET com validação DNS/IP por salto, robots.txt, rate limit e limites."""

    def __init__(
        self,
        *,
        validador_ssrf: ValidadorSsrf | None = None,
        limitador_taxa: LimitadorTaxa | None = None,
        politica_robots: PoliticaRobots | None = None,
        transporte: httpx.BaseTransport | None = None,
        timeout_segundos: float = 15.0,
        limite_bytes: int = LIMITE_BYTES_HTML_PADRAO,
        max_redirecionamentos: int = 3,
        user_agent: str = "AgentesCeleryBot/0.1 (+uso-autorizado)",
    ) -> None:
        self._validador_ssrf = ValidadorSsrf() if validador_ssrf is None else validador_ssrf
        self._limitador_taxa = LimitadorTaxa() if limitador_taxa is None else limitador_taxa
        self._politica_robots = politica_robots
        self._transporte = transporte
        self._timeout = httpx.Timeout(timeout_segundos)
        self._limite_bytes = limite_bytes
        self._max_redirecionamentos = max_redirecionamentos
        self._user_agent = user_agent

    def obter_html(
        self,
        url: str,
        hostnames_permitidos: tuple[str, ...],
    ) -> RespostaHttp:
        """Obtém HTML em memória validando SSRF, robots, redirects, Content-Type e tamanho."""
        inicio = time.monotonic()
        url_atual = url.strip()
        cabecalhos = {
            "User-Agent": self._user_agent,
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1",
        }

        with httpx.Client(
            timeout=self._timeout,
            follow_redirects=False,
            transport=self._transporte,
            headers=cabecalhos,
        ) as cliente:
            for salto in range(self._max_redirecionamentos + 1):
                hostname, _ = self._validador_ssrf.validar_destino(url_atual, hostnames_permitidos)
                if self._politica_robots is not None:
                    self._politica_robots.verificar_permissao(url_atual)
                self._limitador_taxa.aguardar_permissao(hostname)

                proximo_destino, resposta_final = self._executar_requisicao(
                    cliente=cliente,
                    url_requisitada=url,
                    url_atual=url_atual,
                    inicio=inicio,
                    salto=salto,
                )
                if resposta_final is not None:
                    return resposta_final
                if proximo_destino is None:
                    raise ErroExtracaoPermanente(
                        f"Redirecionamento sem cabeçalho Location em {url_atual}."
                    )
                url_atual = urljoin(url_atual, proximo_destino)

        raise ErroExtracaoPermanente(
            f"Limite máximo de {self._max_redirecionamentos} redirecionamentos excedido em {url}."
        )

    def _executar_requisicao(
        self,
        *,
        cliente: httpx.Client,
        url_requisitada: str,
        url_atual: str,
        inicio: float,
        salto: int,
    ) -> tuple[str | None, RespostaHttp | None]:
        try:
            with cliente.stream("GET", url_atual) as resposta:
                codigo = resposta.status_code

                if codigo in (301, 302, 303, 307, 308):
                    return resposta.headers.get("location"), None

                if codigo in (403, 429):
                    raise ErroAcessoBloqueado(
                        f"Servidor bloqueou ou limitou a requisição "
                        f"(HTTP {codigo}) em {url_atual}.",
                        codigo_http=codigo,
                    )

                if 500 <= codigo <= 599:
                    raise ErroExtracaoTransitorio(
                        f"Erro temporário do servidor remoto (HTTP {codigo}) em {url_atual}.",
                        codigo_http=codigo,
                    )

                if codigo != 200:
                    raise ErroExtracaoPermanente(
                        f"Status HTTP não recuperável ({codigo}) em {url_atual}.",
                        codigo_http=codigo,
                    )

                tipo_bruto = resposta.headers.get("content-type", "")
                tipo_mime = tipo_bruto.split(";", 1)[0].strip().lower()
                if tipo_mime not in TIPOS_HTML_PERMITIDOS:
                    raise ErroExtracaoPermanente(
                        f"Content-Type não permitido ({tipo_bruto!r}) em {url_atual}.",
                        codigo_http=codigo,
                    )

                acumulador = bytearray()
                for bloco in resposta.iter_bytes(chunk_size=8192):
                    if not bloco:
                        continue
                    acumulador.extend(bloco)
                    if len(acumulador) > self._limite_bytes:
                        raise ErroExtracaoPermanente(
                            f"Resposta HTML excedeu o limite de {self._limite_bytes} bytes.",
                            codigo_http=codigo,
                        )

                duracao_ms = max(0, int((time.monotonic() - inicio) * 1000))
                return None, RespostaHttp(
                    url_requisitada=url_requisitada,
                    url_final=url_atual,
                    codigo_http=codigo,
                    tipo_conteudo=tipo_bruto or tipo_mime,
                    conteudo_bytes=bytes(acumulador),
                    duracao_ms=duracao_ms,
                    redirecionamentos=salto,
                )
        except (ErroAcessoBloqueado, ErroExtracaoTransitorio, ErroExtracaoPermanente):
            raise
        except httpx.TimeoutException as erro:
            raise ErroExtracaoTransitorio(
                f"Timeout ao requisitar {url_atual}: {erro}"
            ) from erro
        except httpx.RequestError as erro:
            raise ErroExtracaoTransitorio(
                f"Erro de rede transitório ao requisitar {url_atual}: {erro}"
            ) from erro
