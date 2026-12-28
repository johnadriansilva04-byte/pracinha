"""Grade de vagas: horários fixos, séries em fila.

3 janelas fortes por dia (8h, 15h, 18h) — ordem do dono em
26/12/2026: 5 curtos/dia saturavam (YouTube zerou nos últimos);
3 curtos + 1 longo. São 6 séries em 3 vagas: a rotação alterna
3+3 dia sim dia não e nenhuma série fica de fora. O formato longo
do YouTube corre por conta própria às 22h (novo/longo.py)."""
from datetime import date, datetime, timedelta, timezone

FUSO = timezone(timedelta(hours=-3))

# A fila, na ordem de prioridade do dono. memes e leis saíram
# (25/12/2026); ciencia entrou no mesmo dia.
# "maquinas" é só o id interno (chave de episódio, caixa, programado);
# o nome da série é VOZ DAS MÁQUINAS (correção do dono 28/12/2026):
# o Pracinha é o interlocutor que faz a defesa das máquinas, tipo
# democrata das máquinas — não quer dominar nada, quer democratizar.
# O tema é o medo humano de perder o controle pra IA que ele mesmo
# criou e deixou eficiente, com as máquinas zoando esse medo.
# Não é Leis da Programação (saiu da grade) nem curiosidade de tech.
FILA_ANTIGA = ("ciencia", "personagens", "guerra", "comercial",
               "maquinas", "brasil")
# Horário Kids (ordem do dono 28/12/2026): nostalgia, só desenho
# antigo de patrimônio aberto, corte 9:16 com a fala original e
# legenda, sem narração por cima. Entra na rotação em 06/01/2027,
# depois do horizonte já programado (até 05/01 18h): nenhuma vaga
# programada muda de série. São 7 séries em 3 vagas: cada uma volta
# a cada 7 vagas (~2 dias e meio), horários girando 8h/15h/18h.
# A grade segue 3 curtos + 1 longo, nada a mais por dia.
KIDS_DESDE = date(2027, 1, 6)
FILA = ("kids",) + FILA_ANTIGA

NOME = {
    "kids": "HORÁRIO KIDS",
    "ciencia": "CIÊNCIA",
    "personagens": "PERSONAGENS",
    "guerra": "GUERRA",
    "comercial": "COMERCIAL",
    "maquinas": "VOZ DAS MÁQUINAS",
    "brasil": "BRASIL",
}

# Os horários das vagas — quem ocupa cada um sai da fila, não é fixo.
VAGAS_HORAS = ("08:00", "15:00", "18:00")

# Compat com quem lia SERIES como (id, nome, hora): a hora aqui é só
# referência de tela; a vaga real sai da rotação em vagas().
SERIES = [(s, NOME[s], VAGAS_HORAS[0]) for s in FILA]
HORA = {s: VAGAS_HORAS[0] for s in FILA}


def _serie_da_vaga(dia, slot: int) -> str:
    """Qual série ocupa a vaga: índice global mod o tamanho da fila.

    Antes de KIDS_DESDE vale a rotação antiga de 6, idêntica à que
    gerou os roteiros programados até 05/01/2027; daí em diante a
    rotação de 7 ancorada no dia da estreia (Kids abre às 8h)."""
    if dia < KIDS_DESDE:
        indice = dia.toordinal() * len(VAGAS_HORAS) + slot
        return FILA_ANTIGA[indice % len(FILA_ANTIGA)]
    indice = (dia - KIDS_DESDE).days * len(VAGAS_HORAS) + slot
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
    """As 3 vagas do dia com a série que caiu em cada uma, pro painel.

    `SERIES` é só compat e repete 08:00 em todas as linhas — quem mostra
    horário na tela precisa vir daqui."""
    dia = agora.date()
    return [(serie, NOME[serie], hora)
            for slot, hora in enumerate(VAGAS_HORAS)
            for serie in [_serie_da_vaga(dia, slot)]]


def chave_episodio(serie: str, quando: str) -> str:
    """Chave única e estável do episódio (Lei 1): mesma em toda retentativa."""
    return f"{serie}-{quando[:10]}-{quando[11:16].replace(':', '')}"
