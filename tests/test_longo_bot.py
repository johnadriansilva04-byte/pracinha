"""Estoque de roteiros longos: validação e idempotência."""
import novo.longo as nl


class _Cfg:
    posts_bucket = "docs"
    longo_hora = "19:30"
    longo_ativo = True
    cortes_url = "http://motor:8000"
    cortes_chave = ""


class _Reg:
    def gravar(self, *a, **k):
        pass


def _roteiro():
    return {
        "titulo": "A batalha que mudou o mundo",
        "cenas": [
            {"fala": "Era uma vez " * 60, "busca": ["guerra"]},
            {"fala": "No campo " * 60, "busca": ["batalha"]},
            {"fala": "E o fim " * 60, "busca": ["vitoria"]},
        ],
    }


def test_adicionar_valido(monkeypatch):
    gravado = {}
    monkeypatch.setattr(nl.cofre, "ler", lambda *a, **k: [])
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: gravado.update(d=d) or True)
    mgr = nl.Longo(_Cfg(), _Reg())
    item, novo = mgr.adicionar(_roteiro())
    assert novo and item["status"] == "pronto"
    assert len(item["roteiro"]["cenas"]) == 3


def test_adicionar_sem_fala_recusa():
    mgr = nl.Longo(_Cfg(), _Reg())
    roteiro = _roteiro()
    roteiro["cenas"][1]["fala"] = ""
    try:
        mgr.adicionar(roteiro)
        raise AssertionError("devia recusar cena sem fala")
    except ValueError:
        pass


def test_adicionar_idempotente(monkeypatch):
    itens = []
    monkeypatch.setattr(nl.cofre, "ler", lambda *a, **k: list(itens))
    monkeypatch.setattr(nl.cofre, "gravar",
                        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    mgr = nl.Longo(_Cfg(), _Reg())
    _, novo1 = mgr.adicionar(_roteiro(), "historia-1")
    _, novo2 = mgr.adicionar(_roteiro(), "historia-1")
    assert novo1 and not novo2
