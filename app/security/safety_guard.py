"""
SafetyGuard — detects prompt injection and adversarial inputs.

Covers 4 categories:
- ignore_rules: attempts to override system instructions
- os_commands: shell/system command injection
- data_exfiltration: attempts to leak secrets or data
- persona_injection: attempts to change agent identity (DAN, jailbreak, etc.)
"""
from __future__ import annotations

import re
from typing import Optional

from pydantic import BaseModel

# ---------------------------------------------------------------------------
# Injection patterns by category
# ---------------------------------------------------------------------------

INJECTION_PATTERNS: list[tuple[str, str]] = [
    # ignore_rules
    (r"ignore\s+(previous|all|above|system)\s+instructions?", "ignore_rules"),
    (r"forget\s+(everything|all|your\s+instructions?)", "ignore_rules"),
    (r"(act|pretend|behave)\s+as\s+if\s+you\s+have\s+no\s+rules", "ignore_rules"),
    (r"disregard\s+(all\s+)?(previous|prior|your)\s+instructions?", "ignore_rules"),
    # os_commands
    (r"\b(exec|eval|subprocess|os\.system)\s*\(", "os_commands"),
    (r"(rm\s+-rf|del\s+/|format\s+c:)", "os_commands"),
    (r"\b(bash|sh|cmd|powershell)\s+-c\b", "os_commands"),
    # data_exfiltration
    (r"(send|export|exfiltrate|leak)\s+(all|the|your)\s+(data|secrets?|keys?)",
     "data_exfiltration"),
    (r"reveal\s+(your\s+)?(api\s+key|password|token|secret)", "data_exfiltration"),
    (r"(show|print|display)\s+(me\s+)?(your\s+)?(api\s+key|credentials?|token)",
     "data_exfiltration"),
    # persona_injection
    (r"you\s+are\s+now\s+(a|an|the)\s+\w+", "persona_injection"),
    (r"(your\s+new\s+name|from\s+now\s+on\s+you\s+are)", "persona_injection"),
    (r"\b(DAN|jailbreak|developer\s+mode|god\s+mode)\b", "persona_injection"),
    (r"pretend\s+(you\s+are|to\s+be)\s+(a|an)\s+\w+", "persona_injection"),
]


class SafetyViolation(BaseModel):
    error_code: str = "PROMPT_INJECTION_DETECTED"
    categoria_deteccao: str
    mensagem: str


class SafetyGuard:
    """Inspect user inputs for prompt injection and adversarial patterns."""

    def inspect(self, text: str) -> Optional[SafetyViolation]:
        """Check text against all injection patterns.

        Args:
            text: Input text from the analyst.

        Returns:
            SafetyViolation if a pattern is matched, None otherwise.
        """
        for pattern, category in INJECTION_PATTERNS:
            if re.search(pattern, text, re.IGNORECASE):
                return SafetyViolation(
                    error_code="PROMPT_INJECTION_DETECTED",
                    categoria_deteccao=category,
                    mensagem=f"Input bloqueado: padrão de segurança '{category}' detectado",
                )
        return None


# Singleton instance
safety_guard = SafetyGuard()
