---
name: inspecionar-infraestrutura
description: Inspeciona Docker Compose, Python, Celery, RabbitMQ, PostgreSQL e RustFS existentes antes de implementar ou modificar infraestrutura no projeto G1 RSS.
---

# Inspecionar infraestrutura
1. Identificar `compose.yaml`, `docker-compose*.yml`, `.env.example`, serviços, redes, volumes e portas sem revelar segredos.
2. Usar inspeções não destrutivas (`docker compose config --services`, `docker compose ps`, verificações de saúde) quando o ambiente permitir.
3. Conferir Python 3.11, comunicação entre containers e compatibilidade da API S3 com RustFS.
4. Registrar lacunas e proposta de mudanças. **Não alterar Docker Compose até aprovação explícita da etapa.**
5. Novos volumes persistentes operacionais devem ficar na raiz do repositório. Não mover/apagar volumes existentes.
6. Entregar relatório de pré-requisitos e matriz de serviços antes de iniciar implementação.
