---
name: implementar-etapa
description: Implementa exclusivamente a etapa aprovada do plano G1 RSS usando Python 3.11, testes, auditoria e gate de aprovação humana.
---

# Implementação orientada por aprovação
1. Ler `docs/PLANO_ETAPAS.md` e a etapa selecionada em `docs/etapas/`.
2. Confirmar que o usuário aprovou essa etapa. Se não, apresentar plano e solicitar aprovação antes de editar.
3. Inspecionar arquivos existentes; preservar mudanças do usuário e serviços já ativos.
4. Implementar somente critérios aprovados, obedecendo às rules e à política de conteúdo autorizado.
5. Testar com fixtures locais fictícias, mocks e ambiente de integração autorizado. Não usar páginas G1 como corpus de testes arquivado sem autorização.
6. Rodar formatter/linter/type checker strict/pytest conforme ferramentas configuradas e relatar o que não pôde executar.
7. Atualizar documentação/ADR da etapa, apresentar evidências e perguntar se pode avançar. Jamais assumir aprovação tácita.
