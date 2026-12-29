from datetime import datetime
from novo import grade

def test_velho_grade_anterior_nao_publica():
    item={"serie":"comercial","quando":"2026-12-27T09:00:00-03:00"}
    assert grade.pode_publicar(item, datetime(2026,12,29,18,28,tzinfo=grade.FUSO)) is False

def test_na_janela_da_vaga_publica():
    item={"serie":"maquinas","quando":"2026-12-29T19:30:00-03:00"}
    assert grade.pode_publicar(item, datetime(2026,12,29,19,35,tzinfo=grade.FUSO)) is True
    assert grade.pode_publicar(item, datetime(2026,12,29,20,0,tzinfo=grade.FUSO)) is False

def test_urgente_autorizado_fora_grade():
    item={"serie":"guerra","quando":"2026-12-29T11:30:00-03:00","urgente":True}
    assert grade.pode_publicar(item, datetime(2026,12,29,11,40,tzinfo=grade.FUSO)) is True
