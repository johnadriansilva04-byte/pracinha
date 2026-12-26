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

from . import pinterest, tiktok, youtube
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


def _item_pronto():
    cfg = _cfg()
    fila = Fila(cfg, Registro(cfg.data_dir))
    itens = [i for i in fila.itens() if i.get("imagem")]
    if not itens:
        return None, fila, cfg
    return max(itens, key=lambda i: str(i.get("quando") or "")), fila, cfg


def _rodar_postagem(canal: str):
    global _JOB
    try:
        item, fila, cfg = _item_pronto()
        if item is None:
            raise RuntimeError("fila sem vídeo pronto")
        registro = Registro(cfg.data_dir)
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

_CSS = """
*{box-sizing:border-box}
html{background:#020604}
body{margin:0;background:#020604;color:#dcffeb;position:relative;
overflow-x:hidden;
font-family:'Cascadia Code',Consolas,'Courier New',monospace;font-size:14px}
#chuva{position:fixed;inset:0;z-index:0;opacity:.4;pointer-events:none}
#scan{position:fixed;inset:0;z-index:5;pointer-events:none;
background:repeating-linear-gradient(0deg,transparent 0 2px,rgba(0,0,0,.22) 2px 4px)}
#vigia{position:fixed;inset:0;z-index:0;pointer-events:none;
background:radial-gradient(ellipse at 50% -10%,rgba(20,120,50,.2),transparent 60%)}
main{max-width:900px;margin:0 auto;padding:20px 16px 40px;position:relative;
z-index:2;width:100%}
h1{margin:0;font-size:26px;letter-spacing:4px;color:#33ff66;
text-shadow:0 0 12px rgba(51,255,102,.7),0 0 40px rgba(51,255,102,.3)}
.sub{color:#8fd8ae;margin:4px 0 18px;letter-spacing:3px;font-size:11px}
a{color:#7be7ff;text-decoration:none}
.voltar{display:inline-block;margin-bottom:14px;color:#55aaff;
font-size:12px;letter-spacing:2px}
.grid{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(240px,100%),1fr));
gap:14px}
.canal{display:block;border:1px solid #14532d;border-radius:14px;
padding:18px;background:rgba(4,14,8,.88);position:relative;
transition:box-shadow .25s,border-color .25s,transform .25s}
.canal:hover{border-color:#1f8f4d;transform:translateY(-2px);
box-shadow:0 0 22px rgba(51,255,102,.22)}
.canal::before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;
border-radius:3px 0 0 3px;background:var(--cor,#33ff66);
box-shadow:0 0 12px var(--cor,#33ff66);opacity:.8}
.canal b{font-size:15px;letter-spacing:3px;color:var(--cor,#33ff66);
text-shadow:0 0 10px var(--cor,#33ff66)}
.estado{display:inline-block;margin-top:10px;padding:3px 10px;
border-radius:4px;font-size:10px;font-weight:700;letter-spacing:2px;
border:1px solid #14532d;color:#8fd8ae}
.estado.ok{color:#33ff66;border-color:#14532d;background:#03130a}
.estado.pendente{color:#ffb84d;border-color:#5a3d10;background:#170f02}
.estado.fora{color:#ff6b6b;border-color:#5a1f1f;background:#170505}
.num{display:flex;gap:16px;margin-top:12px;flex-wrap:wrap}
.num div{text-align:center}
.num b{display:block;font-size:20px;color:#f2fff2;
text-shadow:0 0 8px rgba(51,255,102,.4)}
.num span{font-size:9px;letter-spacing:2px;color:#5f8a6e}
.btns{display:flex;gap:10px;margin-top:16px;flex-wrap:wrap}
.btns a,.btns button{flex:1;min-width:140px;text-align:center;padding:13px;
border-radius:10px;font-weight:700;letter-spacing:2px;font-size:13px;
border:1px solid #14532d;background:rgba(3,19,10,.7);color:#33ff66;
cursor:pointer;font-family:inherit;transition:box-shadow .2s}
.btns a:hover,.btns button:hover{box-shadow:0 0 16px rgba(51,255,102,.4)}
.btns .acao{background:#0c3;border-color:#0c3;color:#021207;
box-shadow:0 0 14px rgba(0,204,51,.35)}
.msg{margin-top:14px;padding:12px 14px;border:1px solid #14532d;
border-radius:10px;color:#b9f4d2;background:rgba(3,19,10,.6);
font-size:12px;letter-spacing:.5px}
.msg.erro{border-color:#7a1f1f;color:#ff9d9d;background:#170505}
h2{font-size:12px;letter-spacing:3px;color:#2bff9e;margin:26px 0 10px;
text-shadow:0 0 8px rgba(43,255,158,.5)}
.grade{display:flex;gap:8px;flex-wrap:wrap}
.grade a{border:1px solid #14532d;border-radius:8px;padding:8px 14px;
font-size:11px;font-weight:700;letter-spacing:1px;color:#8fd8ae}
.grade a.on{background:#0c3;color:#021207;border-color:#0c3}
.thumbs{display:grid;grid-template-columns:repeat(auto-fill,minmax(min(150px,100%),1fr));
gap:12px;margin-top:12px}
.thumbs a{display:block;border:1px solid #14532d;border-radius:12px;
overflow:hidden;background:rgba(4,14,8,.88);transition:box-shadow .25s,
transform .25s;text-decoration:none;color:inherit}
.thumbs a:hover{border-color:#25f4ee;transform:translateY(-2px);
box-shadow:0 0 18px rgba(37,244,238,.3)}
.thumbs img{width:100%;aspect-ratio:9/16;object-fit:cover;display:block;
background:#03130a}
.thumbs .t{padding:9px 10px}
.thumbs .t b{display:block;font-size:11px;color:#f2fff2;
letter-spacing:.5px;line-height:1.4;min-height:2.6em}
.thumbs .t span{font-size:9px;letter-spacing:1px;color:#5f8a6e;
display:block;margin-top:4px}
.player{width:100%;max-width:480px;margin:16px auto 0;display:block;
border-radius:14px;border:1px solid #14532d;background:#000;
box-shadow:0 0 24px rgba(0,0,0,.7)}
.legenda{max-width:640px;margin:18px auto 0;color:#b9f4d2;
font-size:14px;line-height:1.7;white-space:pre-wrap;text-align:left}
"""

_JS = """
var CHUVA=document.getElementById("chuva"),cx=CHUVA.getContext("2d");
var CH="アカサタナハマヤラワ01<>/=+*PRACINHA";
var gotas=[];var W,H;
function tam(){W=CHUVA.width=innerWidth;H=CHUVA.height=innerHeight;
gotas=[];for(var i=0;i<80;i++)gotas.push({x:Math.random()*W,y:Math.random()*H,s:.6+Math.random()});}
addEventListener("resize",tam);tam();
setInterval(function(){cx.fillStyle="rgba(2,6,4,.08)";cx.fillRect(0,0,W,H);
cx.font="18px monospace";cx.fillStyle="#2ecc5f";
for(var i=0;i<gotas.length;i++){var g=gotas[i];
cx.fillText(CH[Math.floor(Math.random()*CH.length)],g.x,g.y);
g.y+=17*g.s;if(g.y>H){g.y=0;g.x=Math.random()*W;}}},50);
setInterval(function(){if(document.visibilityState==="visible")location.reload();},8000);
"""


def _casca(titulo: str, sub: str, corpo: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="pt-BR"><head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="theme-color" content="#020604">
<title>{_esc(titulo)} — Pracinha</title>
<style>{_CSS}</style></head><body>
<canvas id="chuva"></canvas><div id="vigia"></div><div id="scan"></div>
<main>{corpo}</main><script>{_JS}</script></body></html>"""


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
        return "AGUARDANDO AUTORIZAÇÃO", "pendente"
    return "SEM CREDENCIAL", "fora"


def _numeros_html(nums: dict) -> str:
    if not nums:
        return ('<div class="num"><div><b>—</b><span>VIEWS</span></div>'
                '<div><b>—</b><span>LIKES</span></div>'
                '<div><b>—</b><span>COMENTÁRIOS</span></div></div>')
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
    """Episódios prontos pra grade de vídeos do hub."""
    try:
        cfg = _cfg()
        fila = Fila(cfg, Registro(cfg.data_dir))
        itens = [i for i in fila.itens()
                 if i.get("imagem") and str(i.get("imagem")).startswith("http")]
        itens.sort(key=lambda i: str(i.get("quando") or ""), reverse=True)
        return itens[:limite]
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


def pagina_hub(cfg=None) -> str:
    """/redes: um card por canal + grade de vídeos + publicar em todos."""
    cfg = cfg or _cfg()
    conectados = set(_conectados(cfg))
    cards = []
    for chave, info in CANAIS.items():
        rotulo, classe = _status_canal(chave, cfg)
        nums = numeros(chave) if chave in conectados else {}
        cards.append(
            f'<a class="canal" style="--cor:{info["cor"]}" '
            f'href="/redes/{chave}">'
            f'<b>{info["nome"]}</b>'
            f'<span class="estado {classe}">{rotulo}</span>'
            f'{_numeros_html(nums)}'
            f'<div class="btns" style="pointer-events:none">'
            f'<span style="flex:1;text-align:center;padding:10px;'
            f'border:1px solid #14532d;border-radius:10px;font-size:11px;'
            f'letter-spacing:2px;color:#55aaff">ABRIR →</span></div></a>')
    job = status_postagem()
    rodando = ('disabled' if job["estado"] == "postando" else "")
    thumbs = []
    for item in _fila_prontos():
        capa = str(item.get("capa") or "")
        img = (f'<img src="{_esc(capa)}" alt="" loading="lazy">'
               if capa.startswith("https://") else "")
        thumbs.append(
            f'<a href="/redes/ver/{_esc(item.get("id"))}">'
            f'{img}<div class="t"><b>{_esc(item.get("tema") or item.get("serie"))}</b>'
            f'<span>{_esc(str(item.get("serie") or "").upper())} · '
            f'{_esc(str(item.get("quando") or "")[:16].replace("T", " "))}'
            f'</span></div></a>')
    grade_videos = ('<div class="thumbs">' + "".join(thumbs) + '</div>'
                    if thumbs else
                    '<p style="color:#5f8a6e;font-size:12px">'
                    'Nenhum episódio pronto na fila ainda.</p>')
    corpo = f"""
<a class="voltar" href="/painel">← PAINEL</a>
<h1>REDES</h1>
<p class="sub">CANAIS DA EMISSORA · {_esc(str(len(conectados)))} DE
{len(CANAIS)} NO AR</p>
<div class="grid">{''.join(cards)}</div>
<h2>FILA DE VÍDEOS</h2>
{grade_videos}
<h2>AÇÃO</h2>
<form method="post" action="/redes/postar">
<input type="hidden" name="canal" value="todos">
<button class="acao" style="width:100%;padding:16px;border-radius:12px;
border:1px solid #0c3;background:#0c3;color:#021207;font-weight:700;
letter-spacing:3px;font-size:15px;cursor:pointer;font-family:inherit"
{rodando}>PUBLICAR EM TODOS</button></form>
{_msg_postagem()}"""
    return _casca("Redes — Pracinha", "canais da emissora", corpo)


def pagina_canal(canal: str, cfg=None) -> str:
    """/redes/<canal>: status, números e os botões Entrar/Postar."""
    cfg = cfg or _cfg()
    info = CANAIS.get(canal)
    if not info:
        return ""
    rotulo, classe = _status_canal(canal, cfg)
    conectado = classe == "ok"
    nums = numeros(canal) if conectado else {}
    botoes = []
    if info["oauth"] and not conectado:
        botoes.append(f'<a class="acao" href="{info["oauth"]}">'
                      'ENTRAR / AUTORIZAR</a>')
    if conectado:
        botoes.append(
            f'<form method="post" action="/redes/postar" '
            f'style="flex:1;min-width:140px">'
            f'<input type="hidden" name="canal" value="{canal}">'
            f'<button class="acao">POSTAR AGORA</button></form>')
    if not botoes:
        botoes.append('<span style="color:#5f8a6e;font-size:12px;'
                      'letter-spacing:1px">Canal sem credencial no servidor.</span>')
    grade = '<div class="grade">' + "".join(
        f'<a class="{"on" if c == canal else ""}" href="/redes/{c}">'
        f'{CANAIS[c]["nome"]}</a>' for c in CANAIS) + '</div>'
    corpo = f"""
<a class="voltar" href="/redes">← REDES</a>
<h1 style="color:{info['cor']};text-shadow:0 0 14px {info['cor']}">
{info['nome']}</h1>
<p class="sub">STATUS · <span class="estado {classe}">{rotulo}</span></p>
<h2>ALCANCE RECENTE</h2>
{_numeros_html(nums)}
<h2>AÇÕES</h2>
<div class="btns">{''.join(botoes)}</div>
{_msg_postagem()}
<h2>CANAIS</h2>{grade}"""
    return _casca(f"{info['nome']} — Pracinha", info["nome"].lower(), corpo)


def pagina_ver(item_id: str) -> str:
    """/redes/ver/<id>: episódio toca dentro do app, sem aba nova."""
    item = _item_por_id(item_id)
    if not item:
        return ""
    video = str(item.get("imagem") or "")
    if not video.startswith("http"):
        return ""
    legenda = str(item.get("legenda") or "")
    corpo = f"""
<a class="voltar" href="/redes">← REDES</a>
<h1 style="font-size:20px">{_esc(item.get("tema") or item.get("serie"))}</h1>
<p class="sub">{_esc(str(item.get("serie") or "").upper())} ·
{_esc(str(item.get("quando") or "")[:16].replace("T", " "))}</p>
<video class="player" src="{_esc(video)}" controls autoplay
playsinline preload="metadata"></video>
<p class="legenda">{_esc(legenda)}</p>"""
    return _casca("Vídeo — Pracinha", "episódio", corpo)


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
