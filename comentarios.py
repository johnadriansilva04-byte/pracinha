"""Caderno de comentários: o que o público disse, separado por tipo e guardado por um tempo.

Cada comentário entra com autor, texto, origem e o tipo — pedido, informação, dúvida,
crítica, elogio ou outro. O caderno guarda os mais recentes e apaga o que passou da
validade, para o arquivo não crescer sem fim.
"""

from datetime import UTC, datetime, timedelta

import cofre

COFRE, OBJETO = "docs", "comentarios.json"
GUARDA = 1000
DIAS = 90

TIPOS = ("pedido", "informacao", "duvida", "critica", "elogio", "outro")

PISTAS = {
    "pedido": (
        "quero", "manda", "me manda", "link", "preço", "preco", "quanto", "onde compro",
        "como faço", "como faco", "cadê", "cade", "libera", "me ensina",
    ),
    "critica": (
        "errado", "mentira", "discordo", "não concordo", "nao concordo", "fake",
        "propaganda", "ruim", "mentiu", "falso",
    ),
    "informacao": (
        "aconteceu", "saiu", "notícia", "noticia", "fonte", "diz que", "segundo", "documento",
    ),
    "elogio": ("boa", "top", "melhor", "obrigado", "obrigada", "parabéns", "parabens", "amei", "show"),
    "duvida": ("?", "por que", "porque", "como", "quando", "quem", "onde"),
}


def tipo(texto: str) -> str:
    """Separa o que o público pediu do que ele informou, perguntou ou contestou."""
    baixo = (texto or "").lower()
    for nome in ("pedido", "critica", "informacao", "elogio", "duvida"):
        if any(pista in baixo for pista in PISTAS[nome]):
            return nome
    return "outro"


def _ler() -> dict:
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    if not isinstance(dados, dict):
        dados = {}
    dados.setdefault("comentarios", [])
    return dados


def _agora() -> datetime:
    return datetime.now(UTC).replace(tzinfo=None)


def _vivo(quando: str, agora: datetime) -> bool:
    try:
        instante = datetime.strptime(str(quando)[:19], "%Y-%m-%dT%H:%M:%S")
    except Exception:
        return True
    return instante >= agora - timedelta(days=DIAS)


def registrar(autor: str, texto: str, origem: str = "comentario", serie: str = "") -> dict:
    """Guarda o comentário com o tipo. O mais novo fica na frente."""
    agora = _agora()
    registro = {
        "quando": agora.strftime("%Y-%m-%dT%H:%M:%S"),
        "autor": (autor or "anônimo")[:80],
        "texto": " ".join((texto or "").split())[:500],
        "origem": (origem or "comentario")[:30],
        "serie": (serie or "")[:30],
        "tipo": tipo(texto),
    }
    dados = _ler()
    antigos = [c for c in dados.get("comentarios", []) if isinstance(c, dict) and _vivo(c.get("quando", ""), agora)]
    dados["comentarios"] = ([registro] + antigos)[:GUARDA]
    cofre.gravar(COFRE, OBJETO, dados)
    return registro


def listar(limite: int = 50) -> list[dict]:
    return [c for c in _ler().get("comentarios", []) if isinstance(c, dict)][:limite]


def resumo() -> dict:
    """Quantos comentários de cada tipo estão guardados agora."""
    contagem = {nome: 0 for nome in TIPOS}
    for item in listar(GUARDA):
        nome = item.get("tipo") or "outro"
        contagem[nome] = contagem.get(nome, 0) + 1
    return contagem
