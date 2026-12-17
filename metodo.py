"""O manual do Método Pracinha em 11 seções, cada uma no seu botão.

O direct não recebe paredão de texto: a pessoa escolhe a seção e recebe só aquele
pedaço. Duas opções por tela, com botão de avançar.

O método NÃO são as 11 seções: seção é a forma de entregar o manual no direct. O
método é o aplicativo, a metodologia e a fórmula A + B¹/Bₙ = D, juntos. Quem
descreve o método como "onze passos" está errado.
"""

import os

DEFINICAO = (
    "O Método Pracinha é o aplicativo, a metodologia e a fórmula, juntos: um modelo lógico, genérico, "
    "que organiza de forma documental, cronológica, argumentativa e rastreável qualquer confronto entre "
    "teses sobre um mesmo fato, para responder em que ponto exato a decisão deixou de considerar o fato."
)

APLICACOES = (
    "direito e petição (é uma aplicação, não a definição)",
    "plano de saúde que nega cobertura",
    "banco que cobra o que não foi contratado",
    "escola que reprova sem laudo",
    "condomínio, família, empresa, órgão público",
)

FORMULA = "A + B¹/Bₙ = D"

CAMPOS = (
    ("A", "realidade factual", "o fato que qualquer um reconhece como real, provado por documento: certidão, "
                               "nota, laudo, contrato, print com data, foto com hora"),
    ("B¹", "tese de quem reivindica", "interpretação, argumentos, pedidos e fundamentos apresentados sobre A"),
    ("B₂", "tese de quem contesta ou decide", "interpretação, fundamentos e posicionamentos da outra parte "
                                              "sobre a mesma A"),
    ("D", "decisão", "resultado produzido por quem tinha o poder de decidir, depois do confronto das teses"),
)

COMANDOS = (
    {
        "n": 1,
        "titulo": "O que é o método",
        "texto": (
            "Um modelo lógico, genérico, que organiza qualquer confronto entre teses sobre um mesmo fato, "
            "de forma documental, cronológica, argumentativa e rastreável. Responde à pergunta que quase "
            "ninguém consegue formular: em que ponto exato a decisão deixou de considerar o fato? É o "
            "aplicativo, a metodologia e a fórmula, juntos — e serve a qualquer caso, não só ao direito."
        ),
    },
    {
        "n": 2,
        "titulo": "A fórmula",
        "texto": (
            f"{FORMULA}. A é a realidade factual: o que o documento prova. B¹ é a tese de quem reivindica. "
            "B₂ é a tese de quem contesta ou decide, sobre a mesma A. D é a decisão. A barra é o confronto, "
            "não divisão aritmética. A mesma fórmula mede um plano de saúde, um banco, uma escola ou um "
            "processo: o jurídico é uma aplicação entre outras."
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
            "A é o fato que qualquer um reconhece como real — menos quem está sendo prejudicado por ele. "
            "Serve: nome em cartório, data de nascimento, boletim de ocorrência, nota fiscal, laudo, "
            "cláusula escrita, print com data. Não serve: intenção, vontade por trás de uma omissão, "
            "expectativa. Se A depende de interpretação, não é A — e a fórmula não mede nada."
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
            "É estudo qualitativo: não generaliza estatisticamente. Não pressupõe intenção subjetiva de "
            "ninguém: mede o que o sistema produziu de fato. E não substitui o profissional da área — "
            "advogado, contador, médico, engenheiro: quem assina a peça responde por ela."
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
        "mede qualquer confronto entre teses sobre um fato — e mostra em que ponto a decisão "
        "deixou de considerar o fato."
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
        "A fórmula é GENÉRICA: mede qualquer confronto entre teses sobre um fato. Direito, petição e "
        "exclusão civil são UMA aplicação, não a definição.\n"
        "Limites: é estudo qualitativo, não mede intenção de ninguém e não substitui o profissional da área."
    )
