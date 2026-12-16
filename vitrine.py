"""Vitrine: o corte de afiliado abre com capa e fecha com a chamada da loja.

O bot não vê produto nem preço: ele recebe só o endereço geral da vitrine. Então
fala de categoria (roupa, blusa, calça) e nunca de item, preço ou desconto certo.
"""

import io
import os

from PIL import Image, ImageDraw

import questao

LARGURA, ALTURA = 720, 1280
FUNDO = "#0b0d10"
TITULO = "#ffffff"
DESTAQUE = "#ffd166"

CATEGORIAS = ("roupa", "blusa", "calça", "vestido", "moda feminina", "achadinhos")

ABERTURA = "Aqui é o Pracinha. Sou gerente da loja de afiliados do Dr. John."
CORPO = "Clica e vê os melhores preços do mercado."

CHAMADAS = (
    "Comenta {palavra} que eu te mando o link da {loja}.",
    "A loja tá aberta: comenta {palavra} e o link da {loja} cai no seu direct.",
    "Quer ver os achadinhos? Comenta {palavra} que eu mando a {loja}.",
)


def palavra() -> str:
    return (os.environ.get("VITRINE_PALAVRA") or "VITRINE").strip().upper()


def link() -> str:
    return (os.environ.get("VITRINE_LINK") or "").strip()


def loja() -> str:
    return (os.environ.get("VITRINE_LOJA") or "Shopee").strip()


def chamada(indice: int = 0) -> str:
    """A saída de todo corte: a palavra que entrega o link da vitrine."""
    return CHAMADAS[int(indice) % len(CHAMADAS)].format(palavra=palavra(), loja=loja())


def roteiro(segundos: int = 30, indice: int = 0) -> str:
    """O que o Pracinha narra no corte. 15 s não cabe a apresentação inteira."""
    if segundos < 25:
        return f"Aqui é o Pracinha, gerente da loja de afiliados. {chamada(indice)}"
    return f"{ABERTURA} {CORPO} {chamada(indice)}"


def legenda(categoria: str = "") -> str:
    """Texto do post. Sem preço e sem nome de produto: o que está na vitrine muda."""
    tema = categoria or "moda"
    linhas = [
        f"Olha o que apareceu na loja: {tema}.",
        "",
        ABERTURA,
        f"{CORPO} Comenta {palavra()} que eu te mando o link da {loja()}.",
    ]
    endereco = link()
    if endereco:
        linhas.append(endereco)
    linhas.append("")
    linhas.append("Link de afiliado: eu recebo comissão se você comprar por ele, e o preço é o mesmo pra você.")
    return "\n".join(linhas)


def capa(titulo: str = "", categoria: str = "") -> bytes:
    """A capa do corte: fundo escuro, a palavra da vitrine em destaque."""
    imagem = Image.new("RGB", (LARGURA, ALTURA), FUNDO)
    desenho = ImageDraw.Draw(imagem)

    meio = ALTURA / 2
    for linha in range(ALTURA):
        longe = abs(linha - meio) / meio
        tom = int(12 + 18 * (1 - longe) ** 2)
        desenho.line([(0, linha), (LARGURA, linha)], fill=(tom, tom + 2, tom + 5))
    desenho.rectangle([28, 28, LARGURA - 28, ALTURA - 28], outline=DESTAQUE, width=2)

    alto = titulo or (categoria or "VITRINE").upper()
    fonte = questao._fonte_do_titulo(desenho, alto, LARGURA - 140, 96)
    largura = desenho.textlength(alto, font=fonte)
    desenho.text(((LARGURA - largura) / 2, meio - fonte.size * 1.2), alto, font=fonte, fill=TITULO)

    convite = f"comenta {palavra()}"
    fonte_convite = questao._fonte("DejaVuSans.ttf", 38)
    largura = desenho.textlength(convite, font=fonte_convite)
    desenho.text(((LARGURA - largura) / 2, meio + 40), convite, font=fonte_convite, fill=DESTAQUE)

    saida = io.BytesIO()
    imagem.save(saida, format="PNG", optimize=True)
    return saida.getvalue()


def plano(duracao: float, tamanhos: tuple[int, ...] = (30, 15)) -> list[dict]:
    """Reparte o vídeo em cortes que não se repetem, alternando 30 s e 15 s."""
    plano, inicio, volta = [], 0.0, 0
    while inicio + 15 <= duracao:
        tamanho = tamanhos[volta % len(tamanhos)]
        if inicio + tamanho > duracao:
            tamanho = int(duracao - inicio)
        if tamanho < 15:
            break
        plano.append({"inicio": round(inicio, 1), "segundos": tamanho})
        inicio += tamanho
        volta += 1
    return plano
