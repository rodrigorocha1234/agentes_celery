"""Exportações públicas do subpacote de domínio."""

from __future__ import annotations

from pipeline_noticias.dominio_noticias.entidade_auditoria import EntidadeAuditoria
from pipeline_noticias.dominio_noticias.entidade_decisao import EntidadeDecisao
from pipeline_noticias.dominio_noticias.entidade_documento import EntidadeDocumento
from pipeline_noticias.dominio_noticias.entidade_execucao import EntidadeExecucao
from pipeline_noticias.dominio_noticias.entidade_extracao import EntidadeExtracao
from pipeline_noticias.dominio_noticias.entidade_feed import EntidadeFeed
from pipeline_noticias.dominio_noticias.entidade_incidente import EntidadeIncidente
from pipeline_noticias.dominio_noticias.entidade_noticia import EntidadeNoticia
from pipeline_noticias.dominio_noticias.entidade_versao import EntidadeVersao
from pipeline_noticias.dominio_noticias.enums_dominio import (
    EstadoDecisao,
    EstadoDocumento,
    EstadoExecucao,
    EstadoExtracao,
    EstadoIncidente,
    EstadoNoticia,
    NivelAutorizacao,
)
from pipeline_noticias.dominio_noticias.erros_dominio import (
    ErroAcessoBloqueado,
    ErroArmazenamento,
    ErroColetaRss,
    ErroConcorrencia,
    ErroConfiguracao,
    ErroDominio,
    ErroExtracaoPermanente,
    ErroExtracaoTransitorio,
    ErroPersistencia,
    ErroRegistroInexistente,
    ErroSegurancaHttp,
    ErroValidacao,
)
from pipeline_noticias.dominio_noticias.protocolo_repositorio import ProtocoloRepositorio

__all__ = [
    "EntidadeAuditoria",
    "EntidadeDecisao",
    "EntidadeDocumento",
    "EntidadeExecucao",
    "EntidadeExtracao",
    "EntidadeFeed",
    "EntidadeIncidente",
    "EntidadeNoticia",
    "EntidadeVersao",
    "ErroAcessoBloqueado",
    "ErroArmazenamento",
    "ErroColetaRss",
    "ErroConcorrencia",
    "ErroConfiguracao",
    "ErroDominio",
    "ErroExtracaoPermanente",
    "ErroExtracaoTransitorio",
    "ErroPersistencia",
    "ErroRegistroInexistente",
    "ErroSegurancaHttp",
    "ErroValidacao",
    "EstadoDecisao",
    "EstadoDocumento",
    "EstadoExecucao",
    "EstadoExtracao",
    "EstadoIncidente",
    "EstadoNoticia",
    "NivelAutorizacao",
    "ProtocoloRepositorio",
]

