"""Publicação nunca anexa capa arte gerada: sem capa legítima, sem cover."""

import asyncio

import capas
import publicacao


class Resposta:
    status_code = 200
    text = "{}"
    headers = {"content-type": "application/json"}

    def __init__(self, corpo):
        self._corpo = corpo

    def json(self):
        return self._corpo


class HttpFalso:
    def __init__(self):
        self.posts = []

    async def post(self, url, headers=None, data=None, timeout=None):
        self.posts.append(data or {})
        return Resposta({"id": "123", "status_code": "FINISHED"})

    async def get(self, url, headers=None, params=None, timeout=None):
        return Resposta({"status_code": "FINISHED"})


def _publicar(item, monkeypatch):
    monkeypatch.setattr(capas, "_ler", lambda: {"guerra:0": "https://x/posts/arte.jpg"})
    http = HttpFalso()
    asyncio.run(publicacao.publicar_post(item, http, "conta", "token"))
    return http.posts[0]


def test_sem_capa_publica_sem_cover(monkeypatch):
    dados = _publicar(
        {"imagem": "https://x/posts/motor-1.mp4", "legenda": "oi", "serie": "guerra"}, monkeypatch
    )
    assert "cover_url" not in dados


def test_capa_arte_de_fila_velha_e_recusada(monkeypatch):
    dados = _publicar(
        {
            "imagem": "https://x/posts/motor-1.mp4",
            "legenda": "oi",
            "serie": "guerra",
            "capa": "https://x/posts/arte.jpg",
        },
        monkeypatch,
    )
    assert "cover_url" not in dados


def test_capa_legitima_do_motor_vai_como_cover(monkeypatch):
    dados = _publicar(
        {
            "imagem": "https://x/posts/motor-1.mp4",
            "legenda": "oi",
            "serie": "guerra",
            "capa": "https://x/posts/motor-1-capa.jpg",
        },
        monkeypatch,
    )
    assert dados["cover_url"] == "https://x/posts/motor-1-capa.jpg"
