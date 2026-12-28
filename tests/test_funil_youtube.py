"""Funil de comentários do YouTube: gatilhos e resposta."""
import novo.funil_youtube as fy


def test_vitrine_pela_palavra():
    tipo, link = fy.classificar("VITRINE")
    assert tipo == "vitrine"
    assert "collshp" in link


def test_vitrine_por_categoria():
    tipo, _ = fy.classificar("quero ver as roupas da vitrine")
    assert tipo == "vitrine"


def test_produto_pelo_catalogo():
    tipo, link = fy.classificar("quanto custa o código?")
    assert tipo == "produto"
    assert link == ""


def test_intencao_de_compra_generica():
    tipo, _ = fy.classificar("quero comprar, como faço?")
    assert tipo == "produto"


def test_comentario_comum_nao_e_funil():
    tipo, link = fy.classificar("que vídeo massa, parabéns!")
    assert tipo == ""
    assert link == ""


def test_resposta_produto_direciona_instagram():
    texto = fy.resposta_para("produto")
    assert "instagram" in texto.lower() or "@" in texto
    assert "http" not in texto  # checkout não sai em comentário


def test_resposta_publica_nao_vende_pergunta_segue_direct():
    # Regra do dono 26/12/2026, todas as séries: pergunta do tema
    # + seguir + chamar no direct; oferta/link/preço só no direct.
    for tipo in ("vitrine", "curso", "ebook", "produto", "cta", ""):
        texto = fy.resposta_para(tipo, "https://loja.exemplo/x")
        assert "?" in texto and "Segue" in texto
        assert "direct" in texto.lower()
        assert "http" not in texto and "R$" not in texto
    texto = fy.resposta_para("cta", palavra="BRASIL")
    assert "Brasil" in texto  # pergunta específica da série


def test_loja_youtube_sem_url_morta_perfil_e_direct():
    # Link em comentário de Shorts não clica: caminho é perfil do
    # canal ou direct do Instagram com a palavra LOJA.
    texto = fy.resposta_para("vitrine", "https://collshp.com/x",
                             palavra="LOJA")
    assert "http" not in texto and "collshp" not in texto
    assert "perfil do canal" in texto
    assert "direct" in texto.lower() and "LOJA" in texto
    saida = fy._fechar_resposta("Boa escolha, esse resolve mesmo?",
                                "vitrine", "https://collshp.com/x",
                                palavra="LOJA")
    assert "http" not in saida and "perfil do canal" in saida


def test_cerebro_que_vende_em_publico_e_descartado():
    saida = fy._fechar_resposta(
        "Compra o Método por R$ 49,99 aqui: https://pracinha.online/metodo",
        "ebook", "https://pracinha.online/metodo")
    assert "http" not in saida and "R$" not in saida
    assert "?" in saida and "direct" in saida.lower()


def test_responder_usa_id_do_comentario_nao_do_thread(monkeypatch):
    """20/12: comments.insert com thread_id devolvia HTTP 400 e o
    comentário do YouTube ficava sem resposta para sempre."""
    from types import SimpleNamespace
    import novo.funil_youtube as fy

    chamadas = []
    monkeypatch.setattr(fy.youtube, "autorizado", lambda: True)
    monkeypatch.setattr(fy.youtube, "comentarios", lambda maximo=30: [{
        "thread_id": "THREAD123",
        "comentario_id": "COMMENT456",
        "video_id": "",
        "autor": "fan",
        "texto": "quero comprar",
        "quando": "2026-12-24T10:00:00Z",
        "respondeu": False,
    }])
    monkeypatch.setattr(fy.youtube, "responder",
                        lambda cid, texto: chamadas.append(cid) or "ok")
    monkeypatch.setattr(fy, "classificar",
                        lambda t: ("produto", ""))
    monkeypatch.setattr(fy, "_responder_texto",
                        lambda *a, **k: f"oi {a[1] if len(a) > 1 else ''}")
    monkeypatch.setattr(fy.cofre, "ler", lambda *a, **k: {})
    monkeypatch.setattr(fy.cofre, "gravar", lambda *a, **k: None)

    cfg = SimpleNamespace(posts_bucket="docs")
    fila = SimpleNamespace(publicados=lambda: [])
    registro = SimpleNamespace(gravar=lambda *a, **k: None)
    funil = fy.FunilYoutube(cfg, fila, registro)
    resumo = funil.varrer()
    assert chamadas == ["COMMENT456"]
    assert resumo["respondidos"] == 1


def test_fecho_garante_direct_quando_cerebro_esquece():
    """26/12: comentário com CÓDIGO recebeu só concordância
    genérica, sem direct nem oferta. O fecho é do código."""
    saida = fy._fechar_resposta(
        "A Ada foi apagada da história por ser mulher.",
        "produto", "")
    assert "@el_john_john04" in saida
    assert "direct" in saida.lower()


def test_frase_fraca_cai_na_resposta_de_funil():
    saida = fy._fechar_resposta(
        "Concordo plenamente, é um tema importante. "
        "Posso te ajudar a encontrar informações.",
        "produto", "")
    assert "concordo plenamente" not in saida.lower()
    assert "@el_john_john04" in saida


def test_sem_bullet_e_sem_duplicar_fecho():
    saida = fy._fechar_resposta(
        "- Brasília nasceu torta e segue torta.\n"
        "- Me chama no direct do Instagram @el_john_john04.",
        "", "")
    assert "-" not in saida.split(".")[0]
    assert saida.lower().count("direct") == 1


LEGENDA_BRASILIA = (
    "Brasília construída no cerrado\n\nBrasília nasceu no meio do "
    "cerrado. O desenho era moderno, mas quem construiu veio de "
    "longe e morou em acampamento improvisado. Me diz: uma cidade "
    "pode ser planejada no papel e ainda nascer desigual? Comenta "
    "a palavra CIDADE que eu te mando o resto no direct.")


def test_incognita_do_episodio_nao_generica():
    # 26/12: comentou CORRUPÇÃO no Brasília -> incógnita NOVA
    # daquele vídeo, sem repetir a legenda, pesquisar junto.
    texto = fy.resposta_para("cta", palavra="CIDADE",
                             legenda=LEGENDA_BRASILIA)
    assert "nascer desigual" not in texto
    assert "Brasília" in texto
    assert "pesquisar comigo" in texto and "direct" in texto
    assert "http" not in texto and "R$" not in texto
