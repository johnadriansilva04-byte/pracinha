"""Grade de vagas: horários fixos, séries em fila.

3 janelas fortes por dia (6h30, 11h30, 19h30) — ordem do dono em
28/12/2026 (antes 8h/15h/18h, 26/12/2026: 5 curtos/dia saturavam);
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
# depois do horizonte já programado: nenhuma vaga programada muda
# de série. São 7 séries em 3 vagas: cada uma volta a cada 7 vagas
# (~2 dias e meio), horários girando 6h30/11h30/19h30.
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
VAGAS_HORAS = ("06:30", "11:30", "19:30")

# Grade nova (ordem do dono 28/12/2026 13:36): curtos 6h30/11h30/
# 19h30 + longo 22h. Remapeamento preserva a SEQUÊNCIA: a vaga
# antiga de 28/12 15h (Personagens) entra hoje 19h30, a de 18h
# (Guerra) amanhã 6h30, e assim por diante — nada duplica nem some.
HORAS_ANTIGAS = ("08:00", "15:00", "18:00")
GRADE_NOVA_ANCORA_ANTIGA = datetime(2026, 12, 28, 15, 0, tzinfo=FUSO)
GRADE_NOVA_PRIMEIRA = datetime(2026, 12, 28, 19, 30, tzinfo=FUSO)


def remapear_quando(quando):
    """Vaga da grade antiga -> vaga equivalente da nova, ou None.

    Determinístico pela vaga antiga (não pela posição numa lista),
    pra fila e roteiros programados caírem na MESMA vaga nova.
    Idempotente: horário já novo devolve None."""
    try:
        dt = datetime.fromisoformat(str(quando or ""))
    except ValueError:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=FUSO)
    hora = dt.strftime("%H:%M")
    if hora not in HORAS_ANTIGAS or dt < GRADE_NOVA_ANCORA_ANTIGA:
        return None
    desloc = ((dt.date() - GRADE_NOVA_ANCORA_ANTIGA.date()).days
              * len(VAGAS_HORAS) + HORAS_ANTIGAS.index(hora) - 1)
    pos = 2 + desloc  # primeira vaga nova é o slot 2 (19h30)
    dia = GRADE_NOVA_PRIMEIRA.date() + timedelta(days=pos // 3)
    h, m = map(int, VAGAS_HORAS[pos % 3].split(":"))
    return datetime(dia.year, dia.month, dia.day, h, m,
                    tzinfo=FUSO).isoformat()


def remapear_item(item: dict) -> bool:
    """Move um item da fila/programado pra grade nova no lugar."""
    antigo = str(item.get("quando") or "")
    novo = remapear_quando(antigo)
    if not novo:
        return False
    serie = str(item.get("serie") or "")
    if serie:
        chave_antiga = chave_episodio(serie, antigo)
        chave_nova = chave_episodio(serie, novo)
        for campo in ("id", "chave_idempotencia"):
            if item.get(campo) == chave_antiga:
                item[campo] = chave_nova
    legenda = str(item.get("legenda") or "")
    if legenda:
        dt_a = datetime.fromisoformat(antigo)
        dt_n = datetime.fromisoformat(novo)
        legenda = legenda.replace(
            f"{dt_a:%d/%m} {dt_a:%H}h", f"{dt_n:%d/%m} {dt_n:%H}h{dt_n:%M}")
        legenda = legenda.replace(antigo[11:16], novo[11:16])
        item["legenda"] = legenda
    item["quando"] = novo
    return True

# Compat com quem lia SERIES como (id, nome, hora): a hora aqui é só
# referência de tela; a vaga real sai da rotação em vagas().
SERIES = [(s, NOME[s], VAGAS_HORAS[0]) for s in FILA]
HORA = {s: VAGAS_HORAS[0] for s in FILA}


def _serie_da_vaga(dia, slot: int) -> str:
    """Qual série ocupa a vaga: índice global mod o tamanho da fila.

    Antes de KIDS_DESDE vale a rotação antiga de 6, idêntica à que
    gerou os roteiros programados até 05/01/2027; daí em diante a
    rotação de 7 ancorada no dia da estreia (Kids abre 06/01 11h30)."""
    # Grade nova deslocou a sequência uma vaga pra frente a partir
    # de 28/12/2026 19h30 (Personagens era 15h e entra 19h30).
    desloc = 1 if (dia, slot) >= (GRADE_NOVA_PRIMEIRA.date(), 2) else 0
    if dia < KIDS_DESDE:
        indice = dia.toordinal() * len(VAGAS_HORAS) + slot - desloc
        return FILA_ANTIGA[indice % len(FILA_ANTIGA)]
    indice = (dia - KIDS_DESDE).days * len(VAGAS_HORAS) + slot - desloc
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

    `SERIES` é só compat e repete 06:30 em todas as linhas — quem mostra
    horário na tela precisa vir daqui."""
    dia = agora.date()
    return [(serie, NOME[serie], hora)
            for slot, hora in enumerate(VAGAS_HORAS)
            for serie in [_serie_da_vaga(dia, slot)]]


def chave_episodio(serie: str, quando: str) -> str:
    """Chave única e estável do episódio (Lei 1): mesma em toda retentativa."""
    return f"{serie}-{quando[:10]}-{quando[11:16].replace(':', '')}"
