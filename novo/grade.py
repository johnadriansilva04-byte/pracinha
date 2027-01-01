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
import re
import threading
import time
import unicodedata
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
FILA = ("personagens", "brasil", "ciencia", "metamorfose", "kids",
        "comercial", "guerra", "maquinas")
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
    "metamorfose": "A METAMORFOSE",
}

VAGAS_HORAS = ("06:30", "11:30", "19:30")

# Rodízio de cada vaga, na ordem. O deslocamento ancora a
# transição de 28/12/2026 (ver docstring do módulo).
_RODIZIO = (
    (("personagens", "metamorfose", "ciencia"), -1),  # 06h30
    (("comercial", "kids"), -1),                     # 11h30
    (("guerra", "maquinas", "brasil"), 0),           # 19h30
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


def vaga_predestinada(serie: str, quando: datetime) -> bool:
    """A vaga é a predestinada da série (hora + dia do rodízio)?"""
    if serie not in HORA or quando.strftime("%H:%M") != HORA[serie]:
        return False
    slot = VAGAS_HORAS.index(HORA[serie])
    return _serie_da_vaga(quando.date(), slot) == serie


JANELA_PUBLICACAO_MIN = 20


def pode_publicar(item, agora=None) -> bool:
    """Só na janela da vaga predestinada (ou urgente autorizado).

    Devido era qualquer quando <= agora: episódio velho de grade
    anterior (comercial-2026-12-27-0900) publicou 29/12 18h28,
    horário inexistente. Agora: vaga predestinada e 0-20min após
    ela; perdeu a janela, não publica atrasado. Urgente fora da
    grade só com urgente=True explícito (vigia guerra pesada).
    """
    agora = agora or datetime.now(FUSO)
    quando = _quando(item)
    if quando is None or quando > agora:
        return False
    if item.get("urgente") is True:
        return True
    if not vaga_predestinada(str(item.get("serie") or ""), quando):
        return False
    return (agora - quando).total_seconds() <= JANELA_PUBLICACAO_MIN * 60


def validar_vaga_futura(serie: str, quando, agora=None) -> datetime:
    """Série só entra em vaga futura predestinada dela.

    Vaga passada/na hora é devido (publica atrasado, urgente fora
    da grade publica já): não remapeia em silêncio pra vaga
    futura. Futura fora da vaga predestinada é erro real na
    entrada, não migração silenciosa depois (29/12/2026:
    Personagens 6h30 empurrado pra 01/01 deslocando o Landell).
    """
    serie = str(serie or "").strip().lower()
    if serie not in HORA:
        raise ValueError(f"serie fora da grade: {serie or '(vazia)'}")
    if isinstance(quando, datetime):
        dt = quando if quando.tzinfo else quando.replace(tzinfo=FUSO)
    else:
        dt = _quando({"quando": quando})
        if dt is None:
            raise ValueError(f"quando invalido: {quando!r}")
    agora = agora or datetime.now(FUSO)
    if dt > agora and not vaga_predestinada(serie, dt):
        slot = VAGAS_HORAS.index(HORA[serie])
        raise ValueError(
            f"{serie} so disputa {HORA[serie]} no dia dela "
            f"(em {dt.date().isoformat()} a vaga e de "
            f"{_serie_da_vaga(dt.date(), slot)}); "
            f"{dt.isoformat()[:16]} recusado, sem remapear")
    return dt


def _norm(texto) -> str:
    texto = unicodedata.normalize("NFKD", str(texto or ""))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return " ".join(re.sub(r"[^a-z0-9]+", " ", texto.lower()).split())


# Tema-formato que se repete por desenho da série: não é identidade
# de episódio (o vídeo/chave é que separa um comercial do outro).
_TEMAS_GENERICOS = {"comercial", "comercial pracinha", "pracinha",
                    "horario kids", "kids", "loja", "achadinho"}


def tema_do_item(item) -> str:
    tema = item.get("tema") or (item.get("roteiro") or {}).get("tema")
    return str(tema or "")


def _video_do_item(item) -> str:
    url = str(item.get("imagem") or item.get("video") or "").strip()
    return url.split("?")[0].split("#")[0] if url.startswith("http") else ""


def identidades(item) -> set:
    """Identidade do episódio pra Lei 1: chave, tema e vídeo.

    A chave da vaga muda no remapeamento de grade velha; a
    `chave_original` é a identidade estável e entra junto, senão
    a retentativa com a chave velha duplica o episódio.
    """
    ids = set()
    # id sozinho e a chave da vaga: mesmo id com tema novo e
    # episodio refeito/substituto, nao copia (tema/video separa).
    for campo in ("chave_original", "chave_idempotencia", "chave"):
        valor = str(item.get(campo) or "").strip()
        if valor:
            ids.add(("chave", valor))
    tema = _norm(tema_do_item(item))
    if tema and tema not in _TEMAS_GENERICOS:
        ids.add(("tema", str(item.get("serie") or ""), tema))
    video = _video_do_item(item)
    if video:
        ids.add(("video", video))
    return ids


def duplicado_de(item, outros):
    """Item já vivo/publicado com a mesma identidade, ou None.

    Mesmo tema com vídeo diferente no Comercial é formato novo do
    mesmo anúncio, não duplicata; mesmo vídeo, mesma chave ou
    mesmo tema (roteiro/fila sem vídeo novo) é duplicata.
    """
    ids = identidades(item)
    if not ids:
        return None
    for outro in outros:
        # Mesmo fato com tema reescrito (Cuba 30/12 x 11/01, so
        # "urgente/preventiva" de diferenca) e duplicata, nao
        # episodio novo: tokens do tema quase iguais, mesma serie.
        if outro is not item and item.get("serie") == outro.get("serie"):
            def _tokens(i):
                return {t for t in _norm(tema_do_item(i)).split()
                        if t not in {"a", "o", "e", "de", "da", "do",
                                     "que", "em", "um", "uma",
                                     "urgente"}}
            ta, tb = _tokens(item), _tokens(outro)
            if ta and tb and len(ta & tb) / len(ta | tb) >= 0.75:
                return outro
        if outro is item:
            continue
        comuns = ids & identidades(outro)
        if not comuns:
            continue
        if (all(c[0] == "tema" for c in comuns)
                and item.get("serie") == "comercial"
                and _video_do_item(item)
                and _video_do_item(outro)
                and _video_do_item(item) != _video_do_item(outro)):
            continue
        return outro
    return None


STATUS_VIVOS = ("fila", "pronto", "producao", "produzido")
_STATUS_VIVOS = STATUS_VIVOS


def _migrar(item, novo, ocupadas):
    ocupadas.add(novo.isoformat()[:16])
    item.setdefault("chave_original",
                    item.get("chave_idempotencia")
                    or item.get("id") or "")
    item["quando"] = novo.isoformat()
    chave = chave_episodio(item["serie"], item["quando"])
    item["id"] = chave
    if "chave_idempotencia" in item:
        item["chave_idempotencia"] = chave


def remapear(itens, agora, status_vivos, ocupados=(), guardioes_ext=()):
    """Endireita FUTURO da grade velha pra vaga predestinada.

    Regras (29/12/2026, depois do remanejamento silencioso):
    - Vaga passada/na hora pronta NÃO remapeia: fica devida na
      vaga dela e publica atrasado (ou barra com erro real na
      trava). Empurrar pra próxima vaga da série deslocava o
      episódio já programado nela (Personagens 29/12 6h30 ->
      01/01 por cima do Landell).
    - Mesmo tema/vídeo/chave não ganha segunda vaga futura: a
      cópia é APAGADA da fila/programados (ordem do dono
      29/12/2026: apague tudo, só uma fila limpa). Acervo
      publicado é outro arquivo e não é tocado.
    - Futuro fora da vaga predestinada (grade velha) migra, na
      ordem, pra primeira vaga futura livre da própria série,
      chave original guardada em `chave_original`.
    Devolve quantos itens mudaram (migração ou duplicado marcado).
    """
    ocupadas = {str(q)[:16] for q in ocupados if q}
    # Fila unica limpa (ordem do dono 29/12/2026): resto velho
    # nao fica arquivado/duplicado/erro ocupando a lista — apaga
    # da fila/programados. Publicado (acervo, outro arquivo) e
    # urgente autorizado nao entram aqui. Produzido de vaga
    # passada ja saiu; produzido futuro e o episodio vivo na fila.
    antes = len(itens)
    def _lixo(item):
        if not isinstance(item, dict):
            return True
        if item.get("urgente") is True or item.get("recibos"):
            return False
        status = item.get("status")
        if status in ("arquivado", "duplicado"):
            return True
        quando = _quando(item)
        if quando is None:
            return status not in ("publicado", "publicando")
        passado = quando <= agora
        if status in ("erro", "barrado", "produzido"):
            # Dentro da janela da vaga ainda dá pra refazer a MESMA
            # vaga: apagar barrado/produzido na primeira leitura
            # após o horário matava o roteiro antes do
            # _reconciliar_produzidos devolver pra pronto
            # (01/01/2027, vaga torta nunca refazia). Passou a
            # janela, apaga igual — fila única limpa, sem atrasado.
            return passado and (agora - quando).total_seconds() \
                > JANELA_PUBLICACAO_MIN * 60
        return False
    itens[:] = [i for i in itens if not _lixo(i)]
    candidatos = []
    guardioes = list(guardioes_ext or ())  # ja saiu: bloqueia copia
    mudados = antes - len(itens)
    for item in list(itens):
        # Inspeccao 29/12: resto de grade velha vivo (pronto/
        # producao/fila antes da grade vigente, serie fora da
        # grade, ou vaga passada fora da janela de publicacao)
        # trancava a esteira: o tick produzia o mais antigo
        # (comercial 27/12 20h) e a vaga de hoje nunca nascia.
        # Apaga da fila/programados; acervo publicado e outro
        # arquivo. Urgente autorizado nao apaga.
        if not isinstance(item, dict):
            continue
        if item.get("status") not in ("pronto", "producao", "fila"):
            continue
        if item.get("status") not in status_vivos and not (
                item.get("status") == "producao"
                and "pronto" in status_vivos):
            continue
        if item.get("urgente") is True or item.get("recibos"):
            continue
        quando = _quando(item)
        if quando is None:
            continue
        velha = quando < GRADE_DESDE or item.get("serie") not in HORA
        perdida = (quando <= agora
                   and (agora - quando).total_seconds()
                   > JANELA_PUBLICACAO_MIN * 60)
        if velha or perdida:
            itens.remove(item)
            mudados += 1
    for item in itens:
        if not isinstance(item, dict):
            continue
        quando = _quando(item)
        if quando is None:
            continue
        vivo = (item.get("status") in status_vivos
                and item.get("serie") in HORA
                and quando >= GRADE_DESDE
                and not item.get("recibos")
                and not item.get("canais_ok"))
        if vivo:
            candidatos.append((quando, item))
        elif (item.get("status") in ("publicado", "publicando")
              or item.get("recibos") or item.get("canais_ok")):
            guardioes.append(item)
            if quando > agora:
                ocupadas.add(quando.isoformat()[:16])
        # barrado/erro/duplicado não ocupam vaga nem bloqueiam o
        # refeito da mesma vaga (tema volta pra vaga refeita).
    candidatos.sort(key=lambda par: par[0])
    vagas_devidas = set()
    for quando, item in candidatos:
        if item.get("status") == "produzido":
            # Produzido = episodio dele ja na fila/publicado:
            # identidade igual e o proprio, nao copia.
            guardioes.append(item)
            continue
        dono = duplicado_de(item, guardioes)
        if dono is not None:
            if item in itens:
                itens.remove(item)
            mudados += 1
            continue
        if quando <= agora:
            # Devido: publica atrasado, nunca remapeia. Dois vivos
            # na mesma vaga passada nao publicam os dois: o segundo
            # fica duplicado com erro gravado (acervo intacto).
            vaga = (item.get("serie"), quando.isoformat()[:16])
            if vaga in vagas_devidas:
                if item in itens:
                    itens.remove(item)
                mudados += 1
                continue
            vagas_devidas.add(vaga)
            guardioes.append(item)
            continue
        serie = item["serie"]
        if vaga_predestinada(serie, quando):
            if quando.isoformat()[:16] in ocupadas:
                # Vaga predestinada ja tem dono: copia apaga, nao
                # remapeia pra vaga futura deslocando o proximo.
                if item in itens:
                    itens.remove(item)
                mudados += 1
                continue
            ocupadas.add(quando.isoformat()[:16])
            guardioes.append(item)
            continue
        guardioes.append(item)
        slot = VAGAS_HORAS.index(HORA[serie])
        h, m = map(int, HORA[serie].split(":"))
        # Hora errada no dia certo da serie: corrige no mesmo dia,
        # sem furar a fila pra vaga mais proxima de outro roteiro.
        mesmo_dia = datetime(quando.year, quando.month, quando.day,
                             h, m, tzinfo=FUSO)
        if (mesmo_dia > agora
                and vaga_predestinada(serie, mesmo_dia)
                and mesmo_dia.isoformat()[:16] not in ocupadas):
            _migrar(item, mesmo_dia, ocupadas)
            mudados += 1
            continue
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
        if novo == quando:
            ocupadas.add(novo.isoformat()[:16])
            continue
        _migrar(item, novo, ocupadas)
        mudados += 1
    return mudados


# Compat com chamadores antigos `any(grade.remapear_item(i) for i
# in itens)`: devolve sempre False pra any() percorrer a lista
# inteira e o lote acumulado valer pra lista toda. O lote é por
# OBJETO, não por id: cópia duplicada com o mesmo id resetava o
# lote e a segunda cópia ganhava vaga futura sozinha (mecanismo
# da duplicação de 29/12). Chamador novo usa remapear(lista).
_lote = {"quando": 0.0, "itens": [], "objetos": set()}
_lote_trava = threading.Lock()


def remapear_item(item, agora=None) -> bool:
    if (not isinstance(item, dict)
            or item.get("status") not in _STATUS_VIVOS
            or item.get("serie") not in HORA):
        return False
    agora = agora or datetime.now(FUSO)
    with _lote_trava:
        agora_mono = time.monotonic()
        if (agora_mono - _lote["quando"] > 2
                or id(item) in _lote["objetos"]):
            _lote.update(itens=[], objetos=set())
        _lote["quando"] = agora_mono
        _lote["objetos"].add(id(item))
        _lote["itens"].append(item)
        remapear(_lote["itens"], agora, _STATUS_VIVOS)
    return False
