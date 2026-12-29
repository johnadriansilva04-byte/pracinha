"""29/12/2026: erro/achadinho fora de horario/Oracle nao pingam dono."""
import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from novo import achadinhos, aviso, grade  # noqa: E402


def test_erro_nao_pinga():
    enviados = []
    for fn, args in [
        (aviso.avisar_falha, ("publicar", "guerra-2026-12-30-1930",
                              "'NoneType' object is not subscriptable")),
        (aviso.avisar_barrado, ({"serie": "guerra"}, ["motivo"])),
        (aviso.avisar_parcial, ({"canais_ok": []}, ["youtube: x"])),
        (aviso.avisar_recuperado, ("x", "preso")),
        (aviso.avisar_longo_erro, ({"titulo": "t", "erro": "e"},)),
    ]:
        assert fn(*args, enviar=enviados.append) == ("", "")
    assert enviados == []


def test_achadinho_sem_horario_padrao(monkeypatch=None):
    os.environ.pop("ACHADINHO_HORAS", None)
    horas, _ = achadinhos._cfg_achados()
    assert horas == []
    agora = datetime(2026, 12, 29, 10, 35, tzinfo=grade.FUSO)
    assert achadinhos._na_janela(agora) is False


def test_achadinho_janela_autorizada():
    os.environ["ACHADINHO_HORAS"] = "11:30"
    try:
        dentro = datetime(2026, 12, 29, 11, 35, tzinfo=grade.FUSO)
        fora = datetime(2026, 12, 29, 10, 35, tzinfo=grade.FUSO)
        tarde = datetime(2026, 12, 29, 12, 30, tzinfo=grade.FUSO)
        assert achadinhos._na_janela(dentro) is True
        assert achadinhos._na_janela(fora) is False
        assert achadinhos._na_janela(tarde) is False
    finally:
        os.environ.pop("ACHADINHO_HORAS", None)


if __name__ == "__main__":
    test_erro_nao_pinga()
    test_achadinho_sem_horario_padrao()
    test_achadinho_janela_autorizada()
    print("ok")
