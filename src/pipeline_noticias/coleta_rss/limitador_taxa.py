"""Limitador de taxa por hostname para coleta HTTP responsável."""

from __future__ import annotations

import threading
import time
from collections.abc import Callable
from typing import final

from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
class LimitadorTaxa:
    """Garante intervalo mínimo entre requisições consecutivas para um mesmo hostname."""

    def __init__(
        self,
        intervalo_minimo_segundos: float = 1.0,
        relogio: Callable[[], float] | None = None,
        esperar: Callable[[float], None] | None = None,
    ) -> None:
        if intervalo_minimo_segundos < 0.0:
            raise ErroValidacao("O intervalo mínimo de rate limiting deve ser >= 0.")
        self._intervalo_minimo = intervalo_minimo_segundos
        self._relogio: Callable[[], float] = time.monotonic if relogio is None else relogio
        self._esperar: Callable[[float], None] = time.sleep if esperar is None else esperar
        self._ultimo_acesso: dict[str, float] = {}
        self._trava = threading.Lock()

    @property
    def intervalo_minimo_segundos(self) -> float:
        """Retorna o intervalo mínimo configurado entre requisições ao mesmo host."""
        return self._intervalo_minimo

    def aguardar_permissao(self, hostname: str) -> float:
        """Aguarda o tempo restante necessário para o hostname e retorna segundos aguardados."""
        host_normalizado = hostname.strip().lower()
        if not host_normalizado:
            raise ErroValidacao("Hostname obrigatório para controle de taxa.")

        with self._trava:
            agora = self._relogio()
            ultimo = self._ultimo_acesso.get(host_normalizado)
            espera = 0.0
            if ultimo is not None:
                decorrido = agora - ultimo
                if decorrido < self._intervalo_minimo:
                    espera = self._intervalo_minimo - decorrido
                    self._esperar(espera)
                    agora = self._relogio()
            self._ultimo_acesso[host_normalizado] = agora
            return espera

