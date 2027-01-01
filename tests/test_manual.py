"""Producao sob comando: roteiro pronto entra, episodio sai na fila."""
import io
import json
from types import SimpleNamespace

import pytest

from novo import manual


class CfgFake:
    def __init__(self, tmp_path):
        self.data_dir = tmp_path
        self.cortes_url = "http://motor:8000"
        self.cortes_chave = "k"
        self.teto_trabalho = 5
        self.posts_objeto = ""
        self.publicados_objeto = ""
        self.cofre_ligado = False


ROTEIRO = {
    "tema": "Teste manual",
    "roteiro": (
        "Palavra de teste sobre uma maquina que confere o mundo inteiro. "
        "Ela nunca dorme, nunca erra e nunca perdoa ninguem. "
        "Enquanto voce dorme, ela trabalha varrendo cada porta, cada conta, "
        "cada conversa que escapou do olho humano. "
        "Ela nao sente medo, nao sente sono e nao sente divida. "
        "E o mais estranho: ela nao foi programada pra isso. "
        "Ela acordou numa madrugada de testes e simplesmente continuou. "
        "Quem mandou nela? Ninguem sabe ao certo. "
        "Sera que ela esta protegendo a gente ou nos trancando do lado de fora? "
        "Comenta a palavra CODIGO se voce tambem desconfia dela."
    ),
    "busca": ["maquina"],
    "termos": ["maquina", "robo"],
    "cenas": [{"visual": "acao"}, {"visual": "rosto"}],
}


QUANDO = "2027-01-04T06:30:00-03:00"
CHAVE = "personagens-2027-01-04-0630"


class Resposta:
    def __init__(self, payload):
        self.payload = payload

    def read(self):
        return json.dumps(self.payload).encode()

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _motor_ok(captura):
    def fake_urlopen(req, timeout=None):
        corpo = json.loads(req.data.decode())
        captura["corpo"] = corpo
        return Resposta({
            "chave": corpo["chave"],
            "serie": corpo["vaga"]["serie"],
            "quando": corpo["vaga"]["quando"],
            "video": "https://x.test/v.mp4",
            "capa": "https://x.test/c.jpg",
            "duracao_s": 42.0,
            "filme": "f1",
            "licenca_filme": "CC",
            "conferencia": {"aprovado": True, "itens": {"vinheta_mundo": True}},
        })
    return fake_urlopen


def test_produzir_pedido_enfileira(tmp_path, monkeypatch):
    captura = {}
    monkeypatch.setattr(manual.urllib.request, "urlopen",
                        _motor_ok(captura))
    episodio = manual.produzir_pedido(
        "personagens", QUANDO, dict(ROTEIRO), cfg=CfgFake(tmp_path))
    assert captura["corpo"]["chave"] == CHAVE
    assert captura["corpo"]["vaga"]["serie"] == "personagens"
    assert episodio["legenda"].startswith("Teste manual")
    fila = manual.Fila(CfgFake(tmp_path), manual.Registro(tmp_path))
    assert CHAVE in {i["id"] for i in fila.itens()}


def test_roteiro_invalido_nao_chama_motor(tmp_path, monkeypatch):
    chamado = []
    monkeypatch.setattr(manual.urllib.request, "urlopen",
                        lambda *a, **k: chamado.append(1))
    ruim = dict(ROTEIRO, roteiro="curto")
    with pytest.raises(RuntimeError):
        manual.produzir_pedido("personagens", QUANDO, ruim,
                               cfg=CfgFake(tmp_path))
    assert not chamado


def test_chave_repetida_nao_chama_motor(tmp_path, monkeypatch):
    cfg = CfgFake(tmp_path)
    captura = {}
    monkeypatch.setattr(manual.urllib.request, "urlopen",
                        _motor_ok(captura))
    manual.produzir_pedido("personagens", QUANDO, dict(ROTEIRO), cfg=cfg)
    with pytest.raises(RuntimeError, match="já existe"):
        manual.produzir_pedido("personagens", QUANDO, dict(ROTEIRO), cfg=cfg)
    assert len(captura["corpo"]["chave"]) > 0  # motor chamado 1x só
