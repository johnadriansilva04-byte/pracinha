"""A capa nasce do assunto: o tema vira pedido de imagem, e o texto entra por cima.

Quem desenha é o serviço de imagem configurado (`CAPA_URL`, API compatível com a
da OpenAI) ou o gerador público sem chave. Se nenhum responder, quem chamou cai
na capa de texto de sempre: a fila nunca para por causa de arte.
"""

import base64
import io
import os
import time
import urllib.parse

import httpx
from PIL import Image, ImageDraw

ACERVO = "https://image.pollinations.ai/prompt"
ESPERA_DEPOIS_DA_FALHA = 900

_falha_ate = 0.0

ESTILO_DA_SERIE = {
    "cinema": "fotografia de cinema clássico dos anos 1940, película, grão, luz dura de estúdio",
    "brasil": "documentário brasileiro antigo, paisagem e gente do interior, luz de fim de tarde",
    "guerra": "pintura histórica sombria, mapa e estratégia sobre a mesa, luz de vela",
    "replica": "sala de máquinas e fios, clima de investigação, luz fria",
    "reversa": "engrenagem e tempo ao contrário, luz azul e fumaça",
    "social": "retrato documental urbano, luz natural, textura de jornal",
    "eugenia": "arquivo científico antigo, estúdio de pesquisa, luz de janela",
    "comercial": "objeto em estúdio, fundo escuro, luz recortada",
    "questao": "retrato documental cinematográfico, luz dramática",
}
ESTILO_PADRAO = "retrato documental cinematográfico, luz dramática, textura de arquivo"


def _desligada() -> bool:
    return os.environ.get("CAPA_IA", "1").strip().lower() in {"0", "nao", "não", "false", "off"}


def _em_falha() -> bool:
    return time.time() < _falha_ate


def _marcar_falha() -> None:
    global _falha_ate
    _falha_ate = time.time() + ESPERA_DEPOIS_DA_FALHA


def prompt(texto: str, serie: str = "", tema: str = "") -> str:
    """O pedido de imagem: o assunto do episódio, o clima da série, e nenhuma letra."""
    assunto = " ".join(p for p in (tema, texto) if p).strip()
    assunto = " ".join(assunto.split())[:400]
    clima = ESTILO_DA_SERIE.get(serie, ESTILO_PADRAO)
    return (
        f"Capa de documentário sobre: {assunto}. {clima}. "
        "Enquadramento vertical, assunto no terço de cima, espaço escuro embaixo, "
        "alto contraste, cor de filme, sem texto, sem letras, sem palavras, "
        "sem números, sem fórmula, sem gráfico, sem tabela, sem diagrama, "
        "sem tela de computador, sem marca d'água, sem moldura."
    )


def _baixar(pedido: str, largura: int, altura: int, semente: int) -> bytes:
    endereco = (os.environ.get("CAPA_URL") or "").strip().rstrip("/")
    chave = (os.environ.get("CAPA_KEY") or "").strip()
    if endereco:
        corpo = {
            "model": os.environ.get("CAPA_MODEL") or "gpt-image-1",
            "prompt": pedido,
            "size": f"{largura}x{altura}",
            "n": 1,
        }
        cabecalho = {"Authorization": f"Bearer {chave}"} if chave else {}
        with httpx.Client(timeout=90) as http:
            resposta = http.post(f"{endereco}/images/generations", json=corpo, headers=cabecalho)
            resposta.raise_for_status()
            dado = (resposta.json().get("data") or [{}])[0]
            if dado.get("b64_json"):
                return base64.b64decode(dado["b64_json"])
            if dado.get("url"):
                with httpx.Client(timeout=90, follow_redirects=True) as http:
                    return http.get(dado["url"]).content
        raise RuntimeError("o serviço de imagem respondeu sem imagem")

    consulta = urllib.parse.urlencode(
        {
            "width": largura,
            "height": altura,
            "nologo": "true",
            "seed": semente,
            "negative_prompt": "texto, letras, palavras, marca d'água, moldura",
        }
    )
    with httpx.Client(timeout=60, follow_redirects=True) as http:
        resposta = http.get(f"{ACERVO}/{urllib.parse.quote(pedido, safe='')}?{consulta}")
        resposta.raise_for_status()
        if not str(resposta.headers.get("content-type") or "").startswith("image/"):
            raise RuntimeError("o acervo não devolveu imagem")
        return resposta.content


def _cobrir(arte: Image.Image, largura: int, altura: int) -> Image.Image:
    escala = max(largura / arte.width, altura / arte.height)
    nova = (max(largura, int(arte.width * escala)), max(altura, int(arte.height * escala)))
    arte = arte.resize(nova, Image.LANCZOS)
    esquerda = (arte.width - largura) // 2
    topo = (arte.height - altura) // 2
    return arte.crop((esquerda, topo, esquerda + largura, topo + altura))


def _veu(altura: int, largura: int, de: int, ate: int) -> Image.Image:
    """Escurece de baixo para cima, para o texto branco ter onde pousar."""
    veu = Image.new("L", (largura, altura), 0)
    desenho = ImageDraw.Draw(veu)
    for y in range(de, ate):
        alfa = int(232 * (y - de) / max(1, ate - de))
        desenho.line([(0, y), (largura, y)], fill=alfa)
    return veu


def _com_texto(
    arte: Image.Image, texto: str, kicker: str, rodape: str, largura: int, altura: int
) -> bytes:
    from questao import _fonte, _fonte_do_titulo, _quebrar

    arte = _cobrir(arte.convert("RGB"), largura, altura)
    arte = Image.composite(Image.new("RGB", arte.size, "#05070a"), arte, _veu(altura, largura, int(altura * 0.42), altura))
    desenho = ImageDraw.Draw(arte)
    desenho.rectangle([26, 26, largura - 26, altura - 26], outline="#f4f7f5", width=3)
    desenho.rectangle([84, 88, 96, 88 + 34], fill="#3ddc84")
    desenho.text((116, 92), kicker, font=_fonte_do_titulo(desenho, kicker, largura - 200), fill="#f4f7f5")
    util = largura - 2 * 84
    tamanho = 92
    while tamanho > 40:
        fonte = _fonte("DejaVuSans-Bold.ttf", tamanho)
        linhas = _quebrar(texto, fonte, util, desenho)
        if len(linhas) <= 6:
            break
        tamanho -= 4
    altura_linha = int(tamanho * 1.18)
    topo = int(altura * 0.52)
    y = topo
    for linha in linhas:
        desenho.text((84, y), linha, font=fonte, fill="#ffffff")
        y += altura_linha
    desenho.text((84, altura - 84), rodape, font=_fonte("DejaVuSans.ttf", 28), fill="#c9d6cd")
    saida = io.BytesIO()
    arte.save(saida, format="PNG", optimize=True)
    return saida.getvalue()


def imagem(
    texto: str, serie: str = "", tema: str = "", largura: int = 1080, altura: int = 1080, semente: int = 0
) -> Image.Image | None:
    """A imagem crua do assunto, sem texto: quem chama põe a marca que quiser."""
    if _desligada() or _em_falha():
        return None
    try:
        bruto = _baixar(prompt(texto, serie, tema), largura, altura, abs(semente))
        arte = Image.open(io.BytesIO(bruto))
        arte.load()
    except Exception as exc:
        print(f"[capa] sem imagem gerada: {exc}", flush=True)
        _marcar_falha()
        return None
    return _cobrir(arte.convert("RGB"), largura, altura)


def fazer(
    texto: str,
    serie: str = "",
    tema: str = "",
    kicker: str = "",
    rodape: str = "",
    largura: int = 1080,
    altura: int = 1080,
    semente: int = 0,
) -> bytes | None:
    """Devolve a capa com imagem e texto; `None` quando não há imagem."""
    arte = imagem(texto, serie, tema, largura, altura, semente)
    if arte is None:
        return None
    return _com_texto(arte, texto, kicker, rodape, largura, altura)
