"""Cinema de Arquivo: uma temporada de cortes de filmes brasileiros em domínio público.

A temporada é numerada e tem fio: cada episódio puxa o anterior. O sistema guarda
qual episódio já foi para a fila, então não sai dois episódios diferentes no mesmo
dia nem repete filme.

Só entra no catálogo o que tem acervo e direito conferidos: os filmes do INCE
(Instituto Nacional de Cinema Educativo) vêm com marca de domínio público.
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
        "id": "modulo-19-orchidas-1937-ince",
        "titulo": "Orquídeas",
        "ano": 1937,
        "acervo": "INCE",
        "direito": "Marca de domínio público (Creative Commons)",
        "gancho": "Depois do microscópio, a câmera foi para o que só nascia aqui.",
        "fato": "Orquídea brasileira virou aula filmada para escola de todo o país.",
        "dica": "Quando o país filma a própria flora, ele diz o que considera riqueza.",
    },
    {
        "id": "modulo-19-victoria-regia-1937-ince",
        "titulo": "Vitória-Régia",
        "ano": 1937,
        "acervo": "INCE",
        "direito": "Marca de domínio público (Creative Commons)",
        "gancho": "A planta-símbolo da Amazônia entrou na tela como orgulho nacional.",
        "fato": "O filme mostra a vitória-régia como prova de que o Brasil tinha ciência própria.",
        "dica": "Arquivo também é propaganda: escolher o que filmar já é escolher o que exaltar.",
    },
    {
        "id": "modulo-19-flores-do-campo-1943-ince",
        "titulo": "Flores do Campo",
        "ano": 1943,
        "acervo": "INCE",
        "direito": "Marca de domínio público (Creative Commons)",
        "gancho": "Da estufa para o campo: a câmera saiu da cidade para ver quem planta.",
        "fato": "Em 1943 o cinema educativo mostrava o trabalho rural como espetáculo.",
        "dica": "Quem aparece no filme e quem segura a câmera contam histórias diferentes.",
    },
    {
        "id": "modulo-19-jornada-kamayura-1962-ince",
        "titulo": "Jornada Kamayurá",
        "ano": 1966,
        "acervo": "INCE",
        "direito": "Marca de domínio público (Creative Commons)",
        "gancho": "Fechando a temporada, o país filmou o outro: o indígena como personagem.",
        "fato": "O filme sobre os Kamayurá é de 1966, quando o INCE já filmava há trinta anos.",
        "dica": "Arquivo é prova, mas também é ponto de vista: pergunte quem filmou e para quem.",
    },
)

# O fio da temporada: cada episódio continua o anterior.
FIOS = {
    1: "Episódio 1: o país descobre que pode filmar o que ninguém vê a olho nu.",
    2: "No episódio passado, a câmera olhou o microscópico. Agora olha o que nasce no Brasil.",
    3: "No episódio passado, a orquídea virou aula. Hoje a planta é maior: é a Amazônia na tela.",
    4: "No episódio passado, a câmera estava na água. Agora ela vai ao campo, ver quem planta.",
    5: "No episódio passado, o campo virou espetáculo. No último, o país filma o próprio povo.",
}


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


def temporada() -> list[dict]:
    """A temporada inteira, na ordem: episódio, filme e o fio que liga ao anterior."""
    return [
        {"episodio": numero, "filme": filme, "fio": FIOS.get(numero, "")}
        for numero, filme in enumerate(FILMES, start=1)
    ]


def proximo_episodio() -> dict | None:
    """Próximo episódio que ainda não foi para a fila."""
    feitos = set(_ler().get("episodios") or [])
    for passo in temporada():
        if passo["episodio"] not in feitos:
            return passo
    return None


def marcar_episodio(numero: int) -> None:
    dados = _ler()
    feitos = [n for n in (dados.get("episodios") or []) if n != numero]
    feitos.append(numero)
    dados["episodios"] = sorted(feitos)
    dados["usados"] = [f["id"] for f in FILMES if f["id"] in {t["filme"]["id"] for t in temporada() if t["episodio"] in dados["episodios"]}]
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


def legenda(filme: dict, episodio: int, cta: str, fio: str = "") -> str:
    corpo = "\n".join(
        parte
        for parte in (
            fio or f"Episódio {episodio} do Cinema de Arquivo.",
            f"{filme['titulo']} ({filme['ano']}, acervo {filme['acervo']}). {filme['gancho']}",
            filme["fato"],
            filme["dica"],
        )
        if parte
    )
    return f"{corpo}\n\n{cta}" if cta else corpo
