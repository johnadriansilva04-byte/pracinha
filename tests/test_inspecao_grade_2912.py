from datetime import datetime
from novo import grade

AGORA = datetime(2026, 12, 29, 19, 10, tzinfo=grade.FUSO)

def _i(serie, quando, status="pronto", tema="Tema"):
    return {"id": grade.chave_episodio(serie, quando), "serie": serie,
            "quando": quando, "status": status,
            "roteiro": {"tema": tema}, "tema": tema}

def test_resto_grade_velha_apaga_so_fica_grade_atual():
    itens = [_i("comercial", "2026-12-27T20:00:00-03:00"),
             _i("ciencia", "2026-12-27T18:00:00-03:00", "producao"),
             _i("comercial", "2026-12-29T11:30:00-03:00"),
             _i("maquinas", "2026-12-29T19:30:00-03:00"),
             _i("brasil", "2026-12-26T12:00:00-03:00", "produzido")]
    grade.remapear(itens, AGORA, grade.STATUS_VIVOS)
    # Ordem do dono 29/12: apague tudo, so uma fila limpa.
    # Resto velho/produzido passado some da lista; acervo
    # publicado e outro arquivo, nao tocado.
    assert [(i["id"], i["status"]) for i in itens] == [
        ("maquinas-2026-12-29-1930", "pronto")]

def test_publicado_bloqueia_copia_e_tema_reescrito():
    pub = _i("guerra", "2026-12-30T19:30:00-03:00", "publicado",
             "URGENTE: Cuba bombardeada, defesa ou força antes da prova?")
    pub["recibos"] = {"youtube": "x"}
    itens = [_i("guerra", "2026-12-30T19:30:00-03:00", tema=pub["tema"]),
             _i("guerra", "2027-01-11T19:30:00-03:00",
                tema="Cuba bombardeada: defesa preventiva ou força antes da prova?")]
    grade.remapear(itens, AGORA, grade.STATUS_VIVOS, guardioes_ext=[pub])
    assert itens == []  # copias apagadas, publicado intacto
