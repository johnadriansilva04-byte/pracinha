"""Painel do Pracinha: interface do dono, servida pelo próprio bot.

O laboratório não é embutido: a aba mostra os números e um cartão que abre o
motor de pesquisa em outra aba.
"""

import json
import os
from pathlib import Path

import httpx

import alerta
import pagamento
import pesquisa
import seguranca
from conversas import codigo

LAB_URL = "https://pracinha-lab.vercel.app"
TABELAS_LAB = ("documentos", "leituras", "sessoes", "esteiras", "contas")
ESTADO = Path(os.environ.get("DATA_DIR", str(Path(__file__).parent))) / "estado.json"


# ---------------------------------------------------------------------------
# A tela inicial: um cartão por assunto, nada mais. Cada cartão abre a sua
# própria tela (o resto vive lá dentro, nunca junto com outro assunto).
# ---------------------------------------------------------------------------
MODULOS = (
    ("central", "Comando", "pausar, retomar, testar", "accent", False),
    ("chamados", "Me responder", "gente esperando você", "warn", True),
    ("conversas", "Conversas", "quem falou, o que pediu", "cyan", False),
    ("posts", "Posts", "o que vai ao ar e quando", "accent", False),
    ("videos", "Meus vídeos", "cortes, envios, peças", "cyan", False),
    ("agenda", "Agenda", "horários livres e marcados", "accent", False),
    ("arco", "Arco do dia", "o fio da história de hoje", "cyan", False),
    ("eugenia", "Eugenia", "o processo, episódio a episódio", "magenta", False),
    ("tese", "Tese", "o caso e os relatos", "accent", False),
    ("presenca", "Presença", "conferência e ausência", "cyan", False),
    ("emergencia", "Emergência", "chaves e aviso público", "warn", True),
    ("raiox", "Raio-x", "números do dia", "accent", False),
    ("laboratorio", "Laboratório", "teste das peças", "cyan", False),
    ("guarda", "Guarda", "chaves e portas", "accent", False),
    ("simples", "Botão", "soltar e recolher", "warn", False),
    ("resumo", "Resumo", "o conjunto, num olhar", "cyan", False),
    ("mais", "Ver os outros", "a lista completa", "muted", False),
)

TONS = {"accent": "#2bff9e", "cyan": "#22d3ee", "warn": "#ffcc66", "magenta": "#ff2d95", "muted": "#6f9a95"}

ICONES = {
    "simples": '<path d="M12 3.5v3M12 17.5v3M4.5 12h3M16.5 12h3M7 7l2 2M15 15l2 2M17 7l-2 2M9 15l-2 2"/>',
    "central": '<path d="M4 7h16M4 12h10M4 17h7"/><circle cx="18" cy="12" r="2"/><circle cx="14" cy="17" r="2"/>',
    "resumo": '<path d="M4 19V9M10 19V5M16 19v-7M22 19H2"/>',
    "conversas": '<path d="M21 12a8 8 0 1 1-3.2-6.4"/><path d="M3 21l3-3"/><path d="M8 11h8M8 15h5"/>',
    "chamados": '<path d="M12 3a6 6 0 0 0-6 6v4l-2 4h16l-2-4V9a6 6 0 0 0-6-6z"/><path d="M10 21h4"/>',
    "raiox": '<circle cx="11" cy="11" r="6"/><path d="M20 20l-4.5-4.5"/>',
    "laboratorio": '<path d="M9 3h6M10 3v6l-5 9a2 2 0 0 0 1.7 3h10.6A2 2 0 0 0 19 18l-5-9V3"/><path d="M7 15h10"/>',
    "posts": '<rect x="3" y="4" width="18" height="16" rx="3"/><path d="M3 15l5-5 4 4 3-3 6 6"/>',
    "agenda": '<rect x="3" y="5" width="18" height="16" rx="3"/><path d="M8 3v4M16 3v4M3 10h18"/>',
    "guarda": '<path d="M12 3l7 3v6c0 4.5-3 7.6-7 9-4-1.4-7-4.5-7-9V6z"/><path d="M9 12l2 2 4-4"/>',
    "tese": '<path d="M6 3h9l4 4v14H6z"/><path d="M14 3v5h5M9 12h6M9 16h4"/>',
    "arco": '<path d="M4 20V8a8 8 0 0 1 16 0v12"/><path d="M4 14h16"/>',
    "videos": '<rect x="3" y="6" width="13" height="12" rx="3"/><path d="M16 11l5-3v8l-5-3z"/>',
    "presenca": '<circle cx="12" cy="12" r="9"/><path d="M12 7v5l3 2"/>',
    "emergencia": '<path d="M12 3l9 16H3z"/><path d="M12 9v5M12 16.5v.5"/>',
    "eugenia": '<path d="M4 5h7v14H4z"/><path d="M13 5h7v14h-7z"/><path d="M7 9h1M7 13h1M16 9h1M16 13h1"/>',
    "mais": '<circle cx="6" cy="12" r="1.6"/><circle cx="12" cy="12" r="1.6"/><circle cx="18" cy="12" r="1.6"/>',
}


def _icone(aba: str) -> str:
    traco = ICONES.get(aba, ICONES["resumo"])
    return (
        '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" '
        'stroke-linecap="round" stroke-linejoin="round">' + traco + "</svg>"
    )


def _deck() -> str:
    """Os cartões da tela inicial, já no servidor: funciona sem JavaScript."""
    cartoes = []
    for numero, (aba, titulo, dica, tom, alerta) in enumerate(MODULOS, start=1):
        cartoes.append(
            f'<a class="modulo{" alerta" if alerta else ""}" data-aba="{aba}" href="#{aba}"'
            f' style="--tom:{TONS[tom]}" title="{titulo}: {dica}">'
            f'<span class="fita"><span class="num">{numero:02d}</span><span class="led"></span></span>'
            f'<span class="ico">{_icone(aba)}<b>{titulo}</b></span>'
            f'<span class="txt">{dica}</span><span class="ghost" aria-hidden="true">{numero:02d}</span></a>'
        )
    return '<div class="deck" id="deck">' + "".join(cartoes) + "</div>"


def _modulos_json() -> str:
    return json.dumps(
        [[aba, titulo, dica, tom, alerta] for aba, titulo, dica, tom, alerta in MODULOS],
        ensure_ascii=False,
    )


def _chaves() -> tuple[str, dict] | None:
    url = os.environ.get("SUPABASE_URL")
    key = os.environ.get("SUPABASE_KEY")
    if not (url and key):
        return None
    return url.rstrip("/"), {"apikey": key, "Authorization": f"Bearer {key}"}


async def _linhas(tabela: str, params: dict) -> list[dict] | None:
    chaves = _chaves()
    if chaves is None:
        return []
    url, headers = chaves
    try:
        async with httpx.AsyncClient(timeout=8) as http:
            resposta = await http.get(f"{url}/rest/v1/{tabela}", params=params, headers=headers)
        return resposta.json() if resposta.status_code < 400 else None
    except Exception as exc:
        print(f"[painel] {tabela} indisponivel: {exc}", flush=True)
        return None


async def _contar(tabela: str) -> int | None:
    chaves = _chaves()
    if chaves is None:
        return None
    url, headers = chaves
    try:
        async with httpx.AsyncClient(timeout=8) as http:
            resposta = await http.get(
                f"{url}/rest/v1/{tabela}",
                params={"select": "id", "limit": "1"},
                headers={**headers, "Prefer": "count=exact", "Range-Unit": "items", "Range": "0-0"},
            )
    except Exception:
        return None
    if resposta.status_code >= 400:
        return None
    faixa = resposta.headers.get("content-range", "")
    return int(faixa.split("/")[-1]) if "/" in faixa else None


# Fundo vivo: a mesma cara do comercial, atrás do painel.
FUNDO_VIVO = """<style>
#chuva,#rosto{position:fixed;inset:0;width:100%;height:100%;pointer-events:none;z-index:0}
#chuva{opacity:.55}
#rosto{opacity:.8}
@media(prefers-reduced-motion:reduce){#chuva{opacity:.3}}
</style>
<canvas id="chuva" aria-hidden="true"></canvas>
<canvas id="rosto" aria-hidden="true"></canvas>
<script>
(function(){
  var chuva=document.getElementById('chuva'), rostoC=document.getElementById('rosto');
  if(!chuva||!rostoC) return;
  var c1=chuva.getContext('2d'), c2=rostoC.getContext('2d');
  var GLIFOS="01<>[]{}/\\|=+*#$%&@ABCDEFXYZ";
  var W=0,H=0,cols=[],passo=0,t=0,ultimo=0;
  var parado=window.matchMedia&&window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  function medir(){
    var dpr=Math.min(2,window.devicePixelRatio||1);
    W=window.innerWidth; H=window.innerHeight;
    [chuva,rostoC].forEach(function(c){c.width=W*dpr;c.height=H*dpr;});
    c1.setTransform(dpr,0,0,dpr,0,0); c2.setTransform(dpr,0,0,dpr,0,0);
    var n=Math.min(60,Math.max(12,Math.floor(W/22))); passo=W/n; cols=[];
    for(var i=0;i<n;i++) cols.push({x:i*passo+Math.random()*4,y:Math.random()*-H,v:60+Math.random()*140,g:glifos(18)});
    c1.clearRect(0,0,W,H); desenharRosto(0.12);
  }
  function glifos(n){var a=[],i;for(i=0;i<n;i++)a.push(GLIFOS[Math.floor(Math.random()*GLIFOS.length)]);return a;}
  function desenharRosto(a){
    var cx=W/2, cy=H*0.72, r=Math.min(220,Math.min(W,H)*0.22);
    c2.clearRect(0,0,W,H); c2.save();
    c2.globalAlpha=a; c2.fillStyle='#40beff'; c2.strokeStyle='#40beff';
    c2.shadowColor='#40beff'; c2.shadowBlur=28;
    var ow=r*0.66, oh=r*0.17;
    [-1,1].forEach(function(l){
      var x=cx+l*r*0.46;
      c2.beginPath(); c2.moveTo(x-ow/2,cy); c2.lineTo(x,cy-oh/2); c2.lineTo(x+ow/2,cy); c2.lineTo(x,cy+oh/2);
      c2.closePath(); c2.fill();
    });
    c2.lineWidth=Math.max(3,r*0.055); c2.beginPath();
    c2.arc(cx,cy+r*0.16,r*0.60,Math.PI*0.18,Math.PI*0.82); c2.stroke();
    c2.restore();
  }
  function quadro(ts){
    if(ts-ultimo<33){requestAnimationFrame(quadro);return;}
    var dt=Math.min(0.06,(ts-ultimo)/1000)||0.033; ultimo=ts;
    c1.fillStyle='rgba(4,7,6,0.28)'; c1.fillRect(0,0,W,H);
    c1.font='16px ui-monospace,Menlo,Consolas,monospace';
    for(var i=0;i<cols.length;i++){
      var c=cols[i]; c.y+=c.v*dt;
      if(c.y-c.g.length*17>H){c.y=Math.random()*-200;c.v=60+Math.random()*140;c.g=glifos(18);}
      for(var k=0;k<c.g.length;k++){
        var y=c.y-k*17; if(y<-20||y>H) continue;
        var q=k/c.g.length;
        c1.fillStyle = k===0 ? 'rgba(238,246,242,0.75)' : 'rgba(61,220,132,'+((1-q)*(1-q)*0.5).toFixed(3)+')';
        c1.fillText(c.g[k],c.x,y);
      }
      if(Math.random()<0.02) c.g[Math.floor(Math.random()*c.g.length)]=GLIFOS[Math.floor(Math.random()*GLIFOS.length)];
    }
    t+=dt; desenharRosto(0.10+0.03*Math.sin(t*1.6));
    requestAnimationFrame(quadro);
  }
  window.addEventListener('resize',medir);
  medir();
  if(!parado) requestAnimationFrame(quadro);
})();
</script>"""


def vitrine_do_painel() -> dict:
    """O que o painel mostra na aba de vídeos: espaço, fila numerada e por série."""
    import inventario
    import lotes
    import nuvem
    import posts
    import series

    espaco = nuvem.resumo()
    itens = inventario.listar()
    resumo = inventario.resumo()
    livres = float(espaco.get("livre_mb") or 0)
    cabem = int(livres // 6) if livres > 0 else 0

    publicados = posts.publicados()
    na_fila = posts.fila()
    meta = int(os.environ.get("EPISODIOS_POR_SERIE") or getattr(series, "EPISODIOS", 10) or 10)
    esteira = {c["serie"]: c for c in lotes.resumo()["por_serie"]}
    por_serie = []
    for posicao, nome in enumerate(series.ORDEM, 1):
        prontos = len([p for p in publicados if str(p.get("serie") or "") == nome])
        esperando = len([p for p in na_fila if str(p.get("serie") or "") == nome])
        por_serie.append(
            {
                "numero": posicao,
                "rotulo": f"série {posicao}",
                "serie": nome,
                "publicados": prontos,
                "na_fila": esperando,
                "total": prontos + esperando,
                "meta": meta,
                "reserva": (esteira.get(nome) or {}).get("reserva", 0),
                "reserva_episodios": (esteira.get(nome) or {}).get("reserva_episodios", 0),
                "montando": (esteira.get(nome) or {}).get("montando", 0),
                "restam": max(0, meta - prontos - esperando),
                "acabando": max(0, meta - prontos - esperando) <= 2,
                "so_um": (prontos + esperando) == 1,
            }
        )

    fila = [
        {"numero": i.get("numero"), "situacao": i.get("situacao"), "nome": i.get("nome")}
        for i in sorted(itens, key=lambda x: str(x.get("numero")), reverse=True)
    ][:40]

    return {
        "espaco": espaco,
        "resumo": resumo,
        "cabem": cabem,
        "fila": fila,
        "series": por_serie,
        "roteiros": _roteiros_por_serie(),
        "tem_link": bool(os.environ.get("VITRINE_LINK")),
        "motor": bool((os.environ.get("CORTES_URL") or "").strip()),
    }


def _roteiros_por_serie() -> list[dict]:
    """Quanto cada série ainda tem de roteiro pronto — o painel desenha em pizza."""
    try:
        import roteiros as roteiros_module

        resumo = roteiros_module.resumo()
    except Exception as exc:
        print(f"[painel] sem roteiros: {exc}", flush=True)
        return []
    linhas = []
    for serie, conta in sorted(resumo.items()):
        total = conta.get("total") or 0
        restam = conta.get("restam") or 0
        linhas.append({
            "serie": serie,
            "total": total,
            "restam": restam,
            "cheio": round(100 * restam / total) if total else 0,
        })
    return linhas


def pausado() -> bool:
    try:
        return bool(json.loads(ESTADO.read_text(encoding="utf-8")).get("pausado"))
    except (OSError, json.JSONDecodeError):
        return False


def alternar_pausa() -> bool:
    novo = not pausado()
    try:
        ESTADO.write_text(json.dumps({"pausado": novo}), encoding="utf-8")
    except OSError as exc:
        print(f"[painel] não consegui gravar o estado: {exc}", flush=True)
    return novo


async def conversas(limite: int = 400) -> list[dict]:
    linhas = await _linhas(
        "mensagens",
        {"select": "quando,plataforma,pessoa,direcao,texto", "order": "quando.desc", "limit": str(limite)},
    ) or []
    grupos: dict[str, dict] = {}
    for linha in linhas:
        chave = linha.get("pessoa") or "?"
        grupo = grupos.setdefault(
            chave,
            {
                "pessoa": chave,
                "plataforma": linha.get("plataforma") or "",
                "quando": linha.get("quando") or "",
                "previa": "",
                "direcao": linha.get("direcao") or "",
                "total": 0,
            },
        )
        grupo["total"] += 1
        if not grupo["previa"]:
            grupo["previa"] = (linha.get("texto") or "").strip()[:160]
    posicoes = {item["pessoa"]: item["posicao"] for item in await fila_de_gente()}
    for grupo in grupos.values():
        grupo["fila"] = posicoes.get(grupo["pessoa"])
    return sorted(grupos.values(), key=lambda grupo: grupo["quando"], reverse=True)


async def fila_de_gente() -> list[dict]:
    """Quem pediu para falar com o Dr. John e ainda não foi atendido, por ordem de chegada."""
    linhas = await _linhas(
        "leads",
        {
            "select": "contato,plataforma,motivo,texto,quando",
            "motivo": "in.(quer_falar,atendido)",
            "order": "quando.asc",
            "limit": "500",
        },
    ) or []
    pendentes: dict[str, dict] = {}
    for linha in linhas:
        contato = (linha.get("contato") or "").strip()
        if not contato:
            continue
        if linha.get("motivo") == "atendido":
            pendentes.pop(contato, None)
            continue
        pendentes[contato] = {
            "pessoa": codigo(contato),
            "contato": contato,
            "plataforma": linha.get("plataforma") or "",
            "texto": (linha.get("texto") or "")[:160],
            "quando": linha.get("quando") or "",
        }
    fila = sorted(pendentes.values(), key=lambda item: item["quando"])
    for posicao, item in enumerate(fila, start=1):
        item["posicao"] = posicao
    return fila


async def posicao_na_fila(pessoa: str) -> dict | None:
    for item in await fila_de_gente():
        if item["pessoa"] == pessoa:
            return item
    return None


async def conversa(pessoa: str, limite: int = 300) -> list[dict]:
    if not pessoa:
        return []
    linhas = await _linhas(
        "mensagens",
        {"select": "quando,direcao,texto,contato,plataforma", "pessoa": f"eq.{pessoa}", "order": "quando.asc", "limit": str(limite)},
    )
    return linhas or []


async def contato_de(pessoa: str) -> dict | None:
    linhas = await _linhas(
        "mensagens",
        {"select": "contato,plataforma", "pessoa": f"eq.{pessoa}", "order": "quando.desc", "limit": "1"},
    ) or []
    if not linhas or not linhas[0].get("contato"):
        return None
    return linhas[0]


async def raio_x() -> list[dict]:
    linhas = await _linhas("pesquisa", {"select": "quando,pessoa,pergunta,resposta,risco", "order": "quando.asc"})
    return pesquisa.ler() if linhas is None else linhas


async def laboratorio() -> dict[str, int | None]:
    return {tabela: await _contar(tabela) for tabela in TABELAS_LAB}


async def resumo() -> dict:
    lista = await conversas()
    mensagens = await _contar("mensagens")
    leads = await _contar("leads")
    compras = await _contar("compras")
    linhas_compras = await _linhas("compras", {"select": "valor", "limit": "1000"}) or []
    receita = 0.0
    for linha in linhas_compras:
        try:
            receita += float(linha.get("valor") or 0)
        except (TypeError, ValueError):
            continue
    inscritos = len(await _linhas("leads", {"select": "contato", "motivo": "eq.inscricao", "limit": "1000"}) or [])
    respostas = await raio_x()
    return {
        "bot": "pausado" if pausado() else "ativo",
        "pagamento": pagamento.configurado(),
        "banco": _chaves() is not None,
        "tabelas_ok": leads is not None and compras is not None,
        "mensagens": mensagens,
        "pessoas": len(lista),
        "ultima": lista[0]["quando"] if lista else "",
        "leads": leads,
        "inscritos": inscritos,
        "compras": compras,
        "receita": round(receita, 2),
        "conversao": round(100 * compras / leads) if leads and compras else 0,
        "raio_x": len(respostas),
        "em_risco": sum(1 for linha in respostas if linha.get("risco")),
        "termometro": pesquisa.termometro(respostas)["estado"],
        "ultimas": lista[:5],
        "laboratorio": await laboratorio(),
        "alerta": alerta.configurado(),
        "fila": await fila_de_gente(),
        "manual_no_supabase": bool((os.environ.get("SUPABASE_URL") or "").strip()),
    }


async def raio_x_resumido() -> dict:
    registros = await raio_x()
    return {
        "total": len(registros),
        "em_risco": sum(1 for linha in registros if linha.get("risco")),
        "termometro": pesquisa.termometro(registros)["estado"],
        "perguntas": pesquisa.resumo(registros),
    }



def _esc(texto: object) -> str:
    import html

    return html.escape(str(texto or ""), quote=True)


def _quando_curto(texto: object) -> str:
    limpo = str(texto or "")
    if len(limpo) < 16:
        return "a definir"
    return f"{limpo[8:10]}/{limpo[5:7]} {limpo[11:16]}"


def _mb(bytes_: int) -> str:
    return f"{bytes_ / 1024 / 1024:.1f} MB" if bytes_ else "—"


def _combustivel(combustivel: dict) -> str:
    """Quanto conteúdo existe e por quanto tempo ele cobre a grade."""
    posts = int(combustivel.get("posts") or 0)
    slots = max(1, int(combustivel.get("slots") or 5))
    horas = posts * float(combustivel.get("segundos") or 30) / 3600
    dias = posts / slots
    series = combustivel.get("series") or []
    fichas = "".join(
        f'<span class="serie-chip"><b>{_esc(nome)}</b> {int(dados.get("prontos") or 0)}/{int(dados.get("total") or 10)}</span>'
        for nome, dados in series
    )
    return f'''<section class="combustivel">
  <div class="tanque">
    <span class="rotulo">combustível</span>
    <strong>{posts}</strong>
    <small>peça(s) na fila</small>
  </div>
  <div class="tanque"><span class="rotulo">no ar por</span><strong>{horas:.1f}h</strong><small>{posts} × {int(combustivel.get("segundos") or 30)}s</small></div>
  <div class="tanque"><span class="rotulo">cobre</span><strong>{dias:.1f}</strong><small>dia(s) de grade</small></div>
  <div class="tanque"><span class="rotulo">cofre</span><strong>{float(combustivel.get("uso_mb") or 0):.0f} MB</strong><small>de 1024 MB</small></div>
  <div class="series">{fichas or '<span class="serie-chip">nenhuma série com episódio pronto</span>'}</div>
</section>'''


def fila_do_dono(itens: list[dict], uso_mb: float = 0.0, combustivel: dict | None = None) -> str:
    """A fila do dono: o que ele mandou, o que furou a fila e o que já está cortado."""
    def selo(item: dict) -> tuple[str, str]:
        situacao = item.get("situacao") or "na fila"
        if situacao == "cortado":
            return "cortado", "ok"
        if situacao == "erro":
            return "erro", "ruim"
        if situacao == "publicado":
            return "publicado", "ok"
        return "na fila", "espera"

    cartoes = []
    for item in itens:
        texto_selo, classe = selo(item)
        urgente = item.get("quando") == "agora"
        cortes = item.get("cortes") or []
        barra = min(100, round(100 * len(cortes) / 10)) if cortes else 0
        publicar = (
            f'''<form method="post" action="/painel/fila/publicar">
      <input type="hidden" name="id" value="{_esc(item.get("id") or "")}">
      <button type="submit">Publicar na grade</button>
    </form>'''
            if item.get("situacao") == "cortado" and cortes
            else ""
        )
        cartoes.append(
            f'''<article class="ficha {'urgente' if urgente else ''}">
  <header>
    <span class="serie">{_esc(item.get("serie") or "?")}</span>
    <span class="selo {classe}">{texto_selo}</span>
  </header>
  {"<p class='fura'>Furou a fila — publica primeiro</p>" if urgente else ""}
  <dl>
    <div><dt>roteiro</dt><dd>{_esc(item.get("roteiro") or "pronto")}</dd></div>
    <div><dt>tamanho</dt><dd>{_mb(int(item.get("tamanho") or 0))}</dd></div>
    <div><dt>chegou</dt><dd>{_esc((item.get("criado_em") or "")[11:16] or "—")}</dd></div>
    <div><dt>vai ao ar</dt><dd>{_quando_curto(item.get("publica_em"))}</dd></div>
    <div><dt>cortes</dt><dd>{len(cortes)} de 10</dd></div>
  </dl>
  <div class="barra"><i style="width:{barra}%"></i></div>
  {f'<p class="falha">{_esc(item.get("erro") or "")}</p>' if item.get("erro") else ""}
  <footer>
    <form method="post" action="/painel/fila/cortar">
      <input type="hidden" name="id" value="{_esc(item.get("id") or "")}">
      <button type="submit">Cortar agora</button>
    </form>
    {publicar}
    <form method="post" action="/painel/fila/apagar">
      <input type="hidden" name="id" value="{_esc(item.get("id") or "")}">
      <button type="submit" class="leve">Apagar bruto</button>
    </form>
  </footer>
</article>'''
        )

    corpo = "".join(cartoes) or (
        '<div class="vazio"><b>Nada na fila.</b>'
        "<p>Manda um vídeo no Telegram: oi, 1, 2, o vídeo, 2, e a série. Ele cai aqui.</p></div>"
    )
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1">
<title>Fila do dono · Pracinha</title>
<style>
:root{{--bg:#0a0d0b;--surface:#111613;--surface2:#171e1a;--line:#243029;--text:#eaf3ec;
--muted:#8fa096;--accent:#35d07f;--warn:#ffd166;--danger:#ff6b6b;--mono:ui-monospace,SFMono-Regular,Menlo,monospace}}
*{{box-sizing:border-box}}
body{{margin:0;background:radial-gradient(1200px 600px at 20% -10%,#12251a 0%,var(--bg) 55%);
color:var(--text);font:15px/1.5 system-ui,-apple-system,"Segoe UI",sans-serif;padding:28px 18px 60px}}
.cabeca{{max-width:1080px;margin:0 auto 22px;display:flex;align-items:baseline;gap:14px;flex-wrap:wrap}}
.cabeca h1{{font-size:26px;margin:0;letter-spacing:-.02em}}
.cabeca .sub{{color:var(--muted);font:12px/1 var(--mono);text-transform:uppercase;letter-spacing:.08em}}
.cabeca a{{margin-left:auto;color:var(--accent);text-decoration:none;font-size:13px}}
.grade{{max-width:1080px;margin:0 auto;display:grid;gap:14px;grid-template-columns:repeat(auto-fill,minmax(280px,1fr))}}
.ficha{{background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:16px;position:relative}}
.ficha.fura{{border-color:rgba(53,208,127,.45);background:linear-gradient(160deg,rgba(53,208,127,.12),rgba(53,208,127,.02))}}
.ficha header{{display:flex;align-items:center;justify-content:space-between;gap:10px}}
.serie{{font:700 17px/1 var(--mono);text-transform:uppercase;letter-spacing:.04em}}
.selo{{font:700 10px/1 var(--mono);text-transform:uppercase;letter-spacing:.08em;padding:5px 8px;border-radius:999px;
border:1px solid var(--line);color:var(--muted)}}
.selo.ok{{color:#062d18;background:var(--accent);border-color:var(--accent)}}
.selo.espera{{color:var(--warn);border-color:rgba(255,209,102,.4)}}
.selo.ruim{{color:#2a0509;background:var(--danger);border-color:var(--danger)}}
.fura-txt,.fura{{color:var(--accent);font:700 11px/1 var(--mono);text-transform:uppercase;letter-spacing:.08em;margin:10px 0 0}}
dl{{display:grid;grid-template-columns:1fr 1fr;gap:8px 12px;margin:14px 0 0}}
dt{{font:11px/1 var(--mono);text-transform:uppercase;letter-spacing:.06em;color:var(--muted)}}
dd{{margin:4px 0 0;font:600 14px/1 var(--mono)}}
.barra{{height:6px;border-radius:999px;background:var(--surface2);overflow:hidden;margin-top:14px}}
.barra i{{display:block;height:100%;background:var(--accent);border-radius:999px;transition:width .3s}}
.falha{{color:var(--danger);font-size:12px;margin:10px 0 0}}
footer{{display:flex;gap:8px;margin-top:16px}}
form{{margin:0}}
button{{font:600 13px/1 inherit;padding:10px 12px;border-radius:10px;border:1px solid var(--accent);
background:var(--accent);color:#062d18;cursor:pointer}}
button.leve{{background:transparent;color:var(--muted);border-color:var(--line)}}
button:hover{{filter:brightness(1.08)}}
.vazio{{grid-column:1/-1;background:var(--surface);border:1px dashed var(--line);border-radius:16px;padding:26px;text-align:center;color:var(--muted)}}
.vazio b{{color:var(--text);display:block;margin-bottom:6px}}
.uso{{max-width:1080px;margin:0 auto 14px;color:var(--muted);font:12px/1 var(--mono)}}
.combustivel{{max-width:1080px;margin:0 auto 18px;display:grid;gap:10px;grid-template-columns:repeat(auto-fit,minmax(130px,1fr));
background:var(--surface);border:1px solid var(--line);border-radius:16px;padding:14px}}
.tanque{{display:flex;flex-direction:column;gap:3px}}
.tanque .rotulo{{font:10px/1 var(--mono);text-transform:uppercase;letter-spacing:.08em;color:var(--muted)}}
.tanque strong{{font:700 22px/1.1 var(--mono);letter-spacing:-.02em}}
.tanque small{{color:var(--muted);font-size:11px}}
.series{{grid-column:1/-1;display:flex;gap:8px;flex-wrap:wrap;border-top:1px solid var(--line);padding-top:10px}}
.serie-chip{{font:600 11px/1 var(--mono);padding:6px 9px;border-radius:999px;background:var(--surface2);
border:1px solid var(--line);color:var(--muted)}}
.serie-chip b{{color:var(--text)}}
</style></head>
<body>
<div class="cabeca">
  <h1>Fila do dono</h1>
  <span class="sub">{len(itens)} vídeo(s) · cofre {uso_mb:.1f} MB</span>
  <a href="/painel">voltar ao painel</a>
</div>
{_combustivel(combustivel or {})}
<div class="uso">Ordem de saída: "agora" primeiro, depois os seus por chegada. O bruto é apagado depois do corte.</div>
<div class="grade">{corpo}</div>
</body></html>"""


def pagina() -> str:
    return (
        PAGINA.replace("__DECK__", _deck())
        .replace("__MODULOS__", _modulos_json())
        .replace("__FUNDO__", "")
    )


def pagina_entrar(erro: bool = False) -> str:
    aviso = '<p class="erro">Senha errada. Tenta de novo.</p>' if erro else ""
    return """<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta name="theme-color" content="#080c0d">
<title>Entrar · Painel do Pracinha</title>
<style>
:root{color-scheme:dark;--bg:#080c0d;--surface:#0f1517;--line:#1e282a;--text:#e9f1ee;--muted:#8ba19b;
--accent:#35d07f;--danger:#f0616d}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--text);font:15px/1.5 ui-sans-serif,system-ui,-apple-system,sans-serif}
.entrar{max-width:360px;margin:12vh auto;padding:0 18px}
.cartao{background:var(--surface);border:1px solid var(--line);border-radius:14px;padding:22px}
h1{font-size:18px;margin:0 0 4px}
p{color:var(--muted);font-size:13px;margin:0 0 18px}
label{display:block;font-size:11px;text-transform:uppercase;letter-spacing:.06em;color:var(--muted);margin-bottom:6px}
input{width:100%;background:var(--bg);border:1px solid var(--line);border-radius:10px;color:var(--text);
font:15px/1 ui-sans-serif;padding:12px}
input:focus{outline:none;border-color:var(--accent)}
button{width:100%;margin-top:14px;background:var(--accent);border:none;color:#04120a;font:700 14px/1 ui-sans-serif;
padding:13px;border-radius:10px;cursor:pointer}
.erro{color:var(--danger);font-size:12px;margin:10px 0 0}
@media (max-width:760px){
  nav#abas button:not([data-aba="simples"]){display:none}
  .so-pc{display:none}
}
.botao-grande{width:100%;padding:26px 18px;border-radius:20px;border:1px solid #f0616d;background:#1a0d10;
  color:#ff6b77;font:700 20px/1.2 ui-sans-serif,system-ui;letter-spacing:-.01em}
.botao-grande.calmo{border-color:#2f6b4d;background:#0c1613;color:#35d07f}
.botao-grande small{display:block;font:400 12px/1.4 ui-sans-serif;color:#8ba19b;margin-top:8px}
</style></head>
<body><div class="entrar"><form class="cartao" method="post" action="/entrar">
<h1>Painel do Pracinha</h1>
<p>Entre com a senha do painel.</p>
<label for="senha">senha</label>
<input id="senha" name="senha" type="password" autocomplete="current-password" autofocus>
<button type="submit">entrar</button>__AVISO__
</form></div>__FUNDO__</body></html>""".replace("__AVISO__", aviso).replace("__FUNDO__", FUNDO_VIVO)


PAGINA = """<!doctype html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<meta name="theme-color" content="#040706">
<title>Painel do Pracinha</title>
<link rel="manifest" href="/manifest.webmanifest">
<meta name="apple-mobile-web-app-capable" content="yes">
<meta name="apple-mobile-web-app-status-bar-style" content="black-translucent">
<meta name="apple-mobile-web-app-title" content="Pracinha">
<style>
:root{
  color-scheme:dark;
  --bg:#03070a; --surface:#08111a; --surface-2:#0b1720; --line:#123039;
  --text:#dcf5ec; --muted:#6f9a95; --accent:#2bff9e; --accent-2:#22d3ee;
  --warn:#ffcc66; --danger:#ff4d6d; --magenta:#ff2d95; --radius:12px;
  --mono:ui-monospace,SFMono-Regular,Menlo,Consolas,monospace;
}
*{box-sizing:border-box;-webkit-tap-highlight-color:transparent}
html,body{height:100%}
body{
  margin:0;overflow:hidden;color:var(--text);
  font:15px/1.5 ui-sans-serif,system-ui,-apple-system,"Segoe UI",sans-serif;
  background:
    radial-gradient(900px 480px at 50% -12%,rgba(34,211,238,.13),transparent 62%),
    radial-gradient(700px 460px at 108% 108%,rgba(43,255,158,.10),transparent 60%),
    var(--bg);
  display:grid;grid-template-rows:auto minmax(0,1fr);
}
body::before{
  content:"";position:fixed;inset:0;z-index:0;pointer-events:none;
  background-image:
    linear-gradient(rgba(43,255,158,.055) 1px,transparent 1px),
    linear-gradient(90deg,rgba(43,255,158,.055) 1px,transparent 1px);
  background-size:42px 42px;
  -webkit-mask-image:radial-gradient(circle at 50% 0%,#000,transparent 88%);
  mask-image:radial-gradient(circle at 50% 0%,#000,transparent 88%);
}
body::after{
  content:"";position:fixed;inset:0;z-index:80;pointer-events:none;
  background:repeating-linear-gradient(0deg,rgba(0,0,0,.22) 0 1px,transparent 1px 3px);
  opacity:.28;
}
header,main{position:relative;z-index:1}
a{color:var(--accent-2);text-decoration:none}
header{padding:10px 12px 8px;border-bottom:1px solid rgba(43,255,158,.14);
  background:linear-gradient(180deg,rgba(3,7,10,.96),rgba(3,7,10,.72));backdrop-filter:blur(8px)}
.linha-topo{display:flex;align-items:center;gap:10px;min-width:0}
.marca{width:38px;height:38px;flex:0 0 auto;display:grid;place-items:center;
  filter:drop-shadow(0 0 10px rgba(43,255,158,.35))}
.marca svg{width:100%;height:100%}
.ident{min-width:0;flex:1}
h1{margin:0;font:700 15px/1 var(--mono);letter-spacing:.22em;text-transform:uppercase;
  color:var(--accent);text-shadow:0 0 14px rgba(43,255,158,.45);white-space:nowrap}
h1 .cursor{animation:pisca 1.1s steps(1) infinite;color:var(--accent-2)}
.sub{margin:4px 0 0;font:500 10.5px/1.2 var(--mono);letter-spacing:.06em;color:var(--muted);
  white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
#pausar{flex:0 0 auto;background:transparent;border:1px solid rgba(255,204,102,.45);color:var(--warn);
  font:600 10px/1 var(--mono);letter-spacing:.1em;text-transform:uppercase;padding:8px 9px;border-radius:8px;cursor:pointer}
#pausar:hover{background:rgba(255,204,102,.1)}
.sair{flex:0 0 auto;width:34px;height:34px;display:grid;place-items:center;border:1px solid var(--line);
  border-radius:8px;color:var(--muted);font-size:14px}
.sair:hover{color:var(--danger);border-color:rgba(255,77,109,.5)}
.chips{display:flex;gap:5px;flex-wrap:nowrap;overflow:hidden;margin:8px 0 0}
.chip{display:inline-flex;align-items:center;gap:5px;white-space:nowrap;
  font:600 9.5px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;
  padding:5px 7px;border-radius:6px;border:1px solid var(--line);color:var(--muted);background:rgba(8,17,26,.8)}
.chip b{color:var(--text);font-weight:700}
.chip .ponto{width:5px;height:5px;border-radius:50%;background:var(--muted)}
.chip.on .ponto{background:var(--accent);box-shadow:0 0 8px var(--accent);animation:pulso 2.4s ease-in-out infinite}
.chip.off .ponto{background:var(--danger);box-shadow:0 0 8px var(--danger)}
.chip.on b{color:var(--accent)}

main#inicio{display:block;min-height:0;overflow:hidden;padding:8px 10px 10px}
.deck{height:100%;max-width:1220px;margin:0 auto;display:grid;gap:8px;
  grid-auto-rows:minmax(0,1fr);align-content:stretch;
  grid-template-columns:repeat(auto-fit,minmax(232px,1fr))}
.modulo{
  position:relative;display:flex;flex-direction:column;justify-content:space-between;gap:4px;
  min-height:0;padding:9px 10px;border-radius:11px;cursor:pointer;text-align:left;overflow:hidden;
  border:1px solid var(--line);color:var(--text);
  background:linear-gradient(160deg,rgba(11,23,32,.92),rgba(6,13,20,.92));
  font:inherit;transition:border-color .16s,box-shadow .16s,transform .12s;
}
.modulo::after{content:"";position:absolute;left:0;top:0;bottom:0;width:2px;background:var(--tom,var(--accent));opacity:.55}
.modulo:hover,.modulo:focus-visible{border-color:rgba(43,255,158,.5);
  box-shadow:0 0 0 1px rgba(43,255,158,.25),0 10px 30px -18px rgba(43,255,158,.7);outline:none}
.modulo:active{transform:scale(.985)}
.modulo .ico{display:flex;align-items:center;gap:7px;padding-right:30px;color:var(--tom,var(--accent))}
.modulo .ico svg{width:17px;height:17px;flex:0 0 auto}
.modulo .ico b{font:700 11.5px/1.15 var(--mono);letter-spacing:.1em;text-transform:uppercase;color:var(--text)}
.modulo .txt{font:500 9.5px/1.25 var(--mono);letter-spacing:.04em;color:var(--muted);
  overflow:hidden;display:-webkit-box;-webkit-line-clamp:2;-webkit-box-orient:vertical}
.modulo .ghost{position:absolute;right:6px;bottom:-6px;font:700 46px/1 var(--mono);
  color:var(--tom,var(--accent));opacity:.07;pointer-events:none;letter-spacing:-.04em}
.modulo .fita{position:absolute;top:7px;right:8px;display:flex;align-items:center;gap:5px}
.modulo .num{font:700 10px/1 var(--mono);color:var(--tom,var(--accent));opacity:.9}
.modulo .led{width:6px;height:6px;border-radius:50%;background:var(--tom,var(--accent));
  box-shadow:0 0 9px var(--tom,var(--accent))}
.modulo.alerta{border-color:rgba(255,204,102,.42)}
.modulo.alerta .ico{color:var(--warn)}
.modulo.alerta::after{background:var(--warn)}
.modulo.alerta .led{background:var(--warn);box-shadow:0 0 10px var(--warn);animation:pulso 1.6s ease-in-out infinite}

#tela{position:fixed;inset:0;z-index:60;display:flex;flex-direction:column;
  background:linear-gradient(180deg,rgba(4,9,12,.985),rgba(3,7,10,.995));
  transform:translateY(100%);visibility:hidden;transition:transform .3s cubic-bezier(.22,.85,.24,1)}
body.tela-aberta #tela{transform:none;visibility:visible}
.tela-topo{display:flex;align-items:center;gap:10px;padding:10px 12px;
  border-bottom:1px solid rgba(34,211,238,.2);background:rgba(6,13,20,.9);backdrop-filter:blur(8px)}
.tela-topo h2{margin:0;flex:1;font:700 12px/1 var(--mono);letter-spacing:.16em;text-transform:uppercase;
  color:var(--accent-2);white-space:nowrap;overflow:hidden;text-overflow:ellipsis}
.tela-topo button{width:36px;height:36px;flex:0 0 auto;display:grid;place-items:center;cursor:pointer;
  background:rgba(43,255,158,.06);border:1px solid rgba(43,255,158,.28);border-radius:9px;
  color:var(--accent);font:700 15px/1 var(--mono)}
.tela-topo button:hover{background:rgba(43,255,158,.16)}
#corpo-tela{flex:1;min-height:0;overflow:auto;overscroll-behavior:contain;padding:14px 14px 46px}
#corpo-tela>*{animation:entra .26s ease both}

h2{display:flex;align-items:center;gap:8px;margin:20px 0 9px;
  font:700 10px/1 var(--mono);letter-spacing:.2em;text-transform:uppercase;color:var(--accent-2)}
h2:first-child{margin-top:2px}
h2::before{content:"";width:3px;height:11px;background:var(--accent-2);box-shadow:0 0 8px var(--accent-2)}
.grade{display:grid;gap:8px;grid-template-columns:repeat(auto-fit,minmax(138px,1fr))}
.cartao,.tanque{position:relative;display:flex;flex-direction:column;gap:3px;padding:11px 12px;
  border:1px solid var(--line);border-radius:var(--radius);background:linear-gradient(165deg,rgba(11,23,32,.92),rgba(6,13,20,.92))}
.cartao::before,.tanque::before{content:"";position:absolute;left:12px;right:12px;top:0;height:1px;
  background:linear-gradient(90deg,transparent,rgba(43,255,158,.5),transparent)}
.rotulo{font:700 9.5px/1 var(--mono);letter-spacing:.16em;text-transform:uppercase;color:var(--muted)}
.cartao strong,.tanque strong{font:700 19px/1.15 var(--mono);color:var(--accent);letter-spacing:-.02em}
.cartao small,.tanque small{font:500 10.5px/1.3 var(--mono);color:var(--muted)}
.lista{display:flex;flex-direction:column;gap:6px}
.item{display:grid;grid-template-columns:auto minmax(0,1fr) auto;gap:10px;align-items:center;
  width:100%;text-align:left;padding:9px 10px;border-radius:10px;cursor:pointer;
  border:1px solid var(--line);background:rgba(8,17,26,.75);color:inherit;font:inherit}
.item:hover{border-color:rgba(34,211,238,.45);background:rgba(11,23,32,.9)}
.item.fila{border-color:rgba(255,204,102,.4)}
.avatar{width:32px;height:32px;display:grid;place-items:center;border-radius:8px;text-transform:uppercase;
  font:700 11px/1 var(--mono);color:var(--accent);background:rgba(43,255,158,.1);border:1px solid rgba(43,255,158,.22)}
.corpo{min-width:0;display:block}
.nome{display:block;font:600 13px/1.25 ui-sans-serif;color:var(--text)}
.previa{display:block;font:500 11.5px/1.35 var(--mono);color:var(--muted);
  overflow:hidden;text-overflow:ellipsis;white-space:nowrap}
.lado{display:flex;flex-direction:column;align-items:flex-end;gap:4px}
.hora{font:600 9.5px/1 var(--mono);color:var(--muted);letter-spacing:.05em}
.selo{font:700 9px/1 var(--mono);letter-spacing:.08em;text-transform:uppercase;padding:4px 6px;
  border-radius:5px;border:1px solid var(--line);color:var(--muted)}
.selo-fila{color:var(--warn);border-color:rgba(255,204,102,.45);background:rgba(255,204,102,.08)}
.marca{font:700 8.5px/1 var(--mono);letter-spacing:.12em;color:var(--magenta);text-transform:uppercase}
.vazio{padding:12px;border:1px dashed rgba(111,154,149,.4);border-radius:10px;
  font:500 11.5px/1.4 var(--mono);color:var(--muted)}
.aviso,.aviso-cartao{padding:10px 12px;border-radius:10px;font:500 12px/1.45 var(--mono);
  color:var(--warn);border:1px solid rgba(255,204,102,.4);background:rgba(255,204,102,.06)}
.uso{font:500 10.5px/1.5 var(--mono);color:var(--muted);margin:8px 0}
.barra{height:6px;border-radius:99px;overflow:hidden;background:rgba(255,255,255,.07)}
.barra i{display:block;height:100%;background:linear-gradient(90deg,var(--accent),var(--accent-2));
  box-shadow:0 0 10px rgba(43,255,158,.5)}
.barra i.risco{background:linear-gradient(90deg,var(--warn),var(--danger))}
.series{display:flex;flex-wrap:wrap;gap:6px}
.serie-chip{font:600 9.5px/1 var(--mono);letter-spacing:.06em;padding:5px 8px;border-radius:99px;
  border:1px solid var(--line);color:var(--muted)}
.serie-chip b{color:var(--accent)}
.serie{font:700 9px/1 var(--mono);letter-spacing:.12em;text-transform:uppercase;color:var(--accent-2)}
.compor{display:grid;gap:8px;padding:11px;border:1px solid var(--line);border-radius:var(--radius);
  background:rgba(8,17,26,.8)}
.compor-linha{display:flex;gap:8px;align-items:center;flex-wrap:wrap;font:500 11.5px/1.4 var(--mono);color:var(--muted)}
.rapidas{display:flex;gap:6px;flex-wrap:wrap}
button,.acao,.cta{font:700 10.5px/1 var(--mono);letter-spacing:.1em;text-transform:uppercase;
  padding:9px 11px;border-radius:8px;cursor:pointer;color:var(--accent);
  background:rgba(43,255,158,.08);border:1px solid rgba(43,255,158,.32)}
button:hover,.acao:hover,.cta:hover{background:rgba(43,255,158,.18);box-shadow:0 0 16px -6px var(--accent)}
.cta{display:inline-flex;align-items:center;gap:6px;margin-top:8px}
.temporada{font-size:9.5px;padding:7px 9px;color:var(--accent-2);border-color:rgba(34,211,238,.35);
  background:rgba(34,211,238,.08)}
.dica{font:500 11px/1.45 var(--mono);color:var(--muted)}
input,textarea,select{width:100%;background:rgba(6,13,20,.92);border:1px solid var(--line);
  border-radius:8px;color:var(--text);padding:10px 11px;font:500 12.5px/1.45 var(--mono)}
input:focus,textarea:focus,select:focus{outline:none;border-color:var(--accent);
  box-shadow:0 0 0 2px rgba(43,255,158,.16)}
input::placeholder,textarea::placeholder{color:rgba(111,154,149,.7)}
textarea{min-height:84px;resize:vertical}
input[type=file]{padding:8px;color:var(--muted);font-size:11px}
input[type=file]::file-selector-button{margin-right:10px;padding:7px 10px;border-radius:6px;cursor:pointer;
  border:1px solid rgba(43,255,158,.32);background:rgba(43,255,158,.1);color:var(--accent);
  font:700 10px/1 var(--mono);letter-spacing:.1em;text-transform:uppercase}
input[type=datetime-local],input[type=date],input[type=time]{color-scheme:dark}
img{max-width:100%;border-radius:8px}
details{border:1px solid var(--line);border-radius:12px;background:var(--panel);
  margin:0 0 10px;overflow:hidden}
summary{cursor:pointer;list-style:none;display:flex;align-items:center;gap:9px;
  padding:12px 14px;font:700 10.5px/1 var(--mono);letter-spacing:.13em;
  text-transform:uppercase;color:var(--accent)}
summary::-webkit-details-marker{display:none}
summary::before{content:"▸";color:var(--muted);font-size:10px;transition:transform .15s}
details[open] summary::before{transform:rotate(90deg)}
details[open] summary{border-bottom:1px solid var(--line)}
details > div,details > p,details > ul,details > table{margin:12px 14px}
.compor{display:flex;flex-direction:column;gap:8px}
.compor-linha{display:flex;align-items:center;gap:8px;flex-wrap:wrap;margin-top:4px}
.compor-linha input,.compor-linha select{width:auto;flex:0 0 auto;min-width:170px}
.compor-linha span{font:500 11px/1.4 var(--mono);color:var(--muted)}
.item img{width:34px;height:34px;object-fit:cover;border-radius:8px}
.esqueleto{height:120px;border-radius:12px;border:1px solid var(--line);
  background:linear-gradient(100deg,rgba(11,23,32,.6) 30%,rgba(34,211,238,.14) 50%,rgba(11,23,32,.6) 70%);
  background-size:220% 100%;animation:varre 1.2s linear infinite}
.instalar{display:flex;gap:10px;padding:12px;border-radius:var(--radius);
  border:1px solid rgba(34,211,238,.3);background:rgba(34,211,238,.06);margin-bottom:12px}
.instalar b{display:block;font:700 12px/1.3 var(--mono);letter-spacing:.04em;margin-bottom:4px}
.instalar span{display:block;font:500 11px/1.45 var(--mono);color:var(--muted)}
.instalar .acoes{display:flex;gap:8px;margin-top:10px;flex-wrap:wrap}
.instalar button.forte{background:var(--accent);color:#04120a;border-color:var(--accent)}
.botao-grande{width:100%;padding:22px 16px;border-radius:14px;font:700 15px/1.25 var(--mono);
  letter-spacing:.08em;text-transform:uppercase;color:var(--danger);
  border:1px solid rgba(255,77,109,.55);background:rgba(255,77,109,.08)}
.botao-grande.calmo{color:var(--accent);border-color:rgba(43,255,158,.5);background:rgba(43,255,158,.08)}
.botao-grande small{display:block;font:500 10px/1.4 var(--mono);letter-spacing:.04em;
  text-transform:none;color:var(--muted);margin-top:8px}
.folha{position:fixed;inset:0;z-index:70;display:grid;align-items:end;justify-items:center;
  background:rgba(2,5,7,.75);backdrop-filter:blur(6px)}
.folha .caixa{width:min(760px,100%);max-height:80vh;overflow:auto;padding:18px 18px 26px;
  border:1px solid rgba(43,255,158,.3);border-radius:16px 16px 0 0;
  background:linear-gradient(180deg,rgba(11,23,32,.98),rgba(6,13,20,.98))}
.folha .fechar{float:right;width:32px;height:32px;padding:0;font-size:15px;color:var(--muted);background:none;border:0}
.item .detalhe{display:none}
.item.aberto .detalhe{display:block}
footer{display:none}
@keyframes pisca{50%{opacity:0}}
@keyframes pulso{50%{opacity:.35}}
@keyframes entra{from{opacity:0;transform:translateY(6px)}to{opacity:1;transform:none}}
@keyframes varre{to{background-position:-120% 0}}
@media (max-width:700px){
  .deck{grid-template-columns:repeat(2,minmax(0,1fr));gap:6px;
    grid-auto-rows:minmax(0,1fr);align-content:stretch}
}
@media (max-height:600px){
  .modulo .txt{display:none}
  .modulo .ico b{font-size:10.5px}
  header{padding:7px 10px 6px}
  .marca{width:30px;height:30px}
}
@media (min-width:760px){
  .deck{gap:10px}
  .modulo{padding:12px 13px}
  #corpo-tela{padding:18px 20px 60px}
}
@media (prefers-reduced-motion:reduce){
  *,*::before,*::after{animation:none!important;transition:none!important}
}
.so-pc{display:inline}
</style>
</head>
<body>
<header>
  <div class="linha-topo">
    <div class="marca" id="cara" title="como o Pracinha está agora"></div>
    <div class="ident">
      <h1>Pracinha<span class="cursor">_</span></h1>
      <p class="sub" id="subtitulo">conectando…</p>
    </div>
    <button id="pausar" type="button">pausar</button>
    <a class="sair" href="/sair" title="sair" aria-label="sair">⏻</a>
  </div>
  <div class="chips" id="chips"></div>
</header>
<main id="inicio">__DECK__</main>
<section id="tela" aria-hidden="true">
  <div class="tela-topo">
    <button id="voltar" type="button" aria-label="voltar">←</button>
    <h2 id="tela-titulo">—</h2>
    <button id="recarregar" type="button" aria-label="recarregar">↻</button>
  </div>
  <div id="corpo-tela"></div>
</section>
<script>
const chave = new URLSearchParams(location.search).get('chave') || '';
if (chave) history.replaceState(null, '', location.pathname + location.hash);

function pedir(caminho, opcoes) {
  const o = Object.assign({}, opcoes || {});
  o.headers = Object.assign({}, o.headers || {});
  if (chave) o.headers['X-Painel-Chave'] = chave;
  return fetch(caminho, o);
}
const tela = document.getElementById('corpo-tela');

const MODULOS = __MODULOS__;

const TITULO = {};
MODULOS.forEach(function (m) { TITULO[m[0]] = m[1]; });
TITULO.conversa = 'Conversa';

let convite = null;
window.addEventListener('beforeinstallprompt', function (e) {
  e.preventDefault();
  convite = e;
  if (document.getElementById('instalar-cartao')) document.getElementById('instalar-cartao').style.display = '';
});
window.addEventListener('appinstalled', function () {
  localStorage.setItem('pracinha-instalado', '1');
  const c = document.getElementById('instalar-cartao');
  if (c) c.remove();
});

function ehIphone() {
  return /iphone|ipad|ipod/i.test(navigator.userAgent) && !window.MSStream;
}
function jaInstalado() {
  return window.matchMedia('(display-mode: standalone)').matches ||
    navigator.standalone === true || localStorage.getItem('pracinha-instalado') === '1';
}
function cartaoDeInstalar() {
  if (jaInstalado()) return '';
  const adiado = Number(localStorage.getItem('pracinha-instalar-depois') || 0);
  if (adiado && Date.now() - adiado < 7 * 24 * 3600 * 1000) return '';
  const iphone = ehIphone();
  const dica = iphone
    ? 'No iPhone: toca em Compartilhar (o quadradinho com a flecha) e escolhe <b>Adicionar à Tela de Início</b>.'
    : 'Se o botão não aparecer, abre o menu do navegador (os três pontinhos) e toca em <b>Instalar aplicativo</b>.';
  return '<div class="instalar" id="instalar-cartao">' +
    '<div class="fala"><b>Mano, deixa eu morar no teu celular?</b>' +
    '<span>Fico aqui com a minha cara de mau, mas juro que sou bonzinho. Abro em tela cheia, sem barra de endereço, ' +
    'e não peço senha de novo.</span>' +
    '<div class="acoes">' +
    (iphone ? '' : '<button class="forte" id="botao-instalar">instalar agora</button>') +
    '<button id="botao-depois">depois</button></div>' +
    (iphone ? '<span style="margin-top:8px">' + dica + '</span>' : '') +
    '</div></div>';
}

async function pintarCara() {
  const alvo = document.getElementById('cara');
  if (!alvo) return;
  try {
    const r = await dados('mascote');
    alvo.innerHTML = r.svg || '';
    alvo.className = 'marca ' + (r.mascote.estado || 'calmo');
    alvo.title = (r.mascote.recado || '') + ' · nível ' + r.mascote.nivel;
  } catch (e) {
    alvo.innerHTML = '';
  }
}

function ligarInstalar() {
  const instalar = document.getElementById('botao-instalar');
  const depois = document.getElementById('botao-depois');
  if (depois) depois.onclick = function () {
    localStorage.setItem('pracinha-instalar-depois', String(Date.now()));
    const c = document.getElementById('instalar-cartao');
    if (c) c.remove();
  };
  if (instalar) instalar.onclick = async function () {
    if (!convite) { alert('O navegador não deixou eu abrir o convite agora. Usa o menu ⋮ → Instalar aplicativo.'); return; }
    convite.prompt();
    const escolha = await convite.userChoice;
    if (escolha.outcome === 'accepted') localStorage.setItem('pracinha-instalado', '1');
    convite = null;
  };
}

const esc = (t) => String(t ?? '').replace(/[&<>"']/g, c => ({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const hora = (iso) => iso ? String(iso).slice(11,16) : '';
const dia = (iso) => iso ? String(iso).slice(8,10) + '/' + String(iso).slice(5,7) : '';
const num = (v) => (v === null || v === undefined) ? '—' : v;
const reais = (v) => 'R$ ' + Number(v || 0).toFixed(2).replace('.', ',');

async function dados(tipo, extra) {
  const p = new URLSearchParams(Object.assign({ tipo }, extra || {}));
  const r = await pedir('/painel/dados?' + p.toString());
  if (!r.ok) throw new Error('falha ao carregar');
  return r.json();
}

function chips(s) {
  const partes = [
    '<span class="chip ' + (s.bot === 'ativo' ? 'on' : 'off') + '"><i class="ponto"></i>bot <b>' + s.bot + '</b></span>',
    '<span class="chip ' + (s.pagamento ? 'on' : 'off') + '"><i class="ponto"></i>pagamento <b>' + (s.pagamento ? 'ok' : 'off') + '</b></span>',
    '<span class="chip ' + (s.banco ? 'on' : 'off') + '"><i class="ponto"></i>banco <b>' + (s.banco ? 'ok' : 'off') + '</b></span>',
    s.ultima ? '<span class="chip"><i class="ponto"></i>última <b>' + dia(s.ultima) + ' ' + hora(s.ultima) + '</b></span>' : ''
  ];
  document.getElementById('chips').innerHTML = partes.join('');
  document.getElementById('subtitulo').textContent = s.pessoas
    ? s.pessoas + ' conversa(s) · ' + num(s.mensagens) + ' mensagens'
    : 'nenhuma conversa ainda';
  document.getElementById('pausar').textContent = s.bot === 'pausado' ? 'retomar bot' : 'pausar bot';
}

function cartao(rotulo, valor, detalhe, classe) {
  return '<div class="cartao ' + (classe || '') + '"><span class="rotulo">' + esc(rotulo) + '</span>' +
    '<strong>' + esc(valor) + '</strong><small>' + esc(detalhe) + '</small></div>';
}

function linhaConversa(c) {
  const querFalar = c.fila ? ' fila' : '';
  const selo = c.fila
    ? '<span class="selo selo-fila">' + c.fila + 'º quer falar</span>'
    : '<span class="selo">' + c.total + ' msg</span>';
  return '<button class="item' + querFalar + '" data-pessoa="' + esc(c.pessoa) + '">' +
    '<span class="avatar">' + esc(String(c.pessoa).slice(0, 2)) + '</span>' +
    '<span class="corpo"><span class="nome">' + esc(c.pessoa) +
      (c.fila ? ' <span class="marca">QUER FALAR COM VOCÊ</span>' : '') + '</span>' +
    '<span class="previa">' + (c.direcao === 'entrada' ? '← ' : '→ ') + esc(c.previa) + '</span></span>' +
    '<span class="lado"><span class="hora">' + dia(c.quando) + ' ' + hora(c.quando) + '</span>' +
    selo + '</span></button>';
}

function ligarItens(raiz) {
  raiz.querySelectorAll('[data-pessoa]').forEach(function (b) {
    b.onclick = function () { location.hash = 'conversa/' + encodeURIComponent(b.dataset.pessoa); };
  });
}

function blocoFila(fila) {
  if (!fila.length) return '';
  const itens = fila.map(function (p) {
    return '<button class="item fila" data-pessoa="' + esc(p.pessoa) + '">' +
      '<span class="avatar">' + p.posicao + '</span>' +
      '<span class="corpo"><span class="nome">' + esc(p.pessoa) + ' <span class="marca">QUER FALAR COM VOCÊ</span></span>' +
      '<span class="previa">' + (p.texto ? '“' + esc(p.texto) + '”' : 'pediu para falar com o senhor') + '</span></span>' +
      '<span class="lado"><span class="hora">' + dia(p.quando) + ' ' + hora(p.quando) + '</span>' +
      '<span class="selo selo-fila">' + p.posicao + 'º da fila</span></span></button>';
  }).join('');
  return '<h2>Querem falar com você (' + fila.length + ')</h2><div class="lista" id="fila">' + itens + '</div>';
}

async function telaResumo() {
  const s = await dados('resumo');
  chips(s);
  const aviso = s.tabelas_ok ? '' :
    '<p class="aviso"><b>Faltam as tabelas de lead e compra.</b> Enquanto isso os números de venda ficam zerados. ' +
    'O comando SQL está em <code>docs/APP_REVIEW.md</code>.</p>';
  const ultimas = s.ultimas.length
    ? s.ultimas.map(linhaConversa).join('')
    : '<p class="vazio">Nenhuma conversa registrada ainda.</p>';
  tela.innerHTML = aviso +
    '<h2>Funil</h2><div class="grade">' +
      cartao('pediram preço', num(s.leads), 'leads registrados') +
      cartao('compraram', num(s.compras), s.conversao + '% dos que pediram', s.compras ? 'destaque' : '') +
      cartao('receita', reais(s.receita), 'manual analítico', s.receita ? 'destaque' : '') +
      cartao('conversas', s.pessoas, num(s.mensagens) + ' mensagens') +
    '</div>' +
    '<h2>Raio-x</h2><div class="grade">' +
      cartao('respostas', s.raio_x, 'guardadas no banco') +
      cartao('em risco', s.em_risco, 'do total que respondeu') +
      cartao('termômetro', s.termometro, 'do cidadão') +
    '</div>' +
    blocoFila(s.fila || []) +
    '<h2>Últimas conversas</h2><div class="lista" id="ultimas">' + ultimas + '</div>' +
    '<h2>Avisos</h2>' +
    '<div class="cartao aviso-cartao"><div><b>' +
      (s.alerta ? 'aviso no WhatsApp ligado' : 'aviso no WhatsApp desligado') + '</b>' +
      '<small>' + (s.alerta
        ? 'se o bot falhar, você recebe a mensagem com o erro'
        : 'sem canal configurado: as falhas ficam só no log do Render') +
      '</small></div><button id="testar-aviso" type="button">mandar teste</button></div>' +
    '<h2>Manual do Método</h2>' +
    '<div class="cartao aviso-cartao"><div><b>' +
      (s.manual_no_supabase ? 'PDF guardado no Supabase' : 'PDF ainda no servidor') +
      '</b><small>é este arquivo que o cliente recebe depois de pagar</small></div>' +
      '<button id="ver-manual" type="button">abrir o manual</button></div>' +
    '<h2>Motor de pesquisa</h2>' +
    '<a class="cta" href="https://pracinha-lab.vercel.app" target="_blank" rel="noopener">' +
      '<span class="icone">A+</span><span><b>PracinhaLab — leitura documental</b>' +
      '<span>abrir o laboratório em outra aba</span></span><span class="seta">→</span></a>';
  ligarItens(tela);
  document.getElementById('ver-manual').onclick = async function () {
    this.disabled = true;
    const r = await pedir('/painel/link-do-manual');
    const j = await r.json();
    this.disabled = false;
    if (j.link) window.open(j.link, '_blank', 'noopener');
  };
  document.getElementById('testar-aviso').onclick = async function () {
    this.disabled = true;
    this.textContent = 'mandando…';
    const r = await pedir('/painel/testar-alerta', { method: 'POST' });
    const j = await r.json();
    this.disabled = false;
    this.textContent = j.ok ? 'enviado' : 'sem canal';
  };
}

let filtro = '';

async function telaConversas() {
  const resposta = await dados('conversas');
  const conversas = resposta.conversas || [];
  tela.innerHTML = '<div class="busca"><input id="busca" placeholder="filtrar por código ou mensagem" value="' +
    esc(filtro) + '"></div><div class="lista" id="lista"></div>';
  const lista = document.getElementById('lista');
  function desenhar() {
    const termo = filtro.trim().toLowerCase();
    const visiveis = termo
      ? conversas.filter(function (c) { return (c.pessoa + ' ' + c.previa).toLowerCase().indexOf(termo) >= 0; })
      : conversas;
    lista.innerHTML = visiveis.length ? visiveis.map(linhaConversa).join('') : '<p class="vazio">Nada encontrado.</p>';
    ligarItens(lista);
  }
  document.getElementById('busca').oninput = function (e) { filtro = e.target.value; desenhar(); };
  desenhar();
}

function linhaChamado(c) {
  return '<div class="cartao" style="margin-bottom:10px">' +
    '<div style="display:flex;justify-content:space-between;gap:8px;align-items:center">' +
      '<b>' + esc(c.pessoa) + '</b>' +
      '<span class="selo selo-fila">' + c.posicao + 'º na fila</span></div>' +
    '<p class="dica" style="margin:6px 0 0">' + esc(c.plataforma || '') + ' · ' + dia(c.quando) + ' ' + hora(c.quando) + '</p>' +
    (c.texto ? '<p style="margin:8px 0 0">“' + esc(c.texto) + '”</p>' : '') +
    '<div style="display:flex;gap:8px;margin-top:10px;flex-wrap:wrap">' +
      '<button class="acao" data-contato="' + esc(c.contato) + '" data-plataforma="' + esc(c.plataforma) + '">respondi</button>' +
      '<button class="acao" data-pessoa="' + esc(c.pessoa) + '">abrir conversa</button>' +
    '</div></div>';
}

async function telaChamados() {
  const resposta = await dados('chamados');
  const itens = resposta.chamados || [];
  const abertos = itens.filter(function (c) { return c.status === 'aberto'; });
  tela.innerHTML =
    '<h2>Quem quer falar com você (' + abertos.length + ')</h2>' +
    '<div class="cartao" style="margin-bottom:14px"><p class="dica" style="margin:0">' +
      'Sempre que o Pracinha avisa que alguém quer falar com o Dr. John, a pessoa entra aqui, em ordem de chegada. ' +
      'Marque <b>respondi</b> quando terminar — ela sai da fila.</p></div>' +
    '<div class="lista">' + (itens.length ? itens.map(linhaChamado).join('') : '<p class="vazio">Ninguém esperando resposta.</p>') + '</div>';
  tela.querySelectorAll('button[data-contato]').forEach(function (b) {
    b.onclick = async function () {
      b.disabled = true;
      await pedir('/painel/chamado', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ contato: b.dataset.contato, plataforma: b.dataset.plataforma })
      });
      desenhar();
    };
  });
  tela.querySelectorAll('button[data-pessoa]').forEach(function (b) {
    b.onclick = function () { location.hash = 'conversa/' + encodeURIComponent(b.dataset.pessoa); };
  });
}

async function telaConversa(pessoa) {
  const resposta = await dados('conversa', { pessoa: pessoa });
  const mensagens = resposta.mensagens || [];
  const bolhas = mensagens.length
    ? mensagens.map(function (m) {
        return '<div class="bolha ' + (m.direcao === 'entrada' ? 'entrada' : 'saida') + '">' + esc(m.texto) +
          '<span class="hora">' + dia(m.quando) + ' ' + hora(m.quando) + '</span></div>';
      }).join('')
    : '<p class="vazio">Sem mensagens.</p>';
  const temContato = mensagens.some(function (m) { return m.contato; });
  const compor = temContato
    ? '<div class="compor"><div class="rapidas">' +
        '<button data-texto="O link do manual está aqui: ">mandar link</button>' +
        '<button data-texto="Ficou alguma dúvida sobre o manual?">perguntar dúvida</button>' +
        '<button data-texto="O Dr. John vai te responder pessoalmente.">avisar o Dr. John</button>' +
      '</div><textarea id="resposta" placeholder="escrever para esta pessoa"></textarea>' +
      '<div class="compor-linha"><span id="status"></span>' +
      '<button id="enviar" type="button">enviar</button></div></div>'
    : '<p class="aviso">Esta conversa é antiga e não guardou o contato. As novas já permitem responder por aqui ' +
      '(precisa rodar o SQL que adiciona a coluna <code>contato</code>).</p>';
  const naFila = resposta.fila;
  const faixa = naFila
    ? '<div class="faixa-fila"><b>Esta pessoa quer falar com você.</b>' +
      '<small>' + (naFila.posicao) + 'º da fila · desde ' + dia(naFila.quando) + ' ' + hora(naFila.quando) + '</small>' +
      '<button id="atender" type="button">marcar como atendido</button></div>'
    : '';
  tela.innerHTML = '<button class="voltar" id="voltar">← conversas</button>' +
    '<h2 class="codigo">' + esc(pessoa) + '</h2>' + faixa +
    '<div class="bolhas">' + bolhas + '</div>' + compor;
  if (naFila) {
    document.getElementById('atender').onclick = async function () {
      this.disabled = true;
      this.textContent = 'marcando…';
      await pedir('/painel/atender', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pessoa: pessoa })
      });
      desenhar();
    };
  }
  document.getElementById('voltar').onclick = function () { location.hash = 'conversas'; };
  if (!temContato) return;
  tela.querySelectorAll('.rapidas button').forEach(function (b) {
    b.onclick = function () { document.getElementById('resposta').value = b.dataset.texto; };
  });
  document.getElementById('enviar').onclick = async function () {
    const campo = document.getElementById('resposta');
    const status = document.getElementById('status');
    const texto = campo.value.trim();
    if (!texto) return;
    status.textContent = 'enviando…';
    this.disabled = true;
    try {
      const r = await pedir('/painel/responder', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ pessoa: pessoa, texto: texto })
      });
      const j = await r.json();
      if (j.ok) { desenhar(); return; }
      status.textContent = j.erro || 'não deu pra enviar';
    } catch (e) {
      status.textContent = 'não deu pra enviar';
    }
    document.getElementById('enviar').disabled = false;
  };
}

async function telaRaiox() {
  const s = await dados('raiox');
  const perguntas = (s.perguntas || []).map(function (p) {
    return '<div class="cartao" style="margin-bottom:10px">' +
      '<span class="rotulo">' + esc(p.pergunta) + '</span>' +
      '<strong>' + p.respostas + '<small> respostas · ' + p.riscos + ' em risco</small></strong>' +
      '<div class="barra"><i class="' + (p.riscos ? 'risco' : '') + '" style="width:' + Math.min(100, p.percentual) + '%"></i></div>' +
      '<small>' + p.percentual + '% responderam do jeito de risco</small></div>';
  }).join('');
  tela.innerHTML = '<div class="grade">' +
      cartao('respostas', s.total, 'guardadas no banco') +
      cartao('em risco', s.em_risco, 'do total') +
      cartao('termômetro', s.termometro, 'do cidadão') +
    '</div><h2>Por pergunta</h2>' +
    (perguntas || '<p class="vazio">Ninguém respondeu o raio-x ainda.</p>');
}

async function telaLaboratorio() {
  const s = await dados('resumo');
  const lab = s.laboratorio || {};
  const cartoes = Object.keys(lab).map(function (nome) { return cartao(nome, num(lab[nome]), 'registros'); }).join('');
  tela.innerHTML = '<h2>Números do laboratório</h2><div class="grade">' + cartoes + '</div>' +
    '<h2>Manual do Método</h2>' +
    '<div class="cartao aviso-cartao"><div><b>' +
      (s.manual_no_supabase ? 'PDF guardado no Supabase' : 'PDF ainda no servidor') +
      '</b><small>é este arquivo que o cliente recebe depois de pagar</small></div>' +
      '<button id="ver-manual" type="button">abrir o manual</button></div>' +
    '<h2>Motor de pesquisa</h2>' +
    '<a class="cta" href="https://pracinha-lab.vercel.app" target="_blank" rel="noopener">' +
      '<span class="icone">A+</span><span><b>Abrir o PracinhaLab</b>' +
      '<span>lê o documento e mostra o que não fecha</span></span><span class="seta">→</span></a>';
}

async function telaPosts() {
  const s = await dados('posts');
  const itens = s.posts || [];
  const linha = function (p) {
    const selo = p.status === 'fila' ? '<span class="selo">na fila · ' + dia(p.quando) + ' ' + hora(p.quando) + '</span>'
      : p.status === 'publicado' ? '<span class="selo" style="color:var(--accent);border-color:rgba(53,208,127,.4)">publicado · ' + dia(p.publicado_em) + ' ' + hora(p.publicado_em) + '</span>'
      : p.status === 'erro' ? '<span class="selo" style="color:var(--danger);border-color:rgba(240,97,109,.4)">erro: ' + esc(p.erro || '') + '</span>'
      : '<span class="selo">' + esc(p.status) + '</span>';
    const acoes = p.status === 'fila'
      ? '<button class="acao" data-acao="cancelar" data-id="' + p.id + '">tirar da fila</button>'
      : p.status === 'erro'
        ? '<button class="acao" data-acao="tentar" data-id="' + p.id + '">tentar de novo</button>'
        : '';
    const serie = p.serie ? '<span class="selo" style="margin-right:6px">' + esc(p.serie) + '</span>' : '';
    return '<div class="item"><span class="avatar">' + (p.imagem ? '<img src="' + esc(p.imagem) + '" style="width:32px;height:32px;object-fit:cover;border-radius:9px" onerror="this.remove()">' : 'P') + '</span>' +
      '<span class="corpo"><span class="nome">' + serie + esc((p.legenda || '').slice(0, 80)) + '</span>' +
      '<span class="previa">' + dia(p.quando) + ' ' + hora(p.quando) + (p.erro ? ' · ' + esc(p.erro).slice(0, 90) : '') + '</span></span>' +
      '<span class="lado">' + selo + (acoes ? '<br>' + acoes : '') + '</span></div>';
  };
  tela.innerHTML =
    '<div class="cartao" style="margin-bottom:14px"><span class="rotulo">Como funciona</span>' +
    '<p style="margin:8px 0 0;font-size:13px;color:var(--muted)">Você joga a foto e a legenda aqui. ' +
    'O sistema publica sozinho nos horários <b>' + esc((s.horarios || []).join(" · ")) + '</b> ' +
    '(horário de Brasília). Sem horário marcado, entra no próximo espaço livre — próximo: <b>' +
    (s.proximo ? dia(s.proximo) + ' ' + hora(s.proximo) : '—') + '</b>.</p></div>' +
    '<h2>Novo post</h2><div class="cartao" style="margin-bottom:14px">' +
    '<div class="compor"><input type="file" id="foto" accept="image/*">' +
    '<input id="foto-url" placeholder="ou cole a URL pública da imagem (https://…)">' +
    '<textarea id="legenda" placeholder="legenda do post"></textarea>' +
    '<div class="compor-linha"><span id="status-post">foto + legenda; horário opcional abaixo</span>' +
    '<input id="quando" type="datetime-local">' +
    '<button id="enviar-post" type="button">jogar na fila</button></div></div>' +
    '<div class="compor-linha" style="margin-top:10px"><span style="color:var(--muted);font-size:13px">' +
    'séries automáticas: cada uma lê a notícia, escreve a pergunta e desenha o card no horário dela</span>' +
    (s.series || []).map(function (x) {
      return '<button class="gerar" type="button" data-serie="' + esc(x.id) + '" data-video="' + (x.video ? '1' : '0') + '">' +
        esc(x.kicker.toLowerCase()) + ' · ' + esc(x.horario) + '</button>' +
        '<button class="temporada" type="button" data-serie="' + esc(x.id) + '">5 episódios</button>';
    }).join('') + '</div></div>' +
    '<h2>Roteiros na reserva</h2><div class="cartao" style="margin-bottom:14px">' +
    '<div style="display:flex;gap:12px;flex-wrap:wrap">' +
    ((s.roteiros || []).length ? (s.roteiros || []).map(function (r) {
      const cor = r.cheio > 50 ? 'var(--accent)' : (r.cheio > 20 ? '#ffd166' : 'var(--danger)');
      return '<div style="text-align:center;width:74px">' +
        '<div style="width:62px;height:62px;border-radius:50%;margin:0 auto;background:conic-gradient(' + cor + ' ' + r.cheio + '%, var(--line) 0)">' +
        '<div style="width:42px;height:42px;border-radius:50%;background:var(--surface);margin:10px auto"></div></div>' +
        '<div style="font-size:11px;color:var(--muted);margin-top:7px">' + esc(r.serie) + '</div>' +
        '<div style="font-size:10px;color:var(--muted)">até ' + esc((r.ate || '').slice(8, 10) + '/' + (r.ate || '').slice(5, 7)) + '</div></div>';
    }).join('') : '<p class="vazio" style="margin:0">Nenhum roteiro na reserva.</p>') + '</div>' +
    '<p style="margin:12px 0 0;font-size:12px;color:var(--muted)">A roda é o que ainda tem roteiro pronto e a data é até quando a reserva cobre, no ritmo de um episódio por dia. Cada roteiro vira uma série fechada e não volta. Quando a roda esvazia, o bot escreve roteiro novo sozinho.</p></div>' +
    '<h2>Fila e histórico (' + itens.length + ')</h2><div class="lista">' +
    (itens.length ? itens.map(linha).join('') : '<p class="vazio">Nenhum post ainda. Joga o primeiro acima.</p>') + '</div>';
  const botao = document.getElementById('enviar-post');
  const status = document.getElementById('status-post');
  botao.onclick = async function () {
    const legenda = document.getElementById('legenda').value.trim();
    const arquivo = document.getElementById('foto').files[0];
    const urlDigitada = document.getElementById('foto-url').value.trim();
    const quando = document.getElementById('quando').value;
    if (!legenda) { status.textContent = 'escreve a legenda'; return; }
    botao.disabled = true;
    try {
      let imagem = urlDigitada;
      if (arquivo) {
        status.textContent = 'subindo a foto…';
        const fd = new FormData();
        fd.append('arquivo', arquivo);
        const up = await pedir('/painel/posts/imagem', { method: 'POST', body: fd });
        const uj = await up.json();
        if (!uj.ok) { status.textContent = uj.detail || uj.erro || 'falha no upload'; botao.disabled = false; return; }
        imagem = uj.url;
      }
      status.textContent = 'jogando na fila…';
      const r = await pedir('/painel/posts', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ imagem: imagem, legenda: legenda, quando: quando || null })
      });
      const j = await r.json();
      if (j.ok) { desenhar(); return; }
      status.textContent = j.erro || 'não deu pra agendar';
    } catch (e) { status.textContent = 'falhou: ' + e.message; }
    botao.disabled = false;
  };
  tela.querySelectorAll('button.gerar').forEach(function (b) {
    const rotulo = b.textContent;
    b.onclick = async function () {
      b.disabled = true;
      b.textContent = 'montando…';
      try {
        const url = '/painel/questao?serie=' + encodeURIComponent(b.dataset.serie) +
          (b.dataset.video === '1' ? '&video=1' : '');
        const r = await pedir(url, { method: 'POST' });
        const j = await r.json();
        if (!j.ok) { status.textContent = j.erro || 'não deu pra montar'; b.disabled = false; b.textContent = rotulo; return; }
        status.textContent = j.recado || 'entrou na fila';
        setTimeout(function () { desenhar(); }, b.dataset.video === '1' ? 90000 : 2000);
        return;
      } catch (e) { status.textContent = 'falhou: ' + e.message; }
      b.disabled = false;
      b.textContent = rotulo;
    };
  });
  tela.querySelectorAll('button.temporada').forEach(function (b) {
    const rotulo = b.textContent;
    b.onclick = async function () {
      b.disabled = true;
      b.textContent = 'montando…';
      try {
        const r = await pedir('/painel/temporada?serie=' + encodeURIComponent(b.dataset.serie), { method: 'POST' });
        const j = await r.json();
        status.textContent = j.ok ? (j.recado || 'temporada na fila') : (j.erro || 'não deu');
        if (j.ok) setTimeout(function () { desenhar(); }, 120000);
      } catch (e) { status.textContent = 'falhou: ' + e.message; }
      b.disabled = false;
      b.textContent = rotulo;
    };
  });
  tela.querySelectorAll('.acao').forEach(function (b) {
    b.onclick = async function () {
      this.disabled = true;
      await pedir('/painel/posts/acao', {
        method: 'POST', headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ id: this.dataset.id, acao: this.dataset.acao })
      });
      desenhar();
    };
  });
}

async function telaCentral() {
  const c = await dados('central');
  const st = c.status || {};
  const uso = c.autonomia.uso || {};
  const teto = c.autonomia.teto || {};
  const selo = (ok) => ok ? '<span class="selo on">ativo</span>' : '<span class="selo">parado</span>';
  const cartaoBloco = (titulo, valor, detalhe, ok) =>
    '<div class="cartao"><span class="rotulo">' + esc(titulo) + '</span><strong>' + esc(valor) + '</strong>' +
    '<small>' + esc(detalhe) + '</small>' + (ok === undefined ? '' : ' ' + selo(ok)) + '</div>';

  const placar = (c.votos.placar || []).map(function (v) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(v.serie) + '</span>' +
      '<span class="previa">' + v.votos + ' voto(s)</span></span><span class="lado"><b>' + v.porcento + '%</b></span></div>';
  }).join('') || '<p class="vazio">Nenhum voto ainda. O povo comenta o nome da série e o placar sobe.</p>';

  const pesquisas = (c.pesquisas || []).map(function (x) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(x.tema || '') + '</span>' +
      '<span class="previa">' + esc((x.resumo || '').slice(0, 130)) + '</span></span></div>';
  }).join('') || '<p class="vazio">O pesquisador ainda não guardou dossiê.</p>';

  const orientacoes = (c.orientacoes || []).map(function (o) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(o.texto) + '</span>' +
      '<span class="previa">' + dia(new Date(o.quando * 1000).toISOString()) + (o.serie ? ' · ' + esc(o.serie) : '') + '</span></span></div>';
  }).join('') || '<p class="vazio">Nenhuma orientação dada ainda.</p>';

  tela.innerHTML =
    '<h2>Situação</h2><div class="grade">' +
    cartaoBloco('Operação', st.bot === 'pausado' ? 'Pausada' : 'Ativa', st.bot === 'pausado' ? 'nada sai até você mandar' : 'rotina rodando', st.bot !== 'pausado') +
    cartaoBloco('Pesquisador', c.pesquisador ? 'Ativo' : 'Parado', (c.pesquisador ? 'coleta automática' : 'sem fonte configurada')) +
    cartaoBloco('Publicações', 'Automáticas', (c.fila || 0) + ' na fila · ' + (c.publicados || 0) + ' publicados') +
    cartaoBloco('Acervo', 'Preservado', (c.acervo || 0) + ' arquivo(s) guardado(s)') +
    '</div>' +
    '<h2>Limites de autonomia</h2><div class="cartao" style="margin-bottom:14px">' +
    '<p style="margin:0 0 8px;font-size:13px;color:var(--muted)"><b style="color:var(--text)">Missão:</b> ' + esc(c.autonomia.missao) + '</p>' +
    '<p style="margin:0 0 10px;font-size:13px;color:var(--muted)">Hoje: <b>' + (uso.posts || 0) + '/' + teto.posts + '</b> posts · <b>' +
    (uso.videos || 0) + '/' + teto.videos + '</b> vídeos</p>' +
    (c.autonomia.regras || []).map(function (r) { return '<p style="margin:4px 0;font-size:12px;color:var(--muted)">· ' + esc(r) + '</p>'; }).join('') +
    '</div>' +
    '<h2>Comandos</h2><div class="cartao" style="margin-bottom:14px">' +
    '<div class="compor-linha"><button id="cmd-pausar" type="button">' + (st.bot === 'pausado' ? 'retomar operação' : 'pausar operação') + '</button>' +
    '<button id="cmd-saude" type="button">saúde do servidor</button></div>' +
    '<div class="compor-linha" style="margin-top:10px"><input id="cmd-recado" placeholder="nova orientação (ex.: falar mais de futuro nas perguntas)" style="flex:1;background:var(--bg);border:1px solid var(--line);border-radius:10px;color:var(--text);font:14px/1 ui-sans-serif;padding:11px 12px">' +
    '<button id="cmd-enviar" type="button">enviar</button></div>' +
    '<p id="cmd-status" style="margin:8px 0 0;font-size:12px;color:var(--muted)"></p></div>' +
    '<h2>Desafios do povo</h2><div class="cartao" style="margin-bottom:14px">' +
    '<p style="margin:0 0 8px;font-size:13px;color:var(--muted)">Quem contesta ou pede para ser citado entra aqui. ' +
    'A réplica dá o salve pelo nome, repete a crítica e vai atrás da fonte.</p>' +
    ((c.desafios.pendentes || []).map(function (d) {
      return '<div class="item"><span class="corpo"><span class="nome">@' + esc(d.autor) + '</span>' +
        '<span class="previa">' + esc((d.texto || '').slice(0, 120)) + '</span></span></div>';
    }).join('') || '<p class="vazio">Nenhum desafio pendente.</p>') +
    '<div class="compor-linha" style="margin-top:8px"><button id="cmd-replica" type="button">gravar réplica agora</button>' +
    '<span id="cmd-replica-status" style="font-size:12px;color:var(--muted)"></span></div></div>' +
    '<h2>Pesquisas guardadas</h2><div class="lista">' + pesquisas + '</div>' +
    '<h2>Placar das séries</h2><div class="lista">' + placar + '</div>' +
    '<h2>Suas orientações</h2><div class="lista">' + orientacoes + '</div>';

  const st1 = document.getElementById('cmd-status');
  const replica = document.getElementById('cmd-replica');
  if (replica) replica.onclick = async function () {
    replica.disabled = true;
    document.getElementById('cmd-replica-status').textContent = 'gravando…';
    try {
      const r = await pedir('/painel/replica', { method: 'POST' });
      const j = await r.json();
      document.getElementById('cmd-replica-status').textContent = j.ok ? ('na fila: ' + String(j.quando).slice(0, 16)) : (j.erro || 'não deu');
      if (j.ok) setTimeout(desenhar, 1200);
    } catch (e) {
      document.getElementById('cmd-replica-status').textContent = 'falhou: ' + e.message;
    }
    replica.disabled = false;
  };
  document.getElementById('cmd-pausar').onclick = async function () {
    await pedir('/painel/pausar', { method: 'POST' });
    desenhar();
  };
  document.getElementById('cmd-saude').onclick = async function () {
    st1.textContent = 'conferindo…';
    try {
      const r = await fetch('/saude');
      const j = await r.json();
      st1.textContent = 'servidor ' + (r.ok ? 'respondendo' : 'com problema') + ' · ' + JSON.stringify(j).slice(0, 160);
    } catch (e) { st1.textContent = 'servidor não respondeu: ' + e.message; }
  };
  document.getElementById('cmd-enviar').onclick = async function () {
    const texto = document.getElementById('cmd-recado').value.trim();
    if (!texto) { st1.textContent = 'escreve a orientação primeiro'; return; }
    this.disabled = true;
    try {
      const r = await pedir('/painel/orientar', {
        method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify({ texto: texto })
      });
      const j = await r.json();
      st1.textContent = j.ok ? 'orientação guardada; entra na próxima produção' : (j.erro || 'não deu');
      if (j.ok) setTimeout(desenhar, 900);
    } catch (e) { st1.textContent = 'falhou: ' + e.message; }
    this.disabled = false;
  };
}

async function telaAgenda() {
  const a = await dados('agenda');
  const conf = a.config || {};
  const nomes = ['seg', 'ter', 'qua', 'qui', 'sex', 'sáb', 'dom'];
  const diasMarcados = conf.dias || [];
  const caixas = nomes.map(function (n, i) {
    return '<label style="display:inline-flex;gap:4px;align-items:center;margin-right:10px;font-size:13px;color:var(--muted)">' +
      '<input type="checkbox" class="dia-config" value="' + i + '"' + (diasMarcados.indexOf(i) >= 0 ? ' checked' : '') + '>' + n + '</label>';
  }).join('');

  const linhas = (a.reunioes || []).map(function (r) {
    const cor = r.status === 'confirmed' ? 'on' : (r.status === 'cancelled' ? '' : '');
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(r.contact_name) +
      ' · ' + esc(r.meeting_date) + ' ' + esc(r.start_time) + '</span>' +
      '<span class="previa">' + esc(r.meeting_subject || '') + ' · ' + esc(r.contact_identifier || '') +
      (r.notified_at ? ' · avisado' : ' · sem aviso') + '</span></span>' +
      '<span class="lado"><span class="selo ' + cor + '">' + esc(r.status) + '</span>' +
      (r.status === 'confirmed' ? '<br><button class="acao" data-agenda="cancelar" data-id="' + esc(r.id) + '">cancelar</button>' +
        (r.notified_at ? '' : '<button class="acao" data-agenda="avisar" data-id="' + esc(r.id) + '">avisar</button>') : '') +
      '</span></div>';
  }).join('') || '<p class="vazio">Nenhuma reunião marcada.</p>';

  const grade = (a.dias || []).map(function (d) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(d.rotulo) + '</span>' +
      '<span class="previa">livres: ' + (d.livres.length ? esc(d.livres.join(' · ')) : 'nenhum') + '</span></span>' +
      '<span class="lado">' + d.ocupados.length + ' tomado(s)</span></div>';
  }).join('');

  tela.innerHTML =
    (a.tabela_pronta ? '' : '<p class="aviso"><b>Falta criar a tabela.</b> Rode o arquivo <b>sql/reunioes.sql</b> no SQL Editor do Supabase. Enquanto isso a agenda grava em arquivo local.</p>') +
    '<h2>Reuniões</h2><div class="lista">' + linhas + '</div>' +
    '<h2>Horários</h2><div class="lista">' + grade + '</div>' +
    '<h2>Disponibilidade</h2><div class="cartao" style="margin-bottom:14px">' +
    '<div class="compor-linha" style="flex-wrap:wrap">' + caixas + '</div>' +
    '<div class="compor-linha" style="margin-top:10px;flex-wrap:wrap">' +
    '<label style="font-size:12px;color:var(--muted)">início <input id="cfg-inicio" type="time" value="' + esc(conf.inicio) + '" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px"></label>' +
    '<label style="font-size:12px;color:var(--muted)">fim <input id="cfg-fim" type="time" value="' + esc(conf.fim) + '" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px"></label>' +
    '<label style="font-size:12px;color:var(--muted)">duração <input id="cfg-duracao" type="number" min="10" max="180" value="' + esc(conf.duracao) + '" style="width:70px;background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px"></label>' +
    '<label style="font-size:12px;color:var(--muted)">intervalo <input id="cfg-intervalo" type="number" min="0" max="120" value="' + esc(conf.intervalo) + '" style="width:70px;background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px"></label>' +
    '<label style="font-size:12px;color:var(--muted)">preferidos <input id="cfg-preferidos" value="' + esc((conf.preferidos || []).join(',')) + '" style="width:120px;background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px"></label>' +
    '<button id="cfg-salvar" type="button">salvar</button></div>' +
    '<div class="compor-linha" style="margin-top:10px"><input id="bloq-dia" type="date" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px">' +
    '<input id="bloq-motivo" placeholder="motivo do bloqueio" style="flex:1;background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:8px">' +
    '<button id="bloq-enviar" type="button">bloquear dia</button></div>' +
    '<p id="agenda-status" style="margin:8px 0 0;font-size:12px;color:var(--muted)"></p></div>';

  const st = document.getElementById('agenda-status');
  const enviar = async function (corpo) {
    const r = await pedir('/painel/agenda', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo)
    });
    const j = await r.json();
    st.textContent = j.ok ? 'feito' : (j.erro || 'não deu');
    if (j.ok) setTimeout(desenhar, 700);
  };
  tela.querySelectorAll('button[data-agenda]').forEach(function (b) {
    b.onclick = function () { b.disabled = true; enviar({ acao: b.dataset.agenda, id: b.dataset.id }); };
  });
  document.getElementById('cfg-salvar').onclick = function () {
    const dias = Array.from(document.querySelectorAll('.dia-config')).filter(function (c) { return c.checked; }).map(function (c) { return Number(c.value); });
    enviar({
      acao: 'config', dias: dias,
      inicio: document.getElementById('cfg-inicio').value,
      fim: document.getElementById('cfg-fim').value,
      duracao: Number(document.getElementById('cfg-duracao').value),
      intervalo: Number(document.getElementById('cfg-intervalo').value),
      preferidos: document.getElementById('cfg-preferidos').value.split(',').map(function (x) { return x.trim(); }).filter(Boolean)
    });
  };
  document.getElementById('bloq-enviar').onclick = function () {
    enviar({ acao: 'bloquear', dia: document.getElementById('bloq-dia').value, motivo: document.getElementById('bloq-motivo').value });
  };
}

async function telaPresenca() {
  const p = await dados('presenca');
  const conf = p.config || {};
  const hist = (p.historico || []).map(function (h) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(h.tipo) + ' · ' + esc(h.de || 'sistema') + '</span>' +
      '<span class="previa">' + esc((h.texto || '').slice(0, 180)) + '</span></span>' +
      '<span class="lado">' + esc((h.quando || '').replace('T', ' ').slice(0, 16)) + '</span></div>';
  }).join('') || '<p class="vazio">Nenhum registro ainda.</p>';

  const relatos = (p.relatos || []).map(function (r) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(r.autor || 'anônimo') + ' · ' + esc(r.canal || '') + '</span>' +
      '<span class="previa">' + esc((r.relato || '').slice(0, 200)) + '</span></span>' +
      '<span class="lado">' + esc((r.criado_em || '').replace('T', ' ').slice(0, 16)) + '</span></div>';
  }).join('') || '<p class="vazio">Nenhum relato ainda.</p>';

  const arquivo = (p.eventos || []).map(function (e) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(e.tipo) + ' · ' + esc(e.autor || '') + '</span>' +
      '<span class="previa">' + esc((e.texto || '').slice(0, 160)) + '</span></span>' +
      '<span class="lado">' + esc((e.criado_em || '').replace('T', ' ').slice(0, 16)) + '</span></div>';
  }).join('') || '<p class="vazio">Nada arquivado ainda.</p>';

  const campo = function (id, rotulo, valor, tipo) {
    return '<label style="font-size:12px;color:var(--muted)">' + rotulo +
      ' <input id="' + id + '" type="' + (tipo || 'number') + '" value="' + esc(valor) + '" style="width:78px;background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px"></label>';
  };

  tela.innerHTML =
    '<div class="cartao" style="margin-bottom:14px">' +
    '<div class="compor-linha" style="justify-content:space-between;align-items:center">' +
    '<span class="nome" style="font-size:16px">' + esc(p.rotulo || '—') + '</span>' +
    '<span class="selo ' + (p.estado === 'presente' ? 'on' : '') + '">' + esc(p.estado || '—') + '</span></div>' +
    '<p class="previa" style="margin:8px 0 0">Última confirmação: ' + esc((p.ultima_confirmacao || 'nenhuma').replace('T', ' ').slice(0, 16)) +
    (p.ausente_desde ? ' · ausente desde ' + esc(p.ausente_desde.slice(0, 10)) : '') +
    ' · tentativas no ciclo: ' + esc((p.ciclo || {}).tentativas || 0) + '</p>' +
    '<p class="previa" style="margin:6px 0 0"><b style="color:var(--text)">Próxima verificação do Pracinha: ' +
    esc(p.proxima_verificacao ? p.proxima_verificacao.replace('T', ' ').slice(0, 16) : 'não agendada') + '</b>' +
    (p.proxima_verificacao ? ' · a cada ' + esc(conf.frequencia_dias || 7) + ' dias' : '') + '</p>' +
    '<div class="compor-linha" style="margin-top:10px;flex-wrap:wrap">' +
    '<button class="acao" data-presenca="verificar">verificar agora</button>' +
    '<button class="acao" data-presenca="lembrar">mandar lembrete</button>' +
    '<button class="acao" data-presenca="retomar">retomar</button>' +
    '<button class="acao" data-presenca="encerrar">encerrar</button>' +
    '<button class="acao" data-presenca="publicar">publicar comunicado</button></div>' +
    '<p id="presenca-status" style="margin:8px 0 0;font-size:12px;color:var(--muted)"></p></div>' +
    '<h2>Ajustes</h2><div class="cartao" style="margin-bottom:14px"><div class="compor-linha" style="flex-wrap:wrap">' +
    campo('pre-freq', 'frequência (dias)', conf.frequencia_dias) +
    campo('pre-hora', 'hora', conf.hora, 'time') +
    campo('pre-prazo', 'prazo (h)', conf.prazo_horas) +
    campo('pre-intervalo', 'intervalo (h)', conf.intervalo_lembrete_horas) +
    campo('pre-tentativas', 'tentativas', conf.tentativas) +
    '<button id="pre-salvar" type="button">salvar</button></div>' +
    '<p class="previa" style="margin:8px 0 0">Fuso: ' + esc(conf.fuso) + ' · o WhatsApp é o canal principal; o painel é a retaguarda.</p></div>' +
    '<h2>Histórico</h2><div class="lista">' + hist + '</div>' +
    '<h2>A tese do caso</h2><div class="cartao" style="margin-bottom:14px">' +
    '<p class="previa" style="white-space:pre-wrap;margin:0 0 8px">' + esc(p.tese || '') + '</p>' +
    '<p class="previa" style="margin:0">' + (p.categorias || []).map(function (c) {
      return esc(c.nome) + ' — ' + esc(c.base);
    }).join('<br>') + '</p></div>' +
    '<h2>Relatos do público</h2><div class="lista">' + relatos + '</div>' +
    '<h2>Arquivo da ausência</h2><div class="lista">' + arquivo + '</div>';

  const st = document.getElementById('presenca-status');
  const enviar = async function (corpo) {
    const r = await pedir('/painel/presenca', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo)
    });
    const j = await r.json();
    st.textContent = j.ok ? 'feito' : (j.erro || 'não deu');
    if (j.ok) setTimeout(desenhar, 700);
  };
  tela.querySelectorAll('button[data-presenca]').forEach(function (b) {
    b.onclick = function () { b.disabled = true; enviar({ acao: b.dataset.presenca }); };
  });
  document.getElementById('pre-salvar').onclick = function () {
    enviar({
      acao: 'configurar',
      frequencia_dias: Number(document.getElementById('pre-freq').value),
      hora: document.getElementById('pre-hora').value,
      prazo_horas: Number(document.getElementById('pre-prazo').value),
      intervalo_lembrete_horas: Number(document.getElementById('pre-intervalo').value),
      tentativas: Number(document.getElementById('pre-tentativas').value)
    });
  };
}

async function telaGuarda() {
  const [g, i] = await Promise.all([dados('guarda'), dados('inspecao')]);
  const porta = function (nome, aberta) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(nome) + '</span></span>' +
      '<span class="lado">' + (aberta ? 'definida' : 'vazia') + '</span></div>';
  };
  const portas = Object.keys(g.portas || {}).map(function (n) { return porta(n, g.portas[n]); }).join('');
  const problemas = (g.problemas || []).length
    ? g.problemas.map(function (p) { return '<div class="item"><span class="corpo"><span class="previa">' + esc(p) + '</span></span></div>'; }).join('')
    : '<p class="previa">Nada aberto. Toda porta tem segredo.</p>';
  const avisos = (g.avisos || []).map(function (a) { return '<div class="item"><span class="corpo"><span class="previa">' + esc(a) + '</span></span></div>'; }).join('');
  const onde = g.ambiente === 'render' ? 'no Render' : 'nesta máquina (as variáveis são as daqui, não as do Render)';
  tela.innerHTML = '<h2>Guarda</h2>' +
    '<div class="cartao" style="margin-bottom:14px"><p class="previa" style="margin:0">' +
    (g.ok ? 'Tudo fechado.' : 'Tem porta aberta.') + ' Lendo ' + onde + '.</p></div>' +
    '<div class="lista">' + problemas + '</div>' +
    (avisos ? '<h3>Avisos</h3><div class="lista">' + avisos + '</div>' : '') +
    '<h3>Portas</h3><div class="lista">' + portas + '</div>' +
    '<h3>O que veio de fora</h3>' +
    '<div class="cartao" style="margin-bottom:14px"><p class="previa" style="margin:0">' +
    (i.total || 0) + ' textos inspecionados · ' + (i.bloqueados || 0) + ' bloqueados · ' +
    (i.suspeitos || 0) + ' suspeitos.</p></div>' +
    ((i.ultimos || []).length
      ? '<div class="lista">' + i.ultimos.slice(-6).reverse().map(function (t) {
          return '<div class="item"><span class="corpo"><span class="nome">' + esc(t.origem || '-') +
            '</span><span class="previa">' + esc((t.motivos || []).join(', ') || 'sem motivo') + '</span></span>' +
            '<span class="lado">' + esc(t.veredito || '') + '</span></div>';
        }).join('') + '</div>'
      : '<p class="previa">Nada de estranho até agora.</p>');
}

async function telaTese() {
  const t = await dados('tese');
  const secoes = (t.secoes || []).map(function (s) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(s.secao) + '</span></span>' +
      '<span class="lado">' + (s.palavras || 0) + ' palavras</span></div>';
  }).join('') || '<p class="vazio">A tese ainda não foi carregada.</p>';
  tela.innerHTML = '<h2>A tese inteira</h2><div class="cartao" style="margin-bottom:14px">' +
    '<p class="previa" style="margin:0">' + esc((t.resumo || {}).texto || '') + '</p></div>' +
    '<div class="lista">' + secoes + '</div>';
}

async function telaArco() {
  const a = await dados('arco');
  const linhas = (a.arco || []).map(function (i) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(i.hora) + ' · ' + esc(i.papel) + '</span>' +
      '<span class="previa">' + esc(i.objetivo) + (i.funil ? ' · fecha a venda' : '') + '</span></span>' +
      '<span class="lado">' + esc(i.area) + '</span></div>';
  }).join('');
  const alerta = (a.problemas || []).length
    ? '<p class="previa" style="color:#e8a33d">' + esc(a.problemas.join(' · ')) + '</p>'
    : '<p class="previa">Arco conferido: onze horários, uma área por dia e um funil no fecho.</p>';
  tela.innerHTML = '<h2>Arco do dia</h2><div class="cartao" style="margin-bottom:14px">' + alerta + '</div>' +
    '<div class="lista">' + linhas + '</div>';
}

async function telaVideos() {
  const v = await dados('videos');
  const classica = (v.classica || []).map(function (c) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(c.titulo) + '</span>' +
      '<span class="previa">' + esc(c.autor) + ' · ' + esc(c.licenca) + ' · ' + esc(c.uso || '') + '</span></span>' +
      '<span class="lado">' + esc(c.fonte || '') + '</span></div>';
  }).join('') || '<p class="vazio">Sem faixas cadastradas.</p>';

  const sons = (v.audios || []).map(function (a) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(a.nome) + '</span>' +
      '<span class="previa">' + esc(a.link || 'sem link') + (a.audio_id ? ' · id ' + esc(a.audio_id) : ' · sem id') + '</span></span>' +
      '<span class="lado">' + esc((a.criado_em || '').slice(0, 10)) + '</span></div>';
  }).join('') || '<p class="vazio">Nenhum áudio salvo.</p>';

  const linhas = (v.videos || []).map(function (i) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(i.titulo) + '</span>' +
      '<span class="previa">' + esc((i.descricao || '').slice(0, 160)) +
      (i.tags && i.tags.length ? ' · ' + esc(i.tags.join(', ')) : '') + '</span></span>' +
      '<span class="lado">' + esc((i.gravado_em || i.criado_em || '').slice(0, 10)) +
      (i.url ? '<br><a href="' + esc(i.url) + '" target="_blank" rel="noopener">abrir</a>' : '') + '</span></div>';
  }).join('') || '<p class="vazio">Nenhum vídeo seu ainda.</p>';

  const vt = v.vitrine || {};
  const vtResumo = vt.resumo || {};
  const vtEspaco = vt.espaco || {};
  const vtFila = (vt.fila || []).map(function (i) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(i.numero) + '</span>' +
      '<span class="previa">' + esc(i.situacao || '') + ' · ' + esc(i.nome || '') + '</span></span></div>';
  }).join('') || '<p class="vazio">nada na fila</p>';
  const vtSeries = (vt.series || []).map(function (s) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(s.rotulo) + '</span>' +
      '<span class="previa">' + s.total + ' de ' + s.meta + ' · ' + s.publicados + ' publicado(s) · ' +
      s.na_fila + ' na fila' +
      (s.reserva ? ' · reserva: ' + s.reserva + ' série(s), ' + s.reserva_episodios + ' episódios' : '') +
      (s.montando ? ' · montando ' + s.montando : '') +
      (s.acabando ? ' · acabando, restam ' + s.restam : '') +
      (s.so_um ? ' · só um vídeo, manda link' : '') + '</span></span>' +
      '<span class="lado">' + esc(s.serie) + '</span></div>';
  }).join('');
  const vtOpcoes = '<option value="">escolhe a série</option>' + (vt.series || []).map(function (s) {
    return '<option value="' + s.numero + '">' + esc(s.rotulo) + ' · ' + s.total + '/' + s.meta + '</option>';
  }).join('');

  tela.innerHTML =
    '<h2>Vitrine</h2><div class="cartao" style="margin-bottom:14px">' +
    '<p class="previa" style="margin:0 0 10px">Cola o link do vídeo. O motor baixa, corta em 30 s e 15 s, põe capa e chamada, e numera.</p>' +
    '<div class="compor-linha">' +
    '<input id="vit-link" placeholder="cola o link aqui" style="flex:1;min-width:180px;background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:8px">' +
    '<input id="vit-cat" placeholder="categoria" style="max-width:110px;background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:8px">' +
    '<select id="vit-serie" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:8px">' + vtOpcoes + '</select>' +
    '<button id="vit-soltar" type="button">soltar</button></div>' +
    '<textarea id="vit-ideia" rows="2" placeholder="a ideia: o que mostrar e em que ordem (uma frase por corte). Sem isso, ele faz sozinho." style="width:100%;margin-top:8px;background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:8px;resize:vertical"></textarea>' +
    '<p id="vit-status" style="margin:8px 0 0;font-size:12px;color:var(--muted)"></p>' +
    (vt.motor ? '' : '<p class="previa" style="margin:8px 0 0;color:var(--danger)">motor de corte não configurado: falta CORTES_URL</p>') +
    '<details><summary>fila: ' + (vt.fila || []).length + '</summary><div class="lista">' + vtFila + '</div></details>' +
    '<details><summary>por série</summary>' +
    '<p class="previa" style="margin:6px 0">' + (vtResumo.prontos || 0) + ' prontos · ' +
    (vtResumo.publicados || 0) + ' publicados · faltam ' + (vtResumo.faltam || 0) +
    ' · cabem ' + (vt.cabem || 0) + ' cortes (' + (vtEspaco.livre_mb || 0) + ' MB livres)' +
    (vt.tem_link ? '' : ' · sem link da vitrine') + '</p>' +
    '<div class="lista">' + vtSeries + '</div></details>' +
    '</div>' +
    '<details><summary>meus vídeos (' + (v.videos || []).length + ')</summary><div class="cartao" style="margin-bottom:14px">' +
    '<p class="previa" style="margin:0 0 10px">Acervo separado: só o que você gravou. Os agentes leem para contextualizar.</p>' +
    '<div class="compor-linha" style="flex-wrap:wrap">' +
    '<input id="vid-arquivo" type="file" accept="video/*,audio/*">' +
    '<input id="vid-titulo" placeholder="título" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px">' +
    '<input id="vid-desc" placeholder="descrição" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px">' +
    '<input id="vid-tags" placeholder="tags, separadas" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px">' +
    '<select id="vid-serie" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px">' +
    '<option value="">só guardar no acervo</option>' +
    '<option value="1">virar série 1</option><option value="2">virar série 2</option>' +
    '<option value="3">virar série 3</option><option value="4">virar série 4</option>' +
    '<option value="5">virar série 5</option><option value="6">virar série 6</option>' +
    '<option value="7">virar série 7</option><option value="8">virar série 8</option></select>' +
    '<button id="vid-enviar" type="button">subir</button></div>' +
    '<textarea id="vid-ideia" rows="2" placeholder="a ideia da série (opcional): uma frase por corte" style="width:100%;margin-top:8px;background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:8px;resize:vertical"></textarea>' +
    '<p id="vid-status" style="margin:8px 0 0;font-size:12px;color:var(--muted)"></p></div>' +
    '<div class="lista">' + linhas + '</div></details>' +
    '<details><summary>áudios salvos (' + (v.audios || []).length + ')</summary><div class="cartao" style="margin-bottom:14px">' +
    '<p class="previa" style="margin:0 0 10px">O Instagram não deixa baixar o áudio. Aqui fica a referência para usar no app; se você tiver o id do áudio, ele vai junto na publicação.</p>' +
    '<div class="compor-linha" style="flex-wrap:wrap">' +
    '<input id="aud-nome" placeholder="nome do áudio" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px">' +
    '<input id="aud-link" placeholder="link do Instagram" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px">' +
    '<input id="aud-id" placeholder="id do áudio (opcional)" style="background:var(--bg);border:1px solid var(--line);border-radius:8px;color:var(--text);padding:6px">' +
    '<button id="aud-salvar" type="button">salvar</button></div>' +
    '<p id="aud-status" style="margin:8px 0 0;font-size:12px;color:var(--muted)"></p></div>' +
    '<div class="lista">' + sons + '</div></details>' +
    '<details><summary>música clássica de uso livre (' + (v.classica || []).length + ')</summary>' +
    '<div class="lista">' + classica + '</div></details>';

  document.getElementById('vit-soltar').onclick = async function () {
    const st = document.getElementById('vit-status');
    const link = document.getElementById('vit-link').value.trim();
    if (!link) { st.textContent = 'cola o link primeiro'; return; }
    if (!document.getElementById('vit-serie').value) { st.textContent = 'escolhe a série primeiro'; return; }
    st.textContent = 'mandando pro motor...';
    const r = await pedir('/painel/vitrine', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        link: link,
        categoria: document.getElementById('vit-cat').value,
        serie: document.getElementById('vit-serie').value,
        ideia: document.getElementById('vit-ideia').value
      })
    });
    const j = await r.json();
    st.textContent = j.ok ? (j.recado || 'foi') : (j.erro || 'não deu');
    if (j.ok) {
      document.getElementById('vit-link').value = '';
      document.getElementById('vit-ideia').value = '';
      setTimeout(desenhar, 5000);
    }
  };

  document.getElementById('aud-salvar').onclick = async function () {
    const st = document.getElementById('aud-status');
    const r = await pedir('/painel/audios', {
      method: 'POST', headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        nome: document.getElementById('aud-nome').value,
        link: document.getElementById('aud-link').value,
        audio_id: document.getElementById('aud-id').value
      })
    });
    const j = await r.json();
    st.textContent = j.ok ? 'salvo' : (j.erro || 'não deu');
    if (j.ok) setTimeout(desenhar, 700);
  };

  document.getElementById('vid-enviar').onclick = async function () {
    const campo = document.getElementById('vid-arquivo');
    const st = document.getElementById('vid-status');
    if (!campo.files || !campo.files[0]) { st.textContent = 'escolhe o vídeo primeiro'; return; }
    const corpo = new FormData();
    corpo.append('video', campo.files[0]);
    corpo.append('titulo', document.getElementById('vid-titulo').value);
    corpo.append('descricao', document.getElementById('vid-desc').value);
    corpo.append('tags', document.getElementById('vid-tags').value);
    corpo.append('serie', document.getElementById('vid-serie').value);
    corpo.append('ideia', document.getElementById('vid-ideia').value);
    st.textContent = 'subindo...';
    const r = await pedir('/painel/videos', { method: 'POST', body: corpo });
    const j = await r.json();
    st.textContent = j.ok ? (j.recado || 'subiu') : (j.erro || 'não deu');
    if (j.ok) setTimeout(desenhar, 900);
  };
}

async function telaSimples() {
  const [e, p] = await Promise.all([dados('emergencia'), dados('presenca')]);
  const solto = !!e.ativo;
  const desde = (p.ultima_confirmacao || '').replace('T', ' ').slice(0, 16);
  tela.innerHTML =
    cartaoDeInstalar() +
    '<h2>O botão do cachorro</h2>' +
    '<div class="cartao" style="margin-bottom:14px">' +
    '<p class="nome" style="font-size:17px;margin:0 0 4px">' +
    (solto ? 'Os cachorros estão soltos.' : 'Tudo calmo.') + '</p>' +
    '<p class="previa" style="margin:0 0 16px">' +
    (solto ? 'O sistema está publicando o aviso e pedindo informação.' : 'Última confirmação: ' + (desde || 'nenhuma')) +
    '</p>' +
    '<button class="botao-grande' + (solto ? ' calmo' : '') + '" id="botao-solta">' +
    (solto ? 'RECOLHER OS CACHORROS' : 'SOLTAR OS CACHORROS') +
    '<small>' + (solto ? 'volta ao normal e encerra a ausência' : 'avisa que você sumiu, publica e pede ajuda') + '</small></button>' +
    '<p id="simples-status" style="margin:10px 0 0;font-size:12px;color:var(--muted)"></p>' +
    '<p style="margin:8px 0 0"><a href="/painel/zap" ' +
    'style="font-size:12px;color:var(--muted)">testar o aviso no zap</a></p>' +
    '</div>';

  const st = document.getElementById('simples-status');
  document.getElementById('botao-solta').onclick = async function () {
    const corpo = { acao: solto ? 'recolher' : 'soltar' };
    if (!solto && !confirm('Soltar os cachorros agora? O sistema vai publicar que você está ausente.')) return;
    const r = await pedir('/painel/simples', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo)
    });
    const j = await r.json();
    st.textContent = j.ok ? 'feito' : (j.erro || 'não deu');
    if (j.ok) setTimeout(desenhar, 800);
  };
}

async function telaMais() {
  tela.innerHTML =
    '<h2>Tudo em ordem</h2>' +
    '<p class="dica" style="margin:-4px 0 12px">Cada assunto abre na própria tela, um de cada vez.</p>' +
    '<div class="lista">' + MODULOS.map(function (m, i) {
      return '<a class="item" data-aba="' + m[0] + '" href="#' + m[0] + '">' +
        '<span class="avatar">' + String(i + 1).padStart(2, '0') + '</span>' +
        '<span class="corpo"><span class="nome">' + m[1] + '</span>' +
        '<span class="previa">' + m[2] + '</span></span>' +
        '<span class="lado"><span class="selo">abrir</span></span></a>';
    }).join('') + '</div>';
}

async function telaEugenia() {
  const e = await dados('eugenia');
  const prox = e.proximo || {};
  const historico = (e.historico || []).slice().reverse().map(function (h) {
    return '<div class="item"><span class="corpo"><span class="nome">T' + h.temporada + ' · ep ' + h.episodio +
      ' — ' + esc(h.etapa || '') + '</span>' +
      '<span class="previa">' + esc((h.documentos || []).join(' · ')) +
      ((h.citados || []).length ? ' · público: ' + esc((h.citados || []).join(', ')) : '') + '</span></span>' +
      '<span class="lado">' + esc((h.quando || '').replace('T', ' ').slice(0, 16)) + '</span></div>';
  }).join('') || '<p class="vazio">Nenhum episódio publicado ainda.</p>';

  tela.innerHTML =
    '<div class="cartao" style="margin-bottom:14px">' +
    '<span class="rotulo">O estudo de caso da eugenia</span>' +
    '<strong style="font-size:20px">T' + esc(e.temporada) + ' · ' +
    (Number(e.episodio) > 0 ? 'ep ' + esc(e.episodio) + ' publicado' : 'ainda não começou') + '</strong>' +
    '<small>' + esc(e.temporada_titulo || '') + '</small>' +
    '<p class="previa" style="margin:10px 0 0">' +
    (e.em_ausencia ? 'Ausência ativa: a série está com a grade inteira (4 a 5 horários por dia).'
                   : 'Programação normal: um episódio por dia, às ' + esc(e.horario) + '.') + '</p></div>' +
    '<h2>Próximo episódio</h2><div class="cartao">' +
    '<span class="nome">' + esc(prox.titulo || '—') + '</span>' +
    '<p class="previa" style="margin:6px 0 0">' + esc(prox.pergunta || '') + '</p>' +
    '<p class="previa" style="margin:6px 0 0;font-size:12px;color:var(--muted)">Documentos: ' +
    esc((prox.documentos || []).join(' · ') || 'nenhum disponível') + '</p></div>' +
    '<h2>Acervo e memória</h2><div class="grade">' +
    '<div class="cartao"><span class="rotulo">Documentos no acervo</span><strong>' + esc(e.documentos_no_acervo) + '</strong></div>' +
    '<div class="cartao"><span class="rotulo">Já citados</span><strong>' + esc(e.documentos_usados) + '</strong></div>' +
    '<div class="cartao"><span class="rotulo">Episódios</span><strong>' + esc(e.episodios) + '</strong></div>' +
    '<div class="cartao"><span class="rotulo">Pendências</span><strong>' + esc(e.pendentes) + '</strong></div>' +
    '</div>' +
    '<h2>Últimos episódios</h2><div class="lista">' + historico + '</div>';
}

async function telaEmergencia() {
  const e = await dados('emergencia');
  const chaves = (e.chaves || []).map(function (c) {
    return '<div class="item"><span class="corpo"><span class="nome">' + esc(c.nome) + '</span>' +
      '<span class="previa">' + esc(c.detalhe || '') + '</span></span>' +
      '<span class="lado"><span class="selo ' + (c.ok ? 'on' : '') + '">' + (c.ok ? 'ok' : 'quebrada') + '</span></span></div>';
  }).join('');

  tela.innerHTML =
    '<div class="cartao" style="margin-bottom:14px;border-color:' + (e.ativo ? '#c0392b' : 'var(--line)') + '">' +
    '<div class="compor-linha" style="justify-content:space-between;align-items:center">' +
    '<span class="nome" style="font-size:16px">' + (e.ativo ? 'EMERGÊNCIA ATIVA' : 'Emergência desligada') + '</span>' +
    '<span class="selo ' + (e.ativo ? 'on' : '') + '">' + esc(e.desde || '—') + '</span></div>' +
    '<p class="previa" style="margin:8px 0 0">Contato: ' + esc(e.contato || '—') + ' · último aviso: ' + esc(e.ultimo_aviso || 'nenhum') + '</p>' +
    '<div class="compor-linha" style="margin-top:10px;flex-wrap:wrap">' +
    '<button class="acao" data-emerg="ativar" style="border-color:#c0392b;color:#e74c3c">LIGAR EMERGÊNCIA E PUBLICAR</button>' +
    '<button class="acao" data-emerg="publicar">publicar aviso</button>' +
    '<button class="acao" data-emerg="desativar">desligar</button>' +
    '<button class="acao" data-emerg="testar">testar chaves</button>' +
    '<button class="acao" data-emerg="reiniciar">reiniciar sistema</button></div>' +
    '<p id="emerg-status" style="margin:8px 0 0;font-size:12px;color:var(--muted)"></p></div>' +
    '<h2>O que o sistema vai dizer</h2><div class="cartao" style="margin-bottom:14px">' +
    '<p class="previa" style="white-space:pre-wrap">' + esc(e.texto || '') + '</p></div>' +
    '<h2>Chaves</h2><div class="lista" id="emerg-chaves">' + (chaves || '<p class="vazio">Toque em "testar chaves".</p>') + '</div>';

  const st = document.getElementById('emerg-status');
  const enviar = async function (corpo) {
    const r = await pedir('/painel/emergencia', {
      method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(corpo)
    });
    const j = await r.json();
    if (j.chaves) {
      document.getElementById('emerg-chaves').innerHTML = j.chaves.map(function (c) {
        return '<div class="item"><span class="corpo"><span class="nome">' + esc(c.nome) + '</span>' +
          '<span class="previa">' + esc(c.detalhe || '') + '</span></span>' +
          '<span class="lado"><span class="selo ' + (c.ok ? 'on' : '') + '">' + (c.ok ? 'ok' : 'quebrada') + '</span></span></div>';
      }).join('');
    }
    st.textContent = j.ok ? (j.reiniciados ? 'reiniciado: ' + j.reiniciados.join(', ') : 'feito') : (j.erro || 'não deu');
    if (j.ok && !j.chaves) setTimeout(desenhar, 900);
  };
  tela.querySelectorAll('button[data-emerg]').forEach(function (b) {
    b.onclick = function () {
      if (b.dataset.emerg === 'ativar' && !confirm('Ligar emergência e publicar o aviso agora?')) return;
      b.disabled = true;
      enviar({ acao: b.dataset.emerg });
    };
  });
}

function abrirTela(aba) {
  document.body.classList.add('tela-aberta');
  const alvo = document.getElementById('tela');
  alvo.setAttribute('aria-hidden', 'false');
  document.getElementById('tela-titulo').textContent = TITULO[aba] || aba;
}

function fecharTela() {
  document.body.classList.remove('tela-aberta');
  document.getElementById('tela').setAttribute('aria-hidden', 'true');
}

async function desenhar() {
  const alvo = location.hash.replace('#', '');
  if (!alvo) { fecharTela(); return; }
  const partes = alvo.split('/');
  const aba = partes[0];
  const arg = partes.slice(1).join('/');
  abrirTela(aba);
  tela.innerHTML = '<div class="esqueleto"></div>';
  tela.scrollTop = 0;
  try {
    if (aba === 'simples') return await telaSimples();
    if (aba === 'central') return await telaCentral();
    if (aba === 'conversa') return await telaConversa(decodeURIComponent(arg || ''));
    if (aba === 'conversas') return await telaConversas();
    if (aba === 'chamados') return await telaChamados();
    if (aba === 'raiox') return await telaRaiox();
    if (aba === 'laboratorio') return await telaLaboratorio();
    if (aba === 'posts') return await telaPosts();
    if (aba === 'agenda') return await telaAgenda();
    if (aba === 'guarda') return await telaGuarda();
    if (aba === 'tese') return await telaTese();
    if (aba === 'arco') return await telaArco();
    if (aba === 'videos') return await telaVideos();
    if (aba === 'presenca') return await telaPresenca();
    if (aba === 'eugenia') return await telaEugenia();
    if (aba === 'mais') return await telaMais();
    if (aba === 'emergencia') return await telaEmergencia();
    return await telaResumo();
  } catch (erro) {
    tela.innerHTML = '<p class="aviso">Não consegui carregar: ' + esc(erro.message) + '. Toca em ⟳.</p>';
  } finally {
    ligarInstalar();
    pintarCara();
  }
}

async function selos() {
  try {
    const s = await dados('resumo');
    chips(s);
    const conta = { conversas: s.pessoas, chamados: (s.fila || []).length, raiox: s.em_risco };
    document.querySelectorAll('.modulo').forEach(function (c) {
      const n = conta[c.dataset.aba];
      if (n) {
        const fita = c.querySelector('.fita');
        if (fita) fita.insertAdjacentHTML('afterbegin', '<span class="num">' + n + '</span>');
      }
    });
  } catch (e) { /* sem banco: o deck fica sem número */ }
}

document.getElementById('voltar').onclick = function () { location.hash = ''; };
document.getElementById('recarregar').onclick = function () { desenhar(); };
document.getElementById('pausar').onclick = async function () {
  const r = await pedir('/painel/pausar', { method: 'POST' });
  if (r.ok) { selos(); desenhar(); }
};
document.addEventListener('click', function (ev) {
  const atalho = ev.target.closest('[data-aba]');
  if (atalho && atalho.tagName === 'A') {
    ev.preventDefault();
    location.hash = atalho.dataset.aba;
    return;
  }
  const item = ev.target.closest('.item');
  if (item && !ev.target.closest('a,button,input,textarea,select')) item.classList.toggle('aberto');
});
document.addEventListener('keydown', function (ev) {
  if (ev.key === 'Escape' && location.hash) location.hash = '';
});
window.addEventListener('hashchange', desenhar);
setInterval(function () { pintarCara(); selos(); }, 60000);
if ('serviceWorker' in navigator) navigator.serviceWorker.register('/sw.js').catch(function () {});
selos();
pintarCara();
desenhar();
</script>
__FUNDO__
</body>
</html>
"""
