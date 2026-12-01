"""Serviço de geração DOCX em memória, upload confirmado no RustFS e reconciliação."""

from __future__ import annotations

from typing import Protocol, final
from uuid import UUID

from pipeline_noticias.coleta_rss.servico_coleta import ProtocoloGovernanca
from pipeline_noticias.documentos_storage.cliente_rustfs import ProtocoloStorage
from pipeline_noticias.documentos_storage.dados_documento import DadosDocumento
from pipeline_noticias.documentos_storage.gerador_docx import GeradorDocx
from pipeline_noticias.dominio_noticias.entidade_documento import EntidadeDocumento
from pipeline_noticias.dominio_noticias.enums_dominio import EstadoDocumento
from pipeline_noticias.dominio_noticias.erros_dominio import ErroArmazenamento


class ProtocoloRepositorioDocumentos(Protocol):
    """Contrato de persistência de documentos DOCX no PostgreSQL."""

    def registrar_documento(
        self,
        *,
        noticia_id: UUID,
        versao_id: UUID,
        bucket_s3: str,
        chave_objeto: str,
        checksum_sha256: str,
        tamanho_bytes: int,
        estado: EstadoDocumento = EstadoDocumento.PENDENTE_UPLOAD,
    ) -> EntidadeDocumento:
        """Registra metadados do documento antes do upload."""

    def confirmar_documento_armazenado(
        self,
        *,
        documento_id: UUID,
        etag_s3: str,
        tamanho_bytes: int,
    ) -> EntidadeDocumento:
        """Marca documento como ARMAZENADO somente após confirmação de metadados no RustFS."""


@final
class ServicoDocumentos:
    """Orquestra persistência em duas fases (DB -> RustFS -> head_object -> DB) e reconciliação."""

    def __init__(
        self,
        gerador_docx: GeradorDocx,
        cliente_storage: ProtocoloStorage,
        repositorio_documentos: ProtocoloRepositorioDocumentos,
        repositorio_governanca: ProtocoloGovernanca,
    ) -> None:
        self._gerador = gerador_docx
        self._storage = cliente_storage
        self._repo_docs = repositorio_documentos
        self._repo_gov = repositorio_governanca

    def gerar_e_armazenar(
        self,
        dados: DadosDocumento,
        *,
        correlacao_id: str,
    ) -> EntidadeDocumento:
        """Gera DOCX em memória, envia ao RustFS, confirma integridade e commita estado."""
        documento_memoria = self._gerador.gerar_em_memoria(dados)

        registro = self._repo_docs.registrar_documento(
            noticia_id=dados.noticia_id,
            versao_id=dados.versao_id,
            bucket_s3=self._storage.bucket_documentos,
            chave_objeto=documento_memoria.chave_objeto,
            checksum_sha256=documento_memoria.checksum_sha256,
            tamanho_bytes=documento_memoria.tamanho_bytes,
            estado=EstadoDocumento.PENDENTE_UPLOAD,
        )

        if registro.estado == EstadoDocumento.ARMAZENADO:
            return registro

        try:
            confirmado = self._storage.enviar_e_confirmar(
                chave_objeto=documento_memoria.chave_objeto,
                conteudo_bytes=documento_memoria.conteudo_bytes,
                checksum_sha256=documento_memoria.checksum_sha256,
                metadados_extras={
                    "noticia-id": str(dados.noticia_id),
                    "versao-id": str(dados.versao_id),
                    "codigo-feed": dados.codigo_feed,
                },
            )
        except ErroArmazenamento as erro:
            self._repo_gov.registrar_incidente(
                tipo_incidente="falha_upload_rustfs",
                severidade="alta",
                descricao=f"Falha ao enviar/confirmar DOCX no RustFS: {erro}",
                noticia_id=dados.noticia_id,
                documento_id=registro.identificador,
                detalhes_json={
                    "chave_objeto": documento_memoria.chave_objeto,
                    "correlacao_id": correlacao_id,
                },
            )
            raise

        armazenado = self._repo_docs.confirmar_documento_armazenado(
            documento_id=registro.identificador,
            etag_s3=confirmado.etag_s3,
            tamanho_bytes=confirmado.tamanho_bytes,
        )
        self._repo_gov.registrar_auditoria(
            ator="servico_documentos",
            acao="armazenar_documento_docx",
            entidade_tipo="documento_docx",
            entidade_id=str(armazenado.identificador),
            correlacao_id=correlacao_id,
            dados_evento={
                "bucket_s3": armazenado.bucket_s3,
                "chave_objeto": armazenado.chave_objeto,
                "tamanho_bytes": armazenado.tamanho_bytes,
            },
        )
        return armazenado

    def reconciliar_documento(
        self,
        documento_pendente: EntidadeDocumento,
        *,
        correlacao_id: str,
        dados_regeracao: DadosDocumento | None = None,
    ) -> EntidadeDocumento:
        """Reconcilia crash entre upload ao RustFS e commit no PostgreSQL.

        Se o objeto já existir íntegro no RustFS, conclui o commit no PostgreSQL sem reupload.
        Se estiver ausente ou divergente e `dados_regeracao` for fornecido, regera em memória
        e reenvia; caso contrário, abre incidente de divergência DB <-> RustFS.
        """
        if documento_pendente.estado == EstadoDocumento.ARMAZENADO:
            return documento_pendente

        metadados = self._storage.consultar_metadados(documento_pendente.chave_objeto)
        if metadados is not None:
            tamanho_ok = metadados.tamanho_bytes == documento_pendente.tamanho_bytes
            checksum_ok = (
                metadados.checksum_sha256 is None
                or metadados.checksum_sha256 == documento_pendente.checksum_sha256
            )
            if tamanho_ok and checksum_ok:
                confirmado = self._repo_docs.confirmar_documento_armazenado(
                    documento_id=documento_pendente.identificador,
                    etag_s3=metadados.etag_s3,
                    tamanho_bytes=metadados.tamanho_bytes,
                )
                self._repo_gov.registrar_auditoria(
                    ator="reconciliador_storage",
                    acao="reconciliar_commit_documento",
                    entidade_tipo="documento_docx",
                    entidade_id=str(confirmado.identificador),
                    correlacao_id=correlacao_id,
                    dados_evento={"chave_objeto": confirmado.chave_objeto},
                )
                return confirmado

        if dados_regeracao is not None:
            return self.gerar_e_armazenar(dados_regeracao, correlacao_id=correlacao_id)

        self._repo_gov.registrar_incidente(
            tipo_incidente="divergencia_db_rustfs",
            severidade="alta",
            descricao=(
                f"Objeto {documento_pendente.chave_objeto!r} ausente ou divergente no RustFS "
                f"sem dados de regeração disponíveis."
            ),
            noticia_id=documento_pendente.noticia_id,
            documento_id=documento_pendente.identificador,
            detalhes_json={
                "chave_objeto": documento_pendente.chave_objeto,
                "correlacao_id": correlacao_id,
            },
        )
        raise ErroArmazenamento(
            f"Reconciliação falhou: objeto {documento_pendente.chave_objeto!r} ausente/divergente."
        )

