"""Servidor do bot novo: /healthz de pé e o loop da emissora.

A cada volta: publica o que venceu e, faltando vaga, produz um.
Erro alto no registro e no log, com espera antes de tentar de novo —
nunca silêncio, nunca loop quente comendo a máquina.
"""
import json
import threading
import time
import traceback
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import grade
from .cerebro import Cerebro
from .config import Config
from .publicador import Publicador

ESTADO = {"ok": True, "ultima_volta": "", "ultimo_erro": "", "fila": 0}


def _loop(cerebro, publicador):
    espera = 30
    while True:
        try:
            publicador.publicar_devidos()
            cerebro.acordar(quantidade=1)
            ESTADO.update(ok=True, ultimo_erro="",
                          ultima_volta=datetime.now(grade.FUSO).isoformat(),
                          fila=len(cerebro.fila.prontos()))
            espera = 60
        except Exception as exc:
            ESTADO.update(ok=False, ultimo_erro=str(exc)[:300],
                          ultima_volta=datetime.now(grade.FUSO).isoformat())
            print(f"[novo] ERRO_ALTO: {exc}", flush=True)
            traceback.print_exc()
            espera = min(espera * 2, 900)
        time.sleep(espera)


def servir():
    cfg = Config()
    cerebro = Cerebro(cfg)
    publicador = Publicador(cfg, cerebro.fila, cerebro.registro)
    threading.Thread(target=_loop, args=(cerebro, publicador),
                     daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def do_GET(self):
            if self.path.startswith("/healthz"):
                corpo = {"ok": True, "novo": True, **ESTADO}
            elif self.path.startswith("/estado"):
                corpo = {"ok": True, **ESTADO,
                         "fila": cerebro.fila.prontos(),
                         "proximas_vagas": grade.vagas(
                             datetime.now(grade.FUSO))[:7]}
            else:
                corpo = {"ok": True, "novo": True,
                         "servico": "pracinha-novo bot"}
            dados = json.dumps(corpo, ensure_ascii=False).encode("utf-8")
            self.send_response(200)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

    print(f"[novo] bot de pé na porta {cfg.port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", cfg.port), Handler).serve_forever()
