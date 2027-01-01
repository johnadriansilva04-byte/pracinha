"""Legenda única por episódio: roteiro repetido não vira descrição repetida."""
from novo import grade, legenda, trava


def test_mesmo_roteiro_em_dias_diferentes_nao_repete_legenda():
    texto = "Cidade filmada em 1930 e a rua que sumiu. " * 3
    a = legenda.montar("A rua que sumiu", texto, "brasil", "2026-12-25T09:00")
    b = legenda.montar("A rua que sumiu", texto, "brasil", "2026-12-26T09:00")

    assert a != b
    assert trava._hash(a) != trava._hash(b)


def test_selo_leva_serie_e_dia():
    assert "BRASIL" in legenda.selo("brasil", "2026-12-25T09:00")
    assert "25/12" in legenda.selo("brasil", "2026-12-25T09:00")
    assert "09h" in legenda.selo("brasil", "2026-12-25T09:00")


def test_selo_sem_data_nao_quebra():
    assert legenda.selo("guerra", "") == "Pracinha · GUERRA"


def test_legenda_mantem_tema_fala_e_hashtags():
    texto = "Comenta a palavra ATAQUE que eu te mando o resto no direct."
    pronta = legenda.montar("A ponte de 1944", texto, "guerra", "2026-12-25T18:00")

    linhas = pronta.split("\n")
    assert linhas[0] == "A ponte de 1944"
    assert "palavra MUNDO" in pronta and "ATAQUE" not in pronta
    tags = pronta.rstrip().split("\n\n")[-1].split()
    assert 3 <= len(tags) <= 5
    assert tags[-1] == "#pracinha"
    assert any(t in legenda.ALCANCE for t in tags)
    assert "#historia" in tags


def test_trava_ainda_barra_legenda_identica():
    """O selo evita a repetição; a trava segue de guarda pra mesma vaga."""
    quando = "2026-12-25T09:00"
    texto = "Corpo do episódio com vinte palavras ou mais pra passar. " * 3
    pronta = legenda.montar("A rua que sumiu", texto, "brasil", quando)
    item = {"id": "x", "tema": "A rua que sumiu", "legenda": pronta,
            "video": "v.mp4"}

    motivos = trava.conferir(item, [{"legenda": pronta, "video": "outro.mp4",
                                     "tema": "outro"}], [])

    assert any("descricao repetida" in m for m in motivos)


def test_nome_da_serie_vem_da_grade():
    for serie in grade.FILA:
        assert grade.NOME[serie] in legenda.selo(serie, "2026-12-25T09:00")


def test_hashtags_alcance_e_nicho_sem_spam():
    for serie in grade.FILA:
        tags = legenda.hashtags(serie, "2026-12-28T08:00:00-03:00")
        assert 3 <= len(tags) <= 5
        assert sum(t in legenda.ALCANCE for t in tags) == 2
        assert tags[-1] == "#pracinha"


def test_com_hashtags_na_legenda_da_fila_sem_duplicar():
    antiga = "Landell\n\ncorpo\n\n#personagens #pracinha"
    nova = legenda.com_hashtags(antiga, "personagens",
                                 "2026-12-28T15:00:00-03:00")
    tags = nova.rstrip().split("\n\n")[-1].split()
    assert 3 <= len(tags) <= 5
    assert any(t in legenda.ALCANCE for t in tags)
    assert "#historia" in tags and "#curiosidades" in tags
    assert legenda.com_hashtags(nova, "personagens",
                                 "2026-12-28T15:00:00-03:00") == nova
