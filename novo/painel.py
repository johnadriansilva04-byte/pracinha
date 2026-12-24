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
    vagas = [v for v in (vagas or []) if isinstance(v, dict)]
    por_vaga = {(i.get("serie"), str(i.get("quando") or "")[:16]): i
                for i in fila}
    proxima = vagas[0] if vagas else {}
    proximo = por_vaga.get(
        (proxima.get("serie"), str(proxima.get("quando") or "")[:16]), {})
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
        ver = (f'<a href="{_esc(video)}" target="_blank" '
               f'rel="noopener">ver vídeo</a>'
               if video.startswith("https://") else "")
        itens.append(
            f'<li>{thumb}<div><b>{_esc(item.get("tema") or item.get("serie"))}</b>'
            f'<small>{_esc(str(item.get("serie") or "").upper())} · '
            f'{_esc(_quando(item.get("quando")))} · '
            f'{_esc(item.get("status") or "fila")}</small>{ver}</div></li>')
    lista_fila = "".join(itens) or "<li>Nenhum vídeo pronto ainda.</li>"

    capa_proximo = str(proximo.get("capa") or "")
    thumb_proximo = (
        f'<img class="capa" src="{_esc(capa_proximo)}" alt="">'
        if capa_proximo.startswith("https://") else "")
    tema_proximo = proximo.get("tema") or "ainda produzindo"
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
body{{margin:0;background:#020604;color:#dcffeb;
font-family:system-ui,-apple-system,"Segoe UI",sans-serif}}
main{{max-width:760px;margin:0 auto;padding:16px 14px 28px}}
header{{display:flex;gap:14px;align-items:center}}
.personagem{{width:92px;height:92px;flex:0 0 92px;border-radius:18px;
overflow:hidden;border:1px solid #1d4d33}}
.personagem svg{{width:100%;height:100%;display:block}}
h1{{margin:0;font-size:30px;letter-spacing:2px}}
.sub{{color:#8fd8ae;margin:2px 0 8px}}
.selo{{display:inline-block;padding:3px 10px;border-radius:999px;
font-size:12px;font-weight:700;letter-spacing:1px}}
.selo.ok{{background:#0c3;color:#021207}}
.selo.erro{{background:#e33;color:#fff}}
.meta{{color:#8fd8ae;font-size:13px;margin-top:6px}}
.card{{background:#07120c;border:1px solid #1d4d33;border-radius:18px;
padding:16px;margin-top:14px}}
.card h2{{margin:0 0 8px;font-size:13px;letter-spacing:2px;color:#2bff9e}}
.card.erro{{border-color:#7a1f1f;background:#150707;
box-shadow:0 0 18px rgba(255,60,60,.12)}}
.card.erro h2{{color:#ff6b6b}}
.proximo b{{font-size:22px;display:block}}
.proximo .quando{{color:#7be7ff;font-weight:700}}
.capa{{width:100%;max-height:300px;object-fit:cover;border-radius:12px;
margin-top:10px;display:block}}
.chip{{display:inline-block;border:1px solid #1d4d33;border-radius:999px;
padding:5px 10px;margin:3px 2px;font-size:12px;color:#b9f4d2}}
.chip b{{color:#7be7ff}}
details.card summary{{cursor:pointer;font-weight:700;letter-spacing:1px}}
ul{{list-style:none;margin:12px 0 0;padding:0}}
li{{display:flex;gap:12px;align-items:center;padding:10px 0;
border-top:1px solid #123524}}
li img{{width:54px;height:72px;object-fit:cover;border-radius:8px;flex:0 0 54px}}
li small{{display:block;color:#8fd8ae;margin:2px 0}}
a{{color:#7be7ff}}
.acoes{{margin-top:14px;display:flex;gap:10px;flex-wrap:wrap}}
.acoes a{{border:1px solid #1d4d33;border-radius:999px;padding:8px 14px;
text-decoration:none;font-weight:700}}
footer{{color:#5f8a6e;font-size:12px;margin-top:18px}}
.abas{{display:flex;gap:6px;margin:14px 0 0;flex-wrap:wrap;
position:sticky;top:0;z-index:5;padding:8px 0;
background:linear-gradient(#020604 70%,transparent)}}
.abas a:focus-visible,details summary:focus-visible{{outline:2px solid #2bff9e;
outline-offset:3px;border-radius:999px}}
.abas a{{border:1px solid #1d4d33;border-radius:999px;padding:8px 16px;
text-decoration:none;font-weight:700;color:#8fd8ae;font-size:13px}}
.abas a.on{{background:#0c3;color:#021207;border-color:#0c3}}
.aba{{display:none}}
.aba.on{{display:block}}
iframe.logs{{width:100%;height:calc(100dvh - 190px);min-height:320px;
border:1px solid #1d4d33;border-radius:18px;background:#020604}}
@media (min-width:820px){{iframe.logs{{height:calc(100dvh - 210px)}}}}
.sysgrid{{display:grid;grid-template-columns:repeat(auto-fill,minmax(160px,1fr));
gap:10px;margin-top:14px}}
.sysgrid a{{display:block;border:1px solid #1d4d33;border-radius:14px;
padding:14px;text-align:center;text-decoration:none;font-weight:700}}
</style>
</head>
<body>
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
{card_erro}

<section class="card proximo">
<h2>PRÓXIMO VÍDEO</h2>
<span class="quando">{_esc(proxima.get("nome") or "—")} ·
{_esc(_quando(proxima.get("quando")))}</span>
<b>{_esc(tema_proximo)}</b>
{thumb_proximo}
</section>

<details class="card">
<summary>FILA PRONTA ({len(fila)})</summary>
<ul>{lista_fila}</ul>
</details>

{card_parcerias}

<details class="card">
<summary>GRADE FIXA · 7 VÍDEOS POR DIA</summary>
{grade}
</details>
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
<a href="/estado">ESTADO JSON</a>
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
máquina do dono; este painel só mostra.</footer>
</main>
<script>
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
