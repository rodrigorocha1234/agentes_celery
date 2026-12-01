# Etapa 1 — Levantamento e arquitetura

## Antes de executar
Apresentar o plano e obter aprovação explícita do usuário. Nenhuma modificação antecipada.

## Tarefas
- Identificar Compose existente, arquivos de configuração, serviços ativos, volumes, redes, portas e variáveis necessárias, sem expor valores secretos.
- Validar disponibilidade de Python 3.11, RabbitMQ, Celery, PostgreSQL e RustFS e mapear o que falta.
- Analisar integração S3, isolamento de rede, saúde de serviços e nomenclatura de volumes na raiz.
- Descrever arquitetura C4 simplificada, contratos de segurança, ADR de storage e desenho de implantação.
- Propor adições/alterações do Compose, mas editar somente se a alteração específica for aprovada.

## Aceite
Inventário baseado no ambiente real, riscos documentados, matriz de dependências e plano aprovado pelo usuário. Não criar pipeline nesta etapa.
