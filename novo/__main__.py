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
        from . import limpeza

        args = sys.argv[2:]
        ate = next((a.split("=", 1)[1] for a in args if a.startswith("--ate=")),
                   None)
        confirmar = "--confirmar" in args
        tudo = "--tudo" in args
        saida = {}
        if tudo or "--videos" in args:
            saida["videos"] = limpeza.videos(ate=ate, confirmar=confirmar)
        if tudo or "--publicados" in args or "--videos" not in args:
            publicados = tudo or "--publicados" in args
            fila = tudo or "--publicados" not in args or "--fila" in args
            saida["fila"] = limpeza.limpar(ate=ate, fila=fila,
                                           publicados=publicados,
                                           confirmar=confirmar)
        print(json.dumps(saida, ensure_ascii=False, indent=1))
    else:
        servir()


if __name__ == "__main__":
    main()
