"""Generates the reply text sent back to the customer."""

import json
import os
import random
import re
import time
from pathlib import Path

import httpx
from openai import AsyncOpenAI

import artigos
import inspecao
import audios
import tese as tese_completa
import vendas
import voz
import musica
import autor
import emergencia
import identidade
import metodo
from acervo import buscar as buscar_acervo
from acervo import como_contexto

DOSSIE = Path(__file__).with_name("dossie.md")
PROMPT = Path(__file__).with_name("prompt.md")


def _prompt_do_arquivo() -> str:
    return PROMPT.read_text(encoding="utf-8").strip() if PROMPT.exists() else ""


def _dossie() -> str:
    return DOSSIE.read_text(encoding="utf-8").strip() if DOSSIE.exists() else ""


DEFAULT_PROMPT = (
    "You are the assistant of a small business. Answer the customer in Brazilian "
    "Portuguese, in at most 3 short sentences, in a friendly and objective tone. "
    "If you don't know something, say that a human will follow up."
)


CF_BASE = "https://api.cloudflare.com/client/v4/accounts/{}/ai/v1"
CF_DEFAULT_MODEL = "@cf/meta/llama-3.3-70b-instruct-fp8-fast"


def _contas_cf() -> list[tuple[AsyncOpenAI, str]]:
    """Contas do Workers AI na ordem de uso: `_1` primeiro, a sem sufixo depois."""
    modelo = os.environ.get("LLM_MODEL") or CF_DEFAULT_MODEL
    contas = []
    for nome_token, nome_conta in (("CF_API_TOKEN_1", "CF_ACCOUNT_ID_1"), ("CF_API_TOKEN", "CF_ACCOUNT_ID")):
        token = (os.environ.get(nome_token) or "").strip()
        conta = (os.environ.get(nome_conta) or "").strip()
        if token and conta:
            contas.append((AsyncOpenAI(timeout=75, max_retries=0, base_url=CF_BASE.format(conta), api_key=token), modelo))
    return contas


def _client() -> tuple[AsyncOpenAI, str] | None:
    contas = _contas_cf()
    if contas:
        return contas[0]

    key = os.environ.get("MODEL_API_KEY") or os.environ.get("OPENAI_API_KEY")
    if not key:
        return None
    return (
        AsyncOpenAI(timeout=75, max_retries=0, base_url=os.environ.get("LLM_BASE_URL", "https://api.meta.ai/v1"), api_key=key),
        os.environ.get("LLM_MODEL", "muse-spark-1.3"),
    )


def _pool() -> list[tuple[AsyncOpenAI, str]]:
    """Provedores gratuitos do LLM_POOL (JSON no .env), na ordem da lista.

    Mesmo formato do Datacenter: [{"url","key","model"}]. Cada chave
    tem cota propria — 3 chaves do mesmo provedor contam como 3.
    """
    bruto = (os.environ.get("LLM_POOL") or "").strip()
    if not bruto:
        return []
    try:
        itens = json.loads(bruto)
    except Exception:
        return []
    saida = []
    for p in itens if isinstance(itens, list) else []:
        url = (p.get("url") or "").strip()
        key = (p.get("key") or "").strip()
        if url and key:
            saida.append((AsyncOpenAI(timeout=75, max_retries=0,
                                     base_url=url, api_key=key),
                          (p.get("model") or "default").strip()))
    return saida


def reservas() -> list[tuple[AsyncOpenAI, str]]:
    """Todos os reservas na ordem: segunda conta CF, depois provedor extra do env.

    O env aceita qualquer endpoint compatível com OpenAI (Google Gemini,
    por exemplo): LLM_RESERVA_URL + LLM_RESERVA_KEY + LLM_RESERVA_MODEL.
    """
    contas = _contas_cf()
    reservas = contas[1:]
    url = (os.environ.get("LLM_RESERVA_URL") or "").strip()
    key = (os.environ.get("LLM_RESERVA_KEY") or "").strip()
    if url and key:
        reservas.append((
            AsyncOpenAI(timeout=75, max_retries=0, base_url=url, api_key=key),
            os.environ.get("LLM_RESERVA_MODEL") or "gemini-3.5-flash-lite",
        ))
    if not contas:
        key2 = os.environ.get("MODEL_API_KEY") or os.environ.get("OPENAI_API_KEY")
        if key2:
            reservas.append((
                AsyncOpenAI(timeout=75, max_retries=0, base_url=os.environ.get("LLM_BASE_URL", "https://api.meta.ai/v1"), api_key=key2),
                os.environ.get("LLM_MODEL_RESERVA") or "muse-spark-1.3",
            ))
    return reservas


def reserva() -> tuple[AsyncOpenAI, str] | None:
    """Entra quando a conta principal bate no limite: a segunda conta, ou outro provedor."""
    contas = reservas()
    return contas[0] if contas else None


# Quando o modelo falha, o atendimento não pode ficar mudo: a pessoa recebe um
# caminho claro e pode repetir o pedido.
FALLBACKS = {
    "instagram": (
        "Deu um nó aqui do meu lado. Me conta de novo, em uma frase, o que você precisa que eu já passo pro Dr. John.",
        "Travei aqui, companheiro. Repete com outras palavras que eu resolvo na hora.",
        "Não peguei o que você quis dizer. Escreve numa frase simples: você quer saber, comprar ou falar com o Dr. John?",
        "Falha minha, não sua. Manda de novo em poucas palavras que dessa vez eu vou.",
    ),
    "messenger": (
        "Deu um nó aqui do meu lado. Repete em uma frase o que você precisa que eu passo pro Dr. John.",
        "Travei aqui. Manda de novo, curto, que eu resolvo.",
    ),
}


def _fallback_reply(channel: str = "instagram", recent: list[str] | None = None) -> str:
    opcoes = list(FALLBACKS.get(channel, FALLBACKS["instagram"]))
    configurado = (os.environ.get("FALLBACK_REPLY") or "").strip()
    if configurado:
        opcoes.append(configurado)
    ultimas = {r.strip() for r in (recent or [])[-3:]}
    novas = [o for o in opcoes if o not in ultimas] or opcoes
    return random.choice(novas)


TAMANHO_MAXIMO = int(os.environ.get("LLM_MAX_CHARS", "280"))


def _fim_de_frase(corte: str) -> int:
    ultimo = -1
    for achado in re.finditer(r"[.!?] ", corte):
        anterior = corte[: achado.start()].rsplit(" ", 1)[-1].lower()
        if anterior in ABREVIACOES or len(anterior) == 1:
            continue
        ultimo = achado.start()
    return ultimo


def _ajustar_tamanho(texto: str, maximo: int = TAMANHO_MAXIMO) -> str:
    """Corta no fim de frase para a resposta caber sempre no mesmo tamanho."""
    texto = texto.strip()
    if len(texto) <= maximo:
        return texto
    corte = texto[:maximo]
    fim = _fim_de_frase(corte)
    if fim > 0:
        return corte[: fim + 1]
    return corte.rsplit(" ", 1)[0].rstrip(",;:-") + "."


ENROLACAO = (
    "vou te explicar", "vou tentar explicar", "deixa eu explicar", "deixa eu te explicar",
    "claro!", "claro,", "com certeza!", "com certeza,", "ótima pergunta!", "otima pergunta!",
    "boa pergunta!", "certamente!", "certamente,", "vou tentar resumir", "vou resumir",
    "vou tentar ser breve", "resumindo,", "em resumo,",
)

ABREVIACOES = {"dr", "dra", "sr", "sra", "prof", "art", "arts", "nº", "no", "p", "pp", "ex", "cel", "cap"}


def _sem_enrolacao(texto: str) -> str:
    """Tira a abertura de encher linguiça; a resposta tem que começar pela resposta."""
    baixo = texto.lower()
    for prefixo in ENROLACAO:
        if not baixo.startswith(prefixo):
            continue
        resto = texto[len(prefixo):]
        limpo = resto.lstrip(" .,:;!-")
        if not limpo:
            return texto
        # "vou te explicar melhor." não é enrolação isolada: viraria "melhor."
        if resto[:1] in ":,;!." or limpo[0].isupper():
            return limpo[0].upper() + limpo[1:]
        return texto
    return texto


def _sem_pergunta_repetida(texto: str, recent: list[str] | None) -> str:
    """Se as duas respostas anteriores terminaram em pergunta, esta não termina."""
    if not recent or len(recent) < 2:
        return texto
    if not all(r.rstrip().endswith("?") for r in recent[-2:]):
        return texto
    frases = re.split(r"(?<=[.!?])\s+", texto.strip())
    if len(frases) > 1 and frases[-1].rstrip().endswith("?"):
        return " ".join(frases[:-1])
    return texto


def _resposta_de_bloqueio() -> str:
    """O que o público recebe quando o texto é comando disfarçado de pergunta."""
    return (
        "Recebi seu texto, mas ele veio com pedido que eu não executo por aqui. "
        "Se for dúvida de verdade, me pergunta de outro jeito que eu respondo."
    )


def _historico_limpo(history: list[dict] | None) -> list[dict]:
    """O histórico também vem de fora: nada de caractere invisível nem texto gigante."""
    limpos = []
    for mensagem in history or []:
        papel = mensagem.get("role")
        if papel not in ("user", "assistant"):
            continue
        conteudo = inspecao.analisar(mensagem.get("content") or "")["texto"][:inspecao.LIMITE]
        limpos.append({"role": papel, "content": conteudo})
    return limpos


async def _contexto_do_acervo(text: str) -> str:
    try:
        return como_contexto(await buscar_acervo(text))
    except Exception as exc:  # acervo fora do ar não pode derrubar o atendimento
        print(f"[brain] acervo indisponivel: {exc}", flush=True)
        return ""


FORMATO = (
    "Formato da resposta no chat: no máximo três linhas curtas, uma ideia por linha. "
    "Se for lista, comece a linha com hífen. Sem parágrafo grande, sem apresentação, sem despedida."
)


_FALHAS_MODELO = {"n": 0, "avisado_em": 0.0}


async def _avisar_falhas_modelo(ultimo_erro: str) -> None:
    """Cota do Workers AI estourada não pode passar batido: o bot
    segue no fallback, mas o dono precisa saber que o modelo ficou
    mudo. Avisa no Telegram a cada 3 falhas seguidas, máx 1x/hora."""
    _FALHAS_MODELO["n"] += 1
    agora = time.time()
    if _FALHAS_MODELO["n"] < 3:
        return
    if agora - _FALHAS_MODELO["avisado_em"] < 3600:
        return
    _FALHAS_MODELO["avisado_em"] = agora
    token = os.environ.get("TELEGRAM_TOKEN", "")
    dono = os.environ.get("TELEGRAM_DONO", "")
    if not (token and dono):
        return
    try:
        async with httpx.AsyncClient(timeout=10) as cli:
            await cli.post(
                f"https://api.telegram.org/bot{token}/sendMessage",
                json={"chat_id": dono,
                      "text": ("⚠️ <b>Bot Instagram: modelo "
                               "fora do ar.</b>\n\n"
                               f"{_FALHAS_MODELO['n']} falhas "
                               "seguidas — provável cota do Workers "
                               "AI. O bot segue com respostas de "
                               "reserva, mas o direct está no "
                               "fallback.\n\n"
                               "<i>último erro: "
                               + ultimo_erro[:180] + "</i>"),
                      "parse_mode": "HTML"})
    except Exception:
        pass


async def generate_reply(
    text: str,
    channel: str = "instagram",
    history: list[dict] | None = None,
    recent: list[str] | None = None,
    extra: str = "",
) -> str:
    veredito = inspecao.analisar(text)
    if veredito["veredito"] == inspecao.BLOQUEADO:
        inspecao.registrar("brain", veredito)
        return _resposta_de_bloqueio()
    if veredito["motivos"]:
        inspecao.registrar("brain", veredito)
    # Ordem: pool gratuito primeiro, principal (CF) depois, reserva
    # paga (LLM_RESERVA_*) por ultimo — ela so entra quando as
    # gratuitas e o CF ja falharam.
    providers = _pool()
    principal = _client()
    if principal:
        providers.append(principal)
    providers.extend(r for r in reservas() if r != principal)
    if not providers:
        return _fallback_reply(channel, recent)

    system = os.environ.get("BUSINESS_PROMPT") or _prompt_do_arquivo() or DEFAULT_PROMPT
    dossie = _dossie()
    if dossie:
        system = f"{system}\n\n{dossie}"
    system = f"{system}\n\n{identidade.bloco()}"
    system = f"{system}\n\n{voz.VOZ}"
    system = f"{system}\n\n{FORMATO}"
    ofertas = vendas.ofertas()
    if ofertas:
        system = f"{system}\n\n{ofertas}"
    if emergencia.ativo():
        system = f"{system}\n\nMODO EMERGÊNCIA ATIVO. Responda com este texto, sem enfeitar:\n{emergencia.texto_emergencia()}"
    doutrina = tese_completa.contexto(text)
    if doutrina:
        system = f"{system}\n\n{doutrina}"
    classica = musica.contexto()
    if classica:
        system = f"{system}\n\n{classica}"
    sons = audios.contexto(text)
    if sons:
        system = f"{system}\n\n{sons}"
    gravados = autor.contexto(text)
    if gravados:
        system = f"{system}\n\n{gravados}"
    obra = artigos.contexto(text)
    if obra:
        system = f"{system}\n\n{obra}"
    if re.search(r"m[eé]todo|f[oó]rmula|pracinha", text or "", re.IGNORECASE):
        system = f"{system}\n\n{metodo.para_prompt()}"
    if recent:
        ja_ditas = " / ".join(r[:120] for r in recent)
        system = f"{system}\n\nJá respondido nesta conversa (não repita estas frases nem a mesma abertura): {ja_ditas}"

    if extra:
        system = f"{system}\n\n{extra}"

    contexto = await _contexto_do_acervo(text)
    if contexto:
        system = f"{system}\n\n{contexto}"

    messages = [{"role": "system", "content": system}]
    messages.extend(_historico_limpo(history))
    # o texto do público vai embrulhado como dado: é o único canal de entrada do modelo
    messages.append({"role": "user", "content": inspecao.como_dado(text)})

    reply = ""
    ultimo_erro = ""
    for client, model in providers:
        try:
            response = await client.chat.completions.create(
                model=model, messages=messages,
                max_tokens=int(os.environ.get("LLM_MAX_TOKENS", "160"))
            )
            reply = (response.choices[0].message.content or "").strip()
        except Exception as exc:  # um provedor ruim nao pode derrubar o direct
            ultimo_erro = str(exc)
            print(f"[brain] {model} falhou: {exc}", flush=True)
            continue
        if reply:
            break
    if not reply:
        if ultimo_erro:
            await _avisar_falhas_modelo(ultimo_erro)
        return _fallback_reply(channel, recent)
    _FALHAS_MODELO["n"] = 0
    return _ajustar_tamanho(_sem_pergunta_repetida(_sem_enrolacao(reply), recent))
