"""Entidade de domínio representando uma decisão proposta por agente de diagnóstico."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.enums_dominio import EstadoDecisao
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class EntidadeDecisao:
    """Recomendação ou ação sujeita a aprovação humana e auditoria."""

    identificador: UUID
    incidente_id: UUID | None
    agente_origem: str
    acao_proposta: str
    exige_aprovacao_humana: bool
    estado: EstadoDecisao
    justificativa: str
    aprovador_humano: str | None
    decidida_em: datetime | None
    criado_em: datetime

    def __post_init__(self) -> None:
        """Garante rastreabilidade quando a decisão está aprovada."""
        if not self.agente_origem.strip() or not self.acao_proposta.strip():
            raise ErroValidacao("Agente de origem e ação proposta são obrigatórios.")
        if self.estado == EstadoDecisao.APROVADA and not (self.aprovador_humano or "").strip():
            raise ErroValidacao("Decisão aprovada exige identificação do aprovador humano.")

