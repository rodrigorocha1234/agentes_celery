"""Extrator HTML baseado em BeautifulSoup com rigorosa política de direitos autorais."""

from __future__ import annotations

import hashlib
from datetime import UTC, datetime
from typing import final

from bs4 import BeautifulSoup, Tag

from pipeline_noticias.dominio_noticias.enums_dominio import NivelAutorizacao
from pipeline_noticias.dominio_noticias.erros_dominio import ErroExtracaoPermanente
from pipeline_noticias.extracao_web.cliente_http import RespostaHttp
from pipeline_noticias.extracao_web.resultado_extracao import ResultadoExtracao

LIMITE_RESUMO_EXTRAIDO = 500


@final
class ExtratorHtml:
    """Extrai metadados estruturados e, somente se autorizado, texto integral limpo."""

    def extrair(
        self,
        resposta: RespostaHttp,
        nivel_autorizacao: NivelAutorizacao,
    ) -> ResultadoExtracao:
        """Interpreta o HTML em memória aplicando a política de autorização do feed."""
        if not resposta.conteudo_bytes.strip():
            raise ErroExtracaoPermanente("Documento HTML vazio recebido na extração.")

        texto_html = resposta.conteudo_bytes.decode("utf-8", errors="replace")
        sopa = BeautifulSoup(texto_html, "html.parser")

        if sopa.find("html") is None and sopa.find("body") is None and sopa.find("title") is None:
            raise ErroExtracaoPermanente(
                "HTML malformado ou sem estrutura mínima reconhecível (html/body/title)."
            )

        titulo = self._extrair_titulo(sopa)
        if not titulo:
            raise ErroExtracaoPermanente("Não foi possível extrair título válido do HTML.")

        resumo = self._extrair_resumo(sopa)
        autor = self._extrair_meta(sopa, "name", "author")
        url_canonica_pagina = self._extrair_canonical(sopa)
        publicada_em = self._extrair_data_publicacao(sopa)

        if nivel_autorizacao == NivelAutorizacao.TEXTO_INTEGRAL_AUTORIZADO:
            texto_permitido = self._extrair_texto_integral(sopa)
            if not texto_permitido:
                raise ErroExtracaoPermanente(
                    "Página autorizada sem parágrafos de conteúdo extraíveis."
                )
            contem_texto_integral = True
            base_hash = f"{titulo}\n{texto_permitido}"
        else:
            texto_permitido = None
            contem_texto_integral = False
            base_hash = f"{titulo}\n{resumo or ''}\n{resposta.url_final}"

        hash_conteudo = hashlib.sha256(base_hash.encode("utf-8")).hexdigest()

        return ResultadoExtracao(
            url_requisitada=resposta.url_requisitada,
            url_final=resposta.url_final,
            codigo_http=resposta.codigo_http,
            tipo_conteudo=resposta.tipo_conteudo,
            bytes_recebidos=len(resposta.conteudo_bytes),
            duracao_ms=resposta.duracao_ms,
            titulo=titulo,
            resumo=resumo,
            autor=autor,
            publicada_em=publicada_em,
            url_canonica_pagina=url_canonica_pagina,
            nivel_autorizacao=nivel_autorizacao,
            contem_texto_integral=contem_texto_integral,
            texto_permitido=texto_permitido,
            hash_conteudo=hash_conteudo,
            extraido_em=datetime.now(UTC),
        )

    def _extrair_titulo(self, sopa: BeautifulSoup) -> str | None:
        og_title = self._extrair_meta(sopa, "property", "og:title")
        if og_title:
            return og_title

        h1 = sopa.find("h1")
        if isinstance(h1, Tag):
            texto_h1 = " ".join(h1.get_text(" ", strip=True).split())
            if texto_h1:
                return texto_h1

        tag_title = sopa.find("title")
        if isinstance(tag_title, Tag):
            texto_title = " ".join(tag_title.get_text(" ", strip=True).split())
            if texto_title:
                return texto_title
        return None

    def _extrair_resumo(self, sopa: BeautifulSoup) -> str | None:
        bruto = self._extrair_meta(sopa, "property", "og:description") or self._extrair_meta(
            sopa, "name", "description"
        )
        if not bruto:
            return None
        return bruto[:LIMITE_RESUMO_EXTRAIDO]

    @staticmethod
    def _extrair_meta(sopa: BeautifulSoup, atributo: str, valor: str) -> str | None:
        tag = sopa.find("meta", attrs={atributo: valor})
        if not isinstance(tag, Tag):
            return None
        conteudo = tag.get("content")
        if not isinstance(conteudo, str):
            return None
        normalizado = " ".join(conteudo.split())
        return normalizado if normalizado else None

    @staticmethod
    def _extrair_canonical(sopa: BeautifulSoup) -> str | None:
        tag = sopa.find("link", attrs={"rel": "canonical"})
        if not isinstance(tag, Tag):
            return None
        href = tag.get("href")
        if not isinstance(href, str):
            return None
        limpo = href.strip()
        return limpo if limpo else None

    def _extrair_data_publicacao(self, sopa: BeautifulSoup) -> datetime | None:
        texto_data = self._extrair_meta(sopa, "property", "article:published_time")
        if not texto_data:
            return None
        try:
            convertida = datetime.fromisoformat(texto_data.replace("Z", "+00:00"))
        except ValueError:
            return None
        if convertida.tzinfo is None:
            return convertida.replace(tzinfo=UTC)
        return convertida.astimezone(UTC)

    @staticmethod
    def _extrair_texto_integral(sopa: BeautifulSoup) -> str | None:
        container = sopa.find("article")
        alvo: BeautifulSoup | Tag = container if isinstance(container, Tag) else sopa
        paragrafos: list[str] = []
        for tag_p in alvo.find_all("p"):
            if not isinstance(tag_p, Tag):
                continue
            texto = " ".join(tag_p.get_text(" ", strip=True).split())
            if texto:
                paragrafos.append(texto)
        if not paragrafos:
            return None
        return "\n\n".join(paragrafos)

