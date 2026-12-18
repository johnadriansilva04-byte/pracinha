import pytest

import fotos
import posts


@pytest.fixture
def banco(monkeypatch):
    itens: list[dict] = []
    monkeypatch.setattr(posts, "_ler_de", lambda *a, **k: list(itens))

    def gravar(_objeto, _arquivo, dados):
        itens.clear()
        itens.extend(dados)

    monkeypatch.setattr(posts, "_gravar_em", gravar)
    monkeypatch.setattr(posts, "subir_bytes", lambda *a, **k: True)
    monkeypatch.setattr(fotos, "publico", lambda objeto: f"https://x.test/{objeto}")
    return itens


def test_foto_do_autor_entra_no_banco_da_serie(banco):
    item = fotos.salvar("maquinas", "robo.jpg", b"jpg", "image/jpeg")

    assert item["serie"] == "maquinas"
    assert item["tipo"] == "foto"
    assert item["arquivo"].startswith("caixa-do-dono/maquinas/fotos/")
    assert fotos.por_serie("maquinas") == [item]
    assert fotos.por_serie("maquinas", "video") == []


def test_video_do_autor_fica_separado_da_foto(banco):
    fotos.salvar("maquinas", "robo.jpg", b"jpg", "image/jpeg")
    clipe = fotos.salvar("maquinas", "cena.mp4", b"mp4", "video/mp4")

    assert clipe["tipo"] == "video"
    assert clipe["arquivo"].endswith(".mp4")
    assert [i["arquivo"] for i in fotos.por_serie("maquinas", "video")] == [clipe["arquivo"]]
    assert len(fotos.por_serie("maquinas", "foto")) == 1


def test_arquivo_vazio_nao_entra(banco):
    assert fotos.salvar("maquinas", "vazio.jpg", b"", "image/jpeg") is None
    assert banco == []
