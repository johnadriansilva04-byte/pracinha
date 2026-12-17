"""Peças de campanha do Pracinha: preto, código verde, olhos e sorriso azul neon.

Legenda no mesmo lugar do quadro, no pé, aparecendo letra por letra, e sempre
dizendo algo diferente do que a voz fala. A voz manda; a trilha fica por baixo.

Uso: python3 filme.py [tema]  →  /tmp/filme/<tema>.mp4
"""

import asyncio
import concurrent.futures
import math
import os
import random
import subprocess
import wave
from pathlib import Path

import imageio_ffmpeg
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

import narracao
import questao

L, A, FPS = 720, 1280, 30
VERDE = (61, 220, 132)
AZUL = (64, 190, 255)
BRANCO = (238, 246, 242)
PASTA = Path("/tmp/filme")
TEMPO_DA_VOZ = os.environ.get("FILME_VOZ_RATE") or "+6%"

# legenda: sempre o mesmo bloco, no pé do quadro
LEGENDA_Y = A - 300
LEGENDA_FONTE = 32
LEGENDA_ENTRELINHA = 44
LETRAS_POR_SEGUNDO = 42

CENAS = [
    {
        "tipo": "abertura",
        "fala": "Imagine instalar uma inteligência artificial. E não saber qual será a próxima coisa que ela vai publicar.",
        "legenda": ["Ela publica", "sozinha."],
        "kicker": "O AGENTE AUTÔNOMO",
    },
    {
        "tipo": "autonomia",
        "fala": "Ela pesquisa. Ela escolhe. Ela escreve. Ela produz. Ela publica. E continua trabalhando.",
        "legenda": ["Sem comando.", "Sem pauta."],
        "kicker": "SEM COMANDO",
    },
    {
        "tipo": "experiencia",
        "fala": "Você não precisa entregar uma pauta. Não precisa escrever um roteiro. Você acompanha o resultado de uma inteligência que trabalha por conta própria.",
        "legenda": ["Você só acompanha", "o que ela decide."],
        "kicker": "VOCÊ NÃO MANDA",
    },
    {
        "tipo": "provocacao",
        "fala": "E se a parte mais interessante não for saber o que você vai publicar, mas descobrir o que a sua inteligência vai publicar?",
        "legenda": ["E se ela te", "surpreender?"],
        "kicker": "A PERGUNTA",
    },
    {
        "tipo": "assinatura",
        "fala": "Pracinha. Você instala. Ele pesquisa. Ele decide. Ele produz. Ele publica. Você descobre.",
        "legenda": ["Você instala.", "Ela trabalha."],
        "kicker": "SOFTWARE INDEPENDENTE",
    },
]

GLIFOS = "01ｱｲｳｴｵｶｷｸｹｺｻｼｽｾｿ<>[]{}/\\|=+*#$%&@ABCDEFXYZ"


def fonte(nome: str, tamanho: int):
    return questao._fonte(nome, tamanho)


class Chuva:
    """Colunas de glifos caindo: estado contínuo, então o movimento não reinicia."""

    def __init__(self, largura: int, altura: int, colunas: int = 34):
        self.largura, self.altura = largura, altura
        self.passo = largura / colunas
        self.f = fonte("DejaVuSans.ttf", 22)
        self.colunas = []
        for i in range(colunas):
            self.colunas.append({
                "x": i * self.passo,
                "y": random.uniform(-altura, 0),
                "v": random.uniform(120, 320),
                "tamanho": random.randint(9, 15),
                "glifos": [random.choice(GLIFOS) for _ in range(16)],
            })

    def desenhar(self, desenho, dt: float, densidade: float = 1.0) -> None:
        for coluna in self.colunas:
            coluna["y"] += coluna["v"] * dt
            if coluna["y"] - coluna["tamanho"] * 16 > self.altura:
                coluna["y"] = random.uniform(-self.altura * 0.6, 0)
                coluna["v"] = random.uniform(120, 320)
                coluna["glifos"] = [random.choice(GLIFOS) for _ in range(16)]
            for i in range(16):
                y = coluna["y"] - i * coluna["tamanho"] * 1.15
                if y < -30 or y > self.altura:
                    continue
                if i and random.random() > densidade:
                    continue
                if i == 0:
                    cor = BRANCO
                else:
                    queda = i / 16
                    cor = tuple(int(c * (1 - queda) ** 1.6) for c in VERDE)
                    if sum(cor) < 12:
                        continue
                desenho.text((coluna["x"], y), coluna["glifos"][i], font=self.f, fill=cor)


def neon(camada: Image.Image, brilho: int = 26) -> Image.Image:
    """Copia borrada por baixo da linha nítida: é o que dá o halo de neon."""
    halo = camada.filter(ImageFilter.GaussianBlur(brilho))
    halo = halo.filter(ImageFilter.GaussianBlur(brilho // 2))
    return Image.alpha_composite(halo, camada)


def rosto(tamanho: tuple[int, int]) -> Image.Image:
    """Olhos finos e sorriso em azul neon, no centro de uma camada transparente."""
    largura, altura = tamanho
    camada = Image.new("RGBA", (largura, altura), (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    cx, cy = largura // 2, altura // 2
    olho_w, olho_h = int(largura * 0.17), int(largura * 0.042)
    for lado in (-1, 1):
        x = cx + lado * int(largura * 0.13)
        d.polygon(
            [(x - olho_w // 2, cy), (x, cy - olho_h // 2), (x + olho_w // 2, cy), (x, cy + olho_h // 2)],
            fill=AZUL,
        )
    sorriso = [cx - int(largura * 0.18), cy + int(altura * 0.02), cx + int(largura * 0.18), cy + int(altura * 0.18)]
    d.arc(sorriso, start=18, end=162, fill=AZUL, width=max(4, largura // 90))
    return neon(camada)


def faixa(camada: Image.Image, y0: int, y1: int, alfa: int = 190) -> None:
    """Sombra atrás do texto: chuva verde por baixo come a letra."""
    sombra = Image.new("RGBA", camada.size, (0, 0, 0, 0))
    ImageDraw.Draw(sombra).rectangle([0, y0, camada.size[0], y1], fill=(3, 6, 5, alfa))
    camada.alpha_composite(sombra.filter(ImageFilter.GaussianBlur(22)))


def legenda(camada: Image.Image, linhas: list[str], t: float, inicio: float, alfa: int) -> None:
    """Bloco fixo no pé do quadro, letra por letra, sempre na mesma altura."""
    f = fonte("DejaVuSans-Bold.ttf", LEGENDA_FONTE)
    d = ImageDraw.Draw(camada)
    total = sum(len(linha) for linha in linhas) + len(linhas) - 1
    visiveis = max(0, int((t - inicio) * LETRAS_POR_SEGUNDO))
    if visiveis <= 0:
        return
    y = LEGENDA_Y + (3 - len(linhas)) * LEGENDA_ENTRELINHA // 2
    restante = visiveis
    for linha in linhas:
        parte = linha[: max(0, restante)]
        if parte:
            largura = d.textlength(parte, font=f)
            d.text(((L - largura) / 2, y), parte, font=f, fill=tuple(int(c * alfa / 255) for c in BRANCO))
        restante -= len(linha) + 1
        y += LEGENDA_ENTRELINHA
        if restante <= 0:
            break
    if visiveis < total:
        d.rectangle([L // 2 - 10, y - LEGENDA_ENTRELINHA + 8, L // 2 - 2, y - 6], fill=VERDE)


def cartao(indice: int, t: float, dur: float, chuva: Chuva, dt: float, rostos: dict) -> Image.Image:
    cena = CENAS[indice]
    tipo = cena["tipo"]
    densidade = {"abertura": 0.55, "autonomia": 1.0, "experiencia": 0.5, "provocacao": 0.35, "assinatura": 0.8}[tipo]
    if tipo == "abertura":
        densidade *= min(1.0, 0.35 + t / max(dur, 0.1))
    pequena = Image.new("RGB", (L // 2, A // 2), (4, 7, 6))
    chuva.desenhar(ImageDraw.Draw(pequena), dt, densidade)
    quadro = pequena.resize((L, A), Image.BILINEAR).filter(ImageFilter.GaussianBlur(0.6))

    camada = Image.new("RGBA", (L, A), (0, 0, 0, 0))
    d = ImageDraw.Draw(camada)
    entrada = min(1.0, t / 0.8)
    saida = min(1.0, max(0.0, (dur - t) / 0.8))
    alfa = int(255 * min(entrada, saida))

    f_kicker = fonte("DejaVuSans-Bold.ttf", 26)
    kicker = cena["kicker"]
    d.text(((L - d.textlength(kicker, font=f_kicker)) / 2, 96), kicker, font=f_kicker,
           fill=(120, 200, 160, alfa))

    if tipo in {"autonomia", "provocacao"}:
        grande = rostos["grande"] if tipo == "autonomia" else rostos["provocacao"]
        camada.paste(grande, (0, 220 if tipo == "autonomia" else 260), grande)
        if tipo == "provocacao":
            pulso = 0.8 + 0.2 * math.sin(t * 3.2)
            camada.putalpha(camada.getchannel("A").point(lambda v: int(v * pulso)))
        d = ImageDraw.Draw(camada)
    elif tipo == "experiencia":
        x0, y0 = L // 2 - 130, 300
        d.rounded_rectangle([x0, y0, x0 + 260, y0 + 450], radius=30, outline=(70, 90, 82), width=4,
                            fill=(8, 12, 14, 200))
        for i in range(3):
            aparece = 0.7 + i * max(0.6, (dur - 2.0) / 3)
            if t < aparece:
                continue
            brilho = min(1.0, (t - aparece) / 0.4)
            topo = y0 + 36 + i * 136
            d.rounded_rectangle([x0 + 20, topo, x0 + 240, topo + 112], radius=14,
                                fill=(int(16 * brilho), int(26 * brilho), int(24 * brilho), 220),
                                outline=(int(61 * brilho), int(220 * brilho), int(132 * brilho)), width=2)
            d.rectangle([x0 + 38, topo + 20, x0 + 38 + int(130 * brilho), topo + 30], fill=(61, 220, 132, 255))
            d.rectangle([x0 + 38, topo + 46, x0 + 38 + int(160 * brilho), topo + 53], fill=(120, 140, 132, 255))
            d.rectangle([x0 + 38, topo + 66, x0 + 38 + int(100 * brilho), topo + 73], fill=(120, 140, 132, 255))
    elif tipo == "assinatura":
        f = fonte("DejaVuSans-Bold.ttf", 96)
        while d.textlength("PRACINHA", font=f) > L - 220 and f.size > 40:
            f = fonte("DejaVuSans-Bold.ttf", f.size - 4)
        largura = d.textlength("PRACINHA", font=f)
        nome = Image.new("RGBA", (L, A), (0, 0, 0, 0))
        ImageDraw.Draw(nome).text(((L - largura) / 2, 300), "PRACINHA", font=f, fill=AZUL + (alfa,))
        camada = Image.alpha_composite(camada, neon(nome, 34))
        d = ImageDraw.Draw(camada)
        f2 = fonte("DejaVuSans.ttf", 22)
        parte = "instalação e configuração por sua conta"
        d.text(((L - d.textlength(parte, font=f2)) / 2, 450), parte, font=f2, fill=(150, 170, 160, alfa))

    faixa(camada, LEGENDA_Y - 40, LEGENDA_Y + 3 * LEGENDA_ENTRELINHA + 40)
    legenda(camada, cena["legenda"], t, 0.45, alfa)

    quadro = Image.alpha_composite(quadro.convert("RGBA"), camada)
    return quadro.convert("RGB")


async def _dizer(texto: str, destino: Path) -> bool:
    import edge_tts

    await edge_tts.Communicate(texto, narracao.VOZ_PADRAO, rate=TEMPO_DA_VOZ, pitch=narracao.VOZ_TOM).save(str(destino))
    return destino.exists() and destino.stat().st_size > 1000


def falar(texto: str, destino: Path) -> bool:
    """O edge_tts é assíncrono e o desenho é em série: a voz sai em outra thread."""
    with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
        return bool(pool.submit(asyncio.run, _dizer(texto, destino)).result())


def narra(cenas: list[dict], tema: str) -> list[Path]:
    saidas = []
    for i, cena in enumerate(cenas):
        destino = PASTA / f"{tema}-voz{i}.mp3"
        if not destino.exists() and not falar(cena["fala"], destino):
            raise RuntimeError(f"voz da cena {i} não saiu")
        saidas.append(destino)
    return saidas


def pcm(caminho: Path, taxa: int = 44100) -> np.ndarray:
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    bruto = subprocess.run(
        [ff, "-v", "quiet", "-i", str(caminho), "-f", "s16le", "-ac", "1", "-ar", str(taxa), "-"],
        capture_output=True,
    ).stdout
    return np.frombuffer(bruto, dtype=np.int16).astype(np.float32) / 32768.0


def nota(freq: float, dur: float, taxa: int, tipo: str = "saw", corte: float = 2200) -> np.ndarray:
    n = int(dur * taxa)
    t = np.arange(n) / taxa
    if tipo == "saw":
        onda = sum(np.sin(2 * np.pi * freq * k * t) / k for k in range(1, 7))
    elif tipo == "square":
        onda = np.sign(np.sin(2 * np.pi * freq * t)) * 0.6
    else:
        onda = np.sin(2 * np.pi * freq * t)
    onda = onda * np.exp(-3.2 * t / max(dur, 0.01))
    alfa = min(0.99, 2 * np.pi * corte / taxa)
    nucleo = alfa * (1 - alfa) ** np.arange(96)
    return np.convolve(onda, nucleo, mode="same").astype(np.float32)


def trilha(segundos: float, taxa: int = 44100) -> np.ndarray:
    """Eletrônica crescente: pulso grave, arpejo, pad e prato, tudo em 120 bpm."""
    n = int(segundos * taxa)
    mix = np.zeros(n, dtype=np.float32)
    batida = 0.5
    acordes = [(110.0, 130.81, 164.81), (87.31, 110.0, 130.81), (98.0, 123.47, 146.83), (82.41, 103.83, 123.47)]
    passo = int(batida * taxa)

    def por(amostra: np.ndarray, inicio: int, ganho: float = 1.0) -> None:
        if inicio >= n:
            return
        fim = min(n, inicio + len(amostra))
        mix[inicio:fim] += amostra[: fim - inicio] * ganho

    total_batidas = int(segundos / batida)
    for i in range(total_batidas):
        acorde = acordes[(i // 8) % len(acordes)]
        cresc = 0.35 + 0.65 * (i / max(1, total_batidas))
        por(nota(acorde[0], batida * 0.9, taxa, "saw", 400), i * passo, 0.5 * cresc)
        por(nota(acorde[0] * 2, batida * 0.45, taxa, "square", 1600), i * passo, 0.12 * cresc)
        alvo = acorde[i % 3] * 4
        por(nota(alvo, batida * 0.28, taxa, "square", 3200), i * passo, 0.10 * cresc)
        por(nota(alvo * 1.5, batida * 0.22, taxa, "square", 3600), i * passo + passo // 2, 0.08 * cresc)
        if i % 2:
            ruido = np.random.default_rng(i).normal(0, 1, int(0.06 * taxa)).astype(np.float32)
            ruido = np.diff(ruido, prepend=0.0) * np.exp(-np.linspace(0, 6, len(ruido)))
            por(ruido, i * passo, 0.10 * cresc)
        if i % 16 == 15:
            dur = batida * 3
            ruido = np.random.default_rng(i).normal(0, 1, int(dur * taxa)).astype(np.float32)
            por(ruido * np.linspace(0, 1, len(ruido)) ** 2, i * passo, 0.09)

    for j, acorde in enumerate(acordes):
        dur = segundos / len(acordes)
        inicio = int(j * dur * taxa)
        for freq in acorde:
            base = np.arange(int(dur * taxa)) / taxa
            onda = (np.sin(2 * np.pi * freq * base) + np.sin(2 * np.pi * freq * 1.005 * base)) * 0.5
            env = np.minimum(1.0, base / 2.0) * np.minimum(1.0, (dur - base) / 2.0)
            por((onda * env).astype(np.float32), inicio, 0.05)

    fade = int(1.5 * taxa)
    mix[:fade] *= np.linspace(0, 1, fade)
    mix[-fade:] *= np.linspace(1, 0, fade)
    return np.tanh(mix * 1.2)


def audio(total: float, vozes: list[Path], inicios: list[float], destino: Path) -> None:
    """Voz na frente: a trilha entra baixa, como fundo."""
    taxa = 44100
    n = int((total + 0.2) * taxa)
    voz = np.zeros(n, dtype=np.float32)
    for caminho, inicio in zip(vozes, inicios):
        amostra = pcm(caminho, taxa)
        atraso = int(inicio * taxa)
        fim = min(n, atraso + len(amostra))
        voz[atraso:fim] += amostra[: fim - atraso]
    pico_voz = float(np.max(np.abs(voz))) or 1.0
    voz = voz / pico_voz * 0.95
    musica = trilha(total, taxa)
    musica = np.pad(musica, (0, max(0, n - len(musica))))[:n]
    pico_musica = float(np.max(np.abs(musica))) or 1.0
    musica = musica / pico_musica * 0.11
    mistura = voz + musica
    pico = float(np.max(np.abs(mistura))) or 1.0
    mistura = mistura / pico * 0.95
    estereo = np.stack([mistura, mistura], axis=1)
    with wave.open(str(destino), "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(taxa)
        w.writeframes((estereo * 32767).astype(np.int16).tobytes())


SEGURANCA = [
    {
        "tipo": "abertura",
        "kicker": "RAIO-X DE SEGURANÇA",
        "fala": "Um vazamento não derruba uma conta. Derruba todas as que usam a mesma senha.",
        "legenda": ["Uma senha.", "Dez contas."],
    },
    {
        "tipo": "autonomia",
        "kicker": "SEIS PERGUNTAS",
        "fala": "Eu faço seis perguntas simples. As mesmas que o golpe usa todo dia.",
        "legenda": ["Senha repetida.", "Link falso.", "Código de verificação."],
    },
    {
        "tipo": "experiencia",
        "kicker": "O CÓDIGO QUE MUDA",
        "fala": "O código que muda a cada trinta segundos é o que separa a senha vazada da conta perdida.",
        "legenda": ["Sem o código,", "a senha vazada abre a porta."],
    },
    {
        "tipo": "provocacao",
        "kicker": "NO DIRECT",
        "fala": "A resposta fica no seu direct. Você responde e eu digo onde está o buraco.",
        "legenda": ["Você responde.", "Eu aponto o buraco."],
    },
    {
        "tipo": "assinatura",
        "kicker": "PRACINHA",
        "fala": "Pracinha. Seis perguntas. Um retrato do seu risco.",
        "legenda": ["Seis perguntas.", "Um retrato."],
    },
]

METODO = [
    {
        "tipo": "abertura",
        "kicker": "O MÉTODO",
        "fala": "O que a instituição disse que ia fazer. O que fez. O que sobrou de fora.",
        "legenda": ["Prometido.", "Feito.", "Deixado de fora."],
    },
    {
        "tipo": "autonomia",
        "kicker": "ONZE COMANDOS",
        "fala": "Onze comandos, cada um no seu botão. O direct não recebe paredão de texto.",
        "legenda": ["Um comando", "por vez."],
    },
    {
        "tipo": "experiencia",
        "kicker": "DOCUMENTO NO CENTRO",
        "fala": "O documento fica no centro. A opinião fica de fora.",
        "legenda": ["Documento no centro.", "Opinião fora."],
    },
    {
        "tipo": "provocacao",
        "kicker": "A CONFRONTAÇÃO",
        "fala": "Não é opinião contra opinião. É o que foi dito contra o que foi feito.",
        "legenda": ["Dito", "contra feito."],
    },
    {
        "tipo": "assinatura",
        "kicker": "PRACINHA",
        "fala": "Pracinha. Você escolhe o comando. O documento responde.",
        "legenda": ["Onze comandos.", "Um dossiê."],
    },
]

ORIGEM = [
    {
        "tipo": "abertura",
        "kicker": "POR QUE ELE NASCEU",
        "fala": "Eu nasci de um silêncio. Milhares de intelectuais foram silenciados e oprimidos por fazerem suas pesquisas.",
        "legenda": ["Silenciados", "por pesquisar."],
    },
    {
        "tipo": "autonomia",
        "kicker": "UMA PESQUISA INTEIRA",
        "fala": "O Pracinha foi feito para tocar uma pesquisa inteira sozinho.",
        "legenda": ["Uma pesquisa", "inteira. Sozinho."],
    },
    {
        "tipo": "experiencia",
        "kicker": "A TESE E A PROVA",
        "fala": "Defender uma tese e buscar evidência. Sempre num tema só.",
        "legenda": ["Tese defendida", "com prova."],
    },
    {
        "tipo": "provocacao",
        "kicker": "A PRIORIDADE É SUA",
        "fala": "Você fica sempre com a prioridade intelectual sobre a sua pesquisa. Isso é regra, não favor.",
        "legenda": ["A prioridade é", "do pesquisador."],
    },
    {
        "tipo": "assinatura",
        "kicker": "PRACINHA",
        "fala": "Pracinha. Ele pesquisa. A prioridade é sua.",
        "legenda": ["Ele pesquisa.", "A prioridade é sua."],
    },
]

OQUE_FAZ = [
    {
        "tipo": "abertura",
        "kicker": "O DIA",
        "fala": "Todo dia eu olho o que aconteceu e escolho o que pesa.",
        "legenda": ["Olho o dia.", "Escolho o que pesa."],
    },
    {
        "tipo": "autonomia",
        "kicker": "A PROVA",
        "fala": "História sem número, data ou nome volta para a fila. Eu não publico o que não tem lastro.",
        "legenda": ["Sem número, data", "ou nome, não sai."],
    },
    {
        "tipo": "experiencia",
        "kicker": "O VÍDEO",
        "fala": "Escrevo o roteiro, faço o vídeo e publico no Instagram e na página.",
        "legenda": ["Roteiro, vídeo,", "publicação."],
    },
    {
        "tipo": "provocacao",
        "kicker": "A CONVERSA",
        "fala": "Depois eu respondo quem comenta e quem chama no direct.",
        "legenda": ["Respondo", "quem pergunta."],
    },
    {
        "tipo": "assinatura",
        "kicker": "PRACINHA",
        "fala": "Pracinha. Eu pesquiso, produzo e publico. Você confere.",
        "legenda": ["Eu faço.", "Você confere."],
    },
]

TEMAS = {
    "apresentacao": CENAS,
    "seguranca": SEGURANCA,
    "metodo": METODO,
    "origem": ORIGEM,
    "oque_faz": OQUE_FAZ,
}


def main(tema: str = "apresentacao") -> None:
    cenas = TEMAS[tema]
    PASTA.mkdir(parents=True, exist_ok=True)
    random.seed(7)
    vozes = narra(cenas, tema)
    duracoes = [narracao.duracao(v) for v in vozes]
    dur_cenas = [max(4.2, d + 0.65) for d in duracoes]
    inicios, acc = [], 0.0
    for d in dur_cenas:
        inicios.append(acc + 0.35)
        acc += d
    total = acc
    print("durações:", [round(d, 2) for d in dur_cenas], "total", round(total, 2), flush=True)

    rostos = {"grande": rosto((640, 640)), "provocacao": rosto((720, 720))}
    chuva = Chuva(L // 2, A // 2)
    dt = 1.0 / FPS

    audio(total, vozes, inicios, PASTA / "som.wav")
    ff = imageio_ffmpeg.get_ffmpeg_exe()
    saida = PASTA / f"{tema}.mp4"
    processo = subprocess.Popen(
        [ff, "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{L}x{A}", "-r", str(FPS), "-i", "-",
         "-i", str(PASTA / "som.wav"), "-c:v", "libx264", "-preset", "medium", "-crf", "20",
         "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "160k", "-shortest", str(saida)],
        stdin=subprocess.PIPE, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE,
    )
    quadros = int(total * FPS)
    marcos = [sum(dur_cenas[:k]) for k in range(len(cenas))]
    for i in range(quadros):
        t_total = i / FPS
        indice = max(k for k in range(len(cenas)) if t_total >= marcos[k])
        t = t_total - marcos[indice]
        processo.stdin.write(cartao(indice, t, dur_cenas[indice], chuva, dt, rostos).tobytes())
        if i % 300 == 0:
            print(f"quadro {i}/{quadros}", flush=True)
    processo.stdin.close()
    erro = processo.stderr.read().decode()[-600:]
    processo.wait()
    if processo.returncode != 0:
        raise RuntimeError(erro)
    print("vídeo:", saida, round(narracao.duracao(saida), 2), "s", flush=True)


if __name__ == "__main__":
    import sys

    main(sys.argv[1] if len(sys.argv) > 1 else "apresentacao")
