"""Gerenciador de engine e sessões transacionais SQLAlchemy para PostgreSQL."""

from __future__ import annotations

from collections.abc import Iterator
from contextlib import contextmanager
from typing import final

from sqlalchemy import Engine, create_engine
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from pipeline_noticias.configuracao_sistema.configuracao_banco import ConfiguracaoBanco
from pipeline_noticias.dominio_noticias.erros_dominio import ErroPersistencia


@final
class GerenciadorSessao:
    """Encapsula o ciclo de vida do pool de conexões e sessões transacionais."""

    def __init__(self, dsn_postgres: str, configuracao_banco: ConfiguracaoBanco) -> None:
        self._engine: Engine = create_engine(
            dsn_postgres,
            pool_size=configuracao_banco.tamanho_pool,
            max_overflow=configuracao_banco.estouro_maximo_pool,
            pool_pre_ping=True,
            echo=configuracao_banco.ecoar_sql,
            connect_args={"connect_timeout": configuracao_banco.timeout_conexao_segundos},
        )
        self._fabrica_sessao: sessionmaker[Session] = sessionmaker(
            bind=self._engine,
            expire_on_commit=False,
            autoflush=False,
        )

    @property
    def engine(self) -> Engine:
        """Retorna a engine SQLAlchemy subjacente."""
        return self._engine

    @contextmanager
    def abrir_sessao(self) -> Iterator[Session]:
        """Abre sessão com commit automático em sucesso e rollback garantido em erro."""
        sessao = self._fabrica_sessao()
        try:
            yield sessao
            sessao.commit()
        except SQLAlchemyError as erro:
            sessao.rollback()
            raise ErroPersistencia(f"Erro transacional no PostgreSQL: {erro}") from erro
        except Exception:
            sessao.rollback()
            raise
        finally:
            sessao.close()

    def encerrar(self) -> None:
        """Libera todas as conexões do pool."""
        self._engine.dispose()

