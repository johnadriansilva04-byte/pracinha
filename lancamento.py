"""Lançamento do código: fila de espera até 4 de maio, depois venda direta.

O código não é SaaS e ninguém guarda chave de ninguém: quem compra baixa o
pacote inteiro, instala nos próprios serviços e gera as próprias chaves.
Antes do lançamento, quem chega entra na fila; no dia, a fila recebe primeiro.
Depois, compra direta no chat do Instagram.
"""

from datetime import date

import cofre
import posts

COFRE, OBJETO = "docs", "fila-codigo.json"
LANCAMENTO = date(2027, 5, 4)  # aniversário do criador: o código nasce de novo


def liberado(hoje: date | None = None) -> bool:
    return (hoje or posts._agora().date()) >= LANCAMENTO


def _fila() -> list[dict]:
    dados = cofre.ler(COFRE, OBJETO, list, padrao=[])
    return dados if isinstance(dados, list) else []


def entrar_na_fila(quem: str) -> int:
    """Registra o interessado e devolve a posição dele na fila."""
    quem = str(quem or "").strip()
    fila = _fila()
    for i, item in enumerate(fila, 1):
        if item.get("quem") == quem:
            return i
    fila.append({"quem": quem, "dia": posts._agora().date().isoformat()})
    try:
        cofre.gravar(COFRE, OBJETO, fila)
    except Exception:
        pass
    return len(fila)


def resposta(quem: str) -> str:
    """O que o chat responde para quem pede o código."""
    if liberado():
        return (
            "O código do Pracinha está liberado: você baixa o pacote inteiro, "
            "instala nos seus serviços e gera suas próprias chaves. "
            "Quer que eu te mande o link de pagamento?"
        )
    posicao = entrar_na_fila(quem)
    return (
        f"Você entrou na fila do código do Pracinha — posição {posicao}. "
        f"O pacote inteiro libera em {LANCAMENTO.strftime('%d/%m/%Y')}: "
        "você baixa, instala no seu nome e gera suas próprias chaves. "
        "Quem está na fila recebe primeiro."
    )
