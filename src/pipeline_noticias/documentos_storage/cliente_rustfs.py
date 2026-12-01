"""Cliente S3 compatível com RustFS com confirmação obrigatória via `head_object`."""

from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from typing import Protocol, final

import boto3
from botocore.config import Config as BotoConfig
from botocore.exceptions import BotoCoreError, ClientError

from pipeline_noticias.configuracao_sistema.configuracao_storage import ConfiguracaoStorage
from pipeline_noticias.dominio_noticias.erros_dominio import (
    ErroArmazenamento,
    ErroConfiguracao,
)

MIME_DOCX = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


@final
@dataclass(frozen=True, slots=True)
class MetadadosObjeto:
    """Metadados confirmados de um objeto armazenado no RustFS S3."""

    bucket_s3: str
    chave_objeto: str
    etag_s3: str
    tamanho_bytes: int
    checksum_sha256: str | None


class ProtocoloStorage(Protocol):
    """Contrato abstrato de object storage S3 para upload confirmado e reconciliação."""

    @property
    def bucket_documentos(self) -> str:
        """Retorna o nome do bucket configurado."""

    def garantir_bucket(self) -> None:
        """Garante existência do bucket alvo."""

    def enviar_e_confirmar(
        self,
        *,
        chave_objeto: str,
        conteudo_bytes: bytes,
        checksum_sha256: str,
        metadados_extras: Mapping[str, str] | None = None,
    ) -> MetadadosObjeto:
        """Envia bytes em memória e confirma existência/integridade via `head_object`."""

    def consultar_metadados(self, chave_objeto: str) -> MetadadosObjeto | None:
        """Retorna metadados do objeto no storage ou `None` se inexistente."""


@final
class ClienteRustfs:
    """Adaptador S3 para RustFS usando credenciais exclusivamente via ambiente."""

    def __init__(
        self,
        configuracao: ConfiguracaoStorage,
        *,
        access_key: str,
        secret_key: str,
    ) -> None:
        if not access_key.strip() or not secret_key.strip():
            raise ErroConfiguracao(
                "Credenciais ENL_STORAGE_ACCESS_KEY e ENL_STORAGE_SECRET_KEY são obrigatórias."
            )
        self._configuracao = configuracao
        estilo = "path" if configuracao.usar_path_style else "virtual"
        self._cliente_s3 = boto3.client(
            "s3",
            endpoint_url=configuracao.endpoint_url,
            region_name=configuracao.regiao,
            aws_access_key_id=access_key.strip(),
            aws_secret_access_key=secret_key.strip(),
            config=BotoConfig(
                s3={"addressing_style": estilo},
                retries={"max_attempts": 2, "mode": "standard"},
                connect_timeout=5,
                read_timeout=15,
            ),
        )

    @classmethod
    def a_partir_do_ambiente(
        cls,
        configuracao: ConfiguracaoStorage,
        ambiente: Mapping[str, str] | None = None,
    ) -> ClienteRustfs:
        """Instancia o cliente combinando YAML não secreto com credenciais do ambiente."""
        variaveis = os.environ if ambiente is None else ambiente
        access_key = variaveis.get("ENL_STORAGE_ACCESS_KEY", "").strip()
        secret_key = variaveis.get("ENL_STORAGE_SECRET_KEY", "").strip()
        endpoint = variaveis.get("ENL_STORAGE_ENDPOINT_URL", configuracao.endpoint_url).strip()
        config_efetiva = ConfiguracaoStorage(
            endpoint_url=endpoint,
            regiao=variaveis.get("ENL_STORAGE_REGION", configuracao.regiao).strip(),
            bucket_documentos=variaveis.get(
                "ENL_STORAGE_BUCKET", configuracao.bucket_documentos
            ).strip(),
            prefixo_objetos=configuracao.prefixo_objetos,
            usar_path_style=configuracao.usar_path_style,
        )
        return cls(config_efetiva, access_key=access_key, secret_key=secret_key)

    @property
    def bucket_documentos(self) -> str:
        """Retorna o nome do bucket configurado para documentos DOCX."""
        return self._configuracao.bucket_documentos

    def garantir_bucket(self) -> None:
        """Verifica se o bucket existe e o cria caso necessário."""
        try:
            self._cliente_s3.head_bucket(Bucket=self.bucket_documentos)
        except ClientError as erro:
            codigo = self._extrair_codigo_erro(erro)
            if codigo not in {"404", "NoSuchBucket", "NotFound"}:
                raise ErroArmazenamento(
                    f"Falha ao verificar bucket {self.bucket_documentos!r}: {erro}"
                ) from erro
            try:
                self._cliente_s3.create_bucket(Bucket=self.bucket_documentos)
            except (ClientError, BotoCoreError) as erro_criacao:
                raise ErroArmazenamento(
                    f"Falha ao criar bucket {self.bucket_documentos!r}: {erro_criacao}"
                ) from erro_criacao
        except BotoCoreError as erro:
            raise ErroArmazenamento(
                f"Falha de conexão com RustFS ao verificar bucket: {erro}"
            ) from erro

    def enviar_e_confirmar(
        self,
        *,
        chave_objeto: str,
        conteudo_bytes: bytes,
        checksum_sha256: str,
        metadados_extras: Mapping[str, str] | None = None,
    ) -> MetadadosObjeto:
        """Envia bytes em memória e valida integridade lendo `head_object` em seguida."""
        metadados: dict[str, str] = {"checksum-sha256": checksum_sha256}
        if metadados_extras is not None:
            for chave, valor in metadados_extras.items():
                metadados[chave.lower()] = valor

        try:
            self._cliente_s3.put_object(
                Bucket=self.bucket_documentos,
                Key=chave_objeto,
                Body=conteudo_bytes,
                ContentType=MIME_DOCX,
                Metadata=metadados,
            )
        except (ClientError, BotoCoreError) as erro:
            raise ErroArmazenamento(
                f"Falha ao enviar objeto {chave_objeto!r} para o RustFS: {erro}"
            ) from erro

        confirmado = self.consultar_metadados(chave_objeto)
        if confirmado is None:
            raise ErroArmazenamento(
                f"Objeto {chave_objeto!r} não encontrado no head_object após upload."
            )
        if confirmado.tamanho_bytes != len(conteudo_bytes):
            raise ErroArmazenamento(
                f"Tamanho divergente no RustFS para {chave_objeto!r}: "
                f"esperado={len(conteudo_bytes)}, obtido={confirmado.tamanho_bytes}."
            )
        if confirmado.checksum_sha256 is not None and confirmado.checksum_sha256 != checksum_sha256:
            raise ErroArmazenamento(
                f"Checksum SHA-256 divergente no RustFS para {chave_objeto!r}."
            )
        return confirmado

    def consultar_metadados(self, chave_objeto: str) -> MetadadosObjeto | None:
        """Consulta metadados do objeto no RustFS sem baixar o conteúdo."""
        try:
            resposta = self._cliente_s3.head_object(
                Bucket=self.bucket_documentos,
                Key=chave_objeto,
            )
        except ClientError as erro:
            codigo = self._extrair_codigo_erro(erro)
            if codigo in {"404", "NoSuchKey", "NotFound"}:
                return None
            raise ErroArmazenamento(
                f"Falha ao consultar metadados de {chave_objeto!r} no RustFS: {erro}"
            ) from erro
        except BotoCoreError as erro:
            raise ErroArmazenamento(
                f"Erro de comunicação com RustFS ao consultar {chave_objeto!r}: {erro}"
            ) from erro

        etag = str(resposta.get("ETag", "")).strip()
        tamanho = int(resposta.get("ContentLength", 0))
        meta_bruta = resposta.get("Metadata")
        checksum: str | None = None
        if isinstance(meta_bruta, dict):
            valor_checksum = meta_bruta.get("checksum-sha256")
            if isinstance(valor_checksum, str) and valor_checksum.strip():
                checksum = valor_checksum.strip()

        return MetadadosObjeto(
            bucket_s3=self.bucket_documentos,
            chave_objeto=chave_objeto,
            etag_s3=etag,
            tamanho_bytes=tamanho,
            checksum_sha256=checksum,
        )

    def excluir_objeto(self, chave_objeto: str) -> None:
        """Remove objeto específico (uso restrito a limpeza de testes ou ação aprovada)."""
        try:
            self._cliente_s3.delete_object(Bucket=self.bucket_documentos, Key=chave_objeto)
        except (ClientError, BotoCoreError) as erro:
            raise ErroArmazenamento(
                f"Falha ao remover objeto {chave_objeto!r} do RustFS: {erro}"
            ) from erro

    @staticmethod
    def _extrair_codigo_erro(erro: ClientError) -> str:
        resposta = erro.response
        if isinstance(resposta, dict):
            detalhe = resposta.get("Error")
            if isinstance(detalhe, dict):
                return str(detalhe.get("Code", ""))
        return ""

