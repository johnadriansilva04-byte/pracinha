"""Comando: python -m novo [servidor|estado|limpar]"""
import json
import sys
from datetime import datetime

from . import grade
from .cerebro import Cerebro
from .servidor import servir


def main():
    comando = sys.argv[1] if len(sys.argv) > 1 else "servidor"
    if comando == "estado":
        cerebro = Cerebro()
        print(json.dumps({
            "fila": cerebro.fila.prontos(),
            "proximas_vagas": grade.vagas(datetime.now(grade.FUSO))[:7],
        }, ensure_ascii=False, indent=1))
    elif comando == "limpar":
        from .limpeza import limpar

        args = sys.argv[2:]
        ate = next((a.split("=", 1)[1] for a in args if a.startswith("--ate=")),
                   None)
        tudo = "--tudo" in args
        publicados = tudo or "--publicados" in args
        fila = tudo or "--publicados" not in args or "--fila" in args
        print(json.dumps(limpar(ate=ate, fila=fila, publicados=publicados,
                                confirmar="--confirmar" in args),
                         ensure_ascii=False, indent=1))
    else:
        servir()


if __name__ == "__main__":
    main()
