#!/usr/bin/env bash
# Atualiza TUDO com um comando só: bot (este repo) + motor (pracinha-cortes).
# O agente local só precisa deste repo; o motor é buscado/atualizado aqui.
# Uso (dentro da pasta pracinha):  ./atualizar.sh
set -euo pipefail
RAIZ="$(cd "$(dirname "$0")" && pwd)"
MOTOR="$(dirname "$RAIZ")/pracinha-cortes"

echo "== Bot (pracinha) =="
git -C "$RAIZ" pull --ff-only

if [ -d "$MOTOR/.git" ]; then
  echo "== Motor (pracinha-cortes): atualizando =="
  git -C "$MOTOR" pull --ff-only
else
  echo "== Motor (pracinha-cortes): clonando ao lado =="
  git clone https://github.com/johnadriansilva04-byte/pracinha-cortes.git "$MOTOR"
fi

[ -f "$MOTOR/.env" ] || echo "AVISO: falta $MOTOR/.env (mesma CORTES_CHAVE do bot)"
[ -f "$RAIZ/.env" ] || echo "AVISO: falta $RAIZ/.env"

echo "== Subindo bot + motor + vigia (auto deploy) =="
# Build primeiro (com cache), troca depois. Tunel so com TUNNEL_TOKEN no .env.
PERFIL=""
if [ -f "$RAIZ/.env" ] && grep -q "^TUNNEL_TOKEN=.\+" "$RAIZ/.env"; then
  PERFIL="--profile tunel"
  echo "TUNNEL_TOKEN achado no .env: tunel entra junto"
fi
EXTRA=""
[ -f "$RAIZ/docker-compose.override.yml" ] && EXTRA="-f $RAIZ/docker-compose.override.yml"
docker compose -f "$RAIZ/docker-compose.local.yml" $EXTRA $PERFIL build
docker compose -f "$RAIZ/docker-compose.local.yml" $EXTRA $PERFIL up -d --no-build

echo "== Conferindo saude =="
sleep 5
curl -fsS http://localhost:8000/healthz >/dev/null && echo "bot   OK  http://localhost:8000/painel" || echo "bot ainda nao respondeu em :8000/healthz"
curl -fsS http://localhost:8001/saude >/dev/null && echo "motor OK  http://localhost:8001/saude" || echo "motor ainda nao respondeu em :8001/saude"
