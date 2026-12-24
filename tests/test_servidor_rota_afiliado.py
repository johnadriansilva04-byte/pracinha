"""Rota /ir/<oferta> de verdade: 302 com destino, 404 sem oferta.

O bug que este teste pega: `parcerias` usado na rota e não importado no
módulo — NameError no atendimento, conexão fechada sem resposta, e o
Cloudflare entregava 502 ao visitante.
"""
import http.client
import os
import socket
import subprocess
import sys
import time

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SEGREDOS = ("SUPABASE", "IG_", "META", "TELEGRAM", "CORTES")


def _porta_livre() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _esperar(porta: int, limite: float = 40.0) -> bool:
    fim = time.time() + limite
    while time.time() < fim:
        try:
            with socket.create_connection(("127.0.0.1", porta), timeout=1):
                return True
        except OSError:
            time.sleep(0.2)
    return False


def test_rota_de_afiliado_responde():
    porta = _porta_livre()
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(SEGREDOS)}
    env.update({"PORT": str(porta), "PYTHONPATH": RAIZ,
                "PAINEL_SENHA": "", "PRODUCAO_AUTO": "0"})
    proc = subprocess.Popen(
        [sys.executable, "-m", "novo", "servidor"], cwd=RAIZ, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert _esperar(porta), "servidor não subiu"
        con = http.client.HTTPConnection("127.0.0.1", porta, timeout=15)
        con.request("GET", "/ir/vpn")
        resposta = con.getresponse()
        resposta.read()
        assert resposta.status == 302
        assert "surfshark" in (resposta.getheader("Location") or "")

        con.request("GET", "/ir/oferta-que-nao-existe")
        resposta = con.getresponse()
        resposta.read()
        assert resposta.status == 404
        con.close()
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()
