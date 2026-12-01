# Etapa 5 — Documentos e object storage

## Tarefas
- Gerar DOCX em memória, com título, data, fonte, URL, metadados e conteúdo autorizado.
- Implementar cliente RustFS S3 com credenciais seguras; chave de objeto determinística por notícia e versão.
- Persistir objeto e confirmar existência/integridade antes do estado `concluido` no PostgreSQL.
- Planejar reconciliação para crash entre upload e commit.

## Aceite
DOCX validado estruturalmente; upload confirmado no RustFS; testes de reprocessamento e falha parcial; nenhum artefato de dados em disco local.
