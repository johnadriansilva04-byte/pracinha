"""Comando: python -m novo [servidor|estado]"""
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
    else:
        servir()


if __name__ == "__main__":
    main()
