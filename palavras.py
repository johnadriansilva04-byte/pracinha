"""Palavras que levam a pessoa para dentro do fluxo certo."""

import unicodedata

ZENODO = "https://zenodo.org/records/24577717"

GATILHOS = (
    ("brio", ("brio", "brioooo", "brioo", "brio tanto faz")),
    ("seguranca", ("seguranca", "raio x", "raio-x", "exposicao", "to vazando", "me testa")),
    ("curso", ("curso", "quero", "hackers", "hackers do bem", "link")),
    ("metodo", ("metodo", "kit")),
    ("pesquisa", ("pesquisa", "artigo", "artigos", "dossie", "zenodo")),
)


def _normaliza(texto: str) -> str:
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", texto or "") if unicodedata.category(c) != "Mn"
    )
    return " ".join(sem_acento.lower().replace("?", " ").replace("!", " ").split())


def fluxo(texto: str) -> str | None:
    baixo = _normaliza(texto)
    if not baixo:
        return None
    for nome, gatilhos in GATILHOS:
        if any(gatilho == baixo or gatilho in baixo.split() or baixo.startswith(gatilho + " ") for gatilho in gatilhos):
            return nome
    return None


PUBLICO = {
    "brio": "Brio se testa no direct. Te chamei lá.",
    "seguranca": "Fiz uma pergunta de segurança pra você no direct.",
    "curso": "O link do curso grátis do governo tá no seu direct.",
    "metodo": "Te mandei o método no direct.",
    "pesquisa": "Os artigos estão no seu direct.",
}
