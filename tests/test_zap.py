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


def test_fila_vazia_avisa():
    assert "vazia" in zap.resumo_fila().lower()
