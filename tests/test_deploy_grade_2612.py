"""26/12 18:20: deploy interrompia producao, aviso sem motivo, duas grades."""
import os
import subprocess
import types
from datetime import timedelta
from pathlib import Path

from novo import aviso, grade, programados
from novo.fila import Fila

VIGIA = Path(__file__).parent.parent / "vigia.sh"


def test_vigia_healthz_mudo_assume_produzindo(tmp_path):
    """Sem prova de livre, deploy espera: healthz lento != bot livre."""
    bin_dir = tmp_path / "bin"; bin_dir.mkdir()
    (bin_dir / "wget").write_text("#!/bin/sh\nexit 1\n")
    (bin_dir / "wget").chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path),
           "PATH": f"{bin_dir}:{os.environ['PATH']}",
           "VIGIA_SO_FUNCOES": "1",
           "BOT_DIR": str(tmp_path), "MOTOR_DIR": str(tmp_path)}
    r = subprocess.run(["sh", "-c", f'. "{VIGIA}"; bot_produzindo'],
                       capture_output=True, text=True, env=env, timeout=30)
    assert r.returncode == 0, r.stderr


def test_orfa_de_deploy_recupera_em_15min_sem_pingar(monkeypatch):
    """Producao de processo morto volta rapido e, vaga longe, sem aviso."""
    agora = programados.datetime.now(grade.FUSO)
    item = {"id": "maquinas-2026-12-27-1200", "serie": "maquinas",
            "quando": (agora + timedelta(hours=18)).isoformat(),
            "status": "producao", "tentativas": 1,
            "disparado_em": (agora - timedelta(minutes=20)).isoformat(),
            "roteiro": {"tema": "x", "roteiro": "y" * 200}}
    monkeypatch.setattr(programados.cofre, "ler", lambda *a, **k: [dict(item)])
    guardado = {}
    monkeypatch.setattr(programados.cofre, "gravar",
                        lambda b, o, d: guardado.update(itens=list(d)))
    avisos = []
    monkeypatch.setattr(aviso, "avisar_recuperado",
                        lambda *a, **k: avisos.append(a) or ("1", ""))
    p = programados.Programados(
        types.SimpleNamespace(posts_bucket="pracinha", cortes_url="http://x"),
        types.SimpleNamespace(gravar=lambda *a, **k: None),
        produzir=lambda *a, **k: {"video": "v.mp4"})
    monkeypatch.setattr(p, "_motor_ocupado", lambda: False)
    assert len(p.tick(agora)) == 1
    assert guardado["itens"][0]["status"] == "produzido"
    assert avisos == [], "retomada transitoria com vaga longe nao pinga"


def test_parcial_diz_o_motivo_de_cada_canal():
    texto = aviso.texto_parcial(
        {"serie": "personagens", "tema": "Vital Brazil",
         "canais_ok": ["instagram", "pagina", "youtube"]},
        ["pinterest: pinterest POST /pins HTTP 401: Missing: ['boards:write']",
         "tiktok: tiktok rascunho HTTP 400: {'code': 'spam_risk'}"])
    assert "board" in texto and "/pinterest/auth" in texto
    assert "spam_risk" in texto


def test_devidos_ignora_resto_da_grade_velha():
    fila = Fila.__new__(Fila)
    fila.prontos = lambda: [
        {"id": "leis-1", "serie": "leis", "quando": "2026-12-26T21:30:00-03:00"},
        {"id": "guerra-1", "serie": "guerra",
         "quando": "2026-12-26T20:00:00-03:00"}]
    agora = programados.datetime(2026, 12, 26, 22, 0, tzinfo=grade.FUSO)
    assert [i["id"] for i in fila.devidos(agora)] == ["guerra-1"]
