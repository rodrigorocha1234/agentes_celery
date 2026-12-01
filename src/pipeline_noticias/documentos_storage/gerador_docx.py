"""Gerador de documentos DOCX em memória com chave determinística S3."""

from __future__ import annotations

import hashlib
import io
from dataclasses import dataclass
from typing import final

from docx import Document

from pipeline_noticias.documentos_storage.dados_documento import DadosDocumento
from pipeline_noticias.dominio_noticias.enums_dominio import NivelAutorizacao


@final
@dataclass(frozen=True, slots=True)
class DocumentoMemoria:
    """Artefato DOCX mantido exclusivamente em memória com integridade SHA-256."""

    chave_objeto: str
    conteudo_bytes: bytes
    checksum_sha256: str
    tamanho_bytes: int


@final
class GeradorDocx:
    """Constrói arquivos `.docx` em `io.BytesIO` respeitando a política de conteúdo autorizado."""

    def __init__(self, prefixo_objetos: str = "documentos") -> None:
        self._prefixo = prefixo_objetos.strip("/")

    def construir_chave_objeto(self, dados: DadosDocumento) -> str:
        """Gera chave S3 determinística por feed, notícia, versão e prefixo do hash."""
        feed_seguro = dados.codigo_feed.strip().lower()
        return (
            f"{self._prefixo}/{feed_seguro}/{dados.noticia_id}/"
            f"v{dados.numero_versao:04d}-{dados.hash_conteudo[:16]}.docx"
        )

    def gerar_em_memoria(self, dados: DadosDocumento) -> DocumentoMemoria:
        """Cria documento DOCX estruturado em memória, sem qualquer escrita em disco local."""
        documento = Document()

        documento.core_properties.title = dados.titulo
        documento.core_properties.author = dados.autor or dados.nome_fonte
        documento.core_properties.comments = (
            f"noticia_id={dados.noticia_id}; versao={dados.numero_versao}; "
            f"autorizacao={dados.nivel_autorizacao.value}"
        )

        documento.add_heading(dados.titulo, level=1)

        tabela = documento.add_table(rows=0, cols=2)
        metadados: tuple[tuple[str, str], ...] = (
            ("Fonte", dados.nome_fonte),
            ("Feed", dados.codigo_feed),
            ("URL Canônica", dados.url_canonica),
            ("Autor", dados.autor or "Não informado"),
            (
                "Publicado em (UTC)",
                dados.publicada_em.isoformat() if dados.publicada_em else "Não informado",
            ),
            ("Extraído em (UTC)", dados.extraido_em.isoformat()),
            ("Versão", str(dados.numero_versao)),
            ("Política de Conteúdo", dados.nivel_autorizacao.value),
            ("Hash de Conteúdo (SHA-256)", dados.hash_conteudo),
        )
        for rotulo, valor in metadados:
            celulas = tabela.add_row().cells
            celulas[0].text = rotulo
            celulas[1].text = valor

        if dados.resumo:
            documento.add_heading("Resumo / Trecho Permitido", level=2)
            documento.add_paragraph(dados.resumo)

        if (
            dados.nivel_autorizacao == NivelAutorizacao.TEXTO_INTEGRAL_AUTORIZADO
            and dados.texto_autorizado
        ):
            documento.add_heading("Conteúdo Autorizado", level=2)
            for paragrafo in dados.texto_autorizado.split("\n\n"):
                texto_limpo = paragrafo.strip()
                if texto_limpo:
                    documento.add_paragraph(texto_limpo)
        else:
            documento.add_heading("Nota de Conformidade", level=2)
            documento.add_paragraph(
                "Documento gerado em modo somente metadados: texto integral não incluído "
                "por ausência de autorização expressa de reprodução."
            )

        buffer_memoria = io.BytesIO()
        documento.save(buffer_memoria)
        conteudo_bytes = buffer_memoria.getvalue()
        checksum_sha256 = hashlib.sha256(conteudo_bytes).hexdigest()

        return DocumentoMemoria(
            chave_objeto=self.construir_chave_objeto(dados),
            conteudo_bytes=conteudo_bytes,
            checksum_sha256=checksum_sha256,
            tamanho_bytes=len(conteudo_bytes),
        )

