---
trigger: always_on
description: "Limites arquiteturais de G1 RSS, Celery, PostgreSQL, LangGraph e RustFS."
---

# Arquitetura
- Celery Beat agenda feeds; Celery/RabbitMQ executa coleta, scraping, validação, DOCX e persistência. Não usar LLM para tarefas determinísticas.
- PostgreSQL contém feeds, notícias, vínculos notícia/feed, tentativas, documentos, incidentes, decisões, audit trail e estados. Índice único e transações previnem duplicação sob concorrência.
- RustFS contém documentos, dados permitidos e artefatos; upload confirmado com leitura de metadados antes de marcar conclusão no PostgreSQL. Reconciliar falhas entre storage e DB.
- LangChain expõe ferramentas com contratos de leitura; LangGraph coordena diagnósticos, gates e retomada mediante aprovação. O LLM não executa SQL livre, shell, DDL ou DML.
- Extração HTTP tem allowlist por hostname, validação DNS/IP (SSRF), redirects controlados, limites de resposta, timeout, rate limiting e respeito a respostas 403/429.
- Passar entre tarefas apenas identificadores e referências persistentes; não colocar texto integral de notícias em mensagens RabbitMQ.
- Idempotência por URL canônica/GUID, versão de conteúdo e chave determinística; retries limitados com backoff/jitter e distinção de falhas transitórias/permanentes.
- O fluxo de RSS para URLs de página e extração integral depende de permissão verificável. Ausência de autorização não deve gerar DOCX integral.
