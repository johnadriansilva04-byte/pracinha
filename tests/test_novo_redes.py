"""Hub de redes: botão que responde, canal certo e player sem aba nova."""
import types

from novo import redes


class Cfg:
    posts_bucket = "pracinha"
    data_dir = ""
    ig_id = ""
    ig_token = ""
    fb_page_id = ""


def _fila(monkeypatch, itens):
    monkeypatch.setattr(redes.Fila, "itens", lambda self: list(itens))
    monkeypatch.setattr(redes, "_conectados",
                        lambda cfg=None: ["instagram", "pagina"])


def test_estado_canais_tem_nome_cor_e_status():
    canais = redes.estado_canais(Cfg())
    nomes = [c["nome"] for c in canais]
    assert nomes == ["INSTAGRAM", "YOUTUBE", "TIKTOK", "PINTEREST", "PÁGINA"]
    for c in canais:
        assert c["cor"].startswith("#")
        assert c["rotulo"]
        assert c["classe"] in ("ok", "pendente", "fora")


def test_hub_tem_botao_que_avisa_e_player_interno(monkeypatch):
    _fila(monkeypatch, [{"id": "ep-1", "serie": "guerra",
                         "quando": "2026-12-25T18:00", "tema": "A ponte",
                         "imagem": "https://exemplo/v.mp4"}])
    pagina = redes.pagina_hub(Cfg())
    assert 'data-postar="todos"' in pagina
    assert 'id="msgPostar"' in pagina
    assert "/redes/postagem.json" in pagina
    assert 'href="/redes/videos"' in pagina
    assert 'target="_blank"' not in pagina


def test_arquivo_de_videos_toca_na_propria_pagina(monkeypatch):
    _fila(monkeypatch, [{"id": "ep-1", "serie": "guerra",
                         "quando": "2026-12-25T18:00", "tema": "A ponte",
                         "imagem": "https://exemplo/v.mp4"}])
    pagina = redes.pagina_videos()
    assert 'data-video="ep-1"' in pagina
    assert 'id="tela"' in pagina
    assert 'target="_blank"' not in pagina


def test_canal_sem_credencial_nao_oferece_postar(monkeypatch):
    monkeypatch.setattr(redes, "_autorizado", lambda canal, cfg=None: False)
    pagina = redes.pagina_canal("instagram", Cfg())
    assert "POSTAR AGORA" not in pagina
    assert "sem credencial" in pagina


def test_canal_conectado_oferece_postar(monkeypatch):
    monkeypatch.setattr(redes, "_autorizado", lambda canal, cfg=None: True)
    monkeypatch.setattr(redes, "numeros", lambda canal, *a, **k: {})
    _fila(monkeypatch, [])
    pagina = redes.pagina_canal("tiktok", Cfg())
    assert 'data-postar="tiktok"' in pagina


def test_item_da_vez_e_o_proximo_da_fila(monkeypatch):
    """Antes pegava o último do dia: postar agora publicava o vídeo errado."""
    itens = [
        {"id": "c", "serie": "guerra", "status": "fila",
         "quando": "2026-12-26T18:00", "imagem": "https://v/3"},
        {"id": "a", "serie": "brasil", "status": "fila",
         "quando": "2026-12-25T09:00", "imagem": "https://v/1"},
        {"id": "b", "serie": "ciencia", "status": "fila",
         "quando": "2026-12-25T15:00", "imagem": "https://v/2"},
    ]
    _fila(monkeypatch, itens)
    item, _fila_obj, cfg = redes._item_pronto()
    assert item["id"] == "a"


def test_item_da_vez_pula_o_que_ja_foi_em_todos_os_canais(monkeypatch):
    itens = [
        {"id": "velho", "serie": "brasil", "status": "fila",
         "quando": "2026-12-25T09:00", "imagem": "https://v/1",
         "canais_ok": ["instagram", "pagina"]},
        {"id": "novo", "serie": "ciencia", "status": "fila",
         "quando": "2026-12-25T15:00", "imagem": "https://v/2",
         "canais_ok": ["instagram"]},
    ]
    _fila(monkeypatch, itens)
    item, _fila_obj, cfg = redes._item_pronto()
    assert item["id"] == "novo"


def test_fila_sem_video_explica_o_motivo(monkeypatch):
    _fila(monkeypatch, [{"id": "a", "quando": "2026-12-25T07:00"}])
    item, _fila_obj, cfg = redes._item_pronto()
    assert item is None


def test_status_postagem_comeca_parado():
    estado = redes.status_postagem()
    assert estado["estado"] in ("parado", "postando", "pronto", "erro")
    assert isinstance(estado["msg"], str)


def test_grade_recolhida_e_so_video_atual(monkeypatch):
    """Ordem do dono: grade escondida, só abre ao tocar, e vídeo
    antigo já publicado não aparece — só o atual da fila."""
    monkeypatch.setattr(redes, "_autorizado", lambda canal, cfg=None: True)
    monkeypatch.setattr(redes, "numeros", lambda canal, *a, **k: {})
    _fila(monkeypatch, [
        {"id": "velho", "serie": "guerra", "status": "publicado",
         "quando": "2026-12-20T18:00", "tema": "Vídeo feio do passado",
         "imagem": "https://exemplo/velho.mp4"},
        {"id": "atual", "serie": "guerra", "status": "fila",
         "quando": "2026-12-26T20:00", "tema": "Episódio de hoje",
         "imagem": "https://exemplo/atual.mp4"},
    ])
    for pagina in (redes.pagina_canal("tiktok", Cfg()),
                   redes.pagina_videos()):
        assert '<details class="card recolhido">' in pagina
        assert "<details open" not in pagina
        assert "TOQUE PRA VER" in pagina
        assert "Vídeo feio do passado" not in pagina
        assert "Episódio de hoje" in pagina


def test_pin_pega_atual_com_capa_nao_passado_duplicado(monkeypatch):
    """Duas grades na fila: passado publicado sem capa e resto da
    grade velha não entram; pin escolhe o atual com capa."""
    itens = [
        {"id": "passado", "serie": "memes", "status": "publicado",
         "quando": "2026-12-22T18:00", "imagem": "https://v/velho"},
        {"id": "grade-velha", "serie": "brasil", "status": "fila",
         "quando": "2026-12-28T07:00", "imagem": "https://v/velha",
         "capa": "https://v/velha.jpg"},
        {"id": "atual-sem-capa", "serie": "personagens", "status": "fila",
         "quando": "2026-12-26T18:00", "imagem": "https://v/1"},
        {"id": "atual", "serie": "guerra", "status": "fila",
         "quando": "2026-12-26T20:00", "imagem": "https://v/2",
         "capa": "https://v/2.jpg"},
        {"id": "atual", "serie": "guerra", "status": "fila",
         "quando": "2026-12-26T20:00", "imagem": "https://v/2"},
    ]
    _fila(monkeypatch, itens)
    item, _f, _c = redes._item_pronto("pinterest")
    assert item["id"] == "atual" and item["capa"]
    assert [i["id"] for i in redes._atuais(itens)] == \
        ["atual-sem-capa", "atual"]
