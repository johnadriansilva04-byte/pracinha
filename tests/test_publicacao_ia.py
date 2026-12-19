"""Toda publicação declara IA só pelo botão: rótulo is_ai_generated.

Regra da Meta: vídeo/áudio realista feito ou alterado com IA sem rótulo perde
recomendação. Nenhum caminho (reels, foto, carrossel, Página) sai sem o
rótulo — e nenhum leva frase de IA na legenda (ordem do dono).
"""

import asyncio

import publicacao


class Resposta:
    headers = {"content-type": "application/json"}

    def __init__(self, corpo, status_code=200):
        self._corpo = corpo
        self.status_code = status_code
        self.text = "{}"

    def json(self):
        return self._corpo


class HttpFalso:
    def __init__(self, recusa_rotulo=False):
        self.posts = []
        self.recusa_rotulo = recusa_rotulo

    async def post(self, url, headers=None, data=None, timeout=None):
        self.posts.append((url, data or {}))
        if self.recusa_rotulo and (data or {}).get("is_ai_generated"):
            return Resposta({}, status_code=400)
        return Resposta({"id": "123", "status_code": "FINISHED"})

    async def get(self, url, headers=None, params=None, timeout=None):
        return Resposta({"status_code": "FINISHED"})


def test_reels_sai_com_rotulo_e_legenda_sem_frase_de_ia():
    http = HttpFalso()
    asyncio.run(
        publicacao.publicar_post(
            {"imagem": "https://x/posts/motor-1.mp4", "legenda": "oi\n\nComenta GUERRA", "serie": "guerra"},
            http, "conta", "token",
        )
    )
    dados = http.posts[0][1]
    assert dados["is_ai_generated"] == "true"
    assert dados["caption"] == "oi\n\nComenta GUERRA"
    assert "feito com ia" not in dados["caption"].lower()


def test_foto_e_carrossel_declaram_no_pai_nao_no_filho():
    http = HttpFalso()
    asyncio.run(
        publicacao.publicar_post(
            {"imagem": "https://x/a.jpg", "imagens": ["https://x/a.jpg", "https://x/b.jpg"], "legenda": "oi"},
            http, "conta", "token",
        )
    )
    filhos = [d for _, d in http.posts if d.get("is_carousel_item")]
    pai = [d for _, d in http.posts if d.get("media_type") == "CAROUSEL"][0]
    assert all("is_ai_generated" not in d for d in filhos)
    assert pai["is_ai_generated"] == "true"
    assert pai["caption"] == "oi"
    assert "feito com ia" not in pai["caption"].lower()


def test_pagina_declara_e_repete_sem_rotulo_se_endpoint_recusar():
    http = HttpFalso(recusa_rotulo=True)
    asyncio.run(
        publicacao.publicar_na_pagina(
            {"imagem": "https://x/posts/motor-1.mp4", "legenda": "oi"}, http, "pagina", "token"
        )
    )
    assert http.posts[0][1]["is_ai_generated"] == "true"
    assert "is_ai_generated" not in http.posts[1][1]
    assert http.posts[1][1]["description"] == "oi"
    assert "feito com ia" not in http.posts[1][1]["description"].lower()


def test_sem_frase_de_ia_no_codigo_nem_na_legenda_longa():
    assert not hasattr(publicacao, "DECLARACAO_IA")
    assert not hasattr(publicacao, "legenda_declarada")
    http = HttpFalso()
    asyncio.run(
        publicacao.publicar_post(
            {"imagem": "https://x/posts/motor-1.mp4", "legenda": "x" * 5000, "serie": "guerra"},
            http, "conta", "token",
        )
    )
    dados = http.posts[0][1]
    assert dados["is_ai_generated"] == "true"
    assert len(dados["caption"]) == 2200
    assert "feito com ia" not in dados["caption"].lower()
