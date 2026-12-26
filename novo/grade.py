"""Grade de vagas: horários fixos, séries em fila.

5 janelas fortes por dia (9h, 12h, 15h, 18h, 20h). São mais séries que
horários: cada vaga puxa a próxima da FILA e a rotação avança sozinha —
todo dia uma série diferente folga e a fila nunca trava. O formato
longo do YouTube corre por conta própria às 19h30 (novo/longo.py)."""
from datetime import datetime, timedelta, timezone

FUSO = timezone(timedelta(hours=-3))

# A fila, na ordem de prioridade do dono. memes e leis saíram
# (25/12/2026); ciencia entrou no mesmo dia.
FILA = ("ciencia", "personagens", "guerra", "comercial", "maquinas", "brasil")

NOME = {
    "ciencia": "CIÊNCIA",
    "personagens": "PERSONAGENS",
    "guerra": "GUERRA",
    "comercial": "COMERCIAL",
    "maquinas": "MÁQUINAS",
    "brasil": "BRASIL",
}

# Os horários das vagas — quem ocupa cada um sai da fila, não é fixo.
VAGAS_HORAS = ("09:00", "12:00", "15:00", "18:00", "20:00")

# Compat com quem lia SERIES como (id, nome, hora): a hora aqui é só
# referência de tela; a vaga real sai da rotação em vagas().
SERIES = [(s, NOME[s], VAGAS_HORAS[0]) for s in FILA]
HORA = {s: VAGAS_HORAS[0] for s in FILA}


def _serie_da_vaga(dia, slot: int) -> str:
    """Qual série ocupa a vaga: índice global mod o tamanho da fila."""
    indice = dia.toordinal() * len(VAGAS_HORAS) + slot
    return FILA[indice % len(FILA)]


def vagas(agora: datetime, dias=4):
    """Vagas futuras em ordem, vaga mais próxima primeiro."""
    saida = []
    for d in range(dias):
        dia = (agora + timedelta(days=d)).date()
        for slot, hora in enumerate(VAGAS_HORAS):
            h, m = map(int, hora.split(":"))
            quando = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=FUSO)
            if quando > agora:
                serie = _serie_da_vaga(dia, slot)
                saida.append({"serie": serie, "nome": NOME[serie],
                              "quando": quando.isoformat()})
    return sorted(saida, key=lambda v: v["quando"])


def grade_do_dia(agora: datetime):
    """As 5 vagas do dia com a série que caiu em cada uma, pro painel.

    `SERIES` é só compat e repete 09:00 em todas as linhas — quem mostra
    horário na tela precisa vir daqui."""
    dia = agora.date()
    return [(serie, NOME[serie], hora)
            for slot, hora in enumerate(VAGAS_HORAS)
            for serie in [_serie_da_vaga(dia, slot)]]


def chave_episodio(serie: str, quando: str) -> str:
    """Chave única e estável do episódio (Lei 1): mesma em toda retentativa."""
    return f"{serie}-{quando[:10]}-{quando[11:16].replace(':', '')}"
