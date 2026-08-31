"""
AI Log Analysis Script — analyzes CI pipeline logs to detect anomalies
and estimate regression risk using an LLM.

Runs after CI completion (triggered by ai_log_analysis.yml).
Publishes quality_report.json as a GitHub Actions artifact.
"""
from __future__ import annotations

import json
import os
import sys
from datetime import datetime, timezone
from pathlib import Path

import requests


def get_recent_runs(repo: str, token: str, limit: int = 5) -> list[dict]:
    """Fetch the last N workflow runs from GitHub Actions API."""
    url = f"https://api.github.com/repos/{repo}/actions/runs"
    headers = {"Authorization": f"Bearer {token}",
               "Accept": "application/vnd.github+json"}
    params = {"per_page": limit, "status": "completed"}
    try:
        resp = requests.get(url, headers=headers, params=params, timeout=15)
        resp.raise_for_status()
        return resp.json().get("workflow_runs", [])
    except Exception as exc:
        print(f"[WARN] Failed to fetch runs: {exc}")
        return []


def compute_failure_trend(runs: list[dict]) -> dict:
    """Compute failure rate trend over recent runs."""
    if not runs:
        return {"failure_rate": 0.0, "trend": "unknown", "alert": False}

    failures = sum(1 for r in runs if r.get("conclusion") == "failure")
    rate = failures / len(runs)

    # Simple trend: compare last 2 vs previous 3
    recent_failures = sum(
        1 for r in runs[:2] if r.get("conclusion") == "failure")
    older_failures = sum(
        1 for r in runs[2:] if r.get("conclusion") == "failure")
    recent_rate = recent_failures / 2 if len(runs) >= 2 else 0
    older_rate = older_failures / max(len(runs) - 2, 1)

    alert = (recent_rate - older_rate) >= 0.1  # >= 10 pp increase

    return {
        "failure_rate": round(rate, 3),
        "recent_rate": round(recent_rate, 3),
        "older_rate": round(older_rate, 3),
        "trend": "increasing" if recent_rate > older_rate else "stable",
        "alert": alert,
        "runs_analyzed": len(runs),
    }


def analyze_with_ai(runs_summary: str, api_key: str) -> dict:
    """Send logs to LLM for anomaly detection."""
    try:
        import openai
        client = openai.OpenAI(api_key=api_key)
        prompt = (
            "You are a DevOps AI assistant analyzing CI/CD pipeline logs.\n"
            "Analyze the following pipeline execution summary and identify:\n"
            "1. Any anomalies (sudden failure increase >= 20%, performance degradation)\n"
            "2. Risk estimate (low/medium/high)\n"
            "3. Recommended actions\n\n"
            f"Pipeline summary:\n{runs_summary}\n\n"
            "Return ONLY valid JSON: {\"anomalias\": [...], \"risco\": \"low|medium|high\", "
            "\"recomendacoes\": [...], \"resumo\": \"...\"}"
        )
        response = client.chat.completions.create(
            model="gpt-4o-mini",
            messages=[{"role": "user", "content": prompt}],
            temperature=0,
        )
        content = response.choices[0].message.content or "{}"
        return json.loads(content)
    except Exception as exc:
        print(f"[WARN] AI analysis unavailable: {exc}")
        return {}


def main() -> None:
    repo = os.environ.get("GITHUB_REPOSITORY", "")
    token = os.environ.get("GH_TOKEN", "")
    openai_key = os.environ.get("OPENAI_API_KEY", "")

    runs = get_recent_runs(repo, token, limit=5)
    trend = compute_failure_trend(runs)

    runs_summary = json.dumps(
        [{"id": r["id"], "conclusion": r.get(
            "conclusion"), "created_at": r.get("created_at")} for r in runs],
        indent=2,
    )

    ai_analysis: dict = {}
    if openai_key:
        ai_analysis = analyze_with_ai(runs_summary, openai_key)
    else:
        print("[WARN] OPENAI_API_KEY not set — skipping AI analysis")

    report = {
        "generated_at": datetime.now(timezone.utc).isoformat(),
        "tests_executed": 0,  # populated from junit XML in real impl
        "success_rate": 1.0 - trend["failure_rate"],
        "failure_trend": trend,
        "anomalias_detectadas": ai_analysis.get("anomalias", []),
        "estimativa_risco": ai_analysis.get("risco", "unknown"),
        "recomendacoes": ai_analysis.get("recomendacoes", []),
        "ai_analysis_available": bool(ai_analysis),
    }

    Path("reports").mkdir(exist_ok=True)
    report_path = Path("reports/quality_report.json")
    report_path.write_text(json.dumps(report, indent=2, ensure_ascii=False))
    print(f"[INFO] Quality report saved to {report_path}")

    if trend["alert"]:
        print(f"[ALERT] Failure rate increase detected: {trend}")
        sys.exit(1)


if __name__ == "__main__":
    main()
