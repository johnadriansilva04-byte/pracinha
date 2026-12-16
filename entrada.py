"""Fila do dono: o vídeo que ele manda fura a fila e vira corte da série.

Ordem de saída: o que ele mandou como "agora" sai primeiro, depois os vídeos
dele por ordem de chegada, depois o resto. O bruto é apagado depois do corte
para o cofre não encher.
"""

import os
import subprocess
import tempfile
import uuid
from pathlib import Path

import posts
import video

OBJETO = "entradas.json"
ARQUIVO = Path("entradas.json")
PASTA = "cortes"
CORTES = int(os.environ.get("ENTRADA_CORTES", "10"))
DURACAO = float(os.environ.get("ENTRADA_DURACAO", "30"))
COFRE = os.environ.get("POSTS_BUCKET", "docs")


def todas() -> list[dict]:
    return posts._ler_de(OBJETO, ARQUIVO)


def _gravar(itens: list[dict]) -> None:
    posts._gravar_em(OBJETO, ARQUIVO, itens)


def _peso(item: dict) -> tuple:
    agora = 0 if item.get("quando") == "agora" else 1
    dono = 0 if item.get("numero") else 1
    return (agora, dono, str(item.get("criado_em") or ""))


def na_fila() -> list[dict]:
    return sorted([i for i in todas() if i.get("situacao") == "na fila"], key=_peso)


def proxima() -> dict | None:
    fila = na_fila()
    return fila[0] if fila else None


def _publico(objeto: str) -> str:
    url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
    return f"{url}/storage/v1/object/public/{COFRE}/{objeto}" if url else objeto


def _baixar_bruto(item: dict, destino: Path) -> Path:
    link = str(item.get("link") or "")
    if link:
        import baixar

        return baixar.de_url(link, destino)
    dados = posts.baixar_bytes(str(item.get("arquivo") or ""))
    if not dados:
        raise RuntimeError("não consegui trazer o bruto do cofre")
    destino.write_bytes(dados)
    return destino


def _duracao(caminho: Path) -> float:
    return video._duracao(caminho)


def cortar_arquivo(bruto: Path, pasta: Path, cortes: int, duracao: float) -> list[Path]:
    """Corta sem recodificar: rápido e sem perder qualidade."""
    total = _duracao(bruto)
    quantos = max(1, min(cortes, int(total // duracao) or 1))
    pasta.mkdir(parents=True, exist_ok=True)
    saida = []
    for indice in range(quantos):
        inicio = indice * duracao
        alvo = pasta / f"{indice + 1:02d}.mp4"
        video._rodar(
            [
                "-ss",
                f"{inicio:.2f}",
                "-i",
                str(bruto),
                "-t",
                f"{duracao:.2f}",
                "-c",
                "copy",
                "-avoid_negative_ts",
                "make_zero",
                str(alvo),
            ]
        )
        if alvo.exists() and alvo.stat().st_size:
            saida.append(alvo)
    return saida


def cortar(item_id: str) -> dict:
    """Pega o bruto, corta em blocos e guarda cada bloco no cofre."""
    itens = todas()
    item = next((i for i in itens if i.get("id") == item_id), None)
    if not item:
        raise RuntimeError("entrada não encontrada")
    with tempfile.TemporaryDirectory() as pasta:
        raiz = Path(pasta)
        bruto = _baixar_bruto(item, raiz / "bruto.mp4")
        blocos = cortar_arquivo(bruto, raiz / "cortes", CORTES, DURACAO)
        if not blocos:
            raise RuntimeError("o corte não produziu nenhum bloco")
        cortes = []
        for bloco in blocos:
            objeto = f"{PASTA}/{item_id}_{bloco.stem}_{uuid.uuid4().hex[:6]}.mp4"
            if not posts.subir_bytes(objeto, bloco.read_bytes(), "video/mp4"):
                continue
            cortes.append({"arquivo": objeto, "link": _publico(objeto)})
    item = {**item, "situacao": "cortado", "cortes": cortes, "cortado_em": posts._agora().isoformat(timespec="seconds")}
    _gravar([item if i.get("id") == item_id else i for i in itens])
    return item


def limpar(item_id: str) -> bool:
    """Apaga o bruto do cofre: o corte já está guardado."""
    itens = todas()
    item = next((i for i in itens if i.get("id") == item_id), None)
    if not item or not item.get("arquivo"):
        return False
    try:
        import nuvem

        nuvem.apagar([Path(str(item["arquivo"])).name], cofre=COFRE)
    except Exception as exc:
        print(f"[entrada] não consegui apagar o bruto: {exc}", flush=True)
        return False
    item = {**item, "arquivo": "", "situacao": item.get("situacao") or "cortado"}
    _gravar([item if i.get("id") == item_id else i for i in itens])
    return True


def trabalhar() -> dict:
    """Uma passada: corta o próximo da fila e apaga o bruto."""
    item = proxima()
    if not item:
        return {"ok": True, "recado": "fila vazia"}
    try:
        cortado = cortar(str(item["id"]))
    except Exception as exc:
        itens = todas()
        item = {**item, "situacao": "erro", "erro": str(exc)[:300]}
        _gravar([item if i.get("id") == item["id"] else i for i in itens])
        return {"ok": False, "erro": str(exc)[:300]}
    limpar(str(item["id"]))
    return {"ok": True, "id": item["id"], "cortes": len(cortado.get("cortes") or [])}
