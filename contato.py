"""Primeiro contato neutro: cumprimento curto e apresentação só quando perguntam."""

import random
import re
import unicodedata

SAUDACOES = {
    "opa", "oi", "oii", "oie", "ola", "eai", "eae", "salve", "fala", "hey", "blz",
    "beleza", "bom", "boa", "dia", "tarde", "noite", "tudo", "bem", "certo", "como",
    "vai", "suave", "ai", "por", "aqui", "cheguei", "oiu", "e",
}
FILLER = {"dr", "doutor", "john", "pracinha", "companheiro", "meu", "amigo", "e"}

CUMPRIMENTOS = (
    "Opa, chegou na hora certa. Como posso ajudar?",
    "Opa. Manda a pergunta que eu respondo com documento. Como posso ajudar?",
    "Oi. Aqui a conversa é curta e a resposta é conferida. Como posso ajudar?",
    "Opa. Pode falar sem enrolação. Como posso ajudar?",
)

IDENTIDADE = (
    "Pracinha, batedor do Dr. John A. Ele está na pesquisa e eu seguro a frente do direct: "
    "documento, fonte e resposta reta. O que você quer saber?",
    "Sou o Pracinha, o batedor. O Dr. John investiga; eu converso, confiro e não invento. "
    "Qual é a sua pergunta?",
)
BOT = (
    "Sou sim, e não escondo: sou o Pracinha, atendimento automático do Dr. John. "
    "O que é de pesquisa, ele responde; o que é conversa, eu seguro. Manda.",
    "Sou um assistente, sim. Automático, mas não burro: o Dr. John revisa o que é de pesquisa. "
    "O que você precisa?",
)

PEDIDOS_DE_IDENTIDADE = (
    "quem e voce", "quem ta falando", "quem esta falando", "com quem estou falando",
    "com quem eu falo", "com quem to falando", "voce e quem", "quem e o pracinha",
    "e o pracinha", "voce e o john", "e o john", "quem me atende", "quem sou eu falando",
)
PEDIDOS_DE_BOT = (
    "voce e um bot", "voce e bot", "e um bot", "um bot", "e um robo", "voce e um robo",
    "voce e ia", "e uma ia", "e humano", "voce e humano", "isso e um robo",
)


def _normaliza(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn"
    )
    return re.sub(r"[^a-z0-9 ]", " ", sem_acento.lower())


def saudacao(texto: str) -> bool:
    """Só cumprimento puro: 'opa', 'bom dia', 'e aí, tudo bem'."""
    palavras = _normaliza(texto).split()
    if not palavras or len(palavras) > 5:
        return False
    if palavras[0] not in SAUDACOES:
        return False
    return all(p in SAUDACOES or p in FILLER for p in palavras)


def pergunta_quem_e(texto: str) -> bool:
    baixo = " ".join(_normaliza(texto).split())
    return any(pedido in baixo for pedido in PEDIDOS_DE_IDENTIDADE)


def pergunta_se_e_bot(texto: str) -> bool:
    baixo = " ".join(_normaliza(texto).split())
    return any(pedido in baixo for pedido in PEDIDOS_DE_BOT)


def resposta_saudacao() -> str:
    return random.choice(CUMPRIMENTOS)


def resposta_identidade() -> str:
    return random.choice(IDENTIDADE)


def resposta_bot() -> str:
    return random.choice(BOT)
