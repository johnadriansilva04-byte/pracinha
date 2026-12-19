"""Traiva: dedup por similaridade e legenda reserva.

Riscos do HANDOFF: dedup era só literal (paráfrase do mesmo assunto passava)
e, sem legenda do modelo, o post saía só com a pergunta crua. Estes testes
trancam os dois consertos: paráfrase é barrada, assunto diferente passa, e a
legenda reserva monta caso + pergunta + um CTA só.
"""

import asyncio

import pytest

import aprendizado
import posts
import questao
import similaridade

CTA = "Comenta a palavra GOLPE que eu te mando o resto no direct."


def test_parafrase_e_mesmo_assunto_e_assunto_diferente_passa():
    manchete = "Banco Central anuncia nova regra do Pix para combater golpes"
    parafrase = "Nova regra do Pix é anunciada pelo Banco Central contra golpes"
    diferente = "Pix bate recorde de transações no fim de semana"
    assert similaridade.mesmo_assunto(manchete, parafrase)
    assert not similaridade.mesmo_assunto(manchete, diferente)
    # acento, plural e ordem não salvam a cópia
    assert similaridade.mesmo_assunto(
        "Golpe do PIX cresce no fim de ano", "Cresce o golpe via Pix no fim do ano"
    )
    # texto curto demais não barra por similaridade: quem decide é o literal
    assert not similaridade.mesmo_assunto("Pix novo", "Novo Pix")


def test_noticia_parafraseada_de_outro_portal_nao_volta(monkeypatch):
    monkeypatch.setattr(
        questao,
        "_memoria",
        lambda: {
            "links": ["https://a.test/1"],
            "titulos": ["Banco Central anuncia nova regra do Pix para combater golpes"],
        },
    )
    monkeypatch.setattr(
        questao,
        "_noticias",
        lambda: [
            {
                "fonte": "Outro portal",
                "titulo": "Nova regra do Pix é anunciada pelo Banco Central contra golpes",
                "link": "https://b.test/2",
                "resumo": "segurança do Pix",
            },
            {
                "fonte": "Outro portal",
                "titulo": "Vazamento de dados expõe clientes de aplicativo de banco",
                "link": "https://b.test/3",
                "resumo": "privacidade",
            },
        ],
    )
    escolhida = questao._escolher_noticia()
    assert escolhida["link"] == "https://b.test/3"


def test_marcar_usado_guarda_o_titulo_para_o_dedup(monkeypatch):
    guardado = {}
    monkeypatch.setattr(questao, "_memoria", lambda: {})
    monkeypatch.setattr(questao, "_guardar_memoria", guardado.update)
    questao._marcar_usado("https://a.test/1", "Golpe do Pix cresce no fim de ano")
    assert guardado["links"] == ["https://a.test/1"]
    assert guardado["titulos"] == ["Golpe do Pix cresce no fim de ano"]


def test_legenda_parafraseada_nao_entra_duas_vezes_na_fila(tmp_path, monkeypatch):
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setattr(posts, "PUBLICADOS", tmp_path / "publicados.jsonl")
    monkeypatch.setattr(posts, "_ler_de", lambda objeto, arquivo: posts._ler_local(arquivo))

    posts.agendar(
        "https://x/1.png",
        "O pracinha brasileiro lutou na Itália em 1944 e voltou para casa sem reconhecimento.",
        serie="cinema",
    )
    with pytest.raises(ValueError, match="já"):
        posts.agendar(
            "https://x/2.png",
            "Em 1944, o pracinha do Brasil lutou na Itália e retornou para casa "
            "sem reconhecimento nenhum.",
            serie="brasil",
        )
    # assunto diferente, mesmo com o rodapé da série, entra normalmente
    item = posts.agendar(
        "https://x/3.png",
        "A orquídea rara floresceu no jardim botânico depois de dez anos de espera.",
        serie="guerra",
    )
    assert item["status"] == "fila"


def test_frase_parafraseada_sai_da_legenda():
    legenda = (
        "O pracinha lutou na Itália em 1944 e voltou sem reconhecimento. "
        "Em 1944 o pracinha lutou na Itália e voltou sem reconhecimento nenhum. "
        "A família guardou as cartas por décadas."
    )
    limpa = posts._sem_repeticao(legenda)
    assert limpa.count("reconhecimento") == 1
    assert "cartas" in limpa


def test_pauta_de_comentario_parafraseado_nao_repete():
    comentarios = [
        {"texto": "faz um vídeo sobre o registro civil do pai"},
        {"texto": "faz vídeo do registro civil do pai por favor"},
        {"texto": "explica melhor a eugenia burocrática?"},
    ]
    pautas = aprendizado.pauta_dos_comentarios(comentarios)
    assert len(pautas) == 2


def test_legenda_reserva_monta_caso_pergunta_e_um_cta():
    texto = {
        "pergunta": "Quem vai responder quando o golpe do Pix bater na sua porta?",
        "legenda": "",
        "fato": "",
        "dica": "",
        "historia": [
            "O golpe do Pix fez 12 mil vítimas só no primeiro semestre do ano.",
            "O banco negou o reembolso alegando que a vítima autorizou a transferência.",
            "A regra nova obriga o banco a travar a conta suspeita em 30 minutos.",
        ],
    }
    legenda = questao._legenda_reserva(texto, CTA)
    assert legenda != texto["pergunta"]
    assert "12 mil vítimas" in legenda
    assert texto["pergunta"] in legenda
    assert legenda.count("Comenta a palavra") == 1
    assert legenda.index("12 mil") < legenda.index(texto["pergunta"]) < legenda.index(CTA)


def test_legenda_reserva_sem_historia_usa_fato_e_dica():
    texto = {
        "pergunta": "Você vai conferir o documento antes de assinar?",
        "legenda": "",
        "fato": "O cartório trocou o nome do pai no registro em 1978.",
        "dica": "Confira a certidão inteira, não só o resumo.",
        "historia": [],
    }
    legenda = questao._legenda_reserva(texto, CTA)
    assert "1978" in legenda and "certidão inteira" in legenda
    assert legenda.count("Comenta a palavra") == 1


def test_legenda_reserva_nunca_e_so_a_pergunta_crua():
    legenda = questao._legenda_reserva({"pergunta": "Vale a pena confiar?"})
    assert legenda != "Vale a pena confiar?"
    assert "Vale a pena confiar?" in legenda


def test_sem_legenda_do_modelo_o_post_sai_com_legenda_reserva(monkeypatch):
    async def falso_formular(noticia, serie="questao", hora=""):
        return {
            "pergunta": "Quem vai responder quando o golpe bater na sua porta?",
            "legenda": "",
            "fato": "",
            "dica": "",
            "historia": [
                "O golpe fez 12 mil vítimas só no primeiro semestre do ano.",
                "O banco negou o reembolso de quem autorizou a transferência.",
            ],
        }

    marcados = []
    monkeypatch.setattr(
        questao,
        "_escolher_noticia",
        lambda: {"fonte": "X", "titulo": "Golpe do Pix cresce", "link": "https://x.test/n", "resumo": "r"},
    )
    monkeypatch.setattr(questao, "_formular", falso_formular)
    monkeypatch.setattr(questao, "_subir", lambda *a, **k: "https://x.test/card.png")
    monkeypatch.setattr(questao, "_marcar_usado", lambda link, titulo="": marcados.append((link, titulo)))

    pronto = asyncio.run(questao.gerar(serie="social"))
    assert "12 mil vítimas" in pronto["legenda"]
    assert pronto["pergunta"] in pronto["legenda"]
    assert pronto["legenda"].count("Comenta a palavra") == 1
    assert marcados == [("https://x.test/n", "Golpe do Pix cresce")]
