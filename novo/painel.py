"""Painel do bot novo: a raiz abre a emissora, não um JSON.

Em 20/12/2026 o dono clicou em Pracinha e caiu numa tela branca
dizendo "true": o servidor novo só tinha /healthz, /estado e
/webhook, e qualquer outra rota devolvia o mesmo JSON de saúde.
O painel tinha ficado pra trás na troca pro aplicativo do zero,
igual ao Telegram e ao webhook antes dele.

Aqui fica só a página (HTML pronto no servidor, sem depender de
script pra aparecer): personagem oficial confinado no card,
status, próximo vídeo, grade fixa e fila pronta atrás de um toque.
Nenhum comando, nenhum segredo: quem comanda é o cérebro, o
painel mostra. /healthz, /estado e /webhook não mudam.
"""
import html
from datetime import datetime


def rota(caminho):
    """Nome da rota GET, ou None pra rota que não existe."""
    limpo = (caminho or "/").partition("?")[0].rstrip("/") or "/"
    if limpo in ("/", "/painel"):
        return "painel"
    if limpo in ("/healthz", "/estado", "/webhook"):
        return limpo[1:]
    if limpo == "/manifest.json":
        return "manifest"
    if limpo == "/manifest-console.json":
        return "manifest_console"
    if limpo == "/sw.js":
        return "sw"
    if limpo == "/icone-192.png":
        return "icone192"
    if limpo == "/icone-512.png":
        return "icone512"
    return None


# ---------- PWA: o painel instala no celular como app ----------

def manifest():
    """Manifesto mínimo pro 'Adicionar à tela inicial' virar app."""
    return {
        "name": "Pracinha — Painel",
        "short_name": "Pracinha",
        "start_url": "/painel",
        "scope": "/",
        "display": "standalone",
        "background_color": "#020604",
        "theme_color": "#020604",
        "icons": [
            {"src": "/icone-192.png", "sizes": "192x192",
             "type": "image/png", "purpose": "any"},
            {"src": "/icone-512.png", "sizes": "512x512",
             "type": "image/png", "purpose": "any"},
        ],
    }


def manifest_console():
    """Manifesto do console: abre direto nos logs, não no painel."""
    m = manifest()
    m["name"] = "Pracinha — Console"
    m["short_name"] = "Console"
    m["start_url"] = "/auth/console"
    return m


SW_JS = """// Painel Pracinha: página sempre fresca, shell em cache.
const CACHE = "pracinha-painel-v1";
const SHELL = ["/painel", "/manifest.json", "/icone-192.png"];
self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(CACHE).then((c) => c.addAll(SHELL)));
  self.skipWaiting();
});
self.addEventListener("activate", (e) => {
  e.waitUntil(caches.keys().then((ks) =>
    Promise.all(ks.filter((k) => k !== CACHE).map((k) => caches.delete(k)))));
  self.clients.claim();
});
self.addEventListener("fetch", (e) => {
  const url = new URL(e.request.url);
  // API e rotas de comando nunca passam pelo cache.
  if (e.request.method !== "GET" || url.pathname !== "/painel") return;
  e.respondWith(
    fetch(e.request).then((r) => {
      const copia = r.clone();
      caches.open(CACHE).then((c) => c.put("/painel", copia));
      return r;
    }).catch(() => caches.match("/painel"))
  );
});
"""


_ICONE_CACHE = {}


def icone(tamanho: int):
    """PNG do ícone gerado na hora: P verde no fundo escuro do painel.
    Sem arquivo estático — o ícone nasce do tema, não de asset."""
    if tamanho in _ICONE_CACHE:
        return _ICONE_CACHE[tamanho]
    import io
    from PIL import Image, ImageDraw
    img = Image.new("RGB", (tamanho, tamanho), "#020604")
    d = ImageDraw.Draw(img)
    margem = int(tamanho * 0.08)
    d.rounded_rectangle([margem, margem, tamanho - margem,
                         tamanho - margem],
                        radius=int(tamanho * 0.18),
                        outline="#1d4d33", width=max(2, tamanho // 64))
    # P geométrico central
    x0, y0 = tamanho * 0.30, tamanho * 0.22
    x1, y1 = tamanho * 0.70, tamanho * 0.78
    pw = tamanho * 0.075
    d.rectangle([x0, y0, x0 + pw, y1], fill="#2bff9e")
    d.rectangle([x0, y0, x1, y0 + pw], fill="#2bff9e")
    d.rectangle([x0 + pw * 2.2, y0 + pw * 3.2,
                 x1, y0 + pw * 3.2 + pw], fill="#2bff9e")
    buf = io.BytesIO()
    img.save(buf, format="PNG")
    dados = buf.getvalue()
    _ICONE_CACHE[tamanho] = dados
    return dados


def _esc(valor):
    return html.escape(str(valor or ""), quote=True)


def _quando(iso):
    try:
        return datetime.fromisoformat(str(iso)).strftime("%d/%m às %H:%M")
    except (TypeError, ValueError):
        return str(iso or "")


def pagina(estado, fila, vagas, series, svg=""):
    """HTML do painel a partir do estado vivo da emissora."""
    estado = estado or {}
    fila = [i for i in (fila or []) if isinstance(i, dict)]
    de_pe = bool(estado.get("ok", True)) and not estado.get("ultimo_erro")
    selo = "DE PÉ" if de_pe else "COM ERRO"
    classe_selo = "ok" if de_pe else "erro"

    grade = "".join(
        f'<span class="chip">{_esc(nome)} <b>{_esc(hora)}</b></span>'
        for _serie, nome, hora in (series or []))

    itens = []
    for item in fila:
        capa = str(item.get("capa") or "")
        video = str(item.get("imagem") or "")
        thumb = (f'<img src="{_esc(capa)}" alt="" loading="lazy">'
                 if capa.startswith("https://") else "")
        if video.startswith("https://") and item.get("id"):
            ver = (f'<a href="/redes/ver/{_esc(item.get("id"))}">'
                   f'ver vídeo</a>')
        else:
            ver = ""
        itens.append(
            f'<li>{thumb}<div><b>{_esc(item.get("tema") or item.get("serie"))}</b>'
            f'<small>{_esc(str(item.get("serie") or "").upper())} · '
            f'{_esc(_quando(item.get("quando")))} · '
            f'{_esc(item.get("status") or "fila")}</small>{ver}</div></li>')
    lista_fila = "".join(itens) or "<li>Nenhum vídeo pronto ainda.</li>"

    # O antigo card "PRÓXIMO VÍDEO" saiu: poluía o painel e a fila
    # já mostra o mesmo com data e status.
    erro = estado.get("ultimo_erro") or ""
    card_erro = (f'<section class="card erro" role="alert">'
                 f'<h2>ÚLTIMO ERRO</h2><p>{_esc(erro)}</p></section>'
                 if erro else "")
    personagem = f'<div class="personagem">{svg}</div>' if svg else ""
    try:
        import parcerias as parcerias_mod

        contagem = parcerias_mod.cliques()
        linhas_parceria = "".join(
            f'<span class="chip">{_esc(parcerias_mod.OFERTAS[slug]["nome"])} '
            f'<b>{int(contagem.get(slug) or 0)}</b></span>'
            for slug in sorted(parcerias_mod.ofertas()))
    except Exception:
        linhas_parceria = ""
    total_cliques = sum(int(contagem.get(s) or 0)
                        for s in parcerias_mod.ofertas()) \
        if linhas_parceria else 0
    card_parcerias = (
        f'<details class="card"><summary>PARCERIAS · {total_cliques} '
        f'CLIQUE{"S" if total_cliques != 1 else ""}</summary>'
        f'<div class="grade">{linhas_parceria}</div></details>'
        if total_cliques else "")

    card_redes = """<a class="card redes" href="/redes">
<div class="redes-topo"><h2>REDES</h2>
<span class="redes-seta">ABRIR →</span></div>
<div class="redes-dots">
<i style="background:#ff5c8a"></i><i style="background:#ff4444"></i>
<i style="background:#25f4ee"></i><i style="background:#ff7b54"></i>
<i style="background:#55aaff"></i></div>
<p class="redes-sub">Instagram · YouTube · TikTok · Pinterest · Página
— status, números e postagem na hora.</p>
</a>"""

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#020604">
<meta name="mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black">
<link rel="manifest" href="/manifest.json">
<link rel="apple-touch-icon" href="/icone-192.png">
<title>Pracinha — emissora autônoma</title>
<style>
*{{box-sizing:border-box}}
html{{background:#020604}}
body{{margin:0;background:#020604;color:#dcffeb;position:relative;
overflow-x:hidden;
font-family:'Cascadia Code',Consolas,'Courier New',monospace;font-size:13px}}
#chuva{{position:fixed;inset:0;z-index:0;opacity:.34;pointer-events:none}}
#scan{{position:fixed;inset:0;z-index:5;pointer-events:none;
background:repeating-linear-gradient(0deg,transparent 0 2px,rgba(0,0,0,.22) 2px 4px)}}
#vigia{{position:fixed;inset:0;z-index:0;pointer-events:none;
background:radial-gradient(ellipse at 50% -10%,rgba(20,120,50,.18),transparent 60%)}}
main{{max-width:760px;margin:0 auto;padding:16px 14px 28px;position:relative;z-index:2}}
header{{display:flex;gap:14px;align-items:center}}
.personagem{{width:92px;height:92px;flex:0 0 92px;border-radius:18px;
overflow:hidden;border:1px solid #1d4d33;
box-shadow:0 0 18px rgba(51,255,102,.25)}}
.personagem svg{{width:100%;height:100%;display:block}}
h1{{margin:0;font-size:30px;letter-spacing:4px;color:#33ff66;
text-shadow:0 0 12px rgba(51,255,102,.7),0 0 40px rgba(51,255,102,.3);
animation:brilho 3s ease-in-out infinite}}
@keyframes brilho{{0%,100%{{text-shadow:0 0 12px rgba(51,255,102,.7),0 0 40px rgba(51,255,102,.3)}}
50%{{text-shadow:0 0 18px rgba(51,255,102,.95),0 0 60px rgba(51,255,102,.45)}}}}
.sub{{color:#8fd8ae;margin:2px 0 8px;letter-spacing:3px;font-size:11px}}
.selo{{display:inline-block;padding:3px 12px;border-radius:4px;
font-size:11px;font-weight:700;letter-spacing:2px;
box-shadow:0 0 12px currentColor}}
.selo.ok{{background:#03130a;color:#33ff66;border:1px solid #14532d}}
.selo.erro{{background:#1a0505;color:#ff5555;border:1px solid #7a1f1f;
animation:pisca 1s steps(1) infinite}}
@keyframes pisca{{50%{{opacity:.4}}}}
.meta{{color:#8fd8ae;font-size:12px;margin-top:6px;letter-spacing:.5px}}
.card{{background:rgba(4,14,8,.88);border:1px solid #14532d;border-radius:14px;
padding:16px;margin-top:14px;position:relative;
box-shadow:0 0 0 rgba(51,255,102,0),inset 0 0 30px rgba(10,60,25,.25);
transition:box-shadow .3s,border-color .3s}}
.card:hover{{border-color:#1f8f4d;
box-shadow:0 0 18px rgba(51,255,102,.18),inset 0 0 30px rgba(10,60,25,.3)}}
.card::before{{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;
background:linear-gradient(#33ff66,transparent);border-radius:3px 0 0 3px;
opacity:.7}}
.card h2{{margin:0 0 8px;font-size:12px;letter-spacing:3px;color:#2bff9e;
text-shadow:0 0 8px rgba(43,255,158,.5)}}
.card.erro{{border-color:#7a1f1f;background:#150707;
box-shadow:0 0 18px rgba(255,60,60,.12)}}
.card.erro h2{{color:#ff6b6b}}
.proximo b{{font-size:20px;display:block;color:#f2fff2}}
.proximo .quando{{color:#7be7ff;font-weight:700;font-size:14px;
text-shadow:0 0 8px rgba(123,231,255,.5)}}
.capa{{width:100%;max-height:300px;object-fit:cover;border-radius:10px;
margin-top:10px;display:block;border:1px solid #14532d;
box-shadow:0 0 20px rgba(0,0,0,.6)}}
.chip{{display:inline-block;border:1px solid #14532d;border-radius:6px;
padding:6px 12px;margin:3px 2px;font-size:12px;color:#b9f4d2;
background:rgba(3,19,10,.6);letter-spacing:.5px;
transition:box-shadow .2s,transform .2s}}
.chip:hover{{box-shadow:0 0 12px rgba(51,255,102,.35);transform:translateY(-1px)}}
.chip b{{color:#7be7ff}}
details.card summary{{cursor:pointer;font-weight:700;letter-spacing:2px;
color:#2bff9e;list-style:none}}
details.card summary::before{{content:"&#9656; ";color:#55aaff}}
details.card[open] summary::before{{content:"&#9662; "}}
ul{{list-style:none;margin:12px 0 0;padding:0}}
li{{display:flex;gap:12px;align-items:center;padding:10px 0;
border-top:1px solid #0f3d1c;transition:background .2s}}
li:hover{{background:rgba(20,60,30,.15)}}
li img{{width:54px;height:72px;object-fit:cover;border-radius:8px;flex:0 0 54px;
border:1px solid #14532d}}
li small{{display:block;color:#8fd8ae;margin:2px 0;font-size:11px}}
a{{color:#7be7ff}}
a.card.redes{{display:block;text-decoration:none;color:inherit}}
a.card.redes:hover{{border-color:#25f4ee;
box-shadow:0 0 26px rgba(37,244,238,.3),inset 0 0 30px rgba(10,60,25,.3)}}
a.card.redes::before{{background:linear-gradient(#25f4ee,#33ff66,transparent)}}
.redes-topo{{display:flex;justify-content:space-between;align-items:center}}
.redes-seta{{font-size:11px;letter-spacing:2px;color:#25f4ee;
text-shadow:0 0 8px rgba(37,244,238,.6)}}
.redes-dots{{display:flex;gap:8px;margin:12px 0 8px}}
.redes-dots i{{width:12px;height:12px;border-radius:50%;display:block;
box-shadow:0 0 10px currentColor}}
.redes-sub{{color:#8fd8ae;font-size:12px;margin:0;letter-spacing:.5px;
line-height:1.6}}
.acoes{{margin-top:14px;display:flex;gap:10px;flex-wrap:wrap}}
.acoes a{{border:1px solid #14532d;border-radius:8px;padding:9px 16px;
text-decoration:none;font-weight:700;letter-spacing:1px;color:#33ff66;
background:rgba(3,19,10,.6);transition:box-shadow .2s}}
.acoes a:hover{{box-shadow:0 0 14px rgba(51,255,102,.4)}}
footer{{color:#3d6a4d;font-size:11px;margin-top:18px;letter-spacing:.5px}}
.abas{{display:flex;gap:8px;margin:14px 0 0;flex-wrap:wrap;
position:sticky;top:0;z-index:5;padding:8px 0;
background:linear-gradient(#020604 70%,transparent)}}
.abas a:focus-visible,details summary:focus-visible{{outline:2px solid #2bff9e;
outline-offset:3px;border-radius:8px}}
.abas a{{border:1px solid #14532d;border-radius:8px;padding:9px 18px;
text-decoration:none;font-weight:700;color:#8fd8ae;font-size:12px;
letter-spacing:2px;background:rgba(3,19,10,.6);transition:all .2s}}
.abas a:hover{{color:#33ff66;box-shadow:0 0 12px rgba(51,255,102,.3)}}
.abas a.on{{background:#0c3;color:#021207;border-color:#0c3;
box-shadow:0 0 16px rgba(0,204,51,.5)}}
.aba{{display:none}}
.aba.on{{display:block;animation:dig .4s ease-out}}
@keyframes dig{{from{{opacity:0;transform:translateY(6px)}}to{{opacity:1;transform:none}}}}
iframe.logs{{width:100%;height:calc(100dvh - 190px);min-height:320px;
border:1px solid #14532d;border-radius:14px;background:#020604;
box-shadow:0 0 20px rgba(0,0,0,.6)}}
@media (min-width:820px){{iframe.logs{{height:calc(100dvh - 210px)}}}}
.sysgrid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));
gap:10px;margin-top:14px}}
.sysgrid a{{display:block;border:1px solid #14532d;border-radius:10px;
padding:16px;text-align:center;text-decoration:none;font-weight:700;
color:#33ff66;letter-spacing:2px;background:rgba(3,19,10,.6);
transition:box-shadow .2s}}
.sysgrid a:hover{{box-shadow:0 0 16px rgba(51,255,102,.4)}}
::-webkit-scrollbar{{width:6px}}
::-webkit-scrollbar-thumb{{background:#14532d;border-radius:3px}}
@media(min-width:1024px){{
main{{max-width:1280px}}
#aba-painel.aba.on{{display:flex;gap:18px;align-items:flex-start}}
.coluna{{flex:1 1 0;min-width:0}}
.coluna-esq{{flex:1.2 1 0}}
.coluna .card{{margin-top:14px}}
.coluna-esq .card.proximo{{margin-top:0}}
}}
/* Celular: fonte e respiro maiores — o painel é pra olhar de longe,
   não pra caçar letra miúda empilhada no topo. */
@media (max-width:640px){{
body{{font-size:15px}}
main{{padding:12px 10px 24px}}
.personagem{{width:64px;height:64px;flex-basis:64px;border-radius:14px}}
h1{{font-size:24px;letter-spacing:3px}}
.sub{{font-size:12px;letter-spacing:2px}}
.selo{{font-size:12px;padding:4px 14px}}
.meta{{font-size:13px}}
.aba.on{{padding:4px 0}}
.card{{padding:18px;margin-top:16px;border-radius:16px}}
.card h2{{font-size:14px;letter-spacing:2px}}
.chip{{font-size:13px;padding:8px 14px}}
li{{padding:13px 0}}
li img{{width:60px;height:80px;flex-basis:60px}}
li small{{font-size:12px}}
.redes-sub{{font-size:13px;line-height:1.7}}
.redes-seta{{font-size:12px}}
.acoes a{{padding:12px 18px;font-size:14px}}
footer{{font-size:12px}}
.abas a{{padding:11px 18px;font-size:13px}}
iframe.logs{{min-height:60dvh}}
}}
</style>
</head>
<body>
<canvas id="chuva"></canvas><div id="vigia"></div><div id="scan"></div>
<main>
<header>
{personagem}
<div>
<h1>PRACINHA</h1>
<p class="sub">emissora autônoma</p>
<span class="selo {classe_selo}">{selo}</span>
<div class="meta">{len(fila)} vídeo{"s" if len(fila) != 1 else ""} pronto{"s" if len(fila) != 1 else ""} na fila ·
última volta {_esc(_quando(estado.get("ultima_volta")) or "—")}</div>
</div>
</header>

<nav class="abas" role="tablist" aria-label="Seções do painel">
<a href="#painel" data-aba="painel" class="on" role="tab"
aria-selected="true">PAINEL</a>
<a href="#logs" data-aba="logs" role="tab" aria-selected="false">LOGS AO VIVO</a>
<a href="#sistema" data-aba="sistema" role="tab"
aria-selected="false">SISTEMA</a>
</nav>

<div class="aba on" id="aba-painel">
<div class="coluna coluna-esq">
{card_redes}
{card_erro}

{card_parcerias}
</div>

<div class="coluna coluna-dir">
<details class="card">
<summary>FILA PRONTA ({len(fila)})</summary>
<ul>{lista_fila}</ul>
</details>

<details class="card">
<summary>GRADE FIXA · {len(series or [])} VÍDEOS POR DIA</summary>
{grade}
</details>
</div>
</div>

<div class="aba" id="aba-logs">
<iframe class="logs" src="/auth/console" title="console de logs"
loading="lazy"></iframe>
<p style="color:#5f8a6e;font-size:12px;margin-top:8px">Console ao vivo:
cliques, passagens, logins e alertas. Pede a senha do painel na
primeira vez e fica guardada no aparelho.</p>
</div>

<div class="aba" id="aba-sistema">
<div class="sysgrid">
<a href="/healthz">SAÚDE</a>
<a href="/estado">ESTADO JSON<br><small style="color:#5f8a6e;font-weight:400">pede a senha do console</small></a>
<a href="/manifest.json">MANIFEST</a>
<a href="/auth/console">CONSOLE CHEIO</a>
<a href="/painel">ATUALIZAR</a>
</div>
<section class="card"><h2>SOBRE</h2>
<p style="color:#8fd8ae;font-size:13px">Bot e motor rodam na máquina do
dono via Docker. Este painel só mostra; quem decide é a automação.</p>
</section>
</div>

<footer>Atualiza sozinho a cada minuto. Quem produz e publica é a
máquina do dono; este painel só mostra.<br>
<a href="/termos">Termos de Serviço</a> ·
<a href="/privacidade">Política de Privacidade</a></footer>
</main>
<script>
var CHUVA=document.getElementById("chuva"),cx=CHUVA.getContext("2d");
var CH="アカサタナハマヤラワ01<>/=+*PRACINHA";
var gotas=[];var W,H;
function tam(){{W=CHUVA.width=innerWidth;H=CHUVA.height=innerHeight;
gotas=[];for(var i=0;i<70;i++)gotas.push({{x:Math.random()*W,y:Math.random()*H,s:.6+Math.random()}});}}
addEventListener("resize",tam);tam();
setInterval(function(){{cx.fillStyle="rgba(2,6,4,.08)";cx.fillRect(0,0,W,H);
cx.font="18px monospace";cx.fillStyle="#2ecc5f";
for(var i=0;i<gotas.length;i++){{var g=gotas[i];
cx.fillText(CH[Math.floor(Math.random()*CH.length)],g.x,g.y);
g.y+=17*g.s;if(g.y>H){{g.y=0;g.x=Math.random()*W;}}}}}},50);
function aba(id){{
document.querySelectorAll(".aba").forEach(function(e){{
e.classList.toggle("on",e.id==="aba-"+id);}});
document.querySelectorAll(".abas a").forEach(function(e){{
var on=e.dataset.aba===id;
e.classList.toggle("on",on);
e.setAttribute("aria-selected",on?"true":"false");}});
document.body.dataset.aba=id;}}
document.querySelectorAll(".abas a").forEach(function(e){{
e.onclick=function(ev){{ev.preventDefault();aba(e.dataset.aba);
history.replaceState(null,"","#"+e.dataset.aba);}};}});
var h=(location.hash||"#painel").slice(1);
aba(document.getElementById("aba-"+h)?h:"painel");
window.addEventListener("scroll",function(){{
sessionStorage.setItem("rolagem",window.scrollY);}},{{passive:true}});
var guardado=sessionStorage.getItem("rolagem");
if(guardado)window.scrollTo(0,+guardado);
// Só o painel se atualiza sozinho: recarregar com o console aberto
// derrubava a leitura no meio.
setInterval(function(){{
if(document.body.dataset.aba!=="painel")return;
if(document.visibilityState!=="visible")return;
location.reload();}},60000);
if("serviceWorker" in navigator){{
navigator.serviceWorker.register("/sw.js").catch(function(){{}});}}
</script>
</body>
</html>
"""
