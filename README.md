# IA-Devs-Proj02-RafaelNovoDaRosa

# Implementation Plan: Agente de Análise Financeira

## Overview

Plano de implementação do Agente de Análise Financeira: sistema híbrido baseado em LangGraph + FastAPI com coleta de dados via FinancialAPI_Tool (yfinance + Alpha Vantage), RAG Engine (ChromaDB), SafetyGuard contra prompt injection, observabilidade correlacionada (structlog + OpenTelemetry + Prometheus), pipeline CI/CD com análise de logs por IA e automação low-code via n8n.
Link Kanbam projects Github: https://github.com/users/rafaelnrosa/projects/2/views/1
Link Vídeo: https://drive.google.com/file/d/18qn4MQulBFWeyqd3KsjbYtafkiHOpGOK/view?usp=drive_link
Link Github: https://github.com/rafaelnrosa/IA-Devs-Proj02-RafaelNovoDaRosa

## Task Dependency Graph

```json
{
  "waves": [
    { "wave": 1, "tasks": ["1"] },
    { "wave": 2, "tasks": ["2"] },
    { "wave": 3, "tasks": ["3"] },
    { "wave": 4, "tasks": ["4", "5", "6", "7"] },
    { "wave": 5, "tasks": ["8"] },
    { "wave": 6, "tasks": ["9"] },
    { "wave": 7, "tasks": ["10"] },
    { "wave": 8, "tasks": ["11"] },
    { "wave": 9, "tasks": ["12", "13"] },
    { "wave": 10, "tasks": ["14", "15", "16"] },
    { "wave": 11, "tasks": ["17", "18", "19"] }
  ]
}
```

## Tasks

- [X] 1. Infraestrutura base do projeto

  - [X] 1.1. Criar estrutura de diretórios do projeto (`app/`, `tests/`, `docs/`, `.github/`, `scripts/`)
  - [X] 1.2. Criar `pyproject.toml` com dependências, configurações do ruff, mypy e pytest
  - [X] 1.3. Criar `.env.example` com todas as variáveis de ambiente necessárias (LLM, APIs, segurança, observabilidade, armazenamento)
  - [X] 1.4. Criar `Dockerfile` com imagem Python 3.11, instalação de dependências e entrypoint uvicorn
  - [X] 1.5. Criar `docker-compose.yml` com serviços da aplicação e do n8n
- [X] 2. Modelos Pydantic de domínio

  - [X] 2.1. Criar `app/models/requests.py` com `AnaliseRequest` (empresa, simbolo, datas, tipo_analise) e `DocumentoIngestaRequest`
  - [X] 2.2. Criar `app/models/responses.py` com `MetricasFinanceiras`, `Relatorio`, `JobStatusResponse` e `ErrorResponse`
  - [X] 2.3. Criar `app/agent/state.py` com `AgentState` (TypedDict com todos os campos: input, dados coletados, análise, controle e mensagens)
- [X] 3. Observabilidade — estrutura base

  - [X] 3.1. Criar `app/observability/logger.py` com configuração do structlog em JSON (TimeStamper ISO 8601, add_log_level, merge_contextvars, JSONRenderer)
  - [X] 3.2. Criar `app/observability/tracer.py` com setup do OpenTelemetry SDK, TracerProvider e exportador OTLP configurável via env var
  - [X] 3.3. Criar `app/observability/metrics.py` com registry Prometheus: `agent_node_duration_seconds` (Histogram por nó) e `agent_errors_total` (Counter por nó e tipo de erro)
- [ ] 4. Segurança — autenticação e SafetyGuard

  - [-] 4.1. Criar `app/security/auth.py` com dependência FastAPI `verify_token` usando `HTTPBearer`, lendo `API_SECRET_TOKEN` exclusivamente de variável de ambiente

  - [ ] 4.2. Criar `app/security/safety_guard.py` com `SafetyGuard.inspect()` cobrindo as 4 categorias de padrão: `ignore_rules`, `os_commands`, `data_exfiltration`, `persona_injection`
- [ ] 5. Ferramentas do agente — FinancialAPI_Tool

  - [ ] 5.1. Criar `app/tools/financial_api.py` com `FinancialAPIRequest` (validação Pydantic: símbolo alfanumérico ≤10 chars, datas válidas, intervalo ≤5 anos)
  - [ ] 5.2. Implementar busca primária via yfinance com timeout de 10s e registro de erros no Observability_Layer
  - [ ] 5.3. Implementar fallback para Alpha Vantage API com registro de erros HTTP 4xx/5xx e mascaramento de credenciais nos logs
  - [ ] 5.4. Implementar cache em disco com `diskcache` (TTL 24h), funções `get_cached()` e `set_cached()` e fallback para retorno de erro estruturado quando cache vazio
- [ ] 6. Ferramentas do agente — RAG Engine

  - [ ] 6.1. Criar `app/tools/rag_engine.py` com inicialização do ChromaDB com `persist_directory` configurável via env var e embeddings `text-embedding-3-small` da OpenAI
  - [ ] 6.2. Implementar `RAGEngine.ingest()`: validação de formato (PDF/TXT/DOCX) e tamanho (≤50 MB), chunking com `RecursiveCharacterTextSplitter` (chunk_size=1000, overlap=200) e indexação
  - [ ] 6.3. Implementar `RAGEngine.retrieve()`: busca por similaridade com filtragem por threshold 0.75 retornando entre 1 e 5 chunks, com fallback silencioso quando abaixo do threshold
- [ ] 7. Ferramentas do agente — Tool Registry e Prompt Registry

  - [ ] 7.1. Criar `app/tools/tool_registry.py` com lista declarativa de ferramentas permitidas e método `is_allowed(tool_name)` para validação em runtime
  - [ ] 7.2. Criar `app/prompts/registry.py` com `PromptRegistry` que carrega arquivos YAML do diretório `versions/` e expõe `get(prompt_id, version)` lançando `ConfigurationError` se não encontrado
  - [ ] 7.3. Criar `app/prompts/versions/analise_v1.0.yaml` com prompt inicial (campos: id, version, created_at, conteudo_novo)
  - [ ] 7.4. Criar `app/prompts/versions/analise_v1.1.yaml` com prompt refinado incluindo os campos `conteudo_anterior` e `motivacao_mudanca` documentando o ciclo de refinamento
- [ ] 8. Checkpointer e JobStore

  - [ ] 8.1. Criar `app/agent/checkpointer.py` com setup do `SqliteSaver` apontando para `SQLITE_CHECKPOINT_PATH` do `.env`
  - [ ] 8.2. Criar `app/jobs/job_store.py` com `JobStore` (in-memory + persistência SQLite): métodos `create()`, `update()` e `get()` com estados `pending`, `running`, `completed`, `failed`
- [ ] 9. Nós do grafo LangGraph

  - [ ] 9.1. Criar `app/agent/nodes/ingestao.py`: nó que extrai campos do input, gera `job_id` único e inicializa `AgentState`
  - [ ] 9.2. Criar `app/agent/nodes/validacao.py`: nó que valida campos obrigatórios (empresa, símbolo, datas) e retorna estado com `status="failed"` em caso de erro
  - [ ] 9.3. Criar `app/agent/nodes/coleta.py`: nós `node_coleta_financial` e `node_coleta_rag` para execução paralela (fan-out), cada um com logging structlog e span OpenTelemetry
  - [ ] 9.4. Criar `app/agent/nodes/merge.py`: nó fan-in que aguarda conclusão de ambas as coletas e consolida `financial_data` e `rag_context` no estado
  - [ ] 9.5. Criar `app/agent/nodes/analise.py`: nó LLM que invoca o prompt do registry (versão configurável), incrementa `iteracoes`, respeita `MAX_ITERATIONS=3` e preenche `metricas`, `risco` e `recomendacoes`
  - [ ] 9.6. Criar `app/agent/nodes/anomaly.py`: nó LLM que detecta desvios nas métricas e preenche o campo `anomalias`, com logging e métricas Prometheus
  - [ ] 9.7. Criar `app/agent/nodes/alerta.py`: nó acionado condicionalmente quando `risco == "elevado"`, registra alerta no Observability_Layer e pode disparar notificação externa
  - [ ] 9.8. Criar `app/agent/nodes/relatorio.py`: nó que serializa o estado final em `Relatorio` validado por Pydantic e persiste resultado no JobStore
- [ ] 10. Grafo LangGraph — montagem e roteamento

  - [ ] 10.1. Criar `app/agent/graph.py` com função `build_graph()`: declarar todos os nós, edges sequenciais e fan-out (`validacao → coleta_financial + coleta_rag`)
  - [ ] 10.2. Implementar fan-in (`coleta_financial + coleta_rag → merge_dados`) e edges sequenciais restantes (`merge → analise → anomaly_detector`)
  - [ ] 10.3. Implementar `route_by_risk()` e `add_conditional_edges()` para roteamento condicional `anomaly_detector → alerta | gera_relatorio`
  - [ ] 10.4. Compilar grafo com `checkpointer` e validar estrutura com `graph.get_graph().draw_ascii()` ou equivalente
- [ ] 11. API FastAPI — routers e app principal

  - [ ] 11.1. Criar `app/routers/analise.py` com `POST /analise` (dispara background task, retorna job_id) e `GET /analise/{job_id}` (consulta JobStore, retorna 404 se não encontrado)
  - [ ] 11.2. Criar `app/routers/documentos.py` com `POST /documentos/ingesta` (valida arquivo, aciona RAGEngine.ingest(), retorna doc_id e chunks_indexed)
  - [ ] 11.3. Criar `app/routers/webhook.py` com `POST /webhook/analise` (aceita payload, valida, retorna job_id em ≤2s) e `GET /webhook/analise/{job_id}` (status e resultado nos estados terminais)
  - [ ] 11.4. Criar `app/routers/health.py` com `GET /health` (status de LangGraph, RAGEngine e Checkpointer) e `GET /metrics` (retorna Prometheus exposition format com Content-Type correto)
  - [ ] 11.5. Criar `app/main.py` com lifespan (inicialização do ChromaDB, checkpointer, grafo e JobStore), registro de todos os routers e middleware de autenticação Bearer Token
- [ ] 12. Exportação de relatório em PDF

  - [ ] 12.1. Implementar função `export_pdf(relatorio: Relatorio) -> bytes` usando `reportlab` no módulo `app/agent/nodes/relatorio.py` ou utilitário separado
  - [ ] 12.2. Adicionar endpoint de exportação PDF ao router de análise, retornando HTTP 500 com erro estruturado em caso de falha (sem PDF parcial)
- [ ] 13. Tratamento de falhas e resiliência

  - [ ] 13.1. Implementar retry com backoff exponencial (1s, 2s, 4s) na `FinancialAPI_Tool` para falhas de API (máx. 3 tentativas adicionais)
  - [ ] 13.2. Implementar timeout global de 120s no endpoint `POST /analise` retornando HTTP 504 com campos `error_code`, `elapsed_seconds` e `mensagem`
  - [ ] 13.3. Implementar tratamento de exceção não tratada em cada nó do grafo: registrar no Observability_Layer com nome do nó e mensagem, e encerrar com `status="failed"`
  - [ ] 13.4. Implementar tolerância a falha do Checkpointer: logar erro com nível `ERROR` e continuar execução dos nós restantes sem interromper o fluxo
- [ ] 14. Testes unitários

  - [ ] 14.1. Criar `tests/unit/test_safety_guard.py` cobrindo as 4 categorias de injeção (inputs maliciosos devem ser bloqueados, inputs válidos devem passar)
  - [ ] 14.2. Criar `tests/unit/test_financial_api.py` cobrindo: validação Pydantic (símbolo inválido, datas fora de range), lógica de cache (TTL hit/miss) e mocks para yfinance e Alpha Vantage
  - [ ] 14.3. Criar `tests/unit/test_rag_engine.py` cobrindo: rejeição de formato inválido, rejeição de arquivo >50 MB, filtragem por threshold de similaridade e fallback quando vazio
- [ ] 15. Testes de integração

  - [ ] 15.1. Criar `tests/integration/test_endpoints.py` com `httpx.AsyncClient` testando todos os 7 endpoints (autenticação, payloads válidos/inválidos, códigos HTTP esperados)
  - [ ] 15.2. Criar `tests/integration/test_graph_flow.py` testando o fluxo completo do grafo com mocks das ferramentas externas, incluindo rota de alerta (risco elevado) e rota normal
- [ ] 16. Testes E2E

  - [ ] 16.1. Criar `tests/e2e/test_full_flow.py` com cenário principal: requisição válida → execução do grafo → Relatório não vazio com HTTP 200
  - [ ] 16.2. Adicionar cenário de fallback ao `test_full_flow.py`: todas as tentativas de API falham → Relatório com `fonte_dados="cache"` ou `"indisponivel"` sem exceção não tratada
  - [ ] 16.3. Adicionar cenário de prompt injection ao E2E: input adversarial → HTTP 400 com `error_code` e `categoria_deteccao` sem acionar o grafo
- [ ] 17. CI/CD — GitHub Actions

  - [ ] 17.1. Criar `.github/workflows/ci.yml` com job único sequencial: checkout → setup Python 3.11 → install deps → lint (ruff + mypy) → unit tests → integration tests → E2E tests → build check
  - [ ] 17.2. Configurar abort em cascata no `ci.yml`: cada etapa só executa se a anterior passar (steps sequenciais sem `continue-on-error`)
  - [ ] 17.3. Criar `scripts/ai_log_analysis.py` que coleta logs das últimas 5 execuções via GitHub Actions API, envia ao LLM para detecção de anomalias (≥20% de aumento em falhas, degradação de latência) e publica relatório JSON como artefato
  - [ ] 17.4. Criar `.github/workflows/ai_log_analysis.yml` que executa `scripts/ai_log_analysis.py` após CI concluir (usando `workflow_run`) com fallback quando LLM indisponível (relatório sem seção de anomalias, sem falhar o pipeline)
- [ ] 18. Low-code com n8n

  - [ ] 18.1. Adicionar serviço `n8n` ao `docker-compose.yml` com porta 5678, autenticação básica via `N8N_BASIC_AUTH_*` env vars e volume persistente
  - [ ] 18.2. Criar e exportar workflow n8n em JSON (`docs/evidencias/n8n_workflow.json`) cobrindo: Cron/Webhook trigger → POST /webhook/analise → polling GET /webhook/analise/{job_id} com retry (até 3x) → notificação de conclusão
- [ ] 19. Documentação técnica

  - [ ] 19.1. Criar `README.md` completo com: visão geral, pré-requisitos, instalação, configuração do `.env`, execução local (`uvicorn` e `docker compose up`), execução dos testes e descrição dos endpoints
  - [ ] 19.2. Criar `docs/prompts/refinamento.md` documentando o ciclo de refinamento do prompt: problema identificado na v1.0, mudanças na v1.1 e métricas de melhoria observadas
  - [ ] 19.3. Criar `docs/qa/code_review_ia.md` com evidência de ao menos uma sessão de code review assistida por IA, incluindo os campos `arquivo`, `linha`, `categoria`, `severidade` e `descrição`
  - [ ] 19.4. Criar arquivos de evidência em `docs/evidencias/`: `observabilidade.md` (exemplo de log JSON + span correlacionados), `anomalia_detectada.md` (exemplo de execução com risco elevado e alerta) e `low_code_n8n.md` (capturas/descrição do fluxo n8n em execução)

## Notes

- A ordem das tarefas segue o critério: infraestrutura → modelos → ferramentas → grafo → API → segurança → observabilidade → testes → CI/CD → low-code → documentação
- Cada subtarefa está dimensionada para no máximo 1-2 horas de trabalho
- As tarefas 3 (Observabilidade) e 4 (Segurança) podem ser desenvolvidas em paralelo após a conclusão da tarefa 2
- As tarefas 5 (FinancialAPI_Tool), 6 (RAG Engine) e 7 (Registries) também podem ser desenvolvidas em paralelo após a tarefa 3
- O `job_id` é usado como `trace_id` unificado em logs, spans e métricas — manter essa convenção em toda implementação
- Credenciais nunca devem ser hardcoded; usar exclusivamente variáveis de ambiente definidas em `.env.example`
