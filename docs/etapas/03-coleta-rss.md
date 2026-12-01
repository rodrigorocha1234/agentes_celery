# Etapa 3 — Cadastro e coleta RSS

## Tarefas
- Aceitar lista de feeds YAML habilitados, sem limite artificial único.
- Implementar conexão HTTP, parsing RSS, extração de GUID, URL, título e timestamps com validação dos feeds.
- Normalizar URL canônica e registrar itens idempotentemente no PostgreSQL.
- Configurar Celery Beat para coleta periódica e observação de erros por feed.
- Limitar taxa de requisições e não recuperar texto integral neste estágio.

## Aceite
Fixtures com feeds múltiplos, inválidos e duplicados; idempotência por reexecução; agendamento demonstrado com testes.
