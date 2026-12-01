# ADR-001 — Python 3.11, Storage RustFS e Estratégia de Infraestrutura

- **Status:** Proposto para aprovação na Etapa 1
- **Data:** 2026-11-30
- **Contexto:** Projeto Agentic Database Engineer — G1 RSS → DOCX → RustFS

---

## 1. Contexto

O workspace `agentes_celery` possui um `docker-compose.yaml` pré-existente (`enterprise-news-lakehouse`) contendo duas pilhas na mesma rede `news-network` (`172.28.50.0/24`):
1. Uma pilha legada (serviços sem profile: `rabbitmq`, `app`, `worker_*`, `flower`, `prometheus`, `grafana`) e `storage` sob o profile `servico_ml`.
2. Uma pilha isolada sob o profile `enl_fundacao` (`enl_rabbitmq`, `enl_postgres`, `enl_storage`), já ativa e com todos os três containers reportando estado `healthy`.

Além disso, o projeto possui restrições normativas explícitas:
- Exceção aprovada para **Python 3.11** (em vez da regra geral Python 3.12+).
- Proibição de persistir datasets, HTML, DOCX, checkpoints ou artefatos de dados no disco local.
- Preservação de serviços, dados e volumes já existentes; novos volumes operacionais devem residir na raiz do repositório.

---

## 2. Decisões

### Decisão 2.1 — Runtime Python 3.11 com tipagem estrita
- Adotar **Python 3.11** como versão oficial tanto no ambiente virtual local (`.venv` em `3.11.18`) quanto nas imagens Docker (`python:3.11-slim`).
- Utilizar `typing_extensions.override` no lugar de `typing.override` (indisponível em 3.11).
- Manter checagem de tipos `strict` (`mypy` / `pyright`) com proibição absoluta de `Any`.

### Decisão 2.2 — RustFS como único armazenamento permanente de artefatos do pipeline
- Todos os documentos DOCX e artefatos permitidos do pipeline serão gerados **em memória** (`io.BytesIO`) e persistidos exclusivamente no **RustFS** via API S3 (`boto3` com `endpoint_url` explícito e `addressing_style="path"`).
- **Nenhum dado de negócio** (feeds brutos, HTML, DOCX, checkpoints de execução) será gravado em disco local.
- Toda conclusão de upload exige confirmação de leitura de metadados (`head_object` validando existência, `ContentLength` e checksum/ETag) antes da atualização de estado no PostgreSQL.

### Decisão 2.3 — PostgreSQL 16 como fonte de verdade transacional e auditoria
- Utilizar `enl_postgres` (`postgres:16-alpine`) para armazenar feeds, notícias, vínculos feed/notícia, tentativas, metadados de documentos, incidentes, decisões de agentes, trilha de auditoria e estados/checkpoints do LangGraph.
- Garantir deduplicação sob concorrência com constraints únicos e transações idempotentes.

### Decisão 2.4 — Pilha-alvo de infraestrutura (`enl_fundacao`) e governança de volumes
- Adotar os serviços já saudáveis do profile `enl_fundacao` (`enl_rabbitmq`, `enl_postgres`, `enl_storage`) como base do novo sistema, evitando conflito com o broker e workers legados (`rabbitmq`, `worker_*`).
- **Não mover, renomear nem apagar** volumes existentes em `./volumes/enl_*` nem na raiz (`./rabbitmq_data`, etc.).
- Caso novos serviços operacionais venham a exigir volumes persistentes futuros, esses **novos** volumes serão criados diretamente na **raiz do repositório** (ex.: `./g1_celerybeat_data`) e documentados como exceções de infraestrutura.

---

## 3. Alternativas Consideradas

1. **Reutilizar o `rabbitmq` legado e ativar `storage` (`servico_ml`):**
   - *Rejeitada:* compartilha broker/vhost com workers legados ativos (`worker_rss_ingestion`, `worker_rss_processar_noticia`), aumentando risco de interferência operacional, além de exigir criação de um novo PostgreSQL fora do padrão já saudável de `enl_fundacao`.
2. **Armazenar DOCX em disco local com sincronização assíncrona para S3:**
   - *Rejeitada:* viola diretamente a restrição imutável de não persistir artefatos de dados em disco local e cria risco de vazamento de dados/desincronização em caso de falha de container.

---

## 4. Consequências e Mitigações

- **Positivas:** isolamento claro em relação aos serviços legados; zero necessidade de alterar o `docker-compose.yaml` na Etapa 1; aderência integral à política de zero dados do pipeline em disco local.
- **Riscos e mitigações:**
  - *RustFS em versão alpha (`1.0.0-alpha.83`):* mitigar na Etapa 5 com testes de integração reais (`put_object`, `head_object`, ETag/metadados) e fila `news.recovery` para reconciliação DB ↔ S3.
  - *Credenciais com fallback inline no Compose `enl_*`:* mitigar mediante proposta formal de endurecimento (`:?`) em `docs/arquitetura/03-proposta-compose-e-dependencias.md`, aplicada somente após aprovação explícita do usuário.
  - *Container `enl_celery_worker_rss` atualmente `unhealthy`:* manter registrado como pendência conhecida até a Etapa 6, quando os novos workers e healthchecks forem configurados e aprovados.

