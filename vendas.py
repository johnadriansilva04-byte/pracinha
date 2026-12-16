"""Fluxo comercial: reconhece quem quer comprar e direciona para a oferta certa."""

import json
import os
from datetime import datetime, timezone
from pathlib import Path

import banco
import pagamento

DATA_DIR = Path(os.environ.get("DATA_DIR", str(Path(__file__).parent)))
LEADS = DATA_DIR / "leads.jsonl"

INTENCOES = (
    "preço", "preco", "quanto custa", "quanto é", "quanto e", "valor", "orçamento", "orcamento",
    "contratar", "contrato", "comprar", "compra", "kit", "manual", "quero", "pagar", "pix", "cartão",
    "cartao", "assinatura", "mensalidade", "quanto sai", "me cobra",
)


def detecta_intencao(texto: str) -> bool:
    baixo = (texto or "").lower()
    return any(palavra in baixo for palavra in INTENCOES)


OFERTAS = (
    ("OFFER_KIT", "Manual analítico do Método Pracinha (método + checklist + modelo de dossiê)"),
    ("OFFER_AUDITORIA", "Auditoria documental (organização da trajetória em A/B¹/B₂/D)"),
    ("OFFER_BOT", "Atendimento automático para advogados e coletivos"),
)


def _itens() -> list[str]:
    """Uma linha por oferta, com o preço que o sistema já tem configurado."""
    itens = []
    for chave, rotulo in OFERTAS:
        nome = os.environ.get(f"{chave}_NOME") or rotulo
        if chave == "OFFER_KIT":
            # o preço do kit já vem do checkout: não existe variável nova pra isso
            preco = os.environ.get("OFFER_KIT_PRECO") or (
                f"R$ {pagamento.preco():.2f}".replace(".", ",") if pagamento.preco() > 0 else ""
            )
            link = (os.environ.get("OFFER_KIT_LINK") or os.environ.get("MANUAL_LINK") or "").strip()
        else:
            preco = os.environ.get(f"{chave}_PRECO") or ""
            link = (os.environ.get(f"{chave}_LINK") or "").strip()
        if preco:
            linha = f"- {nome}: {preco}"
            if link:
                linha += f" — {link}"
            itens.append(linha)
    return itens


def ofertas() -> str:
    """O que a casa vende, para o chat saber responder sem inventar."""
    itens = _itens()
    if not itens:
        return ""
    return "O que a casa oferece hoje (só estes itens e só estes preços):\n" + "\n".join(itens)


def bloco_oferta() -> str:
    itens = _itens()

    if not itens:
        return (
            "Esta pessoa quer comprar ou contratar. Você ainda não tem preço autorizado: diga em uma frase que o Dr. John "
            "passa os valores e peça o nome e o assunto para ele retornar. Não invente preço, desconto nem prazo."
        )

    return (
        "Esta pessoa quer comprar ou contratar. Use SÓ estes valores, sem inventar desconto nem outro preço:\n"
        + "\n".join(itens)
        + "\nResponda em duas frases: diga o valor do que ela pediu e faça uma pergunta para saber o que ela precisa. "
        "Se ela quiser fechar, peça nome e WhatsApp. Nunca prometa resultado nem dê orientação jurídica."
    )


def registrar_lead(platform: str, sender: str, texto: str, motivo: str, whatsapp: str = "") -> None:
    linha = {
        "quando": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "plataforma": platform,
        "contato": sender,
        "motivo": motivo,
        "texto": (texto or "")[:400],
        "whatsapp": whatsapp,
    }
    banco.inserir("leads", linha, LEADS)
