"""Grade fixa: 5 séries, 5 vídeos por dia. Não muda.

7 por dia cansava a audiência e disputava máquina; as janelas fortes
são 9h, 12h, 15h, 18h e 20h. O formato longo do YouTube corre por
conta própria às 19h30 (novo/longo.py)."""
from datetime import datetime, timedelta, timezone

FUSO = timezone(timedelta(hours=-3))

# (id, nome na tela, hora) — ordem do dia
SERIES = [
    ("personagens", "PERSONAGENS", "09:00"),
    ("guerra", "GUERRA", "12:00"),
    ("comercial", "COMERCIAL", "15:00"),
    ("memes", "MEMES", "18:00"),
    ("leis", "LEIS DA PROGRAMAÇÃO", "20:00"),
]
NOME = {s: n for s, n, _ in SERIES}
HORA = {s: h for s, _, h in SERIES}


def vagas(agora: datetime, dias=4):
    """Vagas futuras em ordem, vaga mais próxima primeiro."""
    saida = []
    for d in range(dias):
        dia = (agora + timedelta(days=d)).date()
        for serie, nome, hora in SERIES:
            h, m = map(int, hora.split(":"))
            quando = datetime(dia.year, dia.month, dia.day, h, m, tzinfo=FUSO)
            if quando > agora:
                saida.append({"serie": serie, "nome": nome,
                              "quando": quando.isoformat()})
    return sorted(saida, key=lambda v: v["quando"])


def chave_episodio(serie: str, quando: str) -> str:
    """Chave única e estável do episódio (Lei 1): mesma em toda retentativa."""
    return f"{serie}-{quando[:10]}-{quando[11:16].replace(':', '')}"
