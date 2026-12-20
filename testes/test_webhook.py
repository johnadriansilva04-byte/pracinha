"""Prova do webhook: FORMA casa, responde uma vez, assinatura barra."""
import hashlib
import hmac
import json
import sys
from pathlib import Path
from types import SimpleNamespace

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from novo import webhook  # noqa: E402


class FilaFake:
    def __init__(self):
        self.objetos = {}

    def _ler_objeto(self, objeto, arquivo):
        return list(self.objetos.get(objeto, []))

    def _gravar_objeto(self, objeto, arquivo, itens):
        self.objetos[objeto] = list(itens)

    def publicados(self):
        return [{
            "legenda": "Comenta a palavra FORMA que eu te mando o resto",
            "recibos": {"instagram": "18432717727153292"},
        }]


def test_forma_responde_uma_vez():
    cfg = SimpleNamespace(data_dir=Path("/tmp"), dry_run=True,
                          ig_id="999", ig_token="", graph_url="")
    fila = FilaFake()
    registro = SimpleNamespace(gravar=lambda *a: None)
    atendente = webhook.Atendente(cfg, fila, registro)
    body = {"entry": [{"changes": [{"field": "comments", "value": {
        "id": "18176168833488819", "text": "Forma",
        "from": {"username": "manoel", "id": "111"},
        "media": {"id": "18432717727153292"}}}]}]}
    assert atendente.atender(body) == ["18176168833488819"]
    assert atendente.atender(body) == []  # reenvio da Meta não duplica


def test_verificacao_e_assinatura():
    params = {"hub.mode": "subscribe", "hub.verify_token": "segredo",
              "hub.challenge": "12345"}
    assert webhook.verificar(params, "segredo") == "12345"
    assert webhook.verificar(params, "outro") is None
    corpo = json.dumps({"entry": []}).encode()
    assinatura = "sha256=" + hmac.new(
        b"appsecret", corpo, hashlib.sha256).hexdigest()
    assert webhook.assinatura_valida(corpo, assinatura, "appsecret")
    assert not webhook.assinatura_valida(corpo, assinatura, "errado")
    assert not webhook.assinatura_valida(corpo, "", "appsecret")


def test_palavra_errada_nao_responde():
    assert webhook.casou_cta("Forma", "palavra FORMA") == "FORMA"
    assert webhook.casou_cta("obrigado", "palavra FORMA") == ""
