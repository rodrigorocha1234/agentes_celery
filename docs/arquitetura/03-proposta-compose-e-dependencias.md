# Proposta de Ajustes no Docker Compose e Matriz de Dependências — Etapa 1

> **Aviso de governança:** este documento contém exclusivamente **propostas** para etapas futuras. Nenhuma alteração foi aplicada ao `docker-compose.yaml`, `requirements.txt` ou `.env.example` na Etapa 1.

---

## 1. Matriz de Dependências Python 3.11

Estado atual em `requirements.txt`: `celery`, `prometheus-client`, `feedparser`, `requests`, `boto3`, `psycopg[binary]`, `pytest`.  
Estado atual no `.venv`: `Python 3.11.18` apenas com `pip 26.3`.

| Categoria | Pacote proposto | Etapa de introdução | Finalidade |
|---|---|---|---|
| Tipagem / Qualidade | `typing-extensions` | Etapa 2 | Fornecer `typing_extensions.override` em Python 3.11 |
| Tipagem / Qualidade | `mypy` (e stubs `types-PyYAML`, `types-requests`) ou `pyright` | Etapa 2 | Type checking `strict` sem `Any` |
| Tipagem / Qualidade | `ruff` | Etapa 2 | Lint e formatação automatizada |
| Testes | `pytest`, `pytest-cov` | Etapa 2 | Testes unitários, integração, contrato e cobertura |
| Configuração | `pydantic>=2.7`, `PyYAML>=6.0` | Etapa 2 | Validação estrita de configurações YAML |
| Banco / Migrações | `SQLAlchemy>=2.0`, `alembic>=1.13`, `psycopg[binary]>=3.2` | Etapa 2 | Modelos tipados, transações seguras e migrações versionadas |
| Coleta RSS | `feedparser>=6.0.11` | Etapa 3 | Parse de feeds RSS configurados |
| Extração Web | `httpx>=0.27`, `beautifulsoup4>=4.12`, `lxml>=5.2` | Etapa 4 | Cliente HTTP seguro com controle de redirects/timeout/streaming e parse HTML |
| Documentos / Storage | `python-docx>=1.1`, `boto3>=1.34`, `boto3-stubs[s3]` | Etapa 5 | Geração de DOCX em memória (`BytesIO`) e cliente S3 tipado para RustFS |
| Mensageria / Workers | `celery>=5.4,<6.0` | Etapa 3 / 6 | Agendamento Beat e workers distribuídos por fila |
| Agentes | `langchain-core`, `langgraph`, `langgraph-checkpoint-postgres` | Etapa 7 | Agentes Database, Recovery e Quality com ferramentas somente leitura e human-in-the-loop |
| Observabilidade | `prometheus-client>=0.20`, `structlog>=24.1` | Etapa 8 | Métricas Prometheus e logs estruturados correlacionados |

---

## 2. Proposta de Alterações no `docker-compose.yaml` (Somente Mediante Aprovação Futura)

Nenhuma alteração no `docker-compose.yaml` é necessária para a Etapa 1 nem para testes unitários da Etapa 2 (pois `enl_postgres`, `enl_rabbitmq` e `enl_storage` já estão ativos e `healthy`).

As mudanças abaixo são propostas para aprovação nas etapas indicadas:

### 2.1 Endurecimento de segredos em `enl_fundacao` (Etapa 2 ou 6)
Substituir fallbacks de senha inline por erro explícito (`:?`), alinhando ao padrão já usado em `rabbitmq` e `storage`:

```yaml
# Proposta ilustrativa (não aplicada)
enl_rabbitmq:
  environment:
    RABBITMQ_DEFAULT_PASS: ${ENL_RABBITMQ_PASSWORD:?Defina ENL_RABBITMQ_PASSWORD no .env}

enl_postgres:
  environment:
    POSTGRES_PASSWORD: ${ENL_POSTGRES_PASSWORD:?Defina ENL_POSTGRES_PASSWORD no .env}

enl_storage:
  environment:
    RUSTFS_ACCESS_KEY: ${ENL_STORAGE_ACCESS_KEY:?Defina ENL_STORAGE_ACCESS_KEY no .env}
    RUSTFS_SECRET_KEY: ${ENL_STORAGE_SECRET_KEY:?Defina ENL_STORAGE_SECRET_KEY no .env}
```

### 2.2 Alinhamento de workers Celery e correção do healthcheck `unhealthy` (Etapa 6)
- Atualizar `enl_celery_worker_rss` e `enl_celery_beat` (ou adicionar serviços dedicados sob profile específico) para apontar para o novo pacote Python (com módulos de duas palavras em português), com `command` explícito consumindo as filas configuráveis:
  - `rss.discovery`
  - `news.scraping`
  - `news.validation`
  - `news.documents`
  - `news.storage`
  - `news.recovery`
- Corrigir o healthcheck atual de `enl_celery_worker_rss` (`import enterprise_news` → verificação do novo pacote / `celery inspect ping`), eliminando o estado `unhealthy` observado na inspeção.
- Passar variáveis não secretas de conexão (`ENL_POSTGRES_*`, `ENL_STORAGE_*`, `ENL_CONFIG_YAML_PATH`) aos workers via `environment`.
- Caso seja criado algum **novo** volume operacional (ex.: beat schedule separado do legado), montá-lo diretamente na **raiz do repositório**, preservando `./volumes/enl_*` existentes sem mover nem apagar.

### 2.3 Observabilidade da pilha `enl_*` (Etapa 8)
- Montar `./config/rabbitmq/enabled_plugins:/etc/rabbitmq/enabled_plugins:ro` em `enl_rabbitmq` para expor métricas Prometheus na porta `15692` interna.
- Adicionar jobs de scrape em `config/prometheus/prometheus.yml` para `enl_rabbitmq:15692` e métricas dos novos workers.

---

## 3. Variáveis Adicionais Previstas para `.env.example` (Etapas Futuras)

Sem valores secretos hardcoded:
- `ENL_STORAGE_BUCKET=g1-noticias-docx` (ou nome definido no YAML/ambiente)
- `ENL_CONFIG_YAML_PATH=config/pipeline_noticias.yaml`
- `ENL_LLM_PROVIDER=` (Etapa 7)
- `ENL_LLM_API_KEY=` (Etapa 7 — segredo exclusivamente em `.env`/secret manager)

