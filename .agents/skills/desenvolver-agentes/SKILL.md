---
name: desenvolver-agentes
description: Desenvolve agentes de diagnóstico Database, Recovery e Quality com LangChain e LangGraph, ferramentas de privilégio mínimo e aprovação humana.
---

# Agentes de diagnóstico
1. Definir contrato Pydantic tipado de entrada, evidências, decisão, confiança e ação proposta.
2. Criar ferramentas de domínio com operações permitidas. O Database Agent utiliza consultas parametrizadas e apenas leitura.
3. O Recovery Agent consulta HTTP/logs/histórico; não altera extrator ou supera 403/paywall.
4. O Quality Agent executa primeiro validações determinísticas; LLM somente para ambiguidade documentada.
5. LangGraph coordena estados com persistência e interrupção para aprovação; decisão do LLM não é permissão executiva.
6. Configurar modelos e limites via YAML; capturar métricas de latência, custo e chamadas de ferramentas, sem enviar conteúdo protegido indevidamente ao modelo.
7. Testar LLM indisponível, saídas inválidas, prompt injection e recuperação determinística.
