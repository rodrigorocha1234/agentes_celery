---
trigger: always_on
description: "Padrões de Python 3.11, tipagem forte, português, nomenclatura e testes."
---

# Padrões Python
- Executar com Python 3.11, tipagem explícita em funções, métodos, propriedades e retornos. Proibir `Any`, `typing.Any`, `cast(Any, ...)` e escapes equivalentes.
- Configurar Pyright ou mypy em modo `strict`; a CI deverá reprovar erros críticos. Usar `typing_extensions.override` em substituições explícitas.
- Nomes próprios em português, inclusive classes, métodos, atributos, enums, protocolos, serviços, repositórios e exceções. APIs externas mantêm nomes oficiais.
- Módulos e pacotes próprios com duas palavras, separadas por underscore; evitar sombreamento de nomes da stdlib e dependências.
- Preferir uma classe principal por arquivo, composição em vez de herança desnecessária e métodos de domínio claros (por exemplo, `coletar_noticias`, `registrar_extracao`).
- Encapsulamento por convenção (`_` protegido, `__` apenas com justificativa), `@property` quando necessária validação; `@final` em contratos fechados e `@abstractmethod` em abstrações legítimas.
- Não capturar `Exception` genericamente sem tratamento, log e justificativa; preserve a causa com `raise ... from erro`. Proibido ignorar erros silenciosamente.
- Configuração variável em YAML validado por Pydantic; segredos não entram no YAML.
- Aplicar Repository, Facade, Adapter e Strategy somente para necessidades reais; evitar God Classes.
- Preferir biblioteca padrão, iteradores/generators para consumo incremental e operações vetorizadas para Pandas/Polars quando aplicáveis; não usar loops sobre linhas de DataFrame sem justificativa.
- Testes `pytest`: unitários, integração, contratos, parâmetros e e2e; mocks para efeitos externos. Verificar lint e type checking antes de declarar etapa concluída.
