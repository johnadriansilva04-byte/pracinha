"""Inscrição na lista do Pracinha: nome, WhatsApp e o que a pessoa quer receber.

A tabela `leads` do Supabase já existe e recebe tudo: a inscrição entra com motivo
"inscricao" e o WhatsApp preenchido, então a lista sai de uma consulta só.
"""

import os
import re
import threading
import time
import uuid
from datetime import datetime
from pathlib import Path

import banco
import pagamento
import vendas

PALAVRAS = (
    "inscrev",
    "inscrição",
    "inscricao",
    "inscrit",
    "entrar na lista",
    "me bota na lista",
    "botar na lista",
    "quero receber",
    "receber os posts",
    "receber as séries",
    "newsletter",
    "cadastrar",
    "avisos",
)

# Quem responde ADOTA no direct quer o pacote, não a lista de posts:
# a porta de entrada é o beta (chave de inscrição), não o checkout cheio.
ADOTAR = (
    "adota",
    "adocao",
    "adoção",
    "adotar",
    "te adotar",
    "me adota",
    "quero te adotar",
    "quero ser adotado",
)

FONE = re.compile(r"\b(\d{2})\D{0,3}(\d{4,5})\D?(\d{4})\b")


def quer_entrar(texto: str) -> bool:
    baixo = " ".join((texto or "").lower().split())
    return any(palavra in baixo for palavra in PALAVRAS)


def quer_adotar(texto: str) -> bool:
    baixo = " ".join((texto or "").lower().split())
    return any(palavra in baixo for palavra in ADOTAR)


def pedido() -> str:
    return (
        "Pra entrar na lista, me manda numa linha:\n"
        "- nome\n"
        "- WhatsApp com DDD\n"
        "- o que quer receber: posts, manual ou auditoria"
    )


def _separar(texto: str) -> tuple[str, str]:
    """Tira nome e WhatsApp do que a pessoa escreveu, sem exigir formato."""
    achado = FONE.search(texto or "")
    if not achado:
        return "", ""
    zap = "".join(achado.groups())
    nome = f"{texto[: achado.start()]} {texto[achado.end():]}"
    nome = " ".join(nome.replace(",", " ").split())[:60]
    return nome, zap


def guardar(plataforma: str, contato: str, texto: str) -> str:
    """Guarda a inscrição e devolve o recado. Sem telefone, devolve o pedido."""
    nome, zap = _separar(texto)
    if not zap:
        return pedido()
    vendas.registrar_lead(plataforma, contato, texto, "inscricao", whatsapp=zap)
    quem = f", {nome.split()[0]}" if nome else ""
    return (
        f"Pronto{quem}. Você entrou na lista.\n"
        "- Post todo dia às 09:00, 12:00, 15:00, 18:00 e 21:00.\n"
        "- O das 12:00 é o intervalo comercial: é onde eu mostro o manual.\n"
        "Se quiser sair, escreve pare."
    )


def lista() -> list[dict]:
    return [i for i in (banco.listar("leads") or []) if (i.get("motivo") or "") == "inscricao"]


# --- fila do beta: nome, e-mail, chave de R$ 19,99 e o aviso do computador ---

OBJETO = "inscritos.json"
ARQUIVO = Path("inscritos.json")
INSTAGRAM = "@el_john_john04"
VALIDADE_PASSO = 60 * 30

_PASSOS: dict[str, tuple[str, dict, float]] = {}
_TRAVA = threading.Lock()


def oferta_beta() -> str:
    """O card da adoção: o preço do código, pago uma vez, com o valor do beta."""
    cheio = pagamento.reais(pagamento.preco_cheio())
    antecipado = pagamento.reais(pagamento.preco_inscricao())
    return (
        f"Adoção de Pracinha: {antecipado} no beta, uma vez só — o código é seu. Depois do "
        f"beta, o código custa {cheio}. Sem mensalidade.\n\n"
        "O Pracinha é uma sentinela de pesquisa autônoma: pesquisa com fonte, escreve a série, "
        "monta e publica o vídeo, responde comentário e leva a conversa até a venda — sozinho, "
        "no seu computador, com o seu perfil. Você leva o código e o manual de instalação.\n\n"
        "As vagas são poucas porque cada adotante entra com acompanhamento meu: instalação, "
        "voz e pauta."
    )


def pedir_nome() -> str:
    return (
        f"{oferta_beta()}\n\n"
        "Quer um Pracinha trabalhando pra você? Eu te ponho na fila. Me diz seu nome."
    )


def pedir_email(nome: str) -> str:
    primeiro = (nome or "").split()[0] if nome else ""
    return f"Prazer{', ' + primeiro if primeiro else ''}. Agora me passa seu e-mail, que é onde a chave chega."


def email_valido(texto: str) -> bool:
    return bool(re.fullmatch(r"[^@\s]+@[^@\s]+\.[a-zA-Z]{2,}", (texto or "").strip()))


def guardar_passo(sender: str, passo: str, dados: dict | None = None) -> None:
    _PASSOS[sender] = (passo, dados or {}, time.time())


def passo_de(sender: str) -> tuple[str, dict] | None:
    guardado = _PASSOS.get(sender)
    if not guardado:
        return None
    passo, dados, quando = guardado
    if time.time() - quando > VALIDADE_PASSO:
        _PASSOS.pop(sender, None)
        return None
    return passo, dados


def limpar_passo(sender: str) -> None:
    _PASSOS.pop(sender, None)


def _ler_inscritos() -> list[dict]:
    import posts

    return posts._ler_de(OBJETO, ARQUIVO)


def _gravar_inscritos(itens: list[dict]) -> None:
    import posts

    with _TRAVA:
        posts._gravar_em(OBJETO, ARQUIVO, itens)


def abrir_beta(sender: str, nome: str, email: str, plataforma: str = "instagram") -> dict:
    """Entra na fila aguardando o pagamento da chave."""
    itens = _ler_inscritos()
    for antigo in itens:
        if antigo.get("remetente") == sender and antigo.get("situacao") == "aguardando":
            antigo["situacao"] = "substituida"
    registro = {
        "id": uuid.uuid4().hex[:12],
        "nome": (nome or "").strip()[:80],
        "email": (email or "").strip().lower()[:120],
        "plataforma": plataforma,
        "remetente": sender,
        "situacao": "aguardando",
        "valor": pagamento.preco_inscricao(),
        "criado_em": datetime.now().isoformat(timespec="seconds"),
    }
    itens.append(registro)
    _gravar_inscritos(itens)
    return registro


def aprovar_beta(referencia: str) -> dict | None:
    """O pagamento caiu: a pessoa passa para a lista de quem vai receber o Pracinha."""
    _, _, resto = referencia.partition(":")
    _, _, remetente = resto.partition(":")
    itens = _ler_inscritos()
    alvo = None
    for item in itens:
        if item.get("remetente") == remetente and item.get("situacao") == "aguardando":
            alvo = item
    if not alvo:
        return None
    alvo["situacao"] = "aprovado"
    alvo["aprovado_em"] = datetime.now().isoformat(timespec="seconds")
    _gravar_inscritos(itens)
    return alvo


def aviso_pc(nome: str = "") -> str:
    primeiro = (nome or "").split()[0] if nome else ""
    return (
        f"{primeiro + ', ' if primeiro else ''}pagamento confirmado e você está na lista de "
        "quem recebe o Pracinha. O pacote vem inteiro: o código, o manual de instalação e o "
        "guia da série.\n\n"
        "Três coisas para já ir preparando: um computador simples, ligado e com internet (não "
        "precisa ser máquina forte, precisa ficar ligado); um agente de inteligência artificial "
        "instalado, que o manual ensina a baixar; uma conta de Instagram, que é a cara dele; e "
        "um WhatsApp seu, que é onde ele te avisa e recebe ordem — ele não atende ninguém por "
        f"lá. Quando liberar, eu te chamo aqui. Dúvida no meio "
        f"do caminho: {INSTAGRAM}."
    )


def fila_beta() -> dict:
    itens = _ler_inscritos()
    return {
        "total": len(itens),
        "aprovados": len([i for i in itens if i.get("situacao") == "aprovado"]),
        "esperando": len([i for i in itens if i.get("situacao") == "aguardando"]),
    }
