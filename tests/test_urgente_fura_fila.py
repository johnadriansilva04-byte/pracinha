# Urgente fura grade e pausa resto (dono 29/12)
import inspect
from novo import programados, manual
def test_urgente_existe():
    assert hasattr(programados.Programados, "adicionar_urgente")
    assert "urgente" in inspect.signature(manual.produzir_pedido).parameters
