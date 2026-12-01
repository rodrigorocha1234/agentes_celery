"""Hierarquia de exceções específicas do domínio do pipeline de notícias."""

from __future__ import annotations


class ErroDominio(Exception):
    """Exceção base para falhas de negócio e persistência do pipeline."""


class ErroConfiguracao(ErroDominio):
    """Erro ao carregar ou validar configuração YAML ou variáveis de ambiente."""


class ErroValidacao(ErroDominio):
    """Erro de violação de invariante ou contrato de entidade de domínio."""


class ErroPersistencia(ErroDominio):
    """Erro de leitura, escrita ou transação no banco de dados PostgreSQL."""


class ErroConcorrencia(ErroPersistencia):
    """Erro de conflito transacional ou concorrência não recuperável."""


class ErroRegistroInexistente(ErroPersistencia):
    """Erro quando um registro esperado não é encontrado no repositório."""


class ErroColetaRss(ErroDominio):
    """Erro ao baixar ou interpretar um feed RSS/Atom."""


class ErroSegurancaHttp(ErroDominio):
    """Erro por violação de allowlist, esquema inseguro ou proteção SSRF."""


class ErroAcessoBloqueado(ErroDominio):
    """Erro por bloqueio explícito do servidor (HTTP 403/429 ou robots.txt)."""

    def __init__(
        self, mensagem: str, *, codigo_http: int | None = None, por_robots: bool = False
    ) -> None:
        super().__init__(mensagem)
        self.codigo_http = codigo_http
        self.por_robots = por_robots


class ErroExtracaoTransitorio(ErroDominio):
    """Erro temporário de rede, timeout ou HTTP 5xx elegível a retry limitado."""

    def __init__(self, mensagem: str, *, codigo_http: int | None = None) -> None:
        super().__init__(mensagem)
        self.codigo_http = codigo_http


class ErroExtracaoPermanente(ErroDominio):
    """Erro estrutural ou permanente (HTTP 4xx, excesso de redirects/bytes ou HTML inválido)."""

    def __init__(self, mensagem: str, *, codigo_http: int | None = None) -> None:
        super().__init__(mensagem)
        self.codigo_http = codigo_http


class ErroArmazenamento(ErroDominio):
    """Erro de upload, leitura de metadados ou integridade no RustFS S3."""

