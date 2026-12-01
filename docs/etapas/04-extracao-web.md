# Etapa 4 — Web scraping autorizado

## Tarefas
- Validar URL/host/DNS/IP, bloquear SSRF, controlar redirects, tamanho de resposta e tempo de execução.
- Respeitar políticas de acesso, robots quando aplicável, 403/429, limites de frequência e permissões de reprodução.
- Extrair metadados com `httpx`, Trafilatura/BeautifulSoup, registrar provenance e conteúdo permitido.
- Diferenciar falhas transitórias, estruturais e de autorização; não contornar bloqueios.

## Aceite
Testes de resposta 200, 3xx, 403, 429, 5xx, timeout, HTML malformado e destinos proibidos; não arquivar textos não autorizados.
