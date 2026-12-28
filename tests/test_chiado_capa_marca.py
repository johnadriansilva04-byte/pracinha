"""Regressão chiado/capa/marca (28/12) no bot: todo caminho de
publicação passa pela trava, e ausência de prova reprova.

Antes: achadinhos._publicar e redes._rodar_postagem (e o postar do
TikTok) publicavam direto sem trava; a trava só reprovava item
presente e falso — conferência velha sem sem_chiado/sem_marca_fonte
passava; trocar o vídeo mantinha a conferência do arquivo velho.
"""
from types import SimpleNamespace

import pytest

from novo import achadinhos, demo_tiktok, longo, redes, trava

ITENS_OK = {"filme_do_tema": True, "sem_cartao_texto": True,
            "abertura_filme_movimento": True,
            "trechos_melhores_aprovados": True,
            "audio_estereo_48k": True, "filme_movimento_real": True,
            "audio_lufs_-14_aprox": True, "sem_chiado": True,
            "sem_marca_fonte": True, "sem_congelamento": True,
            "capa_do_video": True}


def _item(**kw):
    base = {"id": "personagens-2026-12-28-1500",
            "chave_idempotencia": "personagens-2026-12-28-1500",
            "serie": "personagens", "quando": "2026-12-28T15:00:00-03:00",
            "tema": "Landell de Moura",
            "legenda": "Landell de Moura\n\nroteiro\n\n#personagens",
            "imagem": "https://exemplo/video.mp4",
            "filme": "filme1",
            "conferencia": {"itens": dict(ITENS_OK), "aprovado": True},
            "status": "fila"}
    return {**base, **kw}


def test_trava_chiado_capa_marca_ausencia_reprova():
    assert trava.conferir(_item(), [], []) == []
    for nome in ("sem_chiado", "sem_marca_fonte", "capa_do_video",
                 "audio_estereo_48k", "filme_movimento_real",
                 "audio_lufs_-14_aprox", "sem_congelamento"):
        itens = {k: v for k, v in ITENS_OK.items() if k != nome}
        motivos = trava.conferir(
            _item(conferencia={"itens": itens}), [], [])
        assert any(nome in m and "ausencia" in m for m in motivos), nome
        itens[nome] = False
        motivos = trava.conferir(
            _item(conferencia={"itens": itens}), [], [])
        assert any(nome in m for m in motivos), nome


def test_trava_sem_conferencia_reprova_menos_emergencia_do_dono():
    motivos = trava.conferir(_item(conferencia={}, filme=""), [], [])
    assert any("sem conferencia" in m for m in motivos)
    emergencia = _item(serie="emergencia", origem="sentinela",
                       conferencia={}, filme="", tema="")
    assert trava.conferir(emergencia, [], []) == []


def test_trava_comercial_achadinho_com_prova_passa_sem_prova_barra():
    itens = {k: ITENS_OK[k] for k in trava.ITENS_COMERCIAL}
    item = _item(formato="comercial", filme="comercial-1",
                 conferencia={"formato": "comercial", "itens": itens})
    assert trava.conferir(item, [], []) == []
    item["conferencia"] = {"formato": "comercial",
                           "itens": {**itens, "sem_chiado": False}}
    assert any("sem_chiado" in m
               for m in trava.conferir(item, [], []))


def test_achadinhos_publicar_passa_pela_trava_chiado(monkeypatch):
    chamou = []
    publicador = SimpleNamespace(
        _instagram=lambda item: chamou.append("ig"),
        _pagina=lambda item: chamou.append("fb"))
    cfg = SimpleNamespace(ig_id="1", ig_token="x", fb_page_id="2")
    registro = SimpleNamespace(gravar=lambda *a, **k: None)
    produto = {"nome": "Fone TWS", "preco": "R$ 39,90",
               "preco_antigo": "", "vendidos": 0, "avaliacao": "",
               "link": "https://exemplo/produto", "imagens": []}
    # Episódio de cache velho: aprovado fixo, sem conferência.
    episodio = {"video": "https://exemplo/comercial.mp4",
                "capa": "https://exemplo/capa.jpg",
                "chave": "achadinho-1", "aprovado": True}
    with pytest.raises(RuntimeError, match="trava barrou"):
        achadinhos._publicar(cfg, publicador, registro, produto,
                             episodio, "LOJA")
    assert chamou == []


def test_redes_rodar_postagem_passa_pela_trava_marca(monkeypatch, tmp_path):
    item = _item(conferencia={"itens": {**ITENS_OK,
                                        "sem_marca_fonte": False}})
    barrados = []
    fila = SimpleNamespace(
        publicados=lambda: [], banidos=lambda: [],
        registrar_bloqueio=lambda i, m: barrados.append(m),
        marcar_barrado=lambda i, m: barrados.append(m))
    cfg = SimpleNamespace(data_dir=tmp_path, dry_run=True)
    monkeypatch.setattr(redes, "_item_pronto",
                        lambda canal=None: (item, fila, cfg))
    redes._rodar_postagem("instagram")
    assert redes._JOB["estado"] == "erro"
    assert "sem_marca_fonte" in redes._JOB["msg"]
    assert barrados


def test_demo_tiktok_passa_pela_trava_capa(monkeypatch):
    item = _item(conferencia={})
    fila = SimpleNamespace(
        itens=lambda: [item], publicados=lambda: [], banidos=lambda: [],
        atualizar=lambda *a, **k: None)
    monkeypatch.setattr(demo_tiktok.tiktok, "autorizado", lambda: True)
    monkeypatch.setattr(demo_tiktok, "Fila", lambda cfg, reg: fila)
    monkeypatch.setattr(demo_tiktok, "Config", lambda: SimpleNamespace(
        data_dir=""))
    monkeypatch.setattr(demo_tiktok, "Registro", lambda pasta: None)
    publicou = []
    monkeypatch.setattr(demo_tiktok.tiktok, "publicar",
                        lambda *a: publicou.append(a))
    with pytest.raises(RuntimeError, match="trava barrou"):
        demo_tiktok.postar_agora()
    assert publicou == []


def test_longo_conferencia_ausencia_chiado_capa_marca_reprova():
    assert longo._conferencia_longo_ok({"conferencia": {"itens": {
        "audio_estereo_48k": True, "filme_movimento_real": True,
        "audio_lufs_-14_aprox": True, "sem_chiado": True,
        "sem_marca_fonte": True, "sem_congelamento": True,
        "capa_existe": True}}}) == []
    motivos = longo._conferencia_longo_ok({"conferencia": {"itens": {}}})
    assert any("sem_chiado" in m for m in motivos)
    assert any("sem_marca_fonte" in m for m in motivos)
    assert any("capa_existe" in m for m in motivos)
    assert longo.FORMATO_LONGO_VERSAO >= 4
