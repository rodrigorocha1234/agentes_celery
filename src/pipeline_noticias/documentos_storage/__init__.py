"""Exportações públicas do subpacote de geração DOCX em memória e RustFS."""

from __future__ import annotations

from pipeline_noticias.documentos_storage.cliente_rustfs import (
    ClienteRustfs,
    MetadadosObjeto,
    ProtocoloStorage,
)
from pipeline_noticias.documentos_storage.dados_documento import DadosDocumento
from pipeline_noticias.documentos_storage.gerador_docx import DocumentoMemoria, GeradorDocx
from pipeline_noticias.documentos_storage.servico_documentos import (
    ProtocoloRepositorioDocumentos,
    ServicoDocumentos,
)

__all__ = [
    "ClienteRustfs",
    "DadosDocumento",
    "DocumentoMemoria",
    "GeradorDocx",
    "MetadadosObjeto",
    "ProtocoloRepositorioDocumentos",
    "ProtocoloStorage",
    "ServicoDocumentos",
]

