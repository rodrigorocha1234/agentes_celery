"""Testes unitários das invariantes de domínio e contratos de conformidade."""

from __future__ import annotations

from datetime import UTC, datetime
from uuid import uuid4

import pytest

from pipeline_noticias.dominio_noticias import (
    EntidadeAuditoria,
    EntidadeDecisao,
    EntidadeDocumento,
    EntidadeExecucao,
    EntidadeExtracao,
    EntidadeFeed,
    EntidadeIncidente,
    EntidadeNoticia,
    EntidadeVersao,
    ErroValidacao,
    EstadoDecisao,
    EstadoDocumento,
    EstadoExecucao,
    EstadoExtracao,
    EstadoIncidente,
    EstadoNoticia,
    NivelAutorizacao,
)


def test_versao_bloqueia_texto_integral_sem_autorizacao() -> None:
    """Texto integral só é permitido quando o nível for TEXTO_INTEGRAL_AUTORIZADO."""
    with pytest.raises(ErroValidacao, match="TEXTO_INTEGRAL_AUTORIZADO"):
        EntidadeVersao(
            identificador=uuid4(),
            noticia_id=uuid4(),
            numero_versao=1,
            hash_conteudo="a" * 64,
            nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
            contem_texto_integral=True,
            titulo_normalizado="Notícia fictícia de teste",
            tamanho_caracteres=250,
            criado_em=datetime.now(UTC),
        )


def test_documento_armazenado_exige_confirmacao() -> None:
    """Documento marcado como ARMAZENADO precisa ter `confirmado_em` preenchido."""
    agora = datetime.now(UTC)
    with pytest.raises(ErroValidacao, match="confirm"):
        EntidadeDocumento(
            identificador=uuid4(),
            noticia_id=uuid4(),
            versao_id=uuid4(),
            bucket_s3="g1-noticias-docx",
            chave_objeto="documentos/noticia-1-v1.docx",
            checksum_sha256="b" * 64,
            etag_s3='"etag-teste"',
            tamanho_bytes=1024,
            estado=EstadoDocumento.ARMAZENADO,
            confirmado_em=None,
            criado_em=agora,
            atualizado_em=agora,
        )


def test_decisao_aprovada_exige_aprovador_humano() -> None:
    """Nenhuma decisão de agente pode ser marcada como APROVADA sem aprovador humano."""
    with pytest.raises(ErroValidacao, match="aprovador humano"):
        EntidadeDecisao(
            identificador=uuid4(),
            incidente_id=None,
            agente_origem="recovery_agent",
            acao_proposta="reconciliar_documento",
            exige_aprovacao_humana=True,
            estado=EstadoDecisao.APROVADA,
            justificativa="Divergência detectada entre DB e RustFS",
            aprovador_humano=None,
            decidida_em=datetime.now(UTC),
            criado_em=datetime.now(UTC),
        )


def test_entidades_validas_respeitam_contratos() -> None:
    """Valida criação bem-sucedida de todas as entidades de domínio com fixtures fictícias."""
    agora = datetime.now(UTC)
    feed = EntidadeFeed(
        identificador=uuid4(),
        codigo_feed="ficticio_geral",
        nome_feed="Feed Fictício",
        url_rss="https://exemplo.local/rss/geral",
        nivel_autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
        ativo=True,
        intervalo_segundos=120,
        criado_em=agora,
        atualizado_em=agora,
    )
    noticia = EntidadeNoticia(
        identificador=uuid4(),
        url_canonica="https://exemplo.local/noticia/123",
        guid_rss="guid-ficticio-123",
        titulo="Título fictício",
        resumo_rss="Resumo curto permitido",
        publicada_em=agora,
        estado_atual=EstadoNoticia.DESCOBERTA,
        criado_em=agora,
        atualizado_em=agora,
    )
    extracao = EntidadeExtracao(
        identificador=uuid4(),
        noticia_id=noticia.identificador,
        numero_tentativa=1,
        estado=EstadoExtracao.SUCESSO,
        codigo_http=200,
        tipo_conteudo="text/html",
        bytes_recebidos=4096,
        duracao_ms=150,
        mensagem_erro=None,
        iniciada_em=agora,
        finalizada_em=agora,
    )
    execucao = EntidadeExecucao(
        identificador=uuid4(),
        etapa_pipeline="rss.discovery",
        feed_id=feed.identificador,
        correlacao_id="corr-001",
        estado=EstadoExecucao.CONCLUIDA,
        itens_processados=1,
        itens_falha=0,
        mensagem_resumo="Coleta fictícia ok",
        iniciada_em=agora,
        finalizada_em=agora,
    )
    incidente = EntidadeIncidente(
        identificador=uuid4(),
        tipo_incidente="divergencia_storage",
        severidade="alta",
        estado=EstadoIncidente.ABERTO,
        noticia_id=noticia.identificador,
        documento_id=None,
        descricao="Objeto ausente no RustFS",
        detalhes_json={"tentativas": 3},
        aberto_em=agora,
        resolvido_em=None,
    )
    auditoria = EntidadeAuditoria(
        identificador=uuid4(),
        ator="sistema_pipeline",
        acao="registrar_noticia",
        entidade_tipo="noticia",
        entidade_id=str(noticia.identificador),
        correlacao_id="corr-001",
        dados_evento={"criada": True},
        registrado_em=agora,
    )

    assert feed.ativo is True
    assert extracao.codigo_http == 200
    assert execucao.itens_processados == 1
    assert incidente.severidade == "alta"
    assert auditoria.ator == "sistema_pipeline"
