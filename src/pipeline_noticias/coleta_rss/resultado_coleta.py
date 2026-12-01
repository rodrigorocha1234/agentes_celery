"""Resumo imutável da execução de coleta de um feed RSS."""

from __future__ import annotations

from dataclasses import dataclass
from typing import final
from uuid import UUID


@final
@dataclass(frozen=True, slots=True)
class ResultadoColeta:
    """Métricas estruturadas retornadas após coletar um feed RSS."""

    codigo_feed: str
    execucao_id: UUID
    total_lidos: int
    novas_noticias: int
    noticias_duplicadas: int
    itens_invalidos: int
    sucesso: bool
    mensagem_erro: str | None = None

