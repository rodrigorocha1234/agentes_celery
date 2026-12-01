"""Entidade de domínio representando um incidente operacional detectado."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.enums_dominio import EstadoIncidente
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class EntidadeIncidente:
    """Incidente de consistência, extração ou armazenamento para diagnóstico."""

    identificador: UUID
    tipo_incidente: str
    severidade: str
    estado: EstadoIncidente
    noticia_id: UUID | None
    documento_id: UUID | None
    descricao: str
    detalhes_json: dict[str, str | int | float | bool | None]
    aberto_em: datetime
    resolvido_em: datetime | None

    def __post_init__(self) -> None:
        """Valida campos obrigatórios e severidade permitida."""
        if not self.tipo_incidente.strip() or not self.descricao.strip():
            raise ErroValidacao("Tipo e descrição do incidente são obrigatórios.")
        if self.severidade not in {"baixa", "media", "alta", "critica"}:
            raise ErroValidacao(f"Severidade inválida para incidente: {self.severidade!r}")

