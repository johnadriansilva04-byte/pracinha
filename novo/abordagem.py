"""Fluxo de abordagem de venda do Código Pracinha (ordem 28/12).

Alvo certo: perfil com muito seguidor e pouca postagem — é quem
sente a dor de não postar. O sistema guarda a fila de alvos, monta
o lote do dia (5 a 7) com o gancho do grupo gratuito — SEM o
link na primeira mensagem (correção 28/12 01:01): só a pergunta
de interesse, com botões "Enviar link" / "Não interessa" onde a
plataforma permite; clicou sim, aí vai o link. PAUSA no disparo frio automático (28/12 11:37): DM fria
automatizada fora da API oficial é risco alto de bloqueio e a API
só responde quem interagiu (janela de 24h/comentário). O motor
prepara lote e textos sem pedir aprovação do dono; a abordagem
fria é manual assistida (5 a 7/dia, pessoa envia) ou canal com
opt-in. Envio automático só depois que a pessoa interagiu.
Depois do envio registrado, a resposta
que chega no direct é reconhecida aqui: quem pediu pra parar nunca
mais é chamado; quem respondeu recebe a oferta da fila (R$ 97,99)
com link só no direct, pelo funil da loja.

Estado no cofre (abordagem.json), mesmo caminho dos comentaristas.
"""
import os
import re
import threading
import unicodedata
from datetime import datetime, timedelta, timezone

import cofre

OBJETO = "abordagem.json"
_TRAVA = threading.Lock()
PRECO_FILA = "R$ 97,99"
PAGINA_FILA = "https://pracinha.online/codigo"
LOTE_MIN, LOTE_MAX = 5, 7
LEMBRETE_DIAS = 4
JANELA_INTERACAO_HORAS = 24
# Origens aceitas do primeiro contato. "automatico_frio" é
# recusado no código: sem interação/opt-in, quem envia é a
# pessoa (manual assistido), nunca o bot.
ORIGENS_ENVIO = ("manual", "interacao", "opt_in")

PARAR = ("para", "pare", "parar", "stop", "sair", "cancelar",
         "chega", "nao quero", "não quero", "nao me chama",
         "não me chama", "sem interesse", "nao tenho interesse",
         "não tenho interesse", "nao interessa", "não interessa")

FRASES_RAMO = {
    "barbearia": "Corte e horário vago precisam aparecer toda semana sem tu parar pra postar.",
    "academia": "Treino, horário de aula e matrícula precisam aparecer toda semana, sem depender de alguém lembrar de postar.",
    "restaurante": "Prato do dia e promoção vendem no horário certo, antes de a fome bater — não depois.",
    "pizzaria": "Prato do dia e promoção vendem no horário certo, antes de a fome bater — não depois.",
    "estetica": "Resultado e agenda aberta precisam de constância pra virar agendamento.",
    "loja": "Modelo novo e promoção giram rápido e pedem postagem frequente sem travar teu dia.",
}
FRASE_PADRAO = "Quem tem seguidor e posta pouco perde cliente pra quem aparece todo dia."


def _bucket(bucket=""):
    return bucket or os.environ.get("POSTS_BUCKET", "docs")


def _agora():
    return datetime.now(timezone.utc)


def _iso(momento=None):
    return (momento or _agora()).isoformat(timespec="seconds")


def normalizar_usuario(usuario):
    return str(usuario or "").strip().lstrip("@").lower()


def chave(plataforma, usuario):
    return f"{str(plataforma or 'instagram').strip().lower()}:" \
           f"{normalizar_usuario(usuario)}"


def _sem_acento(texto):
    return "".join(c for c in unicodedata.normalize(
        "NFKD", str(texto or "")) if not unicodedata.combining(c))


def pediu_pra_parar(texto):
    baixo = _sem_acento(texto).lower().strip().rstrip("!.")
    return any(re.search(rf"\b{re.escape(_sem_acento(p))}\b", baixo)
               for p in PARAR)


def pontuar(seguidores=0, posts_30d=None, dias_sem_postar=None):
    """Muito seguidor + pouca postagem = topo da fila."""
    try:
        seg = max(0, int(seguidores or 0))
    except (TypeError, ValueError):
        seg = 0
    pontos = min(seg, 100000) / 100.0
    if dias_sem_postar is not None:
        try:
            pontos += min(max(0, int(dias_sem_postar)), 90) * 10
        except (TypeError, ValueError):
            pass
    if posts_30d is not None:
        try:
            pontos += max(0, 12 - int(posts_30d)) * 40
        except (TypeError, ValueError):
            pass
    return round(pontos, 1)


GANCHO_GRUPO = (
    "Estamos abrindo novas vagas de um novo grupo, gratuito pra "
    "participar: uma nova comunidade sobre como postar e "
    "automatizar conteúdo na internet. Notei que o teu perfil "
    "tem vários seguidores, mas pouco conteúdo — e é justamente "
    "pra isso que a gente serve.")

PERGUNTA_ABORDAGEM = (
    "Lá dentro a gente mostra como publicar automático todo "
    "dia, sem pagar mensalidade e sem saber programar. "
    "Quer que eu te envie o link do grupo pra entrar e ver?")

# Botões da primeira mensagem (correção 28/12 01:01): o toque
# volta como texto no direct; onde não der botão, a pessoa
# responde por texto e cai na mesma classificação.
BOTOES_ABORDAGEM = [("Enviar link", "enviar link"),
                    ("Não interessa", "não interessa")]


def texto_abordagem(alvo):
    """Primeira mensagem (gancho 28/12 00:57, correção 01:01):
    curta, reta, sobre o tema daquela loja — o problema já
    existe (muito seguidor, pouco conteúdo). SEM link e SEM
    preço de cara: só a pergunta de interesse, com os botões
    BOTOES_ABORDAGEM onde a plataforma permite. Clicou/respondeu
    sim, aí sim vai o link do grupo (etapa "grupo")."""
    nome = str(alvo.get("nome") or "").strip()
    ramo = _sem_acento(alvo.get("ramo") or "").lower().strip()
    problema = str(alvo.get("problema") or "").strip() or \
        FRASES_RAMO.get(ramo, FRASE_PADRAO)
    saudacao = f"Fala, {nome}, tudo bem?" if nome else "Fala, tudo bem?"
    partes = [f"{saudacao} Aqui é o John.", problema, GANCHO_GRUPO,
              PERGUNTA_ABORDAGEM]
    return "\n\n".join(partes)


# --- caminho de venda pré-escrito, sem LLM (ordem 28/12) ---
# Etapas: interesse -> detalhes -> preco -> checkout ->
# pós-pagamento. LLM só entra se a resposta fugir do esperado
# (objeção/pergunta imprevista), sem inventar preço nem promessa.

_GRUPO = ("enviar link", "envia o link", "manda o link",
          "quero o link", "pode enviar", "sim")
_INTERESSE = ("quero", "manda", "pode mandar", "detalhes",
              "mais detalhes", "conta mais", "como funciona",
              "interesse", "tenho interesse", "fala mais", "e ai")
_PRECO = ("preco", "preço", "quanto", "valor", "custa", "custo")
_CHECKOUT = ("quero entrar", "quero comprar", "comprar", "fechar",
             "garantir", "pagar", "link", "checkout", "pix",
             "cartao", "cartão", "bora", "vamos")
_OBJECAO = ("caro", "sem dinheiro", "nao tenho pc", "não tenho pc",
            "sem computador", "nao sei programar",
            "não sei programar", "e seguro", "é seguro", "golpe",
            "funciona mesmo", "mensalidade")


def classificar_resposta(texto, etapa_atual=""):
    """Etapa do caminho pré-escrito, ou 'llm_reserva' se fugiu
    do esperado. Parar sempre vence."""
    if pediu_pra_parar(texto):
        return "parar"
    baixo = _sem_acento(texto).lower().strip()
    # Quem já quer comprar não volta pro grupo: checkout forte
    # vence o sim. Sim à pergunta da abordagem (botão ou texto)
    # manda o link do grupo; "detalhes/como funciona" pula direto
    # pros detalhes.
    forte = ("quero entrar", "quero comprar", "comprar", "fechar",
             "garantir", "pagar", "checkout", "pix")
    if any(p in baixo for p in forte):
        return "checkout"
    if etapa_atual in ("", "abordado", "respondeu") and \
            "detalhes" not in baixo and "como funciona" not in baixo and \
            any(re.search(rf"\b{re.escape(_sem_acento(p))}\b", baixo)
                for p in _GRUPO):
        return "grupo"
    if any(p in baixo for p in (_sem_acento(x) for x in _CHECKOUT)):
        return "checkout"
    if any(p in baixo for p in (_sem_acento(x) for x in _PRECO)):
        return "preco"
    if any(p in baixo for p in (_sem_acento(x) for x in _OBJECAO)):
        return "objecao"
    if any(re.search(rf"\b{re.escape(_sem_acento(p))}\b", baixo)
           for p in _INTERESSE):
        return "detalhes" if etapa_atual in ("", "abordado",
                                             "respondeu",
                                             "grupo") else "preco"
    if len(baixo.split()) <= 3 and etapa_atual in ("", "abordado"):
        return "detalhes"
    return "llm_reserva"


def texto_etapa(etapa, nome="", link_checkout=""):
    """Resposta pré-escrita de cada etapa. Link só no direct."""
    primeiro = str(nome or "").strip().split(" ")[0]
    oi = f"Boa, {primeiro}! " if primeiro else "Boa! "
    if etapa == "grupo":
        grupo = link_grupo()
        if grupo:
            return (
                oi + "Aqui está o link do grupo gratuito no "
                f"WhatsApp, a comunidade de quem automatiza "
                f"conteúdo: {grupo}\n\nEntra lá pra ver a máquina "
                "funcionando. E se quiser, eu te explico aqui "
                "também como publicar automático todo dia, sem "
                "mensalidade e sem saber programar — é só "
                "responder QUERO.")
        return (
            oi + "Perfeito! Me confirma teu WhatsApp com DDD "
            "aqui que eu te mando o convite do grupo gratuito. "
            "Enquanto isso, quer que eu te explique como "
            "publicar automático todo dia, sem mensalidade e "
            "sem saber programar?")
    if etapa == "detalhes":
        return (
            oi + "É o Código Pracinha: um aplicativo teu, que "
            "publica automático nos horários programados, responde "
            "comentário e chama o cliente no direct — sem tu parar "
            "pra postar na mão e sem mensalidade, porque o código "
            "é teu.\n\nE tu não precisa saber programar: são duas "
            "IAs trabalhando juntas por ti — o Muse e o Devin "
            "fazem tudo, instalam e deixam rodando. Tem PC, roda aí "
            "mesmo de graça; não tem, hospeda num servidor. E ainda "
            "tem o acompanhamento do ADM na instalação, até ficar "
            "funcionando." + _convite_grupo() +
            "\n\nQuer que eu te passe o valor pra entrar na fila?")
    if etapa == "preco":
        return (
            f"A liberação é dia 4 de maio e agora é fila de espera: "
            f"{PRECO_FILA}, pagamento único, sem mensalidade. "
            f"Página: {PAGINA_FILA}\n\nQuer garantir teu lugar? "
            "Responde QUERO que eu te mando o link de pagamento "
            "aqui no direct.")
    if etapa == "checkout":
        texto = (oi + f"Fechado: {PRECO_FILA} pra entrar na fila "
                 f"do Código Pracinha, liberação dia 4 de maio.")
        if link_checkout:
            texto += f"\n\nPaga por aqui: {link_checkout}"
        else:
            texto += f"\n\nEntra por aqui: {PAGINA_FILA}"
        texto += ("\n\nPagou, me chama aqui que eu te mando o "
                  "grupo dos compradores no WhatsApp e o "
                  "responsável acompanha tua instalação.")
        return texto
    if etapa == "objecao":
        return (
            "Justo perguntar. Resumindo sem enrolação: é pagamento "
            f"único de {PRECO_FILA} na fila, sem mensalidade; tu não "
            "precisa saber programar — duas IAs trabalhando juntas, "
            "o Muse e o Devin, fazem tudo por ti; tem PC roda em "
            "casa, não tem hospeda num servidor. Depois do "
            "pagamento tu entra no grupo dos compradores e o ADM "
            "acompanha a instalação na tua máquina até rodar.\n\n"
            "Quer que eu te mande o link pra garantir o lugar?")
    return ""


def texto_venda(nome="", link_checkout=""):
    """Oferta da fila — só no direct, depois que a pessoa chamou."""
    primeiro = str(nome or "").strip().split(" ")[0]
    abertura = f"Boa, {primeiro}! " if primeiro else "Boa! "
    texto = (
        abertura + "É o Código Pracinha: o código-fonte inteiro, tu "
        "baixa e instala sozinho — na verdade nem tu, o Muse "
        "instala pelo GitHub e um agente local deixa rodando. Não "
        "precisa saber programar nem ler manual. Tem PC, roda em "
        "casa de graça; não tem, hospeda num servidor.\n\n"
        f"Liberação dia 4 de maio, agora é fila de espera: "
        f"{PRECO_FILA} pra entrar na fila. Página: {PAGINA_FILA}")
    if link_checkout:
        texto += f"\n\nPra garantir teu lugar direto: {link_checkout}"
    return texto


def link_grupo(bucket=""):
    """Link do grupo de WhatsApp dos compradores: configuração do
    dono, nunca inventado nem gravado no repositório. Vale o
    WHATSAPP_GRUPO_LINK da máquina dele; sem ele, o link guardado
    no cofre pela extensão (POST /muse/abordagem/grupo)."""
    do_ambiente = (os.environ.get("WHATSAPP_GRUPO_LINK") or "").strip()
    if do_ambiente:
        return do_ambiente
    try:
        config = ler(bucket).get("config") or {}
    except Exception:
        return ""
    return str(config.get("whatsapp_grupo_link") or "").strip()


def _convite_grupo():
    grupo = link_grupo()
    if not grupo:
        return ""
    return ("\n\nE já entra no nosso grupo gratuito no "
            f"WhatsApp, a comunidade de quem automatiza "
            f"conteúdo: {grupo}")


def definir_link_grupo(link, bucket=""):
    """Guarda o link do grupo no cofre da máquina do dono.

    Só aceita convite do WhatsApp; o valor nunca volta na resposta
    nem entra no código — quem lê é o pós-pagamento."""
    link = str(link or "").strip()
    if not link.startswith("https://chat.whatsapp.com/"):
        return {"ok": False,
                "erro": "link tem que ser convite "
                        "https://chat.whatsapp.com/..."}
    with _TRAVA:
        dados = ler(bucket)
        dados.setdefault("config", {})["whatsapp_grupo_link"] = link
        _gravar(dados, bucket)
    return {"ok": True, "grupo_configurado": True}


def texto_pos_pagamento(nome="", link_guia=""):
    """Depois do pagamento aprovado: grupo, contato do responsável,
    código liberado e acompanhamento da instalação."""
    primeiro = str(nome or "").strip().split(" ")[0]
    abertura = f"Pagamento confirmado, {primeiro}! " if primeiro \
        else "Pagamento confirmado, companheiro! "
    partes = [abertura + "Teu lugar na fila do Código Pracinha "
              "tá garantido e o código tá liberado pra ti."]
    if link_guia:
        partes.append(f"Guia de instalação passo a passo: "
                      f"{link_guia} — ele vale 24 horas.")
    grupo = link_grupo()
    if grupo:
        partes.append(
            f"Entra no grupo dos compradores no WhatsApp: {grupo}\n"
            "Ao entrar, informa teu número lá: o responsável entra "
            "em contato contigo nesse número pra acompanhar a "
            "instalação na tua máquina até ficar rodando.")
    else:
        partes.append(
            "Me manda teu WhatsApp com DDD aqui: o responsável "
            "entra em contato contigo nesse número pra acompanhar "
            "a instalação na tua máquina até ficar rodando.")
    partes.append(
        "O pacote é o código inteiro e tu não precisa saber "
        "programar: duas IAs trabalhando juntas, o Muse e o "
        "Devin, fazem tudo por ti, com o acompanhamento do ADM "
        "na instalação. Qualquer passo que travar, chama aqui "
        "que a gente destrava junto.")
    return "\n\n".join(partes)


def registrar_pos_pagamento(plataforma, sender_id="", usuario="",
                            bucket=""):
    """Comprador identificado: vendeu + etapa de instalação."""
    with _TRAVA:
        dados = ler(bucket)
        alvo = _achar(dados, plataforma, sender_id, usuario)
        if not alvo:
            return None
        alvo["status"] = "vendeu"
        alvo["vendeu_em"] = _iso()
        alvo["etapa"] = "instalacao"
        alvo.setdefault("historico", []).append(
            {"tipo": "pagamento", "quando": _iso(),
             "grupo_enviado": bool(link_grupo())})
        _gravar(dados, bucket)
        return alvo


def texto_lembrete(alvo):
    nome = str(alvo.get("nome") or "").strip()
    saudacao = f"Fala, {nome}," if nome else "Fala,"
    return (
        f"{saudacao} só passando pra não ficar no vácuo: a fila do "
        f"Pracinha segue aberta por {PRECO_FILA} até a liberação de "
        "4 de maio. Se não for pra ti, sem problema nenhum — me diz "
        "que eu não te chamo mais sobre isso.")


# --- estado (puro onde dá, cofre na borda) ---

def _vazio():
    return {"alvos": {}, "lotes": {}, "config": {}}


def ler(bucket=""):
    dados = cofre.ler(_bucket(bucket), OBJETO, dict, padrao={})
    if not isinstance(dados, dict):
        return _vazio()
    dados.setdefault("alvos", {})
    dados.setdefault("lotes", {})
    dados.setdefault("config", {})
    return dados


def _gravar(dados, bucket=""):
    cofre.gravar(_bucket(bucket), OBJETO, dados)


def aplicar_alvos(dados, alvos):
    """Entra alvo novo sem duplicar; bloqueado nunca volta."""
    dados = dados if isinstance(dados, dict) else _vazio()
    tabela = dados.setdefault("alvos", {})
    entraram, ignorados = [], []
    for bruto in alvos or []:
        if not isinstance(bruto, dict):
            continue
        usuario = normalizar_usuario(
            bruto.get("usuario") or bruto.get("perfil"))
        if not usuario:
            continue
        k = chave(bruto.get("plataforma") or "instagram", usuario)
        if k in tabela:
            ignorados.append(k)
            continue
        entrada = {
            "chave": k,
            "plataforma": k.split(":", 1)[0],
            "usuario": usuario,
            "nome": str(bruto.get("nome") or "")[:80],
            "ramo": str(bruto.get("ramo") or "")[:40],
            "cidade": str(bruto.get("cidade") or "")[:60],
            "seguidores": bruto.get("seguidores") or 0,
            "posts_30d": bruto.get("posts_30d"),
            "dias_sem_postar": bruto.get("dias_sem_postar"),
            "por_que": str(bruto.get("por_que") or "")[:200],
            "problema": str(bruto.get("problema") or "")[:240],
            "status": "na_fila",
            "historico": [],
            "criado_em": _iso(),
        }
        entrada["pontos"] = pontuar(
            entrada["seguidores"], entrada["posts_30d"],
            entrada["dias_sem_postar"])
        tabela[k] = entrada
        entraram.append(k)
    return dados, entraram, ignorados


def adicionar_alvos(alvos, bucket=""):
    with _TRAVA:
        dados, entraram, ignorados = aplicar_alvos(ler(bucket), alvos)
        if entraram:
            _gravar(dados, bucket)
    return {"entraram": entraram, "ignorados": ignorados,
            "resumo": resumo(dados)}


def montar_lote(dados, limite=LOTE_MAX, hoje=None):
    """Lote do dia pronto pra abordagem manual assistida.

    Sem aprovação do dono por lote (ordem 28/12 11:36) e sem
    disparo frio automático (pausa 11:37): o lote sai pronto,
    com texto e botões, pra pessoa enviar 5 a 7 no dia."""
    limite = max(LOTE_MIN, min(int(limite or LOTE_MAX), LOTE_MAX))
    dia = (hoje or _agora()).strftime("%Y-%m-%d")
    lotes = dados.setdefault("lotes", {})
    if dia in lotes and lotes[dia].get("status") in (
            "pendente_aprovacao", "aprovado", "pronto"):
        return dados, lotes[dia], False
    fila = [a for a in dados.get("alvos", {}).values()
            if a.get("status") == "na_fila"]
    fila.sort(key=lambda a: -(a.get("pontos") or 0))
    escolhidos = fila[:limite]
    lote = {
        "id": dia, "status": "pronto",
        "modo_envio": "manual_assistido",
        "disparo_frio_automatico": False,
        "criado_em": _iso(),
        "itens": [{"chave": a["chave"], "usuario": a["usuario"],
                   "nome": a.get("nome") or "",
                   "seguidores": a.get("seguidores") or 0,
                   "pontos": a.get("pontos") or 0,
                   "texto": texto_abordagem(a),
                   "modo_envio": "manual_assistido",
                   "botoes": [list(b) for b in BOTOES_ABORDAGEM]}
                  for a in escolhidos],
    }
    for a in escolhidos:
        a["status"] = "no_lote"
        a["lote"] = dia
    lotes[dia] = lote
    return dados, lote, True


def lote_do_dia(limite=LOTE_MAX, bucket=""):
    with _TRAVA:
        dados, lote, novo = montar_lote(ler(bucket), limite)
        if novo:
            _gravar(dados, bucket)
    return lote


def aprovar_lote(lote_id="", bucket=""):
    """Libera o lote do dia (compat: rota antiga /aprovar).

    Não é aprovação do dono nem disparo: só marca o lote como
    pronto pra abordagem manual assistida/opt-in."""
    with _TRAVA:
        dados = ler(bucket)
        lotes = dados.get("lotes") or {}
        lote = lotes.get(lote_id) if lote_id else None
        if lote is None and lotes:
            lote = lotes[sorted(lotes)[-1]]
        if not lote:
            return {"ok": False, "erro": "sem lote pra aprovar"}
        lote["status"] = "pronto"
        lote["liberado_em"] = _iso()
        for item in lote.get("itens") or []:
            alvo = dados["alvos"].get(item["chave"])
            if alvo and alvo.get("status") == "no_lote":
                alvo["status"] = "pronto"
        _gravar(dados, bucket)
    return {"ok": True, "lote": lote}


def registrar_envio(chave_alvo, canal="", sender_id="", bucket="",
                    origem="manual"):
    """Registra o primeiro contato já feito pelo caminho seguro.

    origem="manual": pessoa enviou (abordagem fria assistida).
    origem="interacao"/"opt_in": a pessoa interagiu antes e o
    envio automático cabe na janela da API. Disparo frio
    automático é recusado. Lei 1: repetir o registro devolve
    ja_existe sem duplicar histórico nem lembrete."""
    origem = str(origem or "manual").strip().lower()
    if origem not in ORIGENS_ENVIO:
        return {"ok": False,
                "erro": "disparo frio automático pausado: DM fria "
                        "só manual assistida; automático só após "
                        "interação/opt-in da pessoa"}
    with _TRAVA:
        dados = ler(bucket)
        alvo = dados.get("alvos", {}).get(chave_alvo)
        if not alvo:
            return {"ok": False, "erro": "alvo desconhecido"}
        if alvo.get("status") == "bloqueado":
            return {"ok": False, "erro": "alvo bloqueado: pediu pra parar"}
        if any(h.get("tipo") == "abordagem"
               for h in alvo.get("historico") or []):
            return {"ok": True, "ja_existe": True, "alvo": alvo}
        if alvo.get("status") not in ("pronto", "aprovado",
                                      "no_lote", "abordado"):
            return {"ok": False,
                    "erro": "alvo fora do lote do dia"}
        agora = _agora()
        alvo["status"] = "abordado"
        alvo["abordado_em"] = _iso(agora)
        alvo["origem_envio"] = origem
        alvo["canal"] = canal or alvo.get("plataforma") or ""
        if sender_id:
            alvo["sender_id"] = str(sender_id)
        # Lembrete automático só pra quem interagiu/deu opt-in;
        # abordagem manual fria não ganha cobrança automática.
        if origem in ("interacao", "opt_in"):
            alvo["lembrete_em"] = _iso(
                agora + timedelta(days=LEMBRETE_DIAS))
        alvo.setdefault("historico", []).append(
            {"tipo": "abordagem", "quando": _iso(agora),
             "canal": alvo["canal"], "origem": origem})
        _gravar(dados, bucket)
    return {"ok": True, "alvo": alvo}


def _achar(dados, plataforma, sender_id="", usuario=""):
    tabela = dados.get("alvos", {})
    if usuario:
        alvo = tabela.get(chave(plataforma, usuario))
        if alvo:
            return alvo
    if sender_id:
        for alvo in tabela.values():
            if str(alvo.get("sender_id") or "") == str(sender_id):
                return alvo
    return None


def registrar_resposta(plataforma, sender_id="", usuario="",
                       texto="", bucket=""):
    """Resposta no direct de quem foi abordado.

    Devolve None se não é alvo nosso. Pediu pra parar: bloqueia
    pra sempre. Respondeu: marca e devolve o alvo pra loja vender
    no direct (link nunca fora daqui)."""
    with _TRAVA:
        dados = ler(bucket)
        alvo = _achar(dados, plataforma, sender_id, usuario)
        if not alvo or alvo.get("status") == "bloqueado":
            return None
        # Interação da pessoa (DM/comentário) é o opt-in que
        # libera o caminho automático na janela de 24h, mesmo
        # se ela ainda estava só na fila/lote preparado.
        agora = _iso()
        if sender_id and not alvo.get("sender_id"):
            alvo["sender_id"] = str(sender_id)
        alvo.setdefault("historico", []).append(
            {"tipo": "resposta", "quando": agora,
             "texto": str(texto or "")[:300]})
        if pediu_pra_parar(texto):
            alvo["status"] = "bloqueado"
            alvo["bloqueado_em"] = agora
            _gravar(dados, bucket)
            return {"alvo": alvo, "acao": "parar"}
        etapa = classificar_resposta(texto, alvo.get("etapa") or "")
        if alvo.get("status") != "vendeu":
            alvo["status"] = "respondeu"
        alvo["respondeu_em"] = agora
        alvo["interagiu_em"] = agora
        alvo["janela_ate"] = _iso(
            _agora() + timedelta(hours=JANELA_INTERACAO_HORAS))
        if etapa != "llm_reserva":
            alvo["etapa"] = etapa
        _gravar(dados, bucket)
        return {"alvo": alvo, "acao": etapa}


def marcar_venda(chave_alvo, bucket=""):
    with _TRAVA:
        dados = ler(bucket)
        alvo = dados.get("alvos", {}).get(chave_alvo)
        if not alvo:
            return {"ok": False, "erro": "alvo desconhecido"}
        alvo["status"] = "vendeu"
        alvo["vendeu_em"] = _iso()
        _gravar(dados, bucket)
    return {"ok": True, "alvo": alvo}


def lembretes_vencidos(dados=None, agora=None, bucket=""):
    """Abordado sem resposta há 4 dias: um lembrete só, nunca
    pra bloqueado nem pra quem já respondeu."""
    dados = dados if dados is not None else ler(bucket)
    agora = agora or _agora()
    vencidos = []
    for alvo in dados.get("alvos", {}).values():
        if alvo.get("status") != "abordado":
            continue
        if alvo.get("origem_envio") not in ("interacao", "opt_in") \
                and not alvo.get("interagiu_em"):
            continue
        if any(h.get("tipo") == "lembrete"
               for h in alvo.get("historico") or []):
            continue
        quando = alvo.get("lembrete_em") or ""
        try:
            limite = datetime.fromisoformat(quando)
        except ValueError:
            continue
        if limite <= agora:
            vencidos.append({"chave": alvo["chave"],
                             "usuario": alvo["usuario"],
                             "texto": texto_lembrete(alvo)})
    return vencidos


def resumo(dados=None, bucket=""):
    dados = dados if dados is not None else ler(bucket)
    contagem = {}
    for alvo in dados.get("alvos", {}).values():
        status = alvo.get("status") or "?"
        contagem[status] = contagem.get(status, 0) + 1
    lotes = dados.get("lotes") or {}
    ultimo = lotes[sorted(lotes)[-1]] if lotes else None
    config = dados.get("config") or {}
    grupo = bool((os.environ.get("WHATSAPP_GRUPO_LINK") or "").strip()
                 or config.get("whatsapp_grupo_link"))
    return {"alvos": contagem, "total": len(dados.get("alvos", {})),
            "modo_envio": "manual_assistido_ou_opt_in",
            "disparo_frio_automatico": False,
            "grupo_configurado": grupo,
            "ultimo_lote": ({"id": ultimo["id"],
                             "status": ultimo["status"],
                             "itens": len(ultimo.get("itens") or [])}
                            if ultimo else None)}
