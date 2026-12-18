"""Pauta no painel: grava só séries da grade e lê de volta."""

import pauta


def test_gravar_filtra_serie_fora_da_grade(monkeypatch):
    guardado = {}
    monkeypatch.setattr(pauta.cofre, "gravar", lambda c, o, d: guardado.update(d) or True)
    monkeypatch.setattr(pauta.cofre, "ler", lambda *a, **k: guardado)
    pauta.gravar("2026-12-21", {"brasil": "tema", "inventada": "x", "guerra": "  "})
    assert pauta.ler()["roteiros"] == {"brasil": "tema"}
