import asyncio
from collections import Counter
from datetime import datetime

import pytest

import cofre
import estoque
import grade
import posts

MAPA = {
    "07:00": "brasil",
    "09:00": "questao",
    "15:00": "cinema",
    "18:00": "guerra",
    "02:00": "replica",
}


@pytest.fixture
def ambiente(monkeypatch):
    fila: list[dict] = []
    marca: dict = {}
    monkeypatch.setattr(posts, "fila", lambda: list(fila))
    monkeypatch.setattr(
        posts, "_agora", lambda: datetime(2026, 12, 18, 6, 0, tzinfo=posts.FUSO)
    )
    monkeypatch.setattr(posts, "proximo", lambda: fila[0] if fila else None)
    monkeypatch.setattr(grade, "_MAPA", dict(MAPA))
    monkeypatch.setattr(cofre, "ler", lambda *a, **k: dict(marca))
    monkeypatch.setattr(
        cofre,
        "gravar",
        lambda _c, _o, dados, **k: (marca.clear(), marca.update(dados), True)[-1],
    )
    return fila, marca


def _item(slot, serie=None):
    return {
        "serie": serie or slot["serie"],
        "quando": slot["quando"],
        "imagem": "https://x.test/a.mp4",
        "status": "fila",
    }


def _encher(fila, quantos):
    fila.extend(_item(slot) for slot in estoque.proximos_slots()[:quantos])


def _produtores(monkeypatch, fila, chamadas, falhar_primeira=False):
    """Troca os três fabricantes por um que só ocupa a vaga pedida."""
    import comercial
    import eugenia
    import questao

    def registrar(serie, hora, quando):
        chamadas.append((serie, hora, quando))
        if falhar_primeira and len(chamadas) == 1:
            raise RuntimeError("o modelo não devolveu episódio")
        fila.append(_item({"serie": serie, "quando": quando}))
        return {"serie": serie, "quando": quando}

    async def do_dia(serie="questao", hora=None, quando=None):
        return registrar(serie, hora, quando)

    async def do_comercial(hora, quando=None):
        return registrar("comercial", hora, quando)

    def publicar_slot(hora, quando=None):
        return registrar("eugenia", hora, quando)

    monkeypatch.setattr(questao, "do_dia", do_dia)
    monkeypatch.setattr(comercial, "do_comercial", do_comercial)
    monkeypatch.setattr(eugenia, "publicar_slot", publicar_slot)


def test_vinte_e_cinco_vagas_divididas_pelos_horarios_fixos(ambiente):
    slots = estoque.proximos_slots()

    assert len(slots) == 25
    assert [s["quando"] for s in slots] == sorted(s["quando"] for s in slots)
    # três dias de grade e a primeira vaga do quarto: cada horário tem 3 ou 4
    por_hora = Counter(s["hora"] for s in slots)
    assert set(por_hora) == set(grade.HORARIOS)
    assert sorted(por_hora.values()) == [3, 3, 3, 3, 3, 3, 3, 4]
    # a série de um horário é sempre a mesma nas 25 vagas
    for hora in grade.HORARIOS:
        assert len({s["serie"] for s in slots if s["hora"] == hora}) == 1


def test_conta_so_publicacao_na_vaga_certa(ambiente):
    fila, _ = ambiente
    slots = estoque.proximos_slots()
    fila.append(_item(slots[0]))
    fila.append(_item(slots[1], serie="social"))  # série errada no horário
    fila.append(
        {
            "serie": slots[2]["serie"],
            "quando": "2026-12-20T10:00:00-03:00",  # fora da grade
            "imagem": "https://x.test/a.mp4",
            "status": "fila",
        }
    )

    assert len(estoque.prontos()) == 1
    assert len(estoque.prontos(slots[0]["serie"])) == 1
    # vaga ocupada pela série errada não é vaga vazia: quem endireita é a grade
    assert estoque.faltantes()[0] == slots[2]


def test_nivel_e_alvo_das_vinte_e_cinco(ambiente):
    fila, _ = ambiente
    _encher(fila, 25)

    geral = estoque.nivel()
    assert geral["prontos"] == geral["alvo"] == 25
    assert geral["estado"] == "cheio"
    for serie in {s["serie"] for s in estoque.proximos_slots()}:
        nivel = estoque.nivel(serie)
        assert nivel["prontos"] == nivel["alvo"] == estoque.alvo(serie)
        assert nivel["estado"] == "cheio"


def test_esteira_descansa_acima_da_reserva_e_repone_em_oito(ambiente, monkeypatch):
    fila, marca = ambiente
    chamadas = []
    _produtores(monkeypatch, fila, chamadas)
    _encher(fila, 24)
    marca["repondo"] = False

    descansando = asyncio.run(estoque.puxar())
    assert descansando["produzidos"] == 0
    assert "reposição só ao cair para 8" in descansando["motivo"]
    assert chamadas == []

    fila[:] = fila[:8]
    repondo = asyncio.run(estoque.puxar())
    assert repondo["produzidos"] == 1
    assert marca["repondo"] is True
    assert chamadas[0][0] == estoque.proximos_slots()[8]["serie"]


def test_esteira_produz_um_por_vez_e_respeita_a_folga(ambiente, monkeypatch):
    fila, marca = ambiente
    monkeypatch.setattr(estoque, "FOLGA", 600)
    chamadas = []
    _produtores(monkeypatch, fila, chamadas)

    primeiro = asyncio.run(estoque.puxar())
    assert primeiro["produzidos"] == 1
    assert len(chamadas) == 1
    assert chamadas[0] == (
        estoque.proximos_slots()[0]["serie"],
        estoque.proximos_slots()[0]["hora"],
        estoque.proximos_slots()[0]["quando"],
    )

    segundo = asyncio.run(estoque.puxar())
    assert segundo["produzidos"] == 0
    assert segundo["motivo"].startswith("folga da esteira")
    assert len(chamadas) == 1
    assert marca  # a produção ficou marcada


def test_primeira_vaga_vazia_vai_primeiro(ambiente):
    fila, _ = ambiente
    _encher(fila, 1)

    assert estoque.proxima_serie() == estoque.proximos_slots()[1]["serie"]


def test_temporada_acabada_nao_fecha_o_horario(ambiente, monkeypatch):
    import temporada

    monkeypatch.setattr(temporada, "acabou", lambda serie: True)
    abertas = []
    monkeypatch.setattr(
        temporada, "definir_total", lambda serie, quantos: abertas.append((serie, quantos))
    )

    assert estoque._aberta("maquinas") is True
    assert abertas == [("maquinas", 0)]
    # cinema acabou a temporada, mas o horário continua dele: a próxima
    # temporada abre no mesmo slot, sem deixar a vaga vazia
    assert estoque._aberta("cinema") is True


def test_esteira_segue_quando_uma_serie_falha(ambiente, monkeypatch):
    fila, _ = ambiente
    # longe da próxima vaga (>2h): falhar uma não trava as demais
    monkeypatch.setattr(
        posts, "_agora", lambda: datetime(2026, 12, 18, 3, 0, tzinfo=posts.FUSO)
    )
    chamadas = []
    _produtores(monkeypatch, fila, chamadas, falhar_primeira=True)

    resultado = asyncio.run(estoque.puxar())
    assert resultado["produzidos"] == 1
    assert len(chamadas) == 2
    assert chamadas[0] != chamadas[1]


def test_vaga_mais_proxima_tem_prioridade_sobre_dia_distante(ambiente, monkeypatch):
    """Meia-noite vazia hoje manda: nada de fabricar daqui a 3 dias antes."""
    fila, _ = ambiente
    chamadas = []
    _produtores(monkeypatch, fila, chamadas)
    resultado = asyncio.run(estoque.puxar())
    primeira = estoque.proximos_slots()[0]
    assert resultado["produzidos"] == 1
    assert chamadas[0][2] == primeira["quando"]


def test_vaga_urgente_que_falha_nao_pula_pra_dia_distante(ambiente, monkeypatch):
    fila, _ = ambiente
    # relógio a 20 min da meia-noite: a vaga urgente é a Eugenia das 00:00
    monkeypatch.setattr(
        posts, "_agora", lambda: datetime(2026, 12, 18, 23, 40, tzinfo=posts.FUSO)
    )
    chamadas = []
    _produtores(monkeypatch, fila, chamadas, falhar_primeira=True)
    resultado = asyncio.run(estoque.puxar())
    assert resultado["produzidos"] == 0
    assert "vaga urgente" in resultado["motivo"]
    assert len(chamadas) == 1  # não fabricou nenhuma vaga distante
    assert chamadas[0][0] == "eugenia"


def test_cofre_cheio_abre_espaco_em_vez_de_travar_a_esteira(ambiente, monkeypatch):
    """19/12: cofre a 1109 MB recusava produzir e nada chamava a limpeza."""
    import nuvem

    fila, _ = ambiente
    fila.append(
        {
            "serie": "replica",
            "quando": estoque.proximos_slots()[-1]["quando"],
            "imagem": "https://x.test/protegido.mp4",
            "capa": "https://x.test/capa.jpg",
            "status": "fila",
        }
    )
    estado = {"cheio": True, "protegidos": None}

    def abrir_espaco(mb=0, protegidos=None):
        estado["protegidos"] = protegidos
        estado["cheio"] = False
        return 800.0

    monkeypatch.setattr(estoque, "_cofre_cheio", lambda: estado["cheio"])
    monkeypatch.setattr(nuvem, "abrir_espaco", abrir_espaco)
    chamadas = []
    _produtores(monkeypatch, fila, chamadas)

    resultado = asyncio.run(estoque.puxar())

    assert resultado["produzidos"] == 1
    assert estado["protegidos"] == {"protegido.mp4", "capa.jpg"}


def test_defeito_puxar_descartado_esteira_nunca_cala_motivo(ambiente, monkeypatch, capsys):
    """19/12: retorno de puxar() descartado, fila 0/25, nenhum motivo no log/painel."""
    fila, marca = ambiente
    chamadas = []
    _produtores(monkeypatch, fila, chamadas)
    monkeypatch.setattr(estoque, "FOLGA", 600)
    marca["ultimo"] = str(__import__("time").time())
    resultado = asyncio.run(estoque.puxar())
    assert resultado["produzidos"] == 0 and "folga" in resultado["motivo"]
    assert estoque.ESTADO["motivo"] == resultado["motivo"]
    saida = capsys.readouterr().out
    assert "[esteira]" in saida and "folga" in saida


def test_defeito_todas_as_vagas_falham_motivo_nao_e_nenhuma_vaga_vazia(ambiente, monkeypatch):
    """Antes: tudo falhava e o motivo dizia 'nenhuma vaga vazia' — mentira."""
    fila, _ = ambiente
    monkeypatch.setattr(posts, "_agora", lambda: datetime(2026, 12, 18, 3, 0, tzinfo=posts.FUSO))
    import questao, comercial, eugenia
    async def falha(*a, **k):
        raise RuntimeError("motor caiu")
    monkeypatch.setattr(questao, "do_dia", falha)
    monkeypatch.setattr(comercial, "do_comercial", falha)
    monkeypatch.setattr(eugenia, "publicar_slot", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("motor caiu")))
    resultado = asyncio.run(estoque.puxar())
    assert resultado["produzidos"] == 0
    assert "nenhuma vaga saiu" in resultado["motivo"] and "motor caiu" in resultado["motivo"]
    assert estoque.ESTADO["etapa"] == "erro"


def test_defeito_producoes_empilhadas_uma_por_vez(ambiente, monkeypatch):
    """Chamada com produção em curso não empilha: registra e sai na hora."""
    fila, _ = ambiente
    chamadas = []
    _produtores(monkeypatch, fila, chamadas)
    estoque._PRODUZINDO = True
    try:
        resultado = asyncio.run(estoque.puxar())
    finally:
        estoque._PRODUZINDO = False
    assert resultado["produzidos"] == 0 and "não empilho" in resultado["motivo"]
    assert chamadas == []


def test_defeito_volta_para_no_teto_de_falhas(ambiente, monkeypatch):
    """Sem teto, uma volta tentava as 25 vagas por horas e a próxima
    volta nunca chegava para recolher corte pronto/vaga mais próxima."""
    fila, _ = ambiente
    monkeypatch.setattr(posts, "_agora", lambda: datetime(2026, 12, 18, 3, 0, tzinfo=posts.FUSO))
    import questao, comercial, eugenia
    chamadas = []
    async def falha(*a, **k):
        chamadas.append(1)
        raise RuntimeError("motor caiu")
    monkeypatch.setattr(questao, "do_dia", falha)
    monkeypatch.setattr(comercial, "do_comercial", falha)
    monkeypatch.setattr(eugenia, "publicar_slot", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("motor caiu")))
    resultado = asyncio.run(estoque.puxar())
    assert resultado["produzidos"] == 0
    assert len(chamadas) <= 3
    assert "teto de 3 falhas" in resultado["motivo"]


def test_motivo_e_tique_ficam_no_cofre(ambiente, monkeypatch):
    """19/12/2026: esteira parou e de fora só havia repondo=true e o
    último sucesso — motivo e heartbeat têm que morar no esteira.json."""
    fila, marca = ambiente
    marca["ultimo"] = "123"
    marca["repondo"] = True
    # thread de persistência roda na hora no teste
    monkeypatch.setattr(estoque, "_persistir_async", estoque._persistir)

    estoque._registrar("folga da esteira: faltam 9min", etapa="aguardando")
    assert marca["estado"]["motivo"] == "folga da esteira: faltam 9min"
    assert marca["ultimo"] == "123" and marca["repondo"] is True

    estoque.registrar_tique(False, {"prontos": 1, "teto": 25, "baixo": True})
    assert marca["tique"]["producao_auto"] is False
    assert marca["tique"]["prontos"] == 1
    assert marca["estado"]["etapa"] == "desligada"
    assert "PRODUCAO_AUTO=0" in marca["estado"]["motivo"]

