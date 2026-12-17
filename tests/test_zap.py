import zap


def test_menu_abre_com_oi():
    zap.limpar_passo("5511999999999")
    resposta = zap.tratar("5511999999999", "oi")
    assert "1 publicar vídeo" in resposta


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

    assert "1 publicar" in zap.tratar(numero, "oi")
    assert "vídeo ou foto" in zap.tratar(numero, "1").lower()
    assert "agora" in zap.tratar(numero, "1").lower()
    assert "manda o vídeo" in zap.tratar(numero, "2").lower()
    assert "legenda" in zap.receber_video(numero, "midia-1").lower()
    assert "série" in zap.tratar(numero, "2").lower()
    recado = zap.tratar(numero, "cinema")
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
    assert "comercial" in zap.lista_de_series()
    numero = "5511666666666"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/a.mp4", "roteiro": "pronto"})
    assert "guardado" in zap.tratar(numero, "comercial").lower()
    assert memoria[0]["serie"] == "comercial"


def test_serie_com_acento_e_aceita(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    numero = "5511555555555"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/b.mp4", "roteiro": "pronto"})
    assert "guardado" in zap.tratar(numero, "réplica").lower()
    assert memoria[0]["serie"] == "replica"


def test_recado_diz_o_horario_em_que_vai_ao_ar(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "2026-12-17T12:00:00")
    numero = "5511444444444"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/c.mp4", "roteiro": "pronto", "tamanho": 1024})
    recado = zap.tratar(numero, "cinema")
    assert "Vai ao ar em 17/12 às 12:00" in recado
    assert memoria[0]["publica_em"] == "2026-12-17T12:00:00"


def test_sem_grade_avisa_proximo_livre(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "")
    numero = "5511333333333"
    zap.guardar_passo(numero, "serie", {"arquivo": "videos/d.mp4", "roteiro": "pronto"})
    assert "próximo horário livre" in zap.tratar(numero, "cinema")


def test_video_seguinte_da_serie_nao_pergunta_a_serie(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)
    monkeypatch.setattr(zap, "_gravar", lambda itens: memoria.extend(itens))
    monkeypatch.setattr(zap, "proximo_do_serie", lambda serie: "")
    numero = "5511222222222"
    zap.guardar_passo(numero, "legenda", {"arquivo": "videos/e.mp4", "serie_fixa": "guerra"})
    recado = zap.tratar(numero, "2")
    assert "guardado na série guerra" in recado.lower()
    assert memoria[0]["serie"] == "guerra"
    assert zap.passo_de(numero) is None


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
    assert "publicar vídeo" not in recado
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
    assert "na pasta da série cinema" in final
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


def test_fila_vazia_avisa(monkeypatch):
    monkeypatch.setattr(zap, "entradas", lambda: [])
    assert "vazia" in zap.resumo_fila().lower()
