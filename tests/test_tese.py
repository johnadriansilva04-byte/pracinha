"""A tese pós-botão: categoria jurídica, pergunta nova por dia e o dano contado."""

import pytest

import tese


@pytest.fixture
def memoria(monkeypatch, tmp_path):
    monkeypatch.setattr(tese, "ARQUIVO", str(tmp_path / "tese.json"))
    return tmp_path


def test_categorias_tem_base_legal(memoria):
    dados = tese.tese()
    assert dados["texto"]
    for categoria in dados["categorias"]:
        assert categoria["base"]
        assert categoria["nome"]


def test_pergunta_nova_a_cada_dia_sem_repetir(memoria):
    vistas = [tese.post_do_dia()["pergunta"] for _ in range(len(tese.PERGUNTAS))]
    assert len(set(vistas)) == len(tese.PERGUNTAS)
    assert tese.post_do_dia()["pergunta"] == vistas[0]


def test_pergunta_combina_com_a_categoria(memoria):
    import tese as modulo

    for _ in range(len(modulo.PERGUNTAS)):
        peca = modulo.post_do_dia()
        indice = [c["nome"] for c in modulo.CATEGORIAS].index(peca["categoria"])
        assert (indice, peca["pergunta"]) in modulo.PERGUNTAS


def test_post_traz_categoria_fonte_e_pergunta(memoria):
    peca = tese.post_do_dia("abertura")
    assert "Base legal:" in peca["legenda"]
    assert "Pergunta de hoje:" in peca["legenda"]
    assert peca["legenda"].startswith("abertura")
    assert peca["categoria"] in [c["nome"] for c in tese.CATEGORIAS]


def test_dano_conta_dias_sem_resposta(memoria, monkeypatch):
    import presenca

    monkeypatch.setattr(presenca, "estado", lambda: {"ausente_desde": "2020-01-01T10:00:00-03:00"})
    assert tese.dias_sem_resposta() > 0
    peca = tese.post_do_dia()
    assert "dano novo" in peca["legenda"]


def test_sem_ausencia_nao_conta_dano(memoria, monkeypatch):
    import presenca

    monkeypatch.setattr(presenca, "estado", lambda: {"ausente_desde": None})
    assert tese.dias_sem_resposta() == 0
    assert "dano novo" not in tese.post_do_dia()["legenda"]
