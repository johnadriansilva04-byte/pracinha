"""Dedup por similaridade leve: paráfrase do mesmo assunto não passa.

O dedup literal (link exato, frase normalizada, começo da legenda) deixava a
mesma notícia/legenda voltar com outra redação. Aqui a comparação é por
conjunto de palavras significativas: normaliza acento/caixa/pontuação, tira
palavra vazia e reduz cada palavra a um radical grosseiro (plural, gerúndio,
particípio e vogal final), para "anuncia"/"anunciada" e "golpe"/"golpes"
caírem na mesma chave. A semelhança é o Jaccard dos dois conjuntos.

É leve de propósito: sem modelo, sem rede, sem dependência nova. Não entende
sinônimo ("carro" x "automóvel" passa) nem antônimo ("lucro" x "prejuízo" com
o resto igual pode barrar) — quem chama escolhe o limiar e a janela, e o erro
custa pular para a próxima notícia/post, nunca publicar duas vezes.
"""

import re
import unicodedata

# Palavra vazia já normalizada (sem acento, minúscula): artigo, preposição,
# pronome, auxiliar e o vocabulário de pedido/CTA que aparece em toda legenda
# e comentário — se contasse, todo post da série pareceria o mesmo assunto.
VAZIAS = frozenset(
    """
    a o as os um uma uns umas de do da dos das em no na nos nas por pelo pela
    pelos pelas para pra com sem sob sobre entre ate apos antes depois que e
    ou mas se como quando onde quem qual quais quanto quanta seu sua seus suas
    meu minha teu tua nosso nossa ele ela eles elas voce voces eu tu nos
    isso isto aquilo esse essa este esta esses essas estes estas aquele aquela
    ja nao sim tambem muito muita mais menos tao so apenas ainda agora hoje
    ontem amanha vai vao vamos foi foram era eram ser estar esta estao estava
    tem tinha ter ha havia pode podem podia deve devem quer quero querendo
    faz fazer fala falar explica explicar saber conta contar diz dizer
    video videos comenta comentar palavra direct mando manda resto
    por favor obrigado obrigada
    """.split()
)

_URL = re.compile(r"https?://\S+|www\.\S+")
_ETIQUETA = re.compile(r"[#@]\w+")
_PALAVRA = re.compile(r"[a-z0-9]+")

# Radical grosseiro: só terminações que não mudam o assunto. A ordem importa
# (particípio antes do plural, plural antes da vogal final).
_TERMINACOES = (
    "coes", "oes", "amentos", "imento", "mento", "eiros", "eiras", "eiro",
    "eira", "ando", "endo", "indo", "ados", "adas", "ado", "ada",
    "aram", "eram", "iram", "ava", "ou", "mente",
)


def _radical(palavra: str) -> str:
    if palavra.endswith("coes"):
        palavra = palavra[:-4] + "cao"
    elif palavra.endswith("oes"):
        palavra = palavra[:-3] + "ao"
    for terminacao in _TERMINACOES[2:]:
        if palavra.endswith(terminacao) and len(palavra) - len(terminacao) >= 4:
            palavra = palavra[: -len(terminacao)]
            break
    if palavra.endswith("es") and len(palavra) > 5:
        palavra = palavra[:-2]
    elif palavra.endswith("s") and len(palavra) > 4:
        palavra = palavra[:-1]
    if len(palavra) > 4 and palavra.endswith("m"):
        palavra = palavra[:-1]  # vazam/fazem -> vaza/faze, perto do singular
    if len(palavra) > 5 and palavra[-1] in "aeo":
        palavra = palavra[:-1]
    return palavra


def palavras_significativas(texto: str) -> frozenset[str]:
    """Conjunto de radicais que carregam o assunto do texto."""
    limpo = _ETIQUETA.sub(" ", _URL.sub(" ", texto or ""))
    sem_acento = "".join(
        c for c in unicodedata.normalize("NFD", limpo) if unicodedata.category(c) != "Mn"
    ).lower()
    return frozenset(
        _radical(palavra)
        for palavra in _PALAVRA.findall(sem_acento)
        if palavra not in VAZIAS and (len(palavra) >= 3 or palavra.isdigit())
    )


def similaridade(um: str, outro: str) -> float:
    """Jaccard das palavras significativas: 0 nada a ver, 1 mesmo conjunto."""
    a, b = palavras_significativas(um), palavras_significativas(outro)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def mesmo_assunto(um: str, outro: str, limiar: float = 0.5, minimo: int = 3) -> bool:
    """True se os textos tratam do mesmo assunto, mesmo com outra redação.

    Texto curto demais não barra ninguém por similaridade: com menos de
    `minimo` palavras significativas de um dos lados, quem decide é o dedup
    literal que já existia — senão legenda genérica curta bloquearia a fila.
    """
    a, b = palavras_significativas(um), palavras_significativas(outro)
    if min(len(a), len(b)) < minimo:
        return False
    return len(a & b) / len(a | b) >= limiar
