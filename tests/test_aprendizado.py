"""Aprendizado: métrica, pauta de comentário e relatório semanal."""

import aprendizado


def test_serie_que_bombou_soma_alcance():
    metricas = [{"serie": "cinema", "alcance": 100}, {"serie": "guerra", "alcance": 50}, {"serie": "cinema", "alcance": 80}]
    assert aprendizado.serie_que_bombou(metricas) == "cinema"


def test_pauta_so_pergunta_e_pedido():
    comentarios = [{"texto": "muito bom"}, {"texto": "explica melhor a eugenia burocratica?"}, {"texto": "faz um video sobre o registro civil"}]
    pautas = aprendizado.pauta_dos_comentarios(comentarios)
    assert len(pautas) == 2


def test_relatorio_semanal_texto_curto():
    texto = aprendizado.relatorio_semanal(12, [{"serie": "maquinas", "alcance": 900}], [])
    assert "Publicados: 12" in texto and "maquinas" in texto
