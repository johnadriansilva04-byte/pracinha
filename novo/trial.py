"""Reel de teste (trial) do Instagram: contrato único do fluxo.

Ordens do dono em 02/01/2027, em sequência:

1. Nada de publicar manual nem fingir teste com reel normal: quem
   faz é o caminho normal (roteiro programado -> motor -> fila ->
   publicador).
2. TODO Reel do Instagram nasce primeiro como Reel de teste.
   Facebook/YouTube/TikTok/Pinterest seguem normais. Só sai normal
   no Instagram quem pedir explicitamente ``trial_reel=false``.
3. Script/vigia avalia o trial: bateu o limiar de visualizações,
   compartilha pra todo mundo.

Limite real da API (conferido em 02/01/2027): a Content Publishing
API cria trial com ``trial_params`` desde 03/12/2025, mas NÃO existe
chamada de API pra graduar um trial MANUAL — graduar é o botão
"Share to everyone" no app. A única graduação automática é
``SS_PERFORMANCE``: a própria Meta compartilha com os seguidores se
o reel performar bem nas primeiras 72h (critério dela, por views).
Por isso o padrão é SS_PERFORMANCE e o vigia (novo/vigia_trial.py)
mede views/status: detecta a graduação da Meta e, se bater o nosso
limiar sem graduar, avisa o dono uma vez só pra tocar em
"Share to everyone" — sem republicar, sem duplicar, sem fingir.

Limiar dinâmico do dono (02/01/2027), views somando Instagram +
Facebook do mesmo episódio, em até 72h: base 1.000; com comentário
cai pra 500; com 5 curtidas cai pra 800; com 10 curtidas cai pra
500. Vale o menor limiar aplicável, sem empilhar abaixo de 500.
YouTube segue normal e entra só como acompanhamento, fora do
limiar. Base configurável por TRIAL_LIMIAR_VIEWS no .env do bot.
"""
import os

ESTRATEGIAS = ("MANUAL", "SS_PERFORMANCE")
ESTRATEGIA_PADRAO = "SS_PERFORMANCE"
LIMIAR_VIEWS = 1000
JANELA_HORAS = 72
INTERVALO_CONSULTA_S = 1800


def limiar_views() -> int:
    try:
        return max(1, int(os.environ.get("TRIAL_LIMIAR_VIEWS")
                          or LIMIAR_VIEWS))
    except ValueError:
        return LIMIAR_VIEWS


def normalizar(dados: dict | None) -> tuple[bool, str]:
    """Lê a marca de trial de roteiro/episódio/item da fila.

    Padrão (campo ausente): trial SS_PERFORMANCE — todo Reel do
    Instagram nasce teste. ``trial_reel=false`` explícito (ou
    ``reel_teste``/``trial`` false) é o único opt-out pra normal.
    Estratégia inválida é erro de entrada, nunca chute silencioso.
    """
    dados = dados or {}
    campos_marca = ("trial_reel", "reel_teste", "trial")
    eh_trial = not (
        any(dados.get(c) is False for c in campos_marca)
        and not any(dados.get(c) is True for c in campos_marca))
    estrategia = str(
        dados.get("trial_graduation_strategy")
        or dados.get("graduation_strategy")
        or ESTRATEGIA_PADRAO).strip().upper()
    if estrategia not in ESTRATEGIAS:
        raise ValueError(
            "trial_graduation_strategy precisa ser MANUAL ou "
            f"SS_PERFORMANCE, veio {estrategia!r}")
    return eh_trial, estrategia


def campos(dados: dict | None) -> dict:
    eh_trial, estrategia = normalizar(dados)
    return {"trial_reel": eh_trial,
            "trial_graduation_strategy": estrategia}


def limiar_dinamico(curtidas=0, comentarios=0) -> int:
    """Menor limiar aplicável: comentário/10 curtidas -> 500,
    5 curtidas -> 800, senão a base (1.000). Nunca abaixo de 500
    quando a base é a padrão; base menor configurada vence."""
    base = limiar_views()
    candidatos = [base]
    if (comentarios or 0) >= 1:
        candidatos.append(500)
    if (curtidas or 0) >= 10:
        candidatos.append(500)
    elif (curtidas or 0) >= 5:
        candidatos.append(800)
    return min(candidatos)
