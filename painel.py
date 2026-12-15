"""Painel unico: conversas do bot, raio-x do cidadao e numeros do laboratorio."""

import html
import os

import httpx

import pesquisa
import seguranca

LAB_URL = "https://pracinha-lab.vercel.app"
TABELAS_LAB = ("documentos", "leituras", "sessoes", "esteiras", "contas")


def _h(valor) -> str:
    return html.escape(str(valor))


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


async def _contar(tabela: str) -> int:
    chaves = _chaves()
    if chaves is None:
        return 0
    url, headers = chaves
    try:
        async with httpx.AsyncClient(timeout=8) as http:
            resposta = await http.get(
                f"{url}/rest/v1/{tabela}",
                params={"select": "id", "limit": "1"},
                headers={**headers, "Prefer": "count=exact", "Range-Unit": "items", "Range": "0-0"},
            )
        faixa = resposta.headers.get("content-range", "")
        return int(faixa.split("/")[-1]) if "/" in faixa else 0
    except Exception:
        return 0


async def _funil() -> dict[str, float]:
    """Quantas conversas viram pedido de preço e quantas viram compra."""
    leads = await _contar("leads")
    compras = await _contar("compras")
    linhas = await _linhas("compras", {"select": "valor", "limit": "1000"}) or []
    receita = 0.0
    for linha in linhas:
        try:
            receita += float(linha.get("valor") or 0)
        except (TypeError, ValueError):
            continue
    conversao = round(100 * compras / leads) if leads else 0
    return {"leads": leads, "compras": compras, "receita": receita, "conversao": conversao}


async def _conversas(limite: int = 40) -> list[dict]:
    linhas = await _linhas(
        "mensagens",
        {"select": "quando,plataforma,pessoa,direcao,texto", "order": "quando.desc", "limit": str(limite)},
    )
    return linhas or []


async def _raio_x() -> list[dict]:
    linhas = await _linhas("pesquisa", {"select": "quando,pessoa,pergunta,resposta,risco", "order": "quando.asc"})
    return pesquisa.ler() if linhas is None else linhas


async def _laboratorio() -> dict[str, int]:
    return {tabela: await _contar(tabela) for tabela in TABELAS_LAB}


def _cartao(titulo: str, valor, detalhe: str = "") -> str:
    return (
        f'<div class="cartao"><span class="rotulo">{_h(titulo)}</span>'
        f'<strong>{_h(valor)}</strong><small>{_h(detalhe)}</small></div>'
    )


def _tabela_conversas(linhas: list[dict]) -> str:
    if not linhas:
        return '<p class="vazio">Nenhuma mensagem registrada ainda.</p>'
    corpo = "".join(
        f"<tr class=\"{'entrada' if linha.get('direcao') == 'entrada' else 'saida'}\">"
        f"<td>{_h(str(linha.get('quando', ''))[11:16])}</td>"
        f"<td>{_h(linha.get('pessoa', ''))}</td>"
        f"<td>{_h(linha.get('plataforma', ''))}</td>"
        f"<td>{'← recebeu' if linha.get('direcao') == 'entrada' else '→ respondeu'}</td>"
        f"<td>{_h((linha.get('texto') or '')[:220])}</td></tr>"
        for linha in linhas
    )
    return (
        "<table><thead><tr><th>hora</th><th>pessoa</th><th>canal</th><th>sentido</th><th>texto</th></tr></thead>"
        f"<tbody>{corpo}</tbody></table>"
    )


def _tabela_raio_x(registros: list[dict]) -> str:
    resumo = pesquisa.resumo(registros)
    if not registros:
        return '<p class="vazio">Ninguém respondeu o raio-x ainda.</p>'
    corpo = "".join(
        f"<tr><td>{_h(linha['pergunta'])}</td><td>{linha['respostas']}</td>"
        f"<td>{linha['riscos']}</td><td>{linha['percentual']}%</td></tr>"
        for linha in resumo
    )
    return (
        "<table><thead><tr><th>pergunta</th><th>respostas</th><th>em risco</th><th>%</th></tr></thead>"
        f"<tbody>{corpo}</tbody></table>"
    )


def _bloco_laboratorio(numeros: dict[str, int]) -> str:
    cartoes = "".join(_cartao(tabela, numero, "registros") for tabela, numero in numeros.items())
    return f'<div class="grade">{cartoes}</div>'


def _pagina(corpo: str) -> str:
    return f"""<!doctype html>
<html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>Painel do Pracinha</title>
<style>
:root {{ color-scheme: dark; }}
* {{ box-sizing: border-box; }}
body {{ margin: 0; padding: 24px; font-family: system-ui, -apple-system, sans-serif;
        background: #0f1216; color: #e8eaed; }}
h1 {{ font-size: 22px; margin: 0 0 4px; }}
h2 {{ font-size: 15px; text-transform: uppercase; letter-spacing: .08em; color: #9aa4b2;
      margin: 32px 0 12px; }}
p.sub {{ color: #9aa4b2; margin: 0 0 24px; font-size: 14px; }}
.grade {{ display: grid; gap: 12px; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); }}
.cartao {{ background: #171c22; border: 1px solid #232a33; border-radius: 10px; padding: 14px; }}
.cartao .rotulo {{ display: block; font-size: 12px; color: #9aa4b2; text-transform: uppercase; }}
.cartao strong {{ display: block; font-size: 26px; margin: 6px 0 2px; }}
.cartao small {{ color: #6f7a89; font-size: 12px; }}
table {{ width: 100%; border-collapse: collapse; font-size: 13px; background: #171c22;
         border: 1px solid #232a33; border-radius: 10px; overflow: hidden; }}
th, td {{ text-align: left; padding: 8px 10px; border-bottom: 1px solid #232a33; vertical-align: top; }}
th {{ font-size: 11px; text-transform: uppercase; color: #9aa4b2; background: #131820; }}
tr:last-child td {{ border-bottom: none; }}
tr.entrada td:nth-child(4) {{ color: #7cc4ff; }}
tr.saida td:nth-child(4) {{ color: #8be28b; }}
.vazio {{ color: #6f7a89; font-size: 13px; }}
iframe {{ width: 100%; height: 520px; border: 1px solid #232a33; border-radius: 10px; background: #fff; }}
a {{ color: #7cc4ff; }}
</style></head><body>
<h1>Painel do Pracinha</h1>
<p class="sub">Conversas do bot, raio-x do cidadão e números do laboratório.</p>
{corpo}
</body></html>"""


async def render() -> str:
    conversas = await _conversas()
    raio_x = await _raio_x()
    numeros = await _laboratorio()
    funil = await _funil()

    total_respostas = len(raio_x)
    em_risco = sum(1 for linha in raio_x if linha.get("risco"))
    entradas = sum(1 for linha in conversas if linha.get("direcao") == "entrada")
    cartoes = "".join(
        [
            _cartao("mensagens recentes", len(conversas), f"{entradas} recebidas"),
            _cartao("respostas do raio-x", total_respostas, "guardadas no banco"),
            _cartao("em risco", em_risco, f"{round(100 * em_risco / total_respostas) if total_respostas else 0}% dos que responderam"),
            _cartao("termômetro", pesquisa.termometro(raio_x)["estado"], "do cidadão"),
            _cartao("pediram preço", funil["leads"], "leads registrados"),
            _cartao("compraram", funil["compras"], f"{funil['conversao']}% dos que pediram"),
            _cartao("receita", f"R$ {funil['receita']:.2f}".replace(".", ","), "manual analítico"),
        ]
    )

    corpo = (
        f'<h2>Resumo</h2><div class="grade">{cartoes}</div>'
        f"<h2>Conversas</h2>{_tabela_conversas(conversas)}"
        f"<h2>Raio-x do cidadão</h2>{_tabela_raio_x(raio_x)}"
        f'<h2>Laboratório</h2>{_bloco_laboratorio(numeros)}'
        f'<h2>Motor de pesquisa</h2><iframe src="{_h(LAB_URL)}" title="Laboratório"></iframe>'
        f'<p class="vazio">Abrir em outra aba: <a href="{_h(LAB_URL)}" target="_blank">{_h(LAB_URL)}</a></p>'
    )
    return _pagina(corpo)
