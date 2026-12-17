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
"""Fecha a dependência do motor pelo código, inclusive import feito dentro de função."""
import ast
import os

raiz = os.getcwd()
locais = {f[:-3] for f in os.listdir(raiz) if f.endswith(".py")}
vistos, fila = set(), ["worker_cortes.py"]
while fila:
    arquivo = fila.pop()
    if arquivo in vistos:
        continue
    vistos.add(arquivo)
    with open(arquivo, encoding="utf-8") as fonte:
        arvore = ast.parse(fonte.read())
    for no in ast.walk(arvore):
        nomes = []
        if isinstance(no, ast.Import):
            nomes = [a.name.split(".")[0] for a in no.names]
        elif isinstance(no, ast.ImportFrom) and no.module and no.level == 0:
            nomes = [no.module.split(".")[0]]
        for nome in nomes:
            if nome in locais:
                fila.append(nome + ".py")

print("\n".join(sorted(vistos | {"requirements.txt"})))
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

# A credencial fica no cofre do git (~/.git-credentials), nunca na URL do remote.
# O helper da máquina pode estar na frente da lista e servir um token vencido: aqui
# a lista é zerada e só o cofre responde.
CRED=(-c credential.https://github.com.helper= -c credential.https://github.com.helper=store)
TEMP="$(mktemp -d)"
trap 'rm -rf "$TEMP"' EXIT

git "${CRED[@]}" clone -q "https://github.com/${REPO}.git" "$TEMP/motor"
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
