import capas


def test_arte_gerada_nunca_e_capa_legitima(monkeypatch):
    monkeypatch.setattr(capas, "_ler", lambda: {"guerra:0": "https://x/posts/arte.jpg"})
    assert not capas.legitima("https://x/posts/arte.jpg")
    assert not capas.legitima(
        "https://ormjbkgsbiyuulwurehs.supabase.co/storage/v1/object/public/posts/questao-1797625953-d881d86f.jpg"
    )
    assert not capas.legitima("")
    assert not capas.legitima(None)


def test_foto_e_quadro_do_video_passam(monkeypatch):
    monkeypatch.setattr(capas, "_ler", lambda: {})
    assert capas.legitima("https://x/posts/motor-1797625953-capa.jpg")
    assert capas.legitima("https://x/caixa-do-dono/guerra/foto.jpg")


def test_gerador_de_arte_nao_existe_mais():
    assert not hasattr(capas, "gerar")
    assert not hasattr(capas, "url")
    assert not hasattr(capas, "_desenhar")
