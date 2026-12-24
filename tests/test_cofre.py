"""Cofre: um cliente só (conexão reaproveitada) e erro que não passa calado."""
import cofre


class Resposta:
    status_code = 200

    def json(self):
        return {"ok": True}


class ClienteFalso:
    def __init__(self):
        self.chamadas = []

    def get(self, url, **kw):
        self.chamadas.append(("get", url))
        return Resposta()

    def post(self, url, **kw):
        self.chamadas.append(("post", url))
        return Resposta()


def test_cliente_e_o_mesmo_entre_leituras():
    assert cofre._cliente() is cofre._cliente()


def test_ler_usa_o_cliente_compartilhado(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.invalid")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    falso = ClienteFalso()
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)

    assert cofre.ler("docs", "fila.json") == {"ok": True}
    assert falso.chamadas and falso.chamadas[0][0] == "get"


def test_gravar_usa_o_cliente_compartilhado(monkeypatch):
    monkeypatch.setenv("SUPABASE_URL", "https://exemplo.invalid")
    monkeypatch.setenv("SUPABASE_KEY", "chave")
    falso = ClienteFalso()
    monkeypatch.setattr(cofre, "_cliente", lambda: falso)

    assert cofre.gravar("docs", "fila.json", []) is True
    assert falso.chamadas and falso.chamadas[0][0] == "post"


def test_sem_nuvem_nao_abre_cliente(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)

    def explodir():
        raise AssertionError("não devia abrir cliente sem nuvem")

    monkeypatch.setattr(cofre, "_cliente", explodir)

    assert cofre.ler("docs", "fila.json") == {}
    assert cofre.gravar("docs", "fila.json", {}) is False
