"""Avaliador de diretivas `robots.txt` usando `urllib.robotparser`."""

from __future__ import annotations

from collections.abc import Callable
from typing import final
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from pipeline_noticias.dominio_noticias.erros_dominio import ErroAcessoBloqueado


@final
class PoliticaRobots:
    """Verifica permissão de acesso em `robots.txt` por origem com cache em memória."""

    def __init__(
        self,
        user_agent: str = "AgentesCeleryBot/0.1",
        carregador_robots: Callable[[str], str | None] | None = None,
    ) -> None:
        self._user_agent = user_agent
        self._carregador_robots = carregador_robots
        self._cache_parsers: dict[str, RobotFileParser | None] = {}

    def registrar_robots_manual(self, origem: str, conteudo_robots: str) -> None:
        """Registra conteúdo de `robots.txt` em memória para uma origem (ex.: `https://host`)."""
        parser = RobotFileParser()
        parser.parse(conteudo_robots.splitlines())
        self._cache_parsers[origem.rstrip("/").lower()] = parser

    def verificar_permissao(self, url: str) -> None:
        """Lança `ErroAcessoBloqueado` se a URL for proibida pelo `robots.txt` da origem."""
        partes = urlsplit(url)
        origem = f"{partes.scheme.lower()}://{partes.netloc.lower()}"

        if origem not in self._cache_parsers:
            self._cache_parsers[origem] = self._carregar_parser(origem)

        parser = self._cache_parsers[origem]
        if parser is None:
            return

        if not parser.can_fetch(self._user_agent, url):
            raise ErroAcessoBloqueado(
                f"Acesso negado por robots.txt para {url} (User-Agent: {self._user_agent}).",
                por_robots=True,
            )

    def _carregar_parser(self, origem: str) -> RobotFileParser | None:
        if self._carregador_robots is None:
            return None
        conteudo = self._carregador_robots(f"{origem}/robots.txt")
        if conteudo is None:
            return None
        parser = RobotFileParser()
        parser.parse(conteudo.splitlines())
        return parser

