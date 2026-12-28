"""Hub de redes: um card por canal, números grandes e postar na hora.

O painel principal ganha um cartão "REDES" que abre /redes; de lá cada
canal tem sua página com status de autorização, alcance e o botão de
postar. O fundo de código caindo é a marca: mesma chuva do painel,
verde neon em todas as páginas de rede. Postar roda em thread — o
Instagram espera o container do Graph e o YouTube sobe o arquivo
inteiro; a página se atualiza sozinha até o recibo chegar.
"""
import html
import threading
import time

from . import estilo, grade, pinterest, tiktok, trava, youtube
from .config import Config
from .fila import Fila
from .publicador import Publicador
from .registro import Registro


def _esc(v):
    return html.escape(str(v or ""), quote=True)


# ---------- catálogo de canais ----------

CANAIS = {
    "instagram": {"nome": "INSTAGRAM", "cor": "#ff5c8a",
                  "oauth": False},
    "youtube": {"nome": "YOUTUBE", "cor": "#ff4444",
                "oauth": "/youtube/auth"},
    "tiktok": {"nome": "TIKTOK", "cor": "#25f4ee",
               "oauth": "/tiktok/auth"},
    "pinterest": {"nome": "PINTEREST", "cor": "#ff7b54",
                  "oauth": "/pinterest/auth"},
    "pagina": {"nome": "PÁGINA", "cor": "#55aaff",
               "oauth": False},
}

_MODULOS = {"youtube": youtube, "tiktok": tiktok, "pinterest": pinterest}


def _cfg():
    return Config()


def _autorizado(canal: str, cfg=None) -> bool:
    """Canal pronto pra postar? OAuth mora no cofre; IG/Página no env."""
    cfg = cfg or _cfg()
    if canal == "instagram":
        return bool(cfg.ig_id and cfg.ig_token)
    if canal == "pagina":
        return bool(cfg.fb_page_id and cfg.ig_token)
    try:
        return bool(_MODULOS[canal].autorizado())
    except Exception:
        return False


def _conectados(cfg=None) -> list:
    cfg = cfg or _cfg()
    return [c for c in CANAIS if _autorizado(c, cfg)]


# ---------- números: alcance grande na cara ----------

_NUM_CACHE = {}


def estado_canais(cfg=None) -> list:
    """Bolinha de cada canal pro painel: nome, cor, status. Sem API."""
    cfg = cfg or _cfg()
    saida = []
    for chave, info in CANAIS.items():
        rotulo, classe = _status_canal(chave, cfg)
        saida.append({"canal": chave, "nome": info["nome"],
                      "cor": info["cor"], "rotulo": rotulo,
                      "classe": classe})
    return saida


def _numeros_instagram(cfg) -> dict:
    """Soma plays/curtidas/comentários das mídias recentes do IG."""
    import httpx
    params = {"fields": "like_count,comments_count,"
                        "insights.metric(plays,impressions)",
              "limit": "25", "access_token": cfg.ig_token}
    r = httpx.get(f"{cfg.graph_url}/{cfg.ig_id}/media",
                  params=params, timeout=10)
    if r.status_code != 200:
        # Métrica de reel pode não existir em conta antiga: tenta o
        # básico pra não zerar a tela inteira por causa de um campo.
        params["fields"] = "like_count,comments_count"
        r = httpx.get(f"{cfg.graph_url}/{cfg.ig_id}/media",
                      params=params, timeout=10)
        if r.status_code != 200:
            return {}
    views = likes = comments = 0
    for midia in r.json().get("data") or []:
        likes += int(midia.get("like_count") or 0)
        comments += int(midia.get("comments_count") or 0)
        for bloco in (midia.get("insights") or {}).get("data") or []:
            nome = bloco.get("name") or ""
            valor = (((bloco.get("values") or [{}])[0]).get("value"))
            if nome == "plays" and isinstance(valor, (int, float)):
                views += int(valor)
    return {"views": views, "likes": likes, "comments": comments}


def _numeros_youtube() -> dict:
    """Soma estatísticas dos vídeos que o canal já postou (recibos)."""
    cfg = _cfg()
    fila = Fila(cfg, Registro(cfg.data_dir))
    ids = []
    for item in fila.itens():
        recibo = str((item.get("recibos") or {}).get("youtube") or "")
        if "watch?v=" in recibo:
            vid = recibo.split("watch?v=", 1)[1].split("&", 1)[0]
            if vid and vid not in ids:
                ids.append(vid)
    ids = ids[-15:]
    if not ids:
        return {}
    dados = youtube._get_api("videos", {
        "part": "statistics", "id": ",".join(ids)})
    views = likes = comments = 0
    for video in dados.get("items") or []:
        st = video.get("statistics") or {}
        views += int(st.get("viewCount") or 0)
        likes += int(st.get("likeCount") or 0)
        comments += int(st.get("commentCount") or 0)
    return {"views": views, "likes": likes, "comments": comments}


def numeros_prontos() -> dict:
    """Métricas de todos os canais pro painel, sem nunca esperar a rede.

    Devolve o que estiver no cache (mesmo velho) e deixa o refresh
    rodando em thread: o painel abre na hora e o número se atualiza
    na próxima volta."""
    agora = time.time()
    saida = {}
    for canal in ("instagram", "youtube"):
        cache = _NUM_CACHE.get(canal) or {}
        saida[canal] = cache.get("dados") or {}
        velho = agora - float(cache.get("em") or 0)
        if velho > 600 and not cache.get("buscando"):
            cache["buscando"] = True
            _NUM_CACHE[canal] = cache

            def buscar(nome=canal):
                try:
                    numeros(nome)
                finally:
                    (_NUM_CACHE.get(nome) or {}).pop("buscando", None)

            threading.Thread(target=buscar, daemon=True).start()
    return saida


def numeros(canal: str) -> dict:
    """Alcance do canal com cache de 10min — a página não pode
    pendurar esperando Graph/YouTube a cada abertura."""
    agora = time.time()
    cache = _NUM_CACHE.get(canal) or {}
    if agora - float(cache.get("em") or 0) < 600 and "dados" in cache:
        return cache["dados"]
    dados = {}
    try:
        if canal == "instagram":
            dados = _numeros_instagram(_cfg())
        elif canal == "youtube":
            dados = _numeros_youtube()
    except Exception as exc:
        print(f"[redes] ERRO_ALTO numeros {canal}: {exc}", flush=True)
    _NUM_CACHE[canal] = {"em": agora, "dados": dados}
    return dados


# ---------- postar na hora ----------

_JOB = {"canal": "", "estado": "parado", "msg": "", "inicio": 0.0}
_JOB_TRAVA = threading.Lock()


def _atuais(itens):
    """Só a grade vigente, sem duplicado: o mais atual e mais potente.

    A fila guarda duas grades ao mesmo tempo: publicado antigo que
    continua no arquivo e resto da grade velha (02h/07h, Memes/Leis)
    ainda com status fila. O botão de postar pegava o pendente mais
    antigo dessa mistura e o pin caía em episódio do passado, sem
    capa (ordem do dono 26/12). Aqui só entra episódio da grade
    vigente (série e hora atuais, status fila/publicando), um por
    vaga e por id — duplicado fica o mais completo (capa, canais,
    criação mais nova). O acervo não é apagado, só sai da ação e
    da exibição.
    """
    melhores = {}
    for i in itens:
        if str(i.get("status") or "fila") not in ("fila", "publicando"):
            continue
        if i.get("serie") not in grade.FILA:
            continue
        if str(i.get("quando") or "")[11:16] not in grade.VAGAS_HORAS:
            continue
        if not str(i.get("imagem") or "").startswith("http"):
            continue
        for chave in (("id", str(i.get("id") or "")),
                      ("vaga", str(i.get("quando") or ""))):
            atual = melhores.get(chave)
            peso = (bool(i.get("capa")), len(i.get("canais_ok") or []),
                    str(i.get("criado_em") or ""))
            if atual is None or peso >= atual[0]:
                melhores[chave] = (peso, i)
    unicos, vistos = [], set()
    for _peso, i in melhores.values():
        if id(i) not in vistos:
            vistos.add(id(i)); unicos.append(i)
    return sorted(unicos, key=lambda i: str(i.get("quando") or ""))


def _item_pronto(canal=None):
    """Episódio da vez: o atual mais próximo que falta no canal.

    Pin exige capa: episódio atual sem capa não entra na escolha do
    Pinterest em vez de estourar "sem capa pra virar pin".
    """
    cfg = _cfg()
    fila = Fila(cfg, Registro(cfg.data_dir))
    canais = set(_conectados(cfg))
    prontos = _atuais(fila.itens())
    if canal == "pinterest":
        prontos = [i for i in prontos if i.get("capa")]
    if not prontos:
        return None, fila, cfg
    if canal and canal != "todos":
        pendentes = [i for i in prontos
                     if canal not in set(i.get("canais_ok") or [])]
    else:
        pendentes = [i for i in prontos
                     if canais - set(i.get("canais_ok") or [])]
    escolha = (pendentes or prontos)[0]
    return escolha, fila, cfg


def _rodar_postagem(canal: str):
    global _JOB
    try:
        item, fila, cfg = _item_pronto(canal)
        if item is None:
            raise RuntimeError("fila sem vídeo pronto")
        registro = Registro(cfg.data_dir)
        # Botão de postar também passa pela trava (28/12): postava
        # direto no canal, sem conferir chiado/capa/marca do item.
        try:
            motivos = trava.conferir(item, fila.publicados(),
                                     fila.banidos())
        except Exception as exc:
            motivos = [f"trava nao conseguiu conferir: {exc}"]
        if motivos:
            try:
                fila.registrar_bloqueio(item, motivos)
                fila.marcar_barrado(item, motivos)
            except Exception as exc:
                registro.gravar("trava", "ERRO_REGISTRO",
                                str(exc)[:300], item.get("id"))
            raise RuntimeError("trava barrou: " + "; ".join(motivos))
        pub = Publicador(cfg, fila, registro)
        feitos, recibos = set(item.get("canais_ok") or []), \
            dict(item.get("recibos") or {})
        if canal == "todos":
            alvos = _conectados(cfg)
            if not alvos:
                raise RuntimeError("nenhum canal conectado")
        else:
            if canal not in CANAIS:
                raise RuntimeError(f"canal desconhecido: {canal}")
            if not _autorizado(canal, cfg):
                raise RuntimeError(f"{CANAIS[canal]['nome']} não está conectado")
            alvos = [canal]
        for alvo in alvos:
            if alvo in feitos:
                continue
            _JOB.update(canal=alvo, estado="postando",
                        msg=f"postando no {CANAIS[alvo]['nome']}…")
            if cfg.dry_run:
                marca = "dry-run"
            elif alvo == "instagram":
                marca = pub._instagram(item)
            elif alvo == "pagina":
                marca = pub._pagina(item)
            elif alvo == "youtube":
                marca = pub._youtube(item)
            elif alvo == "pinterest":
                marca = pub._pinterest(item)
            else:
                marca = pub._tiktok(item)
            feitos.add(alvo)
            recibos[alvo] = marca
            fila.atualizar(item["id"], canais_ok=sorted(feitos),
                           recibos=recibos)
        _JOB.update(estado="pronto",
                    msg=f"postado em {', '.join(sorted(feitos & set(alvos)))}")
    except Exception as exc:
        _JOB.update(estado="erro", msg=str(exc)[:300])
        print(f"[redes] ERRO_ALTO postar {canal}: {exc}", flush=True)
    finally:
        _JOB["inicio"] = 0.0


def postar(canal: str) -> bool:
    """Dispara a postagem em thread. False se já tem uma rodando."""
    with _JOB_TRAVA:
        if _JOB["estado"] in ("postando",) or _JOB.get("inicio"):
            return False
        _JOB.update(canal=canal, estado="postando", msg="iniciando…",
                    inicio=time.time())
        threading.Thread(target=_rodar_postagem, args=(canal,),
                         daemon=True).start()
        return True


def status_postagem() -> dict:
    return dict(_JOB)


# ---------- páginas ----------

def _casca(titulo: str, sub: str, corpo: str, ativo: str = "redes") -> str:
    """Casca única do app (mesma chuva, mesmo topo do painel)."""
    cabecalho = f"""
<header><div class="marca"><div>
<h1>{_esc(sub or "PRACINHA")}</h1>
<p class="sub">{_esc(titulo)}</p></div></div>
<a class="selo" style="text-decoration:none" href="/painel">← PRODUÇÃO</a>
</header>"""
    return estilo.casca(titulo, corpo, ativo=ativo, cabecalho=cabecalho,
                        itens_nav=[("producao", "PRODUÇÃO"), ("redes", "REDES")])


def _fmt_num(n) -> str:
    try:
        n = int(n or 0)
    except (TypeError, ValueError):
        n = 0
    if n >= 1_000_000:
        return f"{n/1_000_000:.1f}M".replace(".", ",")
    if n >= 1_000:
        return f"{n/1_000:.1f}k".replace(".", ",")
    return str(n)


def _status_canal(canal: str, cfg) -> tuple:
    """(rótulo, classe). Conectado > pendente de auth > sem credencial."""
    info = CANAIS[canal]
    if _autorizado(canal, cfg):
        return "NO AR", "ok"
    if info["oauth"]:
        return "AUTORIZAR", "pendente"
    return "SEM CHAVE", "fora"


def _numeros_html(nums: dict, vazio: str = "") -> str:
    if not nums:
        return vazio
    return ('<div class="num">'
            f'<div><b>{_fmt_num(nums.get("views"))}</b><span>VIEWS</span></div>'
            f'<div><b>{_fmt_num(nums.get("likes"))}</b><span>LIKES</span></div>'
            f'<div><b>{_fmt_num(nums.get("comments"))}</b>'
            '<span>COMENTÁRIOS</span></div></div>')


def _msg_postagem() -> str:
    job = status_postagem()
    if job["estado"] == "parado":
        return ""
    cls = "erro" if job["estado"] == "erro" else ""
    return (f'<div class="msg {cls}">POSTAGEM · '
            f'{_esc(job["msg"] or job["estado"])}</div>')


def _fila_prontos(limite=12):
    """Só o atual: episódio pronto ainda na fila, nunca o passado.

    Antes puxava todos os itens com vídeo — inclusive já publicados
    antigos guardados no Supabase — e a grade dos canais virava
    arquivo feio. Publicado/erro não entra; o acervo continua onde
    está, só não é exibido. Ordem: próxima vaga primeiro.
    """
    try:
        cfg = _cfg()
        fila = Fila(cfg, Registro(cfg.data_dir))
        return _atuais(fila.itens())[:limite]
    except Exception as exc:
        print(f"[redes] ERRO_ALTO fila prontos: {exc}", flush=True)
        return []


def _item_por_id(item_id: str):
    try:
        cfg = _cfg()
        fila = Fila(cfg, Registro(cfg.data_dir))
        for item in fila.itens():
            if str(item.get("id")) == str(item_id):
                return item
    except Exception as exc:
        print(f"[redes] ERRO_ALTO item {item_id}: {exc}", flush=True)
    return None


def _botao_postar(canal: str) -> str:
    """Botão que fala com o servidor por fetch e mostra o recibo na tela."""
    rotulo = "PUBLICAR EM TODOS" if canal == "todos" else "POSTAR AGORA"
    return (f'<button class="forte" type="button" data-postar="{_esc(canal)}">'
            f"{rotulo}</button>")


def _js_postar() -> str:
    return """
(function(){
var msg=document.getElementById("msgPostar");
function escrever(t,c){if(!msg)return;msg.textContent=t;msg.className="msg"+(c?" "+c:"");}
function acompanhar(){
  fetch("/redes/postagem.json",{headers:{"X-Pedido":"fetch"}})
    .then(function(r){return r.json();})
    .then(function(j){
      var b=document.querySelectorAll("[data-postar]");
      if(j.estado==="postando"){
        b.forEach(function(x){x.disabled=true;});
        escrever("🤖 "+j.msg,"");setTimeout(acompanhar,1200);return;}
      b.forEach(function(x){x.disabled=false;});
      escrever((j.estado==="erro"?"✕ ":"✓ ")+j.msg,
               j.estado==="erro"?"erro":"ok");
      if(j.estado==="pronto")setTimeout(function(){location.reload();},2200);
    })
    .catch(function(){escrever("✕ sem resposta do servidor","erro");});
}
document.querySelectorAll("[data-postar]").forEach(function(b){
  b.addEventListener("click",function(){
    b.disabled=true;escrever("enviando o pedido…","");
    fetch("/redes/postar",{method:"POST",
      headers:{"Content-Type":"application/x-www-form-urlencoded","X-Pedido":"fetch"},
      body:"canal="+encodeURIComponent(b.getAttribute("data-postar"))})
      .then(function(r){return r.json();})
      .then(function(j){
        if(!j.ok){b.disabled=false;b.forEach=null;escrever("✕ "+(j.msg||"não iniciou"),"erro");return;}
        acompanhar();})
      .catch(function(){b.disabled=false;escrever("✕ sem resposta","erro");});
  });});
})();
"""


def _grade_videos(limite=12) -> str:
    cartoes = []
    for item in _fila_prontos(limite):
        capa = str(item.get("capa") or "")
        video = str(item.get("imagem") or "")
        poster = (f'<img src="{_esc(capa)}" alt="" loading="lazy">'
                  if capa.startswith("https://") else "")
        cartoes.append(
            f'<button class="video" type="button" '
            f'data-video="{_esc(item.get("id"))}" '
            f'data-url="{_esc(video)}" '
            f'data-tema="{_esc(item.get("tema") or item.get("serie"))}">'
            f'<span class="poster">{poster}<span class="play">▶</span></span>'
            f'<span class="info"><b>{_esc(item.get("tema") or item.get("serie"))}</b>'
            f'<span>{_esc(str(item.get("serie") or "").upper())} · '
            f'{_esc(str(item.get("quando") or "")[:16].replace("T", " "))}'
            f"</span></span></button>")
    if not cartoes:
        return ('<p class="vazio">Nenhum episódio pronto na fila ainda.'
                "</p>")
    return '<div class="gradeVideos">' + "".join(cartoes) + "</div>"


def _grade_recolhida(titulo: str, limite=8) -> str:
    """Grade escondida por padrão: só abre se o dono tocar.

    Regra dele: painel limpo, celular mínimo, resto em card que
    abre ao tocar — grade cheia na cara de cada canal é horrível.
    """
    total = len(_fila_prontos(limite))
    return (f'<details class="card recolhido">'
            f'<summary>{_esc(titulo)} · {total} · TOQUE PRA VER</summary>'
            f'{_grade_videos(limite)}</details>')


def _card_canal(chave: str, cfg) -> str:
    info = CANAIS[chave]
    rotulo, classe = _status_canal(chave, cfg)
    nums = numeros(chave) if classe == "ok" else {}
    numeros_html = _numeros_html(nums).replace('class="num"',
                                               'class="nums"')
    return (f'<a class="canal" style="--cor:{info["cor"]}" '
            f'href="/redes/{chave}"><span class="ponto"></span>'
            f'<span class="nome">{info["nome"]}</span>'
            f'<span class="est {classe}">{rotulo}</span>'
            f'{numeros_html}</a>')


def pagina_hub(cfg=None) -> str:
    """/redes: canal por canal, o publicar em todos e o atalho do arquivo."""
    cfg = cfg or _cfg()
    conectados = _conectados(cfg)
    cards = "".join(_card_canal(c, cfg) for c in CANAIS)
    prontos = len(_fila_prontos(60))
    job = status_postagem()
    rodando = " disabled" if job["estado"] == "postando" else ""
    corpo = f"""
<div class="aba on soltinho" id="aba-redes">
<section class="card">
<h2>CANAIS · {_esc(str(len(conectados)))} DE {len(CANAIS)} NO AR</h2>
<div class="canais">{cards}</div>
</section>
<section class="card curto">
<h2>AÇÃO · {prontos} VÍDEO{"S" if prontos != 1 else ""} NA FILA</h2>
<div class="acoes">
<button class="forte" type="button" data-postar="todos"{rodando}>PUBLICAR EM TODOS</button>
<a class="chip" href="/redes/videos">VER VÍDEOS</a>
</div>
<p class="msg" id="msgPostar">{_esc(job["msg"]) if job["estado"] == "erro" else ""}</p>
</section>
</div>"""
    return estilo.casca("Redes", corpo, ativo="redes",
                        cabecalho=_topo("REDES", "canais da emissora"),
                        rodape=_rodape(), extra_js=_js_postar(),
                        itens_nav=_NAV_REDES)


def pagina_videos() -> str:
    """/redes/videos: arquivo completo dos episódios prontos."""
    corpo = f"""
<div class="aba on soltinho" id="aba-redes">
{_grade_recolhida("VÍDEOS PRONTOS", 60)}
</div>"""
    return estilo.casca("Vídeos", corpo, ativo="redes",
                        cabecalho=_topo("VÍDEOS", "episódios prontos"),
                        rodape=_rodape(), extra_js=_js_postar(),
                        itens_nav=_NAV_REDES)


def pagina_ver(item_id: str) -> str:
    """/redes/ver/<id>: link direto do episódio, tocando dentro do app."""
    item = _item_por_id(item_id)
    if not item:
        return ""
    video = str(item.get("imagem") or "")
    if not video.startswith("http"):
        return ""
    tema = _esc(item.get("tema") or item.get("serie"))
    corpo = f"""
<div class="aba on soltinho" id="aba-redes">
<section class="card">
<h2>{tema}</h2>
<video class="player" src="{_esc(video)}" controls autoplay playsinline
preload="metadata"></video>
<p class="legenda">{_esc(item.get("legenda") or "")}</p>
<div class="acoes" style="margin-top:10px">
<a class="chip" href="/redes/videos">← VÍDEOS</a>
</div>
</section>
</div>"""
    return estilo.casca(f"{tema}", corpo, ativo="redes",
                        cabecalho=_topo(str(item.get("serie") or "VÍDEO"
                                            ).upper(), "episódio"),
                        rodape=_rodape(), itens_nav=_NAV_REDES)


def pagina_canal(canal: str, cfg=None) -> str:
    """/redes/<canal>: status, números e o botão Entrar/Postar."""
    cfg = cfg or _cfg()
    info = CANAIS.get(canal)
    if not info:
        return ""
    rotulo, classe = _status_canal(canal, cfg)
    conectado = classe == "ok"
    nums = numeros(canal) if conectado else {}
    acoes = []
    if info["oauth"] and not conectado:
        acoes.append(f'<a href="{info["oauth"]}">ENTRAR / AUTORIZAR</a>')
    if conectado:
        acoes.append(_botao_postar(canal))
    if not acoes:
        acoes.append('<span class="vazio">Canal sem credencial no servidor.</span>')
    grade = "".join(
        f'<a class="{"toca" if c == canal else ""}" href="/redes/{c}" '
        f'style="text-decoration:none">{CANAIS[c]["nome"]}</a>' for c in CANAIS)
    corpo = f"""
<div class="aba on soltinho" id="aba-redes">
<section class="card">
<h2 style="color:{info['cor']}">{info['nome']} · {_esc(rotulo)}</h2>
{_numeros_html(nums)}
<div class="acoes" style="margin-top:10px">{''.join(acoes)}</div>
<p class="msg" id="msgPostar"></p>
</section>
{_grade_recolhida("EPISÓDIOS PRONTOS", 8)}
<section class="card">
<h2>OUTROS CANAIS</h2>
<div class="chips">{grade}</div>
</section>
</div>"""
    return estilo.casca(f"{info['nome']}", corpo, ativo="redes",
                        cabecalho=_topo(info["nome"], "canal da emissora"),
                        rodape=_rodape(), extra_js=_js_postar(),
                        itens_nav=_NAV_REDES)


_NAV_REDES = [("producao", "PRODUÇÃO", "/painel"),
              ("redes", "REDES", "/redes")]


def _topo(titulo: str, sub: str) -> str:
    return f"""
<header><div class="marca"><div>
<h1 style="font-size:clamp(16px,4vw,22px)">{_esc(titulo)}</h1>
<p class="sub">{_esc(sub)}</p></div></div>
<a class="selo" style="text-decoration:none" href="/painel">← PRODUÇÃO</a>
</header>"""


def _rodape() -> str:
    return ('<footer>Postar roda aqui no bot · a página acompanha o '
            "recibo sozinha</footer>")


def pagina_ok(nome: str) -> str:
    """Tela de sucesso do OAuth — volta pro hub de redes."""
    corpo = f"""
<div style="text-align:center;padding:60px 20px">
<div style="font-size:52px;color:#33ff66;text-shadow:0 0 24px #33ff66">
▸ OK ◂</div>
<h1>{_esc(nome)} AUTORIZADO</h1>
<p class="sub">PODE FECHAR — A grade JÁ SABE</p>
<a class="btns" style="justify-content:center" href="/redes">
<span style="padding:14px 28px;border:1px solid #0c3;border-radius:10px;
background:#0c3;color:#021207;font-weight:700;letter-spacing:2px">
VOLTAR PARA REDES</span></a></div>"""
    return _casca(f"{nome} autorizado", "", corpo)


def pagina_erro(nome: str) -> str:
    corpo = f"""
<div style="text-align:center;padding:60px 20px">
<div style="font-size:52px;color:#ff5555;text-shadow:0 0 24px #ff5555">
✕ ERRO</div>
<h1>{_esc(nome)} NÃO AUTORIZOU</h1>
<p class="sub">TENTA DE NOVO PELO CARD DO CANAL</p>
<a href="/redes/{nome.lower()}">VOLTAR</a></div>"""
    return _casca(f"{nome} — erro", "", corpo)
