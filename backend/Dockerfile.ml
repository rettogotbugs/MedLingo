FROM python:3.11-slim

WORKDIR /app

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    MEDLINGO_ALLOW_MODEL_DOWNLOAD=false \
    DISABLE_SAFETENSORS_CONVERSION=1

ARG INSTALL_WHISPER=false

COPY requirements.txt requirements-nllb.txt requirements-ml.txt ./

# Install base FastAPI stack + CPU-only PyTorch + NLLB-200 transformers runtime
# (Avoids ~2.5 GB CUDA PyTorch bloat on x86_64; keeps faster-whisper optional)
RUN pip install --no-cache-dir -r requirements.txt && \
    pip install --no-cache-dir --index-url https://download.pytorch.org/whl/cpu "torch>=2.4.0" && \
    pip install --no-cache-dir -r requirements-nllb.txt && \
    if [ "$INSTALL_WHISPER" = "true" ]; then \
      apt-get update && apt-get install -y --no-install-recommends ffmpeg && \
      rm -rf /var/lib/apt/lists/* && \
      pip install --no-cache-dir "faster-whisper>=1.1.0"; \
    fi

COPY app ./app
COPY scripts ./scripts
COPY tests ./tests
COPY pytest.ini .

RUN mkdir -p /app/data/audio /root/.cache/huggingface

EXPOSE 8000

CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000"]
