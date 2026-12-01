"""Entidade de domínio representando um evento imutável da trilha de auditoria."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class EntidadeAuditoria:
    """Registro append-only de eventos relevantes de governança e pipeline."""

    identificador: UUID
    ator: str
    acao: str
    entidade_tipo: str
    entidade_id: str
    correlacao_id: str
    dados_evento: dict[str, str | int | float | bool | None]
    registrado_em: datetime

    def __post_init__(self) -> None:
        """Valida campos obrigatórios de rastreabilidade."""
        if not self.ator.strip() or not self.acao.strip():
            raise ErroValidacao("Ator e ação são obrigatórios no evento de auditoria.")
        if not self.entidade_tipo.strip() or not self.entidade_id.strip():
            raise ErroValidacao("Tipo e identificador da entidade auditada são obrigatórios.")

