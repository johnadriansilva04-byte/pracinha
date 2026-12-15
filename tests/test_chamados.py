import chamados
from test_automacao import client  # noqa: F401  (fixture compartilhada)


def test_abrir_guarda_quem_quer_falar():
    item = chamados.abrir("instagram", "123", "pediu para falar com o senhor", "quero falar com ele", "João")
    assert item["status"] == "aberto"
    assert item["nome"] == "João"
    assert [i["id"] for i in chamados.abertos()] == [item["id"]]


def test_pedido_repetido_nao_duplica():
    primeiro = chamados.abrir("instagram", "123", "pediu para falar", "oi")
    segundo = chamados.abrir("instagram", "123", "apertou o menu", "de novo")
    assert primeiro["id"] == segundo["id"]
    assert len(chamados.listar()) == 1
    assert chamados.listar()[0]["motivo"] == "apertou o menu"


def test_respondido_sai_dos_abertos():
    item = chamados.abrir("messenger", "999", "pediu para falar", "")
    assert chamados.marcar_respondido(item["id"]) is True
    assert chamados.abertos() == []
    assert chamados.listar()[0]["status"] == "respondido"
    assert chamados.listar()[0]["respondido_em"]


def test_novo_pedido_reabre_o_mesmo_contato():
    item = chamados.abrir("instagram", "123", "pediu para falar", "oi")
    chamados.marcar_respondido(item["id"])
    chamados.abrir("instagram", "123", "voltou a pedir", "oi de novo")
    assert chamados.listar()[0]["status"] == "aberto"


def test_excluir_tira_da_lista():
    item = chamados.abrir("instagram", "123", "pediu para falar", "oi")
    assert chamados.excluir(item["id"]) is True
    assert chamados.listar() == []
    assert chamados.excluir(item["id"]) is False


def test_avisar_lead_entra_na_aba_me_responder(monkeypatch):
    import asyncio

    import app as app_module
    import alerta

    async def sem_alerta(*a, **k):
        return True

    async def sem_nome(*a, **k):
        return "Fulano"

    monkeypatch.setattr(alerta, "mandar", sem_alerta)
    monkeypatch.setattr(app_module, "_perfil", sem_nome)
    monkeypatch.setattr(app_module.vendas, "registrar_lead", lambda *a, **k: None)

    asyncio.run(app_module.avisar_lead("instagram", "777", "pediu para falar com o senhor", "quero falar"))

    abertos = chamados.abertos()
    assert len(abertos) == 1
    assert abertos[0]["contato"] == "777"
    assert abertos[0]["nome"] == "Fulano"
    assert abertos[0]["texto"] == "quero falar"


def test_aba_me_responder_no_painel(client):
    html = client.get("/painel?chave=tok").text
    assert 'data-aba="chamados"' in html
    assert "Me responder" in html
    dados = client.get("/painel/dados?chave=tok&tipo=chamados").json()
    assert dados["chamados"] == []
    assert dados["abertos"] == 0


def test_marcar_respondido_pelo_painel(client):
    item = chamados.abrir("instagram", "123", "pediu para falar", "oi")
    assert client.post("/painel/chamado?chave=tok", json={"id": item["id"], "acao": "respondido"}).json()["ok"] is True
    assert chamados.abertos() == []
    assert client.post("/painel/chamado?chave=tok", json={"id": item["id"], "acao": "excluir"}).json()["ok"] is True
    assert chamados.listar() == []
