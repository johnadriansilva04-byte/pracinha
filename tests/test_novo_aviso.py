"""Aviso de publicação: uma vez só, com recibo, sem derrubar nada."""
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from novo import aviso  # noqa: E402

ITEM = {"id": "brasil-2026-12-20-0700", "serie": "brasil",
        "tema": "Rio Cupari", "canais_ok": ["instagram", "pagina"],
        "quando": "2026-12-20T07:00:00-03:00", "legenda": "Gancho"}


def _configurar(monkeypatch):
    monkeypatch.setenv("TELEGRAM_TOKEN", "token-de-teste")
    monkeypatch.setenv("TELEGRAM_DONO", "123")


def test_avisa_uma_vez_com_recibo(monkeypatch):
    _configurar(monkeypatch)
    enviados = []
    recibo, erro = aviso.avisar_publicado(
        dict(ITEM), enviar=lambda t: enviados.append(t) or "42")
    assert (recibo, erro) == ("42", "")
    assert "brasil" in enviados[0] and "Rio Cupari" in enviados[0]
    # já avisado: chave confere antes de repetir (Lei 1)
    recibo2, erro2 = aviso.avisar_publicado(
        {**ITEM, "aviso_telegram": "42"},
        enviar=lambda t: enviados.append(t) or "43")
    assert (recibo2, erro2) == ("42", "")
    assert len(enviados) == 1


def test_sem_configuracao_erro_alto_sem_excecao(monkeypatch):
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_DONO", raising=False)
    recibo, erro = aviso.avisar_publicado(dict(ITEM))
    assert recibo == "" and "TELEGRAM" in erro


def test_falha_de_rede_nao_levanta(monkeypatch):
    _configurar(monkeypatch)

    def quebra(texto):
        raise TimeoutError("tempo esgotado")

    recibo, erro = aviso.avisar_publicado(dict(ITEM), enviar=quebra)
    assert recibo == "" and "falhou" in erro
