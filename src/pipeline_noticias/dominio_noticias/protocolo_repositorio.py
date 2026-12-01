"""Protocolo abstrato da camada de persistência de notícias e metadados."""

from __future__ import annotations

from datetime import datetime
from typing import Protocol
from uuid import UUID

from pipeline_noticias.dominio_noticias.entidade_documento import EntidadeDocumento
from pipeline_noticias.dominio_noticias.entidade_extracao import EntidadeExtracao
from pipeline_noticias.dominio_noticias.entidade_feed import EntidadeFeed
from pipeline_noticias.dominio_noticias.entidade_noticia import EntidadeNoticia
from pipeline_noticias.dominio_noticias.entidade_versao import EntidadeVersao
from pipeline_noticias.dominio_noticias.enums_dominio import (
    EstadoDocumento,
    EstadoExtracao,
    NivelAutorizacao,
)


class ProtocoloRepositorio(Protocol):
    """Contrato estrutural para repositórios de notícias, feeds, versões e documentos."""

    def registrar_feed(
        self,
        *,
        codigo_feed: str,
        nome_feed: str,
        url_rss: str,
        nivel_autorizacao: NivelAutorizacao,
        ativo: bool,
        intervalo_segundos: int,
    ) -> EntidadeFeed:
        """Insere ou atualiza um feed RSS de forma idempotente."""

    def registrar_noticia_concorrente(
        self,
        *,
        feed_id: UUID,
        url_canonica: str,
        titulo: str,
        guid_rss: str | None = None,
        resumo_rss: str | None = None,
        publicada_em: datetime | None = None,
    ) -> tuple[EntidadeNoticia, bool]:
        """Executa upsert concorrente da notícia e garante o vínculo feed-notícia.

        Retorna a entidade persistida e um booleano indicando se a notícia foi criada agora.
        """

    def registrar_versao(
        self,
        *,
        noticia_id: UUID,
        hash_conteudo: str,
        nivel_autorizacao: NivelAutorizacao,
        contem_texto_integral: bool,
        titulo_normalizado: str,
        tamanho_caracteres: int,
    ) -> EntidadeVersao:
        """Registra uma versão imutável de conteúdo de forma idempotente por hash."""

    def registrar_extracao(
        self,
        *,
        noticia_id: UUID,
        estado: EstadoExtracao,
        codigo_http: int | None,
        tipo_conteudo: str | None,
        bytes_recebidos: int,
        duracao_ms: int,
        mensagem_erro: str | None = None,
    ) -> EntidadeExtracao:
        """Registra uma nova tentativa sequencial de extração HTTP."""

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
        """Registra metadados de um documento DOCX antes ou após upload ao RustFS."""

