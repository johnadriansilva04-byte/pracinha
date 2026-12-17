import io

import pytest
from PIL import Image

import capa
import questao


@pytest.fixture(autouse=True)
def capa_ligada(monkeypatch):
    monkeypatch.setenv("CAPA_IA", "1")
    monkeypatch.setattr(capa, "_falha_ate", 0.0)


def _jpeg(largura=768, altura=768) -> bytes:
    saida = io.BytesIO()
    Image.new("RGB", (largura, altura), "#204060").save(saida, format="JPEG")
    return saida.getvalue()


def test_prompt_leva_o_assunto_e_pede_sem_texto():
    pedido = capa.prompt("A água mostrou a Amazônia", serie="brasil", tema="Jornada Kamayurá")

    assert "Jornada Kamayurá" in pedido
    assert "A água mostrou a Amazônia" in pedido
    assert "sem texto" in pedido
    assert "documentário brasileiro" in pedido


def test_capa_sai_com_a_imagem_gerada(monkeypatch):
    monkeypatch.setattr(capa, "_baixar", lambda *a, **k: _jpeg())

    png = capa.fazer("A água mostrou a Amazônia", serie="brasil", kicker="BRASIL · EPISÓDIO 2", rodape="Pracinha")

    assert png and png[:4] == b"\x89PNG"
    assert Image.open(io.BytesIO(png)).size == (1080, 1080)


def test_sem_imagem_o_card_de_texto_continua(monkeypatch):
    def falha(*a, **k):
        raise RuntimeError("serviço fora do ar")

    monkeypatch.setattr(capa, "_baixar", falha)

    png = questao._card("A água mostrou a Amazônia", "BRASIL QUE PODIA SER", 0, serie="brasil")

    assert png[:4] == b"\x89PNG"
    assert Image.open(io.BytesIO(png)).size == (1080, 1080)


def test_depois_de_uma_falha_o_servico_fica_quieto(monkeypatch):
    chamadas = []

    def falha(*a, **k):
        chamadas.append(1)
        raise RuntimeError("serviço fora do ar")

    monkeypatch.setattr(capa, "_baixar", falha)

    assert capa.fazer("assunto", serie="cinema") is None
    assert capa.fazer("outro assunto", serie="cinema") is None
    assert len(chamadas) == 1


def test_capa_desligada_nao_chama_o_servico(monkeypatch):
    chamadas = []
    monkeypatch.setenv("CAPA_IA", "0")
    monkeypatch.setattr(capa, "_baixar", lambda *a, **k: chamadas.append(1))

    assert capa.fazer("assunto", serie="cinema") is None
    assert chamadas == []
