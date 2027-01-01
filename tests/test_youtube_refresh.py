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
