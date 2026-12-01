# Etapa 2 — Domínio, contratos e PostgreSQL

## Tarefas
- Definir modelos tipados de feeds, notícia, versões, extração, documento, execução, incidente, decisão e auditoria.
- Criar schema PostgreSQL via SQLAlchemy/Alembic, com transações, índices, constraints, relacionamento notícia-feed e upsert concorrente.
- Implementar Repository e migrações reversíveis, sem DDL autônomo de LLM.
- Configurar YAML/Pydantic e camada de persistência de metadados.

## Aceite
Testes unitários, integração PostgreSQL e colisão entre workers sem notícias duplicadas. Conferência de migrações e aprovação explícita.
