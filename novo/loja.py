"""Loja e DM do Pracinha novo: atende direct, vende e entrega.

Resgate do app anterior (branch arquivo/antes-do-novo-2026-12-19):
a máquina de DM era a mesma — saudação, intenções (venda, vitrine,
método, série, curso, segurança, reunião, beta), checkout do
Mercado Pago, webhook /mp/webhook e entrega do manual. Os módulos
de domínio (vendas, pagamento, metodo, inscricao, vitrine, brain...)
continuam na raiz e são importados direto: nenhum depende do
app.py velho, então nada foi reescrito — só o invólucro HTTP mudou
(FastAPI -> http.server com thread por evento).

Cada evento da Meta roda num asyncio.run() próprio na thread do
webhook; os módulos async criam o próprio cliente httpx por chamada,
mesmo padrão do app antigo — nenhum cliente fica preso a loop.

Variáveis: as mesmas do app velho (IG_ID, IG_ACCESS_TOKEN,
PAGE_ACCESS_TOKEN, PAGE_ID/FB_PAGE_ID, META_VERIFY_TOKEN, APP_SECRET,
MP_ACCESS_TOKEN, MP_WEBHOOK_SECRET, KIT_SEGREDO, preços OFFER_*,
INCRI_PRECO*, TELEGRAM_*, CF_*, etc.). Sem variável nova.
"""
import asyncio
import json
import os
import re
import threading
import time
from collections import deque
from pathlib import Path

import httpx

import agenda
import alerta
import ausencia
import brio
import contato
import metodo
import pagamento
import palavras
import pesquisa
import reunioes
import seguranca
import series
import assunto as assuntos
import inscricao
import vitrine
import vendas
import conversas
from brain import generate_reply

from . import abordagem, comentaristas

GRAPH_URL = os.environ.get("IG_GRAPH_URL", "https://graph.facebook.com/v27.0")
MAX_PER_MINUTE = int(os.environ.get("MAX_REPLIES_PER_MINUTE", "6"))
MUTE_SECONDS = 24 * 3600
STOP_WORDS = {"pare", "para", "stop", "sair", "cancelar", "chega", "nao quero", "não quero"}

ZAP_PEDIDO = "Se preferir que o Dr. John te chame depois, me manda teu WhatsApp com DDD."
TEXTO_DOUTOR_CHAMADO = "Anotado, companheiro. Já avisei o Dr. John, ele te responde por aqui mesmo."
MENU = {"MENU_METODO": "metodo", "MENU_SEGURANCA": "seguranca"}

# Memória curta por remetente: conversa, limite e respostas recentes.
_history: dict[str, deque] = {}
_rate: dict[str, deque] = {}
_recent: dict[str, deque] = {}
_muted: dict[str, float] = {}
_nomes: dict[str, str] = {}
_esperando_zap: dict[str, str] = {}
_seen_mids: deque[str] = deque(maxlen=1000)
_TRAVA = threading.Lock()


def _estado_arquivo(cfg) -> Path:
    return Path(cfg.data_dir) / "estado.json"


def _pausado(cfg) -> bool:
    """Mesma chave do painel antigo: dados/estado.json -> pausado."""
    try:
        return bool(json.loads(_estado_arquivo(cfg).read_text(encoding="utf-8")).get("pausado"))
    except (OSError, json.JSONDecodeError):
        return False


def _esperando_arquivo(cfg) -> Path:
    return Path(cfg.data_dir) / "esperando.json"


def _ler_zap(cfg) -> dict[str, str]:
    try:
        dados = json.loads(_esperando_arquivo(cfg).read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError):
        return {}
    return {k: v for k, v in dados.items() if isinstance(v, str)}


def _gravar_zap(cfg) -> None:
    try:
        _esperando_arquivo(cfg).write_text(json.dumps(_esperando_zap), encoding="utf-8")
    except OSError as exc:
        print(f"[zap] não consegui gravar o estado: {exc}", flush=True)


def _esperar_zap(cfg, sender: str, plataforma: str) -> None:
    _esperando_zap[sender] = plataforma
    _gravar_zap(cfg)


def _parar_de_esperar(cfg, sender: str) -> None:
    if _esperando_zap.pop(sender, None) is not None:
        _gravar_zap(cfg)


def _access_token() -> str:
    return (os.environ.get("IG_ACCESS_TOKEN") or "").strip()


def _page_token() -> str:
    return (os.environ.get("PAGE_ACCESS_TOKEN") or "").strip()


def _dry_run() -> bool:
    return (os.environ.get("DRY_RUN") or "").lower() in {"1", "true", "yes"}


def _conta_do_canal(platform: str) -> str:
    if platform == "messenger":
        return (os.environ.get("PAGE_ID") or os.environ.get("FB_PAGE_ID") or "me").strip()
    return (os.environ.get("IG_ID") or "me").strip()


def _token_do_canal(platform: str) -> str:
    return _page_token() if platform == "messenger" else _access_token()


async def _post(conta: str, token: str, corpo: dict) -> httpx.Response | None:
    async with httpx.AsyncClient(timeout=15) as http:
        return await http.post(
            f"{GRAPH_URL}/{conta}/messages",
            headers={"Authorization": f"Bearer {token}"},
            json=corpo,
        )


async def send_dm(account_id: str, igsid: str, text: str) -> httpx.Response | None:
    await conversas.anotar("instagram", igsid, "saida", text)
    if _dry_run():
        print(f"[DRY_RUN] DM -> {igsid}: {text}", flush=True)
        return None
    resposta = await _post(account_id or _conta_do_canal("instagram"), _access_token(), {
        "recipient": {"id": igsid}, "message": {"text": text}})
    if resposta is not None and resposta.status_code >= 300:
        print(f"[ig] falha ao enviar DM para {igsid}: {resposta.status_code} {resposta.text[:200]}", flush=True)
        await alerta.mandar(
            "A Meta recusou um recado meu no direct.",
            f"contato {igsid}: {resposta.status_code} {resposta.text[:200]}",
            chave="dm",
            dica="Costuma ser token vencido ou a janela de 24h fechada: aí só dá pra responder quando a pessoa escrever de novo.",
        )
    return resposta


async def send_messenger(page_id: str, psid: str, text: str) -> httpx.Response | None:
    await conversas.anotar("messenger", psid, "saida", text)
    if _dry_run():
        print(f"[DRY_RUN] Messenger -> {psid}: {text}", flush=True)
        return None
    if not _page_token():
        print("[fb] sem PAGE_ACCESS_TOKEN: Messenger fica mudo", flush=True)
        return None
    resposta = await _post(page_id or _conta_do_canal("messenger"), _page_token(), {
        "recipient": {"id": psid}, "message": {"text": text}})
    if resposta is not None and resposta.status_code >= 300:
        print(f"[fb] falha ao enviar Messenger para {psid}: {resposta.status_code} {resposta.text[:200]}", flush=True)
        await alerta.mandar(
            "A página do Facebook recusou um recado meu.",
            f"contato {psid}: {resposta.status_code} {resposta.text[:200]}",
            chave="messenger",
            dica="Mesma história da janela de 24h: só respondo enquanto a conversa está aberta.",
        )
    return resposta


async def _enviar(platform: str, sender: str, text: str) -> httpx.Response | None:
    if platform == "messenger":
        return await send_messenger(_conta_do_canal("messenger"), sender, text)
    return await send_dm(_conta_do_canal("instagram"), sender, text)


async def enviar_abordagem(platform: str, sender: str, alvo: dict) -> httpx.Response | None:
    """Primeira mensagem da ofensiva (correção 28/12 01:01): só a
    pergunta de interesse, SEM link de cara, com os botões
    "Enviar link" / "Não interessa" em resposta rápida onde a
    plataforma permite; onde não der, send_rapido cai pra lista
    numerada em texto e a resposta cai na mesma classificação.
    Só chamar depois da aprovação do lote pelo dono."""
    return await send_rapido(
        platform, sender, abordagem.texto_abordagem(alvo),
        abordagem.BOTOES_ABORDAGEM)


def _titulo_curto(titulo: str, limite: int = 20) -> str:
    """O Instagram corta em 20 caracteres: corta na palavra, não no meio dela."""
    titulo = " ".join((titulo or "").split())
    if len(titulo) <= limite:
        return titulo
    corte = titulo[: limite + 1].rsplit(" ", 1)[0]
    return corte if len(corte) >= 3 else titulo[:limite]


async def send_rapido(platform: str, sender: str, text: str, opcoes: list[tuple[str, str]]) -> httpx.Response | None:
    """Resposta rápida numerada: no direct, o toque responde a pergunta."""
    validos = [(_titulo_curto(titulo), destino) for titulo, destino in opcoes[:13] if destino]
    if not validos:
        return await _enviar(platform, sender, text)
    corpo = {
        "recipient": {"id": sender},
        "message": {
            "text": text,
            "quick_replies": [
                {"content_type": "text", "title": titulo, "payload": _payload_legivel(destino)}
                for titulo, destino in validos
            ],
        },
    }
    await conversas.anotar(platform, sender, "saida", text)
    if _dry_run():
        print(f"[DRY_RUN] rapido -> {sender}: {text} {validos}", flush=True)
        return None
    resposta = await _post(_conta_do_canal(platform), _token_do_canal(platform), corpo)
    if resposta.is_success:
        return resposta
    print(f"[{platform}] resposta rápida recusada {resposta.status_code}: {resposta.text[:200]}", flush=True)
    lista = "\n".join(f"{i + 1} · {titulo}" for i, (titulo, _) in enumerate(validos))
    return await _enviar(platform, sender, f"{text}\n\n{lista}")


async def send_botao(platform: str, sender: str, text: str, botoes: list[tuple[str, str]], postback: bool = False) -> httpx.Response | None:
    """Manda texto com até três botões. Se o canal recusar, cai para texto puro."""
    if postback:
        # botão de postback não existe no Instagram: ali a pergunta vai em resposta rápida
        return await send_rapido(platform, sender, text, botoes)
    validos = [(_titulo_curto(titulo), destino) for titulo, destino in botoes[:3] if destino]
    if not validos:
        return await _enviar(platform, sender, text)
    conta = _conta_do_canal(platform)
    token = _token_do_canal(platform)
    corpo = {
        "recipient": {"id": sender},
        "message": {
            "attachment": {
                "type": "template",
                "payload": {
                    "template_type": "button",
                    "text": text,
                    "buttons": [
                        {"type": "web_url", "url": destino, "title": titulo}
                        for titulo, destino in validos
                    ],
                },
            }
        },
    }
    await conversas.anotar(platform, sender, "saida", text)
    if _dry_run():
        print(f"[DRY_RUN] botao -> {sender}: {text} {validos}", flush=True)
        return None
    resposta = await _post(conta, token, corpo)
    if resposta.is_success:
        return resposta
    print(f"[{platform}] botao recusado {resposta.status_code}: {resposta.text[:200]}", flush=True)
    # sem botão, o link precisa aparecer: é a única forma de a pessoa chegar lá
    return await _enviar(platform, sender, f"{text} {validos[0][1]}")


async def send_imagem(platform: str, sender: str, url: str) -> httpx.Response | None:
    conta = _conta_do_canal(platform)
    token = _token_do_canal(platform)
    if _dry_run():
        print(f"[DRY_RUN] imagem -> {sender}: {url}", flush=True)
        return None
    corpo = {"recipient": {"id": sender}, "message": {"attachment": {"type": "image", "payload": {"url": url}}}}
    resposta = await _post(conta, token, corpo)
    if resposta.status_code >= 300:
        print(f"[{platform}] imagem recusada {resposta.status_code}: {resposta.text[:150]}", flush=True)
    return resposta


async def enviar_arquivo(platform: str, sender: str, url: str) -> bool:
    """Manda o PDF como anexo; se a Meta recusar, o chamador manda o link."""
    conta = _conta_do_canal(platform)
    token = _token_do_canal(platform)
    if _dry_run():
        print(f"[DRY_RUN] arquivo -> {sender}: {url}", flush=True)
        return False
    corpo = {"recipient": {"id": sender}, "message": {"attachment": {"type": "file", "payload": {"url": url}}}}
    try:
        resposta = await _post(conta, token, corpo)
    except Exception as exc:
        print(f"[{platform}] anexo falhou: {exc}", flush=True)
        return False
    if resposta.is_success:
        return True
    print(f"[{platform}] anexo recusado {resposta.status_code}: {resposta.text[:150]}", flush=True)
    return False


async def _perfil(platform: str, sender: str) -> str:
    """Nome de quem escreveu, para o Dr. John saber quem procurou."""
    if sender in _nomes:
        return _nomes[sender]
    campos = "first_name,last_name" if platform == "messenger" else "name,username"
    nome = ""
    token = _token_do_canal(platform)
    if token:
        try:
            async with httpx.AsyncClient(timeout=10) as http:
                resposta = await http.get(
                    f"{GRAPH_URL}/{sender}", params={"fields": campos, "access_token": token}
                )
            dados = resposta.json() if resposta.status_code < 300 else {}
        except Exception as exc:
            print(f"[perfil] não peguei o nome de {sender}: {exc}", flush=True)
            dados = {}
        nome = " ".join(p for p in (dados.get("first_name"), dados.get("last_name")) if p) or (dados.get("name") or "")
        if dados.get("username"):
            nome = f"{nome} (@{dados['username']})" if nome else f"@{dados['username']}"
    _nomes[sender] = nome
    return nome


def _link_do_painel(sender: str) -> str:
    base = (os.environ.get("PUBLIC_URL") or "").strip().rstrip("/")
    return f"{base}/painel" if base else "o painel"


async def _comentarista(platform: str, sender: str):
    """Quem chamou na DM já comentou num vídeo? Tabelinha sabe."""
    nome = await _perfil(platform, sender)
    achado = re.search(r"@([\w.]+)", nome or "")
    if not achado:
        return None
    try:
        return comentaristas.buscar(achado.group(1))
    except Exception:
        return None


async def avisar_lead(platform: str, sender: str, motivo: str, texto: str = "", extra: str = "") -> None:
    """Manda no Telegram do Dr. John quem procurou gente de verdade."""
    nome = await _perfil(platform, sender)
    linhas = [f"Quem: {nome or 'perfil sem nome'}", f"Onde: {platform}", f"Assunto: {motivo}"]
    entrada = await _comentarista(platform, sender)
    rec = comentaristas.reconhecimento(entrada)
    if rec:
        linhas.append(f"Já comentou: {rec}")
    if texto:
        linhas.append(f'Ele escreveu: "{texto.strip()[:200]}"')
    if extra:
        linhas.append(extra)
    vendas.registrar_lead(platform, sender, texto, "quer_falar")
    await alerta.mandar(
        "Tem companheiro querendo falar com o senhor.",
        "\n".join(linhas),
        chave=f"lead:{sender}",
        dica=f"Abra a conversa: {_link_do_painel(sender)}",
    )


def _so_digitos(texto: str) -> str:
    """Devolve o telefone se a mensagem tiver de 10 a 13 dígitos; senão, vazio."""
    digitos = "".join(c for c in (texto or "") if c.isdigit())
    return digitos if 10 <= len(digitos) <= 13 else ""


def _capa_url() -> str:
    explicita = (os.environ.get("CAPA_URL") or "").strip()
    if explicita:
        return explicita
    base = (os.environ.get("PUBLIC_URL") or "").strip().rstrip("/")
    return f"{base}/capa.png" if base else ""


async def _mandar_oferta(platform: str, sender: str, link: str,
                         item: dict | None = None) -> None:
    # Um passo quebrado não pode derrubar a venda inteira: imagem é
    # enfeite, o link é o produto. Qualquer falha de rede cai pro
    # texto puro com o link dentro.
    nome = ((item or {}).get("nome") or "material").split("(")[0].strip()
    valor = vendas.preco(item) if item else ""
    oferta = f"{nome}{f' — {valor}' if valor else ''}"
    try:
        capa = _capa_url()
        if capa:
            await send_imagem(platform, sender, capa)
    except Exception as exc:
        print(f"[oferta] imagem falhou: {exc}", flush=True)
    try:
        await send_botao(platform, sender,
                         f"Aqui está o link do pagamento: {oferta}, companheiro.",
                         [("Comprar", link)])
    except Exception as exc:
        print(f"[oferta] botao falhou, mando link puro: {exc}", flush=True)
        await _enviar(platform, sender,
                      f"Aqui está o link do pagamento: {oferta}, companheiro: {link}")


async def _oferecer_auditoria(platform: str, sender: str) -> None:
    preco = (os.environ.get("OFFER_AUDITORIA_PRECO") or "").strip()
    if not preco:
        return
    nome = os.environ.get("OFFER_AUDITORIA_NOME") or "Auditoria documental"
    texto = (
        f"Se depois você quiser que eu organize o teu caso inteiro, tem a {nome}: {preco}. "
        "É só dizer aqui que eu te explico como funciona."
    )
    await _enviar(platform, sender, texto)


def _payload_legivel(payload: str) -> str:
    """O que a pessoa lê no chat quando toca o botão: nada de "met:3" na conversa."""
    if payload.startswith("met:pag:"):
        inicio = int(payload.rsplit(":", 1)[-1]) * metodo.POR_TELA + 1
        fim = min(inicio + metodo.POR_TELA - 1, metodo.total())
        return f"ver os comandos {inicio} e {fim}" if fim > inicio else f"ver o comando {inicio}"
    if payload.startswith("met:"):
        return f"ver o comando {payload.split(':')[1]}"
    if payload.startswith("pesq:"):
        return "sim" if payload.endswith(":sim") else "não"
    return {"MENU_METODO": "ver o método", "MENU_SEGURANCA": "fazer o teste"}.get(payload, payload)


def _payload_do_texto(texto: str) -> str:
    """Volta da frase para o payload: é assim que o botão do Instagram chega aqui."""
    baixo = " ".join(texto.strip().lower().split())
    achado = re.search(r"ver os comandos (\d+)", baixo)
    if achado:
        return f"met:pag:{(int(achado.group(1)) - 1) // metodo.POR_TELA}"
    if baixo.startswith("ver o comando "):
        return f"met:{baixo.rsplit(' ', 1)[-1]}"
    if baixo == "ver o método":
        return "MENU_METODO"
    if baixo == "fazer o teste":
        return "MENU_SEGURANCA"
    return ""


def _link_do_manual() -> str:
    return (os.environ.get("OFFER_KIT_LINK") or os.environ.get("MANUAL_LINK") or "").strip()


def _link_do_guia(serie: str) -> str:
    """Endereço público do guia em PDF da série."""
    import guia

    if not guia.caminho(serie):
        return ""
    base = (os.environ.get("PUBLIC_URL") or os.environ.get("SITE_URL") or "").strip().rstrip("/")
    base = base or "https://app.pracinha.online"
    return f"{base}/guia/{serie}.pdf"


def _primeira_da_serie(serie: str) -> tuple[str, list[tuple[str, str]], bool]:
    """Quem comenta a palavra recebe o conteúdo da série e, no fim, a oferta."""
    dados = series.dados(serie)
    link = _link_do_manual()
    abertura = (
        f"Aqui é o Pracinha. Você comentou {series.palavra(serie)}, então vem o resto de "
        f"{dados.get('kicker', serie)}."
    )
    corpo = f"{abertura}\n\n{dados.get('bordao', '')}".strip()
    oferta = series.oferta(serie, link)
    texto = f"{corpo}\n\n{oferta}" if oferta else corpo
    guia_da_serie = _link_do_guia(serie)
    if guia_da_serie:
        texto = f"{texto}\n\nO guia em PDF é grátis: {guia_da_serie}"
    botoes = []
    if guia_da_serie:
        botoes.append(("Guia grátis", guia_da_serie))
    if link:
        botoes.append(("Ver o manual", link))
    return texto, botoes, False


def _publico_do_fluxo(fluxo: str) -> str:
    if fluxo.startswith("serie:"):
        return palavras.PUBLICO_DE_SERIE.get(fluxo.split(":", 1)[1], "Te chamei no direct.")
    return palavras.PUBLICO.get(fluxo, "Te chamei no direct.")


def _primeira_mensagem(fluxo: str, sender: str) -> tuple[str, list[tuple[str, str]], bool]:
    link_curso = (os.environ.get("HACKERS_LINK") or "").strip()
    if fluxo == "metodo":
        texto, botoes = metodo.pagina(0)
        return texto, botoes, True
    if fluxo == "brio":
        return brio.responder(sender, None), [], False
    if fluxo == "seguranca":
        pergunta = seguranca.sortear(sender)
        pesquisa.guardar_pendente(sender, pergunta)
        return (
            pergunta["pergunta"],
            [("Sim", f"pesq:{pergunta['id']}:sim"), ("Não", f"pesq:{pergunta['id']}:nao")],
            True,
        )
    if fluxo == "curso":
        botoes = [("Curso grátis", link_curso)] if link_curso else []
        return seguranca.convite_curso(), botoes, False
    if fluxo.startswith("serie:"):
        texto, botoes, postback = _primeira_da_serie(fluxo.split(":", 1)[1])
        inscricao.guardar_passo(sender, "nome")
        return f"{texto}\n\n{inscricao.pedir_nome()}", botoes, postback
    return (
        "Eugenia burocrática é quando a instituição mata a pessoa devagar, com prazo, "
        "carimbo e silêncio.\n\n"
        "Aqui eu abro o processo inteiro: o que foi pedido, o que foi negado, quem assinou. "
        "Documento por documento, sem adjetivo.\n\n"
        "O acervo está aberto. Lê quem quiser.",
        [("Abrir o acervo", palavras.ZENODO)],
        False,
    )


async def _abrir_fluxo(platform: str, sender: str, fluxo: str) -> None:
    texto, botoes, postback = _primeira_mensagem(fluxo, sender)
    await send_botao(platform, sender, texto, botoes, postback=postback)


async def _entregar_explicacao(platform: str, sender: str, pergunta: dict, respondeu_sim: bool) -> None:
    texto = seguranca.explicacao(pergunta, respondeu_sim)
    link = (os.environ.get("HACKERS_LINK") or "").strip()
    if link:
        await send_botao(platform, sender, texto, [("Curso grátis", link)])
    else:
        await _enviar(platform, sender, texto)


async def _tratar_payload(payload: str, platform: str, sender: str) -> None:
    if payload in MENU:
        await _abrir_fluxo(platform, sender, MENU[payload])
        return
    if payload.startswith("met:"):
        partes = payload.split(":")
        if len(partes) == 3 and partes[1] == "pag":
            texto, botoes = metodo.pagina(int(partes[2]))
        else:
            achado = metodo.resposta(int(partes[1]))
            if achado is None:
                return
            texto, botoes = achado
        await send_botao(platform, sender, texto, botoes, postback=True)
        return
    if payload == "MENU_FALAR":
        await avisar_lead(platform, sender, "apertou \"Falar com o Dr. John\" no menu")
        await _enviar(
            platform,
            sender,
            "Anotado. O Dr. John lê tudo o que chega aqui e responde nesta mesma conversa.",
        )
        return
    if not payload.startswith("pesq:"):
        return
    _, pergunta_id, valor = payload.split(":", 2)
    pergunta = seguranca.por_id(pergunta_id)
    if pergunta is None:
        return
    respondeu_sim = valor == "sim"
    await pesquisa.gravar(platform, sender, pergunta, respondeu_sim)
    pesquisa.limpar_pendente(sender)
    await _entregar_explicacao(platform, sender, pergunta, respondeu_sim)


async def _handle_message(cfg, event: dict, platform: str) -> None:
    message = event.get("message") or {}
    mid = message.get("mid")
    key = f"{platform}:{mid}"
    if not mid or key in _seen_mids:
        return
    # Echoes são as nossas próprias mensagens voltando pelo webhook.
    if message.get("is_echo") or message.get("is_self"):
        _seen_mids.append(key)
        return
    text = message.get("text")
    sender = (event.get("sender") or {}).get("id")
    if not text or not sender:
        _seen_mids.append(key)
        return

    print(f"[{platform}] {sender}: {text}", flush=True)
    await conversas.anotar(platform, sender, "entrada", text)
    ausencia.anotar_mensagem(text, str(sender), canal=platform)

    atalho = _payload_do_texto(text)
    if atalho:
        await _tratar_payload(atalho, platform, sender)
        _seen_mids.append(key)
        return

    resposta_story = bool(((message.get("reply_to") or {}).get("story")))

    if _pausado(cfg):
        print(f"[{platform}] bot pausado, {sender} ficou sem resposta", flush=True)
        _seen_mids.append(key)
        return

    # Resposta de quem foi abordado na ofensiva do Código: reconhece
    # pelo sender/usuário, registra, e vende no direct (link só aqui).
    # Pediu pra parar: bloqueia pra sempre e confirma uma vez só.
    try:
        nome_perfil = await _perfil(platform, sender)
        achado_user = re.search(r"@([\w.]+)", nome_perfil or "")
        retorno = abordagem.registrar_resposta(
            platform, sender_id=str(sender),
            usuario=achado_user.group(1) if achado_user else "",
            texto=text)
    except Exception as exc:
        print(f"[abordagem] registrar resposta falhou: {exc}", flush=True)
        retorno = None
    if retorno:
        alvo = retorno["alvo"]
        if retorno["acao"] == "parar":
            await _enviar(platform, sender,
                          "Entendido, companheiro. Não te escrevo mais "
                          "sobre isso.")
        else:
            # Caminho normal pré-escrito, sem LLM. LLM só de
            # reserva se a resposta fugiu do esperado.
            etapa = retorno["acao"]
            if etapa == "llm_reserva":
                try:
                    resposta = await generate_reply(
                        text, channel=platform, extra=(
                            "A pessoa respondeu à abordagem do "
                            "Código Pracinha fora do roteiro. "
                            "Responda curto, sem inventar preço "
                            "nem promessa: fila R$ 97,99 pagamento "
                            "único, sem mensalidade, liberação 4 "
                            "de maio, Muse instala, grupo no "
                            "WhatsApp pra quem pede o link e após " "pagamento com "
                            "acompanhamento da instalação. Termine "
                            "chamando de volta pro caminho: quer "
                            "o link pra garantir o lugar?"))
                except Exception:
                    resposta = ""
                precos = re.findall(r"R\$\s*[\d.,]+", resposta or "")
                if not resposta or any(
                        v.replace(" ", "") not in
                        ("R$97,99", "R$49,99") for v in precos):
                    resposta = abordagem.texto_etapa(
                        "detalhes", alvo.get("nome") or "")
                await _enviar(platform, sender, resposta)
            else:
                link_checkout = ""
                if etapa == "checkout":
                    try:
                        link_checkout = pagamento.criar_link_codigo(
                            platform, sender) or ""
                    except Exception:
                        link_checkout = ""
                await _enviar(platform, sender, abordagem.texto_etapa(
                    etapa, alvo.get("nome") or "", link_checkout))
            vendas.registrar_lead(platform, sender, text,
                                  "abordagem_respondeu")
            await avisar_lead(
                platform, sender, "respondeu à abordagem do Código",
                text, extra=f"perfil: @{alvo.get('usuario') or ''}")
        _seen_mids.append(key)
        return

    passo_do_beta = inscricao.passo_de(sender)
    if passo_do_beta:
        etapa, dados = passo_do_beta
        if etapa == "nome":
            if inscricao.quer_adotar(text):
                await _enviar(platform, sender, inscricao.pedir_nome())
                _seen_mids.append(key)
                return
            nome = " ".join(text.split())[:60]
            inscricao.guardar_passo(sender, "email", {"nome": nome})
            await _enviar(platform, sender, inscricao.pedir_email(nome))
            _seen_mids.append(key)
            return
        if etapa == "email":
            if not inscricao.email_valido(text):
                await _enviar(platform, sender, "Esse e-mail não fechou. Me manda de novo, tipo nome@dominio.com.")
                _seen_mids.append(key)
                return
            nome = str(dados.get("nome") or "")
            inscricao.abrir_beta(sender, nome, text, platform)
            link = pagamento.criar_link_inscricao(platform, sender, nome, text)
            inscricao.limpar_passo(sender)
            if link:
                await _enviar(
                    platform,
                    sender,
                    f"Fechado, {nome.split()[0] if nome else ''}. {inscricao.oferta_beta()}\n\n"
                    f"Sua chave: {link}\n\n"
                    "Assim que o pagamento cair, você entra na lista de quem recebe o Pracinha "
                    "e eu te aviso aqui.",
                )
            else:
                await _enviar(
                    platform,
                    sender,
                    "Anotei seu nome e e-mail na fila. O pagamento está fora do ar agora; "
                    "eu te chamo aqui com a chave assim que voltar.",
                )
            await avisar_lead(platform, sender, "entrou na fila do beta", text, extra=f"nome: {nome}")
            _seen_mids.append(key)
            return

    if sender in _esperando_zap:
        zap = _so_digitos(text)
        if zap:
            vendas.registrar_lead(platform, sender, text, "whatsapp", whatsapp=zap)
            await avisar_lead(platform, sender, "deixou o WhatsApp", text, extra=f"WhatsApp: {zap}")
            _parar_de_esperar(cfg, sender)
            await _enviar(platform, sender, "Anotado, companheiro. O Dr. John te chama se precisar.")
            _seen_mids.append(key)
            return

    if reunioes.ativo(sender):
        resposta, reuniao = await reunioes.responder(sender, text)
        await _enviar(platform, sender, resposta)
        if reuniao:
            await avisar_lead(
                platform,
                sender,
                "marcou reunião com o senhor",
                text,
                extra=f"{reuniao['meeting_date']} {reuniao['start_time']} · {reuniao['contact_name']}",
            )
        _seen_mids.append(key)
        return

    if reunioes.quer_reuniao(text):
        await _enviar(platform, sender, reunioes.comecar(sender, platform))
        _seen_mids.append(key)
        return

    if palavras.quer_saber_da_grade(text):
        await _enviar(platform, sender, series.resposta_horarios())
        _seen_mids.append(key)
        return

    serie_pedida = series.por_palavra(text)
    if serie_pedida:
        link = _link_do_manual()
        vendas.registrar_lead(platform, sender, text, f"serie_{serie_pedida}")
        await _enviar(platform, sender, series.resposta(serie_pedida, link))
        _seen_mids.append(key)
        return

    if palavras.quer_falar_com_o_doutor(text):
        await avisar_lead(platform, sender, "pediu para falar com o senhor", text)
        await _enviar(platform, sender, TEXTO_DOUTOR_CHAMADO)
        _seen_mids.append(key)
        return

    pendente = pesquisa.pendente_valido(sender)
    if pendente is not None:
        resposta_binaria = seguranca.resposta_sim_nao(text)
        if resposta_binaria is not None:
            await pesquisa.gravar(platform, sender, pendente, resposta_binaria)
            pesquisa.limpar_pendente(sender)
            await _entregar_explicacao(platform, sender, pendente, resposta_binaria)
            _seen_mids.append(key)
            return

    now = time.monotonic()
    if _muted.get(sender, 0.0) > now:
        print(f"[{platform}] {sender} pediu para não ser contactado", flush=True)
        _seen_mids.append(key)
        return
    if text.strip().lower().rstrip("!.") in STOP_WORDS:
        _muted[sender] = now + MUTE_SECONDS
        await _enviar(platform, sender, "Entendido, companheiro. Não te escrevo mais.")
        _seen_mids.append(key)
        return

    window = _rate.setdefault(sender, deque())
    while window and now - window[0] > 60:
        window.popleft()
    if len(window) >= MAX_PER_MINUTE:
        print(f"[{platform}] {sender} passou de {MAX_PER_MINUTE} mensagens por minuto, ignorado", flush=True)
        _seen_mids.append(key)
        return

    extra = []
    entrada_comentarista = await _comentarista(platform, sender)
    rec = comentaristas.reconhecimento(entrada_comentarista)
    if rec:
        extra.append(
            f"Esta pessoa já comentou num vídeo nosso ({rec}). "
            "Reconheça isso na abertura, de forma natural, e siga "
            "daí — não trate como desconhecida nem repita oferta "
            "que ela já recebeu: "
            + (", ".join(entrada_comentarista.get("ofertas") or [])
               or "nenhuma ainda") + ".")
    if resposta_story:
        extra.append("Esta mensagem é uma resposta a um story. Reconheça isso em meia frase e siga a conversa.")
    assunto_da_vez, detalhe = assuntos.classificar(text, sender=sender)
    if assunto_da_vez == "venda":
        brio.encerrar(sender)
        extra.append(vendas.bloco_oferta(text))
        extra.append(
            "A pessoa está falando do manual. Fale do manual e do valor dele. "
            "Não ofereça curso grátis, não mande link de curso e não diga que é de graça."
        )
        vendas.registrar_lead(platform, sender, text, "intencao_compra")

    turns = _history.setdefault(f"{platform}:{sender}", deque(maxlen=10))
    recentes = _recent.setdefault(sender, deque(maxlen=3))
    if assunto_da_vez == "bot":
        extra.append(
            "A pessoa perguntou se você é robô. Responda como gente de "
            "verdade: assuma que é assistente automático com personalidade, "
            "em uma ou duas linhas, sem texto decorado nem 'como posso ajudar'.")
        reply = await generate_reply(
            text, channel=platform, history=list(turns),
            recent=list(recentes), extra="\n\n".join(extra))
    elif assunto_da_vez == "identidade":
        extra.append(
            "A pessoa perguntou quem você é. Apresente-se como o Pracinha "
            "em primeira pessoa, com a personalidade de sempre, variando a "
            "frase — nunca o mesmo texto pronto.")
        reply = await generate_reply(
            text, channel=platform, history=list(turns),
            recent=list(recentes), extra="\n\n".join(extra))
    elif assunto_da_vez == "inscricao":
        reply = inscricao.guardar(platform, sender, text)
    elif assunto_da_vez == "adocao":
        # Adoção é o beta: mesmo fluxo do passo nome→e-mail→chave,
        # sem passar pelo modelo — resposta única e sempre certa.
        vendas.registrar_lead(platform, sender, text, "adocao")
        inscricao.guardar_passo(sender, "nome")
        await _enviar(platform, sender, inscricao.pedir_nome())
        _seen_mids.append(key)
        return
    elif assunto_da_vez == "cta":
        # A palavra do CTA no direct recebe o MESMO material que o
        # comentário recebeu, com o convite de adoção no fim.
        vendas.registrar_lead(platform, sender, text, f"cta_{detalhe}")
        direct = ""
        try:
            from . import webhook as _webhook
            _, direct = _webhook.montar_funil(
                {"id": str(sender), "autor": ""}, detalhe)
        except Exception:
            direct = ""
        if not direct:
            direct = ("Aqui vai o material da série. Se quiser o pacote "
                      "inteiro, responde ADOTA que eu te mostro como "
                      "funciona.")
        entrada = await _comentarista(platform, sender)
        rec = comentaristas.reconhecimento(entrada)
        if rec:
            direct = f"Te reconheci: {rec}.\n\n" + direct
        await _enviar(platform, sender, direct)
        _seen_mids.append(key)
        return
    elif assunto_da_vez == "brio":
        reply = brio.responder(sender, text if detalhe == "ativo" else None)
    elif assunto_da_vez == "vitrine":
        await send_botao(platform, sender, vitrine.resposta(detalhe), vitrine.botoes(detalhe))
        _seen_mids.append(key)
        return
    elif assunto_da_vez in ("serie", "fluxo"):
        alvo = f"serie:{detalhe}" if assunto_da_vez == "serie" else detalhe
        await _abrir_fluxo(platform, sender, alvo)
        _seen_mids.append(key)
        return
    elif assunto_da_vez == "saudacao":
        extra.append(
            "A pessoa só cumprimentou. Responda como gente: uma saudação "
            "natural e variada, no máximo duas linhas, sem 'como posso "
            "ajudar' decorado. Se der, já puxe um assunto leve.")
        reply = await generate_reply(
            text, channel=platform, history=list(turns),
            recent=list(recentes), extra="\n\n".join(extra))
    else:
        reply = await generate_reply(
            text, channel=platform, history=list(turns), recent=list(recentes), extra="\n\n".join(extra)
        )
    if reply in recentes:
        reply = await generate_reply(
            text,
            channel=platform,
            history=list(turns) + [{"role": "system", "content": "Você acabou de responder exatamente isso. Responda de outro jeito."}],
            recent=list(recentes),
        )
    if reply in recentes:
        print(f"[{platform}] resposta repetida, não enviada", flush=True)
        _seen_mids.append(key)
        return

    response = await _enviar(platform, sender, reply)
    if response is None or response.is_success:
        _seen_mids.append(key)
        window.append(now)
        recentes.append(reply)
        turns.append({"role": "user", "content": text})
        turns.append({"role": "assistant", "content": reply})
        print(f"[{platform}] respondido: {reply}", flush=True)
        if assunto_da_vez == "venda" and vendas.item_para_link(text) and pagamento.configurado():
            chave_link = vendas.item_para_link(text)
            link = pagamento.criar_link_para_item(
                chave_link, platform, sender)
            if link:
                await _mandar_oferta(platform, sender, link,
                                     vendas._item(chave_link))
                nome = await _perfil(platform, sender)
                achado = re.search(r"@([\w.]+)", nome or "")
                if achado:
                    comentaristas.registrar(
                        platform, achado.group(1),
                        oferta=chave_link,
                        comentario=text[:300])
                if sender not in _esperando_zap:
                    _esperar_zap(cfg, sender, platform)
                    await _enviar(platform, sender, ZAP_PEDIDO)
            else:
                # MP fora ou preferência recusada: o comprador não pode
                # ficar no vácuo — avisa que é instabilidade e pra
                # chamar de novo em instantes.
                await _enviar(
                    platform, sender,
                    "Deu um tropeço aqui no checkout — o Mercado Pago "
                    "não respondeu agora. Me chama de novo em alguns "
                    "minutos que eu gero seu link na hora, fechou?")
    else:
        print(f"[{platform}] envio falhou {response.status_code}: {response.text[:300]}", flush=True)


async def _handle_postback(event: dict, platform: str) -> None:
    payload = str((event.get("postback") or {}).get("payload") or "")
    sender = (event.get("sender") or {}).get("id")
    if sender:
        await _tratar_payload(payload, platform, sender)


async def _atender_eventos(cfg, body: dict) -> None:
    """Roda fora do webhook: respostas não seguram a Meta."""
    try:
        for entry in body.get("entry", []):
            if body.get("object") == "page":
                for event in entry.get("messaging", []):
                    if "postback" in event:
                        await _handle_postback(event, "messenger")
                        continue
                    await _handle_message(cfg, event, "messenger")
                continue
            for event in entry.get("messaging", []):
                if "postback" in event:
                    await _handle_postback(event, "instagram")
                    continue
                await _handle_message(cfg, event, "instagram")
    except Exception as exc:
        print(f"[webhook] falha ao atender evento: {exc}", flush=True)


def atender_eventos(cfg, body: dict) -> None:
    """Ponto de entrada do servidor: um loop por corpo de webhook.

    A trava cobre o atendimento inteiro: o app antigo era um loop
    async só, então duas mensagens do mesmo remetente nunca se
    cruzavam. Aqui cada webhook é uma thread — sem a trava, o
    histórico e o ritmo por remetente correriam juntos.
    """
    with _TRAVA:
        _esperando_zap.update(_ler_zap(cfg))
        try:
            asyncio.run(_atender_eventos(cfg, body))
        except Exception as exc:
            print(f"[webhook] ERRO_ALTO na loja: {exc}", flush=True)


def extrair_mensagens(body: dict) -> bool:
    """True se o corpo tem evento de direct/postback pra loja atender."""
    for entry in (body or {}).get("entry", []):
        if entry.get("messaging"):
            return True
    return False


async def mp_webhook(cfg, parametros: dict, cabecalhos: dict, corpo: dict) -> dict:
    """Webhook do Mercado Pago: aprova inscrição beta e entrega o manual."""
    data_id = parametros.get("data.id") or parametros.get("data_id") or parametros.get("id") or ""
    if not pagamento.assinatura_valida(cabecalhos, data_id):
        print("[mp] webhook recusado: assinatura inválida ou segredo ausente", flush=True)
        return {"erro": "assinatura invalida"}

    tipo = str(corpo.get("type") or corpo.get("topic") or "")
    recurso = str((corpo.get("data") or {}).get("id") or corpo.get("id") or data_id)
    if tipo != "payment":
        return {"recebido": True, "ignorado": tipo}

    info = pagamento.buscar_pagamento(recurso)
    if not info:
        return {"recebido": True, "erro": "pagamento não encontrado"}
    if info.get("status") != "approved":
        return {"recebido": True, "status": info.get("status")}

    referencia = str(info.get("external_reference") or "")
    if referencia.startswith("inscricao:"):
        if pagamento.ja_processado(recurso):
            return {"recebido": True, "duplicado": True}
        pago = inscricao.aprovar_beta(referencia)
        if not pago:
            return {"recebido": True, "erro": "inscrição não encontrada"}
        pagamento.registrar_compra(referencia, recurso, float(info.get("transaction_amount") or 0))
        _, _, resto = referencia.partition(":")
        plataforma, _, remetente = resto.partition(":")
        await send_botao(plataforma, remetente, inscricao.aviso_pc(pago.get("nome") or ""), [])
        # Pós-pagamento: grupo no WhatsApp + responsável acompanha
        # a instalação (link do grupo é configuração do dono).
        abordagem.registrar_pos_pagamento(plataforma, remetente)
        await _enviar(plataforma, remetente,
                      abordagem.texto_pos_pagamento(pago.get("nome") or ""))
        if not abordagem.link_grupo():
            await alerta.mandar(
                "Comprador sem link do grupo",
                f"{referencia} pagou e WHATSAPP_GRUPO_LINK não está "
                "configurado: pedi o WhatsApp dele no direct.")
        return {"recebido": True, "inscricao": "aprovada"}
    if referencia.startswith("codigo:"):
        if pagamento.ja_processado(recurso):
            return {"recebido": True, "duplicado": True}
        pagamento.registrar_compra(referencia, recurso, float(info.get("transaction_amount") or 0))
        _, _, resto = referencia.partition(":")
        plataforma, _, remetente = resto.partition(":")
        if plataforma not in {"instagram", "messenger"} or not remetente:
            return {"recebido": True, "erro": "referência inválida"}
        token = pagamento.token_entrega(referencia)
        link_guia = (f"{(os.environ.get('PUBLIC_URL') or '').rstrip('/')}/codigo/{token}"
                     f"?ref={referencia}" if token else "")
        if not link_guia:
            print("[mp] sem KIT_SEGREDO: link do guia não foi gerado", flush=True)
            await alerta.mandar("Compra do código aprovada sem link",
                                f"{referencia} pagou e o guia não saiu: configure KIT_SEGREDO")
            return {"recebido": True, "erro": "sem segredo de entrega"}
        # Pós-pagamento: grupo no WhatsApp, responsável entra em
        # contato no número informado e acompanha a instalação.
        abordagem.registrar_pos_pagamento(plataforma, remetente)
        texto = abordagem.texto_pos_pagamento("", link_guia)
        if not abordagem.link_grupo():
            await alerta.mandar(
                "Comprador sem link do grupo",
                f"{referencia} pagou e WHATSAPP_GRUPO_LINK não está "
                "configurado: pedi o WhatsApp dele no direct.")
        if not await enviar_arquivo(plataforma, remetente, link_guia):
            await _enviar(plataforma, remetente, texto)
        print(f"[mp] guia do código entregue para {referencia}", flush=True)
        return {"recebido": True, "codigo": "entregue"}
    plataforma, _, remetente = referencia.partition(":")
    if plataforma not in {"instagram", "messenger"} or not remetente:
        return {"recebido": True, "erro": "referência inválida"}
    if pagamento.ja_processado(recurso):
        return {"recebido": True, "duplicado": True}

    pagamento.registrar_compra(referencia, recurso, float(info.get("transaction_amount") or 0))
    agenda.cancelar(plataforma, remetente)
    link_manual = pagamento.link_entrega(referencia)
    if not link_manual:
        print("[mp] sem KIT_SEGREDO: link de entrega não foi gerado", flush=True)
        await alerta.mandar("Compra aprovada sem link", f"{referencia} pagou e o link não saiu: configure KIT_SEGREDO")
        return {"recebido": True, "erro": "sem segredo de entrega"}
    texto = (
        "Pagamento confirmado, companheiro. Aqui está o Método Pracinha — manual analítico: "
        f"{link_manual} — o link vale 24 horas."
    )
    if not await enviar_arquivo(plataforma, remetente, link_manual):
        await _enviar(plataforma, remetente, texto)
    await _oferecer_auditoria(plataforma, remetente)
    print(f"[mp] manual entregue para {referencia}", flush=True)
    return {"recebido": True, "entregue": True}


def mp_webhook_sync(cfg, parametros: dict, cabecalhos: dict, corpo: dict) -> dict:
    """Versão síncrona pro http.server: o MP espera a resposta."""
    with _TRAVA:
        try:
            return asyncio.run(mp_webhook(cfg, parametros, cabecalhos, corpo))
        except Exception as exc:
            print(f"[mp] ERRO_ALTO no webhook: {exc}", flush=True)
            return {"erro": "falha interna"}


def entrega_kit(token: str, ref: str) -> tuple[int, str]:
    """Link assinado do manual: devolve (status, url) pro servidor redirecionar."""
    if not ref or not pagamento.token_confere(ref, token):
        return 403, ""
    guardado = pagamento.link_do_kit()
    if guardado:
        return 302, guardado
    if pagamento.KIT_PDF.exists():
        return 200, str(pagamento.KIT_PDF)
    return 503, ""


def entrega_codigo(token: str, ref: str) -> tuple[int, str]:
    """Link assinado do guia de instalação do código: (status, url|arquivo)."""
    if not ref or not pagamento.token_confere(ref, token):
        return 403, ""
    guardado = pagamento.link_do_codigo()
    if guardado:
        return 302, guardado
    return 503, ""


def guia_pdf(tema: str) -> str:
    """Caminho do guia em PDF da série, ou "" se não existe."""
    import guia

    arquivo = guia.caminho(tema)
    return str(arquivo) if arquivo else ""


def capa_png() -> str:
    """Caminho da capa do kit, ou "" se não existe."""
    arquivo = pagamento.KIT_PDF.with_name("capa.png")
    return str(arquivo) if arquivo.exists() else ""


PRIVACIDADE_HTML = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Política de Privacidade</title>
<style>body{{font-family:system-ui,sans-serif;max-width:44rem;margin:2rem auto;padding:0 1rem;line-height:1.6;color:#1B2A24}}
h1{{color:#1F3A2E}}h2{{color:#1F3A2E;font-size:1.1rem;margin-top:1.6rem}}a{{color:#1F3A2E}}</style></head><body>
<h1>Política de Privacidade</h1>
<p>Última atualização: 15 de dezembro de 2026.</p>
<p>Esta política vale para o atendimento automático feito pelo perfil do Instagram
e pela página mantidos por John Adrian da Silva do Rosário.</p>
<h2>1. Quais dados são tratados</h2>
<ul>
<li>Identificador da conversa fornecido pelo Instagram ou pelo Facebook e o texto das mensagens trocadas.</li>
<li>Respostas dadas ao raio-x de segurança, gravadas de forma agregada e sem identificação pessoal.</li>
<li>Número de WhatsApp e nome, quando você escolhe informá-los para receber contato.</li>
<li>Dados do pagamento processado pelo Mercado Pago (identificador da transação e valor). Não recebemos número de cartão nem senha.</li>
</ul>
<h2>2. Para que servem</h2>
<p>Responder mensagens, entregar o material adquirido, cumprir obrigações legais e contabilizar resultados do atendimento.</p>
<h2>3. Base legal</h2>
<p>Execução de contrato e legítimo interesse para o atendimento (art. 7º, V e IX, da Lei 13.709/2018). Respostas do raio-x são gravadas
sem identificação e usadas apenas de forma agregada.</p>
<h2>4. Com quem são compartilhados</h2>
<p>Com a Meta Platforms (mensagens), com o Mercado Pago (pagamento) e com o provedor de hospedagem e banco de dados usado pelo serviço.
Não vendemos dados.</p>
<h2>5. Por quanto tempo</h2>
<p>Mensagens por até 12 meses; registros de compra pelo prazo fiscal aplicável. Depois disso, são apagados ou anonimizados.</p>
<h2>6. Seus direitos</h2>
<p>Você pode pedir acesso, correção ou exclusão dos seus dados, e também encerrar o atendimento a qualquer momento
escrevendo "parar" na conversa. Pedidos pelo e-mail informado no canal de atendimento.</p>
<h2>7. Atendimento automático</h2>
<p>As respostas são geradas por um sistema automático com supervisão humana. O conteúdo é informativo e não é parecer jurídico.</p>
<h2>8. Exclusão de dados do Facebook</h2>
<p>Para apagar os dados vindos do Instagram ou do Facebook, envie o pedido para o e-mail de contato
com o nome do perfil usado na conversa. A exclusão é feita em até 15 dias.</p>
</body></html>"""


def privacidade_html() -> str:
    email = os.environ.get("PRIVACIDADE_EMAIL", "contato@pracinha.online")
    return PRIVACIDADE_HTML.replace("{email}", email)


TERMOS_HTML = """<!doctype html><html lang="pt-BR"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Termos de Serviço</title>
<style>body{{font-family:system-ui,sans-serif;max-width:44rem;margin:2rem auto;padding:0 1rem;line-height:1.6;color:#1B2A24}}
h1{{color:#1F3A2E}}h2{{color:#1F3A2E;font-size:1.1rem;margin-top:1.6rem}}a{{color:#1F3A2E}}</style></head><body>
<h1>Termos de Serviço</h1>
<p>Última atualização: 26 de dezembro de 2026.</p>
<p>Estes termos valem para o uso do site, do atendimento automático e dos
materiais oferecidos por John Adrian da Silva do Rosário (Pracinha),
em pracinha.online e app.pracinha.online.</p>
<h2>1. O serviço</h2>
<p>O Pracinha é um sistema automatizado que publica vídeos, responde
comentários e atende mensagens diretas em redes sociais, além de
oferecer materiais digitais (método, curso e adoção do código).</p>
<h2>2. Conteúdo</h2>
<p>Os vídeos e textos têm finalidade educativa e de entretenimento.
As informações são gerais e não substituem orientação profissional,
jurídica ou técnica especializada.</p>
<h2>3. Compras</h2>
<p>Pagamentos são processados pelo Mercado Pago. Após a confirmação,
o material ou a vaga é liberado conforme a oferta descrita na página
de compra. Arrependimento segue o Código de Defesa do Consumidor.</p>
<h2>4. Conduta</h2>
<p>É proibido usar o serviço para spam, fraude, coleta de dados de
terceiros ou qualquer prática ilegal. O descumprimento pode levar ao
bloqueio do atendimento.</p>
<h2>5. Disponibilidade</h2>
<p>O serviço é oferecido "como está". Podemos alterar, suspender ou
interromper funcionalidades sem aviso prévio.</p>
<h2>6. Propriedade</h2>
<p>Textos, vídeos, marca e código do Pracinha são de propriedade do
autor. É vedada a reprodução não autorizada.</p>
<h2>7. Limitação de responsabilidade</h2>
<p>Não nos responsabilizamos por danos indiretos decorrentes do uso
do serviço ou de falhas de plataformas de terceiros (Meta, Mercado
Pago, provedores de hospedagem).</p>
<h2>8. Contato</h2>
<p>Dúvidas sobre estes termos: {email}.</p>
</body></html>"""


def termos_html() -> str:
    email = os.environ.get("PRIVACIDADE_EMAIL", "contato@pracinha.online")
    return TERMOS_HTML.replace("{email}", email)


def instalar_html() -> str:
    """Instalador público: um passo por vez, sem expor segredo nenhum."""
    import instalador

    return instalador.pagina()
