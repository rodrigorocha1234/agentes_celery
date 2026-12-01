"""Repositório transacional PostgreSQL para feeds, notícias, versões, extrações e documentos."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.orm import Session

from pipeline_noticias.banco_dados.sessao_banco import GerenciadorSessao
from pipeline_noticias.banco_dados.tabela_documento import TabelaDocumento
from pipeline_noticias.banco_dados.tabela_extracao import TabelaExtracao
from pipeline_noticias.banco_dados.tabela_feed import TabelaFeed
from pipeline_noticias.banco_dados.tabela_noticia import TabelaNoticia
from pipeline_noticias.banco_dados.tabela_versao import TabelaVersao
from pipeline_noticias.banco_dados.tabela_vinculo import TabelaVinculo
from pipeline_noticias.dominio_noticias.entidade_documento import EntidadeDocumento
from pipeline_noticias.dominio_noticias.entidade_extracao import EntidadeExtracao
from pipeline_noticias.dominio_noticias.entidade_feed import EntidadeFeed
from pipeline_noticias.dominio_noticias.entidade_noticia import EntidadeNoticia
from pipeline_noticias.dominio_noticias.entidade_versao import EntidadeVersao
from pipeline_noticias.dominio_noticias.enums_dominio import (
    EstadoDocumento,
    EstadoExtracao,
    EstadoNoticia,
    NivelAutorizacao,
)
from pipeline_noticias.dominio_noticias.erros_dominio import (
    ErroRegistroInexistente,
    ErroValidacao,
)


@final
class RepositorioNoticias:
    """Implementa persistência idempotente e segura sob concorrência no PostgreSQL."""

    def __init__(self, gerenciador_sessao: GerenciadorSessao) -> None:
        self._gerenciador = gerenciador_sessao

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
        """Executa upsert idempotente de um feed RSS por `codigo_feed`."""
        agora = datetime.now(UTC)
        with self._gerenciador.abrir_sessao() as sessao:
            instrucao = (
                pg_insert(TabelaFeed)
                .values(
                    codigo_feed=codigo_feed.strip(),
                    nome_feed=nome_feed.strip(),
                    url_rss=url_rss.strip(),
                    nivel_autorizacao=nivel_autorizacao.value,
                    ativo=ativo,
                    intervalo_segundos=intervalo_segundos,
                    criado_em=agora,
                    atualizado_em=agora,
                )
                .on_conflict_do_update(
                    index_elements=[TabelaFeed.codigo_feed],
                    set_={
                        "nome_feed": nome_feed.strip(),
                        "url_rss": url_rss.strip(),
                        "nivel_autorizacao": nivel_autorizacao.value,
                        "ativo": ativo,
                        "intervalo_segundos": intervalo_segundos,
                        "atualizado_em": agora,
                    },
                )
                .returning(TabelaFeed)
            )
            registro = sessao.execute(instrucao).scalar_one()
            return self._converter_feed(registro)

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
        """Insere notícia sem duplicação sob concorrência e vincula ao feed na mesma transação."""
        url_limpa = url_canonica.strip()
        titulo_limpo = titulo.strip()
        guid_limpo = guid_rss.strip() if guid_rss is not None and guid_rss.strip() else None
        agora = datetime.now(UTC)

        with self._gerenciador.abrir_sessao() as sessao:
            instrucao_noticia = (
                pg_insert(TabelaNoticia)
                .values(
                    url_canonica=url_limpa,
                    guid_rss=guid_limpo,
                    titulo=titulo_limpo,
                    resumo_rss=resumo_rss,
                    publicada_em=publicada_em,
                    estado_atual=EstadoNoticia.DESCOBERTA.value,
                    criado_em=agora,
                    atualizado_em=agora,
                )
                .on_conflict_do_nothing()
                .returning(TabelaNoticia.identificador)
            )
            id_inserido = sessao.execute(instrucao_noticia).scalar_one_or_none()
            criada_agora = id_inserido is not None

            if id_inserido is not None:
                registro = sessao.get(TabelaNoticia, id_inserido)
            else:
                registro = self._buscar_noticia_existente(sessao, url_limpa, guid_limpo)

            if registro is None:
                raise ErroRegistroInexistente(
                    f"Notícia não encontrada após conflito de unicidade: {url_limpa}"
                )

            instrucao_vinculo = (
                pg_insert(TabelaVinculo)
                .values(
                    feed_id=feed_id,
                    noticia_id=registro.identificador,
                    descoberta_em=agora,
                )
                .on_conflict_do_nothing(
                    index_elements=[TabelaVinculo.feed_id, TabelaVinculo.noticia_id]
                )
            )
            sessao.execute(instrucao_vinculo)
            return self._converter_noticia(registro), criada_agora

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
        """Registra nova versão de conteúdo com bloqueio por notícia e idempotência por hash."""
        if (
            contem_texto_integral
            and nivel_autorizacao != NivelAutorizacao.TEXTO_INTEGRAL_AUTORIZADO
        ):
            raise ErroValidacao(
                "Persistência de texto integral bloqueada sem nível TEXTO_INTEGRAL_AUTORIZADO."
            )

        with self._gerenciador.abrir_sessao() as sessao:
            self._bloquear_noticia(sessao, noticia_id)

            existente = sessao.execute(
                select(TabelaVersao).where(
                    TabelaVersao.noticia_id == noticia_id,
                    TabelaVersao.hash_conteudo == hash_conteudo,
                )
            ).scalar_one_or_none()
            if existente is not None:
                return self._converter_versao(existente)

            ultima_versao = sessao.execute(
                select(func.coalesce(func.max(TabelaVersao.numero_versao), 0)).where(
                    TabelaVersao.noticia_id == noticia_id
                )
            ).scalar_one()

            nova_versao = TabelaVersao(
                noticia_id=noticia_id,
                numero_versao=int(ultima_versao) + 1,
                hash_conteudo=hash_conteudo,
                nivel_autorizacao=nivel_autorizacao.value,
                contem_texto_integral=contem_texto_integral,
                titulo_normalizado=titulo_normalizado.strip(),
                tamanho_caracteres=tamanho_caracteres,
                criado_em=datetime.now(UTC),
            )
            sessao.add(nova_versao)
            sessao.flush()
            return self._converter_versao(nova_versao)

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
        """Registra tentativa sequencial de extração sob lock da notícia."""
        agora = datetime.now(UTC)
        with self._gerenciador.abrir_sessao() as sessao:
            self._bloquear_noticia(sessao, noticia_id)
            ultima_tentativa = sessao.execute(
                select(func.coalesce(func.max(TabelaExtracao.numero_tentativa), 0)).where(
                    TabelaExtracao.noticia_id == noticia_id
                )
            ).scalar_one()

            extracao = TabelaExtracao(
                noticia_id=noticia_id,
                numero_tentativa=int(ultima_tentativa) + 1,
                estado=estado.value,
                codigo_http=codigo_http,
                tipo_conteudo=tipo_conteudo,
                bytes_recebidos=bytes_recebidos,
                duracao_ms=duracao_ms,
                mensagem_erro=mensagem_erro,
                iniciada_em=agora,
                finalizada_em=agora,
            )
            sessao.add(extracao)
            sessao.flush()
            return self._converter_extracao(extracao)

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
        """Registra metadados do DOCX de forma idempotente por `versao_id`."""
        agora = datetime.now(UTC)
        with self._gerenciador.abrir_sessao() as sessao:
            instrucao = (
                pg_insert(TabelaDocumento)
                .values(
                    noticia_id=noticia_id,
                    versao_id=versao_id,
                    bucket_s3=bucket_s3.strip(),
                    chave_objeto=chave_objeto.strip(),
                    checksum_sha256=checksum_sha256,
                    tamanho_bytes=tamanho_bytes,
                    estado=estado.value,
                    criado_em=agora,
                    atualizado_em=agora,
                )
                .on_conflict_do_nothing(index_elements=[TabelaDocumento.versao_id])
            )
            sessao.execute(instrucao)
            registro = sessao.execute(
                select(TabelaDocumento).where(TabelaDocumento.versao_id == versao_id)
            ).scalar_one()
            return self._converter_documento(registro)

    def confirmar_documento_armazenado(
        self,
        *,
        documento_id: UUID,
        etag_s3: str,
        tamanho_bytes: int,
    ) -> EntidadeDocumento:
        """Marca documento como ARMAZENADO somente após confirmação de metadados no RustFS."""
        agora = datetime.now(UTC)
        with self._gerenciador.abrir_sessao() as sessao:
            registro = sessao.get(TabelaDocumento, documento_id)
            if registro is None:
                raise ErroRegistroInexistente(f"Documento não encontrado: {documento_id}")
            registro.etag_s3 = etag_s3.strip()
            registro.tamanho_bytes = tamanho_bytes
            registro.estado = EstadoDocumento.ARMAZENADO.value
            registro.confirmado_em = agora
            registro.atualizado_em = agora
            sessao.flush()
            return self._converter_documento(registro)

    def contar_noticias_por_url(self, url_canonica: str) -> int:
        """Retorna a quantidade de registros para uma URL canônica (esperado 0 ou 1)."""
        with self._gerenciador.abrir_sessao() as sessao:
            total = sessao.execute(
                select(func.count(TabelaNoticia.identificador)).where(
                    TabelaNoticia.url_canonica == url_canonica.strip()
                )
            ).scalar_one()
            return int(total)

    def contar_vinculos_noticia(self, noticia_id: UUID) -> int:
        """Retorna a quantidade de vínculos feed-notícia existentes para uma notícia."""
        with self._gerenciador.abrir_sessao() as sessao:
            total = sessao.execute(
                select(func.count(TabelaVinculo.identificador)).where(
                    TabelaVinculo.noticia_id == noticia_id
                )
            ).scalar_one()
            return int(total)

    @staticmethod
    def _buscar_noticia_existente(
        sessao: Session, url_canonica: str, guid_rss: str | None
    ) -> TabelaNoticia | None:
        if guid_rss is not None:
            condicao = or_(
                TabelaNoticia.url_canonica == url_canonica,
                TabelaNoticia.guid_rss == guid_rss,
            )
        else:
            condicao = TabelaNoticia.url_canonica == url_canonica
        return sessao.execute(select(TabelaNoticia).where(condicao)).scalar_one_or_none()

    @staticmethod
    def _bloquear_noticia(sessao: Session, noticia_id: UUID) -> TabelaNoticia:
        registro = sessao.execute(
            select(TabelaNoticia)
            .where(TabelaNoticia.identificador == noticia_id)
            .with_for_update()
        ).scalar_one_or_none()
        if registro is None:
            raise ErroRegistroInexistente(f"Notícia não encontrada: {noticia_id}")
        return registro

    @staticmethod
    def _converter_feed(registro: TabelaFeed) -> EntidadeFeed:
        return EntidadeFeed(
            identificador=registro.identificador,
            codigo_feed=registro.codigo_feed,
            nome_feed=registro.nome_feed,
            url_rss=registro.url_rss,
            nivel_autorizacao=NivelAutorizacao(registro.nivel_autorizacao),
            ativo=registro.ativo,
            intervalo_segundos=registro.intervalo_segundos,
            criado_em=registro.criado_em,
            atualizado_em=registro.atualizado_em,
        )

    @staticmethod
    def _converter_noticia(registro: TabelaNoticia) -> EntidadeNoticia:
        return EntidadeNoticia(
            identificador=registro.identificador,
            url_canonica=registro.url_canonica,
            guid_rss=registro.guid_rss,
            titulo=registro.titulo,
            resumo_rss=registro.resumo_rss,
            publicada_em=registro.publicada_em,
            estado_atual=EstadoNoticia(registro.estado_atual),
            criado_em=registro.criado_em,
            atualizado_em=registro.atualizado_em,
        )

    @staticmethod
    def _converter_versao(registro: TabelaVersao) -> EntidadeVersao:
        return EntidadeVersao(
            identificador=registro.identificador,
            noticia_id=registro.noticia_id,
            numero_versao=registro.numero_versao,
            hash_conteudo=registro.hash_conteudo,
            nivel_autorizacao=NivelAutorizacao(registro.nivel_autorizacao),
            contem_texto_integral=registro.contem_texto_integral,
            titulo_normalizado=registro.titulo_normalizado,
            tamanho_caracteres=registro.tamanho_caracteres,
            criado_em=registro.criado_em,
        )

    @staticmethod
    def _converter_extracao(registro: TabelaExtracao) -> EntidadeExtracao:
        return EntidadeExtracao(
            identificador=registro.identificador,
            noticia_id=registro.noticia_id,
            numero_tentativa=registro.numero_tentativa,
            estado=EstadoExtracao(registro.estado),
            codigo_http=registro.codigo_http,
            tipo_conteudo=registro.tipo_conteudo,
            bytes_recebidos=registro.bytes_recebidos,
            duracao_ms=registro.duracao_ms,
            mensagem_erro=registro.mensagem_erro,
            iniciada_em=registro.iniciada_em,
            finalizada_em=registro.finalizada_em,
        )

    @staticmethod
    def _converter_documento(registro: TabelaDocumento) -> EntidadeDocumento:
        return EntidadeDocumento(
            identificador=registro.identificador,
            noticia_id=registro.noticia_id,
            versao_id=registro.versao_id,
            bucket_s3=registro.bucket_s3,
            chave_objeto=registro.chave_objeto,
            checksum_sha256=registro.checksum_sha256,
            etag_s3=registro.etag_s3,
            tamanho_bytes=registro.tamanho_bytes,
            estado=EstadoDocumento(registro.estado),
            confirmado_em=registro.confirmado_em,
            criado_em=registro.criado_em,
            atualizado_em=registro.atualizado_em,
        )

