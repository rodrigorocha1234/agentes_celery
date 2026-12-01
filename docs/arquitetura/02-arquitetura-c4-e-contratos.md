# Arquitetura C4 Simplificada, Implantação e Contratos de Segurança — Etapa 1

Este documento define a arquitetura-alvo do sistema **Agentic Database Engineer — G1 RSS → DOCX → RustFS**, respeitando as restrições de `AGENTS.md`, `.agents/rules/arquitetura-projeto.md` e `.agents/rules/python-padroes.md`.

---

## 1. C4 — Nível 1: Diagrama de Contexto

```mermaid
flowchart LR
    operador["Operador Humano (Aprovador)"]
    feeds["Feeds RSS G1 e Páginas Autorizadas"]
    sistema["Sistema G1 RSS -> DOCX -> RustFS"]
    llm["Provedor LLM (Diagnóstico Restrito)"]

    operador -->|"Configura YAML e aprova ações duráveis"| sistema
    sistema -->|"Lê RSS e páginas autorizadas (HTTPS + allowlist)"| feeds
    sistema -->|"Envia metadados/incidentes sanitizados"| llm
    llm -->|"Retorna diagnósticos e recomendações auditáveis"| sistema
```

### Limites de responsabilidade
- O sistema **não** utiliza LLM em tarefas determinísticas do pipeline (coleta RSS, deduplicação, extração HTTP, validação, geração DOCX ou upload S3).
- O operador humano aprova explicitamente alterações de infraestrutura, migrações, exclusões ou reprocessamentos com impacto durável.

---

## 2. C4 — Nível 2: Diagrama de Containers (Implantação na `news-network`)

Alvo recomendado: pilha isolada `enl_fundacao` (`enl_postgres`, `enl_rabbitmq`, `enl_storage`) já ativa e saudável na rede `news-network` (`172.28.50.0/24`), preservando todos os serviços legados intactos.

```mermaid
flowchart TB
    subgraph rede["Rede Docker: news-network (172.28.50.0/24)"]
        beat["Celery Beat (Agendador de Feeds YAML)"]
        broker["enl_rabbitmq (172.28.50.40:5672)"]
        workers["Workers Celery Python 3.11 (Filas especializadas)"]
        agentes["Módulo Agentes LangChain / LangGraph"]
        pg["enl_postgres PostgreSQL 16 (172.28.50.41:5432)"]
        rustfs["enl_storage RustFS S3 (172.28.50.42:9000)"]
    end

    beat -->|"Publica IDs de feeds"| broker
    broker -->|"Entrega tarefas por ID"| workers
    workers -->|"Transações, locks e estado"| pg
    workers -->|"Upload DOCX em memória + head_object"| rustfs
    agentes -->|"Leitura restrita via tools"| pg
    agentes -->|"Leitura de metadados S3 via tools"| rustfs
    agentes -->|"Enfileira recovery somente após aprovação"| broker
```

---

## 3. C4 — Nível 3: Componentes e Topologia de Filas

### 3.1 Fluxo determinístico do pipeline

```mermaid
flowchart LR
    f1["rss.discovery"] --> f2["news.scraping"]
    f2 --> f3["news.validation"]
    f3 --> f4["news.documents"]
    f4 --> f5["news.storage"]
    f5 -.->|"Divergência DB x RustFS ou falha"| f6["news.recovery"]
```

| Fila (configurável em YAML) | Responsabilidade principal | Payload na mensagem RabbitMQ |
|---|---|---|
| `rss.discovery` | Lê feeds RSS habilitados, normaliza URL canônica/GUID e registra vínculos feed/notícia no PostgreSQL | `feed_id`, `execucao_id`, `correlacao_id` |
| `news.scraping` | Acessa URL autorizada com cliente HTTP seguro, valida permissão e extrai metadados/conteúdo permitido | `noticia_id`, `tentativa_id`, `correlacao_id` |
| `news.validation` | Valida esquema, integridade, versão de conteúdo (hash) e política de autorização de reprodução | `noticia_id`, `versao_id`, `correlacao_id` |
| `news.documents` | Gera DOCX **em memória** (`io.BytesIO`) respeitando a política de conteúdo autorizado | `noticia_id`, `versao_id`, `documento_id` |
| `news.storage` | Envia objeto ao RustFS, confirma com `head_object` (tamanho/ETag/checksum) e só então marca concluído no PostgreSQL | `documento_id`, `chave_objeto`, `versao_id` |
| `news.recovery` | Reconcilia divergências entre PostgreSQL e RustFS e executa reprocessamentos idempotentes autorizados | `incidente_id`, `documento_id`, `acao_aprovada_id` |

> **Regra de mensageria:** jamais trafegar HTML bruto, texto integral de notícias ou binários DOCX em mensagens RabbitMQ; trafegar apenas identificadores e referências persistentes.

### 3.2 Agentes de diagnóstico (LangChain + LangGraph)
- **Database Agent:** inspeciona métricas, estado de tabelas operacionais, bloqueios e histórico de tentativas via ferramentas de leitura tipadas.
- **Recovery Agent:** correlaciona incidentes de armazenamento/execução e propõe planos de reconciliação idempotente.
- **Quality Agent:** audita anomalias de extração, taxa de rejeição de validação e conformidade de metadados.
- **Orquestração LangGraph:** impõe gates explícitos de aprovação humana (`interrupt`/checkpoint persistido em PostgreSQL) antes de qualquer ação com efeito durável.

---

## 4. Contratos de Segurança e Conformidade

### 4.1 Contrato de Extração HTTP e Proteção SSRF
1. **Allowlist de hostnames:** apenas domínios explicitamente permitidos no YAML de configuração (ex.: domínios oficiais configurados do G1) podem ser requisitados.
2. **Validação DNS/IP pré-conexão:** resolver DNS e bloquear endereços privados (`RFC 1918`), loopback (`127.0.0.0/8`, `::1`), link-local/metadata (`169.254.0.0/16`, `fe80::/10`), multicast e reservados, inclusive a cada salto de redirecionamento.
3. **Redirects controlados:** limite rígido de redirecionamentos (ex.: máximo 3), revalidando esquema (`https`), allowlist e IP em cada destino.
4. **Limites de recurso:** timeout de conexão e leitura configuráveis, limite máximo de bytes por resposta (streaming com corte imediato) e validação de `Content-Type`.
5. **Respeito ao servidor remoto:** obedecer `robots.txt`, rate limiting por host e backoff exponencial com jitter; tratar `403`/`429` sem contorno de bloqueio, paywall ou login.

### 4.2 Contrato de Direitos Autorais e Conteúdo Autorizado
- Cada feed/domínio no YAML declara explicitamente o nível de autorização (`somente_metadados` por padrão; `texto_integral_autorizado` apenas quando houver comprovação documental de permissão).
- **Sem autorização verificável:** o DOCX gerado conterá exclusivamente metadados estruturados (título, fonte, data de publicação, URL canônica, resumo/trechos permitidos pelo RSS e trilha de auditoria).
- **Testes automatizados:** utilizarão apenas fixtures locais sintéticas/fictícias, sem arquivar páginas reais do G1 no repositório.

### 4.3 Contrato de Segurança para Agentes (Anti-Prompt Injection e Privilégio Mínimo)
- Conteúdo remoto (RSS, HTML, títulos, logs externos) é tratado estritamente como **dado não confiável** e nunca pode instruir agentes ou disparar chamadas de ferramentas privilegiadas.
- Agentes não têm acesso a SQL livre, DDL, DML arbitrário, shell ou escrita direta no sistema de arquivos.
- Todas as decisões, recomendações e aprovações humanas são gravadas em trilha de auditoria no PostgreSQL (`decisoes_agente`, `trilha_auditoria`).

### 4.4 Contrato de Idempotência e Consistência DB ↔ RustFS
- **Deduplicação concorrente:** índices únicos no PostgreSQL sobre URL canônica / GUID e chave composta `(feed_id, noticia_id)`, aliados a transações com `INSERT ... ON CONFLICT`.
- **Chave determinística de objeto no RustFS:** derivada de identificador estável da notícia e hash da versão de conteúdo.
- **Protocolo de confirmação em duas fases:**
  1. Registrar documento como `pendente_upload` no PostgreSQL.
  2. Enviar stream em memória ao RustFS (`put_object`).
  3. Confirmar integridade via `head_object` (tamanho e checksum/ETag).
  4. Somente após confirmação bem-sucedida, atualizar o registro no PostgreSQL para `armazenado`.
  5. Em caso de falha intermediária, registrar incidente para reconciliação pela fila `news.recovery`.

---

## 5. Convenções Estruturais de Código (Etapas 2+)

Conforme `.agents/rules/python-padroes.md`:
- **Python 3.11** com tipagem `strict` (`mypy --strict` / `pyright` strict), proibição absoluta de `Any` e uso de `typing_extensions.override`.
- **Nomenclatura em português:** pacotes e módulos próprios com **exatamente duas palavras separadas por `_`** (ex.: `dominio_noticias`, `servico_coleta`, `cliente_http`, `repositorio_banco`, `gerador_docx`, `armazenamento_s3`), exceto `__init__.py` e `__main__.py`.
- **Uma classe principal por módulo**, composição preferencial, `@property` para invariantes e exceções de domínio encadeadas (`raise ... from erro`).
- **Configuração em YAML validado por Pydantic**, sem segredos no YAML.

