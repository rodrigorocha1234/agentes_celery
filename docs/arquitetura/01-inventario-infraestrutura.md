# Inventário Real de Infraestrutura — Etapa 1

**Projeto Compose:** `enterprise-news-lakehouse`  
**Fonte:** inspeção não destrutiva de `docker-compose.yaml`, `.env.example`, `scripts_dockerfile/*`, `config/*`, `requirements.txt`, `.venv` e `docker compose ps -a`.  
**Segurança:** nenhum valor secreto de `.env` foi lido ou registrado neste documento.

---

## 1. Ambiente de Execução e Ferramentas

| Componente | Versão / Estado Observado | Observação |
|---|---|---|
| Sistema Operacional | Linux | Host local de desenvolvimento |
| Docker Engine | `29.9.3` (build `5457199`) | Daemon ativo |
| Docker Compose | `v5.7.0` | `docker compose config --quiet` válido |
| Python (sistema) | `Python 3.12.3` (`python3`) e `/usr/bin/python3.11` | Binário 3.11 presente no host |
| Python (`.venv`) | `Python 3.11.18` | Apenas `pip 26.3` instalado; sem pacotes do projeto ou de QA |
| Imagem base Dockerfiles | `python:3.11-slim` | Usada em `celery.Dockerfile` e `app_prometheus.Dockerfile` |

---

## 2. Rede e Isolamento

- **Rede única:** `news-network`
- **Driver:** `bridge`
- **Sub-rede IPAM:** `172.28.50.0/24`
- **Alocação de IPs fixos:**
  - `172.28.50.10` — `rabbitmq` (legado)
  - `172.28.50.20` a `172.28.50.28` — serviços legados (`app`, workers, `flower`, `prometheus`, `grafana`, `storage`)
  - `172.28.50.40` a `172.28.50.44` e `172.28.50.48` — serviços `enl_*` (`enl_rabbitmq`, `enl_postgres`, `enl_storage`, `enl_celery_worker_rss`, `enl_celery_beat`, `enl_loki`)
- **Exposição no host:** todas as portas mapeadas fazem bind estrito em `127.0.0.1` (não expostas em `0.0.0.0`), mitigando exposição acidental na rede externa.

---

## 3. Matriz de Serviços no `docker-compose.yaml`

### 3.1 Pilha Padrão (sem profile — preservada)

| Serviço | Container | Imagem / Build | IP | Portas (`127.0.0.1`) | Healthcheck | Status Observado |
|---|---|---|---|---|---|---|
| `rabbitmq` | `news_rabbitmq` | `rabbitmq:4-management` | `172.28.50.10` | `5672`, `15672`, `15692` | `rabbitmq-diagnostics -q ping` | Up (`healthy`) |
| `app` | `rss_app` | `app_prometheus.Dockerfile` | `172.28.50.20` | `8000` | Ausente | Up |
| `worker_celery_beat` | `worker_celery_beat` | `celery.Dockerfile` | `172.28.50.21` | — | Ausente | Up |
| `worker_rss_ingestion` | `worker_rss_ingestion` | `celery.Dockerfile` | `172.28.50.22` | — | Ausente | Up |
| `worker_rss_processar_noticia` | `worker_rss_processar_noticia` | `celery.Dockerfile` | `172.28.50.23` | — | Ausente | Up |
| `worker_monitoramento` | `worker_monitoramento` | `celery.Dockerfile` | `172.28.50.24` | — | Ausente | Up |
| `flower` | `flower` | `mher/flower:latest` | `172.28.50.25` | `5555` | Ausente | Up |
| `prometheus` | `prometheus` | `prom/prometheus` | `172.28.50.26` | `9090` | Ausente | Up |
| `grafana` | `grafana` | `grafana/grafana` | `172.28.50.27` | `3000` | Ausente | Up |

### 3.2 Serviços com Profiles

| Serviço | Container | Profile | Imagem / Build | IP | Portas (`127.0.0.1`) | Healthcheck | Status Observado |
|---|---|---|---|---|---|---|---|
| `storage` | `storage` | `servico_ml` | `rustfs/rustfs:1.0.0-alpha.83` | `172.28.50.28` | `9000`, `9001` | Ausente | Inativo |
| `enl_rabbitmq` | `enl_rabbitmq` | `enl_fundacao` | `rabbitmq:4-management` | `172.28.50.40` | `${ENL_RABBITMQ_PORT:-5673}`, `${ENL_RABBITMQ_MGMT_PORT:-15673}` | `rabbitmq-diagnostics -q ping` | Up (`healthy`) |
| `enl_postgres` | `enl_postgres` | `enl_fundacao` | `postgres:16-alpine` | `172.28.50.41` | `${ENL_POSTGRES_PORT:-5433}` | `pg_isready` | Up (`healthy`) |
| `enl_storage` | `enl_storage` | `enl_fundacao` | `rustfs/rustfs:1.0.0-alpha.83` | `172.28.50.42` | `${ENL_STORAGE_PORT:-9010}`, `${ENL_STORAGE_CONSOLE_PORT:-9011}` | HTTP `/health` ou TCP `9000` | Up (`healthy`) |
| `enl_celery_worker_rss` | `enl_celery_worker_rss` | `enl_ingestao` | `celery.Dockerfile` | `172.28.50.43` | — | `python3 -c 'import enterprise_news'` | Up (**`unhealthy`**) |
| `enl_celery_beat` | `enl_celery_beat` | `enl_ingestao` | `celery.Dockerfile` | `172.28.50.44` | — | `test -d /app/celerybeat` | Up (`healthy`) |
| `enl_loki` | `enl_loki` | `enl_analytics` | `grafana/loki:3.1.0` | `172.28.50.48` | `${ENL_LOKI_PORT:-3100}` | `wget /ready` | Inativo |

---

## 4. Volumes e Arquivos de Configuração

### 4.1 Volumes na Raiz (serviços legados — preservados)
- `./rabbitmq_data` → `/var/lib/rabbitmq` (`rabbitmq`)
- `./celerybeat_data` → `/app/celerybeat` (`worker_celery_beat`)
- `./flower_data` → `/data` (`flower`)
- `./prometheus_data` → `/prometheus` (`prometheus`)
- `./prometheus_multiproc` → `/tmp/prometheus` (`app` e workers legados)
- `./grafana_data` → `/var/lib/grafana` (`grafana`)
- `./storage-data` → `/data` (`storage`, profile `servico_ml`)

### 4.2 Volumes em `./volumes/` (serviços `enl_*` — existentes, não mover/apagar)
- `./volumes/enl_rabbitmq` → `/var/lib/rabbitmq`
- `./volumes/enl_postgres` → `/var/lib/postgresql/data`
- `./volumes/enl_storage` → `/data`
- `./volumes/enl_celerybeat` → `/app/celerybeat`
- `./volumes/enl_prometheus_multiproc` → `/tmp/prometheus`
- `./volumes/enl_loki` → `/loki`
- Diretórios residuais existentes em `./volumes/` sem serviço ativo no Compose atual: `enl_openmetadata`, `enl_spark_*`, `enl_superset`, `enl_trino*`.

> **Regra de governança:** volumes existentes não devem ser movidos ou apagados. Qualquer **novo** volume operacional criado a partir deste projeto deverá ficar diretamente na raiz do repositório.

### 4.3 Configurações existentes
- `config/rabbitmq/enabled_plugins`: `[rabbitmq_management,rabbitmq_prometheus].` (montado apenas no `rabbitmq` legado; `enl_rabbitmq` não monta este arquivo).
- `config/prometheus/prometheus.yml`: coleta `prometheus:9090`, `app:8000`, `flower:5555` e `rabbitmq:15692`.

---

## 5. Variáveis de Ambiente Necessárias (sem segredos)

Conforme `.env.example` e `docker-compose.yaml`:

| Grupo | Variáveis | Obrigatória no Compose? |
|---|---|---|
| Comum | `TZ` | Padrão `America/Sao_Paulo` |
| Legado | `RABBITMQ_USER`, `RABBITMQ_PASSWORD`, `AWS_DEFAULT_REGION`, `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, `RUSTFS_CONSOLE_ENABLE`, `GRAFANA_ADMIN_PASSWORD` | Senhas/chaves obrigatórias via `:?` |
| `enl_fundacao` (alvo recomendado) | `ENL_RABBITMQ_USER`, `ENL_RABBITMQ_PASSWORD`, `ENL_RABBITMQ_VHOST`, `ENL_RABBITMQ_PORT`, `ENL_RABBITMQ_MGMT_PORT`, `ENL_POSTGRES_USER`, `ENL_POSTGRES_PASSWORD`, `ENL_POSTGRES_DB`, `ENL_POSTGRES_PORT`, `ENL_STORAGE_ACCESS_KEY`, `ENL_STORAGE_SECRET_KEY`, `ENL_STORAGE_REGION`, `ENL_STORAGE_PORT`, `ENL_STORAGE_CONSOLE_PORT` | Possuem defaults inline inseguros (`:-...`) no Compose atual |
| Futuras (Etapas 2–7) | Credenciais LLM (ex.: `OPENAI_API_KEY` ou provedor configurado), `ENL_STORAGE_BUCKET`, `ENL_CONFIG_YAML_PATH` | A introduzir nas etapas correspondentes |

---

## 6. Análise de Disponibilidade, Compatibilidade S3 e Lacunas

### 6.1 Disponibilidade dos requisitos centrais
- **Python 3.11:** disponível no host (`/usr/bin/python3.11`), no `.venv` (`3.11.18`) e nos Dockerfiles (`python:3.11-slim`).
- **PostgreSQL:** disponível e `healthy` via `enl_postgres` (`postgres:16-alpine`, `127.0.0.1:5433`, interno `enl_postgres:5432`).
- **RabbitMQ:** disponível e `healthy` via `enl_rabbitmq` (`rabbitmq:4-management`, `127.0.0.1:5673`/`15673`, interno `enl_rabbitmq:5672`) e também no `rabbitmq` legado.
- **RustFS (S3):** disponível e `healthy` via `enl_storage` (`rustfs/rustfs:1.0.0-alpha.83`, `127.0.0.1:9010`/`9011`, interno `enl_storage:9000`).
- **Celery:** imagem `celery.Dockerfile` existe com `celery>=5.4.0,<6.0.0`, porém o pacote Python do novo sistema ainda não existe.

### 6.2 Análise de integração S3 com RustFS
- O RustFS `1.0.0-alpha.83` expõe API compatível com S3 na porta `9000` e console web na `9001`.
- Para uso com `boto3` em ambiente local/containerizado:
  - Exige `endpoint_url` explícito (`http://enl_storage:9000` na rede Docker ou `http://127.0.0.1:9010` no host).
  - Recomenda-se `addressing_style="path"` em `botocore.config.Config(s3={"addressing_style": "path"})` para evitar falhas de resolução DNS por subdomínio de bucket.
  - Por ser imagem `alpha.83`, na Etapa 5 será obrigatório teste de integração real validando `create_bucket`/`head_bucket`, `put_object` a partir de buffer em memória (`io.BytesIO`), `head_object` (confirmação de existência, `ContentLength` e `ETag`/checksum SHA-256 em metadados) e comportamento de idempotência antes de atualizar o estado no PostgreSQL.

### 6.3 Lacunas e riscos mapeados
1. **Saúde quebrada em `enl_celery_worker_rss`:** container `unhealthy` porque `src/enterprise_news` foi removido no working tree; o healthcheck e o `command` precisam ser alinhados ao novo pacote Python (com nomes de módulos em português de duas palavras separadas por `_`) quando os workers forem configurados na Etapa 6.
2. **Defaults de senha no Compose `enl_*`:** valores fallback hardcoded no `docker-compose.yaml` violam a boa prática de segredos obrigatórios; recomenda-se migrar para sintaxe `:?` mediante aprovação.
3. **Observabilidade da pilha `enl_*`:** `enl_rabbitmq` não habilita `rabbitmq_prometheus` nem é coletado pelo `prometheus.yml` atual; `enl_storage` e `enl_postgres` também não têm scrape configurado ainda.
4. **Ambiente `.venv` vazio e `requirements.txt` mínimo:** faltam bibliotecas de tipagem/lint (`mypy` ou `pyright`, `ruff`), configuração (`pyyaml`, `pydantic`), persistência (`sqlalchemy`, `alembic`), extração (`httpx`, `beautifulsoup4`), DOCX (`python-docx`) e agentes (`langchain`, `langgraph`).
5. **Política de não persistência em disco local:** `celerybeat` usa arquivo de agendamento operacional (`/app/celerybeat/celerybeat-schedule.db`) como exceção de infraestrutura; nenhum dado de feed, HTML, DOCX ou checkpoint de negócio deve ser gravado em disco local.

