"""Watchdog do vigia: render travado não pode segurar deploy pra sempre."""
import os
import subprocess
import textwrap
from pathlib import Path

VIGIA = Path(__file__).parent.parent / "vigia.sh"


def _rodar(tmp_path, *, ocupado=True, desde=None, pendente=False, ultimo_watchdog=None, agora=10_000):
    bin_dir = tmp_path / "bin"; bin_dir.mkdir(exist_ok=True)
    corpo = '{"ocupado": true}' if ocupado else '{"ocupado": false}'
    (bin_dir / "wget").write_text(f"#!/bin/sh\necho '{corpo}'\n")
    log_compose = tmp_path / "compose.log"
    (bin_dir / "compose-stub").write_text(f'#!/bin/sh\necho "$@" >> {log_compose.as_posix()}\n')
    for f in bin_dir.iterdir():
        f.chmod(0o755)
    desde_f = tmp_path / "ocupado-desde"
    if desde is not None:
        desde_f.write_text(str(desde))
    pendente_f = tmp_path / "motor-pendente"
    if pendente:
        pendente_f.write_text("")
    watchdog_f = tmp_path / "ultimo-watchdog"
    if ultimo_watchdog is not None:
        watchdog_f.write_text(str(ultimo_watchdog))
    env = {
        **os.environ,
        "HOME": str(tmp_path),
        "PATH": f"{bin_dir}:{os.environ['PATH']}",
        "VIGIA_SO_FUNCOES": "1",
        "VIGIA_COMPOSE": str(bin_dir / "compose-stub"),
        "VIGIA_AGORA": str(agora),
        "VIGIA_MOTOR_OCUPADO_DESDE": str(desde_f),
        "VIGIA_MOTOR_PENDENTE": str(pendente_f),
        "VIGIA_ULTIMO_WATCHDOG": str(watchdog_f),
        "BOT_DIR": str(tmp_path), "MOTOR_DIR": str(tmp_path),
    }
    r = subprocess.run(
        ["sh", "-c", f'. "{VIGIA}"; vigiar_motor_travado'],
        capture_output=True, text=True, env=env, timeout=30,
    )
    assert r.returncode == 0, r.stderr
    compose = log_compose.read_text() if log_compose.exists() else ""
    return r.stdout, compose, desde_f, pendente_f


def test_defeito_deadlock_deploy_render_travado_reinicia_so_o_motor(tmp_path):
    saida, compose, desde_f, _ = _rodar(tmp_path, desde=10_000 - 5401)
    assert "render travado" in saida
    assert compose.strip() == "restart motor"  # só o motor, nada de bot
    assert not desde_f.exists()


def test_watchdog_deploya_main_pendente_que_o_render_segurava(tmp_path):
    saida, compose, _, pendente_f = _rodar(tmp_path, desde=10_000 - 6000, pendente=True)
    assert "main pendente" in saida
    assert "build motor" in compose and "up -d" in compose
    assert not pendente_f.exists()


def test_watchdog_nao_reinicia_render_normal_nem_vira_ciclo(tmp_path):
    # ocupado há 10 min: render normal, só conta
    saida, compose, desde_f, _ = _rodar(tmp_path, desde=10_000 - 600)
    assert compose == "" and desde_f.exists()
    # travado mas watchdog acabou de agir: cooldown segura
    saida, compose, _, _ = _rodar(tmp_path, desde=10_000 - 6000, ultimo_watchdog=10_000 - 60)
    assert "cooldown" in saida and compose == ""
    # liberou: zera a contagem
    saida, compose, desde_f, _ = _rodar(tmp_path, ocupado=False, desde=1)
    assert compose == "" and not desde_f.exists()


def test_deploy_nao_troca_com_motor_renderizando(tmp_path):
    # Causa dos "roteiro preso, retomado" em sequência (26/12/2026):
    # deploy trocava o serviço com render em andamento. Agora deploy
    # com motor ocupado adia sem buildar nem trocar nada.
    bin_dir = tmp_path / "bin"; bin_dir.mkdir(exist_ok=True)
    (bin_dir / "wget").write_text("#!/bin/sh\necho '{\"ocupado\": true}'\n")
    log_compose = tmp_path / "compose.log"
    (bin_dir / "compose-stub").write_text(
        f'#!/bin/sh\necho "$@" >> {log_compose.as_posix()}\n')
    for f in bin_dir.iterdir():
        f.chmod(0o755)
    env = {**os.environ, "HOME": str(tmp_path),
           "PATH": f"{bin_dir}:{os.environ['PATH']}",
           "VIGIA_SO_FUNCOES": "1",
           "VIGIA_COMPOSE": str(bin_dir / "compose-stub"),
           "BOT_DIR": str(tmp_path), "MOTOR_DIR": str(tmp_path)}
    r = subprocess.run(
        ["sh", "-c", f'. "{VIGIA}"; deploy bot; echo "rc=$?"'],
        capture_output=True, text=True, env=env, timeout=30)
    assert r.returncode == 0, r.stderr
    assert "rc=2" in r.stdout
    assert "sem interromper render" in r.stdout
    assert not log_compose.exists()  # nem build, nem troca
