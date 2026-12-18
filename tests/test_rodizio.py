"""Fim de temporada: dez episódios, tema novo, mesmo horário."""

import rodizio
import temporada


def test_assumir_abre_temporada_nova_da_mesma_serie(monkeypatch):
    totais = []
    marcas = []
    monkeypatch.setattr(temporada, "proximo_episodio", lambda serie: 11)
    monkeypatch.setattr(
        temporada, "definir_total", lambda serie, quantos: totais.append((serie, quantos))
    )
    monkeypatch.setattr(temporada, "marcar_nova_temporada", marcas.append)

    assert rodizio.assumir("cinema") == "cinema"
    # dez episódios novos depois dos dez já contados
    assert totais == [("cinema", 20)]
    assert marcas == ["cinema"]


def test_marcar_nova_temporada_limpa_o_plano_velho(monkeypatch):
    guardado = {
        "temporada:cinema": [{"ep": 11, "pergunta": "plano da temporada velha"}],
        "ultimos:cinema": ["ep 10: o fecho"],
    }
    monkeypatch.setattr(temporada, "_ler", lambda: dict(guardado))
    monkeypatch.setattr(temporada, "_gravar", lambda dados: guardado.update(dados))

    temporada.marcar_nova_temporada("cinema")

    assert guardado["nova_temporada:cinema"] is True
    assert guardado["temporada:cinema"] == []
    assert guardado["ultimos:cinema"] == ["ep 10: o fecho"]
