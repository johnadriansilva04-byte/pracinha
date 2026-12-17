import asyncio

import pytest

import cofre
import estoque
import posts


@pytest.fixture
def ambiente(monkeypatch):
    fila: list[dict] = []
    marca: dict = {}
    monkeypatch.setattr(posts, "fila", lambda: list(fila))
    monkeypatch.setattr(cofre, "ler", lambda *a, **k: dict(marca))
    monkeypatch.setattr(cofre, "gravar", lambda _c, _o, dados, **k: (marca.clear(), marca.update(dados), True)[-1])
    return fila, marca


def _item(serie="cinema", imagem="https://x.test/a.mp4"):
    return {"serie": serie, "quando": "2026-12-20T15:00:00-03:00", "imagem": imagem, "status": "fila"}


def test_conta_so_video_como_estoque(ambiente):
    fila, _ = ambiente
    fila.extend([_item(), _item(imagem="https://x.test/capa.png"), _item(serie="brasil")])

    assert len(estoque.prontos()) == 2
    assert len(estoque.prontos("cinema")) == 1
    assert len(estoque.prontos("maquinas")) == 0


def test_nivel_do_estoque(ambiente, monkeypatch):
    fila, _ = ambiente
    monkeypatch.setattr(estoque, "TETO", 4)
    fila.extend([_item(), _item(), _item(), _item()])

    assert estoque.nivel("cinema")["estado"] == "cheio"
    fila.pop()
    assert estoque.nivel("cinema")["estado"] == "medio"
    fila[:] = fila[:1]
    assert estoque.nivel("cinema")["estado"] == "baixo"
    fila.clear()
    assert estoque.nivel("cinema")["estado"] == "vazio"


def test_temporada_manda_no_teto(ambiente):
    assert estoque.alvo("cinema") == 10
    assert estoque.nivel("cinema")["alvo"] == 10


def test_esteira_nao_produz_com_estoque_cheio(ambiente, monkeypatch):
    import questao

    fila, _ = ambiente
    monkeypatch.setattr(estoque, "TETO", 1)
    import series

    for nome in series.ORDEM:
        if series.dados(nome).get("video"):
            fila.append(_item(serie=nome))
    chamadas = []
    monkeypatch.setattr(questao, "do_dia", lambda **k: chamadas.append(k))

    resultado = asyncio.run(estoque.puxar())
    assert resultado["motivo"] == "temporadas cheias ou encerradas"
    assert chamadas == []


def test_esteira_produz_um_por_vez_e_respeita_a_folga(ambiente, monkeypatch):
    import questao

    fila, marca = ambiente
    monkeypatch.setattr(estoque, "FOLGA", 600)
    chamadas = []

    async def falso_do_dia(serie="questao"):
        chamadas.append(serie)
        fila.append(_item(serie=serie))
        return {"serie": serie}

    monkeypatch.setattr(questao, "do_dia", falso_do_dia)

    primeiro = asyncio.run(estoque.puxar())
    assert primeiro["produzidos"] == 1
    assert len(chamadas) == 1

    segundo = asyncio.run(estoque.puxar())
    assert segundo["produzidos"] == 0
    assert segundo["motivo"] == "folga da esteira"
    assert len(chamadas) == 1
    assert marca  # a produção ficou marcada


def test_serie_mais_vazia_vai_primeiro(ambiente, monkeypatch):
    import series

    fila, _ = ambiente
    for nome in series.ORDEM:
        if series.dados(nome).get("video") and nome != "maquinas":
            fila.append(_item(serie=nome))

    assert estoque.proxima_serie() == "maquinas"


def test_maquinas_nunca_fecha(ambiente, monkeypatch):
    import temporada

    monkeypatch.setattr(temporada, "acabou", lambda serie: True)
    abertas = []
    monkeypatch.setattr(temporada, "definir_total", lambda serie, quantos: abertas.append((serie, quantos)))

    assert estoque._aberta("maquinas") is True
    assert abertas == [("maquinas", 0)]
    assert estoque._aberta("cinema") is False


def test_esteira_segue_quando_uma_serie_falha(ambiente, monkeypatch):
    import questao

    fila, _ = ambiente
    chamadas = []

    async def falso_do_dia(serie="questao"):
        chamadas.append(serie)
        if len(chamadas) == 1:
            raise RuntimeError("o modelo não devolveu pergunta")
        fila.append(_item(serie=serie))
        return {"serie": serie}

    monkeypatch.setattr(questao, "do_dia", falso_do_dia)

    resultado = asyncio.run(estoque.puxar())
    assert resultado["produzidos"] == 1
    assert len(chamadas) == 2
    assert chamadas[0] != chamadas[1]
