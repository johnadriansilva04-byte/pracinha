"""Painel na raiz: nunca mais tela branca dizendo true."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import painel

SERIES = [("brasil", "BRASIL", "07:00"),
          ("comercial", "COMERCIAL", "15:00")]


def test_rotas():
    assert painel.rota("/") == "painel"
    assert painel.rota("/painel") == "painel"
    assert painel.rota("/painel/") == "painel"
    assert painel.rota("/healthz") == "healthz"
    assert painel.rota("/estado") == "estado"
    assert painel.rota("/webhook") == "webhook"
    assert painel.rota("/qualquer-coisa") is None


def test_pagina_e_painel_nao_json():
    fila = [{"serie": "comercial", "quando": "2026-12-20T15:00:00-03:00",
             "tema": "Pracinha quer ser adotado", "status": "fila",
             "capa": "https://exemplo/capa.jpg",
             "imagem": "https://exemplo/video.mp4"}]
    vagas = [{"serie": "comercial", "nome": "COMERCIAL",
              "quando": "2026-12-20T15:00:00-03:00"}]
    pagina = painel.pagina(
        {"ok": True, "ultima_volta": "2026-12-20T12:05:13-03:00",
         "ultimo_erro": ""},
        fila, vagas, SERIES, svg="<svg></svg>")
    assert pagina.startswith("<!DOCTYPE html>")
    assert "PRACINHA" in pagina
    assert "PRÓXIMO VÍDEO" in pagina
    assert "Pracinha quer ser adotado" in pagina
    assert "FILA PRONTA (1)" in pagina
    assert "BRASIL" in pagina and "07:00" in pagina


def test_pagina_escapa_tema():
    fila = [{"serie": "brasil", "quando": "2026-12-21T07:00:00-03:00",
             "tema": "<script>alert(1)</script>", "status": "fila"}]
    pagina = painel.pagina({"ok": True}, fila, [], SERIES)
    assert "<script>alert(1)</script>" not in pagina
    assert "&lt;script&gt;" in pagina
