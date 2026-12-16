import shutil
import subprocess
import tempfile
from pathlib import Path

import imageio_ffmpeg
import pytest

import montagem
import vitrine


def _video(pasta: Path, segundos: int = 4) -> Path:
    destino = pasta / "corpo.mp4"
    subprocess.run(
        [
            imageio_ffmpeg.get_ffmpeg_exe(), "-y", "-hide_banner", "-loglevel", "error",
            "-f", "lavfi", "-i", f"testsrc=size=720x1280:rate=30:duration={segundos}",
            "-c:v", "libx264", "-preset", "ultrafast", "-pix_fmt", "yuv420p", str(destino),
        ],
        check=True,
        capture_output=True,
    )
    return destino


def _duracao(arquivo: Path) -> float:
    resultado = subprocess.run(
        [imageio_ffmpeg.get_ffmpeg_exe(), "-i", str(arquivo)], capture_output=True, text=True
    )
    import re

    achado = re.search(r"Duration: (\d+):(\d+):([\d.]+)", resultado.stderr)
    if not achado:
        return 0.0
    return int(achado.group(1)) * 3600 + int(achado.group(2)) * 60 + float(achado.group(3))


def test_capa_entra_na_frente_do_corte():
    with tempfile.TemporaryDirectory() as pasta:
        raiz = Path(pasta)
        corpo = _video(raiz, 4)
        cartao = raiz / "capa.png"
        cartao.write_bytes(vitrine.capa("BLUSA"))
        final = montagem.com_capa(corpo, cartao, raiz / "final.mp4")
        assert final.exists() and final.stat().st_size > 0
        assert _duracao(final) > _duracao(corpo) + 0.8
