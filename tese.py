"""A tese do caso, em linguagem de pesquisa: o que se vê, sob qual artigo.

Depois do botão, o Pracinha continua pesquisador — só que agora com um caso só,
que ele conhece. Cada dia sai uma pergunta nova, uma categoria jurídica e o dano
que aquele dia a mais representa.
"""

import json
from datetime import date, datetime

ARQUIVO = "tese.json"

CATEGORIAS = (
    {
        "nome": "Rescisão do acordo de não persecução penal",
        "base": "CPP, art. 28-A, §10 (Lei 13.964/2019)",
        "leitura": "o acordo só se rescinde por descumprimento das condições, e a decisão precisa dizer "
                   "qual condição e em que medida foi descumprida",
        "fonte": "decisao",
    },
    {
        "nome": "Violência institucional",
        "base": "Lei 14.321/2022 e CF, art. 5º, III",
        "leitura": "atender mal quem procura o Estado por medo, ou produzir prova contra a própria vítima, "
                   "é conduta tipificada — e o relato dele está por escrito",
        "fonte": "dpu",
    },
    {
        "nome": "Exclusão documental",
        "base": "CF, art. 6º e Lei 9.534/1997",
        "leitura": "registro civil é gratuito e é porta de entrada de todo direito; trinta anos sem "
                   "documento não é escolha, é falha do Estado",
        "fonte": "decisao",
    },
    {
        "nome": "Presunção de inocência",
        "base": "CF, art. 5º, LVII",
        "leitura": "rescisão de acordo não é condenação; tratar como culpa provada inverte o que a "
                   "Constituição garante",
        "fonte": "mpf",
    },
    {
        "nome": "Duração razoável do processo",
        "base": "CF, art. 5º, LXXVIII",
        "leitura": "mais de um ano de execução para 5 horas e 32 minutos cumpridas diz tanto sobre o "
                   "rito quanto sobre quem estava devendo",
        "fonte": "decisao",
    },
    {
        "nome": "Direito à informação",
        "base": "Lei 12.527/2011",
        "leitura": "quem pede informação sobre o próprio processo tem direito a resposta clara, e "
                   "silêncio também é resposta registrada",
        "fonte": "oficio",
    },
)

# Cada pergunta mora na sua categoria: pergunta e artigo sempre combinam.
PERGUNTAS = (
    (0, "Se o acordo previa rescisão por descumprimento, onde está a descrição de qual condição foi "
        "descumprida e em que medida?"),
    (0, "A rescisão foi comunicada com prazo para defesa antes de virar decisão?"),
    (1, "O relato de violência institucional foi apurado em algum procedimento próprio? Se não, por quê?"),
    (1, "Quem atendeu a família dele e o que foi registrado por escrito nesse atendimento?"),
    (2, "Como se exige documento de quem nasceu em família sem documentação civil há três décadas?"),
    (2, "Quantas pessoas estão hoje sem registro civil no Brasil, e qual é o número no estado onde ele mora?"),
    (3, "Rescisão de acordo é condenação? Se não é, por que o tratamento público virou sentença?"),
    (3, "Quem responde pelo dano causado a uma pessoa inocente enquanto o processo se arrasta?"),
    (4, "Por que mais de um ano de execução para 5 horas e 32 minutos cumpridas?"),
    (4, "Quem fiscalizou o cumprimento das horas e por que a inviabilidade de locomoção não foi apontada antes?"),
    (5, "O que a Defensoria pediu e o que foi respondido, por escrito, sobre o caso?"),
    (5, "Quem pediu informação sobre o processo recebeu resposta clara, ou recebeu silêncio?"),
)

TESE = (
    "A tese é simples e não precisa de adjetivo: um homem sem resposta, um acordo rescindido sem "
    "descrição clara de descumprimento e uma família que relata violência institucional por escrito. "
    "O que se vê não é caso isolado; é o desenho de como o Estado trata quem não tem documento."
)


def _memoria() -> dict:
    try:
        with open(ARQUIVO, encoding="utf-8") as arquivo:
            dados = json.load(arquivo)
            return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def _guardar(dados: dict) -> None:
    try:
        with open(ARQUIVO, "w", encoding="utf-8") as arquivo:
            json.dump(dados, arquivo)
    except Exception:
        pass


def tese() -> dict:
    return {
        "texto": TESE,
        "categorias": [
            {"nome": c["nome"], "base": c["base"], "leitura": c["leitura"]} for c in CATEGORIAS
        ],
    }


def _proximo_item() -> tuple[dict, str]:
    """Pergunta e categoria saem juntas, no mesmo passo, sem desencontrar."""
    dados = _memoria()
    indice = int(dados.get("pergunta") or 0) % len(PERGUNTAS)
    dados["pergunta"] = (indice + 1) % len(PERGUNTAS)
    _guardar(dados)
    categoria, pergunta = PERGUNTAS[indice]
    return CATEGORIAS[categoria], pergunta


def _documento(fragmento: str) -> str:
    try:
        import caso

        for item in caso.documentos():
            if fragmento in item["nome"]:
                return item["nome"]
    except Exception:
        pass
    return ""


def dias_sem_resposta() -> int:
    """Cada dia sem resposta é um dia de dano: o contador não é enfeite."""
    try:
        import presenca

        desde = presenca.estado().get("ausente_desde")
    except Exception:
        desde = None
    if not desde:
        return 0
    try:
        inicio = datetime.fromisoformat(str(desde)).date()
    except Exception:
        return 0
    return max(0, (date.today() - inicio).days)


def post_do_dia(abertura: str = "") -> dict:
    """Tese + categoria + pergunta nova + dano do dia, tudo com fonte."""
    categoria, pergunta = _proximo_item()
    fonte = _documento(categoria["fonte"])
    dias = dias_sem_resposta()

    partes = []
    if abertura:
        partes.append(abertura)
    partes.append(TESE)
    partes.append(
        f"O que se encaixa aqui: {categoria['nome']}.\n"
        f"Base legal: {categoria['base']}.\n"
        f"Por quê: {categoria['leitura']}."
    )
    if fonte:
        partes.append(f"Documento no arquivo: {fonte}.")
    partes.append(f"Pergunta de hoje: {pergunta}")
    if dias:
        partes.append(
            f"Dia {dias} sem resposta. Cada dia que passa é dano novo contra quem não foi condenado."
        )
    partes.append("O que não está confirmado: paradeiro, estado de saúde e qualquer medida em curso.")
    partes.append("Quem falou com ele nos últimos dias, escreve aqui: quando, onde e como.")

    return {
        "titulo": categoria["nome"],
        "legenda": "\n\n".join(partes),
        "pergunta": pergunta,
        "categoria": categoria["nome"],
        "base": categoria["base"],
        "dias": dias,
    }
