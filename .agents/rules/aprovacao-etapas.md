---
trigger: always_on
description: "Controle humano entre etapas, alterações críticas e evidências obrigatórias."
---

# Aprovação por etapas
- Antes de implementar, identificar etapa e comprovar aprovação do usuário para ela.
- Executar apenas ações autorizadas na etapa corrente; não antecipar trabalho da próxima.
- Ao concluir, informar alterações, testes executados, falhas, riscos e critérios atingidos; solicitar avanço explicitamente.
- Sem autorização para alterar Docker Compose, migrações, credenciais, volume ou excluir dados, apenas propor diffs.
- Em conflitos com decisões anteriores, informar e aguardar nova direção.
