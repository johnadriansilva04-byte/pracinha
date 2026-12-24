# -*- coding: utf-8 -*-
"""Roda o lote de roteiros: docker cp + python -m novo produzir, um por vez.
Log em resultado.log. Continua no erro — motor ocupado/falha nao para o lote.
"""
import json
import subprocess
import sys
import time
from pathlib import Path

RAIZ = Path(__file__).parent
BOT = "pracinha-bot-1"
LOG = RAIZ / "resultado.log"
TMP = RAIZ / "tmp"
TMP.mkdir(exist_ok=True)


def log(msg):
    linha = f"{time.strftime('%H:%M:%S')} {msg}"
    print(linha, flush=True)
    with LOG.open("a", encoding="utf-8") as f:
        f.write(linha + "\n")


def chave_para(serie, quando):
    # "personagens-2026-12-26-0900" -> serie + ISO
    data = quando[:10]
    hhmm = quando[11:15]
    return serie, f"{data}T{hhmm[:2]}:{hhmm[2:]}:00-03:00"


def rodar_item(chave, roteiro):
    serie = chave.split("-")[0]
    resto = chave[len(serie) + 1:]
    partes = resto.split("-")
    data = "-".join(partes[:3])
    hhmm = partes[3]
    quando = f"{data}T{hhmm[:2]}:{hhmm[2:]}:00-03:00"
    payload = dict(roteiro)
    payload["serie"] = serie
    arq = TMP / f"{chave}.json"
    arq.write_text(json.dumps(payload, ensure_ascii=False), encoding="utf-8")
    subprocess.run(["docker", "cp", str(arq), f"{BOT}:/tmp/r-{chave}.json"],
                   check=True, capture_output=True)
    cmd = ["docker", "exec", BOT, "python", "-m", "novo", "produzir",
           f"--serie={serie}", f"--quando={quando}",
           f"--roteiro=/tmp/r-{chave}.json"]
    log(f"INICIO {chave}")
    r = subprocess.run(cmd, capture_output=True, text=True, timeout=2400)
    saida = (r.stdout or "") + (r.stderr or "")
    if r.returncode == 0:
        log(f"PRONTO {chave} {saida.strip()[:200]}")
    else:
        log(f"FALHOU {chave} rc={r.returncode} {saida.strip()[-300:]}")
    return r.returncode == 0


def main():
    dados = json.load(open(RAIZ / "parte1.json", encoding="utf-8"))
    ok = falhas = 0
    for chave, roteiro in dados.items():
        if rodar_item(chave, roteiro):
            ok += 1
        else:
            falhas += 1
    log(f"FIM lote: {ok} prontos, {falhas} falhas")


if __name__ == "__main__":
    main()
