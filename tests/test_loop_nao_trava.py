"""O bot sumia de fora por minutos: trabalho sincrono lento no loop.

Escolher noticia relia o cofre por manchete (15s cada) dentro de
funcao async; healthz, painel e webhook congelavam junto.
"""
import questao


def test_escolher_noticia_le_memoria_uma_vez(monkeypatch):
    leituras = []
    monkeypatch.setattr(questao, "_noticias", lambda: [
        {"titulo": "a", "link": "usado", "resumo": ""},
        {"titulo": "b", "link": "novo", "resumo": ""},
    ])
    monkeypatch.setattr(questao, "_memoria",
                        lambda: leituras.append(1) or {"links": ["usado"]})
    escolhida = questao._escolher_noticia()
    assert escolhida["link"] == "novo"
    assert len(leituras) == 1
