"""Botão Produzir do TikTok: pausa o render em curso, espera o motor
liberar e dispara o episódio-demo. O /pausar do motor termina a cena
atual e devolve a trava; o mesmo render do longo retoma depois.
"""
import json
import threading
import time
import urllib.request
from datetime import datetime
from pathlib import Path

from . import grade, manual
from .config import Config

ROTEIRO = Path(__file__).with_name("roteiro-tiktok.json")

_estado = {"rodando": False, "inicio": "", "fim": "", "erro": "",
           "etapa": "parado"}
_trava = threading.Lock()


def _motor(cfg, caminho, dados=None, teto=30):
    corpo = json.dumps(dados).encode("utf-8") if dados is not None else None
    req = urllib.request.Request(
        f"{cfg.cortes_url}{caminho}", data=corpo, method="POST",
        headers={"Content-Type": "application/json",
                 "X-Cortes-Chave": cfg.cortes_chave})
    with urllib.request.urlopen(req, timeout=teto) as r:
        return json.loads(r.read().decode("utf-8") or "{}")


def _motor_livre(cfg) -> bool:
    try:
        req = urllib.request.Request(f"{cfg.cortes_url}/saude",
                                     headers={"X-Cortes-Chave":
                                              cfg.cortes_chave})
        with urllib.request.urlopen(req, timeout=15) as r:
            return not json.loads(r.read().decode("utf-8")).get("ocupado")
    except Exception:
        return False


def _rodar(cfg):
    try:
        _estado.update(etapa="pausando render em curso")
        try:
            _motor(cfg, "/pausar", teto=15)
        except Exception as exc:
            # Motor já livre ou sem render: segue direto.
            print(f"[demo-tiktok] pausar: {exc}", flush=True)
        limite = time.time() + 40 * 60
        while time.time() < limite:
            if _motor_livre(cfg):
                break
            time.sleep(15)
        else:
            raise RuntimeError("motor não liberou em 40min")
        _estado["etapa"] = "produzindo episódio"
        roteiro = json.loads(ROTEIRO.read_text(encoding="utf-8"))
        quando = datetime.now(grade.FUSO).isoformat(timespec="seconds")
        episodio = manual.produzir_pedido(
            roteiro.pop("serie", "maquinas"), quando, roteiro, cfg=cfg)
        _estado.update(etapa="pronto", fim=episodio.get("chave") or "",
                       erro="")
    except Exception as exc:
        _estado.update(etapa="erro", erro=str(exc)[:300])
        print(f"[demo-tiktok] ERRO_ALTO {exc}", flush=True)
    finally:
        _estado["rodando"] = False


def disparar() -> bool:
    """True se disparou agora; False se já tem um rodando."""
    with _trava:
        if _estado["rodando"]:
            return False
        _estado.update(rodando=True, inicio=time.strftime("%H:%M:%S"),
                       fim="", erro="", etapa="iniciando")
        threading.Thread(target=_rodar, args=(Config(),),
                         daemon=True).start()
        return True


def status() -> dict:
    return dict(_estado)
