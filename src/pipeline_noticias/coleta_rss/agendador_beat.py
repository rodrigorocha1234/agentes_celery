"""Configuração dinâmica do Celery Beat para múltiplos feeds YAML habilitados."""

from __future__ import annotations

from dataclasses import dataclass
from typing import final

from celery import Celery

from pipeline_noticias.configuracao_sistema.configuracao_pipeline import ConfiguracaoPipeline

NOME_TAREFA_COLETA_FEED = "pipeline_noticias.coletar_feed_rss"


@final
@dataclass(frozen=True, slots=True)
class EntradaAgendamento:
    """Representação tipada de uma entrada do agendamento Celery Beat."""

    nome_entrada: str
    nome_tarefa: str
    intervalo_segundos: float
    fila_destino: str
    codigo_feed: str

    def como_dicionario_beat(self) -> dict[str, object]:
        """Converte a entrada para o formato esperado por `celery.conf.beat_schedule`."""
        return {
            "task": self.nome_tarefa,
            "schedule": self.intervalo_segundos,
            "kwargs": {"codigo_feed": self.codigo_feed},
            "options": {"queue": self.fila_destino},
        }


@final
class AgendadorBeat:
    """Constrói o agendamento Celery Beat a partir de todos os feeds ativos no YAML."""

    def __init__(self, configuracao: ConfiguracaoPipeline) -> None:
        self._configuracao = configuracao

    def gerar_entradas(self) -> tuple[EntradaAgendamento, ...]:
        """Gera uma entrada de agendamento por feed ativo sem limite artificial único."""
        fila_descoberta = self._configuracao.filas.descoberta_rss
        return tuple(
            EntradaAgendamento(
                nome_entrada=f"coletar_feed_{feed.codigo_feed}",
                nome_tarefa=NOME_TAREFA_COLETA_FEED,
                intervalo_segundos=float(feed.intervalo_segundos),
                fila_destino=fila_descoberta,
                codigo_feed=feed.codigo_feed,
            )
            for feed in self._configuracao.feeds_ativos
        )

    def construir_beat_schedule(self) -> dict[str, dict[str, object]]:
        """Retorna o mapa completo pronto para `app.conf.beat_schedule`."""
        return {
            entrada.nome_entrada: entrada.como_dicionario_beat()
            for entrada in self.gerar_entradas()
        }

    def configurar_aplicacao_celery(
        self, broker_url: str, result_backend: str = "rpc://"
    ) -> Celery:
        """Cria e configura a instância Celery com timezone, fila e beat_schedule dinâmico."""
        aplicacao = Celery(
            "pipeline_noticias",
            broker=broker_url,
            backend=result_backend,
        )
        aplicacao.conf.update(
            timezone=self._configuracao.fuso_horario,
            enable_utc=True,
            task_serializer="json",
            accept_content=["json"],
            result_serializer="json",
            task_default_queue=self._configuracao.filas.descoberta_rss,
            task_routes={
                NOME_TAREFA_COLETA_FEED: {"queue": self._configuracao.filas.descoberta_rss},
            },
            beat_schedule=self.construir_beat_schedule(),
        )
        return aplicacao
