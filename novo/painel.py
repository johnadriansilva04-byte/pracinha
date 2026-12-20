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
    return None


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
        ver = (f'<a href="{_esc(video)}">ver vídeo</a>'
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
    card_erro = (f'<section class="card erro"><h2>Último erro</h2>'
                 f'<p>{_esc(erro)}</p></section>' if erro else "")
    personagem = f'<div class="personagem">{svg}</div>' if svg else ""

    return f"""<!DOCTYPE html>
<html lang="pt-BR">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<meta http-equiv="refresh" content="60">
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
<div class="meta">{len(fila)} vídeos prontos na fila ·
última volta {_esc(_quando(estado.get("ultima_volta")) or "—")}</div>
</div>
</header>

<section class="card proximo">
<h2>PRÓXIMO VÍDEO</h2>
<span class="quando">{_esc(proxima.get("nome") or "—")} ·
{_esc(_quando(proxima.get("quando")))}</span>
<b>{_esc(tema_proximo)}</b>
{thumb_proximo}
</section>

{card_erro}

<section class="card">
<h2>GRADE FIXA · 7 VÍDEOS POR DIA</h2>
{grade}
</section>

<details class="card">
<summary>FILA PRONTA ({len(fila)})</summary>
<ul>{lista_fila}</ul>
</details>

<div class="acoes">
<a href="/">Atualizar</a>
<a href="/healthz">Saúde</a>
<a href="/estado">Estado</a>
</div>
<footer>Atualiza sozinho a cada minuto. Quem produz e publica é a
máquina do dono; este painel só mostra.</footer>
</main>
</body>
</html>
"""
