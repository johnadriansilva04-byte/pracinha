"""Ofertas de parceiro: link rastreado, texto honesto e aviso de publicidade.

Regra que manda aqui: link de afiliado é publicidade, e publicidade se
identifica. Todo texto sai com "Publicidade · link de afiliado" e com
um limite declarado do produto — VPN não faz ninguém invisível, e
prometer isso queima o perfil que levou meses para construir.

Os cliques ficam contados por nós, em `/ir/<oferta>`: o painel do
parceiro só mostra conversão, e sem contar clique não se sabe se o
texto é ruim ou se o link é que não presta.
"""
import os
import time
from datetime import datetime

import cofre

COFRE, OBJETO = "docs", "parcerias.json"
ESPERA_DIAS = 7

# Os links trazem o nosso id de afiliado; trocar por env não muda a
# oferta, só permite desligar tudo (link vazio = oferta não sai).
OFERTAS = {
    "vpn": {
        "nome": "Surfshark VPN",
        "link": os.environ.get("SURFSHARK_VPN") or
        "https://get.surfshark.net/aff_c?offer_id=2065&aff_id=52347",
        "promessa": ("O tráfego sai cifrado e o site vê o IP do servidor "
                     "deles, não o seu."),
        "limite": ("VPN não te deixa anônimo: ela troca quem vê o seu IP. "
                   "Senha fraca continua senha fraca."),
        "quando": "Wi-Fi de aeroporto, hotel e shopping.",
        "palavras": ("vpn", "wifi publico", "wi-fi publico", "ip"),
    },
    "antivirus": {
        "nome": "Surfshark Antivírus",
        "link": os.environ.get("SURFSHARK_ANTIVIRUS") or
        "https://get.surfshark.net/aff_c?offer_id=2071&aff_id=52347",
        "promessa": "Vigia arquivo e aplicativo antes de abrir.",
        "limite": ("Antivírus pega o que já é conhecido. Golpe novo no "
                   "WhatsApp ele não adivinha."),
        "quando": "PC ou celular que divide com família.",
        "palavras": ("antivirus", "virus", "malware"),
    },
    "adblock": {
        "nome": "Surfshark Bloqueador de anúncios",
        "link": os.environ.get("SURFSHARK_ADBLOCK") or
        "https://get.surfshark.net/aff_c?offer_id=2070&aff_id=52347",
        "promessa": "Corta anúncio e rastreador na página.",
        "limite": ("Bloqueador não esconde o que o site já sabe de você "
                   "pelo login."),
        "quando": "Site cheio de anúncio e página que demora a abrir.",
        "palavras": ("anuncio", "anúncio", "propaganda", "rastreador"),
    },
    "antifraude": {
        "nome": "Surfshark Proteção contra golpes",
        "link": os.environ.get("SURFSHARK_ANTIFRAUDE") or
        "https://get.surfshark.net/aff_c?offer_id=2069&aff_id=52347",
        "promessa": "Avisa quando o endereço tem cara de site falso.",
        "limite": "Aviso não substitui conferir quem pediu o PIX.",
        "quando": "Link que chega por mensagem de desconhecido.",
        "palavras": ("golpe", "phishing", "site falso", "fraude"),
    },
}

AVISO = "Publicidade · link de afiliado"


def _ler() -> dict:
    try:
        dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    except Exception:
        return {}
    return dados if isinstance(dados, dict) else {}


def _gravar(dados: dict) -> None:
    try:
        cofre.gravar(COFRE, OBJETO, dados)
    except Exception as exc:
        print(f"[parcerias] ERRO_ALTO gravando: {exc}", flush=True)


def ofertas() -> dict:
    """Só as que têm link: oferta sem link não pode sair."""
    return {k: v for k, v in OFERTAS.items() if v.get("link")}


def link(slug: str) -> str:
    return (ofertas().get(slug) or {}).get("link") or ""


def publicado(slug: str) -> str:
    """O endereço que vai na legenda: o nosso, que conta e depois desvia."""
    return f"https://app.pracinha.online/ir/{slug}"


def legenda(slug: str, com_link: bool = True) -> str:
    """Legenda de oferta: aviso primeiro, limite declarado, link por último."""
    oferta = OFERTAS.get(slug)
    if not oferta:
        return ""
    linhas = [f"{AVISO}.", "",
              f"{oferta['nome']}", oferta["promessa"],
              f"Serve para: {oferta['quando']}",
              "", f"O que isso NÃO faz: {oferta['limite']}"]
    if com_link and link(slug):
        linhas += ["", f"Link: {publicado(slug)}"]
    linhas += ["", "#seguranca #privacidade #pracinha"]
    return "\n".join(linhas)[:2200]


def narracao(slug: str) -> str:
    """Fala curta e seca. Quem narra é o Pracinha, não um vendedor."""
    oferta = OFERTAS.get(slug)
    if not oferta:
        return ""
    return " ".join([
        "Aqui é o Pracinha.",
        oferta["promessa"],
        oferta["quando"],
        "Mas presta atenção no que isso não faz:",
        oferta["limite"],
        "A oferta é paga, o link é meu, e eu aviso isso toda vez.",
        f"Está na descrição: {oferta['nome']}.",
    ])


def _saidas() -> list:
    dados = _ler()
    return dados.get("saidas") if isinstance(dados.get("saidas"), list) else []


def _quando(iso: str) -> datetime | None:
    try:
        return datetime.fromisoformat(iso)
    except (TypeError, ValueError):
        return None


def escolher(agora: datetime | None = None) -> str | None:
    """Rodízio: não repete oferta que saiu nos últimos dias nem hoje."""
    agora = agora or datetime.now()
    recentes = set()
    for saida in _saidas():
        quando = _quando(str(saida.get("quando") or ""))
        if quando and abs((agora - quando).days) < ESPERA_DIAS:
            recentes.add(str(saida.get("slug") or ""))
    livres = [s for s in ofertas() if s not in recentes]
    if not livres:
        return None
    return sorted(livres)[int(time.time() // 86400) % len(livres)]


def marcar_saida(slug: str, agora: datetime | None = None) -> None:
    agora = agora or datetime.now()
    dados = _ler()
    saidas = list(dados.get("saidas") or [])
    saidas.append({"slug": slug,
                   "quando": agora.isoformat(timespec="seconds")})
    dados["saidas"] = saidas[-200:]
    _gravar(dados)


def registrar_clique(slug: str) -> None:
    """Clique conta mesmo sem conversão: é o que mede se o texto funciona."""
    if slug not in OFERTAS:
        return
    dados = _ler()
    cliques = dados.get("cliques")
    if not isinstance(cliques, dict):
        cliques = {}
    cliques[slug] = int(cliques.get(slug) or 0) + 1
    dados["cliques"] = cliques
    _gravar(dados)


def cliques() -> dict:
    dados = _ler()
    return dados.get("cliques") if isinstance(dados.get("cliques"), dict) else {}


def resposta(assunto: str) -> str | None:
    """No direct: a pessoa perguntou de segurança; devolve a oferta certa.

    Só responde quando o assunto casa — oferta empurrada em conversa
    aleatória é o jeito mais rápido de perder seguidor.
    """
    if not assunto:
        return None
    texto = assunto.lower()
    for slug, oferta in ofertas().items():
        if any(p in texto for p in oferta.get("palavras") or ()):
            return legenda(slug)
    return None


ROTEIROS = (
    {"slug": "vpn",
     "gancho": "Você já entrou no Wi-Fi do aeroporto pedindo seu CPF?",
     "corpo": ("A rede aberta não te protege: quem montou aquele Wi-Fi "
               "vê para onde você vai. VPN não te deixa invisível, mas o "
               "site passa a ver o servidor dela, não o seu IP."),
     "fecho": "Não é sobre esconder. É sobre não entregar de graça."},
    {"slug": "vpn",
     "gancho": "Trocar de VPN não resolve senha repetida.",
     "corpo": ("A conta cai por senha igual em todo lugar, não por IP. "
               "VPN cuida do caminho; senha cuida da porta."),
     "fecho": "Cada coisa resolve um problema. Quem vende tudo, mente."},
    {"slug": "antifraude",
     "gancho": "O golpe não hackeia nada: ele pede.",
     "corpo": ("Site falso com o nome certo, pressa, boleto com desconto. "
               "O aviso de site suspeito ajuda — desde que você confira "
               "quem pediu o PIX."),
     "fecho": "Nenhum aplicativo assume o lugar da sua desconfiança."},
    {"slug": "adblock",
     "gancho": "Anúncio não é enfeite: é rastreador trabalhando.",
     "corpo": ("Cada banner carrega código que conta onde você passou. "
               "Bloqueador corta o anúncio e o rastro junto."),
     "fecho": "Página leve é página que não te segue."},
    {"slug": "antivirus",
     "gancho": "Antivírus não adivinha golpe novo.",
     "corpo": ("Ele reconhece o que já viu antes. O golpe que nasceu esta "
               "semana passa por baixo — por isso atualização e "
               "desconfiança valem mais que o programa."),
     "fecho": "Ferramenta boa é a que sabe o próprio limite."},
)


def roteiros() -> list:
    return [dict(r) for r in ROTEIROS]
