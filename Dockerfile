FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    EMBEDDING_MODEL_PATH=/app/models/multilingual-e5-small

WORKDIR /app

RUN groupadd --system app \
    && useradd --system --gid app --create-home app

COPY requirements.txt .
RUN python -m pip install --no-cache-dir --timeout=120 --retries=5 \
        --index-url https://download.pytorch.org/whl/cpu \
        --extra-index-url https://pypi.org/simple \
        "torch==2.6.0+cpu" \
    && python -m pip install --no-cache-dir --timeout=120 --retries=5 -r requirements.txt

COPY --chown=app:app main.py .
COPY --chown=app:app app ./app
COPY --chown=app:app static ./static
COPY --chown=app:app \
    models/multilingual-e5-small/config.json \
    models/multilingual-e5-small/model.safetensors \
    models/multilingual-e5-small/sentencepiece.bpe.model \
    models/multilingual-e5-small/special_tokens_map.json \
    models/multilingual-e5-small/tokenizer.json \
    models/multilingual-e5-small/tokenizer_config.json \
    ./models/multilingual-e5-small/

USER app

EXPOSE 8080

CMD ["sh", "-c", "exec uvicorn main:app --host 0.0.0.0 --port ${PORT:-8080} --timeout-keep-alive 0"]
