# Documentação — Agente Analista de Planilhas (Plataforma API + A2A)

Criada a partir de **documentacao-template 1.0 (repo 3.1.0)**.

## Visões por público-alvo (para link direto no portfólio)

- **Recrutador · Gestor · Cliente:** `pages/01-visao-geral/01-visao-executiva.html`
- **Tech Lead · Staff · Entrevistador:** `pages/01-visao-geral/02-visao-tecnica.html`
- **Documentação completa:** `index.html`

## Como manter com baixo consumo de tokens

1. Leia primeiro `manifest.json` para achar apenas a subpágina alvo em `pages/`.
2. Edite a subpágina com fatos reais medidos (as-built).
3. Rode `python scripts/atualizar_indice.py` para atualizar busca, Painel e contadores.
