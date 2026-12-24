"""Ponte de segurança: botão do Telegram vira comando pro sentinela.

O sentinela é o vigia que mora no PC do dono (fora do Docker): ele
escuta portas-isca e arquivos-canário. Quando algo morde a isca, ele
avisa no Telegram com botões — e o toque no botão cai aqui, neste
webhook, que grava o comando no cofre. O sentinela busca o comando
em /sentinela/comando e executa no PC (trancar, isolar, desligar).

A rota /isca/<id> é o web bug das credenciais falsas: quem abrir o
link dentro de um arquivo-canário entrega o IP pro Telegram.
"""
import os
import time

import cofre

COFRE, OBJETO = "docs", "sentinela-comando.json"
ACOES = ("trancar", "isolar", "desligar")
BOTOES = {
    "trancar": "🔒 Trancar o PC",
    "isolar": "🚫 Isolar a máquina",
    "desligar": "⛔ Desligar agora",
}


def _chave() -> str:
    return (os.environ.get("SENTINELA_CHAVE") or "").strip()


def configurado() -> bool:
    return bool(_chave())


def pedir(acao: str) -> dict:
    """Grava o comando pro PC buscar na próxima passada."""
    if acao not in ACOES:
        return {"ok": False, "erro": "acao desconhecida"}
    cofre.gravar(COFRE, OBJETO,
                {"acao": acao, "quando": time.time()})
    return {"ok": True, "acao": acao}


def comando_pendente(chave: str) -> dict:
    """Devolve o comando pendente e limpa; sem chave certa, nada."""
    if not chave or chave != _chave():
        return {}
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    acao = str(dados.get("acao") or "")
    if acao not in ACOES:
        return {}
    cofre.gravar(COFRE, OBJETO, {})
    return {"acao": acao, "quando": dados.get("quando")}


def teclado() -> list:
    """Botoes do alerta de isca: resposta na hora, decisao do dono."""
    return [[{"text": texto, "callback_data": f"sec:{acao}"}
             for acao, texto in BOTOES.items()]]
