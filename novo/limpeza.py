"""Apaga o acervo antigo (fila e histórico) com cópia antes.

O vídeo mudou de qualidade: post velho na fila é defeito esperando a
hora de publicar. A cópia fica no mesmo cofre, com carimbo de hora, e
o comando sem `--confirmar` só mostra o que sairia.
"""
from __future__ import annotations

from datetime import datetime

import posts


def _marca() -> str:
    return datetime.now().strftime("%Y%m%d-%H%M%S")


def _sai(item: dict, ate: str | None) -> bool:
    if not ate:
        return True
    return str(item.get("quando") or "")[:10] <= ate


def _resumo(itens: list[dict], sair: list[dict]) -> dict:
    return {"total": len(itens), "sai": len(sair),
            "fica": len(itens) - len(sair),
            "exemplos": [i.get("id") for i in sair[:5]]}


def plano(ate: str | None = None, fila: bool = True,
          publicados: bool = False) -> dict:
    """O que sairia e o que ficaria — sem tocar em nada."""
    da_fila = posts._ler() if fila else []
    do_historico = posts._ler_publicados() if publicados else []
    return {"fila": _resumo(da_fila, [i for i in da_fila if _sai(i, ate)]),
            "publicados": _resumo(do_historico,
                                  [i for i in do_historico if _sai(i, ate)])}


def limpar(ate: str | None = None, fila: bool = True, publicados: bool = False,
           confirmar: bool = False) -> dict:
    resumo = plano(ate=ate, fila=fila, publicados=publicados)
    if not confirmar:
        return dict(resumo, apagado=False, confirmado=False)
    marca = _marca()
    if fila:
        itens = posts._ler()
        posts._gravar_em(f"fila-posts.bak-{marca}.json",
                         posts.DATA_DIR / f"posts.bak-{marca}.jsonl", itens)
        posts._gravar([i for i in itens if not _sai(i, ate)])
    if publicados:
        itens = posts._ler_publicados()
        posts._gravar_em(f"posts-publicados.bak-{marca}.json",
                         posts.DATA_DIR / f"publicados.bak-{marca}.jsonl", itens)
        posts._gravar_publicados([i for i in itens if not _sai(i, ate)])
    return dict(resumo, apagado=True, confirmado=True, copia=marca)
