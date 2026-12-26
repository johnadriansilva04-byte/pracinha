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


def _faltam(iso):
    """Quanto falta pra vaga sair: "sai em 1h43". Vazio se não der pra ler."""
    try:
        alvo = datetime.fromisoformat(str(iso))
    except (TypeError, ValueError):
        return ""
    if alvo.tzinfo is None:
        return ""
    segundos = int((alvo - datetime.now(alvo.tzinfo)).total_seconds())
    if segundos < 0:
        return "na hora"
    horas, minutos = divmod(segundos // 60, 60)
    if horas >= 24:
        dias, horas = divmod(horas, 24)
        return f"sai em {dias}d{horas}h"
    return f"sai em {horas}h{minutos:02d}" if horas else f"sai em {minutos}min"


def _milhar(valor):
    """Número curto pra métrica grande: "1,2 mil", "3,4M"."""
    if valor is None:
        return "—"
    try:
        n = float(valor or 0)
    except (TypeError, ValueError):
        return "—"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}M".replace(".", ",")
    if n >= 1000:
        return f"{n / 1000:.1f} mil".replace(".", ",")
    return str(int(n))


def _curto(valor):
    """Número de cartão de rede: cabe em 35px de largura."""
    if valor is None:
        return "—"
    try:
        n = float(valor or 0)
    except (TypeError, ValueError):
        return "—"
    if n >= 1_000_000:
        return f"{n / 1_000_000:.1f}".replace(".", ",") + "M"
    if n >= 1000:
        return f"{n / 1000:.1f}".replace(".", ",") + "k"
    return str(int(n))


def _metricas_canais():
    """Números de cada canal pro painel: só cache, nunca espera a rede."""
    try:
        from . import redes as redes_mod

        return redes_mod.numeros_prontos()
    except Exception as exc:
        print(f"[painel] ERRO_ALTO métricas: {exc}", flush=True)
        return {}


def _resumo_longos():
    """Quantos documentários estão em cada etapa (cofre pode faltar)."""
    try:
        from . import longo
        from .config import Config
        from .registro import Registro

        return longo.Longo(Config(), Registro(Config().data_dir)).resumo()
    except Exception as exc:
        print(f"[painel] ERRO_ALTO longos: {exc}", flush=True)
        return {}


def _fluxo(fila, publicados, longos, vagas):
    """As quatro etapas da emissora, só com o que veio do motor.

    Cada linha mostra o quanto tem e a próxima coisa que vai acontecer:
    é o mapa de "onde o vídeo está" sem precisar caçar card.
    """
    roteiros = int((longos.get("por_status") or {}).get("pronto") or 0)
    produzindo = int((longos.get("por_status") or {}).get("producao") or 0)
    produzindo += len([i for i in fila if i.get("status") == "publicando"])
    na_fila = len([i for i in fila if i.get("status") != "publicando"])
    no_ar = len(publicados)
    proxima = vagas[0] if vagas else {}
    doc_proximo = str(longos.get("proximo") or "")
    etapas = [
        ("roteiro", "ROTEIROS",
         f"{roteiros} prontos · {int((longos.get('por_status') or {}).get('erro') or 0)} com erro",
         roteiros, doc_proximo or "Muse ainda não mandou"),
        ("forno", "EM PRODUÇÃO",
         "motor montando agora" if produzindo else "motor livre",
         produzindo, "próxima vaga " + str(proxima.get("nome") or "—")),
        ("fila", "NA FILA",
         "esperando a hora de sair", na_fila,
         str(fila[0].get("tema") or "—") if fila else "fila vazia"),
        ("noar", "NO AR", "publicado de verdade", no_ar,
         str(publicados[0].get("tema") or "—") if publicados else "nada ainda"),
    ]
    html_etapas = "".join(
        f'<div class="etapa {chave}"><span class="ponto"></span>'
        f"<div><b>{rotulo}</b><small>{_esc(detalhe)}</small>"
        f'<small>{_esc(amostra)}</small></div>'
        f'<span class="n">{n}</span></div>'
        for chave, rotulo, detalhe, n, amostra in etapas)
    return f'<div class="fluxo">{html_etapas}</div>'


def _card_canal(chave, nome, cor, rotulo, classe, numero):
    """Cartão de rede com os três números: olho, curtida e comentário."""
    nums = numero or {}

    def celula(chave_num, icone, etiqueta):
        valor = nums.get(chave_num) if nums else None
        return (f"<div><b>{_esc(_curto(valor) if valor is not None else '—')}"
                f"</b><span><i>{icone}</i><em>{etiqueta}</em></span></div>")

    return (f'<a class="canal" style="--cor:{_esc(cor)}" href="/redes/{_esc(chave)}">'
            f'<span class="ponto"></span>'
            f'<span class="nome">{_esc(nome)}</span>'
            f'<span class="est {_esc(classe)}">{_esc(rotulo)}</span>'
            f'<div class="canalNum">'
            f'{celula("views", "👁", "VIEWS")}'
            f'{celula("likes", "❤", "LIKES")}'
            f'{celula("comments", "💬", "COMENT")}'
            f"</div></a>")


def pagina(estado, fila, vagas, series, svg=""):
    """HTML da aba PRODUÇÃO: métricas em cima, redes no meio, fluxo embaixo.

    Ordem do dono (26/12): a página abre na produção, sem poluição de
    publicação; o total de todas as plataformas fica na cara e o
    número de cada rede vem no card dela.
    """
    estado = estado or {}
    fila = [i for i in (fila or []) if isinstance(i, dict)]
    de_pe = bool(estado.get("ok", True)) and not estado.get("ultimo_erro")
    selo = "DE PÉ" if de_pe else "COM ERRO"
    classe_selo = "ok" if de_pe else "erro"

    grade = "".join(
        f'<span class="chip">{_esc(nome)} <b>{_esc(hora)}</b></span>'
        for _serie, nome, hora in (series or ()))

    try:
        from . import redes as redes_mod
        from .config import Config
        from .fila import Fila
        from .registro import Registro

        cfg = Config()
        publicados = Fila(cfg, Registro(cfg.data_dir)).publicados()
        canais = redes_mod.estado_canais(cfg)
    except Exception as exc:
        print(f"[painel] ERRO_ALTO estado: {exc}", flush=True)
        publicados, canais = [], []
    publicados = [i for i in publicados if isinstance(i, dict)]
    numeros = _metricas_canais()
    longos = _resumo_longos()

    views = sum(int((d or {}).get("views") or 0) for d in numeros.values())
    likes = sum(int((d or {}).get("likes") or 0) for d in numeros.values())
    comentarios = sum(int((d or {}).get("comments") or 0)
                      for d in numeros.values())
    documentos = int((longos.get("por_status") or {}).get("publicado") or 0)

    cards_canal = "".join(
        _card_canal(c["canal"], c["nome"], c["cor"], c["rotulo"],
                    c["classe"], numeros.get(c["canal"]))
        for c in canais)
    conectados = len([c for c in canais if c["classe"] == "ok"])

    linhas = []
    for item in fila[:8]:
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

    no_ar = []
    for item in publicados[:8]:
        canais_ok = item.get("canais_ok") or {}
        marcas = " · ".join(sorted(str(k) for k in canais_ok)) or "sem recibo"
        capa = str(item.get("capa") or "")
        thumb = (f'<img src="{_esc(capa)}" alt="" loading="lazy">'
                 if capa.startswith("https://")
                 else '<span class="vazioThumb">sem<br>capa</span>')
        no_ar.append(
            f'<div class="linha">{thumb}<div>'
            f'<b>{_esc(item.get("tema") or item.get("serie"))}</b>'
            f'<small>{_esc(marcas)} · '
            f'{_esc(_quando(item.get("quando")))}</small></div></div>')
    lista_no_ar = "".join(no_ar) or '<p class="vazio">Nada publicado ainda.</p>'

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
    grade_videos = "".join(cartoes) + "".join(
        f'<a class="video" href="/redes/ver/{_esc(i.get("id"))}">'
        f'<span class="poster"><img src="{_esc(i.get("capa") or "")}" alt="" '
        f'loading="lazy"><span class="play">▶</span></span>'
        f'<span class="info"><b>{_esc(i.get("tema") or i.get("serie"))}</b>'
        f'<span>NO AR</span></span></a>'
        for i in publicados[:12] if i.get("id"))
    grade_videos = grade_videos or '<p class="vazio">Nenhum vídeo pronto ainda.</p>'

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

    proximas_html = "".join(
        f'<span class="chip">{_esc(v.get("hora") or _quando(v.get("quando"))[6:])} '
        f'{_esc(v.get("nome"))} <b>{_esc(_faltam(v.get("quando")).replace("sai em ", ""))}</b></span>'
        for v in (vagas or ())[1:4])

    capa_proximo = str(proximo.get("capa") or "")
    capa_html = (f'<img src="{_esc(capa_proximo)}" alt="" loading="lazy">'
                 if capa_proximo.startswith("https://")
                 else '<span>capa chega junto com o vídeo</span>')

    corpo = f"""
<div class="aba on{" com-erro" if erro else ""}" id="aba-producao">
{card_erro}
<section class="card metricas" aria-label="métricas">
<h2>MÉTRICAS · TODAS AS PLATAFORMAS</h2>
<div class="numGrande">
<div><b>{_esc(_milhar(views))}</b><span>VIEWS</span></div>
<div><b>{_esc(_milhar(likes))}</b><span>LIKES</span></div>
<div><b>{_esc(_milhar(comentarios))}</b><span>COMENTÁRIOS</span></div>
<div><b>{_esc(_milhar(len(publicados)))}</b><span>EPISÓDIOS NO AR</span></div>
<div><b>{_esc(_milhar(documentos))}</b><span>DOCUMENTÁRIOS</span></div>
</div>
</section>

<div class="painelGrid">
<section class="card destaque" aria-label="próxima vaga">
<h2>PRÓXIMA VAGA</h2>
<span class="quando">{_esc(proxima.get("nome") or "—")} · {_esc(_quando(proxima.get("quando")))}</span>
<span class="conta">{_esc(_faltam(proxima.get("quando")))}</span>
<b class="tema">{_esc(proximo.get("tema") or "ainda produzindo")}</b>
<div class="capaGrande">{capa_html}</div>
<div class="segue">{proximas_html}</div>
<span class="meta">última volta {_esc(_quando(estado.get("ultima_volta")) or "—")}</span>
</section>

<section class="card" aria-label="fluxo da produção">
<h2>FLUXO DA PRODUÇÃO</h2>
{_fluxo(fila, publicados, longos, vagas)}
</section>

<section class="card" aria-label="fila pronta">
<h2>FILA PRONTA · {len(fila)}</h2>
<div class="pilha rola">{lista_fila}</div>
</section>

<section class="card" aria-label="no ar">
<h2>NO AR · {len(publicados)}</h2>
<div class="pilha rola">{lista_no_ar}</div>
</section>
</div>

<section class="card" aria-label="redes">
<h2>REDES · {conectados} DE {len(canais)} NO AR</h2>
<div class="canais">{cards_canal or '<p class="vazio">sem leitura dos canais</p>'}</div>
<div class="gradeDia"><span class="rotulo">GRADE DO DIA</span>{grade}</div>
</section>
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
<div class="canais">{cards_canal or '<p class="vazio">sem leitura dos canais</p>'}</div>
<p class="vazio" style="margin-top:8px">Autorizar, ver números e postar na hora.</p>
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
// Só a produção se atualiza sozinha, e só quando está visível: recarregar
// com o console aberto derrubava a leitura no meio.
setInterval(function(){
if(document.body.dataset.aba!=="producao")return;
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
    return estilo.casca("Produção", corpo, ativo="producao",
                        cabecalho=cabecalho, rodape=rodape,
                        extra_js=extra_js)
