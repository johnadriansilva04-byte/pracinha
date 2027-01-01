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

from . import estilo, grade


def rota(caminho):
    """Nome da rota GET, ou None pra rota que não existe."""
    limpo = (caminho or "/").partition("?")[0].rstrip("/") or "/"
    if limpo in ("/", "/painel"):
        return "painel"
    if limpo == "/painel/logs":
        return "logs"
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


CSS_HOME = """
/* ---------- hub: capa de cartoes, telas abrem por cima ---------- */
body[data-aba="inicio"]>header,body[data-aba="inicio"]>footer{display:none}
#aba-inicio{height:100%;overflow-y:auto;padding:14px}
.hub{display:grid;gap:18px;height:100%;
grid-template-columns:repeat(var(--cols,3),minmax(0,240px));
grid-auto-rows:min-content;justify-content:center;align-content:center}
.mod{position:relative;display:flex;flex-direction:column;gap:8px;
min-height:140px;padding:18px 18px 14px;border:1px solid var(--linha);
border-radius:16px;background:linear-gradient(165deg,rgba(6,26,16,.95),
rgba(3,14,9,.95));text-decoration:none;color:inherit;overflow:hidden;
box-shadow:inset 0 1px 0 rgba(49,255,168,.08),0 10px 26px rgba(0,0,0,.45);
transition:transform .16s,border-color .16s,box-shadow .16s}
.mod::before{content:"";position:absolute;left:0;top:0;bottom:0;width:3px;
background:var(--tom,var(--verde));opacity:.75}
.mod::after{content:"";position:absolute;right:-18px;bottom:-24px;width:90px;
height:90px;border-radius:50%;background:radial-gradient(circle,
color-mix(in srgb,var(--tom,var(--verde)) 16%,transparent),transparent 70%);
pointer-events:none}
.mod:hover{transform:translateY(-3px);border-color:var(--tom,var(--verde));
box-shadow:0 0 24px rgba(49,255,168,.22),inset 0 1px 0 rgba(49,255,168,.14)}
.mod:active{transform:scale(.985)}
.mod-head{display:flex;align-items:center;gap:9px}
.mod-idx{margin-left:auto;font-size:9px;font-weight:700;
letter-spacing:.2em;color:var(--fraco);opacity:.75}
.mod-ico{font-size:19px;color:var(--tom);text-shadow:0 0 12px var(--tom)}
.led{width:7px;height:7px;border-radius:50%;background:var(--tom);
box-shadow:0 0 9px var(--tom)}
.mod-nome{font-size:11px;font-weight:700;letter-spacing:.22em;
color:var(--texto)}
.mod-num{font-size:32px;font-weight:700;line-height:1.05;color:var(--tom);
text-shadow:0 0 14px var(--tom)}
.mod-num small{font-size:8.5px;font-weight:700;letter-spacing:.16em;
color:var(--fraco);margin-left:7px}
.mod-dica{font-size:9.5px;letter-spacing:.04em;color:var(--fraco);
line-height:1.35}
.mod-seta{position:absolute;right:12px;bottom:10px;font-size:17px;
color:var(--tom);opacity:.55}
.voltar{border:1px solid var(--linha2);border-radius:10px;padding:8px 14px;
background:rgba(4,18,12,.92);color:var(--verde);cursor:pointer;
font:700 10px/1 ui-monospace,Consolas,monospace;letter-spacing:.18em}
.voltar:hover{border-color:var(--verde);box-shadow:0 0 14px rgba(49,255,168,.35)}
@media (max-width:719px){
.hub{--cols:2 !important;gap:12px}
.mod{min-height:120px;padding:14px}}
@media (min-width:720px){
#aba-producao{grid-template-rows:auto minmax(0,1fr) auto}
#aba-producao.com-erro{grid-template-rows:auto auto minmax(0,1fr) auto}}

/* ---------- logs: console de duas zonas (mesmo do /auth/console) ---------- */
#aba-logs.on{grid-template-rows:auto minmax(0,1fr)}
.console{display:flex;flex-direction:column;min-height:0;height:100%;
gap:8px}
#zstats{color:#2ea84f;font-size:10px;letter-spacing:.5px;padding:0 2px}
#aviso{padding:9px 12px;border:1px solid #14532d;border-radius:8px;
color:#33ff66;font-size:10.5px;line-height:1.55;position:relative;z-index:2}
#aviso.alerta{border-color:#7a1f1f;color:#ff8a8a;background:#150707}
#zonas{flex:1;min-height:0;display:flex;flex-direction:column;gap:10px}
#critico,#geral{border:1px solid #14532d;border-radius:10px;
background:rgba(3,10,6,.9);overflow:hidden;display:flex;
flex-direction:column;min-height:0}
#critico{border-color:#5c1a1a;box-shadow:0 0 14px rgba(255,60,60,.15)}
.zcab{padding:10px 14px;font-size:10px;letter-spacing:2px;font-weight:700;
border-bottom:1px solid #14532d;display:flex;justify-content:space-between;
align-items:center;gap:8px;flex-wrap:wrap}
#critico .zcab{color:#ff6b6b;border-bottom-color:#5c1a1a}
#geral .zcab{color:#33ff66}
#contador{color:#2ea84f;font-size:10px;letter-spacing:1px}
.zbtn{background:#03130a;border:1px solid #14532d;color:#33ff66;
font:700 9px/1 ui-monospace,Consolas,monospace;padding:8px 12px;
cursor:pointer;letter-spacing:1px;border-radius:8px}
.zbtn:hover{border-color:#33ff66;box-shadow:0 0 10px rgba(51,255,102,.35)}
.zbtn[disabled]{opacity:.35;cursor:default}
.mini{display:flex;gap:5px;flex-wrap:wrap;margin-top:6px}
.mini button{background:#1a0505;border:1px solid #7a1f1f;color:#ff8a8a;
font:700 9px/1 ui-monospace,Consolas,monospace;padding:7px 11px;
cursor:pointer;letter-spacing:1px;border-radius:7px}
.mini button:hover{background:#3a0d0d;box-shadow:0 0 10px rgba(255,80,80,.5)}
.mini button.ok{background:#03130a;border-color:#14532d;color:#33ff66}
.mini button:disabled{opacity:.35;cursor:default}
#statuscmd{font-size:9.5px;color:#ffcc33;min-height:1.1em;padding:7px 14px;
border-top:1px solid #5c1a1a}
.zcorpo{display:flex;overflow:hidden;flex:1;min-height:0}
.znums{color:#1e5c36;text-align:right;padding:8px 8px 8px 12px;
user-select:none;white-space:pre;font-size:11px;line-height:1.75;
flex:0 0 auto;overflow:hidden}
.zlinhas{flex:1;padding:8px 10px 8px 4px;overflow-y:auto;
overscroll-behavior:contain;min-height:0}
.l{position:relative;min-height:1.5em;white-space:pre-wrap;
word-break:break-word;font-size:11px;line-height:1.7}
.l .t{color:#6b7f74;font-size:9.5px;margin-right:8px}
.l .lnk{color:#7be7ff}
.v{color:#f2fff2}.a{color:#55aaff}.y{color:#ffcc33}
.r{color:#ff5555;font-weight:700}.g{color:#66ff99}.p{color:#7d8a99}
.zlinhas::-webkit-scrollbar{width:4px}
.zlinhas::-webkit-scrollbar-thumb{background:#14532d}
@media(min-width:1024px){
#zonas{flex-direction:row;align-items:stretch}
#critico{flex:0 0 34%}
#geral{flex:1}}

/* ---------- console: acabamento tatico ---------- */
#filtros{display:flex;gap:6px;align-items:center;flex-wrap:wrap;padding:0 2px}
#busca{flex:1;min-width:110px;background:#03130a;border:1px solid #14532d;
color:#33ff66;font:inherit;font-size:10px;padding:8px 11px;border-radius:8px;
outline:none;letter-spacing:.03em}
#busca::placeholder{color:#1e5c36}
#busca:focus{border-color:#33ff66;box-shadow:0 0 12px rgba(51,255,102,.3)}
.fchip{border:1px solid #14532d;background:#03130a;color:#2ea84f;
font:700 9px/1 ui-monospace,Consolas,monospace;padding:8px 11px;
border-radius:20px;cursor:pointer;letter-spacing:1px;white-space:nowrap;
transition:all .15s}
.fchip:hover{border-color:#33ff66;color:#33ff66}
.fchip.on{color:#021207;background:#33ff66;border-color:#33ff66;
box-shadow:0 0 12px rgba(51,255,102,.45)}
#achados{font-size:9px;letter-spacing:1px;color:#2ea84f;
white-space:nowrap;min-width:44px;text-align:right}
mark{background:rgba(255,204,51,.25);color:#ffe9a8;
border-radius:2px;padding:0 1px}
#busca::-webkit-search-cancel-button{filter:invert(.7)}
#critico,#geral{position:relative}
#critico::before,#geral::before{content:"";position:absolute;left:-1px;
top:-1px;width:15px;height:15px;border-left:2px solid #33ff66;
border-top:2px solid #33ff66;pointer-events:none}
#critico::after,#geral::after{content:"";position:absolute;right:-1px;
bottom:-1px;width:15px;height:15px;border-right:2px solid #33ff66;
border-bottom:2px solid #33ff66;pointer-events:none}
#critico::before,#critico::after{border-color:#ff6b6b}
#critico.pulsa{animation:critpulsa 1.1s ease-out}
@keyframes critpulsa{0%{box-shadow:0 0 34px rgba(255,60,60,.75)}
100%{box-shadow:0 0 14px rgba(255,60,60,.15)}}
.zcab{font-size:11px}
#zstats{font-size:11px;color:#33ff66;text-shadow:0 0 8px rgba(51,255,102,.4)}
.l.nova{animation:dig .4s ease-out}
.l.nova::after{content:"";position:absolute;left:0;top:0;bottom:0;width:2px;
background:#33ff66;box-shadow:0 0 8px #33ff66;animation:fadeout 4s forwards}
@keyframes dig{from{opacity:0;filter:blur(2px)}to{opacity:1;filter:none}}
@keyframes fadeout{to{opacity:0}}

/* ---------- acabamento hacker nas telas ---------- */
.relogio{margin-left:auto;font-size:10px;letter-spacing:.16em;
color:var(--ciano);text-shadow:0 0 10px rgba(94,241,255,.55);
font-variant-numeric:tabular-nums;white-space:nowrap}
.telaHead{display:flex;align-items:center;gap:14px;
border-bottom:1px solid var(--linha);padding-bottom:11px;
background:linear-gradient(90deg,rgba(49,255,168,.05),transparent 55%)}
.telaTitulo{font-size:clamp(15px,3.2vw,21px);font-weight:700;
letter-spacing:.3em;color:var(--verde);
text-shadow:0 0 14px rgba(49,255,168,.5);white-space:nowrap;
overflow:hidden;text-overflow:ellipsis}
.telaTitulo::before{content:"88 ";color:var(--ciano);
text-shadow:0 0 10px rgba(94,241,255,.6)}
.telaHead .relogio{margin-left:auto;font-size:11px}
.hubClock{position:fixed;top:calc(10px + env(safe-area-inset-top));
right:calc(14px + env(safe-area-inset-right));z-index:5;margin:0}
.hub{background-image:linear-gradient(rgba(49,255,168,.045) 1px,transparent 1px),
linear-gradient(90deg,rgba(49,255,168,.045) 1px,transparent 1px);
background-size:36px 36px;border-radius:18px}

/* producao: destaque vivo + fluxo pulsando */
.card.destaque{border-color:rgba(94,241,255,.45);
box-shadow:0 0 26px rgba(94,241,255,.14),
inset 0 1px 0 rgba(94,241,255,.14);animation:destaqueGlow 3.2s ease-in-out infinite}
@keyframes destaqueGlow{0%,100%{box-shadow:0 0 18px rgba(94,241,255,.10),
inset 0 1px 0 rgba(94,241,255,.12)}50%{box-shadow:0 0 34px rgba(94,241,255,.28),
inset 0 1px 0 rgba(94,241,255,.2)}}
.live{display:inline-flex;align-items:center;gap:6px;font-size:8px;
letter-spacing:.22em;color:#ff5d5d;font-weight:700;vertical-align:middle}
.live::before{content:"";width:7px;height:7px;border-radius:50%;
background:#ff3b3b;box-shadow:0 0 10px #ff3b3b;
animation:pisca 1.1s steps(1) infinite}
.conta.urgente{color:var(--ambar);animation:pisca 1s steps(1) infinite}
.conta.critico{color:#ff6b6b}
.etapa .ponto{animation:pulsoPonto 2.6s ease-in-out infinite}
.etapa:nth-child(2) .ponto{animation-delay:.5s}
.etapa:nth-child(3) .ponto{animation-delay:1s}
.etapa:nth-child(4) .ponto{animation-delay:1.5s}
@keyframes pulsoPonto{0%,100%{opacity:1}50%{opacity:.3}}
.capaGrande::after{content:"";position:absolute;inset:0;z-index:1;
background:repeating-linear-gradient(0deg,transparent 0 3px,
rgba(0,0,0,.22) 3px 5px);pointer-events:none}
.capaGrande{position:relative}

/* videos: scanline no poster */
.video .poster::after{content:"";position:absolute;inset:0;z-index:1;
background:repeating-linear-gradient(0deg,transparent 0 3px,
rgba(0,0,0,.18) 3px 5px);pointer-events:none}
.video .poster .play{z-index:2}
.video:hover .poster::after{background:repeating-linear-gradient(0deg,
transparent 0 3px,rgba(94,241,255,.10) 3px 5px)}

/* redes: radar no ponto do canal */
.canal .ponto{animation:radar 2.4s ease-out infinite}
@keyframes radar{0%{box-shadow:0 0 10px var(--cor),0 0 22px var(--cor),
0 0 0 0 color-mix(in srgb,var(--cor,#31ffa8) 55%,transparent)}
70%{box-shadow:0 0 10px var(--cor),0 0 22px var(--cor),
0 0 0 10px transparent}
100%{box-shadow:0 0 10px var(--cor),0 0 22px var(--cor),
0 0 0 0 transparent}}

/* sistema: atalhos com moldura de terminal */
.sysgrid a{position:relative;padding:14px 24px}
.sysgrid a::before,.sysgrid a::after{content:"";position:absolute;
top:50%;width:9px;height:9px;pointer-events:none}
.sysgrid a::before{left:7px;border-left:2px solid var(--fraco);
border-top:2px solid var(--fraco);transform:translateY(-65%) rotate(45deg)}
.sysgrid a::after{right:7px;border-right:2px solid var(--fraco);
border-bottom:2px solid var(--fraco);transform:translateY(-35%) rotate(45deg)}
.sysgrid a:hover::before,.sysgrid a:hover::after{border-color:var(--verde);
filter:drop-shadow(0 0 4px var(--verde))}
.videosSub{font-size:9px;font-weight:700;letter-spacing:.22em;
color:var(--ciano);text-shadow:0 0 10px rgba(94,241,255,.4);
border-top:1px solid var(--linha);padding-top:9px;margin-top:4px}
"""


def pagina(estado, fila, vagas, series, svg=""):
    """HTML da aba PRODUÇÃO: métricas em cima, redes no meio, fluxo embaixo.

    Ordem do dono (26/12): a página abre na produção, sem poluição de
    publicação; o total de todas as plataformas fica na cara e o
    número de cada rede vem no card dela.
    """
    estado = estado or {}
    # So a grade vigente na tela: publicado/fila da grade velha
    # (07h/21h30, Memes/Leis) misturado parecia duas grades (26/12).
    def _vigente(i):
        if not isinstance(i, dict):
            return False
        if i.get("serie") in ("achadinhos", "proprios"):
            return True
        return (i.get("serie") in grade.FILA
                and str(i.get("quando") or "")[11:16] in grade.VAGAS_HORAS)

    fila = [i for i in (fila or []) if _vigente(i)]
    de_pe = bool(estado.get("ok", True)) and not estado.get("ultimo_erro")
    selo = "DE PÉ" if de_pe else "COM ERRO"
    classe_selo = "ok" if de_pe else "erro"

    chips_grade = "".join(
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
    publicados = [i for i in publicados if _vigente(i)]
    numeros = _metricas_canais()
    longos = _resumo_longos()

    cards_canal = "".join(
        _card_canal(c["canal"], c["nome"], c["cor"], c["rotulo"],
                    c["classe"], numeros.get(c["canal"]))
        for c in canais)
    conectados = len([c for c in canais if c["classe"] == "ok"])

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
    grade_fila = "".join(cartoes) or (
        '<p class="vazio">Nenhum vídeo pronto ainda.</p>')
    grade_ar = "".join(
        f'<a class="video" href="/redes/ver/{_esc(i.get("id"))}">'
        f'<span class="poster"><img src="{_esc(i.get("capa") or "")}" alt="" '
        f'loading="lazy"><span class="play">▶</span></span>'
        f'<span class="info"><b>{_esc(i.get("tema") or i.get("serie"))}</b>'
        f'<span>NO AR</span></span></a>'
        for i in publicados[:12] if i.get("id")) or (
        '<p class="vazio">Nada publicado ainda.</p>')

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

    prox_nome = _esc(proxima.get("nome") or "—")
    prox_hora = _esc(_quando(proxima.get("quando")) or "—")
    hub = [
        ("producao", "PRODUÇÃO", "&#9654;", str(len(fila)), "NA FILA",
         "próxima " + prox_nome + " · " + prox_hora, "var(--verde)"),
        ("videos", "VÍDEOS", "&#9638;", str(len(publicados)), "NO AR",
         str(len(fila)) + " prontos esperando a vez", "var(--ciano)"),
        ("redes", "REDES", "&#9678;", str(conectados) + "/" + str(len(canais)),
         "CANAIS", "números, autorização e postagem", "var(--rosa)"),
        ("logs", "LOGS", "&#8801;", "AO VIVO", "REGISTRO",
         "últimas linhas do bot", "var(--ambar)"),
        ("sistema", "SISTEMA", "&#10010;", "4", "ATALHOS",
         "saúde, estado e console", "var(--verde2)"),
    ]
    cols = 1
    while cols * cols < len(hub):
        cols += 1
    cartoes_home = "".join(
        '<a class="mod" data-ir="' + aba + '" href="#' + aba + '" '
        'style="--tom:' + cor + '">'
        '<span class="mod-head"><i class="led"></i>'
        '<span class="mod-ico">' + ico + '</span>'
        '<span class="mod-idx">' + str(n).zfill(2) + '</span></span>'
        '<b class="mod-nome">' + nome + '</b>'
        '<span class="mod-num">' + _esc(num) + '<small>' + rotulo +
        '</small></span>'
        '<span class="mod-dica">' + _esc(dica) + '</span>'
        '<span class="mod-seta">&#8594;</span></a>'
        for n, (aba, nome, ico, num, rotulo, dica, cor)
        in enumerate(hub, 1))
    voltar = ('<div class="telaHead"><button class="voltar" type="button" '
              'data-ir="inicio">&#8249; INÍCIO</button>'
              '<span class="telaTitulo">PRODUÇÃO</span>'
              '<span class="relogio"></span></div>')
    corpo = f"""
<div class="aba on" id="aba-inicio">
<span class="relogio hubClock"></span>
<div class="hub" style="--cols:{cols}">{cartoes_home}</div>
</div>

<div class="aba{" com-erro" if erro else ""}" id="aba-producao">
{voltar}
{card_erro}
<div class="painelGrid">
<section class="card destaque" aria-label="próxima vaga">
<h2>PRÓXIMA VAGA <span class="live">AO VIVO</span></h2>
<span class="quando">{_esc(proxima.get("nome") or "—")} · {_esc(_quando(proxima.get("quando")))}</span>
<span class="conta" id="contaVaga" data-alvo="{_esc(proxima.get("quando"))}">{_esc(_faltam(proxima.get("quando")))}</span>
<b class="tema">{_esc(proximo.get("tema") or "ainda produzindo")}</b>
<div class="capaGrande">{capa_html}</div>
<div class="segue">{proximas_html}</div>
<span class="meta">última volta {_esc(_quando(estado.get("ultima_volta")) or "—")}</span>
</section>

<details class="card recolhido">
<summary>FLUXO DA PRODUÇÃO · TOQUE PRA VER</summary>
{_fluxo(fila, publicados, longos, vagas)}
</details>

</div>

<section class="card" aria-label="grade do dia">
<h2>GRADE DO DIA</h2>
<div class="gradeDia">{chips_grade}</div>
</section>
</div>

<div class="aba" id="aba-videos">
<div class="telaHead"><button class="voltar" type="button" data-ir="inicio">&#8249; INÍCIO</button><span class="telaTitulo">VÍDEOS</span><span class="relogio"></span></div>
<section class="card" aria-label="vídeos prontos">
<h2>VÍDEOS · TOQUE PRA ASSISTIR</h2>
<div class="videosSub">NA FILA · {len(fila)} PRONTOS</div>
<div class="gradeVideos">{grade_fila}</div>
<div class="videosSub">NO AR · {len(publicados)} PUBLICADOS</div>
<div class="gradeVideos">{grade_ar}</div>
</section>
</div>

<div class="aba" id="aba-redes">
<div class="telaHead"><button class="voltar" type="button" data-ir="inicio">&#8249; INÍCIO</button><span class="telaTitulo">REDES</span><span class="relogio"></span></div>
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
<div class="telaHead"><button class="voltar" type="button" data-ir="inicio">&#8249; INÍCIO</button><span class="telaTitulo">LOGS</span><span class="relogio"></span></div>
<div class="console">
<div id="zstats">conectando ao cofre…</div>
<div id="filtros">
<input id="busca" type="search" placeholder="buscar ip, texto, rota, cidade…  ( / )" autocomplete="off">
<span id="achados"></span>
<span class="fchip on" data-f="todos">TODOS</span>
<span class="fchip" data-f="critico">&#9888; CRÍTICOS</span>
<span class="fchip" data-f="login">LOGIN</span>
<span class="fchip" data-f="visita">VISITA</span>
<span class="fchip" data-f="maquina">MÁQUINA</span>
<span class="fchip" data-f="decisao">DECISÃO</span>
<span class="fchip" data-f="pulso">PULSO</span>
</div>
<div id="aviso" style="display:none"></div>
<div id="zonas">
<div id="critico">
<div class="zcab"><span>&#9888; ALERTAS — PRECISA DE VOCÊ</span>
<span id="contador"></span></div>
<div class="zcorpo"><div class="znums" id="cnums"></div>
<div class="zlinhas" id="clinhas"></div></div>
<div id="statuscmd"></div>
</div>
<div id="geral">
<div class="zcab"><span>&#9646; HISTÓRICO GERAL — TUDO QUE ACONTECE</span>
<span style="display:flex;gap:6px">
<button id="exportar" class="zbtn" type="button">&#8681; EXPORTAR</button>
<button id="pausar" class="zbtn" type="button">&#10074;&#10074; PAUSAR</button>
<button id="limpar" class="zbtn" type="button">&#10005; LIMPAR</button>
</span></div>
<div class="zcorpo"><div class="znums" id="nums"></div>
<div class="zlinhas" id="linhas"></div></div>
</div>
</div>
</div>
</div>

<div class="aba" id="aba-sistema">
<div class="telaHead"><button class="voltar" type="button" data-ir="inicio">&#8249; INÍCIO</button><span class="telaTitulo">SISTEMA</span><span class="relogio"></span></div>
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

function mostrarTela(aba,empilha){
if(!document.getElementById("aba-"+aba))aba="inicio";
document.querySelectorAll(".aba").forEach(function(e){
e.classList.toggle("on",e.id==="aba-"+aba);});
document.body.dataset.aba=aba;
var t=document.getElementById("tela");
if(t&&t.classList.contains("on")){var f=t.querySelector(".fecha");
if(f)f.click();}
if(empilha&&history.pushState)history.pushState(null,"","#"+aba);
else if(history.replaceState)history.replaceState(null,"","#"+aba);
window.scrollTo(0,0);}
document.querySelectorAll("[data-ir]").forEach(function(a){
a.addEventListener("click",function(ev){ev.preventDefault();
mostrarTela(a.dataset.ir,true);});});
function porHash(){var h=(location.hash||"").replace("#","");
if(h.indexOf("ver-")===0)return;
mostrarTela(h||"inicio",false);}
window.addEventListener("popstate",porHash);
window.addEventListener("hashchange",porHash);
(function(){var h=(location.hash||"").replace("#","");
if(h&&document.getElementById("aba-"+h))mostrarTela(h);})();
// A capa e a produção se atualizam sozinhas, e só quando está visível: recarregar
// com o console aberto derrubava a leitura no meio.
setInterval(function(){
var abaAtual=document.body.dataset.aba;
if(abaAtual!=="inicio"&&abaAtual!=="producao")return;
if(document.visibilityState!=="visible")return;
if(document.getElementById("tela").classList.contains("on"))return;
location.reload();},60000);
if("serviceWorker" in navigator){
navigator.serviceWorker.register("/sw.js").catch(function(){});}
var CORES={verde:"g",azul:"a",amarelo:"y",vermelho:"r",dono:"v",
passagem:"p",pulso:"p"};
var ULT={},ULTC={},PAUSADO=0,EVS=[],FILTRO="todos",BUSCA="";
function esc(v){return String(v==null?"":v).replace(/[&<>"']/g,function(c){
return {"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c];});}
function hora(q){var h=new Date(q*1000);return ("0"+h.getHours()).slice(-2)+":"+
("0"+h.getMinutes()).slice(-2)+":"+("0"+h.getSeconds()).slice(-2);}
function escRe(t){return String(t).replace(/[.*+?^${}()|[\]\\]/g,"\\$&");}
function marca(t){if(!BUSCA)return t;
try{return t.replace(new RegExp(escRe(BUSCA),"gi"),"<mark>$&</mark>");}
catch(x){return t;}}
function linha(e,acoes){var cor=CORES[e.cor]||"a";var txt=esc(e.texto||"");
if(!txt){var det=[];
if(e.pais)det.push(esc(e.pais));if(e.cidade)det.push(esc(e.cidade));
if(e.isp)det.push(esc(e.isp));
if(e.webrtc&&e.webrtc.length)det.push("WEBRTC:"+esc(e.webrtc.join(",")));
if(e.navegador)det.push(esc(e.navegador));if(e.tz)det.push(esc(e.tz));
var tag=e.dono?"[DONO] ":e.tipo==="passagem"?("[rota "+esc(e.rota||"")+"] "):
e.tipo==="login"?"[LOGIN] ":e.tipo==="visita"?"[visita] ":
e.tipo==="pulso"?("["+esc(e.metodo||"GET")+" "+esc(e.rota||"/")+"] "):"";
txt=esc(e.ip||"?")+"  "+tag+det.join(" · ");}
txt=marca(txt);
var link=e.link?'<br><span class="lnk">&#128279; '+esc(e.link)+"</span>":"";
var mini="";
if(acoes){var alvo=e.alvo||(e.proc?{proc:String(e.proc)}:{});
var aj="";try{aj=encodeURIComponent(JSON.stringify(alvo));}catch(x){}
mini='<div class="mini">'+
(alvo.proc?'<button data-acao="bloquear" data-alvo="'+aj+'">&#128683; BLOQUEAR</button>':"")+
'<button data-acao="trancar" data-alvo="'+aj+'">&#128274; TRANCAR</button>'+
'<button data-acao="isolar" data-alvo="'+aj+'">&#128683; ISOLAR</button>'+
'<button data-acao="desligar" data-alvo="'+aj+'">&#9940; DESLIGAR</button>'+
'<button class="ok" data-acao="paz" data-alvo="'+aj+'">&#9989; PAZ</button></div>';}
return '<div class="l '+cor+'"><span class="t">'+hora(e.quando)+
"</span>"+txt+link+mini+"</div>";}
function numerar(box,nnums){var n=document.getElementById(nnums),
l=document.getElementById(box),c=l.children.length;n.textContent="";
for(var i=0;i<c;i++)n.textContent+=(i+1)+String.fromCharCode(10);}
function avisoC(txt,alerta){var a=document.getElementById("aviso");
if(!a)return;if(!txt){a.style.display="none";return;}
a.innerHTML=txt;a.style.display="block";a.className=alerta?"alerta":"";}
function statsC(total,ultimo){var z=document.getElementById("zstats");
if(z)z.textContent=(total||0)+" eventos · último "+(ultimo||"—")+
" · lido às "+new Date().toLocaleTimeString("pt-BR");}
function ehCrit(e){return e.nivel==="critico"||e.cor==="vermelho";}
function passa(e){if(FILTRO==="critico"&&!ehCrit(e))return false;
if(FILTRO==="login"&&["login","login_ok","login_falhou"].indexOf(e.tipo)<0)return false;
if(FILTRO==="visita"&&["visita","passagem"].indexOf(e.tipo)<0)return false;
if(FILTRO==="maquina"&&e.tipo!=="maquina")return false;
if(FILTRO==="decisao"&&e.tipo!=="decisao")return false;
if(FILTRO==="pulso"&&e.tipo!=="pulso")return false;
if(BUSCA){var blob=((e.ip||"")+" "+(e.texto||"")+" "+(e.rota||"")+" "+
(e.pais||"")+" "+(e.cidade||"")+" "+(e.navegador||"")+" "+
(e.isp||"")+" "+(e.tz||"")+" "+(e.metodo||"")+" "+(e.tipo||"")+" "+
(e.nivel||"")).toLowerCase();
if(blob.indexOf(BUSCA)<0)return false;}
return true;}
function renderGeral(){var html="",vistos=0;
for(var i=0;i<EVS.length;i++){var e=EVS[i];
if(passa(e)){vistos++;html+=linha(e,0);}}
document.getElementById("linhas").innerHTML=html||
'<div class="l p" style="opacity:1">nada neste filtro</div>';
var ach=document.getElementById("achados");
if(ach)ach.textContent=(FILTRO!=="todos"||BUSCA)?
vistos+"/"+EVS.length:"";
numerar("linhas","nums");}
function filtrar(tipo){FILTRO=tipo;
document.querySelectorAll(".fchip").forEach(function(c){
c.classList.toggle("on",c.dataset.f===tipo);});
renderGeral();}
document.querySelectorAll(".fchip").forEach(function(c){
c.addEventListener("click",function(){filtrar(c.dataset.f);});});
var buscaEl=document.getElementById("busca"),buscaT=null;
buscaEl.addEventListener("input",function(){
clearTimeout(buscaT);var self=this;
buscaT=setTimeout(function(){
BUSCA=self.value.trim().toLowerCase();renderGeral();},120);});
document.addEventListener("keydown",function(ev){
var tag=(ev.target.tagName||"").toLowerCase();
if(ev.key==="/"&&tag!=="input"&&tag!=="textarea"){
ev.preventDefault();buscaEl.focus();buscaEl.select();}
else if(ev.key==="Escape"&&document.activeElement===buscaEl){
buscaEl.value="";BUSCA="";renderGeral();buscaEl.blur();}});
function nodeDa(html){var t=document.createElement("div");
t.innerHTML=html;return t.firstChild;}
function puxarLogs(){if(document.body.dataset.aba!=="logs")return;
fetch("/painel/logs",{credentials:"same-origin"}).then(function(r){
if(!r.ok){avisoC("servidor respondeu "+r.status,1);return null;}
return r.json();}).then(function(d){
if(!d)return;
var ev=(d.eventos||[]).concat(d.vivo||[]).sort(function(a,b){
return (b.quando||0)-(a.quando||0);}).slice(0,250);
for(var i=0;i<ev.length;i++)ev[i].texto=ev[i].texto||"";
if(PAUSADO){EVS=ev;statsC(ev.length,ev.length?hora(ev[ev.length-1].quando):"");
if(FILTRO!=="todos"||BUSCA)renderGeral();return;}
var primeira=!ULT.__ok,novasG=[],novasC=[];
for(var i=0;i<ev.length;i++){var e=ev[i];
var k=e.quando+"|"+e.ip+"|"+(e.tipo||"")+"|"+(e.rota||"")+"|"+(e.metodo||"");
var era=ULT[k];ULT[k]=1;
var eraC=ULTC[k];ULTC[k]=1;
if(primeira)continue;
if(!era){novasG.push(e);if(ehCrit(e))novasC.push(e);}}
EVS=ev;
if(primeira){
document.getElementById("linhas").innerHTML="";
var hc="";for(var j=0;j<ev.length;j++){var ce=ev[j];
if(ce.nivel==="critico"||ce.cor==="vermelho")hc+=linha(ce,1);}
document.getElementById("clinhas").innerHTML=hc||
'<div class="l p" style="opacity:1">nada urgente agora — o que exigir você aparece aqui</div>';
ULT.__ok=1;ULTC.__ok=1;
avisoC(ev.length?"":"NADA REGISTRADO AINDA — visita, login e alerta aparecem aqui.",0);
if(FILTRO!=="todos"||BUSCA)renderGeral();
else{var html0="";for(var q=0;q<ev.length;q++)html0+=linha(ev[q],0);
document.getElementById("linhas").innerHTML=html0||
'<div class="l p" style="opacity:1">nada ainda</div>';numerar("linhas","nums");}
statsC(ev.length,ev.length?hora(ev[0].quando):"");return;}
var filtrado=(FILTRO!=="todos"||BUSCA);
for(var m=novasG.length-1;m>=0;m--){var nd=nodeDa(linha(novasG[m],0));
nd.classList.add("nova");
document.getElementById("linhas").insertBefore(nd,
document.getElementById("linhas").firstChild);}
if(!filtrado){var box=document.getElementById("linhas");
while(box.children.length>420){var velho=box.lastElementChild;
if(!velho)break;velho.remove();}}
for(var n=0;n<novasC.length;n++){var ec=nodeDa(linha(novasC[n],1));
ec.classList.add("nova");
var cb=document.getElementById("clinhas");
cb.insertBefore(ec,cb.firstChild);
while(cb.children.length>60){var v2=cb.lastElementChild;
if(!v2)break;v2.remove();}
var cz=document.getElementById("critico");
cz.classList.remove("pulsa");void cz.offsetWidth;cz.classList.add("pulsa");}
if(filtrado)renderGeral();else numerar("linhas","nums");
numerar("clinhas","cnums");
statsC(ev.length,ev.length?hora(ev[0].quando):"");});}
document.getElementById("clinhas").addEventListener("click",function(ev){
var b=ev.target.closest?ev.target.closest("button[data-acao]"):null;
if(!b)return;
var alvo={};try{alvo=JSON.parse(decodeURIComponent(b.dataset.alvo||""));}catch(x){}
b.disabled=true;
fetch("/auth/console/acao",{method:"POST",credentials:"same-origin",
headers:{"Content-Type":"application/json"},
body:JSON.stringify({acao:b.dataset.acao,alvo:alvo})})
.then(function(r){return r.json();}).then(function(j){
var st=document.getElementById("statuscmd");
if(st)st.textContent=(j&&j.ok?"OK — comando na fila":"falhou: "+
(j&&(j.erro||"sem resposta")));}).catch(function(){
var st=document.getElementById("statuscmd");
if(st)st.textContent="não consegui falar com o bot";});});
document.getElementById("pausar").onclick=function(){PAUSADO=PAUSADO?0:1;
this.innerHTML=PAUSADO?"&#9654; RETOMAR":"&#10074;&#10074; PAUSAR";};
document.getElementById("limpar").onclick=function(){
document.getElementById("linhas").innerHTML="";
document.getElementById("clinhas").innerHTML="";
document.getElementById("nums").textContent="";
document.getElementById("cnums").textContent="";};
document.getElementById("exportar").onclick=function(){
fetch("/painel/logs").then(function(r){return r.json();}).then(function(d){
var blob=new Blob([JSON.stringify(d,null,2)],{type:"application/json"});
var a=document.createElement("a");a.href=URL.createObjectURL(blob);
a.download="console-"+Date.now()+".json";a.click();});};

/* relogio ao vivo + contagem regressiva da proxima vaga */
var RELOGIOS=document.querySelectorAll(".relogio");
var CV=document.getElementById("contaVaga");
var ALVO_VAGA=CV?Date.parse(CV.dataset.alvo||""):NaN;
function tick(){var n=new Date(),agora=n.getTime();
var txt=("0"+n.getHours()).slice(-2)+":"+("0"+n.getMinutes()).slice(-2)+
":"+("0"+n.getSeconds()).slice(-2);
for(var i=0;i<RELOGIOS.length;i++)RELOGIOS[i].textContent=txt;
if(CV&&!isNaN(ALVO_VAGA)){var ms=ALVO_VAGA-agora;
if(ms<0){CV.className="conta critico";CV.textContent="na hora";}
else{var s=Math.floor(ms/1000),h=Math.floor(s/3600),
m=Math.floor(s%3600/60),ss=s%60,
mm=("0"+m).slice(-2),s2=("0"+ss).slice(-2);
CV.textContent=h>0?("sai em "+h+"h"+mm+"m"+s2+"s")
:m>0?("sai em "+m+"m"+s2+"s"):("sai em "+s2+"s");
CV.className="conta"+(ms<30*60*1000?" urgente":"")+
(ms<5*60*1000?" critico":"");}}}
tick();setInterval(tick,1000);
"""
    rodape = ('<footer>Atualiza sozinho a cada minuto · quem produz e publica '
              "é a máquina do dono · "
              '<a href="/termos">Termos</a> · '
              '<a href="/privacidade">Privacidade</a></footer>')
    return estilo.casca("Pracinha", corpo, ativo="inicio",
                        cabecalho=cabecalho, rodape=rodape,
                        extra_css=CSS_HOME, extra_js=extra_js,
                        mostra_nav=False)
