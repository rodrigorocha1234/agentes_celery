"""Entidade de domínio representando uma tentativa de extração HTTP/HTML."""

from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime
from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.enums_dominio import EstadoExtracao
from pipeline_noticias.dominio_noticias.erros_dominio import ErroValidacao


@final
@dataclass(frozen=True, slots=True)
class EntidadeExtracao:
    """Registro auditável de tentativa de extração de uma notícia."""

    identificador: UUID
    noticia_id: UUID
    numero_tentativa: int
    estado: EstadoExtracao
    codigo_http: int | None
    tipo_conteudo: str | None
    bytes_recebidos: int
    duracao_ms: int
    mensagem_erro: str | None
    iniciada_em: datetime
    finalizada_em: datetime | None

    def __post_init__(self) -> None:
        """Valida métricas numéricas da tentativa de extração."""
        if self.numero_tentativa < 1:
            raise ErroValidacao("O número da tentativa deve ser maior ou igual a 1.")
        if self.bytes_recebidos < 0 or self.duracao_ms < 0:
            raise ErroValidacao("Bytes recebidos e duração em ms devem ser não negativos.")

