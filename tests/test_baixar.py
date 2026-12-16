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


def test_youtube_bloqueado_explica_o_que_fazer(monkeypatch):
    import yt_dlp

    import baixar

    class Bloqueado:
        def __init__(self, *a, **k):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def download(self, urls):
            raise RuntimeError("HTTP Error 403: Forbidden")

    monkeypatch.setattr(yt_dlp, "YoutubeDL", Bloqueado)
    try:
        baixar.de_url("https://youtu.be/abc", "/tmp/nao-existe.mp4")
    except RuntimeError as exc:
        assert "403" in str(exc) or "bloqueou" in str(exc)
        assert "mp4" in str(exc)
    else:
        raise AssertionError("não avisou do bloqueio")
