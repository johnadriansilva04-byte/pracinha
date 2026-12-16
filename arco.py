"""O arco do dia: onze slots que contam uma história só e fecham no funil.

Sete da manhã abre o fio, cada horário continua o anterior, e o último horário
vende. A área de estudo do dia entra no meio do texto, sem virar aula: segunda é
matemática, terça filosofia, quarta história, quinta direito, sexta ciência,
sábado arte, domingo música.
"""

from datetime import date, datetime

# Horas fixas, de duas em duas, atravessando a madrugada: 7 da manhã abre,
# meia-noite e 2 da manhã fecham o fio do mesmo dia.
HORARIOS = ("07:00", "09:00", "11:00", "12:00", "14:00", "16:00", "18:00", "20:00", "22:00", "00:00", "02:00")

PAPEIS = (
    ("abertura", "abre o fio do dia com o fato mais duro da manhã; quem lê aqui precisa querer saber o resto"),
    ("o primeiro fio", "mostra por que o fato da abertura importa para a vida de quem está lendo"),
    ("o caso", "desce do geral para o caso concreto, com nome de documento e data"),
    ("a prova", "mostra o documento: o que está escrito, onde está e o que ele prova"),
    ("o erro", "aponta o erro de cronologia ou de rito, com a data que não fecha"),
    ("a lei", "diz qual artigo cobre o que foi mostrado, sem juridiquês"),
    ("a virada", "conta o que mudou depois que o erro foi apontado"),
    ("o outro lado", "registra o que a outra parte disse, para não parecer acusação sem contraditório"),
    ("o que muda pra você", "transforma o caso em defesa prática para quem lê"),
    ("o fecho do fio", "amarra a história do dia em três frases, sem introduzir assunto novo"),
    ("o funil", "fecha a venda: manual, preço, link e o convite para responder a frase da série"),
)

AREAS = {
    0: ("matemática", "use número, contagem, prazo, proporção — quanto tempo, quantas horas, quantos dias"),
    1: ("filosofia", "use a ideia de justiça, de tempo e de culpa sem citar autor de enfeite"),
    2: ("história", "use o paralelo histórico brasileiro, sempre datado"),
    3: ("direito", "use o artigo e o que ele exige na prática"),
    4: ("ciência", "use método: o que foi medido, o que foi concluído, o que ficou sem resposta"),
    5: ("arte", "use imagem, cinema, música ou literatura como espelho do caso"),
    6: ("música", "use o silêncio e o som: o que a trilha diz quando a fala para"),
}

FUNIL = (
    "Fecha o dia chamando para o manual: Método Pracinha, nove páginas de caso real, "
    "R$ 49,99 no Pix ou cartão. Sem promessa de milagre e sem prazo inventado."
)


def _dia(dia: date | None = None) -> date:
    return dia or date.today()


def area_do_dia(dia: date | None = None) -> tuple[str, str]:
    """A área daquele dia da semana, para não repetir duas áreas no mesmo texto."""
    return AREAS[_dia(dia).weekday()]


def plano(dia: date | None = None) -> list[dict]:
    """Os onze slots do dia, com papel, área e se fecham o funil."""
    nome_area, como = area_do_dia(dia)
    itens = []
    for indice, (hora, (papel, objetivo)) in enumerate(zip(HORARIOS, PAPEIS), start=1):
        itens.append({
            "hora": hora,
            "indice": indice,
            "papel": papel,
            "objetivo": objetivo,
            "area": nome_area,
            "como_ensinar": como,
            "funil": papel == "o funil",
        })
    return itens


def slots() -> list[dict]:
    """A grade de onze horários, cada um com a série que ocupa aquele slot."""
    import series

    ordem = list(series.ORDEM)
    itens = []
    for indice, item in enumerate(plano()):
        item = dict(item)
        item["serie"] = ordem[indice % len(ordem)]
        itens.append(item)
    return itens


def _do_slot(hora: str) -> dict | None:
    for item in plano():
        if item["hora"] == hora:
            return item
    return None


def _anterior(hora: str) -> dict | None:
    anterior = None
    for item in plano():
        if item["hora"] == hora:
            return anterior
        anterior = item
    return None


def contexto(hora: str = "", serie: str = "") -> str:
    """Bloco para o prompt: onde esta peça está no fio do dia."""
    item = _do_slot(hora)
    if not item:
        return ""
    antes = _anterior(hora)
    linhas = [
        f"ARCO DO DIA: esta é a peça {item['indice']} de {len(HORARIOS)}, às {hora}.",
        f"Papel desta peça: {item['papel']} — {item['objetivo']}.",
    ]
    if antes:
        linhas.append(
            f"Ela continua a peça das {antes['hora']} ({antes['papel']}). Retome o fio em uma frase, "
            "sem repetir o texto anterior e sem começar assunto novo."
        )
    else:
        linhas.append("Esta é a abertura do dia: ela começa o fio, então nada de retomar.")
    linhas.append(
        f"Área de estudo de hoje: {item['area']}. Ensine dentro do texto ({item['como_ensinar']}), "
        "sem virar aula e sem publicar duas áreas no mesmo texto."
    )
    if item["funil"]:
        linhas.append(f"Esta peça fecha o dia: {FUNIL}")
    return "\n".join(linhas)


def resumo(dia: date | None = None) -> str:
    """A linha do dia em texto, para o painel e para conferir a coerência."""
    linhas = []
    for item in plano(dia):
        marca = " · funil" if item["funil"] else ""
        linhas.append(f"{item['hora']} · {item['papel']} ({item['area']}){marca}")
    return "\n".join(linhas)


def _minutos(hora: str) -> int:
    """Minuto do fio do dia: meia-noite e 2 da manhã contam depois das 22h."""
    try:
        h, m = (int(parte) for parte in hora.split(":"))
    except (ValueError, AttributeError):
        return -1
    return (h + 24 if h < 7 else h) * 60 + m


def confere(dia: date | None = None) -> list[str]:
    """Problemas do arco: horário repetido, área duplicada, dia sem funil."""
    problemas = []
    itens = plano(dia)
    if len({i["hora"] for i in itens}) != len(itens):
        problemas.append("tem horário repetido no arco")
    if len({i["area"] for i in itens}) != 1:
        problemas.append("o dia misturou mais de uma área")
    if sum(1 for i in itens if i["funil"]) != 1:
        problemas.append("o dia precisa fechar com um funil só")
    minutos = [_minutos(i["hora"]) for i in itens]
    if minutos != sorted(minutos):
        problemas.append("o arco está fora de ordem")
    return problemas
