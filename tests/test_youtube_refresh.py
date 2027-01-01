"""401 no YouTube força um refresh e repete uma vez só."""
import io
import pathlib
import sys
import urllib.error

sys.path.insert(0, str(pathlib.Path(__file__).parents[1]))
from novo import youtube


def _erro401():
    return urllib.error.HTTPError(
        "https://x", 401, "Unauthorized", {},
        io.BytesIO(b'{"error":"unauthorized"}'))


class _Resp:
    def __enter__(self):
        return self

    def __exit__(self, *a):
        return False

    def read(self):
        return b'{"items": []}'


def test_401_forca_refresh_e_repete(monkeypatch):
    tokens = []
    monkeypatch.setattr(
        youtube, "_access_token",
        lambda forcar=False: tokens.append(forcar) or (
            "novo" if forcar else "velho"))
    chamadas = []

    def urlopen(req, timeout=30):
        chamadas.append(req.headers.get("Authorization"))
        if len(chamadas) == 1:
            raise _erro401()
        return _Resp()

    monkeypatch.setattr(youtube.urllib.request, "urlopen", urlopen)
    assert youtube._get_api("commentThreads", {"part": "snippet"}) == {
        "items": []}
    assert tokens == [False, True]
    assert chamadas == ["Bearer velho", "Bearer novo"]


def test_401_persistente_mostra_detalhe(monkeypatch):
    monkeypatch.setattr(youtube, "_access_token",
                        lambda forcar=False: "tok")
    monkeypatch.setattr(
        youtube.urllib.request, "urlopen",
        lambda req, timeout=30: (_ for _ in ()).throw(_erro401()))
    try:
        youtube._get_api("commentThreads", {"part": "snippet"})
        raise AssertionError("devia levantar")
    except RuntimeError as exc:
        assert "401" in str(exc) and "unauthorized" in str(exc)


def _erro_token(erro, descricao):
    corpo = ('{"error": "%s", "error_description": "%s"}'
             % (erro, descricao)).encode()
    return urllib.error.HTTPError(
        "https://oauth2.googleapis.com/token", 401, "Unauthorized",
        {}, io.BytesIO(corpo))


def test_env_com_aspas_limpa(monkeypatch):
    monkeypatch.setenv(
        "YOUTUBE_CLIENT_ID",
        '"123-abc.apps.googleusercontent.com"')
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", " 'segredo' ")
    assert youtube._client_id() == \
        "123-abc.apps.googleusercontent.com"
    assert youtube._client_secret() == "segredo"


def test_invalid_client_nao_repete_refresh_e_explica(monkeypatch):
    # 01/01/2027: refresh voltou invalid_client e o erro saia como
    # "401 apos refresh", repetindo o refresh e sugerindo
    # reautorizar -- que nao resolve com cliente invalido.
    monkeypatch.setenv(
        "YOUTUBE_CLIENT_ID", "123-abc.apps.googleusercontent.com")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "segredo")
    monkeypatch.setattr(
        youtube, "_tokens",
        lambda: {"refresh_token": "refresh-de-teste"})
    chamadas = []

    def urlopen(req, timeout=30):
        chamadas.append(req.full_url)
        raise _erro_token("invalid_client",
                          "The OAuth client was not found.")

    monkeypatch.setattr(youtube.urllib.request, "urlopen", urlopen)
    try:
        youtube._get_api("commentThreads", {"part": "snippet"})
        raise AssertionError("devia levantar")
    except RuntimeError as exc:
        texto = str(exc)
        assert "invalid_client" in texto
        assert "reautorizar nao resolve" in texto
        assert "segredo" not in texto
        assert "refresh-de-teste" not in texto
    assert len(chamadas) == 1


def test_invalid_grant_pede_reautorizar(monkeypatch):
    monkeypatch.setenv(
        "YOUTUBE_CLIENT_ID", "123-abc.apps.googleusercontent.com")
    monkeypatch.setenv("YOUTUBE_CLIENT_SECRET", "segredo")
    monkeypatch.setattr(
        youtube, "_tokens",
        lambda: {"refresh_token": "refresh-de-teste"})
    monkeypatch.setattr(
        youtube.urllib.request, "urlopen",
        lambda req, timeout=30: (_ for _ in ()).throw(
            _erro_token("invalid_grant", "Token has been revoked.")))
    try:
        youtube._access_token(forcar=True)
        raise AssertionError("devia levantar")
    except RuntimeError as exc:
        assert "invalid_grant" in str(exc)
        assert "/youtube/auth" in str(exc)
