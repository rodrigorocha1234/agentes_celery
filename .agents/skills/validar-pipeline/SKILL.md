---
name: validar-pipeline
description: Valida o pipeline RSS para DOCX e RustFS, incluindo deduplicação, segurança de scraping, Celery, PostgreSQL e recuperação.
---

# Validar pipeline
- Verificar interpretação de múltiplos RSS, URL canônica, GUID e idempotência sob workers concorrentes.
- Testar HTTP 200/3xx/403/429/5xx, timeout, resposta grande, HTML inesperado, bloqueio SSRF, limites de retry e rate limiting.
- Verificar que ausência de autorização impede DOCX integral.
- Validar DOCX em memória, metadados e integridade; confirmar objeto RustFS antes de marcar estado `concluido`.
- Testar queda do RustFS entre upload e commit no DB, retries duplicados, falhas de broker e retomada.
- Validar decisões de LangGraph, logs de ferramentas, políticas de aprovação e resistência a prompt injection em texto HTML.
- Entregar relatório com comandos, evidências, cobertura, falhas e pendências, sem declarar sucesso não verificado.
