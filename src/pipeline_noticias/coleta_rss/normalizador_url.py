"""Normalizador de URL canônica com validação de allowlist de hostnames."""

from __future__ import annotations

from typing import final
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao

PARAMETROS_RASTREAMENTO: frozenset[str] = frozenset(
    {
        "fbclid",
        "gclid",
        "mc_cid",
        "mc_eid",
        "ref",
        "utm_campaign",
        "utm_content",
        "utm_id",
        "utm_medium",
        "utm_source",
        "utm_term",
    }
)


@final
class NormalizadorUrl:
    """Padroniza URLs para deduplicação determinística e valida domínios permitidos."""

    def normalizar(
        self,
        url_bruta: str,
        hostnames_permitidos: tuple[str, ...],
    ) -> str:
        """Normaliza esquema, host, caminho e query params removendo rastreadores."""
        url_limpa = url_bruta.strip()
        if not url_limpa:
            raise ErroValidacao("A URL não pode ser vazia.")

        partes = urlsplit(url_limpa)
        esquema = partes.scheme.lower()
        if esquema != "https":
            raise ErroValidacao(f"Esquema não permitido para URL canônica: {esquema!r}")

        hostname = (partes.hostname or "").lower()
        if not hostname:
            raise ErroValidacao(f"URL sem hostname válido: {url_limpa!r}")

        permitidos = {host.strip().lower() for host in hostnames_permitidos if host.strip()}
        if hostname not in permitidos:
            raise ErroValidacao(
                f"Hostname {hostname!r} fora da allowlist permitida ({sorted(permitidos)})."
            )

        porta = partes.port
        netloc = hostname if porta in (None, 443) else f"{hostname}:{porta}"

        caminho = partes.path or "/"
        if caminho != "/" and caminho.endswith("/"):
            caminho = caminho.rstrip("/")

        pares_filtrados = [
            (chave, valor)
            for chave, valor in parse_qsl(partes.query, keep_blank_values=False)
            if chave.lower() not in PARAMETROS_RASTREAMENTO
            and not chave.lower().startswith("utm_")
        ]
        pares_filtrados.sort(key=lambda item: (item[0], item[1]))
        query_normalizada = urlencode(pares_filtrados)

        return urlunsplit(("https", netloc, caminho, query_normalizada, ""))

