"""Rota /ir/<oferta> de verdade: 302 com destino, 404 sem oferta.

O bug que este teste pega: `parcerias` usado na rota e não importado no
módulo — NameError no atendimento, conexão fechada sem resposta, e o
Cloudflare entregava 502 ao visitante.
"""
import contextlib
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


@contextlib.contextmanager
def _servidor(senha: str = ""):
    porta = _porta_livre()
    env = {k: v for k, v in os.environ.items()
           if not k.startswith(SEGREDOS)}
    env.update({"PORT": str(porta), "PYTHONPATH": RAIZ,
                "PAINEL_SENHA": senha, "PRODUCAO_AUTO": "0"})
    proc = subprocess.Popen(
        [sys.executable, "-m", "novo", "servidor"], cwd=RAIZ, env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    try:
        assert _esperar(porta), "servidor não subiu"
        yield porta
    finally:
        proc.terminate()
        try:
            proc.wait(timeout=20)
        except subprocess.TimeoutExpired:
            proc.kill()


def test_estado_exige_sessao_do_console():
    """/estado entregava a pauta inteira pra qualquer um na internet."""
    with _servidor("senha-do-teste") as porta:
        con = http.client.HTTPConnection("127.0.0.1", porta, timeout=15)
        con.request("GET", "/estado")
        resposta = con.getresponse()
        resposta.read()
        assert resposta.status == 403

        con.request("GET", "/auth/console?chave=senha-do-teste")
        resposta = con.getresponse()
        resposta.read()
        assert resposta.status == 302
        cookie = (resposta.getheader("Set-Cookie") or "").split(";")[0]
        assert cookie.startswith("isca=")

        con.request("GET", "/estado", headers={"Cookie": cookie})
        resposta = con.getresponse()
        corpo = resposta.read()
        assert resposta.status == 200
        assert b'"ok"' in corpo
        con.close()


def test_rota_de_afiliado_responde():
    with _servidor() as porta:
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
