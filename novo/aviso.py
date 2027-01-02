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
import hashlib
import html
import json
import os
import time
import urllib.request

import cofre

API = "https://api.telegram.org"
TETO_SEG = 15


def configurado():
    return bool((os.environ.get("TELEGRAM_TOKEN") or "").strip()
                and (os.environ.get("TELEGRAM_DONO") or "").strip())


NOMES_CANAL = {"instagram": "Instagram", "pagina": "Facebook",
               "youtube": "YouTube", "pinterest": "Pinterest",
               "tiktok": "TikTok"}


def _esc(valor) -> str:
    """Texto dinâmico não pode quebrar o parse_mode HTML do Telegram."""
    return html.escape(str(valor or ""))


def texto_publicado(item):
    canais = ", ".join(NOMES_CANAL.get(c, c)
                       for c in (item.get("canais_ok") or [])) or "?"
    tema = (item.get("tema") or "").strip()
    legenda = (item.get("legenda") or "").strip().split("\n")[0]
    linhas = ["🎬 <b>Saiu na rua!</b>", "",
              f"📺 <b>Série:</b> {_esc(item.get('serie') or '?')}",
              f"📍 <b>Onde:</b> {_esc(canais)}"]
    if tema:
        linhas.append(f"🗂 <b>Tema:</b> {_esc(tema)}")
    elif legenda:
        linhas.append(f"✍️ {_esc(legenda[:200])}")
    if item.get("quando"):
        linhas.append(f"🕐 <b>Horário da vaga:</b> {_esc(item['quando'])}")
    return "\n".join(linhas)


def texto_produzido(episodio):
    """Um episódio saiu do motor e entrou na fila."""
    linhas = ["✅ <b>Vídeo novo na fila</b>", "",
              f"📺 <b>Série:</b> {_esc(episodio.get('serie') or '?')}"]
    if episodio.get("tema"):
        linhas.append(f"🗂 <b>Tema:</b> {_esc(episodio['tema'])}")
    if episodio.get("quando"):
        linhas.append(f"🕐 <b>Vaga:</b> {_esc(episodio['quando'])}")
    if episodio.get("duracao_s"):
        linhas.append(f"⏱ <b>Duração:</b> {float(episodio['duracao_s']):.0f}s")
    if episodio.get("palavras"):
        linhas.append(f"✍️ <b>Roteiro:</b> {_esc(episodio['palavras'])} palavras")
    linhas += ["", "Sai sozinho na vaga marcada."]
    return "\n".join(linhas)


def avisar_produzido(episodio, enviar=None):
    """Vídeo pronto na fila NÃO avisa o dono (ordem dele em
    25/12/2026: "não quero saber de vídeo novo na fila"). Aviso no
    Telegram é só publicação que saiu e falha real. Função fica
    como no-op pra quem chama não quebrar."""
    return "", ""


def texto_grade_preenchida(dia, vagas):
    """Mensagem pequena e bonita (ordem do dono em 25/12/2026): só
    quando a grade inteira do dia estiver preenchida, com os
    horários certinhos."""
    try:
        a, m, d = dia.split("-")
        dia = f"{d}/{m}"
    except Exception:
        pass
    icones = {"CIÊNCIA": "🔬", "PERSONAGENS": "🎭", "GUERRA": "🪖",
              "COMERCIAL": "🛒", "MÁQUINAS": "🤖", "BRASIL": "🇧🇷"}
    linhas = [f"🐍 <b>Grade de {dia} preenchida</b> ✅", ""]
    for hora, serie in vagas:
        linhas.append(f"{icones.get(serie, '🎬')} <b>{hora}</b> {_esc(serie)}")
    linhas += ["", "Sai tudo sozinho, na hora marcada. 🚀"]
    return "\n".join(linhas)


def avisar_grade_preenchida(dia, vagas, enviar=None, agora=None):
    return _uma_vez("grade", dia, "preenchida",
                    texto_grade_preenchida(dia, vagas), enviar, agora)


def texto_falha(etapa, chave, motivo, nota=""):
    linhas = ["❌ <b>Um episódio não passou</b>", "",
              f"⚙️ <b>Etapa:</b> {_esc(etapa)}",
              f"🔑 <b>Episódio:</b> {_esc(chave or '?')}",
              f"❌ <b>Motivo:</b> {_esc(str(motivo or '?')[:300])}", ""]
    if nota:
        linhas.append(f"🚨 {_esc(nota)}")
    else:
        linhas += ["Sigo tentando sozinho no próximo ciclo.",
                   "O mesmo erro volta aqui a cada 6h enquanto durar."]
    return "\n".join(linhas)


# Falha repetida a cada minuto viraria spam: a mesma etapa+episódio+motivo
# avisa uma vez por janela. A memória cobre a vida do processo; o cofre
# cobre reinício (sem nuvem, a memória basta).
_FALHAS = {}
_BUCKET, _OBJETO = "avisos", "falhas.json"
_JANELA_S = 6 * 3600


def _marca(etapa, chave, motivo):
    return hashlib.sha256(
        f"{etapa}|{chave}|{str(motivo or '')[:160]}".encode()).hexdigest()[:16]


def _arquivo_local():
    return (os.environ.get("AVISO_ESTADO_LOCAL")
            or "/data/avisos-falhas.json")


def _ler_local() -> dict:
    try:
        with open(_arquivo_local(), encoding="utf-8") as f:
            dados = json.load(f)
        return dados if isinstance(dados, dict) else {}
    except Exception:
        return {}


def _gravar_local(salvo: dict) -> None:
    try:
        caminho = _arquivo_local()
        os.makedirs(os.path.dirname(caminho) or ".", exist_ok=True)
        tmp = caminho + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(salvo, f)
        os.replace(tmp, caminho)
    except Exception:
        pass


def _ja_avisou(marca, agora, janela=_JANELA_S):
    visto = _FALHAS.get(marca)
    if visto and agora - visto < janela:
        return True
    # Arquivo local primeiro: sobrevive restart/deploy e cofre fora
    # do ar não libera alerta duplicado (cobrado em 25/12 23:34).
    quando = _ler_local().get(marca)
    if quando and agora - float(quando) < janela:
        return True
    try:
        salvo = cofre.ler(_BUCKET, _OBJETO, dict, padrao={}) or {}
    except Exception:
        salvo = {}
    quando = salvo.get(marca)
    return bool(quando) and agora - float(quando) < janela


def _lembrar(marca, agora):
    _FALHAS[marca] = agora
    local = _ler_local()
    local[marca] = agora
    local = {k: v for k, v in local.items()
             if agora - float(v) < 7 * 24 * 3600}
    _gravar_local(local)
    try:
        salvo = cofre.ler(_BUCKET, _OBJETO, dict, padrao={}) or {}
    except Exception:
        salvo = {}
    salvo[marca] = agora
    salvo = {k: v for k, v in salvo.items()
             if agora - float(v) < 7 * 24 * 3600}
    try:
        cofre.gravar(_BUCKET, _OBJETO, salvo)
    except Exception:
        pass


# Erro transitório não é falha do episódio: rede/cofre timeout,
# motor ocupado e chave divergente se resolvem sozinhos no próximo
# ciclo. Alertar isso no celular do dono é spam (cobrado em
# 25/12/2026 23:16) — silêncio, o sistema segue tentando.
_TRANSITORIO = ("timed out", "timeout", "cofre ilegivel",
                "motor ocupado", "409", "chave do motor",
                "urlopen error", "temporarily", "502", "503", "530",
                # Conexão caiu no meio (motor reiniciando/deploy):
                # 26/12/2026 "Remote end closed connection without
                # response" pingou no celular e queimou tentativa.
                "remote end closed", "connection reset",
                "connection aborted", "connection refused",
                "broken pipe", "eof occurred", "name or service not known",
                "temporary failure in name resolution",
                "network is unreachable", "connection closed")


def eh_transitorio(motivo) -> bool:
    """Erro de conexão/espera: retenta sozinho, sem alerta e sem
    queimar tentativa — mesma lista pro aviso e pra produção."""
    texto = str(motivo or "").lower()
    return any(t in texto for t in _TRANSITORIO)


def avisar_falha(etapa, chave, motivo, enviar=None, agora=None, nota=""):
    """Erro de episódio NÃO pinga o dono (ordem 29/12/2026): celular
    só grade preenchida, publicação que saiu e falha real que precisa
    dele. Erro fica no registro; conserto é na causa, não no aviso."""
    return "", ""


def texto_recuperado(chave, motivo):
    return "\n".join([
        "🔁 <b>Roteiro preso, retomado</b>", "",
        f"🔑 <b>Episódio:</b> {_esc(chave or '?')}",
        f"ℹ️ <b>O que houve:</b> {_esc(motivo or '?')}", "",
        "Voltou pra fila de produção e sai na vaga marcada."])


def avisar_recuperado(chave, motivo, enviar=None, agora=None):
    """Retomada automática não pinga o dono (ordem 29/12/2026)."""
    return "", ""


def _uma_vez(etapa, chave, motivo, texto, enviar=None, agora=None,
             janela=_JANELA_S):
    agora = time.time() if agora is None else agora
    marca = _marca(etapa, chave, motivo)
    if _ja_avisou(marca, agora, janela):
        return "", ""
    if not configurado():
        return "", "TELEGRAM_TOKEN/TELEGRAM_DONO ausente no .env do bot"
    try:
        recibo = (enviar or _enviar)(texto)
    except Exception as exc:
        return "", f"aviso de falha falhou: {exc}"[:300]
    _lembrar(marca, agora)
    return recibo, ""


def _enviar(texto, teto=TETO_SEG):
    token = (os.environ.get("TELEGRAM_TOKEN") or "").strip()
    dono = (os.environ.get("TELEGRAM_DONO") or "").strip()
    corpo = json.dumps({"chat_id": dono, "text": texto[:4000],
                        "parse_mode": "HTML",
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


def _motivo_canal(erro):
    """Motivo de gente pro canal que faltou, sem despejar JSON cru."""
    texto = str(erro or "")
    baixo = texto.lower()
    if "boards:write" in baixo:
        return "sem permissão de board no token — reautorizar em /pinterest/auth"
    if "spam_risk" in baixo:
        return "TikTok barrou por spam_risk (app ainda sem auditoria)"
    if "sem capa" in baixo:
        return "episódio sem capa pra virar Pin"
    if "401" in texto or "403" in texto:
        return "token recusado (401/403) — reautorizar o canal"
    return texto.split(": ", 1)[-1][:120] or "erro sem detalhe"


def texto_parcial(item, falhos):
    """Saiu em parte: o que foi ao ar, o que faltou e POR QUE faltou.

    `falhos` aceita "canal: erro" (motivo registrado) ou so o canal.
    Sem o motivo o dono so via "Faltou: Pinterest, tiktok" e nao
    tinha como agir (26/12: era escopo boards:write + spam_risk).
    """
    canais = ", ".join(NOMES_CANAL.get(c, c)
                       for c in (item.get("canais_ok") or [])) or "?"
    partes = []
    for f in falhos or []:
        canal, _, resto = str(f).partition(":")
        nome = NOMES_CANAL.get(canal.strip(), canal.strip())
        partes.append(f"{nome} ({_motivo_canal(f)})" if resto else nome)
    faltou = ", ".join(partes) or "?"
    linhas = ["⚠️ <b>Saiu em parte</b>", "",
              f"✅ <b>Foi ao ar:</b> {_esc(canais)}",
              f"⏳ <b>Faltou:</b> {_esc(faltou)}",
              f"📺 <b>Série:</b> {_esc(item.get('serie') or '?')}"]
    if item.get("tema"):
        linhas.append(f"🗂 <b>Tema:</b> {_esc(item['tema'])}")
    linhas.append("")
    linhas.append("Tento de novo sozinho no próximo ciclo.")
    return "\n".join(linhas)


def avisar_parcial(item, falhos, enviar=None):
    """Parcial não pinga o dono (ordem 29/12/2026); fica no registro."""
    return "", ""
    # codigo antigo abaixo, inalcancavel de proposito
    if item.get("aviso_parcial"):
        return item["aviso_parcial"], ""
    if not configurado():
        return "", "TELEGRAM_TOKEN/TELEGRAM_DONO ausente no .env do bot"
    try:
        recibo = (enviar or _enviar)(texto_parcial(item, falhos))
    except Exception as exc:
        return "", f"aviso parcial falhou: {exc}"[:300]
    return recibo, ""


def texto_barrado(item, motivos, vezes=1):
    linhas = ["⛔ <b>A trava barrou um episódio</b>", "",
              f"📺 <b>Série:</b> {_esc(item.get('serie') or '?')}",
              f"🕐 <b>Vaga:</b> {_esc(item.get('quando') or '?')}"]
    if item.get("tema"):
        linhas.append(f"🗂 <b>Tema:</b> {_esc(item['tema'])}")
    linhas += [f"• {_esc(m)}" for m in motivos]
    if vezes >= 2:
        linhas.append(
            f"🚨 <b>PROBLEMA REAL:</b> mesma vaga barrada {vezes}x "
            "seguidas; não vou liberar material qualquer pra "
            "preencher.")
    else:
        linhas.append("Vaga segurada pra refazer; "
                      "nada torto foi ao ar.")
    return "\n".join(linhas)


def texto_longo(item):
    linhas = ["🎬 <b>História longa no YouTube!</b>", ""]
    if item.get("titulo"):
        linhas.append(f"📺 <b>{_esc(item['titulo'])}</b>")
        linhas.append("")
    if item.get("tema"):
        linhas.append(f"🗂 <b>Tema:</b> {_esc(item['tema'])}")
    if item.get("youtube"):
        linhas.append(f"🔗 {_esc(item['youtube'])}")
    if item.get("duracao_s"):
        linhas.append(
            f"⏱ <b>Duração:</b> {float(item['duracao_s']) / 60:.1f} min")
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
    """Erro de longo não pinga o dono (ordem 29/12/2026)."""
    return "", ""
    # codigo antigo abaixo, inalcancavel de proposito
    if not configurado():
        return "", "TELEGRAM_TOKEN/TELEGRAM_DONO ausente no .env do bot"
    texto = ("🚨 <b>História longa falhou de vez</b>\n\n"
             f"📺 <b>Título:</b> {_esc(item.get('titulo') or '?')}\n"
             f"❌ <b>Erro:</b> {_esc(item.get('erro') or '?')}\n"
             f"🔁 <b>Tentativas:</b> {_esc(item.get('tentativas') or '?')}")
    try:
        recibo = (enviar or _enviar)(texto)
    except Exception as exc:
        return "", f"aviso telegram falhou: {exc}"[:300]
    return recibo, ""


def avisar_barrado(item, motivos, vezes=1, enviar=None):
    """Trava não pinga o dono (ordem 29/12/2026); fica no registro."""
    return "", ""
    # codigo antigo abaixo, inalcancavel de proposito
    if not configurado():
        return "", "TELEGRAM_TOKEN/TELEGRAM_DONO ausente no .env do bot"
    try:
        recibo = (enviar or _enviar)(texto_barrado(item, motivos, vezes))
    except Exception as exc:
        return "", f"aviso de trava falhou: {exc}"[:300]
    return recibo, ""


def avisar_trial_saiu_normal(item, media_id, permalink="", enviar=None):
    """Trial ignorado pela Meta saiu normal: dono sabe uma vez só."""
    texto = "\n".join([
        "⚠️ <b>Reel de teste saiu normal</b>", "",
        f"🔑 <b>Episódio:</b> {_esc(item.get('id') or '?')}",
        "A Meta ignorou o trial_params e compartilhou no feed. "
        "Não foi chamado de teste nem republicado.",
        permalink or ""])
    return _uma_vez("trial", item.get("id"), "saiu_normal", texto,
                    enviar=enviar)


def avisar_trial_pronto(registro_trial, enviar=None):
    """Bateu o limiar e a Meta não graduou: um toque no app."""
    texto = "\n".join([
        "🚀 <b>Reel de teste bateu o limiar</b>", "",
        f"🔑 <b>Episódio:</b> {_esc(registro_trial.get('chave') or '?')}",
        f"👀 <b>Views IG+FB:</b> {registro_trial.get('views_total')} "
        f"(IG {registro_trial.get('views_instagram')} + "
        f"FB {registro_trial.get('views_facebook')}; "
        f"limiar {registro_trial.get('limiar_views')})",
        "A API não gradua trial: abre o reel no app, View insights "
        "→ Share to everyone. O vigia confirma sozinho depois.",
        registro_trial.get("permalink") or ""])
    return _uma_vez("trial", registro_trial.get("chave"),
                    "pronto_pra_compartilhar", texto, enviar=enviar)


def avisar_trial_graduado(registro_trial, enviar=None):
    texto = "\n".join([
        "🎉 <b>Reel de teste compartilhado pra todo mundo</b>", "",
        f"🔑 <b>Episódio:</b> {_esc(registro_trial.get('chave') or '?')}",
        f"👀 <b>Views IG+FB:</b> {registro_trial.get('views_total')}",
        registro_trial.get("permalink") or ""])
    return _uma_vez("trial", registro_trial.get("chave"), "graduado",
                    texto, enviar=enviar)
