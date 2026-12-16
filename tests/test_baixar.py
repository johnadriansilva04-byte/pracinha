import pytest

import baixar


def test_link_de_site_precisa_do_ytdlp():
    assert baixar.precisa_de_ytdlp("https://youtu.be/abc123")
    assert baixar.precisa_de_ytdlp("https://www.youtube.com/watch?v=abc")
    assert baixar.precisa_de_ytdlp("https://www.tiktok.com/@x/video/1")


def test_mp4_direto_vai_por_http():
    assert not baixar.precisa_de_ytdlp("https://exemplo.com/video.mp4")


def test_endereco_invalido_nao_tenta_baixar(tmp_path):
    with pytest.raises(ValueError):
        baixar.de_url("ftp://exemplo.com/video.mp4", tmp_path / "v.mp4")
