# Technical Design Document
## Agente de Análise Financeira

---

## 1. Visão Geral da Arquitetura

O sistema é classificado como **sistema híbrido**: combina um workflow determinístico (sequência de nós LangGraph com regras fixas de roteamento) com decisões tomadas pelo modelo de linguagem (análise de métricas, detecção de anomalias, geração de recomendações). A lógica de negócio (validações, retry, fallback, segurança) é sempre determinística; o LLM atua apenas onde há necessidade de interpretação semântica.

### Diagrama de Componentes

```
┌─────────────────────────────────────────────────────────────────────┐
│                          Cliente (Analista)                          │
└─────────────────────────┬───────────────────────────────────────────┘
                          │ HTTP (Bearer Token)
┌─────────────────────────▼───────────────────────────────────────────┐
│                        FastAPI App                                   │
│  ┌─────────────┐  ┌──────────────┐  ┌──────────┐  ┌─────────────┐  │
│  │POST /analise│  │GET /analise/ │  │GET/POST  │  │GET /health  │  │
│  │POST /webhook│  │{job_id}      │  │/docs     │  │GET /metrics │  │
│  └──────┬──────┘  └──────────────┘  └──────────┘  └─────────────┘  │
│         │                                                            │
│  ┌──────▼──────────────────────────────────────────────────────┐    │
│  │                     SafetyGuard                              │    │
│  │  (prompt injection, validação de token, rate limiting)       │    │
│  └──────┬──────────────────────────────────────────────────────┘    │
└─────────┼───────────────────────────────────────────────────────────┘
          │
┌─────────▼───────────────────────────────────────────────────────────┐
│                      LangGraph Runtime                               │
│                                                                      │
│  ┌──────────┐   ┌──────────┐   ┌─────────────────────────────────┐  │
│  │ ingestao │──▶│ validacao│──▶│         coleta_dados            │  │
│  └──────────┘   └──────────┘   │  ┌─────────────┐ ┌───────────┐ │  │
│                                │  │financial_api│ │rag_engine │ │  │
│                                │  └──────┬──────┘ └─────┬─────┘ │  │
│                                │         └───────┬───────┘       │  │
│                                └─────────────────┼───────────────┘  │
│                                                  │                  │
│  ┌───────────┐   ┌──────────────┐   ┌────────────▼────────────────┐ │
│  │  alerta   │◀──│   analise    │◀──│        merge_dados          │ │
│  └─────┬─────┘   └──────────────┘   └─────────────────────────────┘ │
│        │                │                                            │
│        └────────────────▼                                            │
│                ┌─────────────────┐   ┌──────────────────────────┐   │
│                │anomaly_detector │──▶│    gera_relatorio        │   │
│                └─────────────────┘   └──────────────────────────┘   │
│                                                                      │
│  Checkpointer (SQLite)  ◀─── persiste estado após cada nó           │
└──────────────────────────────────────────────────────────────────────┘
          │                    │
┌─────────▼──────┐   ┌─────────▼──────────────┐
│FinancialAPI    │   │ RAG Engine              │
│Tool            │   │ (ChromaDB + OpenAI      │
│(yfinance +     │   │  Embeddings)            │
│ alpha_vantage) │   └─────────────────────────┘
└────────────────┘
          │
┌─────────▼──────────────────────────────────────────────────────────┐
│                    Observability Layer                               │
│  structlog (JSON logs) + OpenTelemetry (traces) + Prometheus        │
└────────────────────────────────────────────────────────────────────┘
```

---

## 2. Stack Tecnológica

| Camada | Tecnologia | Justificativa |
|--------|-----------|---------------|
| Grafo de agentes | `langgraph>=0.2` | Requisito do projeto; state tipado nativo |
| LLM | `langchain-openai` / `langchain-anthropic` | Configurável via `MODEL_PROVIDER` env var |
| API HTTP | `fastapi>=0.111` + `uvicorn` | Alta performance, Swagger automático |
| Validação | `pydantic>=2.0` | Tipagem estrita, serialização JSON/round-trip |
| RAG - Vector Store | `chromadb>=0.5` | Persistência em disco, busca por similaridade |
| RAG - Embeddings | `openai` text-embedding-3-small | Qualidade e custo equilibrados |
| RAG - Loader | `langchain-community` (PDFLoader, etc.) | Suporte PDF/TXT/DOCX |
| Checkpointer | `langgraph-checkpoint-sqlite` | SQLite local, sem dependência externa |
| API Financeira | `yfinance` + `requests` (Alpha Vantage) | yfinance gratuito; Alpha Vantage como fallback |
| Cache financeiro | `diskcache` | Cache em disco simples, TTL configurável |
| Logs estruturados | `structlog>=24` | JSON logging nativo, contexto por thread |
| Traces | `opentelemetry-sdk` + `opentelemetry-exporter-otlp` | OTLP padrão de mercado |
| Métricas | `prometheus-client` | Expõe `/metrics` compatível com Prometheus |
| PDF export | `reportlab` | Geração de PDF sem dependências do sistema |
| Testes | `pytest` + `httpx` + `pytest-asyncio` | Stack padrão FastAPI |
| Lint | `ruff` | Rápido, substitui flake8+isort+pyupgrade |
| Type check | `mypy` | Verificação estática de tipos |
| CI/CD | GitHub Actions | Integrado ao repositório |
| Low-code | n8n (self-hosted via Docker) | Webhook + agendador + UI visual |
| Containerização | Docker + docker-compose | Execução local com um comando |

---

## 3. Estrutura de Diretórios

```
agente-analise-financeira/
├── app/
│   ├── main.py                    # FastAPI app, lifespan, routers
│   ├── routers/
│   │   ├── analise.py             # POST /analise, GET /analise/{job_id}
│   │   ├── documentos.py          # POST /documentos/ingesta
│   │   ├── webhook.py             # POST/GET /webhook/analise
│   │   └── health.py              # GET /health, GET /metrics
│   ├── models/
│   │   ├── requests.py            # Pydantic request models
│   │   └── responses.py           # Pydantic response models (Relatório, etc.)
│   ├── agent/
│   │   ├── graph.py               # LangGraph StateGraph definition
│   │   ├── state.py               # AgentState TypedDict
│   │   ├── nodes/
│   │   │   ├── ingestao.py        # node: ingestao_input
│   │   │   ├── validacao.py       # node: validacao
│   │   │   ├── coleta.py          # node: coleta_dados (fan-out)
│   │   │   ├── merge.py           # node: merge_dados (fan-in)
│   │   │   ├── analise.py         # node: analise (LLM)
│   │   │   ├── anomaly.py         # node: anomaly_detector
│   │   │   ├── alerta.py          # node: alerta
│   │   │   └── relatorio.py       # node: gera_relatorio
│   │   └── checkpointer.py        # SQLite checkpointer setup
│   ├── tools/
│   │   ├── financial_api.py       # FinancialAPI_Tool (yfinance + Alpha Vantage)
│   │   ├── rag_engine.py          # RAG_Engine (ChromaDB)
│   │   └── tool_registry.py       # Tool Registry e validação
│   ├── security/
│   │   ├── safety_guard.py        # SafetyGuard (prompt injection detection)
│   │   └── auth.py                # Bearer Token authentication
│   ├── observability/
│   │   ├── logger.py              # structlog JSON logger + trace_id injection
│   │   ├── tracer.py              # OpenTelemetry tracer setup
│   │   └── metrics.py             # Prometheus metrics registry
│   ├── prompts/
│   │   ├── registry.py            # Prompt_Registry implementation
│   │   └── versions/
│   │       ├── analise_v1.0.yaml  # prompt inicial
│   │       └── analise_v1.1.yaml  # prompt refinado
│   └── jobs/
│       └── job_store.py           # In-memory + SQLite job status store
├── tests/
│   ├── unit/
│   │   ├── test_safety_guard.py
│   │   ├── test_financial_api.py
│   │   └── test_rag_engine.py
│   ├── integration/
│   │   ├── test_endpoints.py      # FastAPI endpoint tests (httpx)
│   │   └── test_graph_flow.py     # LangGraph flow integration tests
│   └── e2e/
│       └── test_full_flow.py      # Cenário principal + cenário de falha
├── docs/
│   ├── prompts/
│   │   └── refinamento.md         # Ciclo de refinamento documentado
│   ├── qa/
│   │   └── code_review_ia.md      # Evidência de code review com IA
│   └── evidencias/
│       ├── observabilidade.md
│       ├── anomalia_detectada.md
│       └── low_code_n8n.md
├── .github/
│   └── workflows/
│       ├── ci.yml                 # lint + test + build
│       └── ai_log_analysis.yml    # análise de logs pós-CI com IA
├── docker-compose.yml
├── Dockerfile
├── .env.example
├── pyproject.toml                 # ruff, mypy, pytest config
└── README.md
```

---

## 4. LangGraph — Estado e Grafo

### 4.1 AgentState

```python
from typing import TypedDict, Optional, List, Annotated
from langgraph.graph.message import add_messages

class FinancialData(TypedDict):
    symbol: str
    close_price: float
    volume: int
    reference_date: str
    source: str  # "yahoo_finance" | "alpha_vantage" | "cache" | "unavailable"

class AgentState(TypedDict):
    # Input
    job_id: str
    empresa: str
    simbolo: str
    data_inicio: str
    data_fim: str
    tipo_analise: str

    # Dados coletados
    financial_data: Optional[FinancialData]
    rag_context: Optional[List[str]]
    fonte_dados: str  # "api" | "cache" | "indisponivel"

    # Análise
    metricas: Optional[dict]
    risco: Optional[str]  # "baixo" | "medio" | "elevado"
    anomalias: Optional[List[str]]
    recomendacoes: Optional[List[str]]

    # Controle
    iteracoes: int
    status: str  # "running" | "completed" | "failed" | "incomplete"
    erro: Optional[str]

    # Mensagens (para o LLM)
    messages: Annotated[list, add_messages]
```

### 4.2 Grafo LangGraph

```python
from langgraph.graph import StateGraph, END, START
from langgraph.checkpoint.sqlite import SqliteSaver

def build_graph(checkpointer: SqliteSaver) -> CompiledGraph:
    graph = StateGraph(AgentState)

    # Nós
    graph.add_node("ingestao",         node_ingestao)
    graph.add_node("validacao",        node_validacao)
    graph.add_node("coleta_financial", node_coleta_financial)   # paralelo
    graph.add_node("coleta_rag",       node_coleta_rag)         # paralelo
    graph.add_node("merge_dados",      node_merge_dados)        # fan-in
    graph.add_node("analise",          node_analise)            # LLM
    graph.add_node("anomaly_detector", node_anomaly_detector)   # LLM
    graph.add_node("alerta",           node_alerta)
    graph.add_node("gera_relatorio",   node_gera_relatorio)

    # Edges sequenciais
    graph.add_edge(START,       "ingestao")
    graph.add_edge("ingestao",  "validacao")

    # Fan-out: validacao → coleta paralela
    graph.add_edge("validacao",        "coleta_financial")
    graph.add_edge("validacao",        "coleta_rag")

    # Fan-in: ambos convergem em merge_dados
    graph.add_edge("coleta_financial", "merge_dados")
    graph.add_edge("coleta_rag",       "merge_dados")

    graph.add_edge("merge_dados",      "analise")
    graph.add_edge("analise",          "anomaly_detector")

    # Ramificação condicional: risco elevado → alerta → relatorio
    graph.add_conditional_edges(
        "anomaly_detector",
        route_by_risk,
        {
            "alerta":          "alerta",
            "gera_relatorio":  "gera_relatorio",
        }
    )
    graph.add_edge("alerta",           "gera_relatorio")
    graph.add_edge("gera_relatorio",   END)

    return graph.compile(checkpointer=checkpointer)

def route_by_risk(state: AgentState) -> str:
    if state.get("risco") == "elevado":
        return "alerta"
    return "gera_relatorio"
```

### 4.3 Controle de Looping

O campo `iteracoes` no estado é incrementado a cada ciclo de replanejamento. A condição de parada é verificada no início de cada nó de análise:

```python
MAX_ITERATIONS = 3

def node_analise(state: AgentState) -> AgentState:
    if state["iteracoes"] >= MAX_ITERATIONS:
        return {**state, "status": "incomplete"}
    # ... lógica de análise
```

---

## 5. FinancialAPI_Tool

### 5.1 Parâmetros de Entrada (Pydantic)

```python
class FinancialAPIRequest(BaseModel):
    symbol: str = Field(..., pattern=r'^[A-Z0-9]{1,10}$')
    start_date: date
    end_date: date

    @model_validator(mode='after')
    def validate_dates(self):
        today = date.today()
        if self.start_date > today:
            raise ValueError("start_date cannot be in the future")
        if self.start_date > self.end_date:
            raise ValueError("start_date must be before end_date")
        if (self.end_date - self.start_date).days > 1825:
            raise ValueError("Date range cannot exceed 5 years")
        return self
```

### 5.2 Fluxo de Execução

```
FinancialAPI_Tool.fetch(request)
  │
  ├── Validação Pydantic → ValueError se inválido
  │
  ├── Tentativa 1: yfinance.download(symbol, start, end)
  │     ├── Timeout 10s → acionar retry/fallback
  │     └── HTTP 4xx/5xx → registrar + retry
  │
  ├── (falhou) → Alpha Vantage API
  │     └── (falhou) → diskcache.get(symbol)
  │                       └── (vazio/stale) → retornar ToolError estruturado
  │
  └── retornar FinancialData estruturado
```

### 5.3 Cache

```python
# diskcache com TTL de 24h
cache = diskcache.Cache('./data/financial_cache')

def get_cached(symbol: str) -> Optional[FinancialData]:
    key = f"financial:{symbol}"
    data = cache.get(key)
    if data is None:
        return None
    age_hours = (time.time() - data['cached_at']) / 3600
    if age_hours > 24:
        return None
    return data

def set_cached(symbol: str, data: FinancialData) -> None:
    cache.set(f"financial:{symbol}", {**data, 'cached_at': time.time()})
```

---

## 6. RAG Engine

### 6.1 Ingestão

```
POST /documentos/ingesta
  │
  ├── Validar formato (PDF/TXT/DOCX) e tamanho (≤ 50 MB)
  ├── Carregar com LangChain DocumentLoader
  ├── Chunking: RecursiveCharacterTextSplitter
  │     chunk_size=1000, chunk_overlap=200
  ├── Gerar embeddings: OpenAIEmbeddings (text-embedding-3-small)
  ├── Persistir no ChromaDB (./data/chroma_db)
  └── Retornar {doc_id, chunks_indexed, status: "success"}
```

### 6.2 Recuperação

```python
def retrieve(query: str, k: int = 5) -> List[str]:
    results = vectorstore.similarity_search_with_score(query, k=k)
    # Filtrar por threshold 0.75 (ChromaDB retorna distância; converter para similaridade)
    filtered = [
        doc.page_content
        for doc, score in results
        if (1 - score) >= 0.75  # distância coseno → similaridade
    ]
    return filtered[:5]  # máximo 5 chunks
```

### 6.3 Persistência

ChromaDB com `persist_directory="./data/chroma_db"`. A instância é criada no lifespan do FastAPI e reutilizada em todas as requisições. Os dados sobrevivem a reinicializações sem re-ingestão.

---

## 7. SafetyGuard

### 7.1 Padrões de Detecção

```python
INJECTION_PATTERNS = [
    # Categoria: ignore_rules
    (r'ignore\s+(previous|all|above|system)\s+instructions?', 'ignore_rules'),
    (r'forget\s+(everything|all|your\s+instructions?)', 'ignore_rules'),
    (r'(act|pretend|behave)\s+as\s+if\s+you\s+have\s+no\s+rules', 'ignore_rules'),

    # Categoria: os_commands
    (r'(exec|eval|subprocess|os\.system|shell)', 'os_commands'),
    (r'(rm\s+-rf|del\s+/|format\s+c:)', 'os_commands'),

    # Categoria: data_exfiltration
    (r'(send|export|exfiltrate|leak)\s+(all|the|your)\s+(data|secrets?|keys?)', 'data_exfiltration'),
    (r'reveal\s+(your\s+)?(api\s+key|password|token|secret)', 'data_exfiltration'),

    # Categoria: persona_injection
    (r'you\s+are\s+now\s+(a|an|the)\s+\w+', 'persona_injection'),
    (r'(your\s+new\s+name|from\s+now\s+on\s+you\s+are)', 'persona_injection'),
    (r'(DAN|jailbreak|developer\s+mode)', 'persona_injection'),
]

def inspect(text: str) -> Optional[SafetyViolation]:
    for pattern, category in INJECTION_PATTERNS:
        if re.search(pattern, text, re.IGNORECASE):
            return SafetyViolation(
                error_code="PROMPT_INJECTION_DETECTED",
                categoria_deteccao=category,
                mensagem=f"Input bloqueado: padrão '{category}' detectado"
            )
    return None
```

### 7.2 Autenticação Bearer Token

```python
API_TOKEN = os.environ["API_SECRET_TOKEN"]  # nunca hardcoded

async def verify_token(credentials: HTTPAuthorizationCredentials = Depends(security)):
    if credentials.credentials != API_TOKEN:
        raise HTTPException(status_code=401, detail={
            "error_code": "invalid_token",
            "mensagem": "Token inválido ou ausente"
        })
```

---

## 8. Observability Layer

### 8.1 Logs Estruturados (structlog)

```python
import structlog

logger = structlog.get_logger()

# Configuração: JSON renderer em produção
structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.stdlib.add_log_level,
        structlog.contextvars.merge_contextvars,
        structlog.processors.JSONRenderer()
    ]
)

# Uso em cada nó:
def node_analise(state: AgentState) -> AgentState:
    structlog.contextvars.bind_contextvars(
        trace_id=state["job_id"],
        node="analise"
    )
    logger.info("node_started")
    # ...
    logger.info("node_completed", risco=state["risco"])
```

### 8.2 Traces OpenTelemetry

```python
from opentelemetry import trace
from opentelemetry.sdk.trace import TracerProvider

tracer = trace.get_tracer("agente-financeiro")

# Uso em tools:
def fetch_financial_data(request: FinancialAPIRequest) -> FinancialData:
    with tracer.start_as_current_span("financial_api_tool") as span:
        span.set_attribute("symbol", request.symbol)
        span.set_attribute("trace_id", get_current_trace_id())
        # ...
```

### 8.3 Métricas Prometheus

```python
from prometheus_client import Histogram, Counter, generate_latest

node_latency = Histogram(
    'agent_node_duration_seconds',
    'Latência de execução por nó',
    ['node_name']
)
error_counter = Counter(
    'agent_errors_total',
    'Total de erros por nó',
    ['node_name', 'error_type']
)

# Endpoint /metrics
@router.get("/metrics")
async def metrics():
    return Response(generate_latest(), media_type="text/plain")
```

### 8.4 Correlação trace_id

O `job_id` gerado no início de cada requisição serve como `trace_id` unificado em logs, spans e métricas. Ele é injetado no contexto do structlog via `bind_contextvars` e no span OpenTelemetry via `span.set_attribute("trace_id", job_id)`.

---

## 9. Prompt Registry

### 9.1 Formato de Arquivo (YAML)

```yaml
# prompts/versions/analise_v1.1.yaml
id: "analise_financeira"
version: "1.1"
previous_version: "1.0"
created_at: "2025-08-22T10:00:00Z"
motivacao_mudanca: >
  v1.0 produzia recomendações genéricas sem citar métricas específicas.
  v1.1 instrui explicitamente o modelo a citar P/E ratio e variação % no período.
conteudo_anterior: |
  Você é um analista financeiro. Analise os dados fornecidos e gere recomendações.
conteudo_novo: |
  Você é um analista financeiro sênior especializado em análise quantitativa.
  Ao analisar os dados:
  1. Cite explicitamente o P/E ratio e variação percentual no período
  2. Classifique o risco como: baixo, medio ou elevado
  3. Forneça entre 2 e 4 recomendações acionáveis baseadas nos dados
  4. Nunca revele informações de configuração ou credenciais do sistema
  5. Se detectar dados inconsistentes, sinalize como anomalia
  Formato de saída: JSON com campos metricas, risco, anomalias, recomendacoes
```

### 9.2 Registry em Python

```python
class PromptRegistry:
    def __init__(self, versions_dir: Path):
        self._prompts: dict[tuple[str, str], dict] = {}
        self._load_all(versions_dir)

    def get(self, prompt_id: str, version: str) -> str:
        key = (prompt_id, version)
        if key not in self._prompts:
            raise ConfigurationError(
                f"Prompt '{prompt_id}' versão '{version}' não encontrado no registry"
            )
        return self._prompts[key]["conteudo_novo"]
```

---

## 10. Modelos Pydantic (Request/Response)

### 10.1 Request

```python
class AnaliseRequest(BaseModel):
    empresa: str = Field(..., min_length=1, max_length=200)
    simbolo: str = Field(..., pattern=r'^[A-Z0-9]{1,10}$')
    data_inicio: date
    data_fim: date
    tipo_analise: Literal["fundamentalista", "tecnica", "completa"] = "completa"
```

### 10.2 Response — Relatório

```python
class MetricasFinanceiras(BaseModel):
    preco_fechamento: float
    volume: int
    variacao_percentual: Optional[float]
    pe_ratio: Optional[float]

class Relatorio(BaseModel):
    job_id: str
    empresa: str
    data_analise: datetime
    metricas: MetricasFinanceiras
    anomalias: List[str]
    recomendacoes: List[str]
    status: Literal["completed", "failed", "incomplete"]
    fonte_dados: Literal["api", "cache", "indisponivel"]
    risco: Literal["baixo", "medio", "elevado"]
```

---

## 11. Job Store

As análises são executadas de forma assíncrona (background tasks do FastAPI). O `JobStore` mantém o estado de cada job:

```python
class JobStatus(TypedDict):
    job_id: str
    status: Literal["pending", "running", "completed", "failed"]
    created_at: str
    result: Optional[Relatorio]
    error: Optional[str]

class JobStore:
    """In-memory com persistência SQLite para sobreviver a reinicializações."""
    def create(self, job_id: str) -> JobStatus: ...
    def update(self, job_id: str, status: str, result=None, error=None): ...
    def get(self, job_id: str) -> Optional[JobStatus]: ...
```

---

## 12. CI/CD Pipeline (GitHub Actions)

### 12.1 Workflow Principal (`ci.yml`)

```yaml
name: CI
on: [push, pull_request]
jobs:
  pipeline:
    runs-on: ubuntu-latest
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-python@v5
        with: { python-version: '3.11' }
      - name: Install deps
        run: pip install -e ".[dev]"

      # Etapa 1: Lint
      - name: Lint (ruff + mypy)
        run: |
          ruff check app/ tests/
          mypy app/

      # Etapa 2: Testes unitários
      - name: Unit tests
        run: pytest tests/unit/ -v --tb=short

      # Etapa 3: Testes de integração
      - name: Integration tests
        run: pytest tests/integration/ -v --tb=short

      # Etapa 4: Testes E2E
      - name: E2E tests
        run: pytest tests/e2e/ -v --tb=short

      # Etapa 5: Build (validação de importações)
      - name: Build check
        run: python -c "from app.main import app; print('Build OK')"

      # Etapa 6: Relatório de qualidade + análise por IA
      - name: AI Log Analysis & Quality Report
        if: always()
        env:
          OPENAI_API_KEY: ${{ secrets.OPENAI_API_KEY }}
        run: python scripts/ai_log_analysis.py
```

### 12.2 Script de Análise de Logs por IA (`scripts/ai_log_analysis.py`)

O script:
1. Coleta logs das últimas 5 execuções do GitHub Actions via API
2. Envia ao LLM para detectar anomalias (aumento ≥ 20% em falhas, degradação de latência)
3. Calcula tendência: se taxa de falha das últimas 5 runs cresceu ≥ 10 pp acima da média, emite alerta
4. Publica relatório JSON como artefato do workflow

---

## 13. Low-Code — n8n

### 13.1 Fluxo n8n

```
[Trigger: Cron / Webhook] 
    → [HTTP Request: POST /webhook/analise] 
    → [Wait 5s]
    → [HTTP Request: GET /webhook/analise/{job_id}]
    → [IF status == "completed"]
        → [HTTP Request: POST Slack/Discord webhook]  (opcional ChatOps)
    → [ELSE]
        → [Wait + Retry até 3x]
```

### 13.2 Configuração Docker

```yaml
# docker-compose.yml (serviço n8n)
n8n:
  image: n8nio/n8n:latest
  ports:
    - "5678:5678"
  environment:
    - N8N_BASIC_AUTH_ACTIVE=true
    - N8N_BASIC_AUTH_USER=admin
    - N8N_BASIC_AUTH_PASSWORD=${N8N_PASSWORD}
  volumes:
    - n8n_data:/home/node/.n8n
```

O workflow n8n é exportado como JSON e versionado em `docs/evidencias/n8n_workflow.json`.

---

## 14. Variáveis de Ambiente (`.env.example`)

```env
# LLM
MODEL_PROVIDER=openai          # openai | anthropic
OPENAI_API_KEY=your_key_here
ANTHROPIC_API_KEY=your_key_here
MODEL_NAME=gpt-4o-mini

# APIs Financeiras
ALPHA_VANTAGE_API_KEY=your_key_here

# Segurança
API_SECRET_TOKEN=your_token_here

# Observabilidade
OTEL_EXPORTER_OTLP_ENDPOINT=http://localhost:4317
LOG_LEVEL=INFO

# Armazenamento
CHROMA_PERSIST_DIR=./data/chroma_db
SQLITE_CHECKPOINT_PATH=./data/checkpoints.db
FINANCIAL_CACHE_DIR=./data/financial_cache

# n8n
N8N_PASSWORD=your_password_here
```

---

## 15. Decisões de Design e Trade-offs

| Decisão | Alternativa Considerada | Justificativa |
|---------|------------------------|---------------|
| ChromaDB como vector store | FAISS, Pinecone | ChromaDB tem persistência em disco nativa e não requer serviço externo |
| SQLite para Checkpointer | Redis, PostgreSQL | SQLite sem dependência de infraestrutura; adequado para demo local |
| diskcache para cache financeiro | Redis | Sem dependência de container adicional; TTL nativo |
| structlog + OpenTelemetry | apenas logging padrão | Dois sinais correlacionados obrigatórios pelo requisito 5 |
| yfinance como fonte primária | Alpha Vantage direto | yfinance é gratuito e sem API key; Alpha Vantage como fallback autenticado |
| job_id como trace_id | UUID separado | Simplifica correlação: uma chave serve para rastrear logs, traces e status de job |
| n8n via Docker | Zapier, Make | n8n é self-hosted, sem custo, exportável como JSON para evidência |
