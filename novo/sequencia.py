"""Série em sequência: mestre de 3 minutos cortado em 5 partes.

Ordem do dono (19/12/2026): em todas as séries, por ordem da grade,
uma de cada vez, sem pular. Começou pelo Brasil (07:00, primeira da
grade); as outras entram na ordem — Personagens, Guerra, Comercial,
Memes, Leis, Voz das Máquinas — cada uma com seu mestre provado.

Desenho: um tema, um filme casado uma vez, roteiro-mestre de
3:00-3:30 cortado em 5 partes de 36-42s no mesmo horário, uma por
dia, parte continuando a anterior sem saudação nem recapitulação.
Cada parte fecha em pergunta específica + um CTA só: a pergunta é
o motivo de voltar amanhã (ataque ao flop de retenção/conversa).
"""
from . import grade

PARTES = 5
# Ordem de implantação = ordem da grade. Não pular série.
ORDEM = [serie for serie, _, _ in grade.SERIES]


def validar_mestre(partes, aprovar_parte):
    """Mestre aprovado ou erro alto: 5 partes, mesmo filme, 3min+.

    aprovar_parte(roteiro) valida cada parte (palavras, CTA único,
    pergunta, fala sem soletração). Duração estimada pela voz:
    ~3,14 palavras/s + pausas; mestre fora de 3:00-3:30 reprova.
    """
    if len(partes) != PARTES:
        raise RuntimeError(
            f"sequencia: mestre com {len(partes)} partes, sao {PARTES}")
    numeros = [p.get("sequencia", {}).get("parte") for p in partes]
    if numeros != [1, 2, 3, 4, 5]:
        raise RuntimeError(f"sequencia: partes fora de ordem {numeros}")
    mestres = {p["sequencia"].get("mestre") for p in partes}
    if len(mestres) != 1:
        raise RuntimeError(f"sequencia: mais de um mestre {mestres}")
    buscas = {tuple(p.get("busca") or []) for p in partes}
    if len(buscas) != 1:
        raise RuntimeError("sequencia: filme nao e o mesmo nas 5 partes")
    aprovadas = [aprovar_parte(p) for p in partes]
    palavras = sum(p["palavras"] for p in aprovadas)
    duracao_est = palavras / 3.14 + PARTES * 2.5
    if not 180 <= duracao_est <= 245:  # + pauta/vinheta por parte
        raise RuntimeError(
            f"sequencia: mestre estimado em {duracao_est:.0f}s, "
            "fora da faixa do mestre")
    trechos = [(p.get("trecho") or {}).get("inicio_s", 0) for p in partes]
    if trechos != sorted(trechos):
        raise RuntimeError("sequencia: trechos do filme nao avancam")
    return {"mestre": mestres.pop(), "partes": aprovadas,
            "palavras": palavras, "duracao_estimada_s": round(duracao_est),
            "aprovado": True}


def proxima_parte(partes, temas_usados):
    """Menor parte ainda não usada; sequência não pula nem repete.

    Parte cancelada não entra em temas_usados (fix da esteira), então
    ela volta a ser a próxima — refaz a mesma parte, não a seguinte.
    """
    for parte in sorted(partes,
                        key=lambda p: p["sequencia"]["parte"]):
        if parte.get("tema") not in temas_usados and not parte.get("usado"):
            return parte
    return None
