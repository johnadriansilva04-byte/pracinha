"""Música clássica de domínio público para as peças do canal.

Só entra gravação cuja licença permite uso comercial: composição em domínio
público não basta se a gravação for nova. Cada faixa carrega a licença e a fonte,
e a lista de uso nasce só com CC0/domínio público.
"""

import json
from datetime import datetime
from pathlib import Path

import httpx

PASTA = Path("musicas")
ARQUIVO = "musicas.json"
LICENCAS_LIVRES = ("dominio_publico", "cc0", "public_domain", "pdm")

CATALOGO = (
    {
        "titulo": "Claro de Lua",
        "autor": "Claude Debussy",
        "obra": "Suite bergamasque, L. 75",
        "licenca": "dominio_publico",
        "fonte": "Musopen",
        "url": "https://musopen.org/music/1235-clair-de-lune/",
        "uso": "abertura de série e peça de memória",
    },
    {
        "titulo": "Gymnopédie nº 1",
        "autor": "Erik Satie",
        "obra": "Trois Gymnopédies",
        "licenca": "dominio_publico",
        "fonte": "Musopen",
        "url": "https://musopen.org/music/1292-3-gymnopedies/",
        "uso": "intervalo comercial, fundo de leitura de documento",
    },
    {
        "titulo": "Prelúdio em Dó maior, BWV 846",
        "autor": "Johann Sebastian Bach",
        "obra": "O Cravo Bem Temperado, livro I",
        "licenca": "dominio_publico",
        "fonte": "Musopen",
        "url": "https://musopen.org/music/1204-the-well-tempered-clavier-book-1/",
        "uso": "abertura do dia e assinatura do canal",
    },
    {
        "titulo": "Noturno em Mi bemol maior, op. 9 nº 2",
        "autor": "Frédéric Chopin",
        "obra": "Três noturnos, op. 9",
        "licenca": "dominio_publico",
        "fonte": "Musopen",
        "url": "https://musopen.org/music/1076-nocturnes-op-9/",
        "uso": "fecho de episódio e pedido de informação",
    },
    {
        "titulo": "Adágio para cordas",
        "autor": "Samuel Barber",
        "obra": "Adagio for Strings, op. 11",
        "licenca": "protegida",
        "fonte": "—",
        "url": "",
        "uso": "não usar: obra ainda protegida, fica na lista só como aviso",
    },
)


def _carregar() -> list[dict]:
    try:
        with open(ARQUIVO, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
            if isinstance(dados, list) and dados:
                return dados
    except Exception:
        pass
    return [dict(item) for item in CATALOGO]


def listar(somente_livres: bool = True) -> list[dict]:
    itens = _carregar()
    if somente_livres:
        itens = [i for i in itens if (i.get("licenca") or "").lower() in LICENCAS_LIVRES]
    return itens


def pode_usar(faixa: dict) -> bool:
    return (faixa.get("licenca") or "").lower() in LICENCAS_LIVRES


def escolher(indice: int = 0) -> dict | None:
    itens = listar()
    return itens[indice % len(itens)] if itens else None


def faixa_do_slot(hora: str = "") -> dict | None:
    """A faixa do intervalo: roda em ordem, mudando a cada dia."""
    itens = listar()
    if not itens:
        return None
    dia = datetime.now().timetuple().tm_yday
    return itens[(dia + len(hora)) % len(itens)]


def _slug(texto: str) -> str:
    limpo = "".join(c if c.isalnum() else "-" for c in texto.lower())
    return "-".join(parte for parte in limpo.split("-") if parte)


def arquivo_local(faixa: dict | None) -> Path | None:
    """O arquivo baixado, se já estiver na pasta de músicas."""
    if not faixa:
        return None
    alvo = PASTA / (faixa.get("arquivo") or f"{_slug(faixa['titulo'])}.mp3")
    return alvo if alvo.exists() else None


def baixar(faixa: dict, destino: Path | None = None) -> Path | None:
    """Baixa quando a fonte entrega link direto e a licença permite."""
    if not faixa or not pode_usar(faixa) or not faixa.get("url", "").endswith((".mp3", ".ogg", ".flac")):
        return None
    destino = destino or PASTA / f"{_slug(faixa['titulo'])}.mp3"
    destino.parent.mkdir(parents=True, exist_ok=True)
    try:
        with httpx.stream("GET", faixa["url"], timeout=120, follow_redirects=True) as resposta:
            if resposta.status_code >= 300:
                return None
            with open(destino, "wb") as arquivo:
                for pedaco in resposta.iter_bytes():
                    arquivo.write(pedaco)
    except Exception:
        return None
    return destino


USO = Path("musicas-uso.json")


def _proxima_faixa() -> dict | None:
    """Rodízio: cada peça pega a faixa seguinte, para a abertura nunca repetir."""
    itens = [i for i in listar() if arquivo_local(i)]
    if not itens:
        return None
    try:
        ultimo = int(json.loads(USO.read_text(encoding="utf-8")).get("ultimo", -1))
    except Exception:
        ultimo = -1
    escolhida = itens[(ultimo + 1) % len(itens)]
    try:
        USO.write_text(json.dumps({"ultimo": (ultimo + 1) % len(itens)}), encoding="utf-8")
    except OSError:
        pass
    return escolhida


CONSULTA = (
    'collection:78rpm AND (subject:"Brazil" OR subject:"samba" OR subject:"choro" '
    'OR subject:"modinha" OR subject:"baiao") AND date:[1900-01-01 TO 1928-12-31]'
)


def repor(quantidade: int = 3) -> int:
    """Baixa faixas novas para a abertura nunca repetir: o acervo cresce sozinho."""
    import random

    conhecidos = {i.get("fonte", "") for i in _carregar()}
    try:
        busca = httpx.get(
            "https://archive.org/advancedsearch.php",
            params={"q": CONSULTA, "fl[]": ["identifier", "title", "date"],
                    "rows": 40, "output": "json"},
            timeout=15,
        ).json()
    except Exception as exc:
        print(f"[musica] busca no archive falhou: {exc}", flush=True)
        return 0
    candidatos = [d for d in busca.get("response", {}).get("docs", [])
                  if f"Internet Archive · {d['identifier']}" not in conhecidos]
    random.shuffle(candidatos)
    novos = 0
    itens = _carregar()
    for doc in candidatos:
        if novos >= quantidade:
            break
        try:
            meta = httpx.get(f"https://archive.org/metadata/{doc['identifier']}", timeout=15).json()
        except Exception as exc:
            print(f"[musica] metadata {doc.get('identifier')} falhou, próximo: {exc}", flush=True)
            continue
        licenca = ((meta.get("metadata") or {}).get("licenseurl") or "")
        if "publicdomain" not in licenca:
            continue  # só entra gravação liberada para uso comercial
        audios = [f for f in meta.get("files", []) if f.get("name", "").endswith(".mp3")]
        if not audios:
            continue
        arquivo = audios[0]["name"]
        titulo = " ".join(str(meta["metadata"].get("title") or doc["identifier"]).split())[:60]
        faixa = {
            "titulo": titulo,
            "autor": "gravação brasileira de 78 rpm",
            "obra": str(meta["metadata"].get("date") or doc.get("date") or "")[:4],
            "licenca": "dominio_publico",
            "fonte": f"Internet Archive · {doc['identifier']}",
            "url": f"https://archive.org/download/{doc['identifier']}/{arquivo}",
            "uso": "abertura e fecho das peças, baixa por baixo da fala",
            "arquivo": f"{_slug(titulo)}.mp3",
        }
        destino = baixar(faixa)
        if not destino:
            continue
        itens.append(faixa)
        novos += 1
    if novos:
        try:
            Path(ARQUIVO).write_text(json.dumps(itens, ensure_ascii=False, indent=1), encoding="utf-8")
        except OSError:
            pass
        print(f"[musica] {novos} faixa(s) nova(s) no acervo", flush=True)
    return novos


def contexto() -> str:
    itens = listar()
    if not itens:
        return ""
    linhas = [f"- {i['titulo']} ({i['autor']}) · {i['uso']}" for i in itens]
    return (
        "MÚSICA CLÁSSICA DE USO LIVRE (domínio público; cite a faixa, nunca invente "
        "título nem autor):\n" + "\n".join(linhas)
    )
