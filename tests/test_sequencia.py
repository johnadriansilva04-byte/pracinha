import json
from pathlib import Path
from novo import roteiros, sequencia

def test_ordem_grade_brasil_primeiro():
    assert sequencia.ORDEM == ["ciencia","personagens","guerra","comercial",
                               "maquinas","brasil"]

def test_mestre_brasil_3min_5_partes():
    raiz = Path(__file__).resolve().parent.parent / "series/brasil/roteiros"
    partes = [json.loads(a.read_text()) for a in sorted(raiz.glob("01*.json"))]
    mestre = sequencia.validar_mestre(partes, roteiros.aprovar)
    assert mestre["aprovado"] and 180 <= mestre["duracao_estimada_s"] <= 245
    assert sequencia.proxima_parte(partes, {partes[0]["tema"]})["sequencia"]["parte"] == 2
