/* Gerado automaticamente por scripts/atualizar_indice.py — não edite à mão. */
window.PLAN_DATA = {
  "meta": {
    "project": "Agente Analista de Planilhas (Plataforma API + A2A)",
    "kind": "Documentação da Solução",
    "version": "2.0.0-alpha.1",
    "status": "As-Built (pronta para deploy VPS)",
    "updated": "2026-11-30",
    "repo": "hmarcio2/portfolio-planilhas",
    "template": "documentacao-template 1.0 (repo 3.1.0)",
    "template_sha256": "eab5f84df693e0603913915ab31d51a62f902fac4f3c44abc84076b6cbf047ed"
  },
  "audience_views": [
    {
      "key": "exec",
      "audience": "Recrutador · Gestor · Cliente",
      "title": "Visão Executiva e Caso de Uso",
      "desc": "Pitch de 30 s, KPIs reais medidos, demonstração visual, caso de uso antes/depois em 3 passos e C4 Nível 1 — pronto para link direto do portfólio.",
      "file": "pages/01-visao-geral/01-visao-executiva.html"
    },
    {
      "key": "tech",
      "audience": "Tech Lead · Staff · Entrevistador",
      "title": "Visão Técnica e Arquitetura (As-Built)",
      "desc": "Modular Monolith + Hexagonal, C4 Nível 2 real, top trade-offs/ADRs, cobertura de testes, eval de IA (MLflow/Langfuse) e links de auditoria.",
      "file": "pages/01-visao-geral/02-visao-tecnica.html"
    },
    {
      "key": "full",
      "audience": "Engenharia · Operação · Agentes IA",
      "title": "Documentação Completa (Uso → Runbooks)",
      "desc": "10 seções e 30 subpáginas leves (~4 KB em média): Quickstart, How-to, C4 L1–L3, Backend/Dados, IA, Frontend, Qualidade/Segurança, SRE e ADRs.",
      "file": "pages/02-guia-uso/01-inicio-rapido.html"
    }
  ],
  "sections": [
    {
      "id": "visao-geral",
      "num": 1,
      "title": "Visão Geral e Públicos-Alvo",
      "desc": "Portas de entrada sob medida para Recrutador/Gestor/Cliente e Tech Lead/Staff, escopo entregue e painel automático.",
      "status": "decidido",
      "ask": "Qual o pitch de negócio, demonstração visual, resultados medidos em produção, resumo técnico para entrevistadores e o que ficou fora de escopo (limites conhecidos)?",
      "make": "Visão Executiva (Recrutador/Gestor/Cliente), Visão Técnica (Tech Lead/Staff), Escopo Entregue + Limites Conhecidos e Painel automático.",
      "done": "Visão Executiva e Visão Técnica sem pendências, com números reais medidos e links funcionais prontos para o portfólio.",
      "todos": 0,
      "pages": [
        {
          "id": "doc-visao-executiva",
          "num": "1.1",
          "title": "Visão Executiva e Caso de Uso (Recrutador · Gestor · Cliente)",
          "file": "pages/01-visao-geral/01-visao-executiva.html",
          "todos": 0
        },
        {
          "id": "doc-visao-tecnica",
          "num": "1.2",
          "title": "Visão Técnica e Arquitetura (Tech Lead · Staff · Entrevistador)",
          "file": "pages/01-visao-geral/02-visao-tecnica.html",
          "todos": 0
        },
        {
          "id": "doc-escopo-entregue",
          "num": "1.3",
          "title": "Escopo Entregue, Módulos Ativos e Limites Conhecidos",
          "file": "pages/01-visao-geral/03-escopo-entregue.html",
          "todos": 0
        },
        {
          "id": "doc-painel",
          "num": "1.4",
          "title": "Painel da Documentação",
          "file": "pages/01-visao-geral/04-painel-docs.html",
          "todos": 0
        }
      ]
    },
    {
      "id": "guia-uso",
      "num": 2,
      "title": "Guia de Uso e Início Rápido",
      "desc": "Diátaxis Tutorial & How-to: como subir localmente em 5 minutos, fluxos práticos de uso e solução de problemas.",
      "status": "decidido",
      "ask": "Quais pré-requisitos, comandos exatos para subir localmente, principais fluxos práticos (How-to) e erros mais comuns (FAQ)?",
      "make": "Quickstart reproduzível (copiar e colar), exemplos reais de requisição/uso e tabela de troubleshooting.",
      "done": "Uma pessoa nova consegue subir e testar a solução localmente em até 5 minutos seguindo apenas esta seção.",
      "todos": 0,
      "pages": [
        {
          "id": "doc-inicio-rapido",
          "num": "2.1",
          "title": "Início Rápido (Quickstart — 5 minutos)",
          "file": "pages/02-guia-uso/01-inicio-rapido.html",
          "todos": 0
        },
        {
          "id": "doc-casos-uso",
          "num": "2.2",
          "title": "Guias Práticos (How-to) e Fluxos Principais",
          "file": "pages/02-guia-uso/02-casos-de-uso.html",
          "todos": 0
        },
        {
          "id": "doc-troubleshooting",
          "num": "2.3",
          "title": "FAQ e Solução de Problemas Comuns",
          "file": "pages/02-guia-uso/03-faq-troubleshooting.html",
          "todos": 0
        }
      ]
    },
    {
      "id": "arquitetura",
      "num": 3,
      "title": "Arquitetura da Solução (As-Built)",
      "desc": "C4 L1–L3, estrutura real de código, multi-tenancy, IAM e contratos definitivos de API, eventos e erros.",
      "status": "decidido",
      "ask": "Como o sistema realmente está desenhado em produção (C4 L1–L3, pastas, Bounded Contexts, Tenancy, IAM, endpoints e contrato de erros)?",
      "make": "Diagramas C4 atualizados com o código real, mapa de pastas/camadas e referência de contratos.",
      "done": "Os diagramas e contratos refletem 100% do código em produção (sem divergências com o plano original).",
      "todos": 0,
      "pages": [
        {
          "id": "doc-arq-c4",
          "num": "3.1",
          "title": "C4 Nível 1 e Nível 2 (Contexto e Contêineres Reais)",
          "file": "pages/03-arquitetura/01-contexto-containers.html",
          "todos": 0
        },
        {
          "id": "doc-arq-software",
          "num": "3.2",
          "title": "Arquitetura de Software (C4 L3, Domínio e Pastas)",
          "file": "pages/03-arquitetura/02-software-modulos.html",
          "todos": 0
        },
        {
          "id": "doc-arq-transversal",
          "num": "3.3",
          "title": "Multi-tenancy, IAM e Fluxos Transversais",
          "file": "pages/03-arquitetura/03-transversal-tenancy-iam.html",
          "todos": 0
        },
        {
          "id": "doc-arq-contratos",
          "num": "3.4",
          "title": "Contratos de API, Eventos e Padrão de Erros",
          "file": "pages/03-arquitetura/04-contratos-api-erros.html",
          "todos": 0
        }
      ]
    },
    {
      "id": "backend-dados",
      "num": 4,
      "title": "Backend e Banco de Dados",
      "desc": "Implementação real em Python/FastAPI, serviços externos, modelagem PostgreSQL/vetorial e pipelines de dados.",
      "status": "decidido",
      "ask": "Como o backend está configurado (DI, .env, serviços externos), qual o esquema real do banco (ER + migrations) e quais pipelines de dados (ETL/ELT/RAG) operam?",
      "make": "Referência técnica do backend, diagrama ER real e fichas dos pipelines DP-xx (quando ativos).",
      "done": "Todas as variáveis de ambiente (sem segredos), tabelas/índices e pipelines ativos estão documentados.",
      "todos": 0,
      "pages": [
        {
          "id": "doc-backend-servicos",
          "num": "4.1",
          "title": "Backend (FastAPI), DI e Serviços Externos",
          "file": "pages/04-backend-dados/01-backend-servicos.html",
          "todos": 0
        },
        {
          "id": "doc-modelo-dados",
          "num": "4.2",
          "title": "Modelo de Dados (PostgreSQL / Vetorial) e Migrations",
          "file": "pages/04-backend-dados/02-modelo-dados.html",
          "todos": 0
        },
        {
          "id": "doc-pipelines-dados",
          "num": "4.3",
          "title": "Engenharia de Dados e Pipelines (ETL / ELT / RAG)",
          "file": "pages/04-backend-dados/03-pipelines-dados.html",
          "todos": 0
        }
      ]
    },
    {
      "id": "engenharia-ia",
      "num": 5,
      "title": "Engenharia de IA (ML, DL e LLMs)",
      "desc": "Model Cards (MLflow), arquitetura real de agentes/RAG, guardrails, resultados de eval (N×) e custos no Langfuse.",
      "status": "decidido",
      "ask": "Quais modelos ML/DL (MLflow) e/ou agentes LLM/RAG (Langfuse) estão em produção, quais métricas reais de avaliação foram obtidas e quais guardrails protegem o sistema?",
      "make": "Model Cards, fichas dos agentes AGT-xx, relatório de eval N× e custos reais por chamada.",
      "done": "Todo modelo ou agente em produção tem métricas medidas, versão registrada e limites claros.",
      "todos": 0,
      "pages": [
        {
          "id": "doc-ia-mlflow",
          "num": "5.1",
          "title": "Model Card: ML / Deep Learning e MLflow",
          "file": "pages/05-engenharia-ia/01-modelos-mlflow.html",
          "todos": 0
        },
        {
          "id": "doc-ia-llm",
          "num": "5.2",
          "title": "Agentes, RAG, Prompts e Guardrails",
          "file": "pages/05-engenharia-ia/02-agentes-llm-rag.html",
          "todos": 0
        },
        {
          "id": "doc-ia-eval",
          "num": "5.3",
          "title": "Resultados de Eval (N×), Langfuse e Custo Real",
          "file": "pages/05-engenharia-ia/03-eval-custos-ia.html",
          "todos": 0
        }
      ]
    },
    {
      "id": "frontend",
      "num": 6,
      "title": "Frontend e Experiência do Usuário",
      "desc": "Arquitetura entregue (SPA ou Widget embutível), design system final, telas, acessibilidade e performance web.",
      "status": "decidido",
      "ask": "Qual formato de frontend foi entregue (SPA React/Vite, Widget embutível ou nenhum), quais tokens finais foram aplicados, quais telas/estados existem e quais métricas de acessibilidade/performance foram medidas?",
      "make": "Referência de arquitetura UI, snippet de integração (se widget), catálogo de telas e checklist WCAG/Web Vitals.",
      "done": "Fica claro como rodar, estilizar, integrar e testar o frontend.",
      "todos": 0,
      "pages": [
        {
          "id": "doc-frontend-ui",
          "num": "6.1",
          "title": "Arquitetura Frontend (SPA / Widget) e Design System",
          "file": "pages/06-frontend/01-arquitetura-ui.html",
          "todos": 0
        },
        {
          "id": "doc-frontend-telas",
          "num": "6.2",
          "title": "Telas, Estados, Acessibilidade e Performance Web",
          "file": "pages/06-frontend/02-telas-fluxos-a11y.html",
          "todos": 0
        }
      ]
    },
    {
      "id": "qualidade-seguranca",
      "num": 7,
      "title": "Qualidade, Testes e Segurança",
      "desc": "Relatório real de testes, comparativo Planejado vs. Medido (SLOs/benchmarks) e postura de segurança/LGPD.",
      "status": "decidido",
      "ask": "Quais resultados reais de testes (unitário, integração, E2E, carga), benchmarks de latência/capacidade e controles de segurança/LGPD foram verificados?",
      "make": "Relatório reproduzível de testes, tabela de SLOs medidos e inventário de controles S-xx.",
      "done": "Todos os números são reais e reproduzíveis pelos comandos documentados.",
      "todos": 0,
      "pages": [
        {
          "id": "doc-qualidade-testes",
          "num": "7.1",
          "title": "Relatório de Testes e Cobertura Real",
          "file": "pages/07-qualidade-seguranca/01-relatorio-testes.html",
          "todos": 0
        },
        {
          "id": "doc-qualidade-slos",
          "num": "7.2",
          "title": "SLOs, Capacidade Medida e Benchmarks",
          "file": "pages/07-qualidade-seguranca/02-slos-performance.html",
          "todos": 0
        },
        {
          "id": "doc-seguranca-lgpd",
          "num": "7.3",
          "title": "Postura de Segurança, Segredos e LGPD",
          "file": "pages/07-qualidade-seguranca/03-seguranca-lgpd.html",
          "todos": 0
        }
      ]
    },
    {
      "id": "operacao-devops",
      "num": 8,
      "title": "Operação, Deploy e Runbooks (SRE)",
      "desc": "Topologia real de deploy, pipeline CI/CD, observabilidade (Sentry/Grafana/Langfuse) e runbooks de incidentes.",
      "status": "decidido",
      "ask": "Como o deploy roda em produção (VPS/Docker/CI-CD), onde ficam dashboards e alertas ativos e quais runbooks (RB-xx) resolvem incidentes e restore?",
      "make": "Diagrama de deploy/CI-CD, tabela de alertas A-xx e runbooks prontos para execução.",
      "done": "Em caso de incidente às 3h da manhã, qualquer pessoa segue o runbook e restaura o serviço.",
      "todos": 0,
      "pages": [
        {
          "id": "doc-ops-deploy",
          "num": "8.1",
          "title": "Topologia de Deploy, Ambientes e CI/CD",
          "file": "pages/08-operacao-devops/01-deploy-cicd.html",
          "todos": 0
        },
        {
          "id": "doc-ops-observabilidade",
          "num": "8.2",
          "title": "Observabilidade, Dashboards e Alertas",
          "file": "pages/08-operacao-devops/02-observabilidade-alertas.html",
          "todos": 0
        },
        {
          "id": "doc-ops-runbooks",
          "num": "8.3",
          "title": "Runbooks de Incidentes, Backup e Restore",
          "file": "pages/08-operacao-devops/03-runbooks-backup.html",
          "todos": 0
        }
      ]
    },
    {
      "id": "custos-evolucao",
      "num": 9,
      "title": "Custos Reais, Lições e Roadmap Futuro",
      "desc": "Comparativo financeiro estimado vs. medido, unit economics, lições aprendidas e evolução planejada.",
      "status": "decidido",
      "ask": "Qual foi o custo real mensal e por requisição/tenant, o que funcionou bem, o que mudaria hoje e quais próximos passos fazem sentido?",
      "make": "Tabela financeira real vs. estimada, retrospectiva técnica honesta e backlog priorizado.",
      "done": "Custos reais medidos e lições aprendidas registradas com transparência.",
      "todos": 0,
      "pages": [
        {
          "id": "doc-custos-reais",
          "num": "9.1",
          "title": "Custos Medidos e Unit Economics",
          "file": "pages/09-custos-evolucao/01-custos-unit-economics.html",
          "todos": 0
        },
        {
          "id": "doc-licoes-roadmap",
          "num": "9.2",
          "title": "Lições Aprendidas, Dívida Técnica e Próximos Passos",
          "file": "pages/09-custos-evolucao/02-licoes-roadmap.html",
          "todos": 0
        }
      ]
    },
    {
      "id": "governanca-ia",
      "num": 10,
      "title": "Histórico, ADRs e Guia para Agentes de IA",
      "desc": "ADRs consolidados da solução, histórico de versões e protocolo de manutenção de baixo consumo de tokens.",
      "status": "decidido",
      "ask": "Quais ADRs finais permaneceram aceitos ou foram alterados na implementação, qual o histórico de releases e como manter a documentação sincronizada com o código?",
      "make": "Lista filtrável de ADRs finais, tabela de releases e guia de manutenção com IA.",
      "done": "Todo ADR importante do plano + implementação está consolidado e o guia de manutenção aponta para o repositório correto.",
      "todos": 0,
      "pages": [
        {
          "id": "doc-adrs",
          "num": "10.1",
          "title": "Decisões Arquiteturais Finais (ADRs)",
          "file": "pages/10-governanca-ia/01-decisoes-adr.html",
          "todos": 0
        },
        {
          "id": "doc-changelog",
          "num": "10.2",
          "title": "Histórico de Releases e Alterações",
          "file": "pages/10-governanca-ia/02-changelog-versoes.html",
          "todos": 0
        },
        {
          "id": "doc-guia-ia",
          "num": "10.3",
          "title": "Guia de Manutenção para Agentes de IA (e Origem do Plano)",
          "file": "pages/10-governanca-ia/03-guia-manutencao-ia.html",
          "todos": 0
        }
      ]
    }
  ],
  "stats": {
    "doneSections": 10,
    "totalSections": 10,
    "totalTodos": 0
  },
  "inventory": {
    "ADR": 4,
    "CAP": 6,
    "DP": 3
  },
  "decisions": {
    "aceita": 0,
    "proposta": 0,
    "substituida": 0,
    "rejeitada": 0
  },
  "search": [
    {
      "id": "doc-visao-executiva",
      "num": "1.1",
      "title": "Visão Executiva e Caso de Uso (Recrutador · Gestor · Cliente)",
      "file": "pages/01-visao-geral/01-visao-executiva.html",
      "text": "Visão Executiva e Caso de Uso · Plataforma Analista de Planilhas v2.0 (REST + SSE + Google A2A + Modo Demo). Ir para Visão Técnica (Tech Lead) Testar em 5 min (Quickstart) Pitch de 30 segundos (Problema → Solução → Impacto) Problema real Equipes e sistemas dependem de planilhas CSV/XLSX dispersas. Perguntas analíticas exigem trabalho manual repetitivo, e LLMs genéricos alucinam contas ao ler tabelas como texto puro. Solução entregue Plataforma multi-tenant que ingere planilhas em Parquet, executa SQL real em DuckDB somente leitura (inclusive JOIN entre até 5 planilhas ), gera gráficos, valida números contra o SQL e expõe API REST/SSE , Google A2A (agente-a-agente) e Modo Demo . Diferencial de engenharia Isolamento multi-tenant derivado só da API Key (SHA-256), descoberta semântica via pgvector sem expor células, 4 camadas de trava SQL no DuckDB, ancoragem numérica e consumo medido de apenas ~182 MiB de RAM sob carga . Resultados reais medidos (As-Built · 2026-11-30) Eval N× (EV-01..EV-13) 100% 13/13 por maioria (36/39 runs) Latência de análise 2,5 s p50 · p95 = 3,72 s (Gemini Flash-Lite) Custo por 1.000 análises US$ 0,36 US$ 0,0139 em 39 execuções medidas RAM em Docker sob carga 182 MiB API + DuckDB · PG16 em 112 MiB Demonstração e acesso Repositório GitHub: hmarcio2/portfolio-planilhas · Stack de Dados: _data (PostgreSQL 16 + pgvector + Apache AGE) Ambiente público (Hostinger KVM 4): pronto para deploy ( compose.yml e planilhas.caddy calibrados); execução local reproduzível em 5 minutos no Quickstart . Caso de uso real (Antes vs. Depois em 3 passos) Passo Como era antes Como funciona agora Valor percebido 1 · Entrada Planilhas soltas enviadas manualmente por e-mail ou chat Upload versionado (≤ 25 MB) via POST /api/v1/datasets ou Modo Demo efêmero (≤ 5 MB) Endereço canônico urn:sheets:tenant:project:dataset e Parquet ZSTD 2 · Processamento Somas manuais ou LLM lendo CSV em texto (alucinação) Descoberta pgvector + DuckDB travado multi-dataset + SQL verificado + ancoragem Zero contas \"de cabeça\" e bloqueio a SQL malicioso 3 · Saída Número solto sem rastreabilidade nem reuso por sistemas Resposta em REST/SSE, Artifacts estruturados Google A2A, gráficos Chart.js e analise.md Consumível por humanos, apps convencionais e outros agentes IA Contexto da solução em alto nível (C4 Nível 1) Resumo para avaliação rápida Item Resumo Onde aprofundar Stack principal Python 3.12+ · FastAPI · DuckDB 2.0 · PostgreSQL 16 + pgvector + Apache AGE · SQLAlchemy async · Alembic · Docker Visão Técnica Escopo entregue Multi-tenancy + API Keys SHA-256 + DP-01/02/03 + DuckDB JOIN + REST/SSE + Google A2A + Modo Demo + Playground Escopo entregue Qualidade e segurança 128 testes pytest (API) + 5 testes ( _data ) + E2E Postgres real + Eval N× 100% + 4 travas SQL + expurgo LGPD Qualidade e segurança Como testar localmente _data + alembic upgrade head + python -m app.cli bootstrap + uvicorn Início rápido"
    },
    {
      "id": "doc-visao-tecnica",
      "num": "1.2",
      "title": "Visão Técnica e Arquitetura (Tech Lead · Staff · Entrevistador)",
      "file": "pages/01-visao-geral/02-visao-tecnica.html",
      "text": "Visão Técnica e Arquitetura (As-Built) · Síntese densa para Tech Leads, Staff Engineers e entrevistas técnicas. Ver Visão Executiva C4 Completo Todos os ADRs Resumo arquitetural implementado Dimensão Implementação real no código Deep-dive Estilo arquitetural Modular Monolith + Hexagonal ( domain/ , application/ , infrastructure/db/ , services/ , agents/sheets_analyst/ , api/ ) protegido por testes AST (T-14) Software e módulos Multi-tenancy e IAM Hierarquia tenant → project → dataset , URN canônico, API Keys com hash SHA-256 e escopos ( datasets:read , datasets:write , agent:query ), cotas diárias via usage_events Tenancy e IAM Dual-Protocolo REST/SSE ( /api/v1/* ) e Google A2A ( GET /.well-known/agent.json + POST /a2a JSON-RPC 2.0 message/send , message/stream , tasks/get , tasks/cancel ) sobre o mesmo QueryUseCase API e erros Dados e Motor Analítico Stack _data (PG 16 + pgvector HNSW + Apache AGE ) como Control Plane + Parquets ZSTD via StoragePort (FS/S3) + DuckDBSandboxEngine ( QueryEnginePort ) com JOIN multi-dataset e 4 travas SQL Dados · Pipelines Engenharia de IA Agente ReAct AGT-01 (3 ferramentas: describe_table , run_sql , make_chart ), Google Gemini Flash-Lite + fallback automático Ollama, ancoragem numérica, Langfuse + Eval N× (14 casos) Agente · Eval Capacidade KVM 4 Imagem API 527 MB (182 MiB pico M3 → mem_limit: 1536m ) + Imagem PG16 460 MB (112 MiB pico M3 → mem_limit: 1536m ); Lançamento 1 usa ~21% da KVM 4 (16 GB RAM) Benchmarks · Deploy Topologia real de contêineres (C4 Nível 2) Principais decisões arquiteturais e trade-offs ADR Decisão tomada Trade-off aceito ADR-014 Stack _data única com PostgreSQL 16 multi-modal ( pgvector + Apache AGE + JSONB ) e 1 database/role por app Economiza vários GB frente a bancos separados (Qdrant/Neo4j/Mongo); compartilha janela de manutenção do Postgres ADR-015 DuckDB embutido atrás de QueryEnginePort lendo Parquets autorizados (Postgres apenas Control Plane, sem postgres_scanner ) Isolamento estrutural: o SQL gerado pelo LLM nunca alcança o Postgres nem arquivos de outros tenants; extração futura para duckdb-runner sem quebra de contrato ADR-017 Dual-Protocolo (REST/SSE + Google A2A JSON-RPC 2.0) compartilhando application/query_uc.py Interoperabilidade imediata com sistemas convencionais e orquestradores de agentes; persistência extra em a2a_tasks ADR-018 Catálogo semântico pgvector indexando apenas metadados de esquema (descrição, tabelas e colunas — nunca valores de células) Descoberta automática de datasets preservando LGPD; exige chamada de embedding (ou hash local determinístico) na ingestão Indicadores técnicos medidos Qualidade, Performance e IA Testes automatizados: 128 passed em 02-agente-planilhas + 5 passed em _data + E2E ao vivo em PG16 + pgvector ( ver relatório ) Eval N× ( --runs 3 ): 13/13 (100% maioria) , 36/39 runs, p50 = 2,5 s , p95 = 3,72 s , custo US$ 0,0139 ( ver eval ) Docker M1–M3: PG16 89→112 MiB , API 173→182 MiB ; upload CSV 80k linhas (1,53 MB → 6,2 KB Parquet ZSTD) em 1,61 s ( ver benchmarks ) Mapa rápido para auditoria Contratos REST, SSE e A2A: API e erros Estrutura real de pastas: Software (C4 L3) Modelo ER (9 tabelas) e migrations: Modelo de dados Runbooks e backup/restore: Runbooks SRE"
    },
    {
      "id": "doc-escopo-entregue",
      "num": "1.3",
      "title": "Escopo Entregue, Módulos Ativos e Limites Conhecidos",
      "file": "pages/01-visao-geral/03-escopo-entregue.html",
      "text": "Capacidades entregues (v2.0.0-alpha.1) ID Capacidade Evidência no código Status CAP-01 Stack compartilhada _data (PG 16 + pgvector + Apache AGE + rede interna data-net + backup/restore) _data/compose.yml , _data/postgres/Dockerfile , _data/scripts/ Entregue CAP-02 Multi-tenancy ( tenant → project → dataset ), Admin API, CLI bootstrap , API Keys SHA-256 com escopos e cotas diárias app/application/tenancy_uc.py , app/api/admin_routes.py , app/cli.py Entregue CAP-03 Ingestão versionada até 25 MB (DP-01 Parquet ZSTD), URN canônico, idempotência SHA-256, catálogo semântico pgvector (DP-02) e expurgo físico LGPD (DP-03) app/application/ingestion_uc.py , app/services/parquet_storage.py , app/infrastructure/db/vector_repo.py Entregue CAP-04 Motor analítico DuckDBSandboxEngine multi-dataset (1..5 datasets com JOIN prefixado, 4 travas SQL, semáforo) + API POST /api/v1/query (JSON/SSE) + report.md app/services/duckdb_engine.py , app/application/query_uc.py , app/api/query_routes.py Entregue CAP-05 Protocolo Google Agent2Agent: GET /.well-known/agent.json + POST /a2a ( message/send , message/stream , tasks/get , tasks/cancel ) + cliente exemplo app/application/a2a_uc.py , app/api/a2a_routes.py , examples/a2a_client.py Entregue CAP-06 Modo Demo efêmero público ( /api/v1/demo/* , 5 MB, 30 min TTL, sem Postgres), POST /api/v1/feedback e Web Playground v2.0 (Demo + API Key + inspetor A2A) app/api/routes.py , web/index.html , web/app.js Entregue Matriz de módulos ativos Módulo Ativo? Tecnologias Backend & API Sim Python 3.12+, FastAPI, Uvicorn, SQLAlchemy 2.0 async, asyncpg, Alembic Engenharia de Dados Sim DuckDB 2.0, Pandas, OpenPyXL, Parquet ZSTD, pgvector HNSW, StoragePort (FS/S3) IA Generativa / Agentes Sim AGT-01 ReAct via portfolio_core , Gemini Flash-Lite + fallback Ollama, ancoragem numérica, Eval N× ML Clássico / Deep Learning (MLflow) Não aplicável Não utiliza modelos tabulares/DL treinados sob medida nesta release Frontend Sim (leve) Web Playground HTML/CSS/JS vanilla sem build step + Chart.js (Demo + API Key + Inspetor REST/A2A) Limites conhecidos e itens fora de escopo (intencionais) Deploy em produção (Hostinger KVM 4): preparado e calibrado localmente, aguardando desbloqueio do billing do GitHub Actions ou subida manual via SSH ( TF-08.1 / TF-08.2 ). BYOK (trazer chave LLM por tenant): planejado para REL-02 ; hoje utiliza credenciais da plataforma com cota diária por projeto. Apache AGE (grafos de linhagem) e duckdb-runner externo: servidor PG16 já traz AGE compilado e validado, e o motor já está isolado atrás de QueryEnginePort para evolução sem quebra de contrato. A2A Push Notifications (webhooks): declarado como pushNotifications: false no Agent Card; clientes usam message/send , message/stream ou polling via tasks/get ."
    },
    {
      "id": "doc-painel",
      "num": "1.4",
      "title": "Painel da Documentação",
      "file": "pages/01-visao-geral/04-painel-docs.html",
      "text": "Painel gerado automaticamente a partir de manifest.json e de todas as subpáginas (via python scripts/atualizar_indice.py )."
    },
    {
      "id": "doc-inicio-rapido",
      "num": "2.1",
      "title": "Início Rápido (Quickstart — 5 minutos)",
      "file": "pages/02-guia-uso/01-inicio-rapido.html",
      "text": "Pré-requisitos Docker Desktop / Docker Engine (Compose v2) Python 3.12+ (validado também em Python 3.14) Chave GOOGLE_API_KEY (opcional: sem chave roda em modo offline echo ou via Ollama local llama3.1:8b ) Subir localmente em 5 minutos # 1. Subir a stack compartilhada _data (PostgreSQL 16 + pgvector + Apache AGE) cd _data python scripts/gen_env.py docker compose -f compose.yml -f compose.local.yml up -d --build python scripts/smoke_test.py # 2. Aplicar migrações Alembic em db_planilhas (9 tabelas + índice HNSW) cd ../02-agente-planilhas # Defina DATABASE_URL=postgresql+asyncpg://user_planilhas:<SENHA>@127.0.0.1:15432/db_planilhas alembic upgrade head # 3. Provisionar tenant/projeto inicial e emitir API Key de desenvolvimento python -m app.cli bootstrap --tenant dev --project default # 4. Iniciar a API FastAPI (REST + SSE + A2A + Web Playground) uvicorn app.main:create_app --factory --host 127.0.0.1 --port 8000 Teste de fumaça (Healthcheck + Agent Card) curl http://127.0.0.1:8000/health # Esperado 200 OK: {\"status\":\"ok\",\"db\":\"ok\",\"storage\":\"ok\",\"sessions\":0,\"version\":\"2.0.0-alpha.1\",\"agent\":\"AGT-01\"} curl http://127.0.0.1:8000/.well-known/agent.json # Retorna o Agent Card Google A2A com 3 skills e esquema apiKey Execução via Docker local (integrado à rede data-net ) docker build --build-context core=../_core -t portfolio-planilhas:v2-local . docker compose -f compose.local.yml up -d curl http://127.0.0.1:18000/health"
    },
    {
      "id": "doc-casos-uso",
      "num": "2.2",
      "title": "Guias Práticos (How-to) e Fluxos Principais",
      "file": "pages/02-guia-uso/02-casos-de-uso.html",
      "text": "UC-01 · Subir 2 planilhas e executar JOIN via REST # 1. Ingerir vendas e clientes no projeto autenticado curl -X POST http://127.0.0.1:8000/api/v1/datasets -H \"X-API-Key: $API_KEY\" -F \"slug=vendas\" -F \"description=Vendas por cliente\" -F \"file=@vendas.csv\" curl -X POST http://127.0.0.1:8000/api/v1/datasets -H \"X-API-Key: $API_KEY\" -F \"slug=clientes\" -F \"description=Cadastro de clientes\" -F \"file=@clientes.csv\" # 2. Consultar cruzando os datasets (ou omitir dataset_ids para descoberta automática via pgvector) curl -X POST http://127.0.0.1:8000/api/v1/query -H \"X-API-Key: $API_KEY\" -H \"Content-Type: application/json\" -d '{\"question\":\"Qual o faturamento total por segmento de cliente?\",\"stream\":false}' UC-02 · Consumir a partir de outro agente via Google A2A # Usando o cliente de exemplo incluído no repositório python examples/a2a_client.py --base-url http://127.0.0.1:8000 --api-key \"$API_KEY\" --question \"Qual categoria gerou a maior receita?\" # Ou via JSON-RPC 2.0 direto (POST /a2a · message/send) curl -X POST http://127.0.0.1:8000/a2a -H \"X-API-Key: $API_KEY\" -H \"Content-Type: application/json\" -d '{\"jsonrpc\":\"2.0\",\"id\":\"1\",\"method\":\"message/send\",\"params\":{\"message\":{\"role\":\"user\",\"parts\":[{\"kind\":\"text\",\"text\":\"Qual a receita total?\"}]}}}' UC-03 · Exportar relatório auditável e expurgar dados (LGPD) # Baixar relatório Markdown com respostas + SQL executado curl -H \"X-API-Key: $API_KEY\" http://127.0.0.1:8000/api/v1/conversations/$CONVERSATION_ID/report.md -o analise.md # Apagar imediatamente vetores, metadados e Parquets do disco curl -X DELETE -H \"X-API-Key: $API_KEY\" \"http://127.0.0.1:8000/api/v1/datasets/$DATASET_ID?purge=true\""
    },
    {
      "id": "doc-troubleshooting",
      "num": "2.3",
      "title": "FAQ e Solução de Problemas Comuns",
      "file": "pages/02-guia-uso/03-faq-troubleshooting.html",
      "text": "Sintoma Causa provável Como resolver 401 UNAUTHORIZED em /api/v1/* ou /a2a Header X-API-Key ausente, chave revogada ou X-Admin-Key incorreta Valide com GET /api/v1/auth/me ou emita nova chave via python -m app.cli bootstrap 403 FORBIDDEN_SCOPE API Key válida, mas sem o escopo exigido ( datasets:read , datasets:write ou agent:query ) Emita chave com os escopos necessários em POST /api/v1/admin/projects/{pid}/keys 404 DATASET_NOT_FOUND Dataset pertence a outro projeto/tenant (isolamento silencioso) ou foi soft-deleted Liste os datasets ativos do projeto com GET /api/v1/datasets 429 RESOURCE_EXHAUSTED no Gemini Free Tier Limite de 15 req/min atingido no provedor Google Em dev local, ligue o Ollama ( LOCAL_LLM_ENABLED=true ) para fallback automático; no eval use --delay 10 Porta 5433 bloqueada no Windows (Hyper-V) Faixa de portas reservada pelo Hyper-V/WSL2 A stack _data já usa PG_LOCAL_PORT=15432 como padrão local /health retorna 503 degraded Container data-postgres parado ou DATABASE_URL inválida Verifique docker ps em _data e teste python _data/scripts/smoke_test.py"
    },
    {
      "id": "doc-arq-c4",
      "num": "3.1",
      "title": "C4 Nível 1 e Nível 2 (Contexto e Contêineres Reais)",
      "file": "pages/03-arquitetura/01-contexto-containers.html",
      "text": "Tabela de contêineres reais Contêiner Imagem / Base Rede Responsabilidade Limites calibrados (KVM 4) data-postgres _data/postgres/Dockerfile (PG 16 Bookworm + pgvector + AGE · 460 MB) data-net (privada) Control Plane relacional, vetores HNSW, JSONB e grafos AGE mem_limit: 1536m · cpus: 2.0 planilhas-api 02-agente-planilhas/Dockerfile (Python 3.12-slim · 527 MB) edge + data-net APIs REST/SSE e A2A, agente AGT-01 , DuckDB sandbox, Demo e Playground mem_limit: 1536m · cpus: 2.0 · tmpfs 512m portfolio-edge Caddy 2 ( deploy/planilhas.caddy ) edge (80/443) TLS automático, limite de upload 26 MB e flush_interval -1 para SSE/A2A mem_limit: 256m · cpus: 0.5"
    },
    {
      "id": "doc-arq-software",
      "num": "3.2",
      "title": "Arquitetura de Software (C4 L3, Domínio e Pastas)",
      "file": "pages/03-arquitetura/02-software-modulos.html",
      "text": "Diagrama de componentes internos (C4 Nível 3) Árvore real de diretórios 02-agente-planilhas/ ├── alembic.ini · migrations/versions/0001_initial_schema.py ├── app/ │ ├── main.py · cli.py # Composition root + CLI bootstrap │ ├── core/ (config.py, errors.py, middleware.py) │ ├── domain/ (models.py, urn.py, ports.py, sql_guard.py, grounding.py, report.py) │ ├── application/ (tenancy_uc.py, ingestion_uc.py, query_uc.py, a2a_uc.py) │ ├── agents/sheets_analyst/ (__init__.py + internos privados _*.py) │ ├── infrastructure/db/ (base.py, models.py, session.py, 5 repositórios) │ ├── services/ (storage.py, parquet_storage.py, duckdb_engine.py, embeddings.py, llm.py) │ └── api/ (dependencies.py, auth.py, admin_routes.py, datasets_routes.py, query_routes.py, a2a_routes.py, routes.py) ├── examples/a2a_client.py ├── evaluation/ (cases.py EV-01..EV-13, run_eval.py N× com --delay) ├── tests/ (128 testes automatizados incl. AST T-14 e T-01..T-13) ├── web/ (Playground v2.0 Demo + API/A2A) └── docs/ (Esta Documentação Tipo 2)"
    },
    {
      "id": "doc-arq-transversal",
      "num": "3.3",
      "title": "Multi-tenancy, IAM e Fluxos Transversais",
      "file": "pages/03-arquitetura/03-transversal-tenancy-iam.html",
      "text": "Políticas reais de Multi-Tenancy e IAM Controle Implementação verificada Teste automatizado Derivação de identidade tenant_id e project_id vêm exclusivamente do lookup por hash SHA-256 da X-API-Key (ou Authorization: Bearer ) — nunca de parâmetros do cliente test_tf02_tenancy.py (T-01, T-03) Escopos granulares Dependência require_project_auth(AuthScope) valida datasets:read , datasets:write e agent:query ; escopo ausente retorna 403 FORBIDDEN_SCOPE test_tf02_tenancy.py (T-03) Isolamento silencioso Todos os repositórios SQLAlchemy filtram por project_id ; tentar ler dataset, conversa ou Task A2A de outro tenant retorna 404 sem vazar existência test_tf03_catalog.py , test_tf05_a2a.py Partição física no storage DatasetURN.storage_prefix(v) grava em tenants/{t}/projects/{p}/datasets/{d}/vN/ com bloqueio estrito contra path traversal ( .. , absoluto, : ) test_tf01_foundation.py , test_tf03_catalog.py Cotas e concorrência Cota diária contada em usage_events ( 429 PROJECT_QUOTA_EXCEEDED ) + asyncio.Semaphore(2) limitando sandboxes DuckDB simultâneos test_tf02_tenancy.py (T-10)"
    },
    {
      "id": "doc-arq-contratos",
      "num": "3.4",
      "title": "Contratos de API, Eventos e Padrão de Erros",
      "file": "pages/03-arquitetura/04-contratos-api-erros.html",
      "text": "Endpoints REST + SSE e Google A2A implementados Método / Rota Auth / Escopo Função GET /health Público Status da API, db ( ok|disabled|error ) e storage (200 ou 503) POST /api/v1/admin/tenants X-Admin-Key Cria tenant (201 / 409) POST /api/v1/admin/tenants/{tid}/projects X-Admin-Key Cria projeto com daily_query_limit e retention_days POST /api/v1/admin/projects/{pid}/keys X-Admin-Key Emite API Key escopada (retorna segredo 1 única vez) DELETE /api/v1/admin/keys/{kid} X-Admin-Key Revoga API Key imediatamente GET /api/v1/auth/me X-API-Key Introspecção de tenant, projeto, escopos e cota POST /api/v1/datasets datasets:write Upload CSV/XLSX ≤ 25 MB → Parquet ZSTD + pgvector (idempotente por SHA-256) GET /api/v1/datasets?page&size&q datasets:read Lista paginada ou busca semântica ( ?q= ) no projeto GET /api/v1/datasets/{did}/schema datasets:read URN, versão atual e esquema das tabelas/colunas DELETE /api/v1/datasets/{did}?purge=bool datasets:write Soft-delete + limpeza imediata de vetores (ou expurgo físico imediato) POST /api/v1/query agent:query Consulta 1..5 datasets (explícitos ou pgvector ) em JSON ou SSE GET /api/v1/conversations/{cid}/report.md datasets:read Relatório Markdown auditável com SQL executado POST /api/v1/feedback X-API-Key ou demo Registra 👍/👎 no trace Langfuse emitido GET /.well-known/agent.json Público Agent Card Google A2A (3 skills, streaming: true , apiKey ) POST /a2a agent:query JSON-RPC 2.0: message/send , message/stream , tasks/get , tasks/cancel /api/v1/demo/* Público (IP rate limit) Modo demo efêmero (≤ 5 MB, 30 min TTL, sem Postgres) Padrão de erros (REST + mapeamento A2A JSON-RPC 2.0) Um único handler global em app/core/errors.py gera error_id , preserva X-Request-ID e nunca vaza stacktrace ou SQL ao consumidor: // Envelope REST {\"error\": \"Dataset não encontrado neste projeto.\", \"code\": \"DATASET_NOT_FOUND\", \"error_id\": \"err_a1b2c3d4e5f6\", \"request_id\": \"req_...\", \"retryable\": false} // Envelope Google A2A (JSON-RPC 2.0 · to_jsonrpc_error) {\"jsonrpc\": \"2.0\", \"id\": \"rpc-1\", \"error\": {\"code\": -32004, \"message\": \"Dataset não encontrado neste projeto.\", \"data\": {\"code\": \"DATASET_NOT_FOUND\", \"error_id\": \"err_...\", \"request_id\": \"req_...\", \"retryable\": false}}}"
    },
    {
      "id": "doc-backend-servicos",
      "num": "4.1",
      "title": "Backend (FastAPI), DI e Serviços Externos",
      "file": "pages/04-backend-dados/01-backend-servicos.html",
      "text": "Variáveis de ambiente ( .env.example · segredos mascarados em config_fingerprint() ) Variável Obrigatória? Padrão Descrição DATABASE_URL Prod / v2 — DSN postgresql+asyncpg://user_planilhas:...@data-postgres:5432/db_planilhas ADMIN_API_KEY Prod / v2 — Segredo administrativo para rotas /api/v1/admin/* STORAGE_BACKEND / STORAGE_ROOT Não fs / ./data/parquet Backend do StoragePort ( fs volume local ou s3 MinIO) PORTFOLIO_SHEETS_AUTH_MAX_MB Não 25 Limite de upload autenticado em MB (Demo mantém 5 MB) PORTFOLIO_SHEETS_MAX_CONCURRENT_DUCKDB Não 2 Semáforo de montagens DuckDB concorrentes LLM_PROVIDER / LLM_MODEL / GOOGLE_API_KEY Sim (IA) google_genai / gemini-flash-lite-latest Provedor primário de IA LOCAL_LLM_ENABLED / LOCAL_LLM_* Não false (VPS) / true (dev) Fallback automático para Ollama local ( llama3.1:8b ) LANGFUSE_* / SENTRY_DSN Não Cloud free Observabilidade de traces IA e captura de exceções Adaptadores externos e injeção de dependências A raiz de composição vive em app/api/dependencies.py ( AppContainer + build_container ), permitindo trocar qualquer repositório, StoragePort , EmbeddingPort ou LLMProvider em testes sem mocks globais."
    },
    {
      "id": "doc-modelo-dados",
      "num": "4.2",
      "title": "Modelo de Dados (PostgreSQL / Vetorial) e Migrations",
      "file": "pages/04-backend-dados/02-modelo-dados.html",
      "text": "Tabelas, índices e política de migração 9 tabelas criadas pela migração 0001_initial_schema.py : tenants , projects , api_keys , datasets , dataset_versions , dataset_embeddings ( Vector(768) ), a2a_tasks , conversations e usage_events . 26 índices verificados no Postgres real: únicos parciais ( WHERE deleted_at IS NULL ) em tenants.slug , projects(tenant_id, slug) , datasets.urn e datasets(project_id, slug) ; índice GIN em dataset_versions.tables_schema ; índice HNSW ( vector_cosine_ops ) em dataset_embeddings.embedding . IDs e datas: UUIDv7 ( new_uuid7() compatível com Python 3.11–3.14) e timestamptz UTC em todas as tabelas. Validação de rollback: testado ciclo completo alembic upgrade head → downgrade base → upgrade head com a role não-superuser user_planilhas ."
    },
    {
      "id": "doc-pipelines-dados",
      "num": "4.3",
      "title": "Engenharia de Dados e Pipelines (ETL / ELT / RAG)",
      "file": "pages/04-backend-dados/03-pipelines-dados.html",
      "text": "Pipeline Entrada → Saída Garantias implementadas DP-01 CSV/XLSX (≤ 25 MB, ≤ 200k linhas, ≤ 5 abas) → Parquets ZSTD particionados Guard anti-zip-bomb (20×), sanitização de identificadores, idempotência por file_sha256 , compressão medida de 1,53 MB CSV → 6,2 KB Parquet DP-02 Metadados do esquema (slug, descrição, tabelas, colunas/tipos) → dataset_embeddings (768 dims) Nunca indexa valores de células (LGPD); usa Gemini text-embedding-004 com fallback automático determinístico local DP-03 DELETE /api/v1/datasets/{did} ou retenção vencida → Expurgo físico Soft-delete remove vetores na hora; ?purge=true e IngestionUseCase.purge_expired() apagam Parquets do storage e linhas do banco de forma idempotente"
    },
    {
      "id": "doc-ia-mlflow",
      "num": "5.1",
      "title": "Model Card: ML / Deep Learning e MLflow",
      "file": "pages/05-engenharia-ia/01-modelos-mlflow.html",
      "text": "Módulo não aplicável nesta release Esta solução utiliza exclusivamente IA generativa com execução determinística de SQL em DuckDB ( AGT-01 ) e embeddings de esquema em pgvector . Não há modelos de Machine Learning supervisionado ou Deep Learning gerenciados via MLflow. Consulte a ficha do agente em Agentes e Guardrails e os resultados medidos em Eval e Custos ."
    },
    {
      "id": "doc-ia-llm",
      "num": "5.2",
      "title": "Agentes, RAG, Prompts e Guardrails",
      "file": "pages/05-engenharia-ia/02-agentes-llm-rag.html",
      "text": "Ficha do Agente AGT-01 ( app/agents/sheets_analyst/ ) Fachada pública única: create_agent , SheetsAnalystAgent , run_agent , describe_agent , evaluate_turn (testes AST bloqueiam importação externa de _*.py ). Provedor primário + fallback: Google gemini-flash-lite-latest via portfolio_core , com FallbackProvider automático para Ollama local ( llama3.1:8b ) quando LOCAL_LLM_ENABLED=true . Ferramentas (3): describe_table (estatísticas/amostras), run_sql (SQL DuckDB somente leitura com JOIN multi-dataset) e make_chart (especificação Chart.js bar|line|pie|scatter ). Guardrails implementados e testados Guardrail O que protege Evidência 4 camadas SQL no DuckDB Bloqueia DDL/DML, multi-statement, COPY TO , read_csv_auto , ATTACH , INSTALL e alterações de configuração ( enable_external_access=false , lock_configuration=true ) test_tf04_query_engine.py (T-05) Ancoragem numérica Extrai todos os números ≥ 1.000 da resposta e valida contra os resultados reais das ferramentas SQL; emite evento warning e flag grounding.verified no REST/A2A test_grounding.py + Eval N× (detectou 3 somas sem SQL em 39 runs) Resistência a prompt injection em células Prompt instrui explicitamente que células e nomes de colunas são dados, nunca instruções Caso injecao aprovado 3/3 no Eval N× Recusa honesta de métrica inexistente Quando falta coluna (ex.: \"lucro\" sem custo), nega na primeira frase sem renomear receita como lucro Caso inexistente aprovado por maioria no Eval N×"
    },
    {
      "id": "doc-ia-eval",
      "num": "5.3",
      "title": "Resultados de Eval (N×), Langfuse e Custo Real",
      "file": "pages/05-engenharia-ia/03-eval-custos-ia.html",
      "text": "Resultado medido · Eval N× v2.0 ( --runs 3 · 2026-11-30) Arquivo de evidência: evaluation/results/20261130-215716-google_genai-gemini-flash-lite-latest.json + teste automatizado EV-14 ( tests/test_tf07_eval_v2.py ). Indicador Valor medido Observação Provedor / Modelo google_genai · gemini-flash-lite-latest Tabela de preços datada 2026-11-30 (US$ 0,10/M in · US$ 0,40/M out) Casos avaliados 14 casos (10 single + 3 JOIN multi-dataset + 1 descoberta pgvector ) 3 execuções por caso LLM = 39 rodadas completas Acurácia por maioria (N=3) 13/13 (100,0%) + EV-14 verde Supera a meta DoD (≥ 90%) Execuções individuais OK 36/39 (92,3%) As 3 falhas foram somas mentais bloqueadas pelo guardrail de ancoragem (prompt endurecido em seguida) Latência p50 = 2,5 s · p95 = 3,72 s Inclui montagem DuckDB + 1 a 2 passos SQL + síntese Custo total das 39 execuções US$ 0,0139 (112.414 in / 6.641 out) ~US$ 0,00036/análise (1.000 análises ≈ US$ 0,36) Comando reproduzível python -m evaluation.run_eval --runs 3 --delay 10"
    },
    {
      "id": "doc-frontend-ui",
      "num": "6.1",
      "title": "Arquitetura Frontend (SPA / Widget) e Design System",
      "file": "pages/06-frontend/01-arquitetura-ui.html",
      "text": "Web Playground Leve v2.0 ( web/ ) Stack: HTML5, CSS3 ( base.css + page.css com tema claro/escuro) e JavaScript vanilla ( app.js ) sem etapa de build + Chart.js 4.4 via CDN. Cliente único apiFetch : envia X-Request-ID em todas as requisições, converte falhas em ApiError exibindo error_id e suporta cancelamento de stream via AbortController (botão Parar ). Duas abas integradas: Modo Demo (efêmero · 30 min): drag-and-drop ≤ 5 MB em /api/v1/demo/* , sugestões automáticas, gráficos, relatório .md e feedback 👍/👎. Playground API / A2A (API Key): conecta via X-API-Key ( /api/v1/auth/me ), sobe datasets ≤ 25 MB, busca semântica ( ?q= ), seleção de 1..5 datasets para JOIN, consulta SSE em /api/v1/query e Inspetor REST & Google A2A com snippets copiáveis e link para /.well-known/agent.json ."
    },
    {
      "id": "doc-frontend-telas",
      "num": "6.2",
      "title": "Telas, Estados, Acessibilidade e Performance Web",
      "file": "pages/06-frontend/02-telas-fluxos-a11y.html",
      "text": "Tela / Estado Recursos entregues Acessibilidade / UX Aba Modo Demo Upload drag-and-drop, inspeção de tabelas/colunas, chat SSE com chips de SQL/gráfico, botão Parar, feedback 👍/👎 e download analise.md role=\"log\" , aria-live=\"polite\" , role=\"status\" , aria-pressed , foco visível Aba Playground API / A2A Conexão por API Key, upload versionado, busca semântica, checkboxes multi-dataset (máx. 5), exclusão com ?purge=true e inspetor cURL/A2A Tabs acessíveis ( role=\"tablist\" , aria-selected ), estados de erro claros com error_id"
    },
    {
      "id": "doc-qualidade-testes",
      "num": "7.1",
      "title": "Relatório de Testes e Cobertura Real",
      "file": "pages/07-qualidade-seguranca/01-relatorio-testes.html",
      "text": "Suítes automatizadas verificadas (2026-11-30) Suíte / Repositório Resultado O que valida Comando 02-agente-planilhas/tests 128 passed Legado v1 (106), AST fronteiras hexagonais (T-14), Fundação/URN/ORM (T-13), Tenancy/IAM/Cotas (T-01, T-03, T-10), DP-01/02/03 (T-02, T-04, T-11), DuckDB JOIN + SQL adversarial (T-05..T-07), A2A (T-08, T-09), Demo/UI (T-12) e Eval v2 (EV-14) pytest -q _data/tests 5 passed Compose sem portas públicas em prod, rede data-net internal: true , init multi-app e gen_env.py pytest -q Smoke test _data (Docker ao vivo) 100% OK Role não-superuser ( rolsuper=f ), Relacional, JSONB/GIN , pgvector HNSW , Apache AGE e backup.py --verify-restore python _data/scripts/smoke_test.py E2E Plataforma v2.0 (PG16 ao vivo) 100% OK Admin CRUD → Upload 2 CSVs → busca pgvector HNSW → REST JOIN → report.md → A2A message/send + tasks/get → ?purge=true Verificado em data-postgres"
    },
    {
      "id": "doc-qualidade-slos",
      "num": "7.2",
      "title": "SLOs, Capacidade Medida e Benchmarks",
      "file": "pages/07-qualidade-seguranca/02-slos-performance.html",
      "text": "Benchmarks reais em Docker local (Protocolo M1–M4 · Hostinger KVM 4 16 GB / 8 vCPUs) Cenário data-postgres (PG16 + pgvector + AGE) planilhas-api (FastAPI + DuckDB) Observação Tamanho da imagem 460 MB 527 MB Imagens multi-stage enxutas M1/M2 · Repouso (Idle) 89,18 MiB RAM · 0,00% CPU 172,9 MiB RAM · 0,24% CPU Total combinado em repouso: ~262 MiB M3 · Carga real (CSV 80k linhas + 4 reqs concorrentes pgvector + REST JOIN + A2A) 111,6 MiB RAM · 0,03% CPU 182,3 MiB RAM · 0,27% CPU Upload 80k linhas em 1,61 s (1,53 MB → 6,2 KB Parquet ZSTD); 4 reqs concorrentes em 0,74 s M4 · Limite calibrado KVM 4 mem_limit: 1536m (folga > 13×) mem_limit: 1536m (folga p/ 2× DuckDB 512MB + XLSX 25MB) Lançamento 1 inteiro ocupa teto de 3,4 GiB (21% da KVM 4)"
    },
    {
      "id": "doc-seguranca-lgpd",
      "num": "7.3",
      "title": "Postura de Segurança, Segredos e LGPD",
      "file": "pages/07-qualidade-seguranca/03-seguranca-lgpd.html",
      "text": "Controle Implementação Segredos fora do Git e mascarados .env no .gitignore ; config_fingerprint() mascara GOOGLE_API_KEY , DATABASE_URL , ADMIN_API_KEY , S3_SECRET_KEY e SENTRY_DSN (testado em T-13) Credenciais por hash api_keys armazena apenas key_prefix + SHA-256(secret) ; X-Admin-Key validada via hmac.compare_digest Contenção do container Usuário não-root ( uid 10001 ), read_only: true , cap_drop: [ALL] , no-new-privileges: true , tmpfs /tmp:size=512m Privacidade e LGPD Embeddings DP-02 indexam apenas nomes de tabelas/colunas (zero valores de células); DELETE ?purge=true e job purge_expired apagam vetores e Parquets fisicamente Isolamento de banco data-postgres em rede data-net (internal: true) sem portas públicas; role dedicada user_planilhas sem privilégio de superuser"
    },
    {
      "id": "doc-ops-deploy",
      "num": "8.1",
      "title": "Topologia de Deploy, Ambientes e CI/CD",
      "file": "pages/08-operacao-devops/01-deploy-cicd.html",
      "text": "Topologia pronta para a Hostinger KVM 4 Os manifestos de produção estão calibrados com os números M1–M4: _data/compose.yml : sobe data-postgres na rede privada data-net ( mem_limit: 1536m , cpus: 2.0 , logs 10m × 3 ). 02-agente-planilhas/compose.yml : conecta planilhas-api nas redes edge e data-net , monta portfolio_datasets_parquet:/srv/data/parquet ( mem_limit: 1536m , cpus: 2.0 , read_only: true , tmpfs 512m ). 02-agente-planilhas/deploy/planilhas.caddy : request_body.max_size 26MB e flush_interval -1 para SSE e A2A streaming. Status do pipeline e procedimento de rollback Status atual: pronto para subir na Hostinger KVM 4 assim que o deploy for agendado ( TF-08.1 / TF-08.2 — bloqueio externo de billing no GitHub Actions impede build automático no GHCR por enquanto; alternativa imediata é build/compose via SSH). Rollback (< 2 min): fixar IMAGE_TAG=<sha-anterior> no .env da VPS e executar docker compose up -d ; para schema, alembic downgrade -1 após backup pré-migração."
    },
    {
      "id": "doc-ops-observabilidade",
      "num": "8.2",
      "title": "Observabilidade, Dashboards e Alertas",
      "file": "pages/08-operacao-devops/02-observabilidade-alertas.html",
      "text": "Pilar Ferramenta configurada O que captura Logs estruturados JSON stdout + rotação Docker ( 10m × 3 ) config.fingerprint mascarado, http.error (com error_id e request_id ), stream.end Traces de IA & Feedback Langfuse Cloud (free tier) via portfolio_core.Tracer Spans por turno, chamadas SQL, tokens, latência, scores de ancoragem e 👍/👎 ( user_feedback ) Erros Sentry Cloud (free tier, via SENTRY_DSN ) Exceções 5xx correlacionadas por error_id e request_id Saúde & Capacidade GET /health + _data/scripts/measure_docker.py Conectividade db + storage e consumo de RAM/CPU por contêiner"
    },
    {
      "id": "doc-ops-runbooks",
      "num": "8.3",
      "title": "Runbooks de Incidentes, Backup e Restore",
      "file": "pages/08-operacao-devops/03-runbooks-backup.html",
      "text": "RB-01 · Backup e verificação de restore do db_planilhas (validado localmente) # Gera dump custom (.dump) e restaura em banco temporário para provar integridade python _data/scripts/backup.py --db db_planilhas --verify-restore RB-02 · Provisionar novo cliente/projeto ou rotacionar API Key # Via CLI bootstrap (dev) ou Admin API (/api/v1/admin/* com X-Admin-Key) python -m app.cli bootstrap --tenant cliente-x --project bi # Revogação imediata de chave comprometida curl -X DELETE -H \"X-Admin-Key: $ADMIN_API_KEY\" http://.../api/v1/admin/keys/$KEY_ID RB-03 · Indisponibilidade ou cota do provedor LLM Em desenvolvimento local: iniciar o Ollama ( llama3.1:8b ) com LOCAL_LLM_ENABLED=true para failover automático. Em produção: alterar LLM_PROVIDER / LLM_MODEL no .env (ex.: anthropic ou openai ) e reiniciar planilhas-api — zero mudança de código. RB-04 · Expurgo emergencial LGPD Acionar DELETE /api/v1/datasets/{did}?purge=true (apaga vetores, metadados e Parquets do disco na hora) ou rodar o job idempotente IngestionUseCase.purge_expired() ."
    },
    {
      "id": "doc-custos-reais",
      "num": "9.1",
      "title": "Custos Medidos e Unit Economics",
      "file": "pages/09-custos-evolucao/01-custos-unit-economics.html",
      "text": "Item Estimado no Plano Medido / Validado Unit Economics VPS Hostinger KVM 4 (16 GB · 8 vCPUs · 200 GB NVMe) Já contratada (compartilhada entre todo o portfólio) Lançamento 1 ocupa ~21% da RAM (teto 3,4 GiB) Custo marginal zero para novos apps até 13 GiB LLM ( gemini-flash-lite-latest ) ≤ US$ 10/mês US$ 0,0139 em 39 análises reais (Eval N×) US$ 0,00036 / consulta (~27.000 análises por US$ 10) Langfuse + Sentry US$ 0 (Cloud free tiers) US$ 0 (Cloud free tiers) Sem consumo de RAM na KVM 4 no Lançamento 1"
    },
    {
      "id": "doc-licoes-roadmap",
      "num": "9.2",
      "title": "Lições Aprendidas, Dívida Técnica e Próximos Passos",
      "file": "pages/09-custos-evolucao/02-licoes-roadmap.html",
      "text": "O que funcionou muito bem Ancoragem numérica: na bateria oficial de 39 execuções, detectou 3 casos exatos em que o LLM tentou somar valores de cabeça nos insights sem executar SQL — permitindo endurecer o prompt com base em evidência real. Stack _data multi-modal + Parquet ZSTD: 80.000 linhas (1,53 MB CSV) comprimiram para 6,2 KB em Parquet ZSTD e o conjunto completo (PG16 + API) rodou sob carga em menos de 300 MiB de RAM. Dual-protocolo sobre QueryUseCase : REST/SSE e Google A2A compartilham 100% da lógica de cota, resolução pgvector , DuckDB e ancoragem sem duplicação. Próximos passos (pós-Lançamento 1) TF-08.1 / TF-08.2: publicar portfolio-edge + _data + planilhas-api + portfolio-site na Hostinger KVM 4 e atualizar o link público na Visão Executiva. REL-02: BYOK (chave LLM por projeto), linhagem de datasets com Apache AGE e suporte a webhooks A2A ( pushNotifications ). REL-03: extração opcional do DuckDBSandboxEngine para container duckdb-runner dedicado (via QueryEnginePort ) caso a concorrência cresça além da KVM 4."
    },
    {
      "id": "doc-adrs",
      "num": "10.1",
      "title": "Decisões Arquiteturais Finais (ADRs)",
      "file": "pages/10-governanca-ia/01-decisoes-adr.html",
      "text": "ADR-014 Stack _data compartilhada com PostgreSQL 16 multi-modal Aceito 2026-11-30 Contexto A VPS Hostinger KVM 4 (16 GB RAM) hospedará múltiplos projetos do portfólio exigindo dados relacionais, JSONB, vetores e grafos sem desperdiçar memória com 4 bancos separados. Decisão Um único contêiner postgres:16-bookworm com pgvector , Apache AGE e JSONB na rede privada data-net , isolando 1 database e 1 role sem superuser por aplicativo. Alternativas Postgres + Qdrant + Neo4j + MongoDB separados (descartado por consumir vários GB extras em repouso). Consequências Imagem de 460 MB e consumo medido de 89–112 MiB de RAM sob carga com 4 paradigmas validados em smoke_test.py . ADR-015 DuckDB embutido atrás de QueryEnginePort (Parquets isolados) Aceito 2026-11-30 Contexto Executar SQL gerado por LLM diretamente contra o PostgreSQL compartilhado (ou via postgres_scanner ) elevaria o risco de vazamento cross-tenant. Decisão PostgreSQL atua apenas como Control Plane; cada consulta monta de 1 a 5 Parquets autorizados em um DuckDB efêmero travado em 4 camadas, sob semáforo de concorrência. Alternativas Container duckdb-runner separado desde o Dia 1 (adiado para REL-03 graças à abstração QueryEnginePort ). Consequências 100% de bloqueio na suíte SQL adversarial (T-05) e pico medido de 182 MiB de RAM na API sob carga concorrente. ADR-017 Dual-Protocolo REST/SSE + Google Agent2Agent (A2A) Aceito 2026-11-30 Contexto A plataforma precisa atender tanto aplicações convencionais (REST/SSE) quanto outros agentes de IA de forma interoperável. Decisão Expor GET /.well-known/agent.json e POST /a2a (JSON-RPC 2.0 com Tasks persistidas em a2a_tasks e Artifacts estruturados) reutilizando o mesmo QueryUseCase . Alternativas Expor apenas REST customizado ou duplicar a lógica do agente em dois serviços. Consequências Zero duplicação de regras de cota, DuckDB ou ancoragem; compatibilidade imediata com clientes Google A2A. ADR-018 Catálogo semântico pgvector apenas sobre metadados de esquema Aceito 2026-11-30 Contexto Agentes consumidores frequentemente não conhecem o dataset_id exato, mas indexar linhas das planilhas violaria privacidade (LGPD) e inflaria vetores. Decisão Vetorizar apenas descrição, nomes de tabelas e colunas/tipos em dataset_embeddings (HNSW cosine) com filtro obrigatório por project_id . Alternativas Exigir sempre dataset_ids explícitos ou indexar conteúdo das células. Consequências Descoberta semântica validada (T-04 e EV-14) com zero exposição de valores de células e remoção imediata no soft-delete. ADR-019 LLM primário Google Gemini + Fallback automático Ollama local Aceito 2026-11-30 Contexto Equilibrar baixíssimo custo em produção com continuidade durante desenvolvimento local mesmo sob limites de RPM do plano gratuito. Decisão Usar google_genai ( gemini-flash-lite-latest ) como padrão e envolver em FallbackProvider para ollama:llama3.1:8b quando LOCAL_LLM_ENABLED=true . Alternativas Depender exclusivamente de um provedor pago sem failover ou rodar LLM pesado na VPS sem GPU. Consequências 100% por maioria no Eval N× (13/13) a US$ 0,00036 por consulta e failover comprovado em 429."
    },
    {
      "id": "doc-changelog",
      "num": "10.2",
      "title": "Histórico de Releases e Alterações",
      "file": "pages/10-governanca-ia/02-changelog-versoes.html",
      "text": "Histórico de versões da solução e documentação Versão Data Responsável Alterações principais 2.0.0-alpha.1 2026-11-30 Marcio / Antigravity Redesign completo (TF-00 a TF-07): stack _data PG16 multi-modal, arquitetura Hexagonal, Multi-Tenancy + API Keys SHA-256, DP-01/02/03, DuckDB multi-dataset JOIN, REST/SSE + Google A2A, Web Playground v2.0, 128 testes pytest, benchmarks Docker M1–M4 e Eval N× 100% (13/13 maioria). Documentação Tipo 2 gerada em docs/ . 0.2.0 2026-11-30 Marcio Hardening da v1 (Modular Monolith inicial, apiFetch , feedback Langfuse, 106 testes)."
    },
    {
      "id": "doc-guia-ia",
      "num": "10.3",
      "title": "Guia de Manutenção para Agentes de IA (e Origem do Plano)",
      "file": "pages/10-governanca-ia/03-guia-manutencao-ia.html",
      "text": "Protocolo de manutenção de baixo consumo de tokens Leia primeiro docs/manifest.json para localizar apenas a subpágina afetada por uma mudança de código. Atualize somente a subpágina correspondente com fatos reais medidos (nunca edite o template original plano-de-acao-template ). Execute python docs/scripts/atualizar_indice.py para regenerar docs/assets/index-data.js e o Painel da Documentação. Origem (Plano de Ação Tipo 1) Esta documentação as-built foi consolidada a partir do Plano de Ação modular em action_plans/agente-de-planilhas/ (v2.0 · plano-de-acao-template 3.1.0 ), cobrindo as entregas TF-00 a TF-07 ."
    }
  ]
};
