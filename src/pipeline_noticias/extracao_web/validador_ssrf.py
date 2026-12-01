"""Validador de URL, allowlist de hostnames e resolução DNS/IP contra SSRF."""

from __future__ import annotations

import ipaddress
import socket
from collections.abc import Callable, Sequence
from typing import final
from urllib.parse import urlsplit

from pipeline_noticias.dominio_noticias.erros_dominio import ErroSegurancaHttp


def _resolver_dns_padrao(hostname: str) -> tuple[str, ...]:
    """Resolve endereços IPv4 e IPv6 via biblioteca padrão `socket`."""
    try:
        resultados = socket.getaddrinfo(hostname, None, type=socket.SOCK_STREAM)
    except OSError as erro:
        raise ErroSegurancaHttp(f"Falha ao resolver DNS para {hostname!r}: {erro}") from erro

    enderecos: list[str] = []
    for item in resultados:
        sockaddr = item[4]
        ip_texto = str(sockaddr[0])
        if ip_texto not in enderecos:
            enderecos.append(ip_texto)
    return tuple(enderecos)


@final
class ValidadorSsrf:
    """Impede requisições para esquemas inseguros, hosts fora da allowlist ou IPs não públicos."""

    def __init__(
        self,
        resolvedor_dns: Callable[[str], Sequence[str]] | None = None,
    ) -> None:
        self._resolvedor_dns: Callable[[str], Sequence[str]] = (
            _resolver_dns_padrao if resolvedor_dns is None else resolvedor_dns
        )

    def validar_destino(
        self,
        url: str,
        hostnames_permitidos: tuple[str, ...],
    ) -> tuple[str, tuple[str, ...]]:
        """Valida URL, allowlist e IPs resolvidos, retornando `(hostname, ips_publicos)`."""
        url_limpa = url.strip()
        if not url_limpa:
            raise ErroSegurancaHttp("URL de destino vazia.")

        partes = urlsplit(url_limpa)
        if partes.scheme.lower() != "https":
            raise ErroSegurancaHttp(
                f"Esquema não permitido ({partes.scheme!r}); apenas HTTPS é aceito."
            )

        if partes.username or partes.password:
            raise ErroSegurancaHttp("Credenciais embutidas na URL são proibidas.")

        hostname = (partes.hostname or "").strip().lower()
        if not hostname:
            raise ErroSegurancaHttp(f"Hostname ausente na URL: {url_limpa!r}")

        if self._eh_ip_literal(hostname):
            raise ErroSegurancaHttp(f"Acesso direto por IP literal é proibido: {hostname!r}")

        allowlist = {item.strip().lower() for item in hostnames_permitidos if item.strip()}
        if hostname not in allowlist:
            raise ErroSegurancaHttp(
                f"Hostname {hostname!r} fora da allowlist permitida ({sorted(allowlist)})."
            )

        if partes.port not in (None, 443):
            raise ErroSegurancaHttp(f"Porta não permitida para extração HTTPS: {partes.port}")

        ips_resolvidos = tuple(self._resolvedor_dns(hostname))
        if not ips_resolvidos:
            raise ErroSegurancaHttp(f"Nenhum endereço IP resolvido para {hostname!r}.")

        for ip_texto in ips_resolvidos:
            self._validar_ip_publico(ip_texto, hostname)

        return hostname, ips_resolvidos

    @staticmethod
    def _eh_ip_literal(hostname: str) -> bool:
        try:
            ipaddress.ip_address(hostname)
            return True
        except ValueError:
            return False

    @staticmethod
    def _validar_ip_publico(ip_texto: str, hostname: str) -> None:
        try:
            endereco = ipaddress.ip_address(ip_texto)
        except ValueError as erro:
            raise ErroSegurancaHttp(
                f"Endereço IP inválido ({ip_texto!r}) retornado pelo DNS de {hostname!r}."
            ) from erro

        if (
            not endereco.is_global
            or endereco.is_private
            or endereco.is_loopback
            or endereco.is_link_local
            or endereco.is_multicast
            or endereco.is_reserved
            or endereco.is_unspecified
        ):
            raise ErroSegurancaHttp(
                f"Bloqueio SSRF: {hostname!r} resolveu para endereço não público ({ip_texto})."
            )

