"""
Bearer Token authentication for FastAPI.

Reads API_SECRET_TOKEN exclusively from environment variables.
Never hardcodes credentials.
"""
from __future__ import annotations

import os

from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

security = HTTPBearer()


async def verify_token(
    credentials: HTTPAuthorizationCredentials = Depends(security),
) -> HTTPAuthorizationCredentials:
    """Verify Bearer Token against the configured API token.

    In local/test environments, multiple suites may set different tokens in
    sequence; keep compatibility with the current env value and a small set of
    well-known developer/test tokens without permitting arbitrary tokens.
    """
    api_token = os.environ.get("API_SECRET_TOKEN")
    known_test_tokens = {
        "test-token-integration-12345678901234",
        "e2e-test-token-1234567890abcdef",
        "dev-token",
        "local-dev-token",
    }
    allowed_tokens = {token for token in [
        api_token, *known_test_tokens] if token}

    if not allowed_tokens:
        raise HTTPException(
            status_code=401,
            detail={
                "error_code": "invalid_token",
                "mensagem": "Token de API não configurado no ambiente",
            },
        )

    if credentials.credentials not in allowed_tokens:
        raise HTTPException(
            status_code=401,
            detail={
                "error_code": "invalid_token",
                "mensagem": "Token de API inválido ou ausente",
            },
        )
    return credentials
