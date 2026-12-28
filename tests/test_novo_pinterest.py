"""Pinterest: token sem boards:write sai da grade, não prende episódio.

27/12: reautorização antes do deploy do escopo novo deixou o token
sem boards:write; cada episódio tentava de novo e ficava preso na
fila com 401, mesmo já publicado nos outros canais.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import pinterest  # noqa: E402


def _cofre(monkeypatch, dados):
    guardado = dict(dados)
    monkeypatch.setattr(pinterest, "_tokens", lambda: dict(guardado))
    monkeypatch.setattr(pinterest, "_gravar_tokens",
                        lambda novos: (guardado.clear(), guardado.update(novos)))
    return guardado


def test_token_sem_boards_write_nao_e_autorizado(monkeypatch):
    _cofre(monkeypatch, {"refresh_token": "r",
                         "scope": "boards:read,pins:read,pins:write"})
    assert pinterest.precisa_reautorizar()
    assert not pinterest.autorizado()


def test_token_com_escopo_completo_e_autorizado(monkeypatch):
    _cofre(monkeypatch, {"refresh_token": "r", "scope": pinterest.ESCOPO})
    assert not pinterest.precisa_reautorizar()
    assert pinterest.autorizado()


def test_401_de_escopo_marca_token_pra_sair_da_grade(monkeypatch):
    guardado = _cofre(monkeypatch, {"refresh_token": "r"})

    class Resp:
        status_code = 401
        text = '{"code": 3, "message": "missing scope boards:write"}'
        content = b"x"

    monkeypatch.setattr(pinterest.httpx, "request",
                        lambda *a, **k: Resp())
    try:
        pinterest._api("POST", "/pins", "token", {})
        raise AssertionError("devia levantar")
    except RuntimeError as exc:
        assert "/pinterest/auth" in str(exc)
    assert guardado.get("escopo_insuficiente")
    assert not pinterest.autorizado()


def test_trocar_codigo_sem_escopo_nao_grava_token_torto(monkeypatch):
    guardado = _cofre(monkeypatch, {"refresh_token": "velho"})
    monkeypatch.setattr(pinterest, "_token_request", lambda dados: {
        "refresh_token": "novo", "access_token": "a",
        "scope": "boards:read,pins:read,pins:write"})
    assert not pinterest.trocar_codigo("code")
    assert guardado["refresh_token"] == "velho"


def test_trocar_codigo_com_escopo_limpa_a_marca(monkeypatch):
    guardado = _cofre(monkeypatch, {"refresh_token": "velho",
                                    "escopo_insuficiente": True})
    monkeypatch.setattr(pinterest, "_token_request", lambda dados: {
        "refresh_token": "novo", "access_token": "a",
        "expires_in": 2592000, "scope": pinterest.ESCOPO})
    assert pinterest.trocar_codigo("code")
    assert guardado["refresh_token"] == "novo"
    assert not guardado.get("escopo_insuficiente")
    assert pinterest.autorizado()
