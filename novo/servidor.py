"""Servidor do bot novo: /healthz de pé e o loop da emissora.

A cada volta: publica o que venceu e, faltando vaga, produz um.
Erro alto no registro e no log, com espera antes de tentar de novo —
nunca silêncio, nunca loop quente comendo a máquina.

/webhook é a rota da Meta (comentários e mensagens): sem ela o robô
não responde comentário nenhum, como aconteceu em 20/12/2026 com a
palavra FORMA do Manoel. Verificação GET e POST assinado aqui;
atendimento em segundo plano pra Meta não reenviar o evento.
"""
import json
import os
import threading
import time
import traceback
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import grade, webhook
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
    atendente = webhook.Atendente(cfg, cerebro.fila, cerebro.registro)
    threading.Thread(target=_loop, args=(cerebro, publicador),
                     daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _responder(self, status, dados, tipo="application/json"):
            if isinstance(dados, (dict, list)):
                dados = json.dumps(dados, ensure_ascii=False).encode()
            elif isinstance(dados, str):
                dados = dados.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.end_headers()
            self.wfile.write(dados)

        def do_GET(self):
            caminho, _, query = self.path.partition("?")
            if caminho.rstrip("/") == "/webhook":
                params = {k: v[0] for k, v in
                          urllib.parse.parse_qs(query).items()}
                challenge = webhook.verificar(params, (os.environ.get("META_VERIFY_TOKEN") or "").strip())
                if challenge is None:
                    self._responder(403, "verify token mismatch",
                                    "text/plain")
                else:
                    self._responder(200, challenge, "text/plain")
                return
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
            self._responder(200, corpo)

        def do_POST(self):
            caminho = self.path.partition("?")[0].rstrip("/")
            if caminho != "/webhook":
                self._responder(404, {"ok": False, "erro": "rota"})
                return
            tamanho = int(self.headers.get("Content-Length") or 0)
            corpo = self.rfile.read(tamanho) if tamanho else b"{}"
            if not (os.environ.get("APP_SECRET") or "").strip():
                print("[webhook] ERRO_ALTO: APP_SECRET ausente",
                      flush=True)
                self._responder(503, {"ok": False,
                                      "erro": "APP_SECRET ausente"})
                return
            if not webhook.assinatura_valida(
                    corpo, self.headers.get("X-Hub-Signature-256", ""),
                    (os.environ.get("APP_SECRET") or "").strip()):
                self._responder(403, {"ok": False,
                                      "erro": "assinatura invalida"})
                return
            try:
                body = json.loads(corpo or b"{}")
            except Exception:
                self._responder(400, {"ok": False, "erro": "json"})
                return
            # 200 rápido: a Meta reenvia (e duplicaria) se demorar.
            threading.Thread(target=self._atender, args=(body,),
                             daemon=True).start()
            self._responder(200, {"status": "ok"})

        def _atender(self, body):
            try:
                atendente.atender(body)
            except Exception as exc:
                print(f"[webhook] ERRO_ALTO ao atender: {exc}",
                      flush=True)
                traceback.print_exc()

    print(f"[novo] bot de pé na porta {cfg.port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", cfg.port), Handler).serve_forever()
