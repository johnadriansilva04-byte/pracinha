import zap


def test_menu_abre_com_oi():
    zap.limpar_passo("5511999999999")
    resposta = zap.tratar("5511999999999", "oi")
    assert "1 mandar vídeo ou foto" in resposta


def test_caminho_do_video_ate_a_fila(monkeypatch):
    numero = "5511888888888"
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "_ler_inscritos", lambda: memoria, raising=False)
    monkeypatch.setattr(zap, "entradas", lambda: memoria)

    def gravar(itens):
        memoria[:] = [dict(item) for item in itens]

    monkeypatch.setattr(zap, "_gravar", gravar)
    monkeypatch.setattr(zap, "baixar_video", lambda midia: b"x" * 2048)
    monkeypatch.setattr(zap.posts, "subir_bytes", lambda nome, dados, tipo: nome)

    assert "1 mandar vídeo ou foto" in zap.tratar(numero, "oi")
    assert "vídeo ou foto" in zap.tratar(numero, "1").lower()
    assert "agora" in zap.tratar(numero, "1").lower()
    assert "manda o vídeo" in zap.tratar(numero, "2").lower()
    assert "legenda" in zap.receber_video(numero, "midia-1").lower()
    assert "série" in zap.tratar(numero, "2").lower()
    assert "nome" in zap.tratar(numero, "cinema").lower()
    recado = zap.tratar(numero, "pronto")
    assert "guardado" in recado.lower()
    assert memoria[0]["serie"] == "cinema"
    assert memoria[0]["roteiro"] == "pronto"
    assert memoria[0]["situacao"] == "na fila"


def test_serie_desconhecida_pede_de_novo():
    numero = "5511777777777"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/a.mp4", "roteiro": "pronto"})
    assert "não achei" in zap.tratar(numero, "novela").lower()


def test_dono_reconhecido_pelo_numero(monkeypatch):
    monkeypatch.setenv("CRIADOR_WHATSAPP", "5548999990000")
    assert zap.autorizado("5548999990000")
    assert not zap.autorizado("551133334444")


def test_comercial_esta_na_lista_e_aceita_com_acento(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    assert "Intervalo Comercial" in zap.lista_de_series()
    numero = "5511666666666"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/a.mp4", "roteiro": "pronto"})
    assert "nome" in zap.tratar(numero, "comercial").lower()
    assert "guardado" in zap.tratar(numero, "pronto").lower()
    assert memoria[0]["serie"] == "comercial"


def test_serie_com_acento_e_aceita(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    numero = "5511555555555"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/b.mp4", "roteiro": "pronto"})
    assert "nome" in zap.tratar(numero, "réplica").lower()
    assert "guardado" in zap.tratar(numero, "pronto").lower()
    assert memoria[0]["serie"] == "replica"


def test_recado_diz_o_horario_em_que_vai_ao_ar(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "2026-12-17T12:00:00")
    numero = "5511444444444"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/c.mp4", "roteiro": "pronto", "tamanho": 1024})
    zap.tratar(numero, "cinema")
    recado = zap.tratar(numero, "pronto")
    assert "Vai ao ar em 17/12 às 12:00" in recado
    assert memoria[0]["publica_em"] == "2026-12-17T12:00:00"


def test_sem_grade_avisa_proximo_livre(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "")
    numero = "5511333333333"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/d.mp4", "roteiro": "pronto"})
    zap.tratar(numero, "cinema")
    assert "próximo horário livre" in zap.tratar(numero, "pronto")


def test_video_seguinte_da_serie_nao_pergunta_a_serie(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "")
    numero = "5511222222222"
    zap.guardar_passo(numero, "legenda", {"arquivo": "videos/e.mp4", "serie_fixa": "guerra"})
    recado = zap.tratar(numero, "2")
    assert "caixa-do-dono/guerra/" in recado.lower()
    assert memoria[0]["serie"] == "guerra"
    # o bot não para: já pergunta se vem o próximo episódio ou se fecha a série
    assert "próximo vídeo" in recado.lower()
    assert zap.passo_de(numero)[0] == "fechar_serie"


def test_fechar_serie_aceita_mandar_mais_um(monkeypatch):
    numero = "5511111111111"
    zap.guardar_passo(numero, "fechar_serie", {"serie": "cinema"})
    recado = zap.tratar(numero, "1")
    assert "manda o próximo vídeo" in recado.lower()
    passo, dados = zap.passo_de(numero)
    assert passo == "video"
    assert dados["serie_fixa"] == "cinema"


def test_texto_solto_no_passo_do_video_nao_derruba_no_menu():
    numero = "5511999999999"
    zap.guardar_passo(numero, "video", {"quando": "agora"})
    recado = zap.tratar(numero, "1")
    assert "esperando o vídeo" in recado.lower()
    assert "mandar vídeo ou foto" not in recado
    assert zap.passo_de(numero)[0] == "video"


def test_texto_solto_no_passo_da_serie_repete_a_lista():
    numero = "5511888888888"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/f.mp4", "roteiro": "pronto"})
    recado = zap.tratar(numero, "tem outras?")
    assert recado.startswith("Não achei essa série")
    assert zap.passo_de(numero)[0] == "serie"


def test_opcao_de_audio_do_video_dispensa_roteiro(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "")
    numero = "5511777777777"
    zap.guardar_passo(numero, "legenda", {"arquivo": "videos/g.mp4"})
    recado = zap.tratar(numero, "3")
    assert "sem narração" in recado.lower()
    assert "Qual série?" in recado
    assert zap.passo_de(numero)[1]["roteiro"] == "audio"


def test_audio_em_serie_ja_escolhida(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "")
    numero = "5511666666666"
    zap.guardar_passo(numero, "legenda", {"arquivo": "videos/h.mp4", "serie_fixa": "comercial"})
    zap.tratar(numero, "3")
    assert memoria[0]["serie"] == "comercial"
    assert memoria[0]["roteiro"] == "audio"


def test_lote_de_fotos_vai_para_a_pasta_da_serie(monkeypatch):
    import fotos as banco

    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap.posts, "subir_bytes", lambda objeto, dados, tipo: objeto)
    guardados = {}

    def guardar(serie, temporarias, origem="camera"):
        guardados.update({"serie": serie, "quantas": len(temporarias), "origem": origem})
        return [{"arquivo": f"fotos/{serie}/a.jpg", "custo": 1}]

    monkeypatch.setattr(banco, "guardar", guardar)
    monkeypatch.setattr(banco, "resumo", lambda: "Banco de fotos: 1 foto(s) na série cinema.")

    numero = "5511000000001"
    zap.tratar(numero, "oi")
    assert "Vídeo ou foto?" in zap.tratar(numero, "1")
    zap.tratar(numero, "2")
    recado = zap.receber_foto(numero, "file1", baixar=lambda media: b"jpg" * 100)
    assert "Foto 1 recebida" in recado
    zap.receber_foto(numero, "file2", baixar=lambda media: b"jpg" * 100)
    assert "Qual série?" in zap.tratar(numero, "pronto")
    assert "câmera ou geradas por IA" in zap.tratar(numero, "cinema")
    final = zap.tratar(numero, "1")
    assert "caixa-do-dono/cinema/fotos" in final
    assert guardados == {"serie": "cinema", "quantas": 2, "origem": "camera"}


def test_fotos_de_ia_custam_mais(monkeypatch):
    import fotos as banco

    monkeypatch.setattr(zap.posts, "subir_bytes", lambda objeto, dados, tipo: objeto)
    monkeypatch.setattr(
        banco, "guardar", lambda serie, temporarias, origem="camera": [{"custo": banco.custo(origem)}]
    )
    monkeypatch.setattr(banco, "resumo", lambda: "Banco de fotos: 1 foto(s).")
    numero = "5511000000002"
    zap.guardar_passo(numero, "origem_foto", {"serie": "guerra", "fotos": ["fotos/entrada/x.jpg"]})
    recado = zap.tratar(numero, "2")
    assert "origem IA" in recado
    assert banco.custo("ia") > banco.custo("camera")


def test_depois_da_serie_ele_pede_o_nome(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "")
    monkeypatch.setattr(zap.entrada, "temporada_aberta", lambda serie: 3)
    numero = "5511555555555"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/z.mp4", "tamanho": 1024, "roteiro": "pronto"})
    recado = zap.tratar(numero, "comercial")
    assert "Como você quer chamar esta série?" in recado
    assert zap.passo_de(numero)[0] == "nome_serie"
    final = zap.tratar(numero, "A volta")
    assert memoria[0]["nome"] == "A volta"
    assert "comercial #3 · A volta" in final


def test_nome_da_serie_pode_ficar_vazio(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "")
    monkeypatch.setattr(zap.entrada, "temporada_aberta", lambda serie: 1)
    numero = "5511444444444"
    zap.guardar_passo(numero, "nome_serie", {"arquivo": "videos/w.mp4", "tamanho": 1024, "roteiro": "audio", "serie": "cinema"})
    final = zap.tratar(numero, "pronto")
    assert memoria[0]["nome"] == ""
    assert "cinema #1" in final


def test_fila_vazia_avisa(monkeypatch):
    monkeypatch.setattr(zap, "entradas", lambda: [])
    monkeypatch.setattr(zap, "_fila_do_motor", lambda: (0, 0))
    assert "nenhum vídeo na fila" in zap.resumo_fila().lower()


def test_promessa_antiga_nao_se_repete_no_mesmo_horario(monkeypatch):
    """Dois vídeos seguidos não podem prometer o mesmo dia e hora."""
    import posts

    prometidos = ["2026-12-17T07:00:00-03:00"]
    monkeypatch.setattr(zap.entrada, "todas", lambda: [{"id": "e1", "situacao": "cortado", "publica_em": prometidos[0]}])
    visto = {}

    def falso_livre(depois_de=None, reservados=None, serie="", dias_tomados=None):
        visto["reservados"] = set(reservados or set())
        return "2026-12-17T12:00:00-03:00"

    monkeypatch.setattr(posts, "proximo_horario_livre", falso_livre)
    assert zap.proximo_do_serie("cinema") == "2026-12-17T12:00:00-03:00"
    assert "2026-12-17T07:00:00-03:00" in visto["reservados"]


def test_fechar_serie_mostra_as_datas(monkeypatch):
    numero = "5511999999999"
    monkeypatch.setattr(zap.entrada, "fechar", lambda entrada_id: {"serie": "cinema", "temporada": 1})
    monkeypatch.setattr(
        zap, "calendario_da_serie", lambda serie: "1 · 18/12 às 02:00\n2 · 19/12 às 02:00"
    )
    zap.guardar_passo(numero, "fechar_serie", {"serie": "cinema", "entrada_id": "e1"})
    recado = zap.tratar(numero, "2")
    assert "18/12 às 02:00" in recado
    assert "19/12 às 02:00" in recado


def test_calendario_lista_um_episodio_por_dia(monkeypatch):
    import posts

    monkeypatch.setattr(
        posts,
        "fila",
        lambda: [
            {"id": "a", "serie": "cinema", "quando": "2026-12-18T02:00:00-03:00"},
            {"id": "b", "serie": "cinema", "quando": "2026-12-19T02:00:00-03:00"},
            {"id": "c", "serie": "guerra", "quando": "2026-12-18T18:00:00-03:00"},
        ],
    )
    linhas = zap.calendario_da_serie("cinema").splitlines()
    assert linhas == ["1 · 18/12 às 02:00", "2 · 19/12 às 02:00"]


def test_fluxo_da_foto_termina_em_post_na_fila(monkeypatch):
    """A foto não pode parar em "câmera ou IA": ela tem que virar post na fila."""
    import fotos
    import posts

    numero = "5511666666666"
    zap.limpar_passo(numero)
    monkeypatch.setattr(zap.posts, "subir_bytes", lambda nome, dados, tipo: nome)

    def guardar(serie, temporarias, origem="camera"):
        return [
            {"arquivo": f"fotos/{serie}/{i}.jpg", "link": f"https://cofre/{serie}/{i}.jpg",
             "serie": serie, "origem": origem, "custo": 1}
            for i in (1, 2)
        ]

    monkeypatch.setattr(fotos, "guardar", guardar)

    assert "vídeo ou foto" in zap.tratar(numero, "1").lower()
    assert "manda as fotos" in zap.tratar(numero, "2").lower()
    assert "foto 1 recebida" in zap.receber_foto(numero, "midia-1", baixar=lambda _: b"x" * 512).lower()
    assert "qual série" in zap.tratar(numero, "pronto").lower()
    assert "câmera" in zap.tratar(numero, "cinema").lower()
    pergunta = zap.tratar(numero, "1")
    assert "capa" in pergunta.lower()
    assert "legenda" in zap.tratar(numero, "2").lower()
    assert "escreve a legenda" in zap.tratar(numero, "1").lower()
    assert "agora" in zap.tratar(numero, "A polícia da eugenia em 1932.").lower()
    recado = zap.tratar(numero, "2")
    assert "marcado para" in recado.lower()

    fila = posts.fila()
    assert len(fila) == 1
    assert fila[0]["imagens"] == ["https://cofre/cinema/1.jpg", "https://cofre/cinema/2.jpg"]
    assert fila[0]["imagem"] == "https://cofre/cinema/1.jpg"
    assert "polícia" in fila[0]["legenda"].lower()


def test_foto_com_roteiro_pronto_usa_o_banco_da_serie(monkeypatch):
    import fotos
    import posts
    import roteiros

    numero = "5511555555555"
    zap.limpar_passo(numero)
    monkeypatch.setattr(zap.posts, "subir_bytes", lambda nome, dados, tipo: nome)
    monkeypatch.setattr(
        fotos, "guardar",
        lambda serie, temporarias, origem="camera": [
            {"arquivo": "fotos/guerra/1.jpg", "link": "https://cofre/guerra/1.jpg",
             "serie": serie, "origem": origem, "custo": 1}
        ],
    )
    monkeypatch.setattr(
        roteiros, "sortear",
        lambda serie: {"id": "r1", "serie": serie, "titulo": "A VOLTA",
                       "fala": "O pracinha voltou da Itália e ninguém sabia o nome dele."},
    )
    usado: list[str] = []
    monkeypatch.setattr(roteiros, "usar", lambda item_id, post_id="": usado.append(item_id))

    zap.tratar(numero, "oi")
    zap.tratar(numero, "1")
    zap.tratar(numero, "2")
    zap.receber_foto(numero, "midia-1", baixar=lambda _: b"x" * 512)
    zap.tratar(numero, "pronto")
    zap.tratar(numero, "guerra")
    zap.tratar(numero, "1")
    zap.tratar(numero, "2")
    resposta = zap.tratar(numero, "2")
    assert "legenda do roteiro" in resposta.lower()
    assert usado == ["r1"]

    zap.tratar(numero, "2")
    fila = posts.fila()
    assert len(fila) == 1
    assert "ninguém sabia o nome" in fila[0]["legenda"].lower()
    assert "imagens" not in fila[0]


def test_menu_mostra_a_fila_de_posts(monkeypatch):
    """O dono quer ver as próximas publicações, não só as de hoje."""
    numero = "5511444444444"
    zap.limpar_passo(numero)
    monkeypatch.setattr(
        zap.posts, "fila",
        lambda: [
            {"id": "1", "quando": "2026-12-17T15:00:00-03:00", "serie": "cinema", "legenda": "Episódio 7"},
            {"id": "2", "quando": "2026-12-18T12:00:00-03:00", "serie": "comercial", "legenda": "Vitrine"},
        ],
    )
    import datetime

    monkeypatch.setattr(zap.posts, "_agora", lambda: datetime.datetime(2026, 12, 17, 10, 0))
    zap.tratar(numero, "oi", com_botoes=True)
    recado = zap.tratar(numero, "2", com_botoes=True)
    assert "2 publicação(ões) na fila" in recado
    assert "17/12" in recado and "15:00 — cinema" in recado
    assert "18/12" in recado and "12:00 — comercial" in recado


def test_menu_o_que_sai_hoje_mostra_saida_e_o_que_vem(monkeypatch):
    numero = "5511333333333"
    zap.limpar_passo(numero)
    hoje = zap._agora()[:10]
    monkeypatch.setattr(
        zap.posts, "publicados",
        lambda: [{"serie": "eugenia", "publicado_em": f"{hoje}T02:01:42-03:00"}],
    )
    monkeypatch.setattr(
        zap.posts, "fila",
        lambda: [{"serie": "cinema", "quando": f"{hoje}T15:00:00-03:00"}],
    )
    zap.tratar(numero, "oi", com_botoes=True)
    recado = zap.do_dia()
    assert "Já saiu hoje" in recado and "eugenia" in recado
    assert "Ainda sai hoje" in recado and "cinema" in recado


def test_roteiro_escrito_vai_para_o_registro(monkeypatch):
    """Quem escolhe "escrever o roteiro" precisa escrever: antes a voz lia a palavra."""
    numero = "5511222222222"
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "_ler_inscritos", lambda: memoria, raising=False)
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    def gravar(itens):
        memoria[:] = [dict(item) for item in itens]

    monkeypatch.setattr(zap, "_gravar", gravar)
    monkeypatch.setattr(zap, "baixar_video", lambda midia: b"x" * 2048)
    monkeypatch.setattr(zap.posts, "subir_bytes", lambda nome, dados, tipo: nome)

    zap.limpar_passo(numero)
    zap.tratar(numero, "oi")
    zap.tratar(numero, "1")
    zap.tratar(numero, "1")
    zap.receber_video(numero, "midia-1")
    assert "escreve o roteiro" in zap.tratar(numero, "1").lower()
    texto = "O pracinha voltou da Itália e ninguém sabia o nome dele."
    assert "qual série" in zap.tratar(numero, texto).lower()
    zap.tratar(numero, "cinema")
    zap.tratar(numero, "pronto")
    assert memoria[0]["roteiro"] == texto


def test_roteiro_texto_aceita_roteiro_pronto(monkeypatch):
    numero = "5511111111111"
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    def gravar(itens):
        memoria[:] = [dict(item) for item in itens]

    monkeypatch.setattr(zap, "_gravar", gravar)
    monkeypatch.setattr(zap.posts, "subir_bytes", lambda nome, dados, tipo: nome)
    monkeypatch.setattr(zap, "baixar_video", lambda midia: b"x" * 1024)

    zap.limpar_passo(numero)
    zap.tratar(numero, "oi")
    zap.tratar(numero, "1")
    zap.tratar(numero, "1")
    zap.receber_video(numero, "midia-1")
    zap.tratar(numero, "1")
    zap.tratar(numero, "2")
    assert "como você quer chamar" in zap.tratar(numero, "guerra").lower()
    zap.tratar(numero, "pronto")
    assert memoria[0]["roteiro"] == "pronto"


def test_qualquer_palavra_abre_o_menu():
    """O dono escreve "opa", "e aí", o que vier: o bot abre o menu, não reclama."""
    for indice, texto in enumerate(("opa", "e aí doutor", "bom dia", "qualquer coisa")):
        numero = f"55117777777{indice:02d}"
        zap.limpar_passo(numero)
        recado = zap.tratar(numero, texto, com_botoes=True)
        assert "O que você quer" in recado
        assert zap.passo_de(numero)[0] == "menu"
        zap.limpar_passo(numero)


def test_botoes_poucos_e_todas_as_series(monkeypatch):
    import zap

    menu = zap.botoes_do_passo("menu")
    assert sum(len(linha) for linha in menu) <= 4
    grupos = zap.botoes_do_passo("serie", {})
    assert sum(len(linha) for linha in grupos) <= 4
    todas = set()
    for nome, _, _ in zap.GRUPOS:
        botoes = zap.botoes_do_passo("serie", {"grupo": nome})
        todas.update(
            botao["callback_data"].split(":", 1)[1]
            for linha in botoes
            for botao in linha
            if botao["callback_data"].startswith("serie:")
        )
    assert todas == set(zap.SERIES)
    assert "maquinas" in todas
    assert zap._serie_escolhida("serie:maquinas") == "maquinas"


def test_fluxo_da_serie_em_dois_toques(monkeypatch):
    import zap

    passos = {}
    monkeypatch.setattr(zap, "guardar_passo", lambda n, p, d=None: passos.update({n: (p, d or {})}))
    monkeypatch.setattr(zap, "passo_de", lambda n: passos.get(n))
    passos["dono"] = ("serie", {"arquivo": "caixa-do-dono/entrada/x.mp4", "roteiro": "pronto"})
    resposta = zap.tratar("dono", "grupo:noite", com_botoes=True)
    assert resposta == "Qual série?"
    assert passos["dono"][1]["grupo"] == "noite"
