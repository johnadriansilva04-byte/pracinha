"""Duas caixas por série: a do dono sempre na frente da dos baixados."""

import caixas
import entrada


def _item(**campos):
    base = {
        "id": "abc",
        "numero": "5511999999999",
        "caixa": "caixa-do-dono",
        "serie": "cinema",
        "situacao": "cortado",
        "criado_em": "2026-12-18T10:00:00",
        "roteiro": "pronto",
        "cortes": [{"arquivo": "cortes/abc_01.mp4", "link": "https://x.test/abc.mp4"}],
    }
    return {**base, **campos}


def test_pastas_da_caixa_do_dono_tem_todas_as_series():
    pastas = caixas.pastas()
    assert {p["serie"] for p in pastas} >= {"cinema", "brasil", "maquinas", "eugenia", "comercial"}
    assert all(p["pasta"].startswith("caixa-do-dono/") for p in pastas)
    assert caixas.pasta(caixas.BAIXADOS, "cinema") == "caixa-dos-baixados/cinema"


def test_bloco_do_dono_ocupa_a_vaga_antes_de_baixar(monkeypatch):
    itens = [_item()]
    agendado = {}
    monkeypatch.setattr(entrada, "todas", lambda: itens)
    monkeypatch.setattr(entrada, "_gravar", lambda novos: None)
    monkeypatch.setattr(entrada, "_ultimo_episodio", lambda serie: 3)
    monkeypatch.setattr(entrada, "_midia_do_corte", lambda corte: corte["link"])
    monkeypatch.setattr(
        entrada.posts,
        "agendar",
        lambda imagem, legenda, quando=None, serie="": agendado.update(
            imagem=imagem, quando=quando, serie=serie
        )
        or {"id": "post1", "imagem": imagem},
    )

    pronto = entrada.usar_na_vaga("cinema", "2026-12-19T15:00:00-03:00")

    assert pronto["post"]["id"] == "post1"
    assert agendado == {
        "imagem": "https://x.test/abc.mp4",
        "quando": "2026-12-19T15:00:00-03:00",
        "serie": "cinema",
    }
    assert itens[0]["cortes"][0]["usado"] is True
    assert itens[0]["situacao"] == "publicado"


def test_video_bruto_do_dono_segura_a_vaga(monkeypatch):
    import pytest

    itens = [_item(situacao="na fila", cortes=[])]
    monkeypatch.setattr(entrada, "todas", lambda: itens)
    with pytest.raises(RuntimeError, match="caixa do dono"):
        entrada.usar_na_vaga("cinema", "2026-12-19T15:00:00-03:00")


def test_pasta_vazia_libera_a_producao(monkeypatch):
    monkeypatch.setattr(entrada, "todas", lambda: [])
    assert entrada.usar_na_vaga("cinema", "2026-12-19T15:00:00-03:00") is None
    assert caixas.tem_do_dono("cinema") is False


def test_plano_conta_e_aponta_a_vaga_vazia(monkeypatch):
    import estoque

    monkeypatch.setattr(estoque, "prontos", lambda serie="": [{}] * 5)
    monkeypatch.setattr(estoque, "_repondo", lambda total: True)
    monkeypatch.setattr(
        estoque,
        "faltantes",
        lambda: [{"quando": "2026-12-19T15:00:00-03:00", "hora": "15:00", "serie": "cinema"}],
    )
    plano = estoque.plano()
    assert plano["prontos"] == 5
    assert plano["precisa_trabalhar"] is True
    assert plano["hora"] == "15:00"
    assert plano["serie"] == "cinema"

    monkeypatch.setattr(estoque, "prontos", lambda serie="": [{}] * 25)
    monkeypatch.setattr(estoque, "_repondo", lambda total: False)
    plano = estoque.plano()
    assert plano["precisa_trabalhar"] is False
    assert plano["vaga"] is None
