"""A esteira de produção: 25 publicações prontas na grade, com folga para a máquina.

A grade tem oito horários por dia e cada série ocupa sempre o seu horário.
A esteira mantém as próximas 25 vagas da grade preenchidas — uns três dias de
publicação — divididas entre as séries donas de cada horário. Quando a fila
cai para um dia de reserva (oito publicações), ela entra em reposição e
produz um episódio por vez, com folga entre produções, até voltar a 25.
"""

import asyncio
import os
import threading
import time
from datetime import datetime, time as hora_do_dia, timedelta

import cofre
import grade
import posts

TETO = int(os.environ.get("ESTOQUE_TOTAL", "25"))
REPOR_EM = int(os.environ.get("ESTOQUE_MINIMO", "8"))
FOLGA = int(os.environ.get("ESTEIRA_FOLGA_MIN", "12")) * 60

COFRE, OBJETO = "docs", "esteira.json"

# O que a esteira fez/decidiu por último: painel e log leem daqui.
# Antes o retorno de puxar() era descartado pelo tique e todo motivo de
# não produzir (folga, cofre, cota, forja, vaga urgente) morria em silêncio
# com a fila 0/25 e o healthz verde.
ESTADO: dict = {"etapa": "parada", "motivo": "", "serie": "", "desde": 0.0, "erro": "", "produzidos": 0}
_PRODUZINDO = False
_TRAVA_MARCA = threading.Lock()


def _persistir(chave: str, valor: dict) -> None:
    """Grava uma chave do estado no esteira.json sem apagar as marcas.

    Em 19/12/2026 a esteira parou depois das 15:03 e de fora só se via
    repondo=true e o último sucesso: o motivo de cada volta morria na
    memória e no log da máquina do dono, e ninguém distinguia produção
    desligada, tique morto e produção falhando. Agora cada decisão e
    cada tique deixam rastro no cofre. Thread separada: gravar é HTTP
    síncrono e não pode congelar o loop do bot.
    """
    try:
        with _TRAVA_MARCA:
            dados = _marca()
            dados[chave] = valor
            cofre.gravar(COFRE, OBJETO, dados)
    except Exception as exc:
        print(f"[esteira] estado não persistiu no cofre: {exc}", flush=True)


def _persistir_async(chave: str, valor: dict) -> None:
    threading.Thread(target=_persistir, args=(chave, valor), daemon=True).start()


def _registrar(motivo: str, etapa: str = "aguardando", serie: str = "", erro: str = "", produzidos: int = 0) -> dict:
    ESTADO.update(etapa=etapa, motivo=motivo, serie=serie, desde=time.time(), erro=erro, produzidos=produzidos)
    print(f"[esteira] {motivo}", flush=True)
    try:
        import questao

        questao.ESTADO.update(motivo=motivo, esteira_etapa=etapa, esteira_serie=serie)
        if erro:
            questao.ESTADO.update(erro=erro)
    except Exception:
        pass
    _persistir_async("estado", dict(ESTADO))
    return {"ok": True, "produzidos": produzidos, "motivo": motivo}


def registrar_tique(producao_auto: bool, conta: dict) -> None:
    """Heartbeat do tique no cofre: prova que o relógio bateu e o que viu.

    Sem isto, PRODUCAO_AUTO=0 e tique morto são indistinguíveis de fora:
    os dois deixam a fila vazia, o healthz verde e nenhum rastro.
    """
    _persistir_async("tique", {
        "em": time.time(),
        "producao_auto": bool(producao_auto),
        "prontos": conta.get("prontos"),
        "teto": conta.get("teto"),
        "baixo": bool(conta.get("baixo")),
    })
    if not producao_auto:
        _registrar("produção desligada (PRODUCAO_AUTO=0): estoque fica como está", etapa="desligada")


def _e_video(item: dict) -> bool:
    endereco = (item.get("imagem") or "").split("?")[0].lower()
    return endereco.endswith((".mp4", ".mov", ".m4v"))


def proximos_slots(quantidade: int | None = None, agora: datetime | None = None) -> list[dict]:
    """As próximas vagas da grade, cada uma com a série dona do horário.

    A distribuição das 25 publicações sai daqui: três dias completos de grade
    e a primeira vaga do quarto dia, cada série no seu horário fixo.
    """
    quantidade = TETO if quantidade is None else quantidade
    agora = agora or posts._agora()
    slots: list[dict] = []
    dia = agora.date()
    # a grade lista a madrugada no fim do arco do dia; aqui a ordem é a do
    # relógio, para as 25 serem mesmo as próximas 25 a ir ao ar
    while len(slots) < quantidade + len(grade.HORARIOS):
        for item in grade.do_dia(dia):
            h, m = (int(parte) for parte in item["hora"].split(":"))
            instante = datetime.combine(dia, hora_do_dia(h, m), tzinfo=agora.tzinfo)
            if instante <= agora:
                continue
            slots.append(
                {
                    "quando": instante.isoformat(timespec="seconds"),
                    "hora": item["hora"],
                    "serie": item["serie"],
                }
            )
        dia += timedelta(days=1)
    slots.sort(key=lambda slot: slot["quando"])
    return slots[:quantidade]


def _ocupacao() -> dict[str, dict]:
    """Vaga da grade já preenchida, pela chave dia+hora."""
    ocupadas: dict[str, dict] = {}
    for item in posts.fila():
        quando = str(item.get("quando") or "")
        if len(quando) >= 16:
            ocupadas[quando[:16]] = item
    return ocupadas


def prontos(serie: str = "") -> list[dict]:
    """Publicações já na fila ocupando as próximas vagas da grade."""
    ocupadas = _ocupacao()
    itens = []
    for slot in proximos_slots():
        item = ocupadas.get(slot["quando"][:16])
        if item and str(item.get("serie") or "") == slot["serie"]:
            itens.append(item)
    if serie:
        itens = [i for i in itens if i.get("serie") == serie]
    return itens


def faltantes() -> list[dict]:
    """Vagas das próximas 25 ainda vazias, na ordem em que vão ao ar."""
    ocupadas = _ocupacao()
    return [
        slot
        for slot in proximos_slots()
        if slot["quando"][:16] not in ocupadas
    ]


def alvo(serie: str = "") -> int:
    """Quantas das 25 vagas são da série (pelo horário fixo dela)."""
    if not serie:
        return TETO
    return sum(1 for slot in proximos_slots() if slot["serie"] == serie)


def _series_de_video() -> list[str]:
    import series

    return [nome for nome in series.ORDEM if series.dados(nome).get("video")]


def nivel(serie: str = "") -> dict:
    quantidade = len(prontos(serie))
    teto = alvo(serie)
    if quantidade >= teto:
        estado = "cheio"
    elif quantidade >= max(1, teto // 2):
        estado = "medio"
    elif quantidade:
        estado = "baixo"
    else:
        estado = "vazio"
    proximo = posts.proximo() or {}
    return {
        "serie": serie,
        "prontos": quantidade,
        "alvo": teto,
        "faltam": max(0, teto - quantidade),
        "estado": estado,
        "proximo": {
            "quando": str(proximo.get("quando") or ""),
            "serie": str(proximo.get("serie") or ""),
            "video": str(proximo.get("imagem") or ""),
        },
    }


def _marca() -> dict:
    dados = cofre.ler(COFRE, OBJETO, dict, padrao={})
    return dados if isinstance(dados, dict) else {}


def _gravar_marca(dados: dict) -> None:
    try:
        cofre.gravar(COFRE, OBJETO, dados)
    except Exception:
        pass


def _repondo(total: int | None = None) -> bool:
    """Histerese da esteira: só repõe quando cai para um dia de reserva.

    Sem isso ela produziria a cada publicação que sai. Com isso, o lote de
    reposição acontece de três em três dias: caiu para oito, fabrica até 25
    e depois descansa enquanto a grade anda.
    """
    if total is None:
        total = len(prontos())
    dados = _marca()
    if total <= REPOR_EM:
        novo = True
    elif total >= TETO:
        novo = False
    else:
        novo = bool(dados.get("repondo", True))
    if dados.get("repondo") is not novo:
        dados["repondo"] = novo
        _gravar_marca(dados)
    return novo


def precisa_repor(serie: str = "") -> bool:
    if serie:
        return any(slot["serie"] == serie for slot in faltantes())
    return _repondo()


def _quando() -> float:
    try:
        return float(_marca().get("ultimo") or 0)
    except Exception:
        return 0.0


def esfriou(serie: str = "") -> bool:
    """A última produção já tem folga suficiente para a máquina respirar.

    A folga é da máquina, não da série: o motor e o modelo são os mesmos para todas.
    """
    return time.time() - _quando() >= FOLGA


def _anotar(serie: str, repondo: bool | None = None) -> None:
    dados = _marca()
    agora = str(time.time())
    dados["ultimo"] = agora
    dados[serie] = agora
    if repondo is not None:
        dados["repondo"] = repondo
    _gravar_marca(dados)


def _aberta(serie: str) -> bool:
    """Temporada que acabou não fecha o horário: abre temporada nova no mesmo slot.

    A Voz das Máquinas é eterna e só zera o total. As demais séries passam
    pelo rodízio em `questao.do_dia`, que abre a próxima temporada — com tema
    novo — sem deixar a vaga vazia.
    """
    import series
    import temporada

    if series.dados(serie).get("eterna") and temporada.acabou(serie):
        try:
            temporada.definir_total(serie, 0)
        except Exception:
            pass
    return True


def _candidatas() -> list[str]:
    """Séries com vaga vazia nas próximas 25, na ordem da primeira vaga."""
    vistas: list[str] = []
    for slot in faltantes():
        if slot["serie"] not in vistas:
            vistas.append(slot["serie"])
    return vistas


def proxima_serie() -> str:
    candidatas = _candidatas()
    return candidatas[0] if candidatas else ""


def _cofre_cheio() -> bool:
    """O Supabase free tem teto: sem folga no cofre, a esteira espera publicar."""
    try:
        import nuvem

        resumo = nuvem.resumo()
        return float(resumo.get("uso_mb") or 0) >= nuvem.LIMITE_MB * nuvem.FOLGA
    except Exception:
        return False


def _abrir_espaco_no_cofre() -> bool:
    """Cofre cheio não pode travar a esteira para sempre.

    Quem sobe o vídeo é o motor, então a limpeza de `nuvem.abrir_espaco`
    (apaga os mais antigos, protegendo a fila) nunca era chamada no caminho
    da esteira: cofre cheio recusava produzir e nada abria espaço. Aqui a
    esteira abre espaço ela mesma e só recusa se continuar sem folga.
    """
    try:
        import nuvem

        protegidos = set()
        for item in posts.fila():
            for campo in ("imagem", "capa"):
                endereco = str(item.get(campo) or "").split("?")[0].rstrip("/")
                if endereco:
                    protegidos.add(endereco.rsplit("/", 1)[-1])
        # folga para um vídeo grande do motor, não só para um card
        nuvem.abrir_espaco(50, protegidos=protegidos)
    except Exception as exc:
        print(f"[esteira] não abri espaço no cofre: {exc}", flush=True)
    return not _cofre_cheio()


async def _produzir(slot: dict) -> dict | None:
    serie, hora, quando = slot["serie"], slot["hora"], slot["quando"]
    import entrada

    do_dono = await asyncio.to_thread(entrada.usar_na_vaga, serie, quando)
    if do_dono is not None:
        return do_dono
    if serie == "comercial":
        import comercial

        return await comercial.do_comercial(hora, quando=quando)
    if serie == "eugenia":
        import eugenia

        return await asyncio.to_thread(eugenia.publicar_slot, hora, quando)
    import questao

    return await questao.do_dia(serie=serie, hora=hora, quando=quando)


def contagem() -> dict:
    """A primeira coisa que o cron vê: quantos vídeos prontos tem na fila."""
    total = len(prontos())
    return {"prontos": total, "teto": TETO, "repor_em": REPOR_EM, "baixo": _repondo(total)}


def plano() -> dict:
    """Conta, decide se precisa trabalhar e aponta a vaga vazia que manda.

    Sem estoque baixo, não trabalha. Com estoque baixo, a primeira vaga
    vazia das próximas 25 diz o horário e a série que precisam de episódio.
    """
    conta = contagem()
    vagas = faltantes() if conta["baixo"] else []
    vaga = vagas[0] if vagas else None
    return {
        **conta,
        "precisa_trabalhar": bool(vaga),
        "vagas_vazias": len(vagas),
        "vaga": vaga,
        "serie": vaga["serie"] if vaga else "",
        "hora": vaga["hora"] if vaga else "",
        "quando": vaga["quando"] if vaga else "",
    }


async def puxar() -> dict:
    """Só produz se estiver baixo: primeiro conta, depois decide.

    Uma produção por vez de verdade: chamada com outra em curso NÃO
    empilha tarefa esperando lock por 30 min — registra o motivo e sai.
    Todo caminho de saída registra motivo em ESTADO + log: a esteira
    nunca mais morre em silêncio.
    """
    global _PRODUZINDO
    if _PRODUZINDO:
        # não sobrescreve o ESTADO da produção em curso: só anota a recusa
        motivo = f"já tem produção da esteira em curso ({ESTADO.get('serie') or '?'}: {ESTADO.get('motivo') or ESTADO.get('etapa')}); não empilho outra"
        ESTADO["recusado"] = motivo
        print(f"[esteira] {motivo}", flush=True)
        return {"ok": True, "produzidos": 0, "motivo": motivo}
    _PRODUZINDO = True
    try:
        return await _puxar_uma_vez()
    except Exception as exc:
        _registrar(f"produção quebrou: {type(exc).__name__}: {exc}", etapa="erro", erro=f"{type(exc).__name__}: {exc}")
        raise
    finally:
        _PRODUZINDO = False


async def _puxar_uma_vez() -> dict:
    import questao

    # plano/faltantes/cofre sao leituras sincronas do Supabase: no loop
    # elas congelavam healthz e painel por minutos a cada tique
    conta = await asyncio.to_thread(plano)
    total = conta["prontos"]
    if not conta["baixo"]:
        return {**_registrar(f"estoque com {total}/{TETO}: reposição só ao cair para {REPOR_EM}"), "contagem": conta}
    if not await asyncio.to_thread(esfriou):
        falta = max(0, int(FOLGA - (time.time() - _quando())))
        return {**_registrar(f"folga da esteira: faltam {falta // 60}min para a próxima produção (estoque {total}/{TETO})"), "contagem": conta}
    vagas = await asyncio.to_thread(faltantes)
    if not vagas:
        return {**_registrar(f"nenhuma vaga vazia nas próximas {TETO} publicações (estoque {total}/{TETO})"), "contagem": conta}
    if await asyncio.to_thread(_cofre_cheio) and not await asyncio.to_thread(_abrir_espaco_no_cofre):
        return {**_registrar("cofre do Supabase sem folga mesmo depois de abrir espaço; produção segurada"), "contagem": conta}
    if getattr(questao, "em_espera", None) and questao.em_espera():
        return {**_registrar("cota do modelo estourada; produção segurada até a cota voltar"), "contagem": conta}
    forja = getattr(questao, "_UM_POR_VEZ", None)
    if forja is not None and forja.locked():
        return {**_registrar(f"já tem episódio na forja ({questao.ESTADO.get('serie') or '?'} em {questao.ESTADO.get('etapa') or '?'}); não empilho outra produção"), "contagem": conta}
    falhas: list[str] = []
    for slot in vagas:
        if len(falhas) >= 3:
            # teto por volta: sem ele, uma volta tenta as 25 vagas em
            # sequência (horas na CPU fraca) e a próxima volta — que
            # recolheria corte pronto e a vaga mais próxima — nunca chega
            return {
                **_registrar(
                    "nenhuma vaga saiu nesta volta (teto de 3 falhas): " + "; ".join(falhas[:3]),
                    etapa="erro", erro="; ".join(falhas[:3]),
                ),
                "contagem": conta,
            }
        serie = slot["serie"]
        await asyncio.to_thread(_aberta, serie)
        _registrar(f"produzindo {serie} para a vaga {slot['quando']} (estoque {total}/{TETO})", etapa="produzindo", serie=serie)
        try:
            pronto = await _produzir(slot)
        except Exception as exc:
            falhas.append(f"{serie} {slot['quando']}: {type(exc).__name__}: {exc}")
            print(f"[esteira] {serie} não saiu: {exc}", flush=True)
            pronto = None
        if not pronto:
            if not falhas or not falhas[-1].startswith(f"{serie} {slot['quando']}"):
                falhas.append(f"{serie} {slot['quando']}: produtor devolveu nada (sem episódio)")
            # prioridade absoluta à vaga mais próxima: se ela vai ao ar em
            # até 2h e não saiu, não fabrica dia distante no lugar — a
            # próxima batida tenta a urgente de novo
            try:
                instante = datetime.fromisoformat(slot["quando"])
            except ValueError:
                instante = None
            if instante and instante - posts._agora() <= timedelta(hours=2):
                return {
                    **_registrar(
                        f"vaga urgente {serie} {slot['quando']} não saiu ({falhas[-1]}); tentando ela de novo antes de qualquer outra",
                        etapa="erro", serie=serie, erro=falhas[-1],
                    ),
                    "contagem": conta,
                }
            continue
        await asyncio.to_thread(lambda: _anotar(serie, repondo=len(prontos()) < TETO))
        return {
            **_registrar(f"{serie} entrou na fila para {slot['quando']}", etapa="pronto", serie=serie, produzidos=1),
            "serie": serie,
            "hora": slot["hora"],
            "quando": slot["quando"],
            "nivel": await asyncio.to_thread(nivel),
        }
    return {
        **_registrar(
            "nenhuma vaga saiu nesta volta: " + "; ".join(falhas[:4]),
            etapa="erro", erro="; ".join(falhas[:4]),
        ),
        "contagem": conta,
    }

def producao_do_dia() -> int:
    """Quantos episódios a esteira já produziu hoje (para o painel)."""
    hoje = datetime.now().strftime("%Y-%m-%d")
    total = 0
    for nome, valor in _marca().items():
        if nome in {"ultimo", "repondo"}:
            continue
        try:
            if datetime.fromtimestamp(float(valor)).strftime("%Y-%m-%d") == hoje:
                total += 1
        except Exception:
            continue
    return total
