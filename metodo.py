"""O manual do Método Pracinha em 11 seções, cada uma no seu botão.

O direct não recebe paredão de texto: a pessoa escolhe a seção e recebe só aquele
pedaço. Duas opções por tela, com botão de avançar.

O método NÃO são as 11 seções: seção é a forma de entregar o manual no direct. O
método é o aplicativo, a metodologia e a fórmula A + B¹/Bₙ = D, juntos. Quem
descreve o método como "onze passos" está errado.
"""

import os

DEFINICAO = (
    "O Método Pracinha é o aplicativo, a metodologia e a fórmula, juntos: um modelo lógico que "
    "organiza a trajetória institucional de uma pessoa de forma documental, cronológica, argumentativa "
    "e rastreável, para responder em que ponto exato o direito deixou de ser considerado."
)

FORMULA = "A + B¹/Bₙ = D"

CAMPOS = (
    ("A", "realidade factual", "acontecimentos, documentos, registros e elementos concretos da situação"),
    ("B¹", "tese do cidadão", "interpretação, argumentos, requerimentos e fundamentos apresentados sobre A"),
    ("B₂", "tese do Estado", "interpretação, fundamentos e posicionamentos da instituição sobre a mesma A"),
    ("D", "decisão institucional", "resultado produzido pela autoridade após o confronto das teses"),
)

COMANDOS = (
    {
        "n": 1,
        "titulo": "O que é o método",
        "texto": (
            "Um modelo lógico que organiza a trajetória institucional de uma pessoa de forma documental, "
            "cronológica, argumentativa e rastreável. Responde à pergunta que quase ninguém consegue "
            "formular: em que ponto exato o direito deixou de ser considerado? É o aplicativo, a "
            "metodologia e a fórmula, juntos."
        ),
    },
    {
        "n": 2,
        "titulo": "A fórmula",
        "texto": (
            f"{FORMULA}. A é a realidade factual: documentos e registros. B¹ é a tese do cidadão. "
            "B₂ é a tese do Estado sobre a mesma A. D é a decisão institucional. A barra é o confronto, "
            "não divisão aritmética."
        ),
    },
    {
        "n": 3,
        "titulo": "Regras de numeração",
        "texto": (
            "Os Bs são pares sequenciais: B¹ contra B₂, B³ contra B₄, B⁵ contra B₆. O ímpar (cidadão) fica "
            "sempre em cima e o par (Estado) sempre embaixo, porque todo poder emana do povo: o cidadão é o "
            "fim, o Estado é o instrumento."
        ),
    },
    {
        "n": 4,
        "titulo": "Admissibilidade de A",
        "texto": (
            "A é o direito que todo mundo tem no dia a dia e que qualquer um reconhece como real — menos o "
            "cidadão a quem ele é negado. Serve: nome em cartório, data de nascimento, boletim de ocorrência, "
            "artigo da Constituição, cláusula escrita em acordo. Não serve: intenção, vontade por trás de uma "
            "omissão, expectativa. Se A depende de interpretação, não é A."
        ),
    },
    {
        "n": 5,
        "titulo": "Os dois modos",
        "texto": (
            "Modo direto (preditivo): parte de A e projeta B¹, B₂ e os cenários de D — ofensivo, quando o "
            "cidadão reivindica; defensivo, quando se protege. Modo inverso (engenharia reversa): parte de D "
            "e volta às teses para achar o que foi apresentado e não enfrentado. A lacuna vira o próximo B¹."
        ),
    },
    {
        "n": 6,
        "titulo": "O ciclo cumulativo",
        "texto": (
            "Preditivo, decisão, engenharia reversa, recurso, novo preditivo. Cada decisão entra no histórico "
            "da etapa seguinte: nada é apagado e o caso nunca é reconstruído do zero."
        ),
    },
    {
        "n": 7,
        "titulo": "O filtro de fracionamento",
        "texto": (
            "A demanda é recortada em processos isolados por órgãos diferentes. Separar o erro de identidade "
            "da falha de assistência dilui a responsabilidade e impede que a exclusão seja vista como um todo. "
            "Reconhecer o fracionamento é o que permite somar o que o Estado trata separado."
        ),
    },
    {
        "n": 8,
        "titulo": "Os limites declarados",
        "texto": (
            "É estudo qualitativo: não generaliza estatisticamente. Não pressupõe intenção subjetiva dos "
            "agentes: mede a eficácia do sistema em produzir o resultado. Não substitui advogado nem parecer "
            "jurídico."
        ),
    },
    {
        "n": 9,
        "titulo": "O checklist de uso",
        "texto": (
            "Qual é o direito que qualquer um reconhece como real? Qual documento primário prova? O A é "
            "incontroverso? Qual é a tese do cidadão, em uma frase? Qual documento a sustenta? Qual foi a "
            "tese do Estado? Ele enfrentou cada ponto? Qual foi a decisão? O que ela deixou de enfrentar? "
            "O caso foi fracionado em órgãos diferentes?"
        ),
    },
    {
        "n": 10,
        "titulo": "O modelo de dossiê",
        "texto": (
            "Quatro colunas — A, B¹, B₂, D — e uma linha por confronto. O ímpar sempre em cima do par: na "
            "prática, B¹ na coluna à esquerda de B₂."
        ),
    },
    {
        "n": 11,
        "titulo": "Os artigos",
        "texto": (
            "Os artigos que sustentam o método estão publicados com DOI no Zenodo: a eugenia burocrática, "
            "a dor de peticionar e O Método Pracinha, uma fórmula de auditoria da confrontação entre teses. "
            "Estão abertos: leia antes de aceitar o que eu digo."
        ),
    },
)

POR_TELA = 2


def total() -> int:
    return len(COMANDOS)


def comando(n: int) -> dict | None:
    for item in COMANDOS:
        if item["n"] == int(n):
            return item
    return None


def _link_manual() -> str:
    return (os.environ.get("OFFER_KIT_LINK") or "").strip()


def paginas() -> int:
    return (total() + POR_TELA - 1) // POR_TELA


def pagina(indice: int = 0) -> tuple[str, list[tuple[str, str]]]:
    """Duas opções por tela, mais o botão de avançar. Nunca mais de três botões."""
    indice = max(0, min(int(indice), paginas() - 1))
    inicio = indice * POR_TELA
    pedaco = COMANDOS[inicio : inicio + POR_TELA]
    texto = (
        f"O manual do Método Pracinha tem {total()} seções. Este é o {inicio + 1} de {total()}.\n"
        "Escolhe uma que eu explico em duas linhas:"
    )
    botoes = [(item["titulo"], f"met:{item['n']}") for item in pedaco]
    if indice + 1 < paginas():
        botoes.append(("Mais seções", f"met:pag:{indice + 1}"))
    else:
        botoes.append(("Do começo", "met:pag:0"))
    return texto, botoes


def resposta(n: int) -> tuple[str, list[tuple[str, str]]] | None:
    item = comando(n)
    if item is None:
        return None
    texto = f"Seção {item['n']} · {item['titulo']}\n\n{item['texto']}"
    botoes = [("Próxima seção", f"met:{item['n'] + 1 if item['n'] < total() else 1}")]
    link = _link_manual()
    if link:
        botoes.append(("Quero o manual", link))
    botoes.append(("Ver todas", "met:pag:0"))
    return texto, botoes[:3]


def resumo_para_comercial() -> str:
    return (
        "O Método Pracinha é o aplicativo, a metodologia e a fórmula A + B¹/Bₙ = D: "
        "em que ponto exato o direito deixou de ser considerado."
    )


def para_prompt() -> str:
    """Bloco para o prompt: o que o método é, com todas as letras, para o modelo não inventar."""
    campos = "\n".join(f"- {sigla} ({nome}): {texto}" for sigla, nome, texto in CAMPOS)
    return (
        "O QUE É O MÉTODO PRACINHA (definição do autor, não invente outra):\n"
        f"{DEFINICAO}\n"
        f"Fórmula: {FORMULA} — a barra é o confronto entre as teses, não uma divisão.\n"
        f"{campos}\n"
        "Nunca chame o método de \"onze passos\" nem de \"onze comandos\": as onze seções são só a forma "
        "de entregar o manual no direct. O método é o aplicativo, a metodologia e a fórmula.\n"
        "Limites: é estudo qualitativo, não mede intenção dos agentes e não substitui advogado."
    )
