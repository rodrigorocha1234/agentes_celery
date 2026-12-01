"""Repositório transacional PostgreSQL para execuções, incidentes, decisões e auditoria."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import final
from uuid import UUID

from pipeline_noticias.banco_dados.sessao_banco import GerenciadorSessao
from pipeline_noticias.banco_dados.tabela_auditoria import TabelaAuditoria
from pipeline_noticias.banco_dados.tabela_decisao import TabelaDecisao
from pipeline_noticias.banco_dados.tabela_execucao import TabelaExecucao
from pipeline_noticias.banco_dados.tabela_incidente import TabelaIncidente
from pipeline_noticias.dominio_noticias.entidade_auditoria import EntidadeAuditoria
from pipeline_noticias.dominio_noticias.entidade_decisao import EntidadeDecisao
from pipeline_noticias.dominio_noticias.entidade_execucao import EntidadeExecucao
from pipeline_noticias.dominio_noticias.entidade_incidente import EntidadeIncidente
from pipeline_noticias.dominio_noticias.enums_dominio import (
    EstadoDecisao,
    EstadoExecucao,
    EstadoIncidente,
)
from pipeline_noticias.dominio_noticias.erros_dominio import (
    ErroRegistroInexistente,
    ErroValidacao,
)


@final
class RepositorioGovernanca:
    """Persiste trilha de auditoria, execuções, incidentes e decisões de agentes."""

    def __init__(self, gerenciador_sessao: GerenciadorSessao) -> None:
        self._gerenciador = gerenciador_sessao

    def iniciar_execucao(
        self,
        *,
        etapa_pipeline: str,
        correlacao_id: str,
        feed_id: UUID | None = None,
    ) -> EntidadeExecucao:
        """Cria registro de execução iniciada no pipeline."""
        agora = datetime.now(UTC)
        with self._gerenciador.abrir_sessao() as sessao:
            registro = TabelaExecucao(
                etapa_pipeline=etapa_pipeline.strip(),
                feed_id=feed_id,
                correlacao_id=correlacao_id.strip(),
                estado=EstadoExecucao.INICIADA.value,
                itens_processados=0,
                itens_falha=0,
                iniciada_em=agora,
            )
            sessao.add(registro)
            sessao.flush()
            return self._converter_execucao(registro)

    def finalizar_execucao(
        self,
        *,
        execucao_id: UUID,
        estado: EstadoExecucao,
        itens_processados: int,
        itens_falha: int,
        mensagem_resumo: str | None = None,
    ) -> EntidadeExecucao:
        """Atualiza contadores e estado final de uma execução."""
        with self._gerenciador.abrir_sessao() as sessao:
            registro = sessao.get(TabelaExecucao, execucao_id)
            if registro is None:
                raise ErroRegistroInexistente(f"Execução não encontrada: {execucao_id}")
            registro.estado = estado.value
            registro.itens_processados = itens_processados
            registro.itens_falha = itens_falha
            registro.mensagem_resumo = mensagem_resumo
            registro.finalizada_em = datetime.now(UTC)
            sessao.flush()
            return self._converter_execucao(registro)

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
        """Abre um novo incidente operacional para diagnóstico."""
        if severidade not in {"baixa", "media", "alta", "critica"}:
            raise ErroValidacao(f"Severidade inválida: {severidade!r}")

        with self._gerenciador.abrir_sessao() as sessao:
            registro = TabelaIncidente(
                tipo_incidente=tipo_incidente.strip(),
                severidade=severidade,
                estado=EstadoIncidente.ABERTO.value,
                noticia_id=noticia_id,
                documento_id=documento_id,
                descricao=descricao.strip(),
                detalhes_json=dict(detalhes_json) if detalhes_json is not None else {},
                aberto_em=datetime.now(UTC),
            )
            sessao.add(registro)
            sessao.flush()
            return self._converter_incidente(registro)

    def registrar_decisao(
        self,
        *,
        agente_origem: str,
        acao_proposta: str,
        justificativa: str,
        exige_aprovacao_humana: bool = True,
        incidente_id: UUID | None = None,
    ) -> EntidadeDecisao:
        """Persiste decisão proposta por agente (em espera quando exige aprovação humana)."""
        estado_inicial = (
            EstadoDecisao.AGUARDANDO_APROVACAO
            if exige_aprovacao_humana
            else EstadoDecisao.PROPOSTA
        )
        with self._gerenciador.abrir_sessao() as sessao:
            registro = TabelaDecisao(
                incidente_id=incidente_id,
                agente_origem=agente_origem.strip(),
                acao_proposta=acao_proposta.strip(),
                exige_aprovacao_humana=exige_aprovacao_humana,
                estado=estado_inicial.value,
                justificativa=justificativa.strip(),
                criado_em=datetime.now(UTC),
            )
            sessao.add(registro)
            sessao.flush()
            return self._converter_decisao(registro)

    def aprovar_decisao(self, *, decisao_id: UUID, aprovador_humano: str) -> EntidadeDecisao:
        """Registra aprovação humana explícita em uma decisão pendente."""
        aprovador = aprovador_humano.strip()
        if not aprovador:
            raise ErroValidacao("Identificação do aprovador humano é obrigatória.")

        with self._gerenciador.abrir_sessao() as sessao:
            registro = sessao.get(TabelaDecisao, decisao_id)
            if registro is None:
                raise ErroRegistroInexistente(f"Decisão não encontrada: {decisao_id}")
            registro.estado = EstadoDecisao.APROVADA.value
            registro.aprovador_humano = aprovador
            registro.decidida_em = datetime.now(UTC)
            sessao.flush()
            return self._converter_decisao(registro)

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
        """Insere evento imutável na trilha de auditoria."""
        with self._gerenciador.abrir_sessao() as sessao:
            registro = TabelaAuditoria(
                ator=ator.strip(),
                acao=acao.strip(),
                entidade_tipo=entidade_tipo.strip(),
                entidade_id=entidade_id.strip(),
                correlacao_id=correlacao_id.strip(),
                dados_evento=dict(dados_evento) if dados_evento is not None else {},
                registrado_em=datetime.now(UTC),
            )
            sessao.add(registro)
            sessao.flush()
            return self._converter_auditoria(registro)

    @staticmethod
    def _converter_execucao(registro: TabelaExecucao) -> EntidadeExecucao:
        return EntidadeExecucao(
            identificador=registro.identificador,
            etapa_pipeline=registro.etapa_pipeline,
            feed_id=registro.feed_id,
            correlacao_id=registro.correlacao_id,
            estado=EstadoExecucao(registro.estado),
            itens_processados=registro.itens_processados,
            itens_falha=registro.itens_falha,
            mensagem_resumo=registro.mensagem_resumo,
            iniciada_em=registro.iniciada_em,
            finalizada_em=registro.finalizada_em,
        )

    @staticmethod
    def _converter_incidente(registro: TabelaIncidente) -> EntidadeIncidente:
        return EntidadeIncidente(
            identificador=registro.identificador,
            tipo_incidente=registro.tipo_incidente,
            severidade=registro.severidade,
            estado=EstadoIncidente(registro.estado),
            noticia_id=registro.noticia_id,
            documento_id=registro.documento_id,
            descricao=registro.descricao,
            detalhes_json=dict(registro.detalhes_json),
            aberto_em=registro.aberto_em,
            resolvido_em=registro.resolvido_em,
        )

    @staticmethod
    def _converter_decisao(registro: TabelaDecisao) -> EntidadeDecisao:
        return EntidadeDecisao(
            identificador=registro.identificador,
            incidente_id=registro.incidente_id,
            agente_origem=registro.agente_origem,
            acao_proposta=registro.acao_proposta,
            exige_aprovacao_humana=registro.exige_aprovacao_humana,
            estado=EstadoDecisao(registro.estado),
            justificativa=registro.justificativa,
            aprovador_humano=registro.aprovador_humano,
            decidida_em=registro.decidida_em,
            criado_em=registro.criado_em,
        )

    @staticmethod
    def _converter_auditoria(registro: TabelaAuditoria) -> EntidadeAuditoria:
        return EntidadeAuditoria(
            identificador=registro.identificador,
            ator=registro.ator,
            acao=registro.acao,
            entidade_tipo=registro.entidade_tipo,
            entidade_id=registro.entidade_id,
            correlacao_id=registro.correlacao_id,
            dados_evento=dict(registro.dados_evento),
            registrado_em=registro.registrado_em,
        )

