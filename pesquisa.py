"""Guarda as respostas do raio-x e calcula o termômetro do cidadão."""

import hashlib
import json
import os
import time
from datetime import datetime, timezone
from pathlib import Path

import seguranca

DATA_DIR = Path(os.environ.get("DATA_DIR", str(Path(__file__).parent)))
REGISTRO = DATA_DIR / "pesquisa.jsonl"
VALIDADE_PENDENTE = 1800

pendente: dict[str, tuple[dict, float]] = {}


def _pessoa(sender: str) -> str:
    """Guarda só um código da pessoa: nem nome, nem ID da conta."""
    return hashlib.sha256(sender.encode()).hexdigest()[:12]


def registrar(plataforma: str, sender: str, pergunta: dict, respondeu_sim: bool) -> dict:
    entrada = {
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "plataforma": plataforma,
        "pessoa": _pessoa(sender),
        "pergunta": pergunta["id"],
        "resposta": "sim" if respondeu_sim else "nao",
        "risco": seguranca.risco(pergunta, respondeu_sim),
    }
    REGISTRO.parent.mkdir(parents=True, exist_ok=True)
    with REGISTRO.open("a", encoding="utf-8") as arquivo:
        arquivo.write(json.dumps(entrada, ensure_ascii=False) + "\n")
    return entrada


def guardar_pendente(sender: str, pergunta: dict) -> None:
    pendente[sender] = (pergunta, time.time())


def pendente_valido(sender: str) -> dict | None:
    guardada = pendente.get(sender)
    if not guardada:
        return None
    pergunta, quando = guardada
    if time.time() - quando > VALIDADE_PENDENTE:
        pendente.pop(sender, None)
        return None
    return pergunta


def limpar_pendente(sender: str) -> None:
    pendente.pop(sender, None)


def ler(caminho: Path | None = None) -> list[dict]:
    caminho = caminho or REGISTRO
    if not caminho.exists():
        return []
    linhas = []
    for linha in caminho.read_text(encoding="utf-8").splitlines():
        try:
            linhas.append(json.loads(linha))
        except json.JSONDecodeError:
            continue
    return linhas


def resumo(registros: list[dict] | None = None) -> list[dict]:
    registros = ler() if registros is None else registros
    linhas = []
    for pergunta in seguranca.PERGUNTAS:
        do_grupo = [r for r in registros if r.get("pergunta") == pergunta["id"]]
        total = len(do_grupo)
        riscos = sum(1 for r in do_grupo if r.get("risco"))
        linhas.append(
            {
                "id": pergunta["id"],
                "pergunta": pergunta["pergunta"],
                "respostas": total,
                "riscos": riscos,
                "percentual": round(100 * riscos / total) if total else 0,
            }
        )
    return linhas


def termometro(registros: list[dict] | None = None) -> dict:
    registros = ler() if registros is None else registros
    total = len(registros)
    riscos = sum(1 for r in registros if r.get("risco"))
    percentual = round(100 * riscos / total) if total else 0
    if total == 0:
        estado = "sem dados"
    elif percentual <= 25:
        estado = "cuidadoso"
    elif percentual <= 50:
        estado = "exposto"
    else:
        estado = "vazando"
    return {"respostas": total, "riscos": riscos, "percentual": percentual, "estado": estado}
