"""Testes unitários, de falha parcial e de integração real RustFS da Etapa 5."""

from __future__ import annotations

import io
import os
from collections.abc import Mapping
from datetime import UTC, datetime
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from docx import Document

from pipeline_noticias.configuracao_sistema import ConfiguracaoStorage
from pipeline_noticias.documentos_storage import (
    ClienteRustfs,
    DadosDocumento,
    GeradorDocx,
    MetadadosObjeto,
    ServicoDocumentos,
)
from pipeline_noticias.dominio_noticias import (
    EntidadeAuditoria,
    EntidadeDocumento,
    EntidadeExecucao,
    EntidadeIncidente,
    ErroArmazenamento,
    ErroValidacao,
    EstadoDocumento,
    EstadoExecucao,
    EstadoIncidente,
    NivelAutorizacao,
)


class StorageMemoriaFake:
    """Object storage S3 fake em memória para testes determinísticos."""

    def __init__(self, *, falhar_upload: bool = False) -> None:
        self._bucket = "g1-noticias-teste"
        self._objetos: dict[str, tuple[bytes, MetadadosObjeto]] = {}
        self.falhar_upload = falhar_upload
        self.total_uploads = 0

    @property
    def bucket_documentos(self) -> str:
        return self._bucket

    def garantir_bucket(self) -> None:
        return None

    def enviar_e_confirmar(
        self,
        *,
        chave_objeto: str,
        conteudo_bytes: bytes,
        checksum_sha256: str,
        metadados_extras: Mapping[str, str] | None = None,
    ) -> MetadadosObjeto:
        del metadados_extras
        self.total_uploads += 1
        if self.falhar_upload:
            raise ErroArmazenamento("Falha simulada de upload no RustFS.")
        meta = MetadadosObjeto(
            bucket_s3=self._bucket,
            chave_objeto=chave_objeto,
            etag_s3=f'"{checksum_sha256[:16]}"',
            tamanho_bytes=len(conteudo_bytes),
            checksum_sha256=checksum_sha256,
        )
        self._objetos[chave_objeto] = (conteudo_bytes, meta)
        return meta

    def consultar_metadados(self, chave_objeto: str) -> MetadadosObjeto | None:
        item = self._objetos.get(chave_objeto)
        return None if item is None else item[1]


class RepositorioDocumentosMemoria:
    """Repositório fake de documentos DOCX em memória."""

    def __init__(self) -> None:
        self.documentos_por_versao: dict[UUID, EntidadeDocumento] = {}
        self.documentos_por_id: dict[UUID, EntidadeDocumento] = {}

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
        existente = self.documentos_por_versao.get(versao_id)
        if existente is not None:
            return existente
        agora = datetime.now(UTC)
        novo = EntidadeDocumento(
            identificador=uuid4(),
            noticia_id=noticia_id,
            versao_id=versao_id,
            bucket_s3=bucket_s3,
            chave_objeto=chave_objeto,
            checksum_sha256=checksum_sha256,
            etag_s3=None,
            tamanho_bytes=tamanho_bytes,
            estado=estado,
            confirmado_em=None,
            criado_em=agora,
            atualizado_em=agora,
        )
        self.documentos_por_versao[versao_id] = novo
        self.documentos_por_id[novo.identificador] = novo
        return novo

    def confirmar_documento_armazenado(
        self,
        *,
        documento_id: UUID,
        etag_s3: str,
        tamanho_bytes: int,
    ) -> EntidadeDocumento:
        atual = self.documentos_por_id[documento_id]
        agora = datetime.now(UTC)
        confirmado = EntidadeDocumento(
            identificador=atual.identificador,
            noticia_id=atual.noticia_id,
            versao_id=atual.versao_id,
            bucket_s3=atual.bucket_s3,
            chave_objeto=atual.chave_objeto,
            checksum_sha256=atual.checksum_sha256,
            etag_s3=etag_s3,
            tamanho_bytes=tamanho_bytes,
            estado=EstadoDocumento.ARMAZENADO,
            confirmado_em=agora,
            criado_em=atual.criado_em,
            atualizado_em=agora,
        )
        self.documentos_por_id[documento_id] = confirmado
        self.documentos_por_versao[atual.versao_id] = confirmado
        return confirmado


class GovernancaMemoria:
    """Governança fake em memória para validação de incidentes e auditoria."""

    def __init__(self) -> None:
        self.incidentes: list[EntidadeIncidente] = []
        self.auditorias: list[EntidadeAuditoria] = []

    def iniciar_execucao(
        self,
        *,
        etapa_pipeline: str,
        correlacao_id: str,
        feed_id: UUID | None = None,
    ) -> EntidadeExecucao:
        raise NotImplementedError

    def finalizar_execucao(
        self,
        *,
        execucao_id: UUID,
        estado: EstadoExecucao,
        itens_processados: int,
        itens_falha: int,
        mensagem_resumo: str | None = None,
    ) -> EntidadeExecucao:
        raise NotImplementedError

    def registrar_incidente(
        self,
        *,
        tipo_incidente: str,
        severidade: str,
        descricao: str,
        noticia_id: UUID | None = None,
        documento_id: UUID | None = None,
        detalhes_json: dict[str, str | int | float | bool | None] | None = None,
    ) -> EntidadeIncidente:
        incidente = EntidadeIncidente(
            identificador=uuid4(),
            tipo_incidente=tipo_incidente,
            severidade=severidade,
            estado=EstadoIncidente.ABERTO,
            noticia_id=noticia_id,
            documento_id=documento_id,
            descricao=descricao,
            detalhes_json={} if detalhes_json is None else dict(detalhes_json),
            aberto_em=datetime.now(UTC),
            resolvido_em=None,
        )
        self.incidentes.append(incidente)
        return incidente

    def registrar_auditoria(
        self,
        *,
        ator: str,
        acao: str,
        entidade_tipo: str,
        entidade_id: str,
        correlacao_id: str,
        dados_evento: dict[str, str | int | float | bool | None] | None = None,
    ) -> EntidadeAuditoria:
        evento = EntidadeAuditoria(
            identificador=uuid4(),
            ator=ator,
            acao=acao,
            entidade_tipo=entidade_tipo,
            entidade_id=entidade_id,
            correlacao_id=correlacao_id,
            dados_evento={} if dados_evento is None else dict(dados_evento),
            registrado_em=datetime.now(UTC),
        )
        self.auditorias.append(evento)
        return evento


def _criar_dados_exemplo(
    *,
    autorizacao: NivelAutorizacao = NivelAutorizacao.SOMENTE_METADADOS,
    texto_autorizado: str | None = None,
) -> DadosDocumento:
    agora = datetime.now(UTC)
    return DadosDocumento(
        noticia_id=uuid4(),
        versao_id=uuid4(),
        numero_versao=1,
        codigo_feed="g1_economia",
        nome_fonte="G1 Economia (Fictício)",
        titulo="Indicador econômico fictício apresenta estabilidade",
        url_canonica="https://exemplo.local/economia/estabilidade-2026",
        publicada_em=agora,
        extraido_em=agora,
        autor="Redação Fictícia",
        resumo="Resumo curto permitido pelo feed RSS.",
        nivel_autorizacao=autorizacao,
        texto_autorizado=texto_autorizado,
        hash_conteudo="e" * 64,
    )


def test_gerar_docx_em_memoria_somente_metadados_validado_estruturalmente() -> None:
    """DOCX em modo SOMENTE_METADADOS é válido estruturalmente e não contém texto integral."""
    gerador = GeradorDocx(prefixo_objetos="documentos")
    dados = _criar_dados_exemplo(autorizacao=NivelAutorizacao.SOMENTE_METADADOS)

    doc_memoria = gerador.gerar_em_memoria(dados)
    assert doc_memoria.tamanho_bytes > 0
    assert len(doc_memoria.checksum_sha256) == 64
    assert doc_memoria.chave_objeto == (
        f"documentos/g1_economia/{dados.noticia_id}/v0001-{'e' * 16}.docx"
    )

    doc_aberto = Document(io.BytesIO(doc_memoria.conteudo_bytes))
    textos_paragrafos = [p.text for p in doc_aberto.paragraphs if p.text.strip()]
    assert dados.titulo in textos_paragrafos
    assert any("somente metadados" in texto.lower() for texto in textos_paragrafos)
    assert len(doc_aberto.tables) == 1
    assert any(
        linha.cells[1].text == dados.url_canonica for linha in doc_aberto.tables[0].rows
    )


def test_gerar_docx_autorizado_e_bloqueio_sem_autorizacao() -> None:
    """Permite texto integral apenas quando autorizado; bloqueia caso contrário."""
    with pytest.raises(ErroValidacao, match="sem autorização"):
        _criar_dados_exemplo(
            autorizacao=NivelAutorizacao.SOMENTE_METADADOS,
            texto_autorizado="Texto que não deveria ser incluído.",
        )

    dados_autorizados = _criar_dados_exemplo(
        autorizacao=NivelAutorizacao.TEXTO_INTEGRAL_AUTORIZADO,
        texto_autorizado="Primeiro parágrafo autorizado.\n\nSegundo parágrafo autorizado.",
    )
    doc_memoria = GeradorDocx().gerar_em_memoria(dados_autorizados)
    doc_aberto = Document(io.BytesIO(doc_memoria.conteudo_bytes))
    textos = [p.text for p in doc_aberto.paragraphs if p.text.strip()]
    assert "Primeiro parágrafo autorizado." in textos
    assert "Segundo parágrafo autorizado." in textos


def test_reprocessamento_idempotente_e_falha_upload_nao_marca_armazenado() -> None:
    """Reprocessamento não reenvia objeto já confirmado; erro no storage abre incidente."""
    dados = _criar_dados_exemplo()
    storage = StorageMemoriaFake()
    repo_docs = RepositorioDocumentosMemoria()
    gov = GovernancaMemoria()
    servico = ServicoDocumentos(GeradorDocx(), storage, repo_docs, gov)

    primeiro = servico.gerar_e_armazenar(dados, correlacao_id="corr-1")
    segundo = servico.gerar_e_armazenar(dados, correlacao_id="corr-2")

    assert primeiro.estado == EstadoDocumento.ARMAZENADO
    assert segundo.identificador == primeiro.identificador
    assert storage.total_uploads == 1

    # Falha no upload não deve marcar ARMAZENADO
    dados_falha = _criar_dados_exemplo()
    storage_erro = StorageMemoriaFake(falhar_upload=True)
    repo_erro = RepositorioDocumentosMemoria()
    gov_erro = GovernancaMemoria()
    servico_erro = ServicoDocumentos(GeradorDocx(), storage_erro, repo_erro, gov_erro)

    with pytest.raises(ErroArmazenamento):
        servico_erro.gerar_e_armazenar(dados_falha, correlacao_id="corr-erro")

    registro_pendente = repo_erro.documentos_por_versao[dados_falha.versao_id]
    assert registro_pendente.estado == EstadoDocumento.PENDENTE_UPLOAD
    assert len(gov_erro.incidentes) == 1
    assert gov_erro.incidentes[0].tipo_incidente == "falha_upload_rustfs"


def test_reconciliacao_apos_crash_entre_upload_e_commit() -> None:
    """Recupera crash entre upload RustFS e commit DB sem duplicar upload."""
    dados = _criar_dados_exemplo()
    gerador = GeradorDocx()
    doc_memoria = gerador.gerar_em_memoria(dados)

    storage = StorageMemoriaFake()
    storage.enviar_e_confirmar(
        chave_objeto=doc_memoria.chave_objeto,
        conteudo_bytes=doc_memoria.conteudo_bytes,
        checksum_sha256=doc_memoria.checksum_sha256,
    )
    uploads_antes = storage.total_uploads

    repo_docs = RepositorioDocumentosMemoria()
    pendente = repo_docs.registrar_documento(
        noticia_id=dados.noticia_id,
        versao_id=dados.versao_id,
        bucket_s3=storage.bucket_documentos,
        chave_objeto=doc_memoria.chave_objeto,
        checksum_sha256=doc_memoria.checksum_sha256,
        tamanho_bytes=doc_memoria.tamanho_bytes,
        estado=EstadoDocumento.PENDENTE_UPLOAD,
    )
    gov = GovernancaMemoria()
    servico = ServicoDocumentos(gerador, storage, repo_docs, gov)

    reconciliado = servico.reconciliar_documento(pendente, correlacao_id="corr-reconc")
    assert reconciliado.estado == EstadoDocumento.ARMAZENADO
    assert reconciliado.confirmado_em is not None
    assert storage.total_uploads == uploads_antes
    assert gov.auditorias[-1].acao == "reconciliar_commit_documento"


def _carregar_env_rustfs() -> dict[str, str]:
    variaveis: dict[str, str] = {}
    caminho_env = Path(".env")
    if caminho_env.is_file():
        for linha in caminho_env.read_text(encoding="utf-8").splitlines():
            linha_limpa = linha.strip()
            if not linha_limpa or linha_limpa.startswith("#") or "=" not in linha_limpa:
                continue
            chave, valor = linha_limpa.split("=", 1)
            variaveis[chave.strip()] = valor.strip().strip('"').strip("'")
    variaveis.update(os.environ)
    return variaveis


@pytest.mark.integracao
def test_integracao_real_upload_e_confirmacao_rustfs() -> None:
    """Valida upload em memória, head_object e integridade contra o container `enl_storage`."""
    variaveis = _carregar_env_rustfs()
    porta = variaveis.get("ENL_STORAGE_PORT", "9010")
    config_storage = ConfiguracaoStorage(
        endpoint_url=f"http://127.0.0.1:{porta}",
        regiao=variaveis.get("ENL_STORAGE_REGION", "us-east-1"),
        bucket_documentos="g1-noticias-docx",
        prefixo_objetos="testes-etapa5",
        usar_path_style=True,
    )
    cliente = ClienteRustfs(
        config_storage,
        access_key=variaveis.get("ENL_STORAGE_ACCESS_KEY", "enl_storage_admin"),
        secret_key=variaveis.get("ENL_STORAGE_SECRET_KEY", "enl_storage_secret"),
    )

    try:
        cliente.garantir_bucket()
    except ErroArmazenamento:
        pytest.skip("RustFS de integração (enl_storage) inacessível neste ambiente.")

    dados = _criar_dados_exemplo()
    doc_memoria = GeradorDocx(prefixo_objetos="testes-etapa5").gerar_em_memoria(dados)

    try:
        confirmado = cliente.enviar_e_confirmar(
            chave_objeto=doc_memoria.chave_objeto,
            conteudo_bytes=doc_memoria.conteudo_bytes,
            checksum_sha256=doc_memoria.checksum_sha256,
            metadados_extras={"origem": "teste_etapa5"},
        )
        assert confirmado.tamanho_bytes == doc_memoria.tamanho_bytes
        assert confirmado.etag_s3 != ""
        assert confirmado.checksum_sha256 == doc_memoria.checksum_sha256

        consultado = cliente.consultar_metadados(doc_memoria.chave_objeto)
        assert consultado is not None
        assert consultado.tamanho_bytes == doc_memoria.tamanho_bytes
    finally:
        cliente.excluir_objeto(doc_memoria.chave_objeto)

