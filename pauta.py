"""Pauta da semana dentro do painel: o comando mora aqui, não no código.

Quem comanda (dono ou assistente) grava a pauta pelo painel, igual uma
pessoa operando. A esteira lê daqui. Fica em pauta.json no cofre.
"""

import cofre

SERIES = ["brasil", "questao", "cinema", "guerra", "maquinas", "eugenia", "replica"]


def ler() -> dict:
    dados = cofre.ler("docs", "pauta.json", dict, padrao={}) or {}
    return {"semana": dados.get("semana", ""), "roteiros": dados.get("roteiros") or {}}


def gravar(semana: str, roteiros: dict) -> dict:
    limpos = {s: str(roteiros[s]).strip() for s in SERIES if str(roteiros.get(s) or "").strip()}
    pauta = {"semana": semana, "roteiros": limpos}
    cofre.gravar("docs", "pauta.json", pauta)
    return pauta


def roteiro_da_serie(serie: str) -> str:
    return ler()["roteiros"].get(serie, "")
