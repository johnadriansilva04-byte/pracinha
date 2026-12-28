"""Grade de vagas: cada série disputa só a vaga predestinada dela.

Ordem do dono (28/12/2026): 3 curtos/dia às 6h30, 11h30 e 19h30
+ 1 longo às 22h (novo/longo.py). As séries não disputam as três
vagas entre si; cada vaga tem seu rodízio próprio:

- 06h30 manhã: Personagens, Brasil e Ciência revezando (3 dias).
- 11h30 meio-dia, a melhor vaga: Horário Kids alternando com
  Comercial. Kids SÓ disputa o meio-dia — gancho é pro adulto
  nostálgico, CTA pro aplicativo do filho.
- 19h30 noite adulta: Guerra e Voz das Máquinas alternando.

Comercial fica no meio-dia (não entra na noite) pra não aparecer
duas vezes no mesmo dia nem inflar a frequência: cada série volta
a cada 2 ou 3 dias, nenhuma órfã. Âncora da transição: 28/12/2026
19h30 Guerra (a vaga de hoje que sobrou), 29/12 06h30 Personagens
(o que era 15h hoje), 11h30 Comercial (já pronto na fila),
19h30 Voz das Máquinas; Kids estreia no meio-dia de 30/12.
"""
import threading
import time
from datetime import date, datetime, timedelta, timezone

FUSO = timezone(timedelta(hours=-3))

# "maquinas" é só o id interno (chave de episódio, caixa,
# programado); o nome da série é VOZ DAS MÁQUINAS (correção do
# dono 28/12/2026): o Pracinha é o interlocutor que faz a defesa
# das máquinas, tipo democrata das máquinas — não quer dominar
# nada, quer democratizar. O tema é o medo humano de perder o
# controle pra IA que ele mesmo criou e deixou eficiente, com as
# máquinas zoando esse medo. Não é Leis da Programação (saiu da
# grade) nem curiosidade de tech.
# Horário Kids: nostalgia, só desenho antigo de patrimônio
# aberto, corte 9:16 com a fala original e legenda, sem narração
# por cima; gancho/CTA pro adulto, aplicativo pro filho.
FILA = ("personagens", "brasil", "ciencia", "kids", "comercial",
        "guerra", "maquinas")
# Compat: quem lia a rotação antiga de 6 séries.
FILA_ANTIGA = ("ciencia", "personagens", "guerra", "comercial",
               "maquinas", "brasil")

NOME = {
    "kids": "HORÁRIO KIDS",
    "ciencia": "CIÊNCIA",
    "personagens": "PERSONAGENS",
    "guerra": "GUERRA",
    "comercial": "COMERCIAL",
    "maquinas": "VOZ DAS MÁQUINAS",
    "brasil": "BRASIL",
}

VAGAS_HORAS = ("06:30", "11:30", "19:30")

# Rodízio de cada vaga, na ordem. O deslocamento ancora a
# transição de 28/12/2026 (ver docstring do módulo).
_RODIZIO = (
    (("personagens", "brasil", "ciencia"), -1),   # 06h30
    (("comercial", "kids"), -1),                  # 11h30
    (("guerra", "maquinas"), 0),                  # 19h30
)
_ANCORA = date(2026, 12, 28)
# Roteiro/fila de antes desta data é passado: remapeamento não mexe.
GRADE_DESDE = datetime(2026, 12, 28, tzinfo=FUSO)

HORA = {}
for _slot, (_series, _desloc) in enumerate(_RODIZIO):
    for _serie in _series:
        HORA[_serie] = VAGAS_HORAS[_slot]
SERIES = [(s, NOME[s], HORA[s]) for s in FILA]


def _serie_da_vaga(dia, slot: int) -> str:
    series, desloc = _RODIZIO[slot]
    return series[((dia - _ANCORA).days + desloc) % len(series)]


def vagas(agora: datetime, dias=4):
    """Vagas futuras em ordem, vaga mais próxima primeiro."""
    saida = []
    for d in range(dias):
        dia = (agora + timedelta(days=d)).date()
        for slot, hora in enumerate(VAGAS_HORAS):
            h, m = map(int, hora.split(":"))
            quando = datetime(dia.year, dia.month, dia.day, h, m,
                              tzinfo=FUSO)
            if quando > agora:
                serie = _serie_da_vaga(dia, slot)
                saida.append({"serie": serie, "nome": NOME[serie],
                              "quando": quando.isoformat()})
    return sorted(saida, key=lambda v: v["quando"])


def grade_do_dia(agora: datetime):
    """As 3 vagas do dia com a série predestinada de cada uma."""
    dia = agora.date()
    return [(_serie_da_vaga(dia, slot),
             NOME[_serie_da_vaga(dia, slot)], hora)
            for slot, hora in enumerate(VAGAS_HORAS)]


def chave_episodio(serie: str, quando: str) -> str:
    """Chave única e estável do episódio (Lei 1): mesma em toda retentativa."""
    return f"{serie}-{quando[:10]}-{quando[11:16].replace(':', '')}"


def _quando(item):
    try:
        quando = datetime.fromisoformat(str(item.get("quando") or ""))
    except ValueError:
        return None
    if quando.tzinfo is None:
        quando = quando.replace(tzinfo=FUSO)
    return quando


def remapear(itens, agora, status_vivos, ocupados=()):
    """Endireita fila/roteiros da grade velha pra vaga predestinada.

    Candidatos (status em `status_vivos`, data a partir de
    GRADE_DESDE) são recolocados, na ordem em que estavam, na
    primeira vaga futura da própria série ainda livre — sem
    duplicar vaga, sem perder episódio, chave nova com a original
    guardada em `chave_original`. Item já na vaga certa e livre
    fica onde está. Devolve quantos mudaram.
    """
    ocupadas = {str(q)[:16] for q in ocupados if q}
    candidatos = []
    for item in itens:
        quando = _quando(item)
        if quando is None:
            continue
        if (item.get("status") in status_vivos
                and item.get("serie") in HORA
                and quando >= GRADE_DESDE
                and not item.get("recibos")
                and not item.get("canais_ok")):
            candidatos.append((quando, item))
        elif quando > agora:
            ocupadas.add(quando.isoformat()[:16])
    candidatos.sort(key=lambda par: par[0])
    mudados = 0
    for quando, item in candidatos:
        serie = item["serie"]
        # Já está na vaga predestinada, futura e livre: não mexe.
        if (quando > agora
                and quando.strftime("%H:%M") == HORA[serie]
                and _serie_da_vaga(quando.date(),
                                   VAGAS_HORAS.index(HORA[serie]))
                == serie
                and quando.isoformat()[:16] not in ocupadas):
            ocupadas.add(quando.isoformat()[:16])
            continue
        slot = VAGAS_HORAS.index(HORA[serie])
        dia = max(agora.date(), _ANCORA)
        while True:
            h, m = map(int, HORA[serie].split(":"))
            novo = datetime(dia.year, dia.month, dia.day, h, m,
                            tzinfo=FUSO)
            if (novo > agora
                    and _serie_da_vaga(dia, slot) == serie
                    and novo.isoformat()[:16] not in ocupadas):
                break
            dia += timedelta(days=1)
        ocupadas.add(novo.isoformat()[:16])
        if novo == quando:
            continue
        item.setdefault("chave_original",
                        item.get("chave_idempotencia")
                        or item.get("id") or "")
        item["quando"] = novo.isoformat()
        chave = chave_episodio(serie, item["quando"])
        item["id"] = chave
        if "chave_idempotencia" in item:
            item["chave_idempotencia"] = chave
        mudados += 1
    return mudados


# Compat com os chamadores da grade sequencial (fila.itens e
# programados._ler chamam `any(grade.remapear_item(i) for i in
# itens)`): a função não existia na grade predestinada e derrubava
# toda leitura da fila (28/12/2026, healthz falso fila 0). Como
# devolve sempre False, o any() percorre a lista inteira e cada
# item entra no lote acumulado; remapear() roda sobre o lote a
# cada item, então a ocupação de vaga vale pra lista toda — sem
# duplicar vaga entre episódios da mesma série. Quem chama não
# grava só pelo remapeamento: a leitura seguinte re-deriva o
# mesmo resultado (determinístico) e qualquer gravação normal
# (enfileirar/atualizar/marcar) persiste já endireitado.
_STATUS_VIVOS = ("fila", "pronto", "producao", "produzido")
_lote = {"quando": 0.0, "itens": [], "ids": set()}
_lote_trava = threading.Lock()


def remapear_item(item, agora=None) -> bool:
    if (not isinstance(item, dict)
            or item.get("status") not in _STATUS_VIVOS
            or item.get("serie") not in HORA):
        return False
    agora = agora or datetime.now(FUSO)
    with _lote_trava:
        agora_mono = time.monotonic()
        # Leitura nova (pausa entre leituras ou id repetido de uma
        # leitura anterior) recomeça o lote; dentro de uma leitura
        # o any() chama em sequência, sem pausa.
        if (agora_mono - _lote["quando"] > 2
                or item.get("id") in _lote["ids"]):
            _lote.update(itens=[], ids=set())
        _lote["quando"] = agora_mono
        _lote["ids"].add(item.get("id"))
        _lote["itens"].append(item)
        remapear(_lote["itens"], agora, _STATUS_VIVOS)
    return False
