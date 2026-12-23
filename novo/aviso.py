"""Aviso de publicação no Telegram do dono.

O aplicativo novo subiu sem isto: o aviso existia no app anterior
(`_avisar_publicado` + `alerta.mandar`) e ficou para trás, então a
máquina publicava e o dono não ficava sabendo (cobrado em
20/12/2026). Mesmas variáveis de sempre, nada novo pra configurar:
TELEGRAM_TOKEN e TELEGRAM_DONO, que já estão no .env do bot.

Lei 1: tempo máximo e chave única. O recibo `aviso_telegram` vai
gravado no item publicado; item já avisado não avisa de novo.
Falha de aviso nunca derruba a publicação: volta como erro alto
pra quem chamou registrar.
"""
import json
import os
import urllib.request

API = "https://api.telegram.org"
TETO_SEG = 15


def configurado():
    return bool((os.environ.get("TELEGRAM_TOKEN") or "").strip()
                and (os.environ.get("TELEGRAM_DONO") or "").strip())


NOMES_CANAL = {"instagram": "Instagram", "pagina": "Facebook",
               "youtube": "YouTube"}


def texto_publicado(item):
    canais = ", ".join(NOMES_CANAL.get(c, c)
                       for c in (item.get("canais_ok") or [])) or "?"
    tema = (item.get("tema") or "").strip()
    legenda = (item.get("legenda") or "").strip().split("\n")[0]
    linhas = ["Saiu na rua. ✅",
              f"Série: {item.get('serie') or '?'}",
              f"Onde: {canais}"]
    if tema:
        linhas.append(f"Tema: {tema}")
    elif legenda:
        linhas.append(legenda[:200])
    if item.get("quando"):
        linhas.append(f"Horário da vaga: {item['quando']}")
    return "\n".join(linhas)


def _enviar(texto, teto=TETO_SEG):
    token = (os.environ.get("TELEGRAM_TOKEN") or "").strip()
    dono = (os.environ.get("TELEGRAM_DONO") or "").strip()
    corpo = json.dumps({"chat_id": dono, "text": texto[:4000],
                        "disable_web_page_preview": True}).encode()
    req = urllib.request.Request(
        f"{API}/bot{token}/sendMessage", data=corpo, method="POST",
        headers={"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=teto) as r:
        dados = json.loads(r.read().decode("utf-8") or "{}")
    if not dados.get("ok"):
        raise RuntimeError(f"telegram recusou: {str(dados)[:200]}")
    return str((dados.get("result") or {}).get("message_id") or "ok")


def avisar_publicado(item, enviar=None):
    """Manda o aviso uma vez só. Devolve (recibo, erro).

    recibo preenchido = avisado (ou já estava avisado).
    erro preenchido = não avisou, com o motivo, sem exceção.
    """
    if item.get("aviso_telegram"):
        return item["aviso_telegram"], ""
    if not configurado():
        return "", "TELEGRAM_TOKEN/TELEGRAM_DONO ausente no .env do bot"
    try:
        recibo = (enviar or _enviar)(texto_publicado(item))
    except Exception as exc:
        return "", f"aviso telegram falhou: {exc}"[:300]
    return recibo, ""


def texto_barrado(item, motivos, vezes=1):
    linhas = ["Trava barrou um episódio. ⛔",
              f"Série: {item.get('serie') or '?'}",
              f"Vaga: {item.get('quando') or '?'}"]
    if item.get("tema"):
        linhas.append(f"Tema: {item['tema']}")
    linhas += [f"- {m}" for m in motivos]
    if vezes >= 2:
        linhas.append(
            f"PROBLEMA REAL: mesma vaga barrada {vezes}x seguidas; "
            "não vou liberar material qualquer pra preencher.")
    else:
        linhas.append("Vaga segurada pra refazer; nada torto foi ao ar.")
    return "\n".join(linhas)


def texto_longo(item):
    linhas = ["História longa no YouTube. 🎬",
              f"Título: {item.get('titulo') or '?'}"]
    if item.get("tema"):
        linhas.append(f"Tema: {item['tema']}")
    if item.get("youtube"):
        linhas.append(item["youtube"])
    if item.get("duracao_s"):
        linhas.append(f"Duração: {float(item['duracao_s']) / 60:.1f} min")
    return "\n".join(linhas)


def avisar_longo_publicado(item, enviar=None):
    """Aviso do formato longo, uma vez só (recibo, erro)."""
    if item.get("aviso_telegram"):
        return item["aviso_telegram"], ""
    if not configurado():
        return "", "TELEGRAM_TOKEN/TELEGRAM_DONO ausente no .env do bot"
    try:
        recibo = (enviar or _enviar)(texto_longo(item))
    except Exception as exc:
        return "", f"aviso telegram falhou: {exc}"[:300]
    return recibo, ""


def avisar_longo_erro(item, enviar=None):
    """Falha definitiva de um roteiro longo (5 tentativas)."""
    if not configurado():
        return "", "TELEGRAM_TOKEN/TELEGRAM_DONO ausente no .env do bot"
    texto = ("História longa falhou de vez. ⛔\n"
             f"Título: {item.get('titulo') or '?'}\n"
             f"Erro: {item.get('erro') or '?'}\n"
             f"Tentativas: {item.get('tentativas') or '?'}")
    try:
        recibo = (enviar or _enviar)(texto)
    except Exception as exc:
        return "", f"aviso telegram falhou: {exc}"[:300]
    return recibo, ""


def avisar_barrado(item, motivos, vezes=1, enviar=None):
    """Motivo concreto pro dono, uma vez por bloqueio. (recibo, erro)"""
    if not configurado():
        return "", "TELEGRAM_TOKEN/TELEGRAM_DONO ausente no .env do bot"
    try:
        recibo = (enviar or _enviar)(texto_barrado(item, motivos, vezes))
    except Exception as exc:
        return "", f"aviso de trava falhou: {exc}"[:300]
    return recibo, ""
