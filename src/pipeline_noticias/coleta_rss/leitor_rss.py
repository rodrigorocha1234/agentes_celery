"""Cliente HTTP e parser XML para feeds RSS 2.0 e Atom com limites de segurança."""

from __future__ import annotations

import html
import re
import xml.etree.ElementTree as ET
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from typing import Protocol, final
from urllib.parse import urlsplit

import requests

from pipeline_noticias.coleta_rss.item_rss import ItemRss
from pipeline_noticias.coleta_rss.limitador_taxa import LimitadorTaxa
from pipeline_noticias.coleta_rss.normalizador_url import NormalizadorUrl
from pipeline_noticias.configuracao_sistema.configuracao_feed import ConfiguracaoFeed
from pipeline_noticias.dominio_noticias.erros_dominio import ErroColetaRss, ErroValidacao

LIMITE_BYTES_FEED_PADRAO = 2 * 1024 * 1024
LIMITE_CARACTERES_RESUMO = 500
REGEX_TAGS_HTML = re.compile(r"<[^>]+>")


class ProtocoloTransporteRss(Protocol):
    """Contrato de transporte HTTP para baixar o conteúdo bruto de um feed RSS."""

    def baixar_xml(self, url_rss: str, timeout_segundos: float, limite_bytes: int) -> bytes:
        """Executa GET controlado e retorna os bytes do documento XML."""


@final
class TransporteRequests:
    """Implementação HTTP via requests respeitando timeout, redirects e limite de bytes."""

    def __init__(self, user_agent: str = "AgentesCeleryRSS/0.1 (+contato-operacao)") -> None:
        self._user_agent = user_agent

    def baixar_xml(self, url_rss: str, timeout_segundos: float, limite_bytes: int) -> bytes:
        """Baixa o XML em streaming cortando imediatamente caso ultrapasse `limite_bytes`."""
        cabecalhos = {
            "User-Agent": self._user_agent,
            "Accept": "application/rss+xml, application/atom+xml, application/xml, text/xml",
        }
        try:
            with requests.get(
                url_rss,
                headers=cabecalhos,
                timeout=timeout_segundos,
                stream=True,
                allow_redirects=False,
            ) as resposta:
                if resposta.status_code in (403, 429):
                    raise ErroColetaRss(
                        f"Acesso bloqueado ou limitado pelo servidor remoto "
                        f"(HTTP {resposta.status_code}) em {url_rss}."
                    )
                if resposta.status_code >= 400:
                    raise ErroColetaRss(
                        f"Erro HTTP {resposta.status_code} ao coletar feed {url_rss}."
                    )
                if 300 <= resposta.status_code < 400:
                    raise ErroColetaRss(
                        f"Redirecionamento HTTP {resposta.status_code} não permitido no feed "
                        f"{url_rss}; configure a URL canônica final."
                    )

                acumulador = bytearray()
                for bloco in resposta.iter_content(chunk_size=8192):
                    if not bloco:
                        continue
                    acumulador.extend(bloco)
                    if len(acumulador) > limite_bytes:
                        raise ErroColetaRss(
                            f"Feed {url_rss} excedeu o limite máximo de {limite_bytes} bytes."
                        )
                return bytes(acumulador)
        except ErroColetaRss:
            raise
        except requests.RequestException as erro:
            raise ErroColetaRss(f"Falha de rede ao coletar feed {url_rss}: {erro}") from erro


@final
class LeitorRss:
    """Baixa, valida e extrai metadados de itens RSS/Atom sem recuperar texto integral."""

    def __init__(
        self,
        normalizador: NormalizadorUrl | None = None,
        limitador_taxa: LimitadorTaxa | None = None,
        transporte: ProtocoloTransporteRss | None = None,
        timeout_segundos: float = 15.0,
        limite_bytes: int = LIMITE_BYTES_FEED_PADRAO,
    ) -> None:
        self._normalizador = NormalizadorUrl() if normalizador is None else normalizador
        self._limitador = LimitadorTaxa() if limitador_taxa is None else limitador_taxa
        self._transporte: ProtocoloTransporteRss = (
            TransporteRequests() if transporte is None else transporte
        )
        self._timeout_segundos = timeout_segundos
        self._limite_bytes = limite_bytes

    def coletar_itens(self, feed: ConfiguracaoFeed) -> tuple[tuple[ItemRss, ...], int]:
        """Baixa e interpreta o feed, retornando itens válidos e quantidade de itens inválidos."""
        url_feed_validada = self._normalizador.normalizar(feed.url_rss, feed.hostnames_permitidos)
        hostname = (urlsplit(url_feed_validada).hostname or "").lower()
        self._limitador.aguardar_permissao(hostname)

        conteudo_xml = self._transporte.baixar_xml(
            url_rss=url_feed_validada,
            timeout_segundos=self._timeout_segundos,
            limite_bytes=self._limite_bytes,
        )
        return self.interpretar_xml(conteudo_xml, feed.hostnames_permitidos)

    def interpretar_xml(
        self,
        conteudo_xml: bytes,
        hostnames_permitidos: tuple[str, ...],
    ) -> tuple[tuple[ItemRss, ...], int]:
        """Faz parsing de XML RSS 2.0 ou Atom retornando itens válidos e contagem de inválidos."""
        if not conteudo_xml.strip():
            raise ErroColetaRss("Conteúdo XML do feed está vazio.")

        try:
            raiz = ET.fromstring(conteudo_xml)
        except ET.ParseError as erro:
            raise ErroColetaRss(f"XML do feed malformado: {erro}") from erro

        tag_raiz = self._nome_local(raiz.tag)
        if tag_raiz == "rss":
            canal = raiz.find("channel")
            if canal is None:
                raise ErroColetaRss("Feed RSS sem elemento <channel>.")
            elementos = [filho for filho in canal if self._nome_local(filho.tag) == "item"]
            return self._extrair_itens_rss(elementos, hostnames_permitidos)

        if tag_raiz == "feed":
            elementos = [filho for filho in raiz if self._nome_local(filho.tag) == "entry"]
            return self._extrair_itens_atom(elementos, hostnames_permitidos)

        raise ErroColetaRss(f"Formato de feed não suportado: tag raiz <{tag_raiz}>.")

    def _extrair_itens_rss(
        self,
        elementos: list[ET.Element],
        hostnames_permitidos: tuple[str, ...],
    ) -> tuple[tuple[ItemRss, ...], int]:
        itens_validos: list[ItemRss] = []
        invalidos = 0
        for elemento in elementos:
            url_bruta = self._texto_filho(elemento, "link") or ""
            titulo = self._texto_filho(elemento, "title") or ""
            guid = self._texto_filho(elemento, "guid")
            descricao = self._texto_filho(elemento, "description")
            data_texto = self._texto_filho(elemento, "pubDate")

            item = self._montar_item(
                url_bruta=url_bruta,
                titulo=titulo,
                guid=guid,
                resumo_bruto=descricao,
                data_texto=data_texto,
                hostnames_permitidos=hostnames_permitidos,
            )
            if item is None:
                invalidos += 1
            else:
                itens_validos.append(item)
        return tuple(itens_validos), invalidos

    def _extrair_itens_atom(
        self,
        elementos: list[ET.Element],
        hostnames_permitidos: tuple[str, ...],
    ) -> tuple[tuple[ItemRss, ...], int]:
        itens_validos: list[ItemRss] = []
        invalidos = 0
        for elemento in elementos:
            url_bruta = self._extrair_link_atom(elemento) or ""
            titulo = self._texto_filho(elemento, "title") or ""
            guid = self._texto_filho(elemento, "id")
            resumo = self._texto_filho(elemento, "summary")
            data_texto = self._texto_filho(elemento, "published") or self._texto_filho(
                elemento, "updated"
            )

            item = self._montar_item(
                url_bruta=url_bruta,
                titulo=titulo,
                guid=guid,
                resumo_bruto=resumo,
                data_texto=data_texto,
                hostnames_permitidos=hostnames_permitidos,
            )
            if item is None:
                invalidos += 1
            else:
                itens_validos.append(item)
        return tuple(itens_validos), invalidos

    def _montar_item(
        self,
        *,
        url_bruta: str,
        titulo: str,
        guid: str | None,
        resumo_bruto: str | None,
        data_texto: str | None,
        hostnames_permitidos: tuple[str, ...],
    ) -> ItemRss | None:
        try:
            url_canonica = self._normalizador.normalizar(url_bruta, hostnames_permitidos)
            resumo_limpo = self._limpar_resumo(resumo_bruto)
            publicada_em = self._interpretar_data(data_texto)
            return ItemRss(
                url_canonica=url_canonica,
                guid_rss=guid.strip() if guid is not None and guid.strip() else None,
                titulo=titulo.strip(),
                resumo_rss=resumo_limpo,
                publicada_em=publicada_em,
            )
        except ErroValidacao:
            return None

    @staticmethod
    def _nome_local(tag: str) -> str:
        if "}" in tag:
            return tag.rsplit("}", 1)[1]
        return tag

    def _texto_filho(self, elemento: ET.Element, nome_tag: str) -> str | None:
        for filho in elemento:
            if self._nome_local(filho.tag) == nome_tag and filho.text is not None:
                texto = filho.text.strip()
                if texto:
                    return texto
        return None

    def _extrair_link_atom(self, elemento: ET.Element) -> str | None:
        for filho in elemento:
            if self._nome_local(filho.tag) == "link":
                href = filho.attrib.get("href", "").strip()
                if href:
                    return href
        return None

    @staticmethod
    def _limpar_resumo(resumo_bruto: str | None) -> str | None:
        if resumo_bruto is None:
            return None
        sem_html = REGEX_TAGS_HTML.sub(" ", html.unescape(resumo_bruto))
        normalizado = " ".join(sem_html.split())
        if not normalizado:
            return None
        return normalizado[:LIMITE_CARACTERES_RESUMO]

    @staticmethod
    def _interpretar_data(data_texto: str | None) -> datetime | None:
        if data_texto is None or not data_texto.strip():
            return None
        texto = data_texto.strip()
        try:
            convertida = parsedate_to_datetime(texto)
        except (TypeError, ValueError):
            try:
                convertida = datetime.fromisoformat(texto.replace("Z", "+00:00"))
            except ValueError:
                return None

        if convertida.tzinfo is None:
            return convertida.replace(tzinfo=UTC)
        return convertida.astimezone(UTC)

