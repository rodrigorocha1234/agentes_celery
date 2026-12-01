"""Serviço de extração web segura com persistência auditável de tentativas e versões."""

from __future__ import annotations

from typing import final
from uuid import UUID

from pipeline_noticias.dominio_noticias.entidade_extracao import EntidadeExtracao
from pipeline_noticias.dominio_noticias.entidade_versao import EntidadeVersao
from pipeline_noticias.dominio_noticias.enums_dominio import EstadoExtracao, NivelAutorizacao
from pipeline_noticias.dominio_noticias.erros_dominio import (
    ErroAcessoBloqueado,
    ErroExtracaoPermanente,
    ErroExtracaoTransitorio,
    ErroSegurancaHttp,
)
from pipeline_noticias.dominio_noticias.protocolo_repositorio import ProtocoloRepositorio
from pipeline_noticias.extracao_web.cliente_http import ClienteHttp
from pipeline_noticias.extracao_web.extrator_html import ExtratorHtml
from pipeline_noticias.extracao_web.resultado_extracao import ResultadoExtracao


@final
class ServicoExtracao:
    """Coordena requisição HTTP segura, parsing HTML e registro no repositório PostgreSQL."""

    def __init__(
        self,
        cliente_http: ClienteHttp,
        repositorio: ProtocoloRepositorio,
        extrator_html: ExtratorHtml | None = None,
    ) -> None:
        self._cliente_http = cliente_http
        self._repositorio = repositorio
        self._extrator_html = ExtratorHtml() if extrator_html is None else extrator_html

    def processar_noticia(
        self,
        *,
        noticia_id: UUID,
        url_canonica: str,
        hostnames_permitidos: tuple[str, ...],
        nivel_autorizacao: NivelAutorizacao,
    ) -> tuple[EntidadeExtracao, EntidadeVersao | None, ResultadoExtracao | None]:
        """Executa extração autorizada e registra tentativa + versão (quando bem-sucedida)."""
        try:
            resposta = self._cliente_http.obter_html(url_canonica, hostnames_permitidos)
            resultado = self._extrator_html.extrair(resposta, nivel_autorizacao)
        except ErroAcessoBloqueado as erro:
            estado = (
                EstadoExtracao.BLOQUEADA_ROBOTS
                if erro.por_robots
                else EstadoExtracao.BLOQUEADA_HTTP
            )
            tentativa = self._repositorio.registrar_extracao(
                noticia_id=noticia_id,
                estado=estado,
                codigo_http=erro.codigo_http,
                tipo_conteudo=None,
                bytes_recebidos=0,
                duracao_ms=0,
                mensagem_erro=str(erro),
            )
            return tentativa, None, None
        except ErroExtracaoTransitorio as erro:
            tentativa = self._repositorio.registrar_extracao(
                noticia_id=noticia_id,
                estado=EstadoExtracao.ERRO_TRANSITORIO,
                codigo_http=erro.codigo_http,
                tipo_conteudo=None,
                bytes_recebidos=0,
                duracao_ms=0,
                mensagem_erro=str(erro),
            )
            return tentativa, None, None
        except (ErroExtracaoPermanente, ErroSegurancaHttp) as erro:
            codigo_http = erro.codigo_http if isinstance(erro, ErroExtracaoPermanente) else None
            tentativa = self._repositorio.registrar_extracao(
                noticia_id=noticia_id,
                estado=EstadoExtracao.ERRO_PERMANENTE,
                codigo_http=codigo_http,
                tipo_conteudo=None,
                bytes_recebidos=0,
                duracao_ms=0,
                mensagem_erro=str(erro),
            )
            return tentativa, None, None

        tentativa = self._repositorio.registrar_extracao(
            noticia_id=noticia_id,
            estado=EstadoExtracao.SUCESSO,
            codigo_http=resultado.codigo_http,
            tipo_conteudo=resultado.tipo_conteudo,
            bytes_recebidos=resultado.bytes_recebidos,
            duracao_ms=resultado.duracao_ms,
            mensagem_erro=None,
        )
        tamanho_conteudo = (
            len(resultado.texto_permitido)
            if resultado.texto_permitido is not None
            else len(resultado.resumo or resultado.titulo)
        )
        versao = self._repositorio.registrar_versao(
            noticia_id=noticia_id,
            hash_conteudo=resultado.hash_conteudo,
            nivel_autorizacao=resultado.nivel_autorizacao,
            contem_texto_integral=resultado.contem_texto_integral,
            titulo_normalizado=resultado.titulo,
            tamanho_caracteres=tamanho_conteudo,
        )
        return tentativa, versao, resultado
