"""A grade não deixa hora torta nem horário vazio."""

from datetime import datetime, timedelta

import pytest

import grade
import posts


@pytest.fixture
def fila(tmp_path, monkeypatch):
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setattr(posts, "PUBLICADOS", tmp_path / "publicados.jsonl")
    return tmp_path


def _entra(quando: str, serie: str = "questao") -> dict:
    return posts.agendar(f"https://x.test/{quando}-{serie}.png", f"texto {quando} {serie}", quando, serie=serie)


def test_arrumar_poe_tudo_nos_horarios_fixos(fila):
    agora = grade._agora()
    _entra((agora + timedelta(days=1)).replace(hour=3, minute=40, second=0, microsecond=0).isoformat(), "questao")
    _entra((agora + timedelta(days=1)).replace(hour=10, minute=45, second=0, microsecond=0).isoformat(), "social")
    _entra((agora + timedelta(days=2)).replace(hour=16, minute=12, second=0, microsecond=0).isoformat(), "reversa")

    resumo = grade.arrumar(3)

    # série sem vaga vai para o próximo horário livre da grade, um episódio por dia
    for item in posts.fila():
        assert (item["quando"] or "")[11:16] in grade.HORARIOS
    assert resumo["sobrando"] == 0


def test_arrumar_nao_mexe_no_post_que_ja_esta_na_hora_da_serie(fila):
    """Post já no horário da série não é empurrado para outro horário."""
    hora, minuto = (int(p) for p in posts._hora_da_serie("cinema").split(":"))
    quando = (grade._agora() + timedelta(days=1)).replace(hour=hora, minute=minuto, second=0, microsecond=0)
    _entra(quando.isoformat(), "cinema")
    _entra((grade._agora() + timedelta(days=1)).replace(hour=14, minute=0, second=0, microsecond=0).isoformat(), "social")

    grade.arrumar(3)

    horas = [(i["quando"] or "")[11:16] for i in posts.fila()]
    assert posts._hora_da_serie("cinema") in horas


def test_arrumar_nao_mexe_no_post_que_vai_sair_agora(fila):
    """O dono mandou publicar agora: a grade não empurra o post para outro horário."""
    agora = grade._agora()
    _entra((agora + timedelta(minutes=30)).isoformat(), "social")
    antes = [item["quando"] for item in posts.fila()]

    grade.arrumar()

    assert [item["quando"] for item in posts.fila()] == antes


def test_arrumar_roda_duas_vezes_e_na_segunda_nao_mexe(fila):
    agora = grade._agora()
    _entra((agora + timedelta(days=1)).replace(hour=3, minute=40, second=0, microsecond=0).isoformat(), "questao")

    grade.arrumar()
    depois = [(item["id"], item["quando"]) for item in posts.fila()]
    segunda = grade.arrumar()

    assert segunda["movidos"] == 0
    assert [(item["id"], item["quando"]) for item in posts.fila()] == depois


def test_buracos_aponta_o_slot_sem_post(fila, monkeypatch):
    cedo = grade._agora().replace(hour=6, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(grade, "_agora", lambda: cedo)
    faltando = grade.buracos(1)
    assert faltando
    assert all(len(item.split()) == 2 for item in faltando)


def test_a_grade_de_hoje_tem_um_horario_por_slot():
    plano = grade.do_dia()
    assert len({i["hora"] for i in plano}) == len(grade.HORARIOS)
    assert len({i["serie"] for i in plano}) == len(grade.HORARIOS)
    assert [i["serie"] for i in plano if i["hora"] == "21:00"] == ["maquinas"]
    for item in plano:
        fixa = posts._hora_da_serie(item["serie"])
        assert item["hora"] == (fixa or item["hora"])


def test_o_tique_nao_monta_post_por_cima_do_horario_cheio(fila, monkeypatch):
    import asyncio

    import app as app_module

    agora = posts._agora().replace(hour=1, minute=0, second=0, microsecond=0)
    monkeypatch.setattr(posts, "_agora", lambda: agora)
    hora, minuto = (int(p) for p in posts._hora_da_serie("cinema").split(":"))
    cheio = agora.replace(hour=hora, minute=minuto)
    _entra(cheio.isoformat(), "cinema")
    monkeypatch.setattr(
        app_module.arco,
        "slots",
        lambda dia=None: [{"hora": cheio.strftime("%H:%M"), "serie": "cinema"}],
    )
    monkeypatch.setattr(app_module.arco, "na_janela", lambda hora, agora=None: True)
    feito = {}

    async def nao_devia(serie, hora):
        feito["chamou"] = True

    async def nada():
        return None

    monkeypatch.setattr(app_module, "_questao_do_dia", nao_devia)
    monkeypatch.setattr(app_module.presenca, "checar", nada)
    monkeypatch.setattr(app_module, "_acordar_cortes", nada)
    monkeypatch.setattr(app_module, "_processar_posts", nada)
    monkeypatch.setattr(app_module, "_encher_buracos", nada)
    monkeypatch.setattr(app_module, "_disparar_producao", lambda: True)
    monkeypatch.setattr(app_module.emergencia, "deve_publicar", lambda: False)

    asyncio.run(app_module._tique())

    assert not feito


def test_slot_e_montado_adiantado_e_com_atraso_curto():
    """O despertador atrasa: montar só na janela de 30 min deixava o dia vazio."""
    import app as app_module

    agora = posts._agora().replace(hour=9, minute=0, second=0, microsecond=0)
    assert app_module._hora_de_montar("12:00", agora)
    assert app_module._hora_de_montar("07:00", agora)
    assert not app_module._hora_de_montar("21:00", agora)
    assert not app_module._hora_de_montar("02:00", agora)
    assert not app_module._hora_de_montar("hora errada", agora)


def test_defeito_tique_empilhava_tres_tarefas_producao_unica(monkeypatch):
    """19/12: slots+buracos+puxar competindo pelos locks, retorno descartado."""
    import asyncio
    import app as app_module

    chamadas = []
    async def puxar_falso():
        chamadas.append(1)
        await asyncio.sleep(0.05)
        return {"ok": True, "produzidos": 0, "motivo": "folga da esteira"}
    monkeypatch.setattr(app_module.estoque, "puxar", puxar_falso)
    monkeypatch.setattr(app_module.ausencia, "ativa", lambda: False)
    app_module._PRODUCAO = None

    async def cenario():
        assert app_module._disparar_producao() is True
        assert app_module._disparar_producao() is False  # não empilha
        await app_module._PRODUCAO
        assert app_module._disparar_producao() is True  # liberou, pode de novo
        await app_module._PRODUCAO

    asyncio.run(cenario())
    assert len(chamadas) == 2
