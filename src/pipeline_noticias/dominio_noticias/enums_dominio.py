"""Enumerações oficiais de estado e autorização do domínio."""

from __future__ import annotations

from enum import StrEnum


class NivelAutorizacao(StrEnum):
    """Define o escopo legal autorizado para persistência de conteúdo."""

    SOMENTE_METADADOS = "somente_metadados"
    TEXTO_INTEGRAL_AUTORIZADO = "texto_integral_autorizado"


class EstadoNoticia(StrEnum):
    """Ciclo de vida de uma notícia descoberta via RSS."""

    DESCOBERTA = "descoberta"
    EXTRAINDO = "extraindo"
    EXTRAIDA = "extraida"
    VALIDADA = "validada"
    DOCUMENTO_PENDENTE = "documento_pendente"
    ARMAZENADA = "armazenada"
    FALHA_TRANSITORIA = "falha_transitoria"
    FALHA_PERMANENTE = "falha_permanente"
    BLOQUEADA_POLITICA = "bloqueada_politica"


class EstadoExtracao(StrEnum):
    """Resultado de uma tentativa de extração HTTP/HTML."""

    PENDENTE = "pendente"
    SUCESSO = "sucesso"
    BLOQUEADA_HTTP = "bloqueada_http"
    BLOQUEADA_ROBOTS = "bloqueada_robots"
    ERRO_TRANSITORIO = "erro_transitorio"
    ERRO_PERMANENTE = "erro_permanente"


class EstadoDocumento(StrEnum):
    """Ciclo de vida de um documento DOCX no RustFS."""

    PENDENTE_UPLOAD = "pendente_upload"
    ENVIADO_NAO_CONFIRMADO = "enviado_nao_confirmado"
    ARMAZENADO = "armazenado"
    DIVERGENTE = "divergente"
    FALHA = "falha"


class EstadoExecucao(StrEnum):
    """Ciclo de vida de uma execução de coleta ou etapa do pipeline."""

    INICIADA = "iniciada"
    CONCLUIDA = "concluida"
    FALHA = "falha"
    CANCELADA = "cancelada"


class EstadoIncidente(StrEnum):
    """Ciclo de vida de um incidente operacional."""

    ABERTO = "aberto"
    EM_ANALISE = "em_analise"
    AGUARDANDO_APROVACAO = "aguardando_aprovacao"
    RESOLVIDO = "resolvido"
    DESCARTADO = "descartado"


class EstadoDecisao(StrEnum):
    """Estado de uma decisão proposta por agente de diagnóstico."""

    PROPOSTA = "proposta"
    AGUARDANDO_APROVACAO = "aguardando_aprovacao"
    APROVADA = "aprovada"
    REJEITADA = "rejeitada"
    EXECUTADA = "executada"

