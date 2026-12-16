#!/usr/bin/env bash
# Manda pro repositório do motor só o que o motor usa.
#
# O Render builda o motor a partir de johnadriansilva04-byte/pracinha-cortes, e o
# bot a partir de johnadriansilva04-byte/pracinha. Arquivo do bot (app.py, painel.py,
# assunto.py, contato.py...) não vai pro motor.
#
# Uso: deploy/motor.sh [--seco]
set -euo pipefail

RAIZ="$(cd "$(dirname "$0")/.." && pwd)"
REPO="johnadriansilva04-byte/pracinha-cortes"
SECO="${1:-}"

cd "$RAIZ"

# 1. Descobre o que o motor importa de verdade, carregando o worker.
MAPA=$(python3 - <<'PY'
import os
import sys

raiz = os.getcwd()
antes = set(sys.modules)
import worker_cortes  # noqa: F401

arquivos = set()
for nome in set(sys.modules) - antes:
    caminho = getattr(sys.modules.get(nome), "__file__", None) or ""
    if caminho.startswith(raiz):
        arquivos.add(os.path.relpath(caminho, raiz))
print("\n".join(sorted(arquivos)))
PY
)

if [ -z "$MAPA" ]; then
    echo "nada encontrado: o motor não carregou" >&2
    exit 1
fi

echo "arquivos do motor:"
echo "$MAPA" | sed 's/^/  /'

if [ "$SECO" = "--seco" ]; then
    echo "(modo seco: nada foi copiado nem empurrado)"
    exit 0
fi

TOKEN="$(git config --get remote.origin.url | sed -E 's#.*x-access-token:([^@]+)@.*#\1#')"
TEMP="$(mktemp -d)"
trap 'rm -rf "$TEMP"' EXIT

git clone -q "https://x-access-token:${TOKEN}@github.com/${REPO}.git" "$TEMP/motor"
cd "$TEMP/motor"

while IFS= read -r arquivo; do
    mkdir -p "$(dirname "$arquivo")"
    cp "$RAIZ/$arquivo" "$arquivo"
done <<< "$MAPA"

if git diff --quiet; then
    echo "motor já está igual: nada a subir"
    exit 0
fi

git add -A
git -c user.name=openhands -c user.email=openhands@all-hands.dev \
    commit -q -m "Motor: sincroniza só o que o motor usa"
git push -q origin HEAD:main
echo "motor atualizado: $(git rev-parse --short HEAD)"
