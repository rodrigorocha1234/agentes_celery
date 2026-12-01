"""Esquema inicial completo e reversível do pipeline G1 RSS -> DOCX -> RustFS.

Revision ID: 20261130_0001
Revises:
Create Date: 2026-11-30 22:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "20261130_0001"
down_revision: str | Sequence[str] | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Cria todas as tabelas, constraints e índices operacionais."""
    op.create_table(
        "feeds_rss",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("codigo_feed", sa.String(length=64), nullable=False),
        sa.Column("nome_feed", sa.String(length=120), nullable=False),
        sa.Column("url_rss", sa.String(length=2048), nullable=False),
        sa.Column("nivel_autorizacao", sa.String(length=40), nullable=False),
        sa.Column("ativo", sa.Boolean(), nullable=False, server_default=sa.text("true")),
        sa.Column("intervalo_segundos", sa.Integer(), nullable=False, server_default="300"),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("identificador", name="pk_feeds_rss"),
        sa.UniqueConstraint("codigo_feed", name="uq_feeds_rss_codigo_feed"),
        sa.UniqueConstraint("url_rss", name="uq_feeds_rss_url_rss"),
        sa.CheckConstraint("intervalo_segundos >= 30", name="ck_feeds_rss_intervalo_minimo"),
    )

    op.create_table(
        "noticias",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("url_canonica", sa.String(length=2048), nullable=False),
        sa.Column("guid_rss", sa.String(length=512), nullable=True),
        sa.Column("titulo", sa.String(length=512), nullable=False),
        sa.Column("resumo_rss", sa.Text(), nullable=True),
        sa.Column("publicada_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "estado_atual", sa.String(length=40), nullable=False, server_default="descoberta"
        ),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("identificador", name="pk_noticias"),
        sa.UniqueConstraint("url_canonica", name="uq_noticias_url_canonica"),
    )
    op.create_index(
        "ix_noticias_guid_rss_unico",
        "noticias",
        ["guid_rss"],
        unique=True,
        postgresql_where=sa.text("guid_rss IS NOT NULL"),
    )
    op.create_index("ix_noticias_estado_atual", "noticias", ["estado_atual"], unique=False)

    op.create_table(
        "vinculos_feed_noticia",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("feed_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("noticia_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("descoberta_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("identificador", name="pk_vinculos_feed_noticia"),
        sa.ForeignKeyConstraint(
            ["feed_id"],
            ["feeds_rss.identificador"],
            name="fk_vinculos_feed_noticia_feed_id_feeds_rss",
            ondelete="RESTRICT",
        ),
        sa.ForeignKeyConstraint(
            ["noticia_id"],
            ["noticias.identificador"],
            name="fk_vinculos_feed_noticia_noticia_id_noticias",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("feed_id", "noticia_id", name="uq_vinculos_feed_noticia_par"),
    )
    op.create_index("ix_vinculos_noticia_id", "vinculos_feed_noticia", ["noticia_id"], unique=False)

    op.create_table(
        "versoes_noticia",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("noticia_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("numero_versao", sa.Integer(), nullable=False),
        sa.Column("hash_conteudo", sa.String(length=64), nullable=False),
        sa.Column("nivel_autorizacao", sa.String(length=40), nullable=False),
        sa.Column(
            "contem_texto_integral",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("false"),
        ),
        sa.Column("titulo_normalizado", sa.String(length=512), nullable=False),
        sa.Column("tamanho_caracteres", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("identificador", name="pk_versoes_noticia"),
        sa.ForeignKeyConstraint(
            ["noticia_id"],
            ["noticias.identificador"],
            name="fk_versoes_noticia_noticia_id_noticias",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint("noticia_id", "hash_conteudo", name="uq_versoes_noticia_hash"),
        sa.UniqueConstraint("noticia_id", "numero_versao", name="uq_versoes_noticia_numero"),
        sa.CheckConstraint("numero_versao >= 1", name="ck_versoes_noticia_numero_versao_positivo"),
        sa.CheckConstraint(
            "tamanho_caracteres >= 0", name="ck_versoes_noticia_tamanho_caracteres_nao_negativo"
        ),
        sa.CheckConstraint(
            "(NOT contem_texto_integral) OR (nivel_autorizacao = 'texto_integral_autorizado')",
            name="ck_versoes_noticia_politica_texto_integral",
        ),
    )

    op.create_table(
        "tentativas_extracao",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("noticia_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("numero_tentativa", sa.Integer(), nullable=False),
        sa.Column("estado", sa.String(length=40), nullable=False),
        sa.Column("codigo_http", sa.Integer(), nullable=True),
        sa.Column("tipo_conteudo", sa.String(length=128), nullable=True),
        sa.Column("bytes_recebidos", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("duracao_ms", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("mensagem_erro", sa.Text(), nullable=True),
        sa.Column("iniciada_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finalizada_em", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("identificador", name="pk_tentativas_extracao"),
        sa.ForeignKeyConstraint(
            ["noticia_id"],
            ["noticias.identificador"],
            name="fk_tentativas_extracao_noticia_id_noticias",
            ondelete="CASCADE",
        ),
        sa.UniqueConstraint(
            "noticia_id", "numero_tentativa", name="uq_extracao_noticia_tentativa"
        ),
        sa.CheckConstraint(
            "numero_tentativa >= 1", name="ck_tentativas_extracao_numero_tentativa_positivo"
        ),
        sa.CheckConstraint(
            "bytes_recebidos >= 0", name="ck_tentativas_extracao_bytes_nao_negativos"
        ),
        sa.CheckConstraint("duracao_ms >= 0", name="ck_tentativas_extracao_duracao_nao_negativa"),
    )
    op.create_index(
        "ix_tentativas_extracao_estado", "tentativas_extracao", ["estado"], unique=False
    )

    op.create_table(
        "documentos_docx",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("noticia_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("versao_id", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("bucket_s3", sa.String(length=63), nullable=False),
        sa.Column("chave_objeto", sa.String(length=512), nullable=False),
        sa.Column("checksum_sha256", sa.String(length=64), nullable=False),
        sa.Column("etag_s3", sa.String(length=128), nullable=True),
        sa.Column("tamanho_bytes", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("estado", sa.String(length=40), nullable=False, server_default="pendente_upload"),
        sa.Column("confirmado_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("atualizado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("identificador", name="pk_documentos_docx"),
        sa.ForeignKeyConstraint(
            ["noticia_id"],
            ["noticias.identificador"],
            name="fk_documentos_docx_noticia_id_noticias",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["versao_id"],
            ["versoes_noticia.identificador"],
            name="fk_documentos_docx_versao_id_versoes_noticia",
            ondelete="RESTRICT",
        ),
        sa.UniqueConstraint("bucket_s3", "chave_objeto", name="uq_documentos_bucket_chave"),
        sa.UniqueConstraint("versao_id", name="uq_documentos_versao_id"),
        sa.CheckConstraint(
            "tamanho_bytes >= 0", name="ck_documentos_docx_tamanho_bytes_nao_negativo"
        ),
        sa.CheckConstraint(
            "(estado <> 'armazenado') OR (confirmado_em IS NOT NULL)",
            name="ck_documentos_docx_confirmacao_obrigatoria_armazenado",
        ),
    )
    op.create_index("ix_documentos_docx_estado", "documentos_docx", ["estado"], unique=False)

    op.create_table(
        "execucoes_pipeline",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("etapa_pipeline", sa.String(length=64), nullable=False),
        sa.Column("feed_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("correlacao_id", sa.String(length=128), nullable=False),
        sa.Column("estado", sa.String(length=40), nullable=False, server_default="iniciada"),
        sa.Column("itens_processados", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("itens_falha", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("mensagem_resumo", sa.Text(), nullable=True),
        sa.Column("iniciada_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("finalizada_em", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("identificador", name="pk_execucoes_pipeline"),
        sa.ForeignKeyConstraint(
            ["feed_id"],
            ["feeds_rss.identificador"],
            name="fk_execucoes_pipeline_feed_id_feeds_rss",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "itens_processados >= 0", name="ck_execucoes_pipeline_itens_processados_nao_negativos"
        ),
        sa.CheckConstraint(
            "itens_falha >= 0", name="ck_execucoes_pipeline_itens_falha_nao_negativos"
        ),
    )
    op.create_index(
        "ix_execucoes_pipeline_correlacao", "execucoes_pipeline", ["correlacao_id"], unique=False
    )
    op.create_index("ix_execucoes_pipeline_estado", "execucoes_pipeline", ["estado"], unique=False)

    op.create_table(
        "incidentes_operacionais",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("tipo_incidente", sa.String(length=64), nullable=False),
        sa.Column("severidade", sa.String(length=16), nullable=False),
        sa.Column("estado", sa.String(length=40), nullable=False, server_default="aberto"),
        sa.Column("noticia_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("documento_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("descricao", sa.Text(), nullable=False),
        sa.Column(
            "detalhes_json",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("aberto_em", sa.DateTime(timezone=True), nullable=False),
        sa.Column("resolvido_em", sa.DateTime(timezone=True), nullable=True),
        sa.PrimaryKeyConstraint("identificador", name="pk_incidentes_operacionais"),
        sa.ForeignKeyConstraint(
            ["noticia_id"],
            ["noticias.identificador"],
            name="fk_incidentes_operacionais_noticia_id_noticias",
            ondelete="SET NULL",
        ),
        sa.ForeignKeyConstraint(
            ["documento_id"],
            ["documentos_docx.identificador"],
            name="fk_incidentes_operacionais_documento_id_documentos_docx",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "severidade IN ('baixa', 'media', 'alta', 'critica')",
            name="ck_incidentes_operacionais_severidade_permitida",
        ),
    )
    op.create_index(
        "ix_incidentes_estado_severidade",
        "incidentes_operacionais",
        ["estado", "severidade"],
        unique=False,
    )

    op.create_table(
        "decisoes_agentes",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("incidente_id", postgresql.UUID(as_uuid=True), nullable=True),
        sa.Column("agente_origem", sa.String(length=64), nullable=False),
        sa.Column("acao_proposta", sa.String(length=128), nullable=False),
        sa.Column(
            "exige_aprovacao_humana",
            sa.Boolean(),
            nullable=False,
            server_default=sa.text("true"),
        ),
        sa.Column("estado", sa.String(length=40), nullable=False, server_default="proposta"),
        sa.Column("justificativa", sa.Text(), nullable=False),
        sa.Column("aprovador_humano", sa.String(length=128), nullable=True),
        sa.Column("decidida_em", sa.DateTime(timezone=True), nullable=True),
        sa.Column("criado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("identificador", name="pk_decisoes_agentes"),
        sa.ForeignKeyConstraint(
            ["incidente_id"],
            ["incidentes_operacionais.identificador"],
            name="fk_decisoes_agentes_incidente_id_incidentes_operacionais",
            ondelete="SET NULL",
        ),
        sa.CheckConstraint(
            "(estado <> 'aprovada') OR (aprovador_humano IS NOT NULL)",
            name="ck_decisoes_agentes_aprovador_obrigatorio",
        ),
    )
    op.create_index("ix_decisoes_agentes_estado", "decisoes_agentes", ["estado"], unique=False)

    op.create_table(
        "trilha_auditoria",
        sa.Column("identificador", postgresql.UUID(as_uuid=True), nullable=False),
        sa.Column("ator", sa.String(length=128), nullable=False),
        sa.Column("acao", sa.String(length=128), nullable=False),
        sa.Column("entidade_tipo", sa.String(length=64), nullable=False),
        sa.Column("entidade_id", sa.String(length=128), nullable=False),
        sa.Column("correlacao_id", sa.String(length=128), nullable=False),
        sa.Column(
            "dados_evento",
            postgresql.JSONB(astext_type=sa.Text()),
            nullable=False,
            server_default=sa.text("'{}'::jsonb"),
        ),
        sa.Column("registrado_em", sa.DateTime(timezone=True), nullable=False),
        sa.PrimaryKeyConstraint("identificador", name="pk_trilha_auditoria"),
    )
    op.create_index(
        "ix_trilha_auditoria_entidade",
        "trilha_auditoria",
        ["entidade_tipo", "entidade_id"],
        unique=False,
    )
    op.create_index(
        "ix_trilha_auditoria_correlacao", "trilha_auditoria", ["correlacao_id"], unique=False
    )


def downgrade() -> None:
    """Remove o esquema na ordem reversa das dependências de chave estrangeira."""
    op.drop_index("ix_trilha_auditoria_correlacao", table_name="trilha_auditoria")
    op.drop_index("ix_trilha_auditoria_entidade", table_name="trilha_auditoria")
    op.drop_table("trilha_auditoria")

    op.drop_index("ix_decisoes_agentes_estado", table_name="decisoes_agentes")
    op.drop_table("decisoes_agentes")

    op.drop_index("ix_incidentes_estado_severidade", table_name="incidentes_operacionais")
    op.drop_table("incidentes_operacionais")

    op.drop_index("ix_execucoes_pipeline_estado", table_name="execucoes_pipeline")
    op.drop_index("ix_execucoes_pipeline_correlacao", table_name="execucoes_pipeline")
    op.drop_table("execucoes_pipeline")

    op.drop_index("ix_documentos_docx_estado", table_name="documentos_docx")
    op.drop_table("documentos_docx")

    op.drop_index("ix_tentativas_extracao_estado", table_name="tentativas_extracao")
    op.drop_table("tentativas_extracao")

    op.drop_table("versoes_noticia")

    op.drop_index("ix_vinculos_noticia_id", table_name="vinculos_feed_noticia")
    op.drop_table("vinculos_feed_noticia")

    op.drop_index("ix_noticias_estado_atual", table_name="noticias")
    op.drop_index("ix_noticias_guid_rss_unico", table_name="noticias")
    op.drop_table("noticias")

    op.drop_table("feeds_rss")
