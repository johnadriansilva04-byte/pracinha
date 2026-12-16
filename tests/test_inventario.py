import pytest

import inventario


@pytest.fixture(autouse=True)
def sem_banco(monkeypatch):
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)


def test_numeracao_segue_a_ultima_peca():
    itens = [{"numero": "P-001"}, {"numero": "P-007"}, {"numero": "A-003"}]
    assert inventario._proximo_numero(itens, "presente") == "P-008"
    assert inventario._proximo_numero(itens, "arquivo") == "A-004"
    assert inventario._proximo_numero([], "arquivo") == "A-001"


def test_origem_desconhecida_nao_entra():
    with pytest.raises(ValueError):
        inventario.registrar("filme", "x.mp4")


def test_situacao_desconhecida_nao_entra():
    with pytest.raises(ValueError):
        inventario.marcar("P-001", "pronto")


def test_resumo_conta_o_que_falta_para_a_meta(monkeypatch):
    monkeypatch.setenv("CORTES_POR_DIA", "8")
    itens = [
        {"numero": "P-001", "tipo": "presente", "situacao": "publicado"},
        {"numero": "P-002", "tipo": "presente", "situacao": "cortado"},
        {"numero": "A-001", "tipo": "arquivo", "situacao": "recebido"},
    ]
    monkeypatch.setattr(inventario, "_ler", lambda: itens)
    resumo = inventario.resumo()
    assert resumo["total"] == 3
    assert resumo["presente"] == 2
    assert resumo["arquivo"] == 1
    assert resumo["prontos"] == 1
    assert resumo["publicados"] == 1
    assert resumo["faltam"] == 6


def test_inventario_vazio_avisa_em_vez_de_sumir(monkeypatch):
    monkeypatch.setattr(inventario, "_ler", lambda: [])
    assert inventario.linhas() == ["inventário vazio"]
