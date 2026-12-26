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

from . import estilo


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

    # Canal de cada rede: status vem de fora (redes.estado_canais é
    # barato; números de verdade pedem API e ficam na aba REDES).
    try:
        from . import redes as redes_mod

        canais = redes_mod.estado_canais()
    except Exception:
        canais = []
    bolinhas = "".join(
        f'<a class="canal" style="--cor:{_esc(c["cor"])}" href="/redes">'
        f'<span class="ponto"></span>'
        f'<span class="nome">{_esc(c["nome"])}</span>'
        f'<span class="est {_esc(c["classe"])}">{_esc(c["rotulo"])}</span>'
        f"</a>" for c in canais)

    # Grade de vídeos: cada cartão abre o player aqui dentro.
    cartoes = []
    for item in fila:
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
            f'{_esc(_quando(item.get("quando")))}</span></span></button>')
    grade_videos = ("".join(cartoes)
                    or '<p class="vazio">Nenhum vídeo pronto ainda.</p>')

    linhas = []
    for item in fila[:6]:
        capa = str(item.get("capa") or "")
        video = str(item.get("imagem") or "")
        thumb = (f'<img src="{_esc(capa)}" alt="" loading="lazy">'
                 if capa.startswith("https://")
                 else '<span class="vazioThumb">sem<br>capa</span>')
        toca = (f'<button class="toca" type="button" '
                f'data-video="{_esc(item.get("id"))}" '
                f'data-url="{_esc(video)}" '
                f'data-tema="{_esc(item.get("tema") or item.get("serie"))}">'
                f"VER</button>" if video.startswith("https://") else "")
        linhas.append(
            f'<div class="linha">{thumb}<div>'
            f'<b>{_esc(item.get("tema") or item.get("serie"))}</b>'
            f'<small>{_esc(str(item.get("serie") or "").upper())} · '
            f'{_esc(_quando(item.get("quando")))} · '
            f'{_esc(item.get("status") or "fila")}</small></div>{toca}</div>')
    lista_fila = "".join(linhas) or '<p class="vazio">Nenhum vídeo pronto.</p>'

    # O antigo card "PRÓXIMO VÍDEO" saiu: poluía o painel e a fila
    # já mostra o mesmo com data e status.
    erro = estado.get("ultimo_erro") or ""
    card_erro = (f'<section class="card erro" role="alert">'
                 f'<h2>ÚLTIMO ERRO</h2><p>{_esc(erro)}</p></section>'
                 if erro else "")
    personagem = f'<div class="avatar">{svg}</div>' if svg else ""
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
        f'<section class="card"><h2>PARCERIAS · {total_cliques} '
        f'CLIQUE{"S" if total_cliques != 1 else ""}</h2>'
        f'<div class="chips">{linhas_parceria}</div></section>'
        if total_cliques else "")

    proxima = vagas[0] if vagas else {}
    por_vaga = {(i.get("serie"), str(i.get("quando") or "")[:16]): i
                for i in fila}
    proximo = por_vaga.get(
        (proxima.get("serie"), str(proxima.get("quando") or "")[:16]), {})
    cabecalho = f"""
<header>
<div class="marca">
{personagem}
<div>
<h1>PRACINHA</h1>
<p class="sub">emissora autônoma · {_esc(len(fila))} na fila</p>
</div>
</div>
<span class="selo {classe_selo}">{selo}</span>
</header>"""

    capa_proximo = str(proximo.get("capa") or "")
    capa_html = (f'<img src="{_esc(capa_proximo)}" alt="" loading="lazy">'
                 if capa_proximo.startswith("https://")
                 else '<span>capa chega junto com o vídeo</span>')

    corpo = f"""
<div class="aba on{" com-erro" if erro else ""}" id="aba-painel">
{card_erro}
<div class="painelGrid">
<section class="card destaque" aria-label="próxima vaga">
<h2>PRÓXIMA VAGA</h2>
<span class="quando">{_esc(proxima.get("nome") or "—")} · {_esc(_quando(proxima.get("quando")))}</span>
<b class="tema">{_esc(proximo.get("tema") or "ainda produzindo")}</b>
<div class="capaGrande">{capa_html}</div>
<span class="meta">última volta {_esc(_quando(estado.get("ultima_volta")) or "—")}</span>
</section>

<section class="card" aria-label="fila pronta">
<h2>FILA PRONTA · {len(fila)}</h2>
<div class="pilha rola">{lista_fila}</div>
</section>

<section class="card" aria-label="redes">
<h2>REDES · <a href="/redes" style="color:inherit;text-decoration:none">ABRIR →</a></h2>
<div class="canais">{bolinhas or '<p class="vazio">sem leitura dos canais</p>'}</div>
</section>

<section class="card" aria-label="grade do dia">
<h2>GRADE DO DIA</h2>
<div class="chips">{grade}</div>
</section>
</div>
</div>

<div class="aba" id="aba-videos">
<section class="card" aria-label="vídeos prontos">
<h2>VÍDEOS · TOQUE PRA ASSISTIR</h2>
<div class="gradeVideos">{grade_videos}</div>
</section>
</div>

<div class="aba" id="aba-redes">
<div class="pilha">
<a class="card" href="/redes" style="text-decoration:none;color:inherit">
<h2>REDES · ABRIR →</h2>
<div class="canais">{bolinhas or '<p class="vazio">sem leitura dos canais</p>'}</div>
<p class="vazio" style="margin-top:8px">Status, números e postagem na hora.</p>
</a>
{card_parcerias}
</div>
</div>

<div class="aba" id="aba-logs">
<section class="card" style="min-height:0">
<h2>LOGS AO VIVO</h2>
<iframe class="logs" src="/auth/console" title="console de logs"
loading="lazy"></iframe>
</section>
</div>

<div class="aba" id="aba-sistema">
<div class="pilha">
<div class="sysgrid">
<a href="/healthz">SAÚDE<small>healthz</small></a>
<a href="/estado">ESTADO<small>json · senha</small></a>
<a href="/auth/console">CONSOLE<small>senha</small></a>
<a href="/painel">ATUALIZAR<small>recarrega</small></a>
</div>
<section class="card"><h2>SOBRE</h2>
<p class="vazio">Bot e motor rodam na máquina do dono via Docker.
Este painel só mostra; quem decide é a automação.</p></section>
</div>
</div>
"""

    extra_js = """
// Só o painel se atualiza sozinho, e só quando está visível: recarregar
// com o console aberto derrubava a leitura no meio.
setInterval(function(){
if(document.body.dataset.aba!=="painel")return;
if(document.visibilityState!=="visible")return;
if(document.getElementById("tela").classList.contains("on"))return;
location.reload();},60000);
if("serviceWorker" in navigator){
navigator.serviceWorker.register("/sw.js").catch(function(){});}
"""
    rodape = ('<footer>Atualiza sozinho a cada minuto · quem produz e publica '
              "é a máquina do dono · "
              '<a href="/termos">Termos</a> · '
              '<a href="/privacidade">Privacidade</a></footer>')
    return estilo.casca("Painel", corpo, ativo="painel",
                        cabecalho=cabecalho, rodape=rodape,
                        extra_js=extra_js)
