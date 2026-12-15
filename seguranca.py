"""Uma pergunta de segurança por vez, com a resposta logo abaixo e o convite do curso."""

import os
import random

# (pergunta, resposta)
PERGUNTAS = (
    (
        "Você usa a mesma senha em mais de um site?",
        "Sim, e é por isso que um vazamento derruba dez contas de uma vez.",
    ),
    (
        "Você sabe o que é 2FA?",
        "É o código que muda a cada 30 segundos. Sem ele, senha vazada é conta perdida.",
    ),
    (
        "Sua encomenda foi 'retida' e pediram taxa por link?",
        "É o golpe mais aplicado do país. Os Correios não cobram taxa por link.",
    ),
    (
        "Seu perfil mostra cidade e onde você trabalha?",
        "Cidade, emprego e rotina são o mapa que o golpista usa pra te ligar sabendo seu nome.",
    ),
    (
        "Você anota senha em papel ou no bloco de notas?",
        "Papel e bloco de notas não têm senha. Quem pega o celular pega tudo.",
    ),
    (
        "Você atualiza o celular quando aparece atualização?",
        "Atualização é conserto de falha conhecida. Quem não atualiza usa a porta que o ladrão já tem a chave.",
    ),
)

FECHOS = (
    "Se você não sabia de cabeça, não é burrice: ninguém te ensinou.",
    "Se travou nessa, o problema não é você: é que ninguém te avisou.",
    "Se você não sabia responder, é porque essa aula nunca te deram.",
)
CONVITE = " Curso grátis de segurança do governo: {link}"

_ultima: dict[str, str] = {}


def pediu(texto: str) -> bool:
    baixo = (texto or "").lower()
    return any(
        gatilho in baixo
        for gatilho in ("seguranca", "raio-x", "raio x", "to vazando", "estou vazando", "exposicao", "me testa")
    )


def _convite() -> str:
    link = os.environ.get("HACKERS_LINK", "").strip()
    return CONVITE.format(link=link) if link else ""


def responder(sender: str) -> str:
    opcoes = [p for p in PERGUNTAS if p[0] != _ultima.get(sender)] or list(PERGUNTAS)
    pergunta, resposta = random.choice(opcoes)
    _ultima[sender] = pergunta
    return f"{pergunta} Resposta: {resposta} {random.choice(FECHOS)}{_convite()}"
