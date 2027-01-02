"""Reel de teste (trial) do Instagram: contrato único do fluxo.

O dono corrigiu em 02/01/2027: nada de publicar manual nem fingir
teste com reel normal. Quem faz é o caminho normal: roteiro
programado marcado como trial -> motor produz o episódio -> fila
preserva a marca -> publicador cria o container REELS com
``trial_params`` (sem ``share_to_feed``) e só aceita o recibo se a
Meta confirmar ``is_shared_to_feed=false``. Sem confirmação, erro
alto e nenhuma republicação automática do mesmo episódio.
"""

ESTRATEGIAS = ("MANUAL", "SS_PERFORMANCE")


def normalizar(dados: dict | None) -> tuple[bool, str]:
    """Lê a marca de trial de roteiro/episódio/item da fila.

    Aceita os nomes que já circulam nas conversas (``trial_reel``,
    ``reel_teste``, ``trial``) e devolve sempre o par canônico
    ``(trial_reel, trial_graduation_strategy)``. Estratégia inválida
    é erro de entrada, nunca chute silencioso.
    """
    dados = dados or {}
    trial = any(dados.get(campo) is True
                for campo in ("trial_reel", "reel_teste", "trial"))
    estrategia = str(
        dados.get("trial_graduation_strategy")
        or dados.get("graduation_strategy")
        or "MANUAL").strip().upper()
    if estrategia not in ESTRATEGIAS:
        raise ValueError(
            "trial_graduation_strategy precisa ser MANUAL ou "
            f"SS_PERFORMANCE, veio {estrategia!r}")
    return trial, estrategia


def campos(dados: dict | None) -> dict:
    trial, estrategia = normalizar(dados)
    return {"trial_reel": trial,
            "trial_graduation_strategy": estrategia}
