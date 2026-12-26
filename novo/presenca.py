"""Protocolo de presença do dono, no Telegram, simplificado.

Uma conferência por semana, no horário configurado: mensagem com
botões SIM/NÃO. 24h sem resposta manda lembrete; estourado o segundo
prazo, o estado vira `ausente` — que acende a sentinela de
emergência (novo/emergencia.py). O estado mora no cofre
(presenca.json), como todo módulo da casa.

Quem recebe é o chat de PRESENCA_CHAT (o parceiro); sem a variável,
cai no TELEGRAM_DONO. Só esse chat pode responder pela conferência.
"""
import json
import os
import re
import threading
from pathlib import Path
from datetime import datetime, timedelta, timezone

import httpx

import cofre

FUSO = timezone(timedelta(hours=-3))
OBJETO = "presenca.json"
API = "https://api.telegram.org"

PENDENTE = "pendente"
PRESENTE = "presente"
ATENCAO = "atencao"
AUSENTE = "ausente"
ENCERRADO = "encerrado"

ROTULOS = {
    PENDENTE: "Verificação pendente",
    PRESENTE: "Presença confirmada",
    ATENCAO: "Respondeu pedindo atenção",
    AUSENTE: "Ausência prolongada",
    ENCERRADO: "Protocolo encerrado",
}

CONFIG_PADRAO = {
    "frequencia_dias": 7,      # uma conferência por semana
    "hora": "10:00",
    "prazo_horas": 24,         # tempo pra responder antes do lembrete
    "envios_max": 2,           # verificação + 1 lembrete; depois, ausência
}

VERIFICACAO = (
    "🩺 <b>Conferência semanal</b>\n\n"
    "Aqui é o <b>Pracinha</b> 🤖\n\n"
    "O doutor está bem? Um toque resolve:\n\n"
    "✅ <b>SIM</b> — tudo certo, sigo na rotina normal\n"
    "⚠️ <b>NÃO</b> — preciso de atenção\n\n"
    "Se não responder em 24h, eu mando um lembrete."
)
LEMBRETE = (
    "⏰ <b>Lembrete de presença</b>\n\n"
    "A conferência ainda está aberta — ninguém respondeu ainda.\n\n"
    "✅ Tudo certo? Toca <b>SIM</b>\n"
    "⚠️ Precisa de algo? Toca <b>NÃO</b>\n\n"
    "Último aviso: sem resposta, o protocolo marca ausência."
)
FIM_ATENCAO = (
    "📝 <b>Anotado</b>\n\n"
    "Registrei que precisa de atenção.\n"
    "Se quiser, escreve em uma linha o que está acontecendo — "
    "o registro é interno, não vira comunicado público."
)
AVISO_AUSENCIA = (
    "🚨 <b>Ausência prolongada</b>\n\n"
    "O doutor não respondeu à conferência de presença.\n\n"
    "A <b>sentinela de emergência</b> foi ativada: os vídeos "
    "gravados por ele assumem a grade até a presença voltar."
)

_TRAVA = threading.Lock()


def _bucket() -> str:
    return (os.environ.get("POSTS_BUCKET") or "docs").strip()


def _vazio() -> dict:
    return {"config": dict(CONFIG_PADRAO), "estado": PENDENTE,
            "ultima_confirmacao": "", "ausente_desde": "",
            "ciclo": {}, "historico": [], "inicio": ""}


def _ler() -> dict:
    dados = cofre.ler(_bucket(), OBJETO, dict, padrao={})
    return {**_vazio(), **(dados if isinstance(dados, dict) else {})}


def _gravar(dados: dict) -> None:
    cofre.gravar(_bucket(), OBJETO, dados)


def _iso(momento: datetime) -> str:
    return momento.isoformat(timespec="seconds")


def _quando(texto) -> datetime | None:
    try:
        lido = datetime.fromisoformat(str(texto or ""))
    except Exception:
        return None
    return lido if lido.tzinfo else lido.replace(tzinfo=FUSO)


def _agora() -> datetime:
    return datetime.now(FUSO)


def config() -> dict:
    return {**CONFIG_PADRAO, **(_ler().get("config") or {})}


def configurar(**mudancas) -> dict:
    with _TRAVA:
        dados = _ler()
        nova = dict(dados.get("config") or {})
        for chave, valor in mudancas.items():
            if chave == "hora" and re.fullmatch(r"\d{2}:\d{2}", str(valor or "")):
                nova[chave] = str(valor)
            elif chave in ("frequencia_dias", "prazo_horas", "envios_max"):
                try:
                    nova[chave] = max(1, int(valor))
                except Exception:
                    pass
        dados["config"] = {**CONFIG_PADRAO, **nova}
        _gravar(dados)
        return dados["config"]


def chat_presenca() -> str:
    return (os.environ.get("PRESENCA_CHAT")
            or os.environ.get("TELEGRAM_DONO") or "").strip()


def chat_dono() -> str:
    return (os.environ.get("TELEGRAM_DONO") or "").strip()


def _token() -> str:
    return (os.environ.get("TELEGRAM_TOKEN") or "").strip()


def _api(metodo: str, dados: dict) -> dict:
    """Chamada crua na Bot API. Sem token, devolve erro — nunca levanta."""
    token = _token()
    if not token:
        return {"ok": False, "erro": "sem TELEGRAM_TOKEN"}
    try:
        r = httpx.post(f"{API}/bot{token}/{metodo}", json=dados,
                       timeout=20)
        return r.json() if r.status_code < 300 else {
            "ok": False, "erro": f"HTTP {r.status_code}"}
    except Exception as exc:
        return {"ok": False, "erro": str(exc)[:200]}


def _teclado() -> dict:
    return {"inline_keyboard": [[
        {"text": "✅ SIM, tô de boa", "callback_data": "pres:sim"},
        {"text": "⚠️ NÃO, preciso de ajuda", "callback_data": "pres:nao"},
    ]]}


def _enviar(texto: str, com_botoes: bool = True,
            chat: str | None = None) -> dict:
    dados = {"chat_id": chat or chat_presenca(), "text": texto[:4000],
             "parse_mode": "HTML",
             "disable_web_page_preview": True}
    if com_botoes:
        dados["reply_markup"] = _teclado()
    return _api("sendMessage", dados)


def _anotar(dados: dict, tipo: str, texto: str = "",
            de: str = "sistema") -> None:
    dados.setdefault("historico", []).append(
        {"quando": _iso(_agora()), "tipo": tipo, "de": de,
         "texto": (texto or "")[:600]})
    dados["historico"] = dados["historico"][-400:]


def estado() -> dict:
    dados = _ler()
    return {
        "estado": dados.get("estado") or PENDENTE,
        "rotulo": ROTULOS.get(dados.get("estado") or PENDENTE, "—"),
        "ultima_confirmacao": dados.get("ultima_confirmacao") or "",
        "ausente_desde": dados.get("ausente_desde") or "",
        "ciclo": dados.get("ciclo") or {},
        "config": {**CONFIG_PADRAO, **(dados.get("config") or {})},
        "historico": list(reversed(dados.get("historico") or []))[:60],
        "chat": chat_presenca(),
    }


def ativa() -> bool:
    """Ausência declarada: acende a sentinela."""
    try:
        return (_ler().get("estado") or PENDENTE) == AUSENTE
    except Exception:
        return False


def ausente() -> bool:
    return ativa()


def _marcar(dados: dict, novo_estado: str, **campos) -> dict:
    dados["estado"] = novo_estado
    for chave, valor in campos.items():
        if valor is not None:
            dados[chave] = valor
    _anotar(dados, "estado", f"{novo_estado}")
    _gravar(dados)
    return estado()



# Dedupe local persistente: cofre ilegivel (DNS/env errada em 26/12)
# fazia _ler() voltar vazio a cada volta e a conferencia semanal
# saia duplicada. O registro local sobrevive restart/deploy (volume
# /data do bot) e e gravado ANTES do envio: crash no meio nao duplica.
def _dedupe_path() -> Path:
    return Path(os.environ.get("PRESENCA_DEDUPE_PATH")
                or "/data/presenca-envios.json")

def _dedupe_ler() -> dict:
    try:
        return json.loads(_dedupe_path().read_text(encoding="utf-8"))
    except Exception:
        return {}

def _dedupe_registrar(chave: str) -> bool:
    """True se pode enviar (e ja registra); False se ja saiu nesta semana."""
    dados = _dedupe_ler()
    ultimo = _quando(dados.get(chave))
    if ultimo and (_agora() - ultimo).days < 6:
        return False
    dados[chave] = _iso(_agora())
    try:
        caminho = _dedupe_path()
        caminho.parent.mkdir(parents=True, exist_ok=True)
        caminho.write_text(json.dumps(dados), encoding="utf-8")
    except Exception:
        pass
    return True

def verificar() -> dict | None:
    """Manda a conferência semanal e abre o ciclo."""
    with _TRAVA:
        dados = _ler()
        if (dados.get("estado") or PENDENTE) == ENCERRADO:
            return None
        ciclo = dados.get("ciclo") or {}
        if ciclo.get("mensagem_id"):
            return None  # ciclo aberto: lembrete/aumento cuidam
        if not _dedupe_registrar("verificacao"):
            return None  # ja saiu nesta semana, mesmo com cofre fora
        dados["ciclo"] = {"iniciado": _iso(_agora()), "envios": 1,
                          "ultimo_envio": _iso(_agora()),
                          "aguardando_detalhe": False}
        # Ausência declarada não se apaga sozinha: a nova conferência
        # sai, mas o estado continua ausente até resposta ou retomada.
        if (dados.get("estado") or PENDENTE) != AUSENTE:
            dados["estado"] = PENDENTE
        dados.setdefault("inicio", _iso(_agora()))
        _anotar(dados, "envio", "verificação enviada")
        _gravar(dados)
    resp = _enviar(VERIFICACAO)
    if not resp.get("ok"):
        with _TRAVA:
            dados = _ler()
            dados["ciclo"] = {}
            _anotar(dados, "falha", f"verificação não entregou: "
                         f"{resp.get('erro')}")
            _gravar(dados)
        return None
    with _TRAVA:
        dados = _ler()
        dados["ciclo"]["mensagem_id"] = str(
            (resp.get("result") or {}).get("message_id") or "")
        _gravar(dados)
    return estado()


def _prazo_estourou(ciclo: dict, agora: datetime) -> bool:
    ultimo = _quando(ciclo.get("ultimo_envio"))
    if not ultimo:
        return True
    return (agora - ultimo).total_seconds() > \
        int(config()["prazo_horas"]) * 3600


def _proxima_devida(dados: dict, agora: datetime) -> bool:
    """Sem ciclo aberto, a próxima conferência já venceu?"""
    if (dados.get("ciclo") or {}).get("mensagem_id"):
        return False
    base_txt = (dados.get("ultima_confirmacao")
                or dados.get("inicio") or "")
    if not base_txt:
        return True  # nunca conferido: a primeira sai já
    base = _quando(base_txt) or agora
    try:
        hora, minuto = (int(x) for x in
                        str(config()["hora"]).split(":"))
    except Exception:
        hora, minuto = 10, 0
    proxima = (base + timedelta(days=int(config()["frequencia_dias"])))
    proxima = proxima.replace(hour=hora, minute=minuto,
                              second=0, microsecond=0)
    return agora >= proxima


def tick(agora: datetime | None = None) -> dict:
    """Uma volta do relógio: dispara, lembra ou declara ausência."""
    agora = agora or _agora()
    resumo = {"acao": "", "estado": "", "quando": _iso(agora)}
    try:
        with _TRAVA:
            dados = _ler()
            estado_atual = dados.get("estado") or PENDENTE
            ciclo = dict(dados.get("ciclo") or {})
            resumo["estado"] = estado_atual
            acao = ""
            if estado_atual == ENCERRADO:
                return resumo
            if ciclo.get("mensagem_id"):
                if _prazo_estourou(ciclo, agora):
                    acao = ("lembrete" if int(ciclo.get("envios") or 0)
                            < int(config()["envios_max"]) else "ausente")
            elif _proxima_devida(dados, agora):
                acao = "verificacao"
            resumo["acao"] = acao
        if acao == "verificacao":
            verificar()
        elif acao == "lembrete":
            _lembrar()
        elif acao == "ausente":
            _ausentar()
    except Exception as exc:
        resumo["erro"] = str(exc)[:200]
    return resumo


def _lembrar() -> None:
    with _TRAVA:
        dados = _ler()
        ciclo = dict(dados.get("ciclo") or {})
        ciclo["envios"] = int(ciclo.get("envios") or 0) + 1
        ciclo["ultimo_envio"] = _iso(_agora())
        dados["ciclo"] = ciclo
        _anotar(dados, "envio", "lembrete enviado")
        _gravar(dados)
    _enviar(LEMBRETE)


def _ausentar() -> dict:
    with _TRAVA:
        dados = _ler()
        dados["ciclo"] = {}
        dados["ausente_desde"] = _iso(_agora())
        _anotar(dados, "ausencia", "prazo estourado sem resposta")
        _gravar(dados)
    estado_resultado = _marcar(_ler(), AUSENTE)
    dono = chat_dono()
    if dono:
        _api("sendMessage", {"chat_id": dono, "text": AVISO_AUSENCIA,
                             "parse_mode": "HTML",
                             "disable_web_page_preview": True})
    return estado_resultado


def responder(callback: dict) -> dict:
    """Botão SIM/NÃO do Telegram vira estado do protocolo."""
    dados_cb = callback or {}
    escolha = str(dados_cb.get("data") or "")
    chat = str(((dados_cb.get("message") or {}).get("chat") or {})
               .get("id") or "")
    msg_id = ((dados_cb.get("message") or {}).get("message_id"))
    _api("answerCallbackQuery",
         {"callback_query_id": dados_cb.get("id") or ""})
    if not escolha.startswith("pres:"):
        return {"ok": False, "erro": "callback estranho"}
    if not chat or chat != chat_presenca():
        _api("sendMessage", {"chat_id": chat or chat_dono(),
                             "text": "Este botão é só do protocolo de "
                                     "presença do dono."})
        return {"ok": False, "erro": "chat não autorizado"}
    with _TRAVA:
        dados = _ler()
        ciclo = dict(dados.get("ciclo") or {})
        if not ciclo.get("mensagem_id"):
            return {"ok": False, "erro": "sem ciclo aberto"}
        sim = escolha == "pres:sim"
        novo = PRESENTE if sim else ATENCAO
        dados["estado"] = novo
        dados["ultima_confirmacao"] = _iso(_agora())
        dados["ausente_desde"] = ""
        dados["ciclo"] = {}
        if not sim:
            dados["ciclo"] = {"aguardando_detalhe": True,
                              "desde": _iso(_agora())}
        _anotar(dados, "resposta",
                "SIM" if sim else "NÃO", de=chat)
        _gravar(dados)
    # limpa os botões da mensagem do ciclo
    if chat and msg_id:
        _api("editMessageReplyMarkup",
             {"chat_id": chat, "message_id": int(msg_id),
              "reply_markup": {"inline_keyboard": []}})
    _enviar(FIM_ATENCAO if not sim else
            "✅ <b>Presença confirmada!</b>\n\n"
            "Obrigado. Protocolo reiniciado — "
            "próxima conferência em 7 dias.",
            com_botoes=False)
    return {"ok": True, "estado": novo}


def mensagem_texto(mensagem: dict) -> dict:
    """Texto do chat da presença: detalhe do NÃO, ou 'tudo certo'.

    Texto livre fora do detalhe pendente não pode morrer em silêncio:
    o dono escreveu esperando resposta, então o bot acusa recibo."""
    chat = str((mensagem.get("chat") or {}).get("id") or "")
    texto = str(mensagem.get("text") or "").strip()
    if not chat or chat != chat_presenca() or not texto:
        return {"ok": False}
    with _TRAVA:
        dados = _ler()
        ciclo = dados.get("ciclo") or {}
        if ciclo.get("aguardando_detalhe"):
            _anotar(dados, "detalhe", texto, de=chat)
            dados["ciclo"] = {}
            _gravar(dados)
            _enviar("📝 Anotado. Obrigado.", com_botoes=False)
            return {"ok": True}
    _enviar("Recebido. 👍\n\n"
            "A conferência semanal chega com botões SIM/NÃO — "
            "é só tocar quando aparecer.", com_botoes=False)
    return {"ok": True, "aviso": "texto livre"}


def retomar() -> dict:
    """Dono confirma que voltou: zera ausência e agenda a próxima."""
    with _TRAVA:
        dados = _ler()
        dados["estado"] = PRESENTE
        dados["ultima_confirmacao"] = _iso(_agora())
        dados["ausente_desde"] = ""
        dados["ciclo"] = {}
        _anotar(dados, "retomada", "dono retomou o protocolo")
        _gravar(dados)
    return estado()


def encerrar(motivo: str = "") -> dict:
    with _TRAVA:
        dados = _ler()
        dados["estado"] = ENCERRADO
        _anotar(dados, "encerrado", motivo or "manual")
        _gravar(dados)
    return estado()
