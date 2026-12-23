"""Produção travada no motor não pode segurar a publicação do horário.

20/12/2026: ultima_volta parada desde 14:18, Comercial das 15h na
fila atrás de uma produção síncrona com teto de 30 min.
"""
import os
import sys
import threading

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from novo import servidor


class FilaFake:
    def prontos(self):
        return [{"id": "comercial-2026-12-20-1500"}]


class CerebroFake:
    fila = FilaFake()

    def __init__(self):
        self.travado = threading.Event()
        self.entrou = threading.Event()

    def acordar(self, quantidade=1):
        self.entrou.set()
        self.travado.wait(10)  # motor lento/travado
        return []


class PublicadorFake:
    def __init__(self):
        self.publicou = 0

    def publicar_devidos(self):
        self.publicou += 1


def test_publicar_nao_espera_produzir():
    cerebro = CerebroFake()
    publicador = PublicadorFake()
    producao = threading.Thread(
        target=servidor._loop_produzir,
        kwargs={"cerebro": cerebro, "voltas": 1,
                "dormir": lambda s: None},
        daemon=True)
    producao.start()
    assert cerebro.entrou.wait(5)
    # produção segue travada; publicação volta 3x mesmo assim
    servidor._loop_publicar(cerebro, publicador, voltas=3,
                            dormir=lambda s: None)
    assert publicador.publicou == 3
    assert servidor.ESTADO["ultima_volta"]
    assert servidor.ESTADO["fila"] == 1
    cerebro.travado.set()
    producao.join(5)


def test_painel_reaproveita_a_fila_que_o_laco_ja_leu():
    """Abrir o painel não pode pagar outro download do cofre."""
    servidor._FILA_PAINEL.update(quando=0.0, fila=[])
    servidor._loop_publicar(CerebroFake(), PublicadorFake(), voltas=1,
                            dormir=lambda s: None)
    assert servidor._FILA_PAINEL["quando"] > 0
    assert servidor._FILA_PAINEL["fila"] == [
        {"id": "comercial-2026-12-20-1500"}]
