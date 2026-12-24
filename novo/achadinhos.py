"""Achadinhos: produto da vitrine virando comercial narrado.

A vitrine Collshp é da Shopee e expõe o catálogo por uma API GraphQL
pública — a mesma que a página da loja usa. Aqui a gente lê essa lista
(com foto, preço, desconto e o link de afiliado de cada item), escolhe
um que ainda não saiu e manda pro motor virar vídeo: fotos em
movimento, narração, preço na tela e CTA.

Dois gatilhos: os horários de ACHADINHO_HORAS (o bot garimpa sozinho)
e a fila do Muse (/muse/achadinho), que pode mandar a narração pronta
ou só apontar o produto. Publica como Reel no Instagram, vídeo na
Página, vídeo no YouTube e Pin no Pinterest — cada canal com recibo.
"""
import json
import os
import random
import re
import time
import urllib.request
from datetime import datetime

import cofre
import pagamento
import vitrine
from . import aviso, grade, pinterest, registro as reg_mod, youtube

GQL = "https://collshp.com/api/v3/gql/"
IMG = "https://cf.shopee.com.br/file/"
COFRE, OBJETO = "docs", "achadinhos.json"
CATALOGO_VALIDADE_S = 6 * 3600
MAX_PAGINAS = 15


def _cfg_achados():
    """Horários e slug da vitrine, do ambiente."""
    horas = [h.strip() for h in
             (os.environ.get("ACHADINHO_HORAS") or "10:30,16:30").split(",")
             if h.strip()]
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
    return {
        "id": str(item.get("linkId") or item.get("itemId") or ""),
        "nome": str(item.get("linkName") or "").strip(),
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


def _narracao(p: dict, palavra: str) -> str:
    """Roteiro base do comercial; o Muse pode mandar o dele pronto."""
    if p.get("produto_proprio"):
        partes = [f"{p['nome']}: {p.get('descricao') or 'fechado pela casa'}."]
        if p["preco"]:
            partes.append(f"Por {p['preco']}.")
        partes.append(
            f"Comenta {palavra} aqui embaixo que eu te explico como "
            "conseguir o teu.")
        return " ".join(partes)
    partes = [f"Achadinho do dia: {p['nome']}."]
    if p["preco_antigo"] and p["preco"]:
        partes.append(
            f"De {p['preco_antigo']} por apenas {p['preco']} — "
            f"{p['desconto']}% de desconto.")
    elif p["preco"]:
        partes.append(f"Por apenas {p['preco']}.")
    if p["vendidos"]:
        partes.append(f"{p['vendidos']} já garantiram o seu.")
    partes.append(
        f"Corre que o preço bom acaba. Comenta {palavra} que eu te "
        "mando o link na hora.")
    return " ".join(partes)


def _legenda(p: dict, palavra: str) -> str:
    if p.get("produto_proprio"):
        linhas = ["🏠 Da casa Pracinha", "", p["nome"]]
        if p.get("descricao"):
            linhas.append(p["descricao"])
        if p["preco"]:
            linhas.append(f"Por {p['preco']}")
        linhas += ["", f"Comenta {palavra} que eu te explico. 👇",
                   "", "#pracinha #metodo #codigo"]
        return "\n".join(linhas)[:2200]
    linhas = ["🔥 Achadinho do dia", "", p["nome"]]
    if p["preco_antigo"] and p["preco"]:
        linhas.append(f"De {p['preco_antigo']} por {p['preco']} "
                      f"({p['desconto']}% OFF)")
    elif p["preco"]:
        linhas.append(f"Por {p['preco']}")
    if p["vendidos"]:
        linhas.append(p["vendidos"])
    linhas += ["", f"Comenta {palavra} que eu te mando o link. 🛒",
               "", "#achadinhos #pracinha #shopee #oferta"]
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
    titulo = (p["nome"] or "Achadinho")[:100]
    descricao = _legenda(p, palavra)
    item = {"imagem": episodio["video"], "capa": episodio.get("capa"),
            "legenda": descricao, "tema": titulo}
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
                 narracao=None, proprio=False) -> dict:
    if proprio:
        p = _escolher_proprio()
        if not p:
            raise RuntimeError("sem produto da casa publicável")
        palavra = p["palavra"]
    else:
        palavra = vitrine.vitrines()[0]["palavra"]
        p = escolher(produto=produto)
        if not p:
            raise RuntimeError("vitrine sem produto publicável")
    if narracao is None:
        narracao = _narracao(p, palavra)
    oferta = ""
    if p.get("produto_proprio"):
        oferta = p["preco"] or ""
    elif p["preco_antigo"] and p["preco"]:
        oferta = f"De {p['preco_antigo']} por {p['preco']} (-{p['desconto']}%)"
    elif p["preco"]:
        oferta = f"Por {p['preco']}"
    pedido = {
        "titulo": ("Da casa: " if p.get("produto_proprio") else "Achadinho: ")
                  + p["nome"][:60],
        "narracao": narracao,
        "imagens": p["imagens"][:6],
        "textos": {
            "titulo": p["nome"][:80],
            "oferta": oferta,
            "cta": (f"Comenta {palavra} que eu te explico como conseguir"
                    if p.get("produto_proprio")
                    else f"Comenta {palavra} que eu te mando o link"),
        },
        "serie": "proprios" if p.get("produto_proprio") else "achadinhos",
        "chave": f"{'proprio' if p.get('produto_proprio') else 'achadinho'}-{p['id'] or hashlib_id(p)}",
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
        aviso._enviar(
            ("🏠 *Da casa Pracinha no ar*\n\n" if p.get("produto_proprio")
             else "🛍️ *Achadinho do dia no ar*\n\n")
            + f"{p['nome']}\n{oferta}\n\n"
            + "\n".join(f"• {k}: {v}" for k, v in
                        sorted(saida["recibos"].items())))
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


def tick(cfg, publicador, registro=None, agora=None) -> dict:
    """Uma volta: primeiro a fila do Muse, depois o slot do horário."""
    registro = registro or reg_mod.Registro(cfg.data_dir)
    agora = agora or datetime.now(grade.FUSO)
    estado = _ler()
    fila = estado.get("fila_muse") or []
    if fila:
        item = fila.pop(0)
        _gravar(estado)
        try:
            pedido = item.get("pedido") or {}
            return {"feito": "muse", "id": item["id"],
                    **_produzir_um(cfg, publicador, registro,
                                   produto=pedido.get("produto"),
                                   narracao=pedido.get("narracao"))}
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
        slots[chave_slot] = "produzindo"
        _gravar(estado)
        # alterna: um slot vitrine (Shopee), outro produto da casa
        proprio = estado.get("tipo_proximo") == "proprio"
        try:
            resultado = _produzir_um(cfg, publicador, registro,
                                     proprio=proprio)
            estado = _ler()
            estado.setdefault("slots", {})[chave_slot] = "ok"
            estado["tipo_proximo"] = ("vitrine" if proprio else "proprio")
            _gravar(estado)
            return {"feito": "slot", "hora": hora,
                    "tipo": "proprio" if proprio else "vitrine",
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
                estado["tipo_proximo"] = ("vitrine" if proprio
                                          else "proprio")
                _gravar(estado)
            registro.gravar("achadinhos", "ERRO_ALTO",
                            f"slot {hora}: {exc}")
            return {"feito": "slot", "hora": hora, "erro": str(exc)[:300]}
    return {"feito": "nada", "pendentes": len(fila)}
