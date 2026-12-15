"""A Questão do Dia: pega a notícia, formula a pergunta e desenha o card."""

import io
import json
import os
import random
import re
import time
import uuid
import xml.etree.ElementTree as ET
from datetime import datetime
from pathlib import Path

import httpx

import fundo
from PIL import Image, ImageDraw, ImageFont

import brain
import posts

FONTES = (
    ("G1 Tecnologia", "https://g1.globo.com/rss/g1/tecnologia/"),
    ("Olhar Digital", "https://olhardigital.com.br/feed/"),
    ("Canaltech", "https://canaltech.com.br/rss/"),
    ("Folha Tec", "https://feeds.folha.uol.com.br/tec/rss091.xml"),
)
# A série é só de tecnologia e segurança: a manchete precisa tocar num destes assuntos.
TEMAS = (
    "golpe", "fraude", "hacker", "invas", "vazament", "senha", "seguranc", "segurança",
    "ciber", "ransomware", "phishing", "malware", "vírus", "virus", "dados", "privacidade",
    "inteligência artificial", "inteligencia artificial", " ia ", "deepfake", "algoritmo",
    "vigilância", "vigilancia", "lgpd", "aplicativo", "app ", "celular", "internet",
    "rede social", "tecnologia", "digital", "banco", "pix", "golpista", "clonagem",
    "autentica", "cripto", "satélite", "satelite", "chip", "5g", "software", "atualiza",
)
UA = {"User-Agent": "Mozilla/5.0 (compatible; PracinhaBot/1.0)"}
FONTES_DIR = Path(__file__).with_name("assets") / "fontes"
COFRE, OBJETO = "docs", "questoes.json"
KICKER = "A QUESTÃO DO DIA"
# Cada post sai com um visual diferente: o feed não pode parecer cópia do anterior.
ESTILOS = ("psico", "escuro", "psico-faixa", "papel", "carimbo")
RODAPE = "Dr. John A. da Silva do Rosário · pracinha.onrender.com"
LARGURA = ALTURA = 1080

INSTRUCAO = """Você escreve o card "A Questão do Dia" do perfil Viciados NO Sucesso.

O tema é SEMPRE tecnologia e segurança: golpe, fraude, vazamento de dados, privacidade,
inteligência artificial, aplicativo, celular, internet, banco digital. Se a notícia
fugir disso, puxe a pergunta para o lado prático de tecnologia e segurança que ela tem.

Recebe uma notícia e devolve SOMENTE um JSON, sem comentário:
{"pergunta": "...", "legenda": "...", "fato": "...", "dica": "..."}

pergunta: uma única pergunta curta (máximo 110 caracteres), em português do Brasil,
sobre tecnologia ou segurança no dia a dia (golpe, senha, aplicativo, dados, privacidade,
inteligência artificial). Tem que dar vontade de responder e caber na vida de quem não
leu a notícia. Proibido pergunta vaga do tipo "você se preocupa com seus dados?": use o
caso concreto que a notícia trouxe. Nada de citar o veículo, a data ou "segundo a pesquisa".

Exemplos do tom certo:
"Você confere quem pediu o PIX antes de transferir?"
"Quantos aplicativos no seu celular têm a sua senha do banco?"

legenda: de 3 a 4 linhas curtas. A primeira situa o assunto em uma frase, a segunda
repete a pergunta, a terceira chama pra responder nos comentários e lembra que o
manual completo está no link da bio. Sem emoji, sem hashtag, sem jargão.

fato: uma frase (máximo 120 caracteres) com o caso concreto que a notícia trouxe,
sem nome de veículo.

dica: uma frase (máximo 120 caracteres) com o que a pessoa deve fazer na prática.

Estilo: direto, seco, de quem já viu muita coisa. Nada de sensacionalismo e nada de
ataque a pessoa, partido ou empresa."""


def _chave() -> tuple[str, str]:
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    chave = (os.environ.get("SUPABASE_KEY") or "").strip()
    return url, chave


def _noticias() -> list[dict]:
    """Lê os feeds e devolve manchetes com link e resumo."""
    itens = []
    for fonte, endereco in FONTES:
        try:
            resposta = httpx.get(endereco, timeout=20, follow_redirects=True, headers=UA)
            if resposta.status_code != 200:
                continue
            raiz = ET.fromstring(resposta.content)
        except Exception:
            continue
        for item in raiz.iter("item"):
            titulo = (item.findtext("title") or "").strip()
            link = (item.findtext("link") or "").strip()
            resumo = re.sub(r"<[^>]+>", " ", item.findtext("description") or "").strip()
            assunto = f"{titulo} {resumo}".lower()
            if titulo and link and any(tema in assunto for tema in TEMAS):
                itens.append({"fonte": fonte, "titulo": titulo, "link": link, "resumo": resumo[:400]})
    random.shuffle(itens)
    return itens


def _memoria() -> dict:
    url, chave = _chave()
    if not (url and chave):
        return {}
    try:
        resposta = httpx.get(
            f"{url}/storage/v1/object/{COFRE}/{OBJETO}",
            headers={"apikey": chave, "Authorization": f"Bearer {chave}"},
            # o Storage serve cópia velha do CDN; o parâmetro novo fura esse cache
            params={"t": uuid.uuid4().hex},
            timeout=15,
        )
        if resposta.status_code == 200:
            dados = resposta.json()
            return dados if isinstance(dados, dict) else {}
    except Exception:
        pass
    return {}


def _guardar_memoria(dados: dict) -> None:
    url, chave = _chave()
    if not (url and chave):
        return
    try:
        httpx.post(
            f"{url}/storage/v1/object/{COFRE}/{OBJETO}",
            headers={
                "apikey": chave,
                "Authorization": f"Bearer {chave}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            },
            content=json.dumps(dados).encode(),
            timeout=15,
        )
    except Exception:
        pass


def _ja_usou(link: str) -> bool:
    return link in (_memoria().get("links") or [])


def _marcar_usado(link: str) -> None:
    dados = _memoria()
    links = [l for l in (dados.get("links") or []) if l != link]
    links.append(link)
    dados["links"] = links[-300:]
    _guardar_memoria(dados)


def _escolher_noticia() -> dict | None:
    for noticia in _noticias():
        if not _ja_usou(noticia["link"]):
            return noticia
    return None


def _limpar(texto: str) -> str:
    return re.sub(r"\s+", " ", (texto or "")).strip().strip('"')


def _ler_json(bruto: str) -> dict:
    try:
        return json.loads(bruto[bruto.index("{") : bruto.rindex("}") + 1])
    except Exception:
        return {}


async def _formular(noticia: dict) -> dict:
    cliente = brain._client()
    if cliente is None:
        raise RuntimeError("sem modelo configurado (CF_API_TOKEN ou MODEL_API_KEY)")
    modelo, nome = cliente
    pedido = (
        f"Fonte: {noticia['fonte']}\n"
        f"Manchete: {noticia['titulo']}\n"
        f"Resumo: {noticia['resumo']}"
    )
    resposta = await modelo.chat.completions.create(
        model=nome,
        temperature=0.7,
        max_tokens=400,
        messages=[
            {"role": "system", "content": INSTRUCAO},
            {"role": "user", "content": pedido},
        ],
    )
    dados = _ler_json(resposta.choices[0].message.content or "")
    pergunta = _limpar(dados.get("pergunta", ""))
    legenda = (dados.get("legenda") or "").strip()
    if not pergunta:
        raise RuntimeError("o modelo não devolveu pergunta")
    return {
        "pergunta": pergunta,
        "legenda": legenda,
        "fato": _limpar(dados.get("fato", "")),
        "dica": _limpar(dados.get("dica", "")),
    }


def _fonte(nome: str, tamanho: int) -> ImageFont.FreeTypeFont:
    caminho = FONTES_DIR / nome
    if not caminho.exists():
        # A fonte de emergência do Pillow não tem acento: melhor cair no DejaVuSans.
        caminho = FONTES_DIR / "DejaVuSans.ttf"
    if caminho.exists():
        return ImageFont.truetype(str(caminho), tamanho)
    return ImageFont.load_default(size=tamanho)


def _quebrar(texto: str, fonte, largura: int, desenho: ImageDraw.ImageDraw) -> list[str]:
    linhas, atual = [], ""
    for palavra in texto.split():
        teste = f"{atual} {palavra}".strip()
        if desenho.textlength(teste, font=fonte) <= largura or not atual:
            atual = teste
        else:
            linhas.append(atual)
            atual = palavra
    if atual:
        linhas.append(atual)
    return linhas


def _edicao() -> int:
    return len(posts.publicados()) + 1


def _estilo_do_dia() -> int:
    return len(posts.publicados()) % len(ESTILOS)


def _cabecalho(kicker: str, edicao: int) -> str:
    return f"{kicker.upper()} · EDIÇÃO {edicao}"


def _card(pergunta: str, kicker: str = KICKER, estilo: int = 0, edicao: int | None = None) -> bytes:
    titulo = _cabecalho(kicker, _edicao() if edicao is None else edicao)
    nome = ESTILOS[estilo % len(ESTILOS)]
    if nome == "papel":
        return _card_papel(pergunta, titulo)
    if nome == "carimbo":
        return _card_carimbo(pergunta, titulo)
    if nome == "faixa":
        return _card_faixa(pergunta, titulo)
    if nome == "psico":
        return _card_psico(pergunta, titulo, estilo)
    if nome == "psico-faixa":
        return _card_psico_faixa(pergunta, titulo, estilo)
    return _card_escuro(pergunta, titulo)


def _fonte_do_titulo(desenho, texto: str, largura: int, tamanho: int = 32):
    """Encolhe o cabeçalho até caber na largura útil."""
    while tamanho > 18:
        fonte = _fonte("DejaVuSans-Bold.ttf", tamanho)
        if desenho.textlength(texto, font=fonte) <= largura:
            return fonte
        tamanho -= 2
    return _fonte("DejaVuSans-Bold.ttf", 18)


def _texto_central(desenho, pergunta, fonte_nome, tamanho, cor, margem, topo, base, limite=7):
    """Escreve a pergunta quebrada em linhas, centralizada na vertical."""
    util = LARGURA - 2 * margem
    while tamanho > 40:
        fonte = _fonte(fonte_nome, tamanho)
        linhas = _quebrar(pergunta, fonte, util, desenho)
        if len(linhas) <= limite:
            break
        tamanho -= 4
    altura_linha = int(tamanho * 1.22)
    y = topo + max(0, (base - topo - altura_linha * len(linhas)) // 2)
    for linha in linhas:
        desenho.text((margem, y), linha, font=fonte, fill=cor)
        y += altura_linha


def _png(imagem) -> bytes:
    saida = io.BytesIO()
    imagem.save(saida, format="PNG", optimize=True)
    return saida.getvalue()


def _card_psico(pergunta: str, kicker: str, semente: int) -> bytes:
    imagem = fundo.psicodelico(LARGURA, ALTURA, semente * 37 + 11, veu=0.58)
    desenho = ImageDraw.Draw(imagem)
    desenho.rectangle([26, 26, LARGURA - 26, ALTURA - 26], outline="#f4f7f5", width=3)
    desenho.text((84, 92), kicker, font=_fonte_do_titulo(desenho, kicker, LARGURA - 168), fill="#b6ffd2")
    _texto_central(desenho, pergunta, "DejaVuSans-Bold.ttf", 92, "#ffffff", 84, 200, ALTURA - 220)
    desenho.text((84, ALTURA - 116), RODAPE, font=_fonte("DejaVuSans.ttf", 26), fill="#eaf3ec")
    return _png(imagem)


def _card_psico_faixa(pergunta: str, kicker: str, semente: int) -> bytes:
    metade = int(ALTURA * 0.40)
    arte = fundo.psicodelico(LARGURA, metade, semente * 53 + 5, veu=0.25)
    imagem = Image.new("RGB", (LARGURA, ALTURA), "#0b0f0c")
    imagem.paste(arte, (0, 0))
    desenho = ImageDraw.Draw(imagem)
    desenho.text((70, metade // 2 - 24), kicker, font=_fonte_do_titulo(desenho, kicker, LARGURA - 140, 38), fill="#ffffff")
    _texto_central(desenho, pergunta, "DejaVuSans-Bold.ttf", 92, "#f4f7f5", 84, metade + 60, ALTURA - 200)
    desenho.text((84, ALTURA - 110), RODAPE, font=_fonte("DejaVuSans.ttf", 26), fill="#8a9a90")
    return _png(imagem)


def _card_escuro(pergunta: str, kicker: str) -> bytes:
    imagem = Image.new("RGB", (LARGURA, ALTURA), "#0b0f0c")
    desenho = ImageDraw.Draw(imagem)
    desenho.rectangle([28, 28, LARGURA - 28, ALTURA - 28], outline="#1f7a44", width=3)
    desenho.text((84, 96), kicker, font=_fonte_do_titulo(desenho, kicker, LARGURA - 168, 32), fill="#3ddc84")
    _texto_central(desenho, pergunta, "DejaVuSans-Bold.ttf", 92, "#f4f7f5", 84, 200, ALTURA - 220)
    desenho.text((84, ALTURA - 120), RODAPE, font=_fonte("DejaVuSans.ttf", 28), fill="#8a9a90")
    return _png(imagem)


def _card_papel(pergunta: str, kicker: str) -> bytes:
    imagem = Image.new("RGB", (LARGURA, ALTURA), "#f5f1e6")
    desenho = ImageDraw.Draw(imagem)
    desenho.rectangle([0, 0, LARGURA, 34], fill="#1f7a44")
    desenho.text((84, 110), kicker, font=_fonte_do_titulo(desenho, kicker, LARGURA - 168, 32), fill="#1f7a44")
    desenho.line([84, 175, LARGURA - 84, 175], fill="#c9c2ac", width=3)
    _texto_central(desenho, pergunta, "DejaVuSerif-Bold.ttf", 96, "#14140f", 84, 240, ALTURA - 220)
    desenho.text((84, ALTURA - 120), RODAPE, font=_fonte("DejaVuSans.ttf", 26), fill="#6b6455")
    return _png(imagem)


def _card_carimbo(pergunta: str, kicker: str) -> bytes:
    imagem = Image.new("RGB", (LARGURA, ALTURA), "#101a24")
    desenho = ImageDraw.Draw(imagem)
    desenho.rectangle([36, 36, LARGURA - 36, ALTURA - 36], outline="#f2c14e", width=6)
    desenho.rectangle([56, 56, LARGURA - 56, ALTURA - 56], outline="#f2c14e", width=2)
    desenho.text((92, 110), kicker, font=_fonte_do_titulo(desenho, kicker, LARGURA - 184, 34), fill="#f2c14e")
    _texto_central(desenho, pergunta, "DejaVuSerif-Bold.ttf", 88, "#f7f3e8", 92, 220, ALTURA - 240)
    desenho.text((92, ALTURA - 130), "ARQUIVO PRACINHA · " + RODAPE, font=_fonte("DejaVuSans.ttf", 24), fill="#8fa3b5")
    return _png(imagem)


def _card_faixa(pergunta: str, kicker: str) -> bytes:
    metade = int(ALTURA * 0.38)
    imagem = Image.new("RGB", (LARGURA, ALTURA), "#0b0f0c")
    desenho = ImageDraw.Draw(imagem)
    desenho.rectangle([0, 0, LARGURA, metade], fill="#1f7a44")
    desenho.text((84, metade // 2 - 30), kicker, font=_fonte_do_titulo(desenho, kicker, LARGURA - 168, 50), fill="#f4f7f5")
    _texto_central(desenho, pergunta, "DejaVuSans-Bold.ttf", 92, "#f4f7f5", 84, metade + 60, ALTURA - 200)
    desenho.text((84, ALTURA - 110), RODAPE, font=_fonte("DejaVuSans.ttf", 26), fill="#8a9a90")
    return _png(imagem)


def _subir(png: bytes, extensao: str = "png", tipo: str = "image/png") -> str:
    url, chave = _chave()
    if not (url and chave):
        raise RuntimeError("Supabase não configurado")
    nome = f"questao-{int(time.time())}.{extensao}"
    cabecalhos = {"apikey": chave, "Authorization": f"Bearer {chave}", "Content-Type": tipo}
    subida = httpx.post(
        f"{url}/storage/v1/object/posts/{nome}", headers={**cabecalhos, "x-upsert": "true"}, content=png, timeout=60
    )
    if subida.status_code >= 300:
        raise RuntimeError(f"upload falhou {subida.status_code}: {subida.text[:150]}")
    return f"{url}/storage/v1/object/public/posts/{nome}"


async def gerar(com_video: bool = False) -> dict:
    """Monta a questão do dia sem agendar: devolve imagem (ou vídeo), pergunta e legenda."""
    noticia = _escolher_noticia()
    if noticia is None:
        raise RuntimeError("nenhuma notícia nova nos feeds")
    texto = await _formular(noticia)
    estilo = _estilo_do_dia()
    edicao = _edicao()
    if com_video:
        url = await _video(texto, estilo, edicao)
    else:
        png = _card(texto["pergunta"], estilo=estilo, edicao=edicao)
        url = _subir(png)
    _marcar_usado(noticia["link"])
    legenda = texto["legenda"] or texto["pergunta"]
    return {
        "imagem": url,
        "pergunta": texto["pergunta"],
        "legenda": legenda,
        "fonte": noticia["fonte"],
        "link": noticia["link"],
    }


async def _video(texto: dict, estilo: int = 0, edicao: int = 1) -> str:
    import asyncio
    import tempfile
    from pathlib import Path

    import video

    with tempfile.TemporaryDirectory() as pasta:
        arquivo = Path(pasta) / "reel.mp4"
        await asyncio.to_thread(video.montar, texto, arquivo, True, estilo, edicao)
        return _subir(arquivo.read_bytes(), "mp4", "video/mp4")


async def gerar_e_agendar(quando: str | None = None, com_video: bool = False) -> dict:
    pronto = await gerar(com_video=com_video)
    item = posts.agendar(pronto["imagem"], pronto["legenda"], quando)
    dados = _memoria()
    dados["ultimo_dia"] = posts._agora().date().isoformat()
    _guardar_memoria(dados)
    return {**pronto, "post": item}


async def do_dia(quando: str | None = None, com_video: bool | None = None) -> dict | None:
    """Uma questão por dia: se já saiu hoje, não repete."""
    hoje = posts._agora().date().isoformat()
    dados = _memoria()
    if dados.get("ultimo_dia") == hoje:
        return None
    if com_video is None:
        com_video = (os.environ.get("QUESTAO_VIDEO") or "1").strip() != "0"
    return await gerar_e_agendar(quando, com_video=com_video)
