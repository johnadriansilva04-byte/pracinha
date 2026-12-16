import pytest

import arco
import eugenia
import presenca
import series


@pytest.fixture(autouse=True)
def estado_em_temporario(tmp_path, monkeypatch):
    monkeypatch.setattr(eugenia, "ARQUIVO", tmp_path / "eugenia.json")


@pytest.fixture
def acervo(monkeypatch):
    itens = [
        {
            "nome": "_decisao_ocr.txt",
            "data": "2026-11-11",
            "texto": "A decisao declarou rescindido o acordo de nao persecucao penal firmado com o MPF. "
            "O juizo registrou que a execucao andou mais de um ano antes da rescisao.",
        },
        {
            "nome": "_oficio_txt.txt",
            "data": "2026-10-06",
            "texto": "A Defensoria Publica da Uniao requereu a intimacao urgente sobre a rescisao do acordo, "
            "com pedido de documentos e prazo para manifestacao.",
        },
    ]
    monkeypatch.setattr(eugenia, "_documentos", lambda: itens)
    return itens


def test_serie_tem_horario_proprio_e_entra_na_grade():
    assert "eugenia" in series.ORDEM
    assert series.dados("eugenia")["horario"] == eugenia.HORARIO
    grade = arco.slots()
    assert "eugenia" in [s["serie"] for s in grade]
    eugenia_na_grade = [s for s in grade if s["serie"] == "eugenia"]
    assert eugenia_na_grade[0]["hora"] == eugenia.HORARIO


def test_na_ausencia_a_serie_assume_a_grade(monkeypatch):
    monkeypatch.setattr(presenca, "estado", lambda: {"estado": presenca.AUSENTE})
    grade = arco.slots()
    assert {s["serie"] for s in grade} == {"eugenia"}
    assert len(grade) == len(eugenia.HORARIOS_DE_AUSENCIA)
    assert len(grade) >= 4


def test_quando_o_doutor_retorna_a_grade_volta(monkeypatch):
    monkeypatch.setattr(presenca, "estado", lambda: {"estado": presenca.AUSENTE})
    assert {s["serie"] for s in arco.slots()} == {"eugenia"}

    monkeypatch.setattr(presenca, "estado", lambda: {"estado": presenca.PRESENTE})
    voltou = {s["serie"] for s in arco.slots()}
    assert "eugenia" in voltou
    assert "questao" in voltou and "cinema" in voltou


def test_episodio_cita_documento_e_data(acervo):
    peca = eugenia.post_do_slot()
    assert peca["documentos"]
    assert peca["documentos"][0] in peca["legenda"]
    assert "11/11/2026" in peca["legenda"] or "06/10/2026" in peca["legenda"]
    assert "Temporada 1, episódio 1" in peca["legenda"]


def test_sem_documento_nao_afirma_fato(monkeypatch):
    monkeypatch.setattr(eugenia, "_documentos", lambda: [])
    peca = eugenia.post_do_slot()
    assert peca["documentos"] == []
    assert "não está disponível" in peca["legenda"]
    assert "“" not in peca["legenda"]


def test_legenda_nunca_passa_do_limite(acervo):
    peca = eugenia.post_do_slot()
    assert len(peca["legenda"]) <= eugenia.LIMITE_DO_TEXTO
    assert "Pergunta do episódio" in peca["legenda"]


def test_temporada_1_vira_temporada_2_no_fim(acervo):
    dados = eugenia.estado()
    dados["temporada"] = 1
    dados["episodio"] = len(eugenia.ETAPAS_DA_HISTORIA)
    eugenia._gravar(dados)
    proximo = eugenia.proximo_episodio()
    assert proximo["temporada"] == 2
    assert proximo["episodio"] == 1


def test_temporada_2_vira_temporada_3_no_fim(acervo):
    dados = eugenia.estado()
    dados["temporada"] = 2
    dados["episodio"] = len(eugenia.EIXOS_DA_AUDITORIA)
    eugenia._gravar(dados)
    proximo = eugenia.proximo_episodio()
    assert proximo["temporada"] == 3
    assert proximo["episodio"] == 1


def test_publicar_slot_guarda_historico_e_nao_repete_o_horario(acervo, monkeypatch):
    import questao

    monkeypatch.setattr(questao, "_card", lambda *a, **k: b"png")
    monkeypatch.setattr(questao, "_subir", lambda png: "https://exemplo.supabase.co/manual/eugenia.png")

    primeiro = eugenia.publicar_slot("13:00")
    assert primeiro and primeiro["episodio"] == 1
    assert eugenia.publicar_slot("13:00") is None

    dados = eugenia.estado()
    assert dados["episodio"] == 1
    assert dados["historico"][-1]["documentos"] == primeiro["documentos"]
    assert dados["historico"][-1]["quando"]
    assert dados["usados"]


def test_relato_do_publico_entra_como_nao_verificado():
    item = eugenia.registrar_relato("vi o processo no diário oficial", autor="pesquisador")
    assert item["verificado"] is False
    assert eugenia.resumo()["relatos"] == 1


def test_resumo_mostra_onde_a_investigacao_esta(acervo):
    r = eugenia.resumo()
    assert r["serie"] == "eugenia"
    assert r["temporada"] == 1
    assert r["proximo"]["episodio"] == 1
    assert r["documentos_no_acervo"] == 2


def test_legenda_termina_pedindo_a_palavra(acervo):
    import posts

    peca = eugenia.post_do_slot()
    final = posts._com_rodape(peca["legenda"], "eugenia")
    assert "EUGENIA" in final
