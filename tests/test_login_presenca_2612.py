"""Regressões de 26/12: login 4 campos, presença duplicada, deploy."""
import os
import sys



def test_dedupe_presenca_uma_vez_por_semana(tmp_path, monkeypatch):
    monkeypatch.setenv("PRESENCA_DEDUPE_PATH", str(tmp_path / "envios.json"))
    from novo import presenca
    assert presenca._dedupe_registrar("verificacao") is True
    assert presenca._dedupe_registrar("verificacao") is False


def test_login_aceita_um_campo_so():
    fonte = open(os.path.join(os.path.dirname(__file__), "..",
                              "novo", "servidor.py"),
                 encoding="utf-8").read()
    assert "not all(candidatas)" not in fonte
    assert 'candidatas = [c.strip() for c in candidatas if c.strip()]' in fonte


def test_vigia_nao_deploya_produzindo():
    fonte = open(os.path.join(os.path.dirname(__file__), "..", "vigia.sh"),
                 encoding="utf-8").read()
    assert "bot_produzindo" in fonte
    assert fonte.count("bot_produzindo; then") >= 2
