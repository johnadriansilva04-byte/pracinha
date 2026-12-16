"""Cinema de arquivo: cortes de filmes brasileiros em domínio público.

Só entra no catálogo o que tem acervo e situação de direito conferidos: os filmes do
INCE (Instituto Nacional de Cinema Educativo) vêm com marca de domínio público, e os
cinejornais do DIP são peça de governo, sem direito reservado.
"""

import json
import os
import uuid
from pathlib import Path

import httpx

COFRE, OBJETO = "docs", "cinema.json"
ACERVO = "https://archive.org"

FILMES = (
    {
        "id": "modulo-19-aranhas-1938-ince-mudo",
        "titulo": "Aranhas",
        "ano": 1938,
        "acervo": "INCE",
        "direito": "Marca de domínio público (Creative Commons)",
        "gancho": "O Brasil de 1938 aprendia ciência no cinema antes da televisão.",
        "fato": "O INCE levava filmes científicos às escolas por caminhão, sem som.",
        "dica": "Documentário antigo é prova do que o país ensinava — e do que calava.",
    },
    {
        "id": "miocardio-em-cultura-mudo-ince-1942",
        "titulo": "Miocárdio em Cultura",
        "ano": 1942,
        "acervo": "INCE",
        "direito": "Marca de domínio público (Creative Commons)",
        "gancho": "Em 1942 o coração batia na tela para ensinar biologia.",
        "fato": "O filme é mudo: a explicação vinha do professor ao lado do projetor.",
        "dica": "Ciência filmada no Brasil tem mais de oitenta anos de arquivo.",
    },
    {
        "id": "cine-jornal-brasileiro.-v.-2-n.-112",
        "titulo": "Cine Jornal Brasileiro nº 112",
        "ano": 1942,
        "acervo": "DIP",
        "direito": "Cinejornal oficial, peça de governo sem direito reservado",
        "gancho": "Antes do telejornal, a notícia chegava em cinejornal.",
        "fato": "O Cine Jornal Brasileiro rodava nos cinemas antes do filme principal.",
        "dica": "Quem controlava o noticiário controlava o que o país achava que era novo.",
    },
)


def _chave() -> tuple[str, str]:
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    chave = (os.environ.get("SUPABASE_KEY") or "").strip()
    return url, chave


def _ler() -> dict:
    url, chave = _chave()
    if not (url and chave):
        return {}
    try:
        resposta = httpx.get(
            f"{url}/storage/v1/object/{COFRE}/{OBJETO}",
            headers={"apikey": chave, "Authorization": f"Bearer {chave}"},
            params={"t": uuid.uuid4().hex},
            timeout=15,
        )
        if resposta.status_code == 200:
            dados = resposta.json()
            return dados if isinstance(dados, dict) else {}
    except Exception:
        pass
    return {}


def _gravar(dados: dict) -> None:
    url, chave = _chave()
    if not (url and chave):
        return
    try:
        httpx.post(
            f"{url}/storage/v1/object/{COFRE}/{OBJETO}",
            headers={
                "apikey": chave,
                "Authorization": f"Bearer {chave}",
                "Content-Type": "application/json",
                "x-upsert": "true",
            },
            content=json.dumps(dados).encode(),
            timeout=15,
        )
    except Exception:
        pass


def escolher() -> dict:
    """Próximo filme do catálogo, sem repetir enquanto houver inédito."""
    usados = list(_ler().get("usados") or [])
    for filme in FILMES:
        if filme["id"] not in usados:
            return filme
    return FILMES[0]


def marcar_usado(filme: dict) -> None:
    dados = _ler()
    usados = [i for i in (dados.get("usados") or []) if i != filme["id"]]
    usados.append(filme["id"])
    dados["usados"] = usados[-len(FILMES) :]
    _gravar(dados)


def arquivo(filme: dict) -> str:
    """URL direta do mp4 dentro do acervo do archive.org."""
    with httpx.Client(timeout=30) as http:
        meta = http.get(f"{ACERVO}/metadata/{filme['id']}").json()
    for item in meta.get("files") or []:
        nome = item.get("name") or ""
        if nome.lower().endswith(".mp4") and not nome.endswith(".ia.mp4"):
            return f"{ACERVO}/download/{filme['id']}/{nome.replace(' ', '%20')}"
    raise RuntimeError(f"o acervo não tem mp4 para {filme['id']}")


def baixar(filme: dict, destino: Path) -> Path:
    destino.parent.mkdir(parents=True, exist_ok=True)
    with httpx.stream("GET", arquivo(filme), timeout=300, follow_redirects=True) as resposta:
        resposta.raise_for_status()
        with destino.open("wb") as saida:
            for pedaco in resposta.iter_bytes(1 << 20):
                saida.write(pedaco)
    return destino


def pergunta(filme: dict) -> str:
    return f"Você sabia que o Brasil de {filme['ano']} já filmava {filme['titulo'].lower()}?"


def legenda(filme: dict, episodio: int, cta: str) -> str:
    corpo = "\n".join(
        parte
        for parte in (
            f"Episódio {episodio} do Cinema de Arquivo: {filme['titulo']} ({filme['ano']}, acervo {filme['acervo']}).",
            filme["gancho"],
            filme["fato"],
            filme["dica"],
        )
        if parte
    )
    return f"{corpo}\n\n{cta}" if cta else corpo
