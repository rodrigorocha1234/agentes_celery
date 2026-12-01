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

