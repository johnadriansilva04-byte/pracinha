"""Roteiros programados: automática só a partir do assistente;
acabaram os roteiros, a máquina pausa e não inventa."""
import novo.programados as np


class _Cfg:
    posts_bucket = "docs"


class _Reg:
    def gravar(self, *a, **k):
        pass


def _roteiro():
    texto = ("A cidade acordou filmada em preto e branco e ninguém "
             "imaginava o tamanho que ela teria depois. " * 6
             + "Qual rua dessa época tu reconheceria hoje? "
               "Comenta a palavra CIDADE que eu te mando o resto.")
    return {"tema": "Cidade antiga filmada", "roteiro": texto,
            "busca": ["old city film"], "termos": ["city", "street"],
            "cenas": [{"visual": "paisagem"}]}


def _mgr(monkeypatch, produzir=None):
    itens = []
    monkeypatch.setattr(np.cofre, "ler", lambda *a, **k: list(itens))
    monkeypatch.setattr(
        np.cofre, "gravar",
        lambda c, o, d: itens.clear() or itens.extend(d) or True)
    return np.Programados(_Cfg(), _Reg(),
                          produzir=produzir or (lambda *a, **k: {})), itens


def test_sem_roteiro_programado_maquina_pausa(monkeypatch):
    mgr, _ = _mgr(monkeypatch)
    assert mgr.tick() == []
    assert mgr.ultimo_estado["pausado"] is True
    assert mgr.resumo()["pausado"] is True


def test_produz_do_programado_e_depois_pausa(monkeypatch):
    feitos = []
    mgr, itens = _mgr(
        monkeypatch,
        produzir=lambda serie, quando, roteiro, cfg=None:
        feitos.append((serie, quando)) or {"chave": "x"})
    mgr.adicionar("brasil", "2026-12-26T09:00:00-03:00", _roteiro())
    assert mgr.resumo()["pausado"] is False
    assert len(mgr.tick()) == 1
    assert feitos == [("brasil", "2026-12-26T09:00:00-03:00")]
    assert itens[0]["status"] == "produzido"
    # Acabou o programado: pausa, não inventa outro.
    assert mgr.tick() == []
    assert mgr.ultimo_estado["pausado"] is True


def test_mesma_chave_substitui_antes_de_produzir(monkeypatch):
    mgr, itens = _mgr(monkeypatch)
    mgr.adicionar("brasil", "2026-12-26T09:00:00-03:00", _roteiro())
    outro = _roteiro()
    outro["tema"] = "Tema trocado"
    item, novo = mgr.adicionar("brasil", "2026-12-26T09:00:00-03:00",
                               outro)
    assert not novo and len(itens) == 1
    assert item["roteiro"]["tema"] == "Tema trocado"


def test_motor_ocupado_409_pausa_sem_queimar_tentativa(monkeypatch):
    def ocupado(*a, **k):
        raise RuntimeError("motor recusou: HTTP 409 motor ocupado")
    mgr, itens = _mgr(monkeypatch, produzir=ocupado)
    mgr.adicionar("brasil", "2026-12-25T18:00:00-03:00", _roteiro())
    for _ in range(7):
        assert mgr.tick() == []
    assert itens[0]["status"] == "pronto"
    assert int(itens[0].get("tentativas") or 0) == 0
    assert mgr.ultimo_estado["pausado"] is True
