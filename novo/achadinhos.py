"""Achadinhos: produto da vitrine virando comercial narrado.

A vitrine Collshp é da Shopee e expõe o catálogo por uma API GraphQL
pública — a mesma que a página da loja usa. Aqui a gente lê essa lista
(com foto, preço, desconto e o link de afiliado de cada item), escolhe
um que ainda não saiu e manda pro motor virar vídeo: fotos em
movimento, narração, preço na tela e CTA.

Dois gatilhos: os horários de ACHADINHO_HORAS (o bot garimpa sozinho)
e a fila do Muse (/muse/achadinho), que pode mandar a narração pronta
ou só apontar o produto. Publica como Reel no Instagram, vídeo na
Página, vídeo no YouTube, Pin no Pinterest e TikTok — cada canal com
recibo (no TikTok, sem auditoria do app, cai como rascunho no inbox
e o aviso diz isso; nunca chamar rascunho de publicado).

TikTok Shop (ordem do dono 27/12/2026, loja dele já ativa): terceira
fonte do rodízio dos slots, ao lado da vitrine Shopee e dos produtos
da casa. O catálogo da loja vem de TIKTOK_SHOP_PRODUTOS_JSON (lista
com nome, preco, imagens e link de cada produto) porque a Content
Posting API não expõe a vitrine nem anexa produto ao vídeo — a
âncora do produto só entra no app, ao postar o rascunho. Sem produto
cadastrado, o slot cai pra vitrine Shopee e nada quebra. Palavra do
funil: LOJA (direct entrega o link da loja; ver novo/ofertas.py).
"""
import json
import os
import random
import re
import time
import unicodedata
import urllib.request
from datetime import datetime

import cofre
import pagamento
import vitrine
from . import aviso, grade, mundo, pinterest, registro as reg_mod, tiktok, trava, youtube

GQL = "https://collshp.com/api/v3/gql/"
IMG = "https://cf.shopee.com.br/file/"
COFRE, OBJETO = "docs", "achadinhos.json"
CATALOGO_VALIDADE_S = 6 * 3600
MAX_PAGINAS = 15


def _cfg_achados():
    """Horários e slug da vitrine, do ambiente."""
    # So grade vigente (inspecao 29/12): horario velho no .env
    # (10:30/16:30) nao publica fora de 6h30/11h30/19h30.
    horas = [h.strip() for h in
             (os.environ.get("ACHADINHO_HORAS") or "").split(",")
             if h.strip() in grade.VAGAS_HORAS]
    slug = ""
    link = (os.environ.get("VITRINE_LINK") or "").strip()
    m = re.search(r"collshp\.com/([A-Za-z0-9_-]+)", link)
    if m:
        slug = m.group(1)
    return horas, slug or "pracinhafeb"


def _ler():
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    return dados if isinstance(dados, dict) else {}


def _gravar(dados: dict) -> None:
    cofre.gravar(COFRE, OBJETO, dados)


def _brl(valor) -> str:
    """Preço da Shopee vem em 1/100000 de real: 3990000 -> R$ 39,90."""
    try:
        v = float(valor) / 100000
    except (TypeError, ValueError):
        return ""
    if v <= 0:
        return ""
    s = f"{v:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")
    return f"R$ {s}"


def _gql(query: str, variables: dict, teto=30) -> dict:
    corpo = json.dumps({"query": query, "variables": variables}).encode()
    req = urllib.request.Request(
        GQL, data=corpo, method="POST",
        headers={"Content-Type": "application/json",
                 "User-Agent": "Mozilla/5.0",
                 "Referer": "https://collshp.com/"})
    with urllib.request.urlopen(req, timeout=teto) as r:
        dados = json.loads(r.read().decode("utf-8") or "{}")
    if dados.get("errors"):
        raise RuntimeError(f"collshp gql: {dados['errors'][0].get('message')}")
    return dados.get("data") or {}


_QUERY = """
query($urlSuffix:String,$page:LinktreelandingpagePaginationInput,
      $uuId:String,$deviceId:String,$cid:String){
  storefrontProductList(urlSuffix:$urlSuffix,page:$page,
    uuId:$uuId,deviceId:$deviceId,cid:$cid){
    itemList{linkId link linkName image itemCard}
    pagination{offset limit hasMore totalCount}
  }
}"""


# --- Escrita bonita do achadinho -------------------------------------
# Título cru de anúncio da Shopee é palavra solta pra busca ("Boa
# criança carrinho de criança assento extensão placa voando pena...")
# e preço sem desconto virava "De R$ 54,63 por R$ 54,63 (-0%)".
# Aqui o nome vira nome curto de produto e "de/por" só com desconto
# real — vale pra narração, legenda, tela do vídeo e aviso.

_SOLTAS = {
    "boa", "bom", "otimo", "otima", "excelente", "novo", "nova",
    "original", "promocao", "oferta", "desconto", "frete", "gratis",
    "envio", "imediato", "pronta", "entrega", "qualidade", "barato",
    "barata", "imperdivel", "aproveite", "corre", "ultimas",
    "unidades", "estoque", "vendido", "vendidos", "top", "melhor",
    "super", "mega", "ultra", "premium", "luxo", "profissional",
}
_MARCAS = {"bluetooth": "Bluetooth", "iphone": "iPhone",
           "android": "Android", "samsung": "Samsung",
           "xiaomi": "Xiaomi", "shopee": "Shopee", "wifi": "Wi-Fi"}
_LIGACOES = {"de", "da", "do", "das", "dos", "com", "para", "pra",
             "e", "em", "no", "na", "a", "o", "as", "os", "um", "uma"}


def _chave(palavra: str) -> str:
    return unicodedata.normalize("NFKD", palavra.lower()).encode(
        "ascii", "ignore").decode()


def _palavras(nome: str) -> list[str]:
    texto = re.sub(r"https?://\S+|#\S+", " ", str(nome or ""))
    texto = re.sub(r"[\[\(][^\]\)]*[\]\)]", " ", texto)
    # primeiro pedaço antes de separador de anúncio costuma ser o nome
    pedacos = [t.strip() for t in re.split(r"[|•/;:]+|\s[-–—]\s", texto)
               if len(t.split()) >= 2]
    if pedacos:
        texto = pedacos[0]
    return re.findall(r"[A-Za-zÀ-ÖØ-öø-ÿ0-9]+(?:[.,][0-9]+)?", texto)


def _arrumar_caixa(palavras: list[str]) -> str:
    saida = []
    for i, w in enumerate(palavras):
        if _chave(w) in _MARCAS:
            saida.append(_MARCAS[_chave(w)])
        elif len(w) >= 2 and w.isupper():
            saida.append(w)                      # sigla: TWS, USB, LED
        elif i == 0:
            saida.append(w[:1].upper() + w[1:].lower())
        else:
            saida.append(w.lower())
    return " ".join(saida)


def nome_bonito(nome: str) -> str:
    """Nome curto e legível do produto, sem palavra solta de anúncio."""
    palavras = [w for w in _palavras(nome) if _chave(w) not in _SOLTAS]
    if not palavras:
        return "Achadinho"
    chaves = [_chave(w) for w in palavras]
    repetiu = len(chaves) != len(set(
        c for c in chaves if c not in _LIGACOES))
    # Título entupido de palavra-chave: ancora no "X de Y" do anúncio
    # (ex.: "carrinho de criança") e guarda só um complemento.
    if len(palavras) > 9 or repetiu:
        for i in range(1, len(palavras) - 1):
            if chaves[i] == "de" and chaves[i - 1] not in _LIGACOES \
                    and chaves[i + 1] not in _LIGACOES:
                cabeca = palavras[i - 1:i + 2]
                resto = [w for w in palavras[i + 2:]
                         if _chave(w) not in _LIGACOES
                         and _chave(w) not in {_chave(c) for c in cabeca}]
                if resto:
                    adjetivo = next(
                        (w for w in resto[1:]
                         if _chave(w).endswith(
                             ("ado", "ada", "ido", "ida", "avel", "ivel"))),
                        "")
                    cabeca += ["com", resto[0]] + ([adjetivo] if adjetivo
                                                   else [])
                return _arrumar_caixa(cabeca)
    vistas, limpas = set(), []
    for w in palavras:
        c = _chave(w)
        if c in vistas and c not in _LIGACOES:
            continue
        if c in _LIGACOES and (not limpas
                               or _chave(limpas[-1]) in _LIGACOES):
            continue
        vistas.add(c)
        limpas.append(w)
    while limpas and _chave(limpas[-1]) in _LIGACOES:
        limpas.pop()
    return _arrumar_caixa(limpas[:8]) or "Achadinho"


def _valor(preco: str) -> float:
    try:
        return float(str(preco or "").replace("R$", "").strip()
                     .replace(".", "").replace(",", "."))
    except ValueError:
        return 0.0


def desconto_real(p: dict) -> int:
    """Percentual só quando o preço antigo é maior de verdade."""
    preco, antigo = _valor(p.get("preco")), _valor(p.get("preco_antigo"))
    if not preco or antigo <= preco:
        return 0
    try:
        declarado = int(p.get("desconto") or 0)
    except (TypeError, ValueError):
        declarado = 0
    return declarado if 0 < declarado < 100 else round(
        (1 - preco / antigo) * 100)


def oferta_texto(p: dict) -> str:
    """'De X por Y (-Z%)' só com desconto real; senão só o preço."""
    desconto = desconto_real(p)
    if desconto and p.get("preco_antigo") and p.get("preco"):
        return (f"De {p['preco_antigo']} por {p['preco']} "
                f"(-{desconto}%)")
    return f"Por {p['preco']}" if p.get("preco") else ""


_CANAIS = {"instagram": "Instagram", "pagina": "Página do Facebook",
           "youtube": "YouTube", "pinterest": "Pinterest",
           "tiktok": "TikTok"}


def aviso_texto(p: dict, oferta: str, recibos: dict) -> str:
    """Aviso pro dono limpo: nome bonito, preço certo, sem id cru."""
    cabeca = ("🏠 *Da casa Pracinha no ar*" if p.get("produto_proprio")
              else "🛍️ *Achadinho do dia no ar*")
    linhas = [cabeca, "", nome_bonito(p.get("nome"))
              if not p.get("produto_proprio") else p["nome"]]
    if oferta:
        linhas.append(oferta)
    canais = []
    for canal, recibo in sorted((recibos or {}).items()):
        nome = _CANAIS.get(canal, canal.capitalize())
        valor = str(recibo or "")
        if canal == "tiktok" and "rascunho" in valor:
            # rascunho não é publicação: o dono termina no app e, se
            # for produto da loja, anexa o produto da vitrine ali —
            # a API não faz essa âncora.
            extra = (" — anexar o produto da vitrine ao postar"
                     if p.get("fonte") == "tiktok_shop" else "")
            canais.append(f"• TikTok: rascunho no app{extra}")
        # link pode ficar; id numérico cru não diz nada pro dono
        elif valor.startswith("http"):
            canais.append(f"• {nome}: {valor}")
        else:
            canais.append(f"• {nome} ✓")
    if canais:
        linhas += ["", *canais]
    return "\n".join(linhas)


def _produto_bruto(item: dict) -> dict | None:
    """Normaliza um item da vitrine; None se não dá pra publicar."""
    card = (item.get("itemCard") or {}).get("itemCardDisplayedAsset") or {}
    dados = (item.get("itemCard") or {}).get("itemData") or {}
    if dados.get("isSoldOut"):
        return None
    imagens = [IMG + str(h) for h in (card.get("images") or [])[:8]
               if str(h).strip()]
    if not imagens and item.get("image"):
        imagens = [IMG + str(item["image"])]
    if not imagens:
        return None
    preco_card = ((dados.get("itemCardDisplayPrice") or {}))
    preco = _brl(preco_card.get("price") or
                 (card.get("displayPrice") or {}).get("price"))
    antigo = _brl(preco_card.get("strikethroughPrice") or
                  preco_card.get("originalPrice"))
    try:
        desconto = int(preco_card.get("discount") or 0)
    except (TypeError, ValueError):
        desconto = 0
    vendidos = str(((dados.get("itemCardDisplaySoldCount") or {})
                    .get("historicalSoldCountText")) or "").strip()
    if not vendidos:
        vendidos = str((card.get("soldCount") or {}).get("text") or "")
    if not desconto or _valor(antigo) <= _valor(preco):
        antigo, desconto = "", 0
    return {
        "id": str(item.get("linkId") or item.get("itemId") or ""),
        "nome": nome_bonito(str(item.get("linkName") or "")),
        "link": str(item.get("link") or item.get("h5Link") or "").strip(),
        "imagens": imagens,
        "preco": preco,
        "preco_antigo": antigo,
        "desconto": desconto,
        "vendidos": vendidos,
    }


def catalogo(cfg=None, forcar=False) -> list[dict]:
    """Lista de produtos da vitrine, com cache de 6h no cofre."""
    estado = _ler()
    cat = estado.get("catalogo") or []
    if not forcar and cat and \
            time.time() - float(estado.get("catalogo_em") or 0) \
            < CATALOGO_VALIDADE_S:
        return cat
    _, slug = _cfg_achados()
    uid = "11111111-2222-3333-4444-555555555555"
    itens, offset = [], "0"
    for _ in range(MAX_PAGINAS):
        dados = _gql(_QUERY, {
            "urlSuffix": slug,
            "page": {"offset": offset, "limit": "50"},
            "uuId": uid, "deviceId": uid, "cid": "br"})
        bloco = ((dados.get("storefrontProductList") or {})
                 .get("itemList") or [])
        if not bloco:
            break
        for bruto in bloco:
            p = _produto_bruto(bruto)
            if p and p["nome"] and p["link"]:
                itens.append(p)
        pag = ((dados.get("storefrontProductList") or {})
               .get("pagination") or {})
        if not pag.get("hasMore"):
            break
        offset = str(int(offset) + 50)
    estado["catalogo"] = itens
    estado["catalogo_em"] = time.time()
    _gravar(estado)
    return itens


def _capa_url() -> str:
    base = (os.environ.get("PUBLIC_URL")
            or "https://app.pracinha.online").rstrip("/")
    return f"{base}/capa.png"


def _preco_texto(valor) -> str:
    """Preço do cadastro da loja: número vira R$; texto passa como veio."""
    if isinstance(valor, (int, float)) and valor > 0:
        s = f"{float(valor):,.2f}".replace(",", "X").replace(".", ",") \
            .replace("X", ".")
        return f"R$ {s}"
    texto = str(valor or "").strip()
    return texto if texto.startswith("R$") or not texto else f"R$ {texto}"


def catalogo_tiktok_shop() -> list[dict]:
    """Produtos da loja do dono no TikTok Shop, do ambiente.

    TIKTOK_SHOP_PRODUTOS_JSON: lista de {nome, preco, preco_antigo,
    imagens: [url...], link}. Item sem nome ou sem foto não entra —
    vídeo de produto sem foto do produto é defeito, não achadinho.
    """
    bruto = (os.environ.get("TIKTOK_SHOP_PRODUTOS_JSON") or "").strip()
    if not bruto:
        return []
    try:
        itens = json.loads(bruto)
    except ValueError:
        return []
    if not isinstance(itens, list):
        return []
    loja_link = (os.environ.get("TIKTOK_SHOP_LINK")
                 or "https://www.tiktok.com/@j_adrianprimeiro").strip()
    saida = []
    for i, item in enumerate(itens):
        if not isinstance(item, dict):
            continue
        nome = nome_bonito(str(item.get("nome") or ""))
        imagens = [str(u).strip() for u in (item.get("imagens") or [])
                   if str(u).strip().startswith("http")][:8]
        if not nome or nome == "Achadinho" or not imagens:
            continue
        preco = _preco_texto(item.get("preco"))
        antigo = _preco_texto(item.get("preco_antigo"))
        if _valor(antigo) <= _valor(preco):
            antigo = ""
        saida.append({
            "id": str(item.get("id") or f"ttshop-{i}-{hashlib_id({'link': nome})}"),
            "nome": nome,
            "link": str(item.get("link") or loja_link).strip(),
            "imagens": imagens,
            "preco": preco,
            "preco_antigo": antigo,
            "desconto": int(item.get("desconto") or 0),
            "vendidos": str(item.get("vendidos") or ""),
            "fonte": "tiktok_shop",
        })
    return saida


def _escolher_tiktok_shop(excluir: set | None = None) -> dict | None:
    """Sorteia produto da loja ainda não postado; recomeça o ciclo."""
    estado = _ler()
    postados = estado.get("postados") or {}
    cat = [p for p in catalogo_tiktok_shop()
           if p["id"] not in postados
           and p["id"] not in (excluir or set())]
    if not cat:
        cat = catalogo_tiktok_shop()
    return random.choice(cat) if cat else None


# Rodízio dos slots do achadinho: vitrine Shopee e TikTok Shop.
# Produto da casa FORA do rodízio (reclamação do dono 28/12): a
# única imagem era a capa do ebook parada na tela, com preço da
# fila por cima. Casa só volta com cena de verdade (personagem
# trabalhando, como na série Comercial), nunca capa estática.
TIPOS_SLOT = ("vitrine", "tiktokshop")


def proximo_tipo(desejado: str, tem_shop: bool) -> tuple:
    """(tipo deste slot, tipo do próximo) a partir do desejado."""
    if desejado not in TIPOS_SLOT:
        desejado = "vitrine"
    if desejado == "tiktokshop" and not tem_shop:
        return "vitrine", "tiktokshop"
    seguinte = TIPOS_SLOT[(TIPOS_SLOT.index(desejado) + 1) % len(TIPOS_SLOT)]
    return desejado, seguinte


def _catalogo_proprio() -> list[dict]:
    """Produtos da casa (Método, Código, beta) no formato do comercial.

    O link público só existe pro Método — Código e beta fecham no
    direct, então a CTA deles é comentar a palavra-gatilho.
    """
    capa = _capa_url()
    metodo_link = (os.environ.get("METODO_LINK")
                   or "https://pracinha.online/metodo").strip()
    itens = [
        {"id": "proprio-metodo",
         "nome": "Método Pracinha — ebook completo",
         "descricao": "análise, conformidade e leitura de disputas",
         "preco": pagamento.reais(pagamento.preco()),
         "link": metodo_link, "palavra": "METODO"},
        {"id": "proprio-codigo",
         "nome": "Código-fonte do Pracinha",
         "descricao": "o pacote completo, instala no teu nome",
         "preco": pagamento.reais(pagamento.preco_cheio()),
         "link": "", "palavra": "CODIGO"},
        {"id": "proprio-beta",
         "nome": "Pracinha no valor do beta",
         "descricao": "código + manual de instalação, pagamento único",
         "preco": pagamento.reais(pagamento.preco_inscricao()),
         "link": "", "palavra": "ADOTA"},
    ]
    saida = []
    for it in itens:
        if not it["preco"]:
            continue
        it.update({"imagens": [capa], "preco_antigo": "",
                   "desconto": 0, "vendidos": "",
                   "produto_proprio": True})
        saida.append(it)
    return saida


def _escolher_proprio(excluir: set | None = None) -> dict | None:
    """Sorteia produto da casa ainda não postado; recomeça o ciclo."""
    estado = _ler()
    postados = estado.get("postados") or {}
    cat = [p for p in _catalogo_proprio()
           if p["id"] not in postados
           and p["id"] not in (excluir or set())]
    if not cat:
        cat = _catalogo_proprio()
    return random.choice(cat) if cat else None


def _norm_nome(nome: str) -> str:
    return re.sub(r"\s+", " ", str(nome or "").lower()).strip()


def escolher(excluir: set | None = None,
             produto: dict | None = None) -> dict | None:
    """Sorteia um produto não postado; produto pedido tem prioridade."""
    estado = _ler()
    postados = estado.get("postados") or {}
    ids = set(postados.keys())
    nomes = {_norm_nome(v.get("nome")) for v in postados.values()
             if isinstance(v, dict)} | \
        {_norm_nome(k) for k in postados}
    if produto:
        cat = catalogo()
        alvo = str(produto.get("id") or produto.get("linkId") or "")
        link = str(produto.get("link") or "")
        nome = str(produto.get("nome") or "").lower()
        for p in cat:
            if (alvo and p["id"] == alvo) or \
                    (link and p["link"] == link) or \
                    (nome and nome in p["nome"].lower()):
                return p
        # produto fora do catálogo: monta com o que veio no pedido
        if produto.get("imagens"):
            return {
                "id": alvo or link or nome,
                "nome": produto.get("nome") or "Achadinho",
                "link": link,
                "imagens": [str(u) for u in produto["imagens"]][:8],
                "preco": produto.get("preco") or "",
                "preco_antigo": produto.get("preco_antigo") or "",
                "desconto": int(produto.get("desconto") or 0),
                "vendidos": produto.get("vendidos") or "",
                "fonte": produto.get("fonte") or "",
            }
        return None
    cat = [p for p in catalogo()
           if p["id"] not in ids
           and _norm_nome(p["nome"]) not in nomes
           and p["id"] not in (excluir or set())]
    if not cat:
        # vitrine inteira já saiu: recomeça o ciclo ignorando o nome
        cat = [p for p in catalogo() if p["id"] not in ids]
    return random.choice(cat) if cat else None


def _narracao_base(p: dict, palavra: str) -> str:
    """Roteiro base do comercial; o Muse pode mandar o dele pronto."""
    if p.get("produto_proprio"):
        partes = [f"{p['nome']}: {p.get('descricao') or 'fechado pela casa'}."]
        if p["preco"]:
            partes.append(f"Por {p['preco']}.")
        partes.append(
            f"Comenta {palavra} aqui embaixo que eu te explico como "
            "conseguir o teu.")
        return " ".join(partes)
    if p.get("fonte") == "tiktok_shop":
        partes = [f"Da minha loja no TikTok Shop: "
                  f"{nome_bonito(p['nome'])}."]
    else:
        partes = [f"Achadinho do dia: {nome_bonito(p['nome'])}."]
    if desconto_real(p):
        partes.append(
            f"De {p['preco_antigo']} por apenas {p['preco']} — "
            f"{desconto_real(p)}% de desconto.")
    elif p["preco"]:
        partes.append(f"Por apenas {p['preco']}.")
    if p["vendidos"]:
        partes.append(f"{p['vendidos']} já garantiram o seu.")
    if p.get("fonte") == "tiktok_shop":
        partes.append(
            f"Comenta {palavra} que eu te mando o link, ou toca na "
            "vitrine do meu perfil no TikTok.")
    else:
        partes.append(
            f"Corre que o preço bom acaba. Comenta {palavra} que eu te "
            "mando o link na hora.")
    return " ".join(partes)


def _narracao(p: dict, palavra: str = "MUNDO") -> str:
    """Comercial também volta à pauta única e fecha em MUNDO."""
    return mundo.adaptar_texto(_narracao_base(p, "MUNDO"))


def _legenda(p: dict, palavra: str = "MUNDO") -> str:
    if p.get("produto_proprio"):
        linhas = ["🏠 Da casa Pracinha", "", p["nome"]]
        if p.get("descricao"):
            linhas.append(p["descricao"])
        if p["preco"]:
            linhas.append(f"Por {p['preco']}")
        linhas += ["", "Você sabe o que aconteceu? Estamos no mesmo mundo?",
                   "Segue aqui e comenta a palavra MUNDO que eu te mando o resto no direct. 👇",
                   "", "#fyp #foryou #pracinha #metodo #codigo"]
        return "\n".join(linhas)[:2200]
    if p.get("fonte") == "tiktok_shop":
        linhas = ["🔥 Da minha loja no TikTok Shop", "",
                  nome_bonito(p["nome"])]
    else:
        linhas = ["🔥 Achadinho do dia", "", nome_bonito(p["nome"])]
    if desconto_real(p):
        linhas.append(f"De {p['preco_antigo']} por {p['preco']} "
                      f"({desconto_real(p)}% OFF)")
    elif p["preco"]:
        linhas.append(f"Por {p['preco']}")
    if p["vendidos"]:
        linhas.append(p["vendidos"])
    if p.get("fonte") == "tiktok_shop":
        perfil = (os.environ.get("TIKTOK_PERFIL")
                  or "@j_adrianprimeiro").strip()
        linhas += ["", f"🛒 Na vitrine do perfil {perfil}",
                   "Você sabe o que aconteceu? Estamos no mesmo mundo?",
                   "Segue aqui e comenta a palavra MUNDO que eu te mando o resto no direct. 👇",
                   "", "#fyp #viral #tiktokshop #achadinhos #pracinha"]
    else:
        linhas += ["", "Você sabe o que aconteceu? Estamos no mesmo mundo?",
                   "Segue aqui e comenta a palavra MUNDO que eu te mando o resto no direct. 🛒",
                   "", "#fyp #foryou #achadinhos #shopee #pracinha"]
    return "\n".join(linhas)[:2200]


def _motor_post(cfg, pedido: dict, teto=1800) -> dict:
    corpo = json.dumps(pedido).encode("utf-8")
    cab = {"Content-Type": "application/json"}
    if getattr(cfg, "cortes_chave", ""):
        cab["X-Cortes-Chave"] = cfg.cortes_chave
    req = urllib.request.Request(
        f"{cfg.cortes_url}/comercial", data=corpo, method="POST",
        headers=cab)
    try:
        with urllib.request.urlopen(req, timeout=teto) as r:
            return json.loads(r.read().decode("utf-8") or "{}")
    except urllib.error.HTTPError as exc:
        detalhe = exc.read().decode("utf-8", "replace")[:300]
        raise RuntimeError(f"motor /comercial HTTP {exc.code}: {detalhe}")


def _publicar(cfg, publicador, registro, p: dict, episodio: dict,
              palavra: str) -> dict:
    """Mesmo vídeo do comercial em todos os canais, cada um com recibo."""
    titulo = (p["nome"] if p.get("produto_proprio")
              else nome_bonito(p["nome"]))[:100]
    descricao = _legenda(p, palavra)
    item = {"imagem": episodio["video"], "capa": episodio.get("capa"),
            "legenda": descricao, "tema": titulo,
            "formato": "comercial",
            "filme": episodio.get("chave") or "comercial",
            "conferencia": episodio.get("conferencia") or {}}
    # Trava igual à da grade (28/12): achadinho publicava direto nos
    # canais sem conferir chiado/capa/marca — comercial torto ou de
    # cache velho sem conferência não vai ao ar em canal nenhum.
    try:
        motivos = trava.conferir(item, [], [])
    except Exception as exc:
        motivos = [f"trava nao conseguiu conferir: {exc}"]
    if motivos:
        registro.gravar("achadinhos", "TRAVA_BARROU",
                        "; ".join(motivos)[:300],
                        episodio.get("chave") or "")
        raise RuntimeError("trava barrou achadinho: "
                           + "; ".join(motivos))
    recibos, erros = {}, []
    if cfg.ig_id and cfg.ig_token:
        try:
            recibos["instagram"] = publicador._instagram(item)
        except Exception as exc:
            erros.append(f"instagram: {exc}")
    if cfg.fb_page_id:
        try:
            recibos["pagina"] = publicador._pagina(item)
        except Exception as exc:
            erros.append(f"pagina: {exc}")
    try:
        if youtube.autorizado():
            recibos["youtube"] = youtube.publicar(
                episodio["video"], titulo, descricao)
    except Exception as exc:
        erros.append(f"youtube: {exc}")
    try:
        if tiktok.autorizado():
            # sem auditoria cai rascunho no inbox; o recibo diz
            # "rascunho" e o aviso ao dono repete isso, sem fingir
            # publicação. Âncora de produto do Shop só no app.
            recibos["tiktok"] = tiktok.publicar(
                episodio["video"], descricao)
    except Exception as exc:
        erros.append(f"tiktok: {exc}")
    try:
        if pinterest.autorizado():
            recibos["pinterest"] = pinterest.publicar(
                episodio.get("capa") or episodio["video"], titulo,
                descricao,
                link=p["link"] or (os.environ.get("SITE_URL")
                                   or "https://pracinha.online"))
    except Exception as exc:
        erros.append(f"pinterest: {exc}")
    if erros and not recibos:
        raise RuntimeError("; ".join(erros))
    return {"recibos": recibos, "erros": erros}


def _produzir_um(cfg, publicador, registro, produto=None,
                 narracao=None, proprio=False, tipo=None) -> dict:
    tipo = tipo or ("proprio" if proprio else "vitrine")
    if tipo == "proprio":
        # Trava 28/12: capa do ebook parada não publica mais.
        tipo = "vitrine"
    if tipo == "proprio":
        p = _escolher_proprio()
        if not p:
            raise RuntimeError("sem produto da casa publicável")
        palavra = p["palavra"]
    elif tipo == "tiktokshop":
        palavra = "LOJA"
        p = _escolher_tiktok_shop()
        if not p:
            raise RuntimeError(
                "TikTok Shop sem produto cadastrado "
                "(TIKTOK_SHOP_PRODUTOS_JSON)")
    else:
        palavra = vitrine.vitrines()[0]["palavra"]
        p = escolher(produto=produto)
        if not p:
            raise RuntimeError("vitrine sem produto publicável")
        if p.get("fonte") == "tiktok_shop":
            palavra = "LOJA"
    if not p.get("produto_proprio"):
        p = {**p, "nome": nome_bonito(p["nome"])}
    palavra = "MUNDO"  # pauta única: produto também fecha em MUNDO
    if narracao is None:
        narracao = _narracao(p, palavra)
    else:
        narracao = mundo.adaptar_texto(narracao)
    oferta = p["preco"] or "" if p.get("produto_proprio") \
        else oferta_texto(p)
    prefixo = ("Da casa: " if p.get("produto_proprio")
               else "TikTok Shop: " if p.get("fonte") == "tiktok_shop"
               else "Achadinho: ")
    pedido = {
        "titulo": prefixo + p["nome"][:60],
        "narracao": narracao,
        "imagens": p["imagens"][:6],
        "textos": {
            "titulo": p["nome"][:80],
            "oferta": oferta,
            "cta": "Segue aqui e comenta a palavra MUNDO",
        },
        "serie": "proprios" if p.get("produto_proprio") else "achadinhos",
        "chave": f"{'proprio' if p.get('produto_proprio') else 'ttshop' if p.get('fonte') == 'tiktok_shop' else 'achadinho'}-{p['id'] or hashlib_id(p)}",
    }
    registro.gravar("achadinhos", "PRODUZINDO",
                    f"{p['nome'][:60]} — {len(p['imagens'])} fotos",
                    pedido["chave"])
    episodio = _motor_post(cfg, pedido)
    if not episodio.get("video"):
        raise RuntimeError(f"motor devolveu comercial inválido: {episodio}")
    saida = _publicar(cfg, publicador, registro, p, episodio, palavra)
    estado = _ler()
    postados = estado.setdefault("postados", {})
    agora_iso = datetime.now(grade.FUSO).isoformat(timespec="seconds")
    postados[p["id"]] = {"quando": agora_iso, "nome": p["nome"]}
    estado["ultimo"] = {"produto": p["nome"], "quando": agora_iso,
                        "recibos": saida["recibos"]}
    _gravar(estado)
    registro.gravar("achadinhos", "PUBLICOU",
                    f"{p['nome'][:60]} -> "
                    + ",".join(sorted(saida["recibos"])),
                    pedido["chave"])
    try:
        aviso._enviar(aviso_texto(p, oferta, saida["recibos"]))
    except Exception as exc:
        registro.gravar("achadinhos", "ERRO_ALTO",
                        f"aviso telegram: {exc}")
    return {"produto": p["nome"], "recibos": saida["recibos"],
            "erros": saida["erros"], "video": episodio["video"]}


def hashlib_id(p: dict) -> str:
    import hashlib
    return hashlib.sha256(p["link"].encode()).hexdigest()[:10]


def agendar(pedido: dict) -> dict:
    """Fila do Muse: comercial enfileirado pra próxima volta livre."""
    estado = _ler()
    fila = estado.setdefault("fila_muse", [])
    item = {"id": f"muse-{int(time.time())}",
            "criado_em": time.time(),
            "pedido": pedido or {}}
    fila.append(item)
    _gravar(estado)
    return {"id": item["id"], "status": "na_fila"}


def listar_fila() -> list[dict]:
    estado = _ler()
    return estado.get("fila_muse") or []


def pendentes() -> int:
    return len(listar_fila())


def _na_janela(agora) -> bool:
    horas, _ = _cfg_achados()
    for hora in horas:
        try:
            hh, mm = hora.split(":")
            alvo = agora.replace(hour=int(hh), minute=int(mm),
                                 second=0, microsecond=0)
        except Exception:
            continue
        if 0 <= (agora - alvo).total_seconds() <= 20 * 60:
            return True
    return False


def tick(cfg, publicador, registro=None, agora=None) -> dict:
    """Uma volta: primeiro a fila do Muse, depois o slot do horário."""
    registro = registro or reg_mod.Registro(cfg.data_dir)
    agora = agora or datetime.now(grade.FUSO)
    estado = _ler()
    fila = estado.get("fila_muse") or []
    if fila and not _na_janela(agora):
        return {"feito": "nada", "pendentes": len(fila),
                "motivo": "fora do horario autorizado do achadinho"}
    if fila:
        item = fila.pop(0)
        _gravar(estado)
        try:
            pedido = item.get("pedido") or {}
            return {"feito": "muse", "id": item["id"],
                    **_produzir_um(cfg, publicador, registro,
                                   produto=pedido.get("produto"),
                                   narracao=pedido.get("narracao"),
                                   tipo=pedido.get("tipo"))}
        except Exception as exc:
            item["tentativas"] = int(item.get("tentativas") or 0) + 1
            if item["tentativas"] >= 5 and "ocupado" not in str(exc):
                # Desistiu de vez: sai da fila e registra, senão um item
                # quebrado tranca todos os outros atrás dele.
                registro.gravar("achadinhos", "FILA_DESCARTADA",
                                f"{item['id']}: {exc}")
            else:
                estado = _ler()
                estado.setdefault("fila_muse", []).insert(0, item)
                _gravar(estado)
            registro.gravar("achadinhos", "ERRO_ALTO",
                            f"muse {item['id']}: {exc}")
            return {"feito": "muse", "id": item["id"], "erro": str(exc)[:300]}
    horas, _ = _cfg_achados()
    marca = agora.strftime("%Y-%m-%d")
    # Achadinho só em horário autorizado (ordem 29/12/2026): sem
    # ACHADINHO_HORAS no .env, nenhum slot — 10:30/16:30 eram padrão
    # inventado fora da grade. Slot perdido (>20min) pula, não
    # publica atrasado em horário que não existe.
    slots = estado.setdefault("slots", {})
    for hora in horas:
        chave_slot = f"{marca} {hora}"
        if chave_slot in slots:
            continue
        try:
            hh, mm = hora.split(":")
            alvo = agora.replace(hour=int(hh), minute=int(mm),
                                 second=0, microsecond=0)
        except Exception:
            continue
        if agora < alvo:
            continue
        if (agora - alvo).total_seconds() > 20 * 60:
            slots[chave_slot] = "pulado: janela perdida"
            _gravar(estado)
            continue
        slots[chave_slot] = "produzindo"
        _gravar(estado)
        # rodízio: vitrine Shopee -> produto da casa -> TikTok Shop
        tipo, seguinte = proximo_tipo(
            estado.get("tipo_proximo") or "vitrine",
            tem_shop=bool(catalogo_tiktok_shop()))
        try:
            resultado = _produzir_um(cfg, publicador, registro, tipo=tipo)
            estado = _ler()
            estado.setdefault("slots", {})[chave_slot] = "ok"
            estado["tipo_proximo"] = seguinte
            _gravar(estado)
            return {"feito": "slot", "hora": hora, "tipo": tipo,
                    **resultado}
        except Exception as exc:
            if "ocupado" in str(exc):
                # Motor ocupado não é falha do produto: o slot fica
                # livre pra próxima volta em vez de queimar o dia.
                del slots[chave_slot]
            else:
                estado = _ler()
                estado.setdefault("slots", {})[chave_slot] = \
                    f"erro: {str(exc)[:200]}"
                estado["tipo_proximo"] = seguinte
                _gravar(estado)
            registro.gravar("achadinhos", "ERRO_ALTO",
                            f"slot {hora}: {exc}")
            return {"feito": "slot", "hora": hora, "erro": str(exc)[:300]}
    return {"feito": "nada", "pendentes": len(fila)}
