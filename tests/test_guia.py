from pathlib import Path

import guia
import series


def test_toda_serie_tem_guia():
    assert set(series.SERIES) <= set(guia.GUIAS)


def test_guia_sai_em_pdf_bonito(tmp_path):
    destino = tmp_path / "cinema.pdf"
    arquivo = guia.montar("cinema", destino)
    assert arquivo and arquivo.exists()
    assert arquivo.stat().st_size > 20_000
    assert arquivo.read_bytes()[:4] == b"%PDF"


def test_palavra_acha_o_guia_da_serie():
    assert guia.por_palavra("ARQUIVO") == "cinema"
    assert guia.por_palavra("trincheira") == "guerra"
    assert guia.por_palavra("EUGENIA") == "eugenia"
    assert guia.por_palavra("nada a ver") is None


def test_guia_desconhecido_nao_quebra(tmp_path):
    assert guia.montar("naoexiste", tmp_path / "x.pdf") is None


def test_guia_pronto_fica_no_projeto():
    assert guia.caminho("cinema") is not None
    assert guia.caminho("naoexiste") is None


def test_direct_manda_o_link_do_guia(monkeypatch):
    import app as app_module

    link = app_module._link_do_guia("cinema")
    assert link.endswith("/guia/cinema.pdf")
    assert link.startswith("http")
