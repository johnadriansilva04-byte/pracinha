# syntax=docker/dockerfile:1
FROM python:3.12-slim

ENV PYTHONUNBUFFERED=1
WORKDIR /app

# Dependencias ANTES do codigo: mudanca so de codigo reutiliza esta camada.
# Cache mount do pip: mesmo se a camada invalidar, wheel nao baixa de novo
# (pip install completo a cada deploy derrubava a maquina do dono).
RUN apt-get update && apt-get install -y --no-install-recommends ffmpeg     && rm -rf /var/lib/apt/lists/*
COPY requirements.txt .
RUN --mount=type=cache,target=/root/.cache/pip pip install -r requirements.txt

COPY . .
RUN mkdir -p /data
ENV DATA_DIR=/data

CMD ["python", "-m", "novo", "servidor"]
