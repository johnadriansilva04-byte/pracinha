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


def test_grade_nao_rele_cofre_por_dia_nem_por_serie(monkeypatch):
    """proximos_slots/nivel chamam do_dia varias vezes: atribuir tem cache curto.

    Sem cache, cada do_dia relia questoes.json por serie no cofre e o
    /painel/estoque travava o bot inteiro por minutos (healthz morto).
    """
    import estoque
    import grade
    import temporada
    import votos

    monkeypatch.setattr(grade, "_MAPA", {"07:00": "brasil", "09:00": "questao",
                                         "15:00": "cinema", "18:00": "guerra", "02:00": "replica"})
    monkeypatch.setattr(grade, "_ATRIBUICAO", None)
    leituras = []
    monkeypatch.setattr(temporada, "total", lambda nome: leituras.append(nome) or 10)
    monkeypatch.setattr(temporada, "acabou", lambda nome: False)
    monkeypatch.setattr(votos, "placar", lambda: leituras.append("votos") or [])
    slots = estoque.proximos_slots()
    assert len(slots) == 25
    estoque.nivel()
    estoque.nivel("guerra")
    # uma atribuicao so, nao uma por dia/serie
    assert len(leituras) <= 20, leituras
