"""Serviço de cadastro de feeds YAML e coleta RSS idempotente com observação de erros."""

from __future__ import annotations

from typing import Protocol, final
from uuid import UUID, uuid4

from pipeline_noticias.coleta_rss.leitor_rss import LeitorRss
from pipeline_noticias.coleta_rss.resultado_coleta import ResultadoColeta
from pipeline_noticias.configuracao_sistema.configuracao_feed import ConfiguracaoFeed
from pipeline_noticias.configuracao_sistema.configuracao_pipeline import ConfiguracaoPipeline
from pipeline_noticias.dominio_noticias.entidade_auditoria import EntidadeAuditoria
from pipeline_noticias.dominio_noticias.entidade_execucao import EntidadeExecucao
from pipeline_noticias.dominio_noticias.entidade_feed import EntidadeFeed
from pipeline_noticias.dominio_noticias.entidade_incidente import EntidadeIncidente
from pipeline_noticias.dominio_noticias.enums_dominio import EstadoExecucao
from pipeline_noticias.dominio_noticias.erros_dominio import (
    ErroColetaRss,
    ErroConfiguracao,
    ErroPersistencia,
    ErroValidacao,
)
from pipeline_noticias.dominio_noticias.protocolo_repositorio import ProtocoloRepositorio


class ProtocoloGovernanca(Protocol):
    """Contrato mínimo de governança usado pela coleta RSS."""

    def iniciar_execucao(
        self,
        *,
        etapa_pipeline: str,
        correlacao_id: str,
        feed_id: UUID | None = None,
    ) -> EntidadeExecucao:
        """Registra início de execução."""

    def finalizar_execucao(
        self,
        *,
        execucao_id: UUID,
        estado: EstadoExecucao,
        itens_processados: int,
        itens_falha: int,
        mensagem_resumo: str | None = None,
    ) -> EntidadeExecucao:
        """Registra término de execução."""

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
        """Abre incidente operacional."""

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
        """Registra evento na trilha de auditoria."""


@final
class ServicoColeta:
    """Orquestra sincronização de feeds YAML, leitura RSS e persistência idempotente."""

    def __init__(
        self,
        configuracao: ConfiguracaoPipeline,
        repositorio_noticias: ProtocoloRepositorio,
        repositorio_governanca: ProtocoloGovernanca,
        leitor_rss: LeitorRss | None = None,
    ) -> None:
        self._configuracao = configuracao
        self._repositorio_noticias = repositorio_noticias
        self._repositorio_governanca = repositorio_governanca
        self._leitor_rss = LeitorRss() if leitor_rss is None else leitor_rss

    def sincronizar_feeds_configurados(self) -> tuple[EntidadeFeed, ...]:
        """Cadastra ou atualiza no PostgreSQL todos os feeds declarados no YAML."""
        cadastrados: list[EntidadeFeed] = []
        for feed in self._configuracao.feeds:
            entidade = self._repositorio_noticias.registrar_feed(
                codigo_feed=feed.codigo_feed,
                nome_feed=feed.nome_feed,
                url_rss=feed.url_rss,
                nivel_autorizacao=feed.nivel_autorizacao,
                ativo=feed.ativo,
                intervalo_segundos=feed.intervalo_segundos,
            )
            cadastrados.append(entidade)
        return tuple(cadastrados)

    def coletar_feed_por_codigo(
        self,
        codigo_feed: str,
        correlacao_id: str | None = None,
    ) -> ResultadoColeta:
        """Coleta um único feed habilitado identificado por `codigo_feed`."""
        feed_config = self._localizar_feed(codigo_feed)
        if not feed_config.ativo:
            raise ErroConfiguracao(f"O feed {codigo_feed!r} está desabilitado na configuração.")
        return self._executar_coleta_feed(
            feed_config, correlacao_id=correlacao_id or uuid4().hex
        )

    def coletar_todos_ativos(
        self,
        correlacao_id: str | None = None,
    ) -> tuple[ResultadoColeta, ...]:
        """Executa coleta de todos os feeds habilitados isolando falhas por feed."""
        correlacao = correlacao_id or uuid4().hex
        resultados: list[ResultadoColeta] = []
        for feed_config in self._configuracao.feeds_ativos:
            resultado = self._executar_coleta_feed(feed_config, correlacao_id=correlacao)
            resultados.append(resultado)
        return tuple(resultados)

    def _localizar_feed(self, codigo_feed: str) -> ConfiguracaoFeed:
        for feed in self._configuracao.feeds:
            if feed.codigo_feed == codigo_feed:
                return feed
        raise ErroConfiguracao(f"Feed não encontrado na configuração YAML: {codigo_feed!r}")

    def _executar_coleta_feed(
        self,
        feed_config: ConfiguracaoFeed,
        *,
        correlacao_id: str,
    ) -> ResultadoColeta:
        feed_entidade = self._repositorio_noticias.registrar_feed(
            codigo_feed=feed_config.codigo_feed,
            nome_feed=feed_config.nome_feed,
            url_rss=feed_config.url_rss,
            nivel_autorizacao=feed_config.nivel_autorizacao,
            ativo=feed_config.ativo,
            intervalo_segundos=feed_config.intervalo_segundos,
        )
        execucao = self._repositorio_governanca.iniciar_execucao(
            etapa_pipeline=self._configuracao.filas.descoberta_rss,
            correlacao_id=correlacao_id,
            feed_id=feed_entidade.identificador,
        )

        try:
            itens_validos, itens_invalidos = self._leitor_rss.coletar_itens(feed_config)
        except (ErroColetaRss, ErroValidacao) as erro:
            mensagem = str(erro)
            self._repositorio_governanca.registrar_incidente(
                tipo_incidente="falha_coleta_rss",
                severidade="media",
                descricao=f"Falha ao coletar feed {feed_config.codigo_feed}: {mensagem}",
                detalhes_json={
                    "codigo_feed": feed_config.codigo_feed,
                    "correlacao_id": correlacao_id,
                },
            )
            self._repositorio_governanca.finalizar_execucao(
                execucao_id=execucao.identificador,
                estado=EstadoExecucao.FALHA,
                itens_processados=0,
                itens_falha=1,
                mensagem_resumo=mensagem,
            )
            return ResultadoColeta(
                codigo_feed=feed_config.codigo_feed,
                execucao_id=execucao.identificador,
                total_lidos=0,
                novas_noticias=0,
                noticias_duplicadas=0,
                itens_invalidos=0,
                sucesso=False,
                mensagem_erro=mensagem,
            )

        novas = 0
        duplicadas = 0
        falhas_persistencia = 0
        for item in itens_validos:
            try:
                _, criada_agora = self._repositorio_noticias.registrar_noticia_concorrente(
                    feed_id=feed_entidade.identificador,
                    url_canonica=item.url_canonica,
                    titulo=item.titulo,
                    guid_rss=item.guid_rss,
                    resumo_rss=item.resumo_rss,
                    publicada_em=item.publicada_em,
                )
            except ErroPersistencia:
                falhas_persistencia += 1
                continue

            if criada_agora:
                novas += 1
            else:
                duplicadas += 1

        total_lidos = len(itens_validos) + itens_invalidos
        total_falhas = itens_invalidos + falhas_persistencia
        self._repositorio_governanca.finalizar_execucao(
            execucao_id=execucao.identificador,
            estado=EstadoExecucao.CONCLUIDA,
            itens_processados=len(itens_validos),
            itens_falha=total_falhas,
            mensagem_resumo=(
                f"Feed {feed_config.codigo_feed}: {novas} novas, "
                f"{duplicadas} duplicadas, {itens_invalidos} inválidos."
            ),
        )
        self._repositorio_governanca.registrar_auditoria(
            ator="servico_coleta_rss",
            acao="coletar_feed_rss",
            entidade_tipo="feed_rss",
            entidade_id=str(feed_entidade.identificador),
            correlacao_id=correlacao_id,
            dados_evento={
                "codigo_feed": feed_config.codigo_feed,
                "novas_noticias": novas,
                "noticias_duplicadas": duplicadas,
                "itens_invalidos": itens_invalidos,
            },
        )
        return ResultadoColeta(
            codigo_feed=feed_config.codigo_feed,
            execucao_id=execucao.identificador,
            total_lidos=total_lidos,
            novas_noticias=novas,
            noticias_duplicadas=duplicadas,
            itens_invalidos=itens_invalidos,
            sucesso=True,
        )

