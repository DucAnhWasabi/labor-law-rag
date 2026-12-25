FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    HF_HOME=/hf-cache \
    DISABLE_SAFETENSORS_CONVERSION=true

WORKDIR /app

# CPU-only torch first, so the `embeddings` extra does not pull the CUDA build.
RUN pip install --index-url https://download.pytorch.org/whl/cpu "torch>=2.4"

COPY pyproject.toml ./
COPY app ./app
# `test` (pytest, ruff), not `dev`: Streamlit (review UI) is dev-only, not in the image.
RUN pip install ".[test,embeddings,lexical]"

COPY . .

EXPOSE 8000
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
