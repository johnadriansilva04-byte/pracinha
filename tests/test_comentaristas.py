"""Tabelinha de comentaristas + incógnita nova (ordens 26/12/2026)."""
from novo import comentaristas, webhook

LEGENDA_BRASILIA = (
    "Brasília construída no cerrado\n\nBrasília nasceu no meio do "
    "cerrado. O desenho era moderno, mas quem construiu veio de "
    "longe e morou em acampamento improvisado. Me diz: uma cidade "
    "pode ser planejada no papel e ainda nascer desigual? Comenta "
    "a palavra CIDADE que eu te mando o resto no direct.")


def test_tabelinha_registra_e_reconhece():
    dados, novo = comentaristas.aplicar(
        {}, "youtube", "@Lyu23Lee", video="v1",
        tema="Brasília construída no cerrado", palavra="CORRUPCAO",
        comentario="Comenta a palavra CORRUPÇÃO",
        resposta="incógnita nova", comentario_id="c1")
    assert novo
    # mesmo comentário de novo: idempotente (Lei 1)
    dados, novo = comentaristas.aplicar(
        dados, "youtube", "lyu23lee", comentario_id="c1")
    assert not novo
    entrada = dados["youtube:lyu23lee"]
    assert "CORRUPCAO" in comentaristas.reconhecimento(entrada)
    assert "Brasília" in comentaristas.reconhecimento(entrada)


def test_tabelinha_oferta_nao_repete():
    dados, _ = comentaristas.aplicar(
        {}, "instagram", "fulana", oferta="ebook", comentario_id="c9")
    entrada = dados["instagram:fulana"]
    assert comentaristas.ja_recebeu_oferta(entrada, "ebook")
    assert not comentaristas.ja_recebeu_oferta(entrada, "fila")


def test_backfill_dos_recibos_de_hoje(monkeypatch):
    cofre_falso = {}
    monkeypatch.setattr(comentaristas.cofre, "ler",
                        lambda b, o, t=dict, padrao=None: cofre_falso.get(o, padrao))
    monkeypatch.setattr(comentaristas.cofre, "gravar",
                        lambda b, o, d: cofre_falso.update({o: d}) or True)
    recibos = {
        "c1": {"autor": "@Lyu23Lee", "video_id": "v1",
               "texto": "CORRUPÇÃO", "palavra": "CORRUPCAO",
               "tema": "Brasília construída no cerrado",
               "quando": "2026-12-26T16:37:00-03:00"},
        "c2": {"autor": "@andrenoronha5322", "video_id": "v1",
               "texto": "Com muitos corruPTos, como até hoje",
               "quando": "2026-12-26T12:43:00-03:00"},
    }
    assert comentaristas.backfill(recibos_youtube=recibos) == 2
    # segunda volta não duplica
    assert comentaristas.backfill(recibos_youtube=recibos) == 0
    entrada = comentaristas.buscar("lyu23lee")
    assert entrada and entrada["historico"][0]["palavra"] == "CORRUPCAO"
    # quem comentou no YouTube é reconhecido chamando no Instagram
    assert comentaristas.buscar("@andrenoronha5322") is not None


def test_incognita_nova_sem_repetir_legenda():
    pergunta = webhook.incognita(LEGENDA_BRASILIA, "CIDADE",
                                 semente="c1")
    assert "nascer desigual" not in pergunta
    assert "planejada no papel" not in pergunta
    assert "Brasília" in pergunta and pergunta.endswith("?")


def test_tres_respostas_distintas_mesmo_episodio():
    respostas = []
    for cid in ("c1", "c2", "c3"):
        publico, _ = webhook.montar_funil(
            {"id": cid, "autor": "fulana"}, "CIDADE",
            LEGENDA_BRASILIA)
        respostas.append(publico)
    assert len(set(respostas)) == 3
    for r in respostas:
        assert "nascer desigual" not in r
        assert "pesquisar comigo" in r and "direct" in r
        assert "http" not in r and "R$" not in r


def test_incognita_evita_formulacao_recente():
    primeira = webhook.incognita(LEGENDA_BRASILIA, "CIDADE",
                                 semente="c1")
    segunda = webhook.incognita(LEGENDA_BRASILIA, "CIDADE",
                                semente="c1", evitar=[primeira])
    assert segunda != primeira
    assert not comentaristas.mesma_formulacao(primeira, segunda)
