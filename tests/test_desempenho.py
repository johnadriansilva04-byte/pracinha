"""Alcance por série: o ciclo do aprendizado precisa de dado real."""
import httpx

from novo import desempenho


class Cfg:
    ig_id = "1784"
    ig_token = "token-de-teste"
    graph_url = "https://graph.facebook.com/v27.0"


def _resposta(payload, status=200):
    def tratar(_pedido):
        import json

        return httpx.Response(status, content=json.dumps(payload).encode(),
                              headers={"Content-Type": "application/json"})
    return httpx.MockTransport(tratar)


def _cliente(payload, status=200):
    return httpx.Client(transport=_resposta(payload, status))


def test_sem_conta_devolve_vazio(monkeypatch):
    class SemConta:
        ig_id = ""
        ig_token = ""
        graph_url = "https://graph.facebook.com/v27.0"

    assert desempenho.coletar(SemConta()) == []


def test_le_alcance_e_casa_serie(monkeypatch):
    monkeypatch.setattr(desempenho, "_serie_da_legenda", lambda _t: "guerra")
    payload = {"data": [
        {"id": "1", "caption": "x", "timestamp": "2026-12-24T02:00:00+0000",
         "insights": {"data": [{"name": "reach",
                                "values": [{"value": 1234}]}]}},
        {"id": "2", "caption": "y", "timestamp": "2026-12-23T02:00:00+0000",
         "insights": {"data": []}},
    ]}

    itens = desempenho.coletar(Cfg(), cliente=_cliente(payload))

    assert [i["media"] for i in itens] == ["1", "2"]
    assert itens[0]["alcance"] == 1234
    assert itens[0]["serie"] == "guerra"
    assert itens[1]["alcance"] == 0


def test_erro_do_graph_nao_levanta(monkeypatch):
    assert desempenho.coletar(Cfg(), cliente=_cliente({"erro": 1}, 500)) == []


def test_rede_fora_do_ar_nao_levanta(monkeypatch):
    def explode(_pedido):
        raise httpx.ConnectError("sem rede")

    assert desempenho.coletar(
        Cfg(), cliente=httpx.Client(transport=httpx.MockTransport(explode))
    ) == []


def test_guardar_nao_duplica_post(monkeypatch):
    guardado = {"lista": []}
    monkeypatch.setattr(desempenho, "_ler", lambda: list(guardado["lista"]))
    monkeypatch.setattr(desempenho, "_gravar",
                        lambda itens: guardado.update(lista=itens))

    desempenho.guardar([{"media": "1", "alcance": 10,
                         "quando": "2026-12-24T02:00:00+0000"}])
    lista = desempenho.guardar([{"media": "1", "alcance": 99,
                                 "quando": "2026-12-24T02:00:00+0000"}])

    assert len(lista) == 1
    assert lista[0]["alcance"] == 99


def test_aprender_alimenta_o_cerebro(monkeypatch):
    monkeypatch.setattr(desempenho, "coletar",
                        lambda *a, **k: [{"media": "1", "serie": "guerra",
                                          "alcance": 500,
                                          "quando": "2026-12-24"}])
    monkeypatch.setattr(desempenho, "guardar", lambda itens: list(itens))

    recebido = {}

    def anotar(metricas):
        recebido["metricas"] = metricas
        return "guerra foi a que mais alcançou"

    import aprendizado

    monkeypatch.setattr(aprendizado, "aprender_com_metricas", anotar)

    resultado = desempenho.aprender(Cfg())

    assert recebido["metricas"] == [{"serie": "guerra", "alcance": 500}]
    assert "guerra" in resultado["aprendeu"]


def test_loop_do_desempenho_nao_morre_com_erro(monkeypatch):
    from novo import servidor

    chamadas = {"n": 0}

    def quebra(_cfg):
        chamadas["n"] += 1
        raise RuntimeError("Graph fora")

    monkeypatch.setattr(servidor.desempenho, "aprender", quebra)
    monkeypatch.setattr(servidor, "ESTADO", {})

    servidor._loop_desempenho(object(), espera=0, voltas=2,
                              dormir=lambda _s: None)

    assert chamadas["n"] == 2
