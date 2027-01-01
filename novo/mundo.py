"""Pauta única do canal (ordem do dono, 01/01/2027).

Todo assunto continua existindo — personagem, Brasil, ciência,
guerra, máquinas, comercial e longo — mas sempre volta à mesma
pergunta: você sabe o que aconteceu? Estamos no mesmo mundo?
Kids saiu da grade. A vinheta entra antes do episódio no motor,
com subtítulo do tema escrito e narrado na mesma voz, transição
suave, brasão Pracinha no canto o vídeo inteiro e vinheta alterada
de volta no fecho. O roteiro abre com a pergunta, fecha em variação
do fecho, volta a ela e pede um único CTA: seguir + comentar MUNDO.
"""
import hashlib
import re
import unicodedata

ABERTURA = "Você sabe o que aconteceu?"
RETORNO = "Estamos no mesmo mundo?"
CTA = "Segue aqui e comenta a palavra MUNDO que eu te mando o resto no direct."
PALAVRA = "MUNDO"
# Espelho de FECHOS_MESMO_MUNDO no motor (pracinha-cortes/novo/midia.py).
FECHOS = (
    "E sabe o que é mais bizarro de tudo isso? Foi uma inteligência "
    "artificial que produziu esse vídeo totalmente sozinha. Imagine.",
    "Se até eu, o Pracinha, vejo isso, por que vocês não veem?",
    "Isso não era pra você ver. Mas você viu. E agora?",
    "Mesmo planeta, mundos diferentes. Isso aconteceu de verdade.",
)
SERIES_ATIVAS = {
    "personagens", "metamorfose", "ciencia", "mundo", "comercial",
    "guerra", "maquinas", "brasil",
}


def _norm(texto):
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"[^a-z0-9 ]+", " ", texto.lower()).strip()


def fecho_para(semente=""):
    indice = hashlib.sha256(str(semente or "mundo").encode()).digest()[0]
    return FECHOS[indice % len(FECHOS)]


def fecho_de(texto):
    for fecho in FECHOS:
        if fecho in str(texto or ""):
            return fecho
    return ""


def _sem_fecho(texto):
    texto = re.sub(r"\s*(?:Segue aqui e\s+)?[Cc]omenta\b.*$", "",
                   texto).strip()
    texto = re.sub(r"\s*Estamos no mesmo mundo\?\s*$", "", texto,
                   flags=re.IGNORECASE).strip()
    for fecho in FECHOS:
        texto = texto.replace(fecho, "").strip()
    return " ".join(texto.split())


def adaptar_texto(texto, semente=""):
    """Idempotente: roteiro futuro velho entra no padrão sem duplicar."""
    texto = " ".join(str(texto or "").split()).strip()
    if not texto:
        return texto
    # Remove CTA/fecho/retorno velhos; fecho novo é variação
    # determinística do tema/texto, um CTA só: MUNDO.
    texto = _sem_fecho(texto)
    if not _norm(texto).startswith("voce sabe o que aconteceu"):
        texto = f"{ABERTURA} {texto}"
    if texto and texto[-1] not in ".?!":
        texto += "."
    return f"{texto} {fecho_para(semente or texto)} {RETORNO} {CTA}"


def adaptar_roteiro(roteiro):
    dados = dict(roteiro or {})
    if dados.get("roteiro"):
        dados["roteiro"] = adaptar_texto(dados["roteiro"],
                                         dados.get("tema") or "")
    dados["cta"] = PALAVRA
    dados["pauta"] = "estamos-no-mesmo-mundo"
    for campo in ("kids_gancho", "kids_meio", "kids_fecho",
                  "sem_narracao"):
        dados.pop(campo, None)
    return dados


def adaptar_longo(roteiro):
    """Longo: primeira cena abre a pergunta, última volta a ela."""
    dados = dict(roteiro or {})
    cenas = [dict(c) if isinstance(c, dict) else c
             for c in (dados.get("cenas") or [])]
    if cenas and isinstance(cenas[0], dict):
        fala = " ".join(str(cenas[0].get("fala") or "").split())
        if fala and not _norm(fala).startswith(
                "voce sabe o que aconteceu"):
            cenas[0]["fala"] = f"{ABERTURA} {fala}"
    if cenas and isinstance(cenas[-1], dict):
        fala = " ".join(str(cenas[-1].get("fala") or "").split())
        fala = _sem_fecho(fala)
        if fala and fala[-1] not in ".?!":
            fala += "."
        cenas[-1]["fala"] = (
            f"{fala} {fecho_para(dados.get('titulo') or fala)} "
            f"{RETORNO} {CTA}").strip()
    dados["cenas"] = cenas
    dados["cta"] = PALAVRA
    dados["pauta"] = "estamos-no-mesmo-mundo"
    descricao = str(dados.get("descricao") or "").strip()
    chamada = f"{ABERTURA} {RETORNO} {CTA}"
    if _norm(chamada) not in _norm(descricao):
        dados["descricao"] = f"{chamada}\n\n{descricao}".strip()
    return dados


def padrao_ok(texto):
    norm = _norm(texto)
    return (
        norm.startswith("voce sabe o que aconteceu")
        and "estamos no mesmo mundo" in norm
        and "segue aqui e comenta a palavra mundo" in norm
        and bool(fecho_de(texto))
        and norm.count("comenta a palavra") == 1)
