# Etapa 6 — Execução distribuída

## Tarefas
- Definir filas por responsabilidade; um worker por domínio quando necessário.
- Usar `group` para notícias independentes e `chain` para dependências de cada notícia; `chord` só quando houver consolidação obrigatória.
- Implementar retries limitados com backoff/jitter, tempo máximo, idempotência, dead-letter handling e monitoramento de backlog.
- Transportar IDs entre tarefas, não corpo da matéria no broker.

## Aceite
Testes de concorrência, worker indisponível, broker temporariamente inacessível e execução duplicada sem duplicar DOCX indevidamente.
