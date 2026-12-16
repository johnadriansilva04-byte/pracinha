import pytest

import lotes


@pytest.fixture(autouse=True)
def sem_banco(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


def test_lote_nasce_montando_e_fecha_com_os_cortes(monkeypatch):
    guardado = []
    monkeypatch.setattr(lotes, "_ler", lambda: list(guardado))

    def gravar(itens):
        guardado.clear()
        guardado.extend(itens)

    monkeypatch.setattr(lotes, "_gravar", gravar)
    lote = lotes.abrir("guerra", "https://youtu.be/x", 10, "mostro a blusa")
    assert lote["estado"] == "montando"
    fechado = lotes.fechar(lote["id"], [{"video": "a.mp4", "legenda": "x"}, {"video": "", "legenda": "y"}])
    assert fechado["estado"] == "fechada"
    assert [c["video"] for c in fechado["cortes"]] == ["a.mp4"]


def test_esteira_poe_o_proximo_fechado_no_ar(monkeypatch):
    guardado = []
    monkeypatch.setattr(lotes, "_ler", lambda: list(guardado))

    def gravar(itens):
        guardado.clear()
        guardado.extend(itens)

    monkeypatch.setattr(lotes, "_gravar", gravar)
    primeiro = lotes.abrir("guerra", "https://a", 10)
    lotes.fechar(primeiro["id"], [{"video": "v1.mp4", "legenda": "l1"}])
    segundo = lotes.abrir("guerra", "https://b", 10)
    lotes.fechar(segundo["id"], [{"video": "v2.mp4", "legenda": "l2"}])

    no_ar = lotes.puxar("guerra", set())
    assert no_ar["id"] == primeiro["id"]
    assert lotes.puxar("guerra", set())["id"] == primeiro["id"]
    seguinte = lotes.puxar("guerra", {"v1.mp4"})
    assert seguinte["id"] == segundo["id"]
    assert lotes.no_ar("guerra")["id"] == segundo["id"]


def test_resumo_conta_reserva_e_montando(monkeypatch):
    guardado = [
        {"id": "1", "serie": "guerra", "estado": "fechada", "cortes": [{"video": "a"}, {"video": "b"}]},
        {"id": "2", "serie": "guerra", "estado": "no_ar", "cortes": [{"video": "c"}]},
        {"id": "3", "serie": "brasil", "estado": "montando", "cortes": []},
    ]
    monkeypatch.setattr(lotes, "_ler", lambda: guardado)
    resumo = lotes.resumo()
    assert resumo["reserva_total"] == 1
    assert resumo["montando"] == 1
    guerra = [c for c in resumo["por_serie"] if c["serie"] == "guerra"][0]
    assert guerra["reserva_episodios"] == 2
    assert guerra["no_ar_total"] == 1
