"""Cria a VM ARM do Oracle Cloud sozinho, até a capacidade aparecer.

O A1.Flex do free tier vive sem capacidade: o console responde "Out of
host capacity" e o dono fica tentando na mão. Este laço roda no Docker
da máquina dele — não no chat — e tenta cada domínio de disponibilidade
em rodízio, porque a capacidade é por AD e não por conta. Quando
consegue, avisa no Telegram com o IP e o comando de SSH.

Erro de chave para na hora e avisa: insistir com credencial errada só
queima chamada. Limite do free tier também para e avisa.
"""
from __future__ import annotations

import json
import os
import random
import sys
import time
import urllib.parse
import urllib.request
from datetime import datetime

API = "https://api.telegram.org"
TETO_SEG = 15
# A Oracle já respondeu ReadTimeoutError com read timeout=10.0 ao
# tentar conseguir a VM; 20s dá fôlego sem travar o rodízio.
TIMEOUT_ORACLE_SEG = 20
TENTATIVAS_IP = 20
ESPERA_IP = 15

CAPACIDADE = ("out of host capacity", "outofhostcapacity", "capacity")
# Só erro de autenticação de verdade para o laço: a Oracle responde
# 500 InternalError até para falta de capacidade, e a mensagem dele
# pode ter "invalid"/"forbidden" no texto — classificar errado aqui
# para o vigia achando que a chave morreu.
CREDENCIAL = ("notauthenticated", "notauthorized", "invalid key",
              "could not find config", "private key", "no such file",
              "'status': 401", "'status': 403", '"status": 401',
              '"status": 403')
LIMITE = ("limitexceeded", "limit exceeded", "quota")


def _num(nome: str, padrao, tipo=float):
    bruto = (os.environ.get(nome) or "").strip()
    if not bruto:
        return padrao
    try:
        return tipo(bruto)
    except ValueError:
        return padrao


def _chave_ssh() -> str:
    """Chave pública: do env ou do arquivo ssh.pub ao lado da config."""
    do_env = (os.environ.get("OCI_CHAVE_SSH") or "").strip()
    if do_env:
        return do_env
    caminho = (os.environ.get("OCI_CHAVE_SSH_ARQUIVO")
               or "/root/.oci/ssh.pub").strip()
    try:
        with open(caminho, encoding="utf-8") as f:
            return f.read().strip()
    except OSError:
        return ""


def _alvos() -> list:
    """Shapes tentados em rodízio, do maior pro menor.

    A1.Flex 2/12 é o alvo cheio do free tier; 1/6 é o mesmo pool com
    pedido menor; E2.1.Micro é outro pool (x86) que costuma ter vaga.
    """
    # Free tier ARM = 2 OCPU / 12 GB no total (cota da conta, não por
    # instância): nada acima de 2/12 entra. A escada existe porque a
    # Oracle posiciona o pedido inteiro num host — 1/2 cabe em fresta
    # que 2/12 não pega. E2.1.Micro ficou fora: LimitExceeded em
    # 28/12/2026, as 2 vagas já são de n8n-evolution.
    return [
        {"shape": (os.environ.get("OCI_SHAPE") or "VM.Standard.A1.Flex").strip(),
         "ocpus": _num("OCI_OCPUS", 2.0), "memoria": _num("OCI_MEMORIA_GB", 12.0)},
        {"shape": "VM.Standard.A1.Flex", "ocpus": 1.0, "memoria": 6.0},
        {"shape": "VM.Standard.A1.Flex", "ocpus": 1.0, "memoria": 2.0},
    ]


def config() -> dict:
    return {
        "config": (os.environ.get("OCI_CONFIG_FILE") or "/root/.oci/config").strip(),
        "perfil": (os.environ.get("OCI_PROFILE") or "DEFAULT").strip(),
        "compartimento": (os.environ.get("OCI_COMPARTMENT_ID") or "").strip(),
        "subrede": (os.environ.get("OCI_SUBREDE_ID") or "").strip(),
        "imagem": (os.environ.get("OCI_IMAGEM_ID") or "").strip(),
        "shape": (os.environ.get("OCI_SHAPE") or "VM.Standard.A1.Flex").strip(),
        # 1.500 OCPU-hora e 9.000 GB-hora por mês = 2 OCPU / 12 GB ligados
        # o mês inteiro. Pedir 4/24 (o teto antigo) só gera LimitExceeded.
        "ocpus": _num("OCI_OCPUS", 2.0),
        "memoria": _num("OCI_MEMORIA_GB", 12.0),
        "disco": _num("OCI_DISCO_GB", 100.0),
        # Capacidade é por pool: A1 cheio não quer dizer E2.1.Micro cheio.
        # O laço revezou os alvos — o primeiro que achar vaga vence.
        "alvos": _alvos(),
        "nome": (os.environ.get("OCI_NOME") or "pracinha-vm").strip(),
        "ssh": _chave_ssh(),
        "intervalo": _num("OCI_INTERVALO", 180.0),
        "jitter": _num("OCI_JITTER", 60.0),
        "aviso_segundos": _num("OCI_AVISO_SEGUNDOS", 24 * 3600, int),
        "inicio": datetime.now().isoformat(timespec="seconds"),
        "telegram": (os.environ.get("TELEGRAM_TOKEN") or "").strip(),
        "chat": (os.environ.get("TELEGRAM_DONO") or "").strip(),
    }


def _classificar(exc: Exception) -> str:
    texto = f"{type(exc).__name__} {exc}".lower()
    # limite antes de capacidade: o erro de cota da Oracle também fala "capacity"
    if any(p in texto for p in LIMITE):
        return "limite"
    if any(p in texto for p in CREDENCIAL):
        return "credencial"
    if any(p in texto for p in CAPACIDADE):
        return "capacidade"
    # InternalError genérico da Oracle no launch = falta de capacidade
    # na maioria das vezes; insistir é o comportamento certo.
    if "internalerror" in texto or "'status': 500" in texto \
            or '"status": 500' in texto:
        return "capacidade"
    return "outro"


def avisar(texto: str, cfg: dict | None = None,
           botoes: list | None = None) -> None:
    """Telegram do dono; sem token, o recado fica no log.

    botoes: linhas de {"text","callback_data"} — o callback o bot
    principal atende no webhook /telegram (vm_ok grava o cofre).
    """
    # Teste/limite/progresso do vigia Oracle não pingam o dono
    # (ordem 29/12/2026; micro VM nem serve). Só VM criada e chave
    # recusada, que precisam dele.
    baixo = texto.lower()
    if any(t in baixo for t in ("teste do vigia", "limite do free tier",
                                "ainda tentando", "já existe",
                                "ja existe")):
        print(f"[oracle] aviso silenciado: {texto}", flush=True)
        return
    cfg = cfg or config()
    if not (cfg.get("telegram") and cfg.get("chat")):
        print(f"[oracle] sem Telegram configurado: {texto}", flush=True)
        return
    dados = {"chat_id": cfg["chat"], "text": texto, "parse_mode": "HTML",
             "disable_web_page_preview": "true"}
    if botoes:
        dados["reply_markup"] = json.dumps({"inline_keyboard": botoes})
    dados = urllib.parse.urlencode(dados).encode()
    try:
        with urllib.request.urlopen(
                f"{API}/bot{cfg['telegram']}/sendMessage", data=dados,
                timeout=TETO_SEG) as r:
            r.read()
    except Exception as exc:
        print(f"[oracle] Telegram falhou: {exc}", flush=True)


class Nuvem:
    """Ponte com o SDK da Oracle: o laço fala com esta classe, não com a API."""

    def __init__(self, cfg: dict):
        import oci

        self.cfg = cfg
        self.oci = oci
        self.chave = oci.config.from_file(cfg["config"], cfg["perfil"])
        # Sem retry interno do SDK: o "Out of host capacity" chega como
        # 500 e o SDK retentava escondido por 60-100s por chamada,
        # atropelando o rodízio de ADs e o intervalo entre ciclos.
        sem_retry = oci.retry.NoneRetryStrategy()
        self.compute = oci.core.ComputeClient(self.chave,
                                              retry_strategy=sem_retry,
                                              timeout=TIMEOUT_ORACLE_SEG)
        self.identidade = oci.identity.IdentityClient(self.chave,
                                                     retry_strategy=sem_retry,
                                                     timeout=TIMEOUT_ORACLE_SEG)
        self.rede = oci.core.VirtualNetworkClient(self.chave,
                                                 retry_strategy=sem_retry,
                                                 timeout=TIMEOUT_ORACLE_SEG)

    def ades(self) -> list:
        return [a.name for a in self.identidade.list_availability_domains(
            self.cfg["compartimento"]).data]

    def imagem(self, shape: str = "") -> str:
        if self.cfg["imagem"] and shape in ("", self.cfg["shape"]):
            return self.cfg["imagem"]
        imagens = self.compute.list_images(
            self.cfg["compartimento"], operating_system="Canonical Ubuntu",
            shape=shape or self.cfg["shape"], sort_by="TIMECREATED",
            sort_order="DESC").data
        if not imagens:
            raise RuntimeError(
                f"sem imagem Ubuntu compatível com {self.cfg['shape']}")
        return imagens[0].id

    def existente(self, nome: str):
        vivos = ("RUNNING", "PROVISIONING", "STARTING", "STOPPED", "STOPPING")
        for item in self.compute.list_instances(
                self.cfg["compartimento"], display_name=nome).data:
            if item.display_name == nome and item.lifecycle_state in vivos:
                return item
        return None

    def criar(self, ad: str, imagem: str, alvo: dict | None = None):
        alvo = alvo or {"shape": self.cfg["shape"],
                        "ocpus": self.cfg["ocpus"],
                        "memoria": self.cfg["memoria"]}
        m = self.oci.core.models
        # Micro tem shape fixo: shape_config customizado é recusado.
        shape_config = (m.LaunchInstanceShapeConfigDetails(
            ocpus=alvo["ocpus"], memory_in_gbs=alvo["memoria"])
            if alvo["ocpus"] is not None else None)
        detalhe = m.LaunchInstanceDetails(
            compartment_id=self.cfg["compartimento"],
            availability_domain=ad,
            display_name=self.cfg["nome"],
            shape=alvo["shape"],
            shape_config=shape_config,
            source_details=m.InstanceSourceViaImageDetails(
                source_type="image", image_id=imagem,
                boot_volume_size_in_gbs=self.cfg["disco"]),
            create_vnic_details=m.CreateVnicDetails(
                subnet_id=self.cfg["subrede"], assign_public_ip=True),
            metadata=({"ssh_authorized_keys": self.cfg["ssh"]}
                      if self.cfg["ssh"] else {}),
        )
        return self.compute.launch_instance(detalhe).data

    def ip(self, id_instancia: str) -> str:
        anexos = self.compute.list_vnic_attachments(
            self.cfg["compartimento"], instance_id=id_instancia).data
        for anexo in anexos:
            vnic = self.rede.get_vnic(anexo.vnic_id).data
            if vnic.public_ip:
                return vnic.public_ip
        return ""


def _esperar_ip(nuvem, id_instancia: str, dormir=time.sleep) -> str:
    for _ in range(TENTATIVAS_IP):
        try:
            ip = nuvem.ip(id_instancia)
        except Exception:
            ip = ""
        if ip:
            return ip
        dormir(ESPERA_IP)
    return ""


def _flag_reconhecido(cfg: dict) -> bool:
    """Lê docs/oracle-vm.json no cofre: True quando o dono clicou
    Entendi DEPOIS desta subida do vigia (quando > inicio)."""
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    chave = (os.environ.get("SUPABASE_KEY")
             or os.environ.get("SUPABASE_SERVICE_KEY") or "").strip()
    if not (url and chave):
        return False
    try:
        req = urllib.request.Request(
            f"{url}/storage/v1/object/docs/oracle-vm.json",
            headers={"apikey": chave, "Authorization": f"Bearer {chave}"})
        with urllib.request.urlopen(req, timeout=TETO_SEG) as r:
            dados = json.loads(r.read() or b"{}")
        return (bool(dados.get("reconhecido"))
                and str(dados.get("quando") or "") > cfg["inicio"])
    except Exception:
        return False


def _lembrar_ate_ok(ip: str, ad: str, cfg: dict, dormir=time.sleep,
                    log=print) -> None:
    """Repete o aviso com botão a cada 5 min até o clique do dono.

    O clique cai no webhook /telegram do bot e grava a bandeira no
    cofre; aqui a gente só lê. Sem Supabase configurado, avisa uma
    vez e encerra — lembrete eterno sem saída é pior que aviso único.
    """
    url = (os.environ.get("SUPABASE_URL") or "").strip()
    if not url:
        log("[oracle] sem Supabase: aviso único, sem lembretes")
        return
    texto = chr(10).join([
        "🔔 <b>Lembrete: VM criada no Oracle</b>",
        f"🖥 {cfg['nome']}",
        f"🏢 {ad}",
        f"🌐 IP: {ip or 'ver console'}",
        "",
        "<i>Clica em Entendi pra parar os lembretes.</i>",
    ])
    while True:
        dormir(300)
        if _flag_reconhecido(cfg):
            log("[oracle] dono confirmou; lembretes encerrados")
            return
        avisar(texto, cfg,
               botoes=[[{"text": "✅ Entendi", "callback_data": "vm_ok"}]])


def _texto_ok(ip: str, ad: str, nome: str) -> str:
    linhas = ["✅ <b>VM criada no Oracle</b>", f"🖥 {nome}", f"🏢 {ad}"]
    if ip:
        linhas += [f"🌐 <b>IP:</b> {ip}", f"<code>ssh ubuntu@{ip}</code>"]
    else:
        linhas.append("🌐 IP ainda não apareceu: olhe o console")
    return "\n".join(linhas)


def laco(nuvem, notificar=None, dormir=time.sleep, sorteio=random.random,
         limite=None, log=print, agora=time.monotonic) -> int:
    """Tenta até criar. Devolve 0 quando criou ou quando já existia."""
    cfg = nuvem.cfg
    notificar = notificar or (lambda texto: avisar(texto, cfg))
    tentativas = 0
    tentativas_alvo = 0
    alvos_vivos = list(cfg["alvos"])
    ultimo_aviso = agora()
    while limite is None or tentativas < limite:
        existente = nuvem.existente(cfg["nome"])
        if existente:
            notificar(f"ℹ️ A VM <b>{cfg['nome']}</b> já existe "
                      f"({existente.lifecycle_state}). Nada a criar.")
            return 0
        if not alvos_vivos:
            notificar("⛔ Todos os tamanhos de VM bateram no limite do "
                      "free tier. Não adianta insistir.")
            return 1
        alvo = alvos_vivos[tentativas_alvo % len(alvos_vivos)]
        tentativas_alvo += 1
        try:
            imagem = nuvem.imagem(alvo["shape"])
            ades = nuvem.ades()
        except Exception as exc:
            tipo = _classificar(exc)
            log(f"[oracle] não consegui ler a conta ({tipo}): {str(exc)[:300]}")
            notificar(f"⛔ Oracle recusou a chamada ({tipo}). Confira a chave "
                      f"e o compartment no .env. Tento de novo em 1h.\n"
                      f"<code>{str(exc)[:200]}</code>")
            dormir(3600)
            continue
        for ad in ades:
            tentativas += 1
            try:
                instancia = nuvem.criar(ad, imagem, alvo)
            except Exception as exc:
                tipo = _classificar(exc)
                log(f"[oracle] {alvo['shape']} {alvo['ocpus'] or '-'}/"
                    f"{alvo['memoria'] or '-'}GB em {ad}: {tipo} — "
                    f"{str(exc)[:160]}")
                if tipo == "limite":
                    # Cota estourada num tamanho não condena os outros:
                    # o pedido menor pode caber na mesma conta.
                    if alvo in alvos_vivos:
                        alvos_vivos.remove(alvo)
                    log(f"[oracle] {alvo['shape']} fora da rotação "
                        f"(limite); restam {len(alvos_vivos)}")
                    if not alvos_vivos:
                        notificar("⛔ Todos os tamanhos de VM bateram no "
                                  "limite do free tier. Não adianta insistir.")
                        return 1
                    break
                if tipo == "credencial":
                    notificar(f"⛔ Chave recusada pelo Oracle.\n"
                              f"<code>{str(exc)[:200]}</code>")
                    dormir(3600)
                    break
                continue
            ip = _esperar_ip(nuvem, instancia.id, dormir)
            notificar(_texto_ok(ip, ad, cfg["nome"]))
            log(f"[oracle] criada em {ad} ({alvo['shape']}): "
                f"{instancia.id} ip={ip or '?'}")
            _lembrar_ate_ok(ip, ad, cfg, dormir=dormir, log=log)
            return 0
        if cfg["aviso_segundos"] and agora() - ultimo_aviso >= cfg["aviso_segundos"]:
            ultimo_aviso = agora()
            notificar(f"⏳ Ainda tentando o Oracle: {tentativas} tentativas, "
                      f"sem capacidade. Continuo.")
        dormir(cfg["intervalo"] + sorteio() * cfg["jitter"])
    return 2


def _teste() -> int:
    cfg = config()
    print("config:", {k: v for k, v in cfg.items() if k not in ("telegram", "ssh")})
    avisar("🔎 Teste do vigia do Oracle: se você recebeu isto, o aviso "
           "no celular está ligado.", cfg)
    try:
        nuvem = Nuvem(cfg)
    except Exception as exc:
        print(f"sem acesso à Oracle: {exc}")
        return 1
    print("ADs:", nuvem.ades())
    print("alvos:", cfg["alvos"])
    for alvo in cfg["alvos"]:
        try:
            print(f"imagem {alvo['shape']}:", nuvem.imagem(alvo["shape"]))
        except Exception as exc:
            print(f"imagem {alvo['shape']}: FALHOU {exc}")
    existente = nuvem.existente(cfg["nome"])
    print("já existe:", getattr(existente, "lifecycle_state", "não"))
    return 0


if __name__ == "__main__":
    if "--teste" in sys.argv:
        raise SystemExit(_teste())
    codigo = laco(Nuvem(config()))
    # Com restart=unless-stopped, sair com 0 faria o Docker subir o
    # container de novo e o laço avisaria "já existe" em loop. O serviço
    # dorme: container no ar, script parado, boot do PC traz ele de volta.
    print(f"[oracle] laço encerrou ({codigo}); dormindo")
    while True:
        time.sleep(3600)
