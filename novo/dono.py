"""Trava "dono ativo" compartilhada entre os canais.

Quando o dono fala num chat (WhatsApp, grupo, direct do Instagram,
Telegram), o bot fica mudo naquele chat por uma janela curta — e
volta sozinho depois de ~3 min sem mensagem dele. A janela é de
inatividade, não fixa: cada mensagem nova do dono renova a trava.

Estado em memória: o processo vive o suficiente; um restart só
esquece que ele acabou de digitar (o bot volta a responder, que é
o comportamento seguro).
"""

import os
import threading
import time

_JANELA_S = float(os.environ.get("DONO_JANELA_S", "180"))
_MAPA = {}
_TRAVA = threading.Lock()


def marcar(chat):
    """Dono acabou de falar neste chat: o bot cala por _JANELA_S."""
    if not chat:
        return
    with _TRAVA:
        _MAPA[str(chat)] = time.time()


def ativo(chat):
    """True se o dono falou há menos de _JANELA_S neste chat."""
    if not chat:
        return False
    with _TRAVA:
        return time.time() - _MAPA.get(str(chat), 0) < _JANELA_S


def limpar():
    """Esquece tudo (testes e reset manual)."""
    with _TRAVA:
        _MAPA.clear()
