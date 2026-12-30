"""Upload do YouTube: conexão que cai no meio do bloco não perde o envio."""
import email.message
import io
import json
import os
import sys
import urllib.error

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import youtube  # noqa: E402


class Resposta:
    def __init__(self, corpo=b"", status=200, cabecalhos=None):
        self.corpo = corpo
        self.status = status
        self.headers = cabecalhos or {}

    def read(self, *a):
        return self.corpo

    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False


def _erro_308(range_):
    cabecalhos = email.message.Message()
    if range_:
        cabecalhos["Range"] = range_
    return urllib.error.HTTPError("https://upload", 308, "resume", cabecalhos,
                                  io.BytesIO(b""))


def test_queda_no_meio_retoma_de_onde_parou(monkeypatch):
    video = b"x" * (2 * youtube.BLOCO_UPLOAD + 100)
    enviados = []

    def falso_urlopen(req, timeout=None):
        faixa = next((v for k, v in req.headers.items()
                      if k.lower() == "content-range"), "")
        if not req.data:
            # pergunta de retomada: o servidor tem o primeiro bloco
            raise _erro_308(f"bytes=0-{youtube.BLOCO_UPLOAD - 1}")
        if faixa.startswith(f"bytes {youtube.BLOCO_UPLOAD}-") and \
                len(enviados) == 1:
            enviados.append("queda")
            raise ConnectionResetError("Broken pipe")
        enviados.append(faixa)
        fim = int(faixa.split("-")[-1].split("/")[0])
        if fim == len(video) - 1:
            return Resposta(json.dumps({"id": "abc123"}).encode())
        return Resposta(b"")

    monkeypatch.setattr(youtube.urllib.request, "urlopen", falso_urlopen)
    monkeypatch.setattr(youtube.time, "sleep", lambda s: None)

    assert youtube._enviar_blocos("https://upload", video, "token") == {
        "id": "abc123"}
    # Nenhum byte repetido nem pulado: o bloco que caiu foi reenviado do
    # mesmo ponto, e o último fechou o arquivo.
    assert enviados[1] == "queda"
    assert enviados[0].startswith("bytes 0-")
    assert enviados[2].startswith(f"bytes {youtube.BLOCO_UPLOAD}-")
    assert enviados[3].endswith(f"/{len(video)}")
    assert enviados[3].split("-")[-1].split("/")[0] == str(len(video) - 1)


def test_resposta_perdida_do_ultimo_bloco_nao_reenvia(monkeypatch):
    """O servidor já tem tudo: a pergunta de retomada devolve o vídeo."""
    video = b"y" * 10
    pronto = {"id": "final1"}
    chamadas = {"n": 0}

    def falso_urlopen(req, timeout=None):
        chamadas["n"] += 1
        if req.data in (b"", None):
            return Resposta(json.dumps(pronto).encode())
        raise ConnectionResetError("Broken pipe")

    monkeypatch.setattr(youtube.urllib.request, "urlopen", falso_urlopen)
    monkeypatch.setattr(youtube.time, "sleep", lambda s: None)

    assert youtube._enviar_blocos("https://upload", video, "token") == pronto
    assert chamadas["n"] == 2


def test_upload_declara_rotulo_ia(monkeypatch):
    capturado = {}
    monkeypatch.setattr(youtube, "_access_token", lambda: "token")
    monkeypatch.setattr(youtube, "_baixar_video", lambda url: b"video")
    def sessao(token, tamanho, metadados):
        capturado.update(metadados)
        return "https://upload"
    monkeypatch.setattr(youtube, "_sessao_resumivel", sessao)
    monkeypatch.setattr(youtube, "_enviar_blocos",
                        lambda uri, video, token: {"id": "abc"})
    assert youtube.publicar("https://x/v.mp4", "t", "d").endswith("abc")
    assert capturado["status"]["containsSyntheticMedia"] is True
