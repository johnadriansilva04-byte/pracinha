"""Servidor do bot novo: painel na raiz, /healthz e o loop da emissora.

Duas voltas separadas: publicar o que venceu (curta, é o batimento)
e produzir faltando vaga (longa, teto de 30 min no motor). Uma
nunca espera a outra — motor lento não segura o horário.
Erro alto no registro e no log, com espera antes de tentar de novo —
nunca silêncio, nunca loop quente comendo a máquina.

/ e /painel abrem o painel de verdade (novo/painel.py). Antes a
raiz devolvia o JSON de saúde e o dono caía numa tela branca
dizendo "true" (20/12/2026).

/webhook é a rota da Meta (comentários e mensagens): sem ela o robô
não responde comentário nenhum, como aconteceu em 20/12/2026 com a
palavra FORMA do Manoel. Verificação GET e POST assinado aqui;
atendimento em segundo plano pra Meta não reenviar o evento.
Varredura de comentários a cada 5 min é o plano B: se a Meta não
entregar o webhook, o funil atende mesmo assim, sem manual, e o
/healthz mostra a última varredura (prova, não promessa).
"""
import json
import os
import threading
import time
import traceback
import urllib.parse
from datetime import datetime
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer

from . import (achadinhos, agenda, aviso, curtidas, desempenho, dono,
               emergencia, funil_youtube, grade, limpeza, loja, longo, painel,
               parcerias, pinterest, presenca, redes, sentinela,
               telegram_venda, tiktok, vigia_trial, webhook, youtube)
from .cerebro import Cerebro
from .config import RAIZ, Config
from .extensao import Extensao
from .publicador import Publicador

ESTADO = {"ok": True, "ultima_volta": "", "ultimo_erro": "", "fila": 0,
          "produzindo": False}

# Anti-loop/anti-flood do grupo de WhatsApp: dedupe por id de mensagem
# e 1 resposta a cada 15s por remetente, em memoria (o processo vive).
_GRUPO_VISTOS = {}
_GRUPO_RATE = {}
_DONO_ATIVO = dono._MAPA
_HISTORICO = {}
_HIST_TRAVA = threading.Lock()
_HIST_MAX = 12
_HIST_POR_CHAT = 40
_GRUPO_TRAVA = threading.Lock()
_GRUPO_LIMITE_S = 15
_DONO_JANELA_S = dono._JANELA_S


def _grupo_permitido(dados):
    msg_id = str(dados.get("msg_id") or "")
    sender = str(dados.get("sender") or "anon")
    agora = time.time()
    with _GRUPO_TRAVA:
        for mapa in (_GRUPO_VISTOS, _GRUPO_RATE, _DONO_ATIVO):
            for k in [k for k, v in mapa.items() if agora - v > 3600]:
                del mapa[k]
        if msg_id and msg_id in _GRUPO_VISTOS:
            return False
        if msg_id:
            _GRUPO_VISTOS[msg_id] = agora
        if agora - _GRUPO_RATE.get(sender, 0) < _GRUPO_LIMITE_S:
            return False
        _GRUPO_RATE[sender] = agora
    return True


def _dono_ativo(chat):
    """True quando o dono falou por ultimo naquele chat: o bot
    faz triagem, mas nao responde junto com ele."""
    return dono.ativo(chat)


_PEND = {}
_PEND_TRAVA = threading.Lock()
_DEBOUNCE_S = 5.0
_DEBOUNCE_MAX_S = 20.0


def _atend_permitido(dados):
    """Dedupe por id de mensagem, sem o rate de 15s do grupo:
    o debounce já junta a rajada numa resposta só."""
    msg_id = str(dados.get("msg_id") or "")
    if not msg_id:
        return True
    agora = time.time()
    with _GRUPO_TRAVA:
        for k in [k for k, v in _GRUPO_VISTOS.items()
                  if agora - v > 3600]:
            del _GRUPO_VISTOS[k]
        if msg_id in _GRUPO_VISTOS:
            return False
        _GRUPO_VISTOS[msg_id] = agora
    return True


def _debounce_iniciar(sender, tipo, texto, msg_raw=None):
    """Registra a mensagem no lote do remetente. Devolve o lote
    quando esta chamada é a dona (a que responde), None quando
    outra requisição já espera — essa volta ignorado e o n8n
    não manda nada."""
    if not sender:
        return {"msgs": [{"tipo": tipo, "texto": texto,
                         "msg_raw": msg_raw}]}
    with _PEND_TRAVA:
        p = _PEND.get(sender)
        if p is not None:
            p["msgs"].append({"tipo": tipo, "texto": texto,
                          "msg_raw": msg_raw})
            p["ultima"] = time.time()
            return None
        for k in [k for k, v in _PEND.items()
                  if time.time() - v["ultima"] > 300]:
            _PEND.pop(k, None)
        _PEND[sender] = {"msgs": [{"tipo": tipo, "texto": texto,
                              "msg_raw": msg_raw}],
                         "ultima": time.time()}
        return _PEND[sender]


def _debounce_coletar(sender):
    """Espera o silêncio (~3,5s sem mensagem nova, teto 15s) e
    devolve todas as mensagens acumuladas do lote."""
    with _PEND_TRAVA:
        p = _PEND.get(sender)
    inicio = time.time()
    while p is not None:
        with _PEND_TRAVA:
            parada = time.time() - p["ultima"] >= _DEBOUNCE_S
        if parada or time.time() - inicio >= _DEBOUNCE_MAX_S:
            break
        time.sleep(0.4)
    with _PEND_TRAVA:
        msgs = list(p["msgs"]) if p else []
        if p is not None and _PEND.get(sender) is p:
            _PEND.pop(sender, None)
    return msgs


_EVO_URL = os.environ.get("EVO_API_URL",
                          "https://api.pracinha.online").rstrip("/")
_EVO_KEY = os.environ.get("EVO_API_KEY", "").strip()
_EVO_INSTANCIA = os.environ.get("EVO_INSTANCE", "Variant").strip()
_MIDIA_TIPOS = {"audio", "imagem", "video", "documento"}
_PIX_CHAVE = os.environ.get("PIX_CHAVE", "").strip()


def _cf_conta_token():
    for tn, cn in (("CF_API_TOKEN_1", "CF_ACCOUNT_ID_1"),
                   ("CF_API_TOKEN", "CF_ACCOUNT_ID")):
        token = os.environ.get(tn, "").strip()
        conta = os.environ.get(cn, "").strip()
        if token and conta:
            return conta, token
    return None, None


def _midia_bytes(msg_raw):
    """Puxa a midia da mensagem em base64 na Evolution. Devolve
    bytes crus ou None."""
    if not (_EVO_KEY and msg_raw):
        return None
    try:
        import base64
        import httpx
        r = httpx.post(
            f"{_EVO_URL}/chat/getBase64FromMediaMessage/{_EVO_INSTANCIA}",
            headers={"apikey": _EVO_KEY,
                     "Content-Type": "application/json"},
            json={"message": msg_raw}, timeout=40)
        b64 = str((r.json() or {}).get("base64") or "")
        return base64.b64decode(b64) if b64 else None
    except Exception as exc:
        print(f"[atendimento] midia download falhou: {exc}", flush=True)
        return None


def _ffmpeg_entrada(entrada, args):
    """Roda ffmpeg com stdin/stdout; devolve bytes ou None."""
    try:
        import subprocess
        r = subprocess.run(
            ["ffmpeg", "-hide_banner", "-loglevel", "error",
             *args, "pipe:1"],
            input=entrada, capture_output=True, timeout=60)
        return r.stdout if r.returncode == 0 and r.stdout else None
    except Exception as exc:
        print(f"[atendimento] ffmpeg falhou: {exc}", flush=True)
        return None


def _transcrever_midia(msg_raw, tipo):
    """Baixa a midia e transcreve/descreve na Cloudflare.
    Devolve o texto ou "" quando nao da."""
    conta, token = _cf_conta_token()
    if not conta:
        return ""
    dados = _midia_bytes(msg_raw)
    if not dados:
        return ""
    import base64
    try:
        import httpx
        if tipo == "audio":
            wav = _ffmpeg_entrada(
                dados, ["-t", "30", "-i", "pipe:0", "-ac", "1",
                        "-ar", "16000", "-f", "wav"])
            if not wav:
                return ""
            b64 = base64.b64encode(wav).decode()
            r = httpx.post(
                "https://api.cloudflare.com/client/v4/accounts/"
                f"{conta}/ai/run/@cf/openai/whisper-large-v3-turbo",
                headers={"Authorization": f"Bearer {token}"},
                json={"audio": b64, "language": "pt"}, timeout=90)
            j = r.json() or {}
            res = j.get("result") or {}
            return str(res.get("text") or "").strip()
        if tipo == "imagem":
            b64 = base64.b64encode(dados).decode()
        elif tipo == "video":
            png = _ffmpeg_entrada(
                dados, ["-i", "pipe:0", "-frames:v", "1", "-vf",
                        "scale=640:-1", "-f", "image2pipe",
                        "-vcodec", "png"])
            if not png:
                return ""
            b64 = base64.b64encode(png).decode()
        else:
            return ""
        r = httpx.post(
            "https://api.cloudflare.com/client/v4/accounts/"
            f"{conta}/ai/run/@cf/meta/llama-3.2-11b-vision-instruct",
            headers={"Authorization": f"Bearer {token}"},
            json={"image": b64,
                  "prompt": ("Descreva objetivamente o que aparece "
                             "nesta imagem em peak 12 palavras, em "
                             "português. Se houver texto legível, "
                             "transcreva-o."),
                  "max_tokens": 120}, timeout=90)
        j = r.json() or {}
        res = j.get("result") or {}
        return str(res.get("response") or res.get("text")
                   or "").strip()
    except Exception as exc:
        print(f"[atendimento] midia transcricao falhou: {exc}",
              flush=True)
        return ""


_PRODUZINDO_N = [0]
_PRODUZINDO_TRAVA = threading.Lock()


class _produzindo:
    """Marca producao viva pro vigia nao trocar o bot no meio.

    Vale pra TODOS os lacos que produzem (curto, longo, achadinhos):
    antes so o curto marcava e deploy durante o longo matava a
    espera do motor (26/12). Contador: laco que termina nao apaga
    a marca do outro que segue produzindo.
    """

    def __enter__(self):
        with _PRODUZINDO_TRAVA:
            _PRODUZINDO_N[0] += 1
            ESTADO["produzindo"] = True
        return self

    def __exit__(self, *exc):
        with _PRODUZINDO_TRAVA:
            _PRODUZINDO_N[0] = max(_PRODUZINDO_N[0] - 1, 0)
            ESTADO["produzindo"] = _PRODUZINDO_N[0] > 0
        return False
_SVG = None
_FILA_PAINEL = {"quando": 0.0, "fila": []}


def _svg_personagem():
    """Personagem oficial da marca, lido uma vez; sem ele, sem foto."""
    global _SVG
    if _SVG is None:
        try:
            _SVG = (RAIZ / "marca" / "pracinha.svg").read_text(
                encoding="utf-8")
        except OSError as exc:
            print(f"[painel] ERRO_ALTO sem marca oficial: {exc}",
                  flush=True)
            _SVG = ""
    return _SVG


_DESAFOGAR_ULTIMO = [0.0]


def _desafogar_cofre(motivo):
    """Vídeo velho fora do balde público, no máximo 1x/hora.

    30/12/2026: balde com 1,86 GB estourou a cota free do Supabase,
    veio 402 em tudo e a grade parou (fila/longo/token ilegíveis).
    No 402 tenta na hora; na rotina, mantém o balde pequeno pra cota
    nunca mais estourar. Falha aqui não derruba o laço: só registra.
    """
    agora = time.time()
    if agora - _DESAFOGAR_ULTIMO[0] < 3600:
        return
    _DESAFOGAR_ULTIMO[0] = agora
    try:
        resumo = limpeza.desafogar()
    except Exception as exc:
        ESTADO["cofre_desafogar"] = {"erro": str(exc)[:200],
                                     "motivo": motivo}
        print(f"[novo] desafogar cofre falhou ({motivo}): {exc}",
              flush=True)
        return
    ESTADO["cofre_desafogar"] = dict(resumo, motivo=motivo)
    if resumo.get("apagados"):
        print(f"[novo] cofre desafogado ({motivo}): "
              f"{resumo['apagados']} arquivos, {resumo['mb']} MB",
              flush=True)


def _loop_publicar(cerebro, publicador, espera=30, voltas=None,
                   dormir=time.sleep):
    """Publicar nunca espera produzir.

    Produzir é uma requisição síncrona ao motor com teto de 30 min
    (PRACINHA_TETO_TRABALHO_SEG). Na mesma volta, um motor lento
    segurava a publicação do horário atrás dele: atrasos de 7-12 min
    em 20/12/2026 e ultima_volta parada desde as 14:18 com o
    Comercial das 15h na fila. Publicação tem volta própria, curta;
    ultima_volta é o batimento dela.
    """
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        try:
            publicador.publicar_devidos()
            prontos = cerebro.fila.prontos()
            # O laço já paga a leitura do cofre: o painel reaproveita,
            # em vez de pagar de novo os ~18s de download na cara do dono.
            _FILA_PAINEL.update(quando=time.time(), fila=prontos)
            ESTADO.update(ok=True, ultimo_erro="",
                          ultima_volta=datetime.now(grade.FUSO).isoformat(),
                          fila=len(prontos))
            # Limpeza do cofre é rotina lenta (listar/apagar): não
            # pode segurar a próxima volta perto da vaga. Publicar
            # é independente — desafoga só longe do horário; no
            # 402 o caminho de erro abaixo desafoga na hora.
            proximas = grade.vagas(datetime.now(grade.FUSO))
            longe = (not proximas or
                     (datetime.fromisoformat(proximas[0]["quando"])
                      - datetime.now(grade.FUSO)).total_seconds()
                     > grade.JANELA_PUBLICACAO_MIN * 60)
            if longe:
                _desafogar_cofre("rotina")
        except Exception as exc:
            ESTADO.update(ok=False, ultimo_erro=str(exc)[:300],
                          ultima_volta=datetime.now(grade.FUSO).isoformat())
            print(f"[novo] ERRO_ALTO publicar: {exc}", flush=True)
            if "402" in str(exc):
                _DESAFOGAR_ULTIMO[0] = 0.0
                _desafogar_cofre("402")
            traceback.print_exc()
            # Laço morto é silêncio: o dono só descobria horas depois.
            aviso.avisar_falha("publicar", "ciclo", exc)
        dormir(espera)


def _loop_produzir(cerebro, espera=60, voltas=None, dormir=time.sleep):
    """Produção em volta própria: travar aqui não trava o horário."""
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        try:
            with _produzindo():
                cerebro.acordar(quantidade=1)
            ESTADO["ultima_producao"] = datetime.now(
                grade.FUSO).isoformat()
            espera_atual = espera
        except Exception as exc:
            ESTADO["ultimo_erro"] = str(exc)[:300]
            print(f"[novo] ERRO_ALTO produzir: {exc}", flush=True)
            traceback.print_exc()
            aviso.avisar_falha("produzir", "ciclo", exc)
            espera_atual = min(espera * 4, 900)
        dormir(espera_atual)


def _loop_funil(atendente, espera=300, voltas=None,
                dormir=time.sleep):
    """Comentário -> direct sem depender só do webhook da Meta."""
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        resumo = atendente.varrer()
        ESTADO["funil"] = {
            **resumo,
            "quando": datetime.now(grade.FUSO).isoformat()}
        if resumo.get("erro"):
            print(f"[webhook] ERRO_ALTO varredura: {resumo['erro']}",
                  flush=True)
        dormir(espera)


def _loop_dm(atendente, espera=30, voltas=None, dormir=time.sleep):
    """Direct sem depender do webhook da Meta: a cada 30s lê as
    conversas pela Graph API. O webhook continua sendo o caminho
    rápido; isto é a rede de segurança pra quando a Meta não entrega
    o evento (25/12/2026: reply do dono ficou mudo)."""
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        try:
            eventos, ids_dm, resumo_dm = atendente.varrer_dms(
                limite_conversas=10)
            ESTADO["funil"]["dm"] = resumo_dm
            if resumo_dm.get("erro"):
                print(f"[webhook] ERRO_ALTO varredura dm: "
                      f"{resumo_dm['erro']}", flush=True)
            if eventos:
                loja.atender_eventos(
                    atendente.cfg,
                    {"object": "instagram",
                     "entry": [{"messaging": eventos}]})
            if ids_dm:
                atendente.gravar_dm_vistos(ids_dm)
        except Exception as exc:
            print(f"[webhook] ERRO_ALTO varredura dm: {exc}",
                  flush=True)
            traceback.print_exc()
        dormir(espera)


def _loop_longo(longo_mgr, cerebro=None, espera=60, voltas=None, dormir=time.sleep):
    """Um vídeo longo por dia no YouTube, no horário nobre."""
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        try:
            faltantes = (cerebro.programados.curtos_hoje_faltantes()
                         if cerebro is not None
                         else list(grade.VAGAS_HORAS))
            if cerebro is not None and cerebro.programados.tem_urgente():
                cerebro.programados.pausar_motor()
                estado={"disparou":"","motivo":"urgente na frente"}
            elif (cerebro is not None and faltantes
                    and any(i.get("status") == "producao"
                            for i in longo_mgr.listar())):
                # Longo ja rodando sem os tres curtos prontos:
                # pausa entre cenas e devolve o motor pra grade.
                cerebro.programados.pausar_motor()
                estado={"disparou":"",
                        "motivo":"pausando longo: faltam os curtos "
                                 "de hoje "
                                 + ", ".join(faltantes)}
            else:
                with _produzindo():
                    estado = longo_mgr.tick(
                        tres_curtos_hoje_prontos=not faltantes)
                if faltantes and not estado.get("disparou"):
                    estado["curtos_hoje_faltantes"] = faltantes
            ESTADO["longo"] = {
                **estado,
                "resumo": longo_mgr.resumo(),
                "quando": datetime.now(grade.FUSO).isoformat()}
        except Exception as exc:
            # Healthz tem que mostrar o erro real, não o estado velho
            # nem "sem roteiro" falso: total -1 = não consegui ler.
            ESTADO["longo"] = {
                "disparou": "", "motivo": str(exc)[:200],
                "resumo": {"total": -1, "por_status": {},
                           "pausado": True, "proximo": ""},
                "quando": datetime.now(grade.FUSO).isoformat()}
            print(f"[longo] ERRO_ALTO: {exc}", flush=True)
            traceback.print_exc()
        dormir(espera)


def _loop_funil_youtube(funil, espera=300, voltas=None,
                        dormir=time.sleep):
    """Comentário do YouTube -> resposta pública com gatilho."""
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        resumo = funil.varrer()
        ESTADO["ytfunil"] = resumo
        if resumo.get("erro"):
            print(f"[ytfunil] ERRO_ALTO varredura: {resumo['erro']}",
                  flush=True)
        dormir(espera)


def _loop_desempenho(cfg, espera=None, voltas=None, dormir=time.sleep):
    """Alcance dos posts vira memória do cérebro, de 6 em 6 horas.

    Sem este laço o `aprendizado` existia mas ninguém alimentava: o
    cérebro só tinha opinião, nunca alcance medido.
    """
    espera = desempenho.ESPERA if espera is None else espera
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        try:
            ESTADO["desempenho"] = {
                **desempenho.aprender(cfg),
                "quando": datetime.now(grade.FUSO).isoformat()}
        except Exception as exc:
            print(f"[desempenho] ERRO_ALTO: {exc}", flush=True)
        dormir(espera)


def _loop_vigia_trial(cfg, fila, registro, espera=None, voltas=None,
                      dormir=time.sleep):
    """Trial: soma views IG+FB, limiar 1.000, graduação registrada.

    Consulta espaçada (o vigia limita a 30 min por episódio); erro
    fica no estado, sem pingar o dono nem republicar nada.
    """
    espera = vigia_trial.ESPERA if espera is None else espera
    vigia = vigia_trial.VigiaTrial(cfg, fila, registro)
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        try:
            ESTADO["trial"] = {
                **vigia.tick(), **vigia.resumo(),
                "quando": datetime.now(grade.FUSO).isoformat()}
        except Exception as exc:
            ESTADO["trial"] = {"erro": str(exc)[:200]}
            print(f"[trial] ERRO_ALTO: {exc}", flush=True)
        dormir(espera)


def _loop_curti(cfg, espera=None, voltas=None, dormir=time.sleep):
    """Curtidas de bom grado no nicho, uma rodada por hora.

    O disjuntor de quota mora em curtidas.rodada: like nunca compete
    com upload — estourou a cota, o dia de like morre quieto.
    """
    espera = curtidas.INTERVALO_S if espera is None else espera
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        try:
            ESTADO["curtidas"] = curtidas.rodada()
        except Exception as exc:
            ESTADO["curtidas"] = {"erro": str(exc)[:200]}
            print(f"[curtidas] ERRO_ALTO: {exc}", flush=True)
        dormir(espera)


def _loop_achadinhos(cfg, publicador, registro, espera=60, voltas=None,
                     dormir=time.sleep):
    """Comerciais de produto: fila do Muse + slots do dia, um por vez."""
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        try:
            with _produzindo():
                estado = achadinhos.tick(cfg, publicador, registro)
            ESTADO["achadinhos"] = {
                **estado,
                "pendentes": achadinhos.pendentes(),
                "quando": datetime.now(grade.FUSO).isoformat()}
        except Exception as exc:
            print(f"[achadinhos] ERRO_ALTO: {exc}", flush=True)
            traceback.print_exc()
        dormir(espera)


def _loop_sentinela(cfg, fila, registro, espera=300, voltas=None,
                    dormir=time.sleep):
    """Presença semanal + sentinela de emergência, uma volta por vez."""
    feitas = 0
    while voltas is None or feitas < voltas:
        feitas += 1
        try:
            presenca_tick = presenca.tick()
            emergencia_tick = emergencia.tick(cfg, fila, registro)
            ESTADO["sentinela"] = {
                "presenca": presenca_tick,
                "emergencia": emergencia_tick,
                "estado": presenca.estado(),
                "quando": datetime.now(grade.FUSO)
                .isoformat(timespec="seconds")}
        except Exception as exc:
            print(f"[sentinela] ERRO_ALTO: {exc}", flush=True)
            traceback.print_exc()
        dormir(espera)


_TELEGRAM_VISTOS = set()
_TELEGRAM_VISTOS_MAX = 400


def _atender_telegram(dados: dict) -> None:
    """Update do Telegram: botão da presença ou texto de detalhe.

    O Telegram repete update quando a resposta demora — o mesmo
    update_id nunca é atendido duas vezes (Lei 1).
    """
    update_id = str(dados.get("update_id") or "")
    if update_id:
        if update_id in _TELEGRAM_VISTOS:
            return
        _TELEGRAM_VISTOS.add(update_id)
        if len(_TELEGRAM_VISTOS) > _TELEGRAM_VISTOS_MAX:
            _TELEGRAM_VISTOS.clear()
            _TELEGRAM_VISTOS.add(update_id)
    try:
        if dados.get("callback_query"):
            cb = dados["callback_query"]
            acao = str(cb.get("data") or "")
            if acao.startswith("sec:"):
                _responder_sec(cb)
            elif acao.startswith("pres:"):
                presenca.responder(cb)
            elif acao.startswith("venda:"):
                reservados = {presenca.chat_presenca(),
                              presenca.chat_dono()} - {""}
                telegram_venda.atender_callback(cb, reservados,
                                                presenca._api)
            elif acao == "vm_ok":
                _vm_ok(cb)
            # Callback estranho não recebe detalhe de presença/sentinela.
            return
        mensagem = dados.get("message") or {}
        if mensagem:
            chat = str((mensagem.get("chat") or {}).get("id") or "")
            reservados = {presenca.chat_presenca(),
                          presenca.chat_dono()} - {""}
            if chat in reservados:
                presenca.mensagem_texto(mensagem)
            else:
                # Estranho no privado: /start ou oi abre o menu de venda.
                telegram_venda.atender(mensagem, reservados,
                                       presenca._api)
    except Exception as exc:
        print(f"[telegram] ERRO_ALTO: {exc}", flush=True)


_ISCA_VISTOS = {}
_ISCA_HTML = ("<!doctype html><html><head><meta charset='utf-8'>"
              "<title>Pracinha</title></head><body>"
              "<p>Conteúdo indisponível no momento.</p></body></html>")


def _alerta_isca(isca: str, ip: str, query: str) -> None:
    """Web bug das credenciais falsas: IP + fingerprint pro Telegram."""
    marca = f"{isca}|{ip}"
    agora = time.time()
    if agora - _ISCA_VISTOS.get(marca, 0) < 1800:
        return
    _ISCA_VISTOS[marca] = agora
    if len(_ISCA_VISTOS) > 500:
        _ISCA_VISTOS.clear()
    texto = ("🚨 <b>ISCA MORDIDA</b>\n\n"
             f"🎣 <b>Armadilha:</b> {isca[:80]}\n"
             f"🌐 <b>IP:</b> <code>{ip}</code>\n"
             f"🕐 <b>Quando:</b> {datetime.now().isoformat(timespec='seconds')}")
    try:
        presenca._api("sendMessage", {
            "chat_id": presenca.chat_dono(), "text": texto,
            "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": sentinela.teclado()}})
    except Exception as exc:
        print(f"[sentinela] ERRO_ALTO alerta isca: {exc}", flush=True)


_GEO_CACHE = {}
_BEAT_VISTOS = {}

_PRIVADOS = ("127.", "10.", "192.168.", "169.254.", "::1")


def _geo_ip(ip: str) -> dict:
    """Cidade/ISP do IP via ip-api (grátis), com cache e teto."""
    if not ip or ip.startswith(_PRIVADOS):
        return {}
    if ip in _GEO_CACHE:
        return _GEO_CACHE[ip]
    dados = {}
    try:
        import httpx
        r = httpx.get(
            f"http://ip-api.com/json/{ip}",
            params={"fields": "status,country,city,regionName,isp,org"},
            timeout=4)
        j = r.json() if r.status_code == 200 else {}
        if j.get("status") == "success":
            dados = {k: j.get(k) for k in
                     ("country", "city", "regionName", "isp", "org")}
    except Exception:
        pass
    if len(_GEO_CACHE) >= 300:
        _GEO_CACHE.clear()
    _GEO_CACHE[ip] = dados
    return dados


def _navegador(ua: str) -> str:
    """Nome+versão do navegador a partir do User-Agent."""
    ua = ua or ""
    for nome, marca in (("Edge", "Edg/"), ("Opera", "OPR/"),
                        ("Chrome", "Chrome/"), ("Firefox", "Firefox/"),
                        ("Safari", "Version/")):
        if marca in ua:
            i = ua.find(marca)
            vers = ua[i + len(marca):].split(" ")[0].split("/")[0]
            return f"{nome} {vers}"
    return (ua[:40] or "desconhecido")


def _cookie(bruto, nome: str) -> str:
    for pedaco in (bruto or "").split(";"):
        chave, _, valor = pedaco.strip().partition("=")
        if chave == nome:
            return valor
    return ""


def _https(handler) -> bool:
    proto = (handler.headers.get("X-Forwarded-Proto") or "").lower()
    return proto == "https" or handler.headers.get("CF-Connecting-IP") is not None


INTERVALO_BEAT = 60
_BEAT_ULTIMO: dict = {}


def _beat_liberado(ip: str, tipo: str) -> bool:
    """Um evento por IP e por tipo a cada minuto.

    Cada evento custa leitura e gravação no cofre; sem teto, uma página
    de isca aberta (ou um bot em laço) vira máquina de escrever no
    Supabase e derruba a cota que o painel usa.
    """
    agora = time.time()
    chave = f"{ip}|{tipo}"
    if agora - _BEAT_ULTIMO.get(chave, 0) < INTERVALO_BEAT:
        return False
    _BEAT_ULTIMO[chave] = agora
    while len(_BEAT_ULTIMO) > 2000:
        _BEAT_ULTIMO.pop(next(iter(_BEAT_ULTIMO)))
    return True


def _registrar_beat(dados: dict, ip: str, pais_cf: str, ua: str) -> None:
    """Visita na isca disfarçada: grava fingerprint e alerta se valer."""
    tipo = "login" if dados.get("tipo") == "login" else "visita"
    if not _beat_liberado(ip, tipo):
        return
    webrtc = [str(x) for x in (dados.get("webrtc") or [])[:6] if x]
    vazou = bool(webrtc) and not ip.startswith(_PRIVADOS) and \
        any(w != ip and not w.startswith(_PRIVADOS) for w in webrtc)
    repetido = False
    try:
        for e in sentinela.eventos(50):
            if e.get("ip") == ip and \
                    time.time() - float(e.get("quando") or 0) < 1800:
                repetido = True
                break
    except Exception:
        pass
    geo = _geo_ip(ip)
    evento = {
        "tipo": tipo, "ip": ip, "quando": time.time(),
        "pais": pais_cf or geo.get("country") or "",
        "cidade": geo.get("city") or "",
        "regiao": geo.get("regionName") or "",
        "isp": geo.get("isp") or geo.get("org") or "",
        "navegador": _navegador(ua),
        "webrtc": webrtc, "webrtc_vazou": vazou, "repetido": repetido,
        "tz": str(dados.get("tz") or ""), "tela": str(dados.get("tela") or ""),
        "lang": str(dados.get("lang") or ""),
        "plat": str(dados.get("plat") or "")}
    meus = sentinela.meus_ips()
    evento["dono"] = ip in meus
    evento["cor"] = sentinela.cor_do_evento(evento)
    sentinela.registrar_evento(evento)
    # Visita do próprio dono fica no log mas não dispara Telegram.
    if evento["dono"]:
        return
    # Scanner abre /login o tempo todo: IP novo sozinho não é alarme,
    # é só linha no log. Telegram é pra mordida de verdade.
    if not (tipo == "login" or vazou):
        return
    marca = f"beat|{ip}|{tipo}"
    agora = time.time()
    if agora - _BEAT_VISTOS.get(marca, 0) < 1800:
        return
    _BEAT_VISTOS[marca] = agora
    if len(_BEAT_VISTOS) > 500:
        _BEAT_VISTOS.clear()
        _BEAT_VISTOS[marca] = agora
    onde = " · ".join(x for x in (evento["pais"], evento["cidade"],
                                  evento["isp"]) if x) or "local desconhecido"
    aviso = ("🔴 <b>TENTATIVA DE LOGIN</b>" if tipo == "login"
             else "🟡 <b>VISITA NOVA</b>")
    if vazou:
        aviso += " + <b>VPN VAZOU</b>"
    texto = (f"{aviso}\n\n"
             f"🌐 <code>{ip}</code> — {onde}\n"
             f"🖥️ {evento['navegador']} · {evento['tz']} · {evento['tela']}\n"
             f"🕐 {datetime.now().isoformat(timespec='seconds')}")
    if webrtc:
        texto += f"\n📡 WebRTC: <code>{', '.join(webrtc[:3])}</code>"
    try:
        presenca._api("sendMessage", {
            "chat_id": presenca.chat_dono(), "text": texto,
            "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": sentinela.teclado()}})
    except Exception as exc:
        print(f"[sentinela] ERRO_ALTO alerta beat: {exc}", flush=True)


_CHAVE_FALHAS = {}


def _alerta_chave_errada(ip: str) -> None:
    """Duas senhas erradas no console = alguém testando acesso.
    Avisa no Telegram com o IP de origem."""
    agora = time.time()
    vez = _CHAVE_FALHAS.get(ip) or [0, 0.0]
    if agora - vez[1] > 3600:
        vez = [0, agora]
    vez[0] += 1
    vez[1] = agora
    _CHAVE_FALHAS[ip] = vez
    if len(_CHAVE_FALHAS) > 500:
        _CHAVE_FALHAS.clear()
    if vez[0] != 2:
        return
    try:
        presenca._api("sendMessage", {
            "chat_id": presenca.chat_dono(),
            "text": ("🔐 <b>SENHA ERRADA NO CONSOLE</b>\n\n"
                     f"🌐 <code>{ip}</code> errou 2x em 1h\n"
                     f"🕐 {datetime.now().isoformat(timespec='seconds')}\n\n"
                     "Alguém está testando acesso ao observador."),
            "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": sentinela.teclado()}})
    except Exception as exc:
        print(f"[sentinela] ERRO_ALTO alerta chave: {exc}", flush=True)


# Pulso ao vivo: TODA batida na porta aparece no console na hora,
# mas nunca vai pro cofre — memória volátil, morre com o processo.
# O que se grava é só o essencial (login, isca, máquina, alertas).
from collections import deque

_VIVO = deque(maxlen=400)
_VIVO_LOCK = threading.Lock()
_PULSO_IGNORA = (
    "/auth/console/dados", "/painel/logs", "/painel", "/auth/session",
    "/healthz", "/saude",
    "/edge/agent", "/edge/eventos", "/telegram", "/mp/webhook",
    "/sw.js", "/sw-console.js", "/manifest.json",
    "/manifest-console.json", "/icone-192.png", "/icone-512.png",
    "/favicon.ico")


def _pulso(metodo: str, caminho: str, ip: str, ua: str, pais: str) -> None:
    if caminho in _PULSO_IGNORA:
        return
    with _VIVO_LOCK:
        _VIVO.append({
            "tipo": "pulso", "metodo": metodo, "rota": caminho,
            "ip": ip, "quando": time.time(), "pais": pais or "",
            "navegador": _navegador(ua)})


def _vivo() -> list:
    with _VIVO_LOCK:
        return list(_VIVO)


def _vm_ok(callback: dict) -> dict:
    """Botão Entendi do lembrete da VM Oracle: grava a bandeira no
    cofre (docs/oracle-vm.json) que o vigia lê pra parar de lembrar."""
    import cofre
    dados_cb = callback or {}
    chat = str(((dados_cb.get("message") or {}).get("chat") or {})
               .get("id") or "")
    presenca._api("answerCallbackQuery",
                  {"callback_query_id": dados_cb.get("id") or ""})
    if chat != presenca.chat_dono():
        return {"ok": False, "erro": "chat não autorizado"}
    cofre.gravar("docs", "oracle-vm.json", {
        "reconhecido": True,
        "quando": datetime.now().isoformat(timespec="seconds"),
    })
    presenca._enviar("✅ Anotado! O vigia do Oracle para de lembrar.",
                     com_botoes=False)
    return {"ok": True}


def _responder_sec(callback: dict) -> dict:
    """Botão de resposta a isca: grava o comando pro sentinela agir."""
    dados_cb = callback or {}
    acao = str(dados_cb.get("data") or "")[4:]
    chat = str(((dados_cb.get("message") or {}).get("chat") or {})
               .get("id") or "")
    presenca._api("answerCallbackQuery",
                  {"callback_query_id": dados_cb.get("id") or ""})
    if chat != presenca.chat_dono():
        return {"ok": False, "erro": "chat não autorizado"}
    if acao == "guerra":
        # Destrutivo pede confirmação: primeiro toque arma, segundo executa.
        presenca._enviar(
            "☢️ <b>GUERRA TOTAL</b>\n\n"
            "Vai cortar a rede sem retorno, trancar o PC e desarmar "
            "a inicialização do Windows.\n\n"
            "Tem certeza?", com_botoes=False)
        presenca._api("sendMessage", {
            "chat_id": chat, "parse_mode": "HTML",
            "reply_markup": {"inline_keyboard": [[
                {"text": "☢️ CONFIRMAR GUERRA",
                 "callback_data": "sec:guerra2"},
                {"text": "↩️ Voltar", "callback_data": "sec:ignorar"}]]}})
        return {"ok": True, "acao": "guerra_confirmacao"}
    if acao == "guerra2":
        acao = "guerra"
    resultado = sentinela.pedir(acao)
    if resultado.get("ok"):
        presenca._enviar(
            f"🛡️ Comando <b>{acao}</b> enviado pro PC. "
            "O sentinela executa na próxima passada (até ~10s).",
            com_botoes=False)
    return resultado


def _sem_teclado() -> None:
    """Filho herda o stdin do pai: com TTY, ffmpeg entra em modo
    interativo e fica parado esperando tecla no meio do render."""
    try:
        os.dup2(os.open(os.devnull, os.O_RDONLY), 0)
    except OSError:
        pass


def servir():
    _sem_teclado()
    cfg = Config()
    ESTADO.update(cortes_url=cfg.cortes_url,
                  producao_auto=cfg.producao_auto)
    cerebro = Cerebro(cfg)
    publicador = Publicador(cfg, cerebro.fila, cerebro.registro)
    atendente = webhook.Atendente(cfg, cerebro.fila, cerebro.registro)
    longo_mgr = longo.Longo(cfg, cerebro.registro)
    funil_yt = funil_youtube.FunilYoutube(cfg, cerebro.fila,
                                          cerebro.registro)
    extensao = Extensao(cfg, cerebro, publicador, ESTADO, longo=longo_mgr)
    threading.Thread(target=_loop_publicar, args=(cerebro, publicador),
                     daemon=True).start()
    threading.Thread(target=_loop_produzir, args=(cerebro,),
                     daemon=True).start()
    threading.Thread(target=_loop_funil, args=(atendente,),
                     daemon=True).start()
    threading.Thread(target=_loop_longo, args=(longo_mgr, cerebro),
                     daemon=True).start()
    threading.Thread(target=_loop_funil_youtube, args=(funil_yt,),
                     daemon=True).start()
    threading.Thread(target=_loop_achadinhos,
                     args=(cfg, publicador, cerebro.registro),
                     daemon=True).start()
    threading.Thread(target=_loop_sentinela,
                     args=(cfg, cerebro.fila, cerebro.registro),
                     daemon=True).start()
    threading.Thread(target=_loop_desempenho, args=(cfg,),
                     daemon=True).start()
    threading.Thread(target=_loop_curti, args=(cfg,),
                     daemon=True).start()
    threading.Thread(target=_loop_vigia_trial,
                     args=(cfg, cerebro.fila, cerebro.registro),
                     daemon=True).start()

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):
            pass

        def _ip_cliente(self) -> str:
            """IP real do visitante: atrás do túnel Cloudflare o
            client_address é o container, não a pessoa."""
            cf = (self.headers.get("CF-Connecting-IP") or "").strip()
            if cf:
                return cf
            xf = (self.headers.get("X-Forwarded-For") or "").split(",")
            if xf and xf[0].strip():
                return xf[0].strip()
            return self.client_address[0]

        def _responder(self, status, dados, tipo="application/json",
                       cabecalhos=None):
            if isinstance(dados, (dict, list)):
                dados = json.dumps(dados, ensure_ascii=False).encode()
            elif isinstance(dados, str):
                dados = dados.encode("utf-8")
            self.send_response(status)
            self.send_header("Content-Type", tipo)
            self.send_header("Content-Length", str(len(dados)))
            self.send_header("Cache-Control", "no-store")
            self.send_header("X-Content-Type-Options", "nosniff")
            for nome, valor in (cabecalhos or ()):
                self.send_header(nome, valor)
            self.end_headers()
            if not getattr(self, "_sem_corpo", False):
                self.wfile.write(dados)

        def do_HEAD(self):
            self._sem_corpo = True
            self.do_GET()

        def _chave_muse(self) -> str:
            chave = (self.headers.get("X-Muse-Chave") or "").strip()
            if chave:
                return chave
            autorizacao = (self.headers.get("Authorization") or "").strip()
            if autorizacao.lower().startswith("bearer "):
                return autorizacao[7:].strip()
            # Conector que manda a chave na URL (?chave=/?key=/?token=)
            # tambem passa — a porta e a mesma, so o envelope muda.
            consulta = urllib.parse.parse_qs(
                urllib.parse.urlparse(self.path).query)
            for campo in ("chave", "key", "token", "api_key"):
                if consulta.get(campo):
                    return str(consulta[campo][0]).strip()
            return ""

        def _redirecionar(self, url):
            self.send_response(302)
            self.send_header("Location", url)
            self.send_header("Content-Length", "0")
            self.end_headers()

        def _arquivo(self, caminho, media):
            try:
                dados = open(caminho, "rb").read()
            except OSError:
                self._responder(404, {"ok": False, "erro": "arquivo"})
                return
            self._responder(200, dados, media)

        def do_GET(self):
            caminho, _, query = self.path.partition("?")
            caminho = caminho.rstrip("/") or "/"
            _pulso("GET", caminho, self._ip_cliente(),
                   self.headers.get("User-Agent") or "",
                   self.headers.get("CF-IPCountry") or "")
            # Link de parceiro: conta o clique e desvia para a oferta.
            # Sem isso o painel do parceiro mostra conversão e esconde
            # quantas pessoas tentaram — que é o que diz se o texto é ruim.
            if caminho.startswith("/ir/"):
                slug = caminho[4:].strip("/")
                destino = parcerias.link(slug)
                if destino:
                    parcerias.registrar_clique(slug)
                    self._responder(
                        302, b"", "text/plain; charset=utf-8",
                        [("Location", destino)])
                else:
                    self._responder(404, {"erro": "oferta desconhecida"})
                return
            if caminho == "/muse" or caminho.startswith("/muse/"):
                status, dados = extensao.responder(
                    "GET", caminho, {}, self._chave_muse())
                self._responder(status, dados)
                return
            # Loja: entrega do manual, guia, capa, páginas públicas.
            if caminho == "/kit/obrigado":
                self._responder(
                    200,
                    "<h1>Pagamento recebido</h1><p>Se aprovado, o manual chega no seu direct em instantes.</p>",
                    "text/html; charset=utf-8")
                return
            if caminho == "/metodo/checkout":
                # Checkout próprio do ebook do Método Pracinha (R$ 49,99):
                # o motor gera o link Mercado Pago na hora. Falhou, cai
                # pra Hotmart, que continua como vitrine.
                import pagamento
                link = pagamento.criar_link("site", "ebook")
                self._redirecionar(link or "https://pay.hotmart.com/G109100346H")
                return
            if caminho.startswith("/metodo/") or caminho.startswith("/kit/"):
                token = caminho.rsplit("/", 1)[-1]
                params = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
                status, alvo = loja.entrega_kit(token, params.get("ref", ""))
                if status == 302:
                    self._redirecionar(alvo)
                elif status == 200:
                    self._arquivo(alvo, "application/pdf")
                else:
                    self._responder(status, {"ok": False, "erro": "link invalido ou expirado"})
                return
            if caminho == "/fila/checkout":
                # O motor gera o link: checkout Mercado Pago da fila do
                # Código Pracinha (preço cheio, R$ 97,99) criado na hora
                # pela API com o token da máquina do dono. Sem login de
                # ninguém no meio; falhou, volta pra página da fila.
                import pagamento
                link = pagamento.criar_link_codigo("site", "fila")
                if link:
                    self._redirecionar(link)
                else:
                    self._redirecionar("https://pracinha.online/codigo")
                return
            if caminho.startswith("/codigo/"):
                token = caminho.rsplit("/", 1)[-1]
                params = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
                status, alvo = loja.entrega_codigo(token, params.get("ref", ""))
                if status == 302:
                    self._redirecionar(alvo)
                elif status == 200:
                    self._arquivo(alvo, "application/pdf")
                else:
                    self._responder(status, {"ok": False, "erro": "link invalido ou expirado"})
                return
            if caminho.startswith("/guia/") and caminho.endswith(".pdf"):
                arquivo = loja.guia_pdf(caminho[len("/guia/"):-4])
                if arquivo:
                    self._arquivo(arquivo, "application/pdf")
                else:
                    self._responder(404, {"ok": False, "erro": "sem guia"})
                return
            if caminho == "/capa.png":
                arquivo = loja.capa_png()
                if arquivo:
                    self._arquivo(arquivo, "image/png")
                else:
                    self._responder(404, {"ok": False, "erro": "sem capa"})
                return
            if caminho == "/instalar":
                self._responder(200, loja.instalar_html(), "text/html; charset=utf-8")
                return
            if caminho == "/privacidade":
                self._responder(200, loja.privacidade_html(), "text/html; charset=utf-8")
            if caminho == "/termos":
                self._responder(200, loja.termos_html(), "text/html; charset=utf-8")
                return
            # YouTube OAuth: o dono autoriza uma vez; o callback guarda
            # o refresh token no cofre e o canal entra na grade.
            if caminho == "/youtube/auth":
                if not youtube.configurado():
                    self._responder(503, {"ok": False,
                                          "erro": "YOUTUBE_CLIENT_ID/SECRET ausentes"})
                    return
                self._redirecionar(youtube.url_de_autorizacao())
                return
            if caminho == "/youtube/callback":
                params = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
                html_ok = redes.pagina_ok("YOUTUBE")
                html_erro = redes.pagina_erro("youtube")
                if params.get("error") or not params.get("code"):
                    self._responder(400, html_erro, "text/html; charset=utf-8")
                    return
                if not youtube._state_valido(params.get("state") or ""):
                    self._responder(403, html_erro, "text/html; charset=utf-8")
                    return
                try:
                    ok = youtube.trocar_codigo(params["code"])
                except Exception as exc:
                    print(f"[youtube] ERRO_ALTO callback: {exc}", flush=True)
                    ok = False
                self._responder(200 if ok else 502,
                                html_ok if ok else html_erro,
                                "text/html; charset=utf-8")
                return
            # Pinterest OAuth: mesmo desenho do YouTube.
            if caminho == "/pinterest/auth":
                if not pinterest.configurado():
                    self._responder(503, {"ok": False,
                                          "erro": "PINTEREST_APP_ID/SECRET ausentes"})
                    return
                self._redirecionar(pinterest.url_de_autorizacao())
                return
            if caminho == "/pinterest/callback":
                params = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
                html_ok = redes.pagina_ok("PINTEREST")
                html_erro = redes.pagina_erro("pinterest")
                if params.get("error") or not params.get("code"):
                    self._responder(400, html_erro, "text/html; charset=utf-8")
                    return
                if not pinterest._state_valido(params.get("state") or ""):
                    self._responder(403, html_erro, "text/html; charset=utf-8")
                    return
                try:
                    ok = pinterest.trocar_codigo(params["code"])
                except Exception as exc:
                    print(f"[pinterest] ERRO_ALTO callback: {exc}", flush=True)
                    ok = False
                self._responder(200 if ok else 502,
                                html_ok if ok else html_erro,
                                "text/html; charset=utf-8")
                return
            # Hub de redes: /redes lista os canais, /redes/<canal> é a
            # página do canal (status, números, Entrar e Postar).
            if caminho == "/redes/postagem.json":
                self._responder(200, redes.status_postagem())
                return
            if caminho == "/redes" or caminho.startswith("/redes/"):
                alvo = caminho[len("/redes"):].strip("/") or "hub"
                if alvo.startswith("ver/"):
                    pagina = redes.pagina_ver(alvo[4:])
                elif alvo == "videos":
                    pagina = redes.pagina_videos()
                else:
                    pagina = (redes.pagina_hub() if alvo == "hub"
                              else redes.pagina_canal(alvo))
                if not pagina:
                    self._redirecionar("/redes")
                    return
                self._responder(200, pagina, "text/html; charset=utf-8")
                return
            # Atalho antigo: /tiktok agora é a página do canal no hub.
            if caminho == "/tiktok":
                self._redirecionar("/redes/tiktok")
                return
            # TikTok OAuth: mesmo desenho do YouTube/Pinterest.
            if caminho == "/tiktok/auth":
                if not tiktok.configurado():
                    self._responder(503, {"ok": False,
                                          "erro": "TIKTOK_CLIENT_KEY/SECRET ausentes"})
                    return
                self._redirecionar(tiktok.url_de_autorizacao())
                return
            if caminho == "/tiktok/callback":
                params = {k: v[0] for k, v in urllib.parse.parse_qs(query).items()}
                html_ok = redes.pagina_ok("TIKTOK")
                html_erro = redes.pagina_erro("tiktok")
                if params.get("error") or not params.get("code"):
                    self._responder(400, html_erro, "text/html; charset=utf-8")
                    return
                if not tiktok._state_valido(params.get("state") or ""):
                    self._responder(403, html_erro, "text/html; charset=utf-8")
                    return
                try:
                    ok = tiktok.trocar_codigo(params["code"])
                except Exception as exc:
                    print(f"[tiktok] ERRO_ALTO callback: {exc}", flush=True)
                    ok = False
                self._responder(200 if ok else 502,
                                html_ok if ok else html_erro,
                                "text/html; charset=utf-8")
                return
            # Hub de redes também responde em /instagram etc.: atalhos
            # diretos pras páginas de canal.
            if caminho in ("/instagram", "/youtube", "/pinterest",
                           "/pagina"):
                self._redirecionar(f"/redes/{caminho[1:]}")
                return
            # Agente do PC busca comandos aqui (cara de edge agent).
            if caminho == "/edge/agent":
                chave = (self.headers.get("X-Agent-Key")
                         or "").strip()
                if chave and chave == sentinela._chave():
                    sentinela.aprender_ip(self._ip_cliente())
                self._responder(200, sentinela.comando_pendente(chave))
                return
            # Isca de página disfarçada: paths que scanner de internet
            # procura todo dia. /auth/callback é cara de OAuth — passa
            # batido. Nenhum nome de segurança aparece na URL.
            if caminho in ("/login", "/admin", "/wp-login.php",
                           "/auth/signin"):
                self._responder(200, sentinela.PAGINA_LOGIN,
                                "text/html; charset=utf-8")
                return
            if caminho.startswith("/auth/callback/"):
                _alerta_isca(caminho.rsplit("/", 1)[-1],
                             self._ip_cliente(), query)
                self._responder(200, _ISCA_HTML,
                                "text/html; charset=utf-8")
                return
            # Console do observador: só o dono, com a senha do painel.
            if caminho == "/auth/console":
                q = urllib.parse.parse_qs(query)
                chave = (q.get("chave") or [""])[0]
                if chave:
                    token = sentinela.sessao(chave)
                    if not token:
                        _alerta_chave_errada(self._ip_cliente())
                        self._responder(403, {"ok": False, "erro": "segredo"})
                        return
                    sentinela.aprender_ip(self._ip_cliente())
                    seguro = "; Secure" if _https(self) else ""
                    self._responder(
                        302, "", "text/plain",
                        cabecalhos=[
                            ("Location", "/auth/console"),
                            ("Set-Cookie",
                             f"isca={token}; Path=/; HttpOnly; "
                             f"SameSite=Strict; Max-Age=86400{seguro}"),
                        ])
                    return
                if sentinela.sessao_ok(_cookie(self.headers.get("Cookie"), "isca")):
                    sentinela.aprender_ip(self._ip_cliente())
                    self._responder(200, sentinela.PAGINA_OBSERVADOR,
                                    "text/html; charset=utf-8")
                else:
                    # sem sessão: tela de login de verdade (antes era 403 seco)
                    self._responder(200, sentinela.PAGINA_LOGIN,
                                    "text/html; charset=utf-8")
                return
            if caminho == "/auth/console/dados":
                if sentinela.sessao_ok(_cookie(self.headers.get("Cookie"), "isca")):
                    sentinela.aprender_ip(self._ip_cliente())
                    evs = sentinela.eventos(200)
                    for e in evs:
                        e["cor"] = sentinela.cor_do_evento(e)
                        e["nivel"] = sentinela.nivel(e)
                        e["texto"] = sentinela.descrever(e)
                    vivo = _vivo()
                    for e in vivo:
                        e["cor"] = "pulso"
                        e["nivel"] = "info"
                        e["texto"] = sentinela.descrever(e)
                    self._responder(200, {"ok": True, "eventos": evs,
                                          "vivo": vivo})
                else:
                    _alerta_chave_errada(self._ip_cliente())
                    self._responder(403, {"ok": False, "erro": "segredo"})
                return
            rota = painel.rota(caminho)
            if rota == "manifest":
                self._responder(200, painel.manifest(),
                                "application/manifest+json")
                return
            if rota == "manifest_console":
                self._responder(200, painel.manifest_console(),
                                "application/manifest+json")
                return
            if rota == "sw":
                self._responder(200, painel.SW_JS, "text/javascript")
                return
            if rota == "icone192":
                self._responder(200, painel.icone(192), "image/png")
                return
            if rota == "icone512":
                self._responder(200, painel.icone(512), "image/png")
                return
            if rota == "webhook":
                params = {k: v[0] for k, v in
                          urllib.parse.parse_qs(query).items()}
                challenge = webhook.verificar(params, (os.environ.get("META_VERIFY_TOKEN") or "").strip())
                if challenge is None:
                    self._responder(403, "verify token mismatch",
                                    "text/plain")
                else:
                    self._responder(200, challenge, "text/plain")
                return
            if rota == "painel":
                estado = dict(ESTADO)
                # Fila do painel com cache curto: abrir a página não
                # pode bater no cofre toda vez e derrubar a conexão
                # na máquina do dono (quedas conferidas em 20/12).
                fila = _FILA_PAINEL["fila"]
                if time.time() - _FILA_PAINEL["quando"] > 120:
                    try:
                        fila = cerebro.fila.prontos()
                        _FILA_PAINEL.update(quando=time.time(), fila=fila)
                    except Exception as exc:
                        print(f"[painel] ERRO_ALTO lendo fila: {exc}",
                              flush=True)
                        estado["ultimo_erro"] = str(exc)[:300]
                self._responder(
                    200,
                    painel.pagina(
                        estado, fila,
                        grade.vagas(datetime.now(grade.FUSO))[:7],
                        grade.grade_do_dia(datetime.now(grade.FUSO)),
                        _svg_personagem()),
                    "text/html; charset=utf-8")
                return
            if rota == "logs":
                # Mesmo payload do /auth/console/dados, mas na porta do
                # painel: quem ja entrou no /painel nao pede senha de novo.
                evs = sentinela.eventos(200)
                for e in evs:
                    e["cor"] = sentinela.cor_do_evento(e)
                    e["nivel"] = sentinela.nivel(e)
                    e["texto"] = sentinela.descrever(e)
                vivo = _vivo()
                for e in vivo:
                    e["cor"] = "pulso"
                    e["nivel"] = "info"
                    e["texto"] = sentinela.descrever(e)
                self._responder(200, {"ok": True, "eventos": evs,
                                      "vivo": vivo})
                return
            if rota == "healthz":
                self._responder(200, {"ok": True, "novo": True, **ESTADO})
            elif rota == "estado":
                if not sentinela.sessao_ok(
                        _cookie(self.headers.get("Cookie"), "isca")):
                    self._responder(403, {"ok": False, "erro": "segredo"})
                    return
                self._responder(200, {
                    "ok": True, **ESTADO,
                    "fila": cerebro.fila.prontos(),
                    "publicados": cerebro.fila.publicados()[-20:],
                    "proximas_vagas": grade.vagas(
                        datetime.now(grade.FUSO))[:7]})
            else:
                self._responder(404, {"ok": False,
                                      "erro": "rota nao existe"})
            return

        def do_POST(self):
            caminho = self.path.partition("?")[0].rstrip("/")
            _pulso("POST", caminho or "/", self._ip_cliente(),
                   self.headers.get("User-Agent") or "",
                   self.headers.get("CF-IPCountry") or "")
            if caminho == "/muse" or caminho.startswith("/muse/"):
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(tamanho) if tamanho else b"{}"
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self._responder(400, {"ok": False, "erro": "json"})
                    return
                chave_muse = self._chave_muse() or str(
                    dados.get("chave") or dados.get("api_key") or "")
                status, resposta = extensao.responder(
                    "POST", caminho, dados, chave_muse)
                self._responder(status, resposta)
                return
            # Postar sob demanda: /redes/postar dispara o canal (ou
            # "todos") em thread e volta pra página, que se atualiza
            # sozinha até o recibo chegar.
            if caminho == "/redes/postar":
                tamanho = int(self.headers.get("Content-Length") or 0)
                bruto = self.rfile.read(min(tamanho, 65536)) \
                    if tamanho else b""
                canal = ""
                for parte in bruto.decode("utf-8", "replace").split("&"):
                    if parte.startswith("canal="):
                        canal = urllib.parse.unquote_plus(
                            parte.split("=", 1)[1])
                canal = canal if canal in redes.CANAIS or canal == "todos" \
                    else ""
                destino = ("/redes" if canal == "todos"
                           else f"/redes/{canal or 'hub'}")
                pedido_fetch = (self.headers.get("X-Pedido") or "") == "fetch"
                iniciou = bool(canal) and redes.postar(canal)
                if pedido_fetch:
                    self._responder(200, {
                        "ok": iniciou,
                        "canal": canal,
                        "msg": "" if iniciou else
                               ("escolhe um canal" if not canal else
                                "já tem uma postagem rodando"),
                        "estado": redes.status_postagem()})
                    return
                if iniciou:
                    self._redirecionar(destino)
                    return
                self._responder(
                    200,
                    f"<!doctype html><meta charset='utf-8'>"
                    f"<meta http-equiv='refresh' content='3;url={destino}'>"
                    f"<p style='font-family:system-ui;font-size:20px;"
                    f"padding:40px'>já tem uma postagem rodando — "
                    f"acompanha na página.</p>",
                    "text/html; charset=utf-8")
                return
            # Atalho antigo do botão Produzir do TikTok.
            if caminho == "/tiktok/produzir":
                self._redirecionar("/redes/tiktok")
                return
            if caminho == "/telegram":
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(tamanho) if tamanho else b"{}"
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self._responder(400, {"ok": False, "erro": "json"})
                    return
                esperado = (os.environ.get("TELEGRAM_SECRET") or "").strip()
                if esperado and self.headers.get(
                        "X-Telegram-Bot-Api-Secret-Token") != esperado:
                    self._responder(403, {"ok": False, "erro": "segredo"})
                    return
                threading.Thread(target=_atender_telegram,
                                 args=(dados,), daemon=True).start()
                self._responder(200, {"ok": True})
                return
            if caminho == "/auth/login":
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(min(tamanho, 65536)) \
                    if tamanho else b"{}"
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self._responder(400, {"ok": False, "erro": "json"})
                    return
                # A tela pede quatro senhas e a certa pode estar em
                # qualquer uma — pro invasor nunca dá pra saber qual
                # campo conferiu. Os outros podem ficar vazios: exigir
                # os quatro preenchidos quebrou o login do dono (26/12).
                candidatas = []
                if isinstance(dados.get("senhas"), list):
                    candidatas = [str(s or "") for s in dados["senhas"]]
                elif dados.get("p"):
                    candidatas = [str(dados["p"])]
                candidatas = [c.strip() for c in candidatas if c.strip()]
                acertou = next(
                    (c for c in candidatas if sentinela.chave_ok(c)), "")
                token = sentinela.sessao(acertou) if acertou else ""
                if not token:
                    ip = self._ip_cliente()
                    _alerta_chave_errada(ip)
                    vez = _CHAVE_FALHAS.get(ip) or [0, 0.0]
                    sentinela.registrar_evento({
                        "tipo": "login_falhou", "ip": ip,
                        "quando": time.time(), "falhas": vez[0],
                        "tamanhos": [len(c) for c in candidatas],
                        "navegador": _navegador(
                            self.headers.get("User-Agent") or "")})
                    self._responder(403, {"ok": False, "erro": "segredo"})
                    return
                sentinela.registrar_evento({
                    "tipo": "login_ok", "ip": self._ip_cliente(),
                    "quando": time.time(),
                    "dono": self._ip_cliente() in sentinela.meus_ips(),
                    "navegador": _navegador(
                        self.headers.get("User-Agent") or "")})
                sentinela.aprender_ip(self._ip_cliente())
                seguro = "; Secure" if _https(self) else ""
                self._responder(
                    200, {"ok": True},
                    cabecalhos=[
                        ("Set-Cookie",
                         f"isca={token}; Path=/; HttpOnly; "
                         f"SameSite=Strict; Max-Age=86400{seguro}")])
                return
            if caminho == "/auth/console/acao":
                if not sentinela.sessao_ok(
                        _cookie(self.headers.get("Cookie"), "isca")):
                    self._responder(403, {"ok": False, "erro": "segredo"})
                    return
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(min(tamanho, 4096)) \
                    if tamanho else b"{}"
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self._responder(400, {"ok": False, "erro": "json"})
                    return
                alvo = dados.get("alvo")
                self._responder(200, sentinela.pedir(
                    str(dados.get("acao") or ""),
                    alvo if isinstance(alvo, dict) else {}))
                return
            if caminho == "/edge/eventos":
                chave = (self.headers.get("X-Agent-Key") or "").strip()
                if not chave or chave != sentinela._chave():
                    self._responder(403, {"ok": False, "erro": "segredo"})
                    return
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(min(tamanho, 65536)) \
                    if tamanho else b"{}"
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self._responder(400, {"ok": False, "erro": "json"})
                    return
                itens = dados.get("eventos")
                if not isinstance(itens, list):
                    itens = [dados] if isinstance(dados, dict) else []
                itens = [dict(x) for x in itens[:50] if isinstance(x, dict)]
                for x in itens:
                    x.setdefault("tipo", "maquina")
                    x.setdefault("quando", time.time())
                sentinela.registrar_eventos(itens)
                self._responder(200, {"ok": True, "n": len(itens)})
                return
            if caminho == "/auth/session":
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(min(tamanho, 65536)) \
                    if tamanho else b"{}"
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self._responder(400, {"ok": False, "erro": "json"})
                    return
                threading.Thread(
                    target=_registrar_beat,
                    args=(dados if isinstance(dados, dict) else {},
                          self._ip_cliente(),
                          self.headers.get("CF-IPCountry") or "",
                          self.headers.get("User-Agent") or ""),
                    daemon=True).start()
                self._responder(200, {"ok": True})
                return
            if caminho == "/mp/webhook":
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(tamanho) if tamanho else b"{}"
                params = {k: v[0] for k, v in
                          urllib.parse.parse_qs(self.path.partition("?")[2]).items()}
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self._responder(400, {"ok": False, "erro": "json"})
                    return
                cabecalhos = {k.lower(): v for k, v in self.headers.items()}
                resultado = loja.mp_webhook_sync(cfg, params, cabecalhos, dados)
                status = 401 if resultado.get("erro") == "assinatura invalida" else 200
                self._responder(status, resultado)
                return
            # Cérebro do grupo de WhatsApp: o n8n chama aqui e recebe a
            # generate_reply de verdade — mesma persona, mesmo cofre,
            # mesma trava de prompt injection do direct. Chave da
            # sentinela (ou GRUPO_CHAVE própria); sem ela a porta fecha.
            if caminho == "/api/grupo":
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(min(tamanho, 65536))                     if tamanho else b"{}"
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self._responder(400, {"ok": False, "erro": "json"})
                    return
                chave = (self.headers.get("X-Grupo-Key") or "").strip()
                esperado = (os.environ.get("GRUPO_CHAVE") or "").strip()                     or sentinela._chave()                     or (os.environ.get("CORTES_CHAVE") or "").strip()
                if not esperado or chave != esperado:
                    self._responder(403, {"ok": False, "erro": "segredo"})
                    return
                texto = str(dados.get("texto") or "").strip()[:1000]
                if not texto:
                    self._responder(400, {"ok": False, "erro": "vazio"})
                    return
                if not _grupo_permitido(dados):
                    self._responder(200, {"ok": True, "ignorado": True})
                    return
                if _dono_ativo("grupo"):
                    self._responder(200, {"ok": True, "ignorado": True})
                    return
                try:
                    import asyncio
                    import brain
                    extra = ("Você está respondendo a uma menção num grupo "
                             "de WhatsApp da comunidade do Pracinha. "
                             "Responda direto e curto, em tom de grupo — "
                             "sem pitch de venda, sem CTA de compra.")
                    resposta = asyncio.run(brain.generate_reply(
                        texto, channel="whatsapp", extra=extra))
                except Exception:
                    print("[grupo] ERRO_ALTO brain", flush=True)
                    traceback.print_exc()
                    resposta = ""
                self._responder(200, {
                    "ok": True,
                    "resposta": resposta or
                    "Tô por aqui — se travou, chama de novo."})
                return
            # Triagem do WhatsApp particular: o n8n chama aqui para
            # cada DM. Texto vai pro brain com instrução de handoff
            # ([DONO] = não soube, avisa o dono); áudio e mídia sem
            # texto recebem resposta pronta pedindo para escrever.
            if caminho == "/api/atendimento":
                tamanho = int(self.headers.get("Content-Length") or 0)
                corpo = self.rfile.read(min(tamanho, 65536))                     if tamanho else b"{}"
                try:
                    dados = json.loads(corpo or b"{}")
                except Exception:
                    self._responder(400, {"ok": False, "erro": "json"})
                    return
                chave = (self.headers.get("X-Grupo-Key") or "").strip()
                esperado = (os.environ.get("GRUPO_CHAVE") or "").strip()                     or sentinela._chave()                     or (os.environ.get("CORTES_CHAVE") or "").strip()
                if not esperado or chave != esperado:
                    self._responder(403, {"ok": False, "erro": "segredo"})
                    return
                sinal = str(dados.get("sinal") or "").strip()
                if sinal == "dono":
                    chat = str(dados.get("chat") or dados.get("sender")
                               or "").strip()
                    if chat:
                        dono.marcar(chat)
                    self._responder(200, {"ok": True, "ignorado": True})
                    return
                texto = str(dados.get("texto") or "").strip()[:1000]
                tipo = str(dados.get("tipo") or "texto").strip().lower()
                if not texto and tipo == "texto":
                    self._responder(400, {"ok": False, "erro": "vazio"})
                    return
                if not _atend_permitido(dados):
                    self._responder(200, {"ok": True, "ignorado": True})
                    return
                sender = str(dados.get("sender") or "")
                if _dono_ativo(sender):
                    self._responder(200, {"ok": True, "ignorado": True})
                    return
                if _debounce_iniciar(sender, tipo, texto, dados.get("msg_raw")) is None:
                    self._responder(200, {"ok": True, "ignorado": True})
                    return
                lote = _debounce_coletar(sender)
                # O dono pode ter entrado no chat durante a espera:
                # confere de novo antes de gastar a resposta.
                if _dono_ativo(sender):
                    self._responder(200, {"ok": True, "ignorado": True})
                    return
                textos = []
                falha_midia = False
                for m in lote:
                    t = str(m.get("texto") or "").strip()
                    if t:
                        textos.append(t)
                        continue
                    if m.get("tipo") in _MIDIA_TIPOS:
                        desc = _transcrever_midia(m.get("msg_raw"),
                                                  m.get("tipo"))
                        if desc:
                            textos.append(
                                desc if m.get("tipo") == "audio"
                                else f"[{m.get('tipo')}] {desc}")
                        else:
                            falha_midia = True
                tem_audio = any(m.get("tipo") == "audio" for m in lote)
                tem_midia = any(m.get("tipo") not in ("texto", "audio")
                                for m in lote)
                combinado = "\n".join(textos)
                if tem_audio and combinado:
                    combinado += ("\n[Obs: a pessoa também mandou um "
                                  "áudio que você não consegue ouvir]")
                tipo_lote = ("texto" if combinado
                             else "audio" if tem_audio else "midia")
                precisa_dono = False
                with _HIST_TRAVA:
                    hist = list(_HISTORICO.get(sender) or [])
                if combinado:
                    try:
                        import asyncio
                        import brain
                        extra = (
                            "Você é o assistente pessoal do John no "
                            "WhatsApp dele, conversando com um amigo "
                            "ou conhecido. Seja engajador de verdade: "
                            "cumprimente de volta, pergunte como a "
                            "pessoa está e o que ela quer ou precisa, "
                            "e mantenha a conversa fluindo como uma "
                            "pessoa faria — faça perguntas de "
                            "acompanhamento e mostre interesse. "
                            "Você pode conversar naturalmente sobre "
                            "o trabalho do John (o Método Pracinha, "
                            "o canal, os vídeos). Se perguntarem se "
                            "ele é doutor de verdade, responda que "
                            "ele é doutor autodidata, sem formação "
                            "acadêmica formal — e que se declarar "
                            "o que se é também é uma forma de "
                            "manifestar o mundo. Só use [DONO] "
                            "quando a conversa chegar num ponto que "
                            "só o John resolve: recado pessoal, "
                            "decisão dele, informação privada da "
                            "vida dele, pedido que exige a presença "
                            "dele — e convites ou programas (sair, "
                            "encontro, igreja, evento, remarcar, "
                            "confirmar presença): nesses casos diga "
                            "que vai anotar na agenda do doutor John "
                            "e que assim que possível ele retorna. "
                            "Até lá, "
                            "converse. Responda curto, tom de "
                            "WhatsApp, sem parecer robô.")
                        if _PIX_CHAVE:
                            extra += (
                                " Se a pessoa pedir a chave Pix "
                                "para pagar algo do John ou para "
                                "ele receber um valor, passe a "
                                "chave: " + _PIX_CHAVE + ". Só "
                                "informe a chave quando pedirem "
                                "explicitamente — nunca ofereça "
                                "Pix por conta própria.")
                        resposta = asyncio.run(brain.generate_reply(
                            combinado, channel="whatsapp",
                            history=hist, extra=extra))
                        if (resposta or "").lstrip().startswith("[DONO]"):
                            precisa_dono = True
                            resposta = resposta.lstrip()[6:].strip()
                    except Exception:
                        print("[atendimento] ERRO_ALTO brain", flush=True)
                        traceback.print_exc()
                        resposta = ""
                        precisa_dono = True
                elif falha_midia:
                    precisa_dono = True
                    resposta = ("Não consegui entender direito — "
                                "poderia repetir ou resumir o que a "
                                "imagem ou o áudio quer dizer?")
                elif tem_audio:
                    precisa_dono = True
                    resposta = ("Não consigo ouvir áudio agora — pode "
                                "escrever o que precisa? Assim que der "
                                "eu te respondo por aqui.")
                else:
                    precisa_dono = True
                    resposta = ("Recebi sua mídia! No momento só leio "
                                "texto — pode escrever o que precisa?")
                resumo = (combinado or f"[{tipo_lote} sem texto]")[:140]
                if sender:
                    with _HIST_TRAVA:
                        convo = _HISTORICO.setdefault(sender, [])
                        if combinado:
                            convo.append({"role": "user",
                                          "content": combinado[:500]})
                        else:
                            convo.append({"role": "user",
                                          "content": f"[{tipo_lote}]"})
                        convo.append({"role": "assistant",
                                      "content": str(resposta or "Tô por "
                                      "aqui — se travou, chama de novo."
                                      )[:500]})
                        del convo[:-_HIST_MAX]
                        while len(_HISTORICO) > _HIST_POR_CHAT:
                            _HISTORICO.pop(next(iter(_HISTORICO)))
                if precisa_dono:
                    agenda.registrar(
                        de=str(dados.get("sender") or ""),
                        nome=str(dados.get("nome") or ""),
                        chat=str(dados.get("sender") or ""),
                        resumo=resumo, tipo=tipo_lote)
                self._responder(200, {
                    "ok": True,
                    "resposta": resposta or
                    "Tô por aqui — se travou, chama de novo.",
                    "precisa_dono": precisa_dono,
                    "resumo": resumo})
                return
            if caminho != "/webhook":
                self._responder(404, {"ok": False, "erro": "rota"})
                return
            tamanho = int(self.headers.get("Content-Length") or 0)
            corpo = self.rfile.read(tamanho) if tamanho else b"{}"
            if not (os.environ.get("APP_SECRET") or "").strip():
                print("[webhook] ERRO_ALTO: APP_SECRET ausente",
                      flush=True)
                self._responder(503, {"ok": False,
                                      "erro": "APP_SECRET ausente"})
                return
            if not webhook.assinatura_valida(
                    corpo, self.headers.get("X-Hub-Signature-256", ""),
                    (os.environ.get("APP_SECRET") or "").strip()):
                self._responder(403, {"ok": False,
                                      "erro": "assinatura invalida"})
                return
            try:
                body = json.loads(corpo or b"{}")
            except Exception:
                self._responder(400, {"ok": False, "erro": "json"})
                return
            # 200 rápido: a Meta reenvia (e duplicaria) se demorar.
            threading.Thread(target=self._atender, args=(body,),
                             daemon=True).start()
            self._responder(200, {"status": "ok"})

        def _atender(self, body):
            try:
                atendente.atender(body)
            except Exception as exc:
                print(f"[webhook] ERRO_ALTO ao atender: {exc}",
                      flush=True)
                traceback.print_exc()
            # Direct e postback vão pra loja: venda, vitrine, método,
            # beta, reunião — a máquina de DM inteira do app anterior.
            try:
                if loja.extrair_mensagens(body):
                    loja.atender_eventos(cfg, body)
            except Exception as exc:
                print(f"[webhook] ERRO_ALTO na loja: {exc}",
                      flush=True)
                traceback.print_exc()

    print(f"[novo] bot de pé na porta {cfg.port}", flush=True)
    ThreadingHTTPServer(("0.0.0.0", cfg.port), Handler).serve_forever()
