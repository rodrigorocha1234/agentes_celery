# Plano de implementação — Agentic Database Engineer / G1 News

**Status inicial:** planejamento; nenhuma etapa de implementação aprovada.

## Escopo
Múltiplos feeds RSS G1 configurados por YAML → deduplicação e estado PostgreSQL → acesso autorizado à URL da notícia → extração/validação → DOCX gerado em memória → upload RustFS → auditoria. Celery Beat + RabbitMQ/Celery distribuem processamento; LangChain/LangGraph auxiliam em diagnósticos e decisões limitadas.

## Regras vinculantes
- Python **3.11** por decisão expressa do usuário, prevalecendo exclusivamente sobre a regra geral 3.12+.
- Seguir `AGENTS.md` e `.agents/rules/*.md`.
- **Nenhum dado persistente do pipeline em disco local**; PostgreSQL para metadados operacionais, RustFS para objetos. Volumes de infraestrutura são exceções justificadas.
- Não criar nem guardar texto integral de terceiros sem autorização. Não contornar medidas de acesso.
- Antes da etapa 1, mostrar escopo e solicitar aprovação; após cada etapa, parar e obter aprovação explícita da próxima.

## Roadmap
| Etapa | Arquivo | Entrega | Critério de aprovação |
|---|---|---|---|
| 1 | `etapas/01-infraestrutura.md` | Inventário Compose, compatibilidade e ADR | Relatório e plano aprovados |
| 2 | `etapas/02-dominio-banco.md` | Contratos tipados, PostgreSQL, Alembic | Testes e concorrência de idempotência |
| 3 | `etapas/03-coleta-rss.md` | Feeds YAML, coleta e Celery Beat | Vários feeds, dedup, falhas testadas |
| 4 | `etapas/04-extracao-web.md` | Cliente HTTP, extração autorizada | Segurança, limites e testes |
| 5 | `etapas/05-docx-rustfs.md` | DOCX em memória, RustFS e reconciliação | Integridade e estado consistente |
| 6 | `etapas/06-celery-workers.md` | Filas/workers, chains, retries | Reprocessamento e resiliência |
| 7 | `etapas/07-agentes-langgraph.md` | Database, Recovery, Quality Agents | Decisões auditadas e human-in-loop |
| 8 | `etapas/08-observabilidade.md` | Métricas, testes e documentação final | E2E, qualidade e runbooks |

## Relatório obrigatório no fim de cada etapa
1. Objetivo e mudanças realizadas.
2. Lista de arquivos editados e motivos.
3. Comandos e resultados reais de testes; sinalizar testes não executados.
4. Critérios atendidos/não atendidos, riscos e problemas.
5. Solicitação: **"A etapa atual foi concluída. Deseja aprovar e avançar para a próxima etapa?"**

## Definições de execução
- Entrada: uma ou mais URLs RSS habilitadas no YAML.
- DOCX: um por notícia/versão, somente conteúdo integral autorizado; senão metadados e conteúdo permitido.
- PostgreSQL: constraints para URL canônica e relacionamento feed/notícia; transações seguras sob concorrência.
- Filas: `rss.discovery`, `news.scraping`, `news.validation`, `news.documents`, `news.storage`, `news.recovery`, com nomes de filas configuráveis.
- Limite de autonomia: agentes consultam ferramentas aprovadas; alterações de schema, infraestrutura e exclusão dependem de autorização.
