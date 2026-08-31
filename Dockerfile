# =============================================================================
# Agente de Análise Financeira — Dockerfile
# =============================================================================
# Base: Python 3.11 slim para imagem enxuta sem pacotes de desenvolvimento
FROM python:3.11-slim

# Metadados da imagem
LABEL maintainer="agente-analise-financeira"
LABEL description="Agente de Análise Financeira baseado em LangGraph + FastAPI"

# Variáveis de ambiente para comportamento determinístico do Python
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PYTHONFAULTHANDLER=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

# Diretório de trabalho dentro do container
WORKDIR /app

# -----------------------------------------------------------------------------
# Instalar dependências do sistema necessárias para compilação de pacotes
# (reportlab, chromadb, etc.)
# -----------------------------------------------------------------------------
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        build-essential \
        gcc \
        libffi-dev \
        libssl-dev \
    && rm -rf /var/lib/apt/lists/*

# -----------------------------------------------------------------------------
# Copiar manifesto de dependências PRIMEIRO para aproveitar o cache de layers.
# A instalação só será re-executada se pyproject.toml mudar.
# -----------------------------------------------------------------------------
COPY pyproject.toml ./

# Instalar dependências do projeto (modo editável)
RUN pip install -e .

# -----------------------------------------------------------------------------
# Copiar o código-fonte da aplicação
# -----------------------------------------------------------------------------
COPY app/ ./app/

# -----------------------------------------------------------------------------
# Criar diretórios de dados com permissões adequadas
# Os dados persistidos em runtime ficam neste volume
# -----------------------------------------------------------------------------
RUN mkdir -p \
    data/chroma_db \
    data/financial_cache \
    data/checkpoints

# -----------------------------------------------------------------------------
# Segurança: criar e usar usuário não-root
# -----------------------------------------------------------------------------
RUN groupadd --gid 1001 appgroup \
    && useradd --uid 1001 --gid appgroup --shell /bin/bash --create-home appuser \
    && chown -R appuser:appgroup /app

USER appuser

# Porta exposta pela aplicação FastAPI
EXPOSE 8000

# -----------------------------------------------------------------------------
# Entrypoint: uvicorn com bind em todas as interfaces na porta 8000
# -----------------------------------------------------------------------------
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
