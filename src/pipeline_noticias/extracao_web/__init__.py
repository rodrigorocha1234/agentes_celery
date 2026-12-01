"""Exportações públicas do subpacote de extração web segura."""

from __future__ import annotations

from pipeline_noticias.extracao_web.cliente_http import ClienteHttp, RespostaHttp
from pipeline_noticias.extracao_web.extrator_html import ExtratorHtml
from pipeline_noticias.extracao_web.politica_robots import PoliticaRobots
from pipeline_noticias.extracao_web.resultado_extracao import ResultadoExtracao
from pipeline_noticias.extracao_web.servico_extracao import ServicoExtracao
from pipeline_noticias.extracao_web.validador_ssrf import ValidadorSsrf

__all__ = [
    "ClienteHttp",
    "ExtratorHtml",
    "PoliticaRobots",
    "RespostaHttp",
    "ResultadoExtracao",
    "ServicoExtracao",
    "ValidadorSsrf",
]

