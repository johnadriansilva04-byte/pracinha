"""Prepara o que o INPI pede: um arquivo de código-fonte e o resumo hash dele.

O registro de programa de computador não deposita o código: deposita o hash.
Este script junta o código em um arquivo só, calcula o SHA-512 e anota a prova
(data, commit e hash) em registro/hashes.tsv.

Uso:
    python3 registro/preparar_registro.py
"""

import hashlib
import json
import re
import subprocess
import sys
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

RAIZ = Path(__file__).resolve().parent.parent
PASTA = RAIZ / "registro"
FUSO = ZoneInfo("America/Sao_Paulo")


def _fontes() -> list[Path]:
    return sorted(c for c in RAIZ.glob("*.py") if not c.name.startswith("_"))


def _versao() -> str:
    try:
        texto = (RAIZ / "app.py").read_text(encoding="utf-8")
        achado = re.search(r'VERSION\s*=\s*["\']([^"\']+)', texto)
        if achado:
            return achado.group(1)
    except Exception:
        pass
    return datetime.now(FUSO).strftime("%Y%m%d")


def _commit() -> str:
    try:
        saida = subprocess.run(
            ["git", "rev-parse", "--short", "HEAD"], cwd=RAIZ, capture_output=True, text=True, timeout=20
        )
        return saida.stdout.strip() or "sem-commit"
    except Exception:
        return "sem-commit"


def montar() -> Path:
    """Junta todo o código em um arquivo de texto, com o nome de cada módulo na frente."""
    PASTA.mkdir(exist_ok=True)
    destino = PASTA / f"fonte_{_versao()}.txt"
    partes = [
        "PROGRAMA DE COMPUTADOR: PRACINHA",
        "Titular: John Adrian da Silva do Rosário",
        f"Versão: {_versao()}",
        f"Commit: {_commit()}",
        f"Data: {datetime.now(FUSO).isoformat(timespec='seconds')}",
        "",
    ]
    for caminho in _fontes():
        partes.append(f"{'=' * 70}\nARQUIVO: {caminho.name}\n{'=' * 70}")
        partes.append(caminho.read_text(encoding="utf-8"))
    destino.write_text("\n".join(partes), encoding="utf-8")
    return destino


def resumo_hash(caminho: Path) -> dict:
    dados = caminho.read_bytes()
    return {
        "arquivo": caminho.name,
        "bytes": len(dados),
        "sha512": hashlib.sha512(dados).hexdigest(),
        "sha256": hashlib.sha256(dados).hexdigest(),
    }


def anotar(info: dict) -> None:
    trilha = PASTA / "hashes.tsv"
    nova = not trilha.exists()
    with trilha.open("a", encoding="utf-8") as arquivo:
        if nova:
            arquivo.write("quando\tversao\tcommit\tbytes\tsha512\n")
        arquivo.write(
            f"{datetime.now(FUSO).isoformat(timespec='seconds')}\t{_versao()}\t{_commit()}\t"
            f"{info['bytes']}\t{info['sha512']}\n"
        )


def main() -> int:
    caminho = montar()
    info = resumo_hash(caminho)
    anotar(info)
    print(json.dumps(info, indent=2, ensure_ascii=False))
    print(f"\nfonte: {caminho}")
    print("próximo passo: pagar a GRU no INPI e colar o sha512 no formulário do e-Software")
    return 0


if __name__ == "__main__":
    sys.exit(main())
