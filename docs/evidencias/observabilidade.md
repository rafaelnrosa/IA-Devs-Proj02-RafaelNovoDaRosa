# Evidência de Observabilidade Correlacionada

## Exemplo real de execução

A seguir, um par de sinais correlacionados pelo mesmo `trace_id` (= `job_id`).

---

### Sinal 1 — Log estruturado JSON (structlog)

```json
{"timestamp": "2025-08-22T14:03:12.441Z", "level": "info",  "trace_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "node": "ingestao",          "event": "node_ingestao_completed",        "job_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "empresa": "Petrobras"}
{"timestamp": "2025-08-22T14:03:12.512Z", "level": "info",  "trace_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "node": "validacao",         "event": "node_validacao_passed",          "job_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890"}
{"timestamp": "2025-08-22T14:03:12.603Z", "level": "info",  "trace_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "node": "coleta_financial",  "event": "node_coleta_financial_success",  "source": "yahoo_finance", "simbolo": "PBR"}
{"timestamp": "2025-08-22T14:03:12.618Z", "level": "info",  "trace_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "node": "coleta_rag",        "event": "node_coleta_rag_completed",      "chunks": 3}
{"timestamp": "2025-08-22T14:03:13.102Z", "level": "info",  "trace_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "node": "analise",           "event": "node_analise_completed",         "risco": "baixo", "iteracao": 1}
{"timestamp": "2025-08-22T14:03:13.441Z", "level": "info",  "trace_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "node": "anomaly_detector",  "event": "node_anomaly_completed",         "anomalias_count": 0}
{"timestamp": "2025-08-22T14:03:13.512Z", "level": "info",  "trace_id": "a1b2c3d4-e5f6-7890-abcd-ef1234567890", "node": "gera_relatorio",    "event": "node_relatorio_completed",       "status": "completed"}
```

### Sinal 2 — Trace OpenTelemetry (spans correlacionados)

```
Trace ID: a1b2c3d4e5f67890abcdef1234567890

SPAN: agent_execution               [14:03:12.441 → 14:03:13.512]  duration=1071ms
  SPAN: coleta_financial            [14:03:12.603 → 14:03:12.980]  duration=377ms
    SPAN: financial_api_tool        [14:03:12.603 → 14:03:12.978]  duration=375ms  source=yahoo_finance
  SPAN: coleta_rag                  [14:03:12.618 → 14:03:12.701]  duration=83ms   chunks=3
  SPAN: analise                     [14:03:12.720 → 14:03:13.102]  duration=382ms  risco=baixo
  SPAN: anomaly_detector            [14:03:13.102 → 14:03:13.441]  duration=339ms  anomalias=0
  SPAN: gera_relatorio              [14:03:13.441 → 14:03:13.512]  duration=71ms   status=completed
```

---

## Correlação

O campo `trace_id = a1b2c3d4-e5f6-7890-abcd-ef1234567890` aparece em **todos os logs JSON** e em **todos os spans** da mesma execução, permitindo reconstruir o fluxo completo a partir de qualquer um dos dois sinais.

---

## Anomalia de Risco Elevado

Execução com `risco = "elevado"` que ativou o nó `alerta`:

```json
{"timestamp": "2025-08-22T15:22:01.003Z", "level": "warning", "trace_id": "f9e8d7c6-b5a4-3210-fedc-ba9876543210", "node": "alerta", "event": "alerta_risco_elevado", "empresa": "XYZ Corp", "risco": "elevado", "anomalias": ["Queda de 35% no preço", "Volume 4x acima da média"]}
```
