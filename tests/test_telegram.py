import telegram
import zap


def _memoria(monkeypatch):
    memoria: list[dict] = []
    monkeypatch.setattr(zap, "entradas", lambda: memoria)

    def gravar(itens):
        memoria[:] = [dict(item) for item in itens]

    monkeypatch.setattr(zap, "_gravar", gravar)
    monkeypatch.setattr(zap.posts, "subir_bytes", lambda nome, dados, tipo: nome)
    return memoria


def test_oi_abre_o_menu(monkeypatch):
    monkeypatch.setenv("TELEGRAM_DONO", "42")
    zap.limpar_passo("42")
    recado = telegram.tratar_mensagem({"chat": {"id": 42}, "text": "oi"})
    assert "1 publicar vídeo" in recado


def test_video_do_dono_entra_na_fila(monkeypatch):
    memoria = _memoria(monkeypatch)
    monkeypatch.setenv("TELEGRAM_DONO", "42")
    monkeypatch.setattr(telegram, "baixar", lambda file_id: b"v" * 4096)

    zap.guardar_passo("42", "video", {"quando": "fila"})
    recado = telegram.tratar_mensagem(
        {"chat": {"id": 42}, "video": {"file_id": "abc"}, "caption": "da guerra"}
    )
    assert "legenda" in recado.lower()

    assert "série" in telegram.tratar_mensagem({"chat": {"id": 42}, "text": "2"}).lower()
    assert "nome" in telegram.tratar_mensagem({"chat": {"id": 42}, "text": "guerra"}).lower()
    fim = telegram.tratar_mensagem({"chat": {"id": 42}, "text": "A volta"})
    assert "guardado" in fim.lower()
    assert memoria[0]["nome"] == "A volta"
    assert memoria[0]["serie"] == "guerra"
    assert memoria[0]["roteiro"] == "pronto"
    assert memoria[0]["legenda"] == "da guerra"


def test_documento_de_video_tambem_vale(monkeypatch):
    memoria = _memoria(monkeypatch)
    monkeypatch.setenv("TELEGRAM_DONO", "7")
    monkeypatch.setattr(telegram, "baixar", lambda file_id: b"v" * 1024)
    recado = telegram.tratar_mensagem(
        {"chat": {"id": 7}, "document": {"file_id": "doc1", "mime_type": "video/mp4"}}
    )
    assert "legenda" in recado.lower()
    assert memoria == []


def test_chat_de_fora_nao_comanda(monkeypatch):
    monkeypatch.setenv("TELEGRAM_DONO", "42")
    assert telegram.tratar_mensagem({"chat": {"id": 99}, "text": "oi"}) is None


def test_sem_token_nao_responde(monkeypatch):
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    assert telegram.enviar("42", "oi") is False


def test_update_repetido_do_telegram_nao_responde_duas_vezes(monkeypatch):
    guardados: list[dict] = []
    monkeypatch.setattr(telegram.posts, "_ler_de", lambda objeto, arquivo: list(guardados))
    monkeypatch.setattr(
        telegram.posts, "_gravar_em", lambda objeto, arquivo, itens: guardados.__setitem__(slice(None), itens)
    )
    assert telegram.primeira_vez(987654) is True
    assert telegram.primeira_vez(987654) is False
    assert telegram.primeira_vez(987655) is True
    assert len(guardados) == 2


def test_lista_de_vistos_nao_cresce_sem_fim(monkeypatch):
    guardados: list[dict] = []
    monkeypatch.setattr(telegram.posts, "_ler_de", lambda objeto, arquivo: list(guardados))
    monkeypatch.setattr(
        telegram.posts, "_gravar_em", lambda objeto, arquivo, itens: guardados.__setitem__(slice(None), itens)
    )
    for i in range(450):
        telegram.primeira_vez(i)
    assert len(guardados) <= 400
