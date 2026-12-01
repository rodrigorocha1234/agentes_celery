"""Entidade de domínio representando uma execução de coleta ou etapa do pipeline."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.enums_dominio import EstadoExecucao
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class EntidadeExecucao:
    """Rastreia uma execução agendada ou sob demanda no pipeline."""

    identificador: UUID
    etapa_pipeline: str
    feed_id: UUID | None
    correlacao_id: str
    estado: EstadoExecucao
    itens_processados: int
    itens_falha: int
    mensagem_resumo: str | None
    iniciada_em: datetime
    finalizada_em: datetime | None

    def __post_init__(self) -> None:
        """Valida contadores e identificadores de correlação."""
        if not self.etapa_pipeline.strip() or not self.correlacao_id.strip():
            raise ErroValidacao("Etapa do pipeline e correlacao_id são obrigatórios.")
        if self.itens_processados < 0 or self.itens_falha < 0:
            raise ErroValidacao("Contadores de itens processados e falhas devem ser >= 0.")

