import asyncio
import time
import io

import httpx
from datetime import datetime

import pytest
from fastapi.testclient import TestClient
from PIL import Image

import app as app_module
import posts
import questao
from test_automacao import client  # noqa: F401  (fixture compartilhada)

RSS = """<?xml version="1.0"?><rss><channel>
<item><title>Golpe do PIX cresce no fim de ano</title><link>https://exemplo.test/a</link><description>fraude em banco</description></item>
<item><title>Vazamento de dados expõe clientes</title><link>https://exemplo.test/b</link><description>privacidade em risco</description></item>
</channel></rss>"""


@pytest.fixture
def sem_rede(monkeypatch):
    def falso_get(url, *a, **k):
        return httpx.Response(200, content=RSS.encode(), request=httpx.Request("GET", url))

    monkeypatch.setattr(questao.httpx, "get", falso_get)
    monkeypatch.setattr(questao.httpx, "post", lambda *a, **k: httpx.Response(200, json={}))


def test_le_manchetes_dos_feeds(sem_rede):
    noticias = questao._noticias()
    assert {n["link"] for n in noticias} == {"https://exemplo.test/a", "https://exemplo.test/b"}
    assert noticias[0]["fonte"] in {nome for nome, _ in questao.FONTES}


def test_so_aceita_manchete_de_tecnologia_e_seguranca(sem_rede, monkeypatch):
    monkeypatch.setattr(
        questao.httpx,
        "get",
        lambda url, *a, **k: httpx.Response(
            200,
            content=b"<rss><channel><item><title>Time vence o classico</title>"
            b"<link>https://exemplo.test/esporte</link></item></channel></rss>",
            request=httpx.Request("GET", url),
        ),
    )
    assert questao._noticias() == []


def test_nao_repete_noticia_ja_usada(sem_rede, monkeypatch):
    monkeypatch.setattr(questao, "_memoria", lambda: {"links": ["https://exemplo.test/a"]})
    escolhida = questao._escolher_noticia()
    assert escolhida["link"] == "https://exemplo.test/b"


def test_sem_noticia_nova_devolve_nada(sem_rede, monkeypatch):
    monkeypatch.setattr(
        questao, "_memoria", lambda: {"links": ["https://exemplo.test/a", "https://exemplo.test/b"]}
    )
    assert questao._escolher_noticia() is None


def test_card_e_quadrado_do_feed():
    png = questao._card("Você trocaria o salário fixo por comissão?")
    imagem = Image.open(io.BytesIO(png))
    assert imagem.size == (questao.LARGURA, questao.ALTURA)
    assert imagem.format == "PNG"


def test_card_encolhe_a_fonte_em_pergunta_longa():
    curta = questao._card("Vale a pena?")
    longa = questao._card(" ".join(["palavra"] * 40))
    assert len(longa) > 0 and len(curta) > 0


def test_quebra_linha_respeita_a_largura():
    from PIL import ImageDraw

    desenho = ImageDraw.Draw(Image.new("RGB", (10, 10)))
    fonte = questao._fonte("DejaVuSans-Bold.ttf", 60)
    linhas = questao._quebrar("uma frase bem comprida para quebrar em varias linhas", fonte, 400, desenho)
    assert len(linhas) > 1
    assert all(desenho.textlength(l, font=fonte) <= 400 for l in linhas)


def test_do_dia_nao_repete_no_mesmo_dia(monkeypatch):
    memoria = {}
    monkeypatch.setattr(questao, "_memoria", lambda: dict(memoria))
    monkeypatch.setattr(questao, "_guardar_memoria", lambda dados: memoria.update(dados))
    chamadas = []

    async def falso_agendar(quando=None, com_video=False, serie="questao", hora=None):
        chamadas.append((quando, com_video))
        alvo = quando or questao.quando_da_serie(serie, hora=hora)
        memoria[f"ultimo_dia:{serie}:{hora or ''}"] = str(alvo)[:10]
        return {"pergunta": "vale?", "post": {"id": "x"}}

    monkeypatch.setattr(questao, "gerar_e_agendar", falso_agendar)
    # o episódio existe na fila: a marca do dia bloqueia repetir
    monkeypatch.setattr(
        posts,
        "listar",
        lambda: [
            {
                "serie": "questao",
                "quando": str(questao.quando_da_serie("questao"))[:16],
                "status": "fila",
            }
        ],
    )
    primeiro = asyncio.run(questao.do_dia())
    segundo = asyncio.run(questao.do_dia())
    assert primeiro and segundo is None
    assert len(chamadas) == 1
    assert chamadas[0][1] is None  # quem decide imagem ou reel é a ficha da série
    marcados = [chave for chave in memoria if chave.startswith("ultimo_dia:questao:")]
    assert marcados and memoria[marcados[0]] == str(chamadas[0][0])[:10]


def test_endpoint_da_questao_exige_login(monkeypatch, tmp_path):
    monkeypatch.setenv("PAINEL_SENHA", "segredo")
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    cliente = TestClient(app_module.app)
    assert cliente.post("/painel/questao").status_code == 403


def test_endpoint_da_questao_agenda(monkeypatch, tmp_path):
    monkeypatch.setenv("PAINEL_SENHA", "segredo")
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")

    async def falso_agendar(quando=None, com_video=False, serie="questao", hora=None):
        item = posts.agendar("https://x.test/q.png", "legenda da questão", quando)
        return {"pergunta": "vale?", "imagem": "https://x.test/q.png", "post": item}

    monkeypatch.setattr(questao, "gerar_e_agendar", falso_agendar)
    cliente = TestClient(app_module.app)
    resposta = cliente.post("/painel/questao?chave=segredo")
    assert resposta.status_code == 200
    assert resposta.json()["ok"] is True
    assert posts.fila()[0]["legenda"] == "legenda da questão"


def test_cada_estilo_desenha_arte_diferente():
    artes = {
        questao._card("Você confere quem pediu o PIX antes de transferir?", estilo=i, edicao=7)
        for i in range(len(questao.ESTILOS))
    }
    assert len(artes) == len(questao.ESTILOS)


def test_cabecalho_mostra_o_episodio():
    assert questao._cabecalho("A questão do dia", 7) == "A QUESTÃO DO DIA · EPISÓDIO 7"


def test_fundo_psicodelico_muda_com_a_semente():
    import fundo

    a = fundo.psicodelico(120, 120, semente=1).tobytes()
    b = fundo.psicodelico(120, 120, semente=2).tobytes()
    assert a != b


def test_series_tem_horario_e_formato_proprios():
    import series

    assert [series.SERIES[n]["horario"] for n in series.ORDEM] == [
        "15:00",
        "07:00",
        "18:00",
        "",
        "",
        "",
        "02:00",
        "00:00",
        "21:00",
    ]
    assert series.SERIES["reversa"]["video"] is True
    assert series.SERIES["social"]["video"] is True
    assert series.SERIES["social"]["kicker"] == "ENGENHARIA SOCIAL"
    assert series.SERIES["reversa"]["kicker"] == "ENGENHARIA REVERSA"


@pytest.fixture
def fila_limpa(tmp_path, monkeypatch):
    monkeypatch.setattr(posts, "ARQUIVO", tmp_path / "posts.jsonl")
    monkeypatch.setattr(posts, "PUBLICADOS", tmp_path / "publicados.jsonl")
    monkeypatch.setenv("POST_HORARIOS", "08:00,12:00,19:00")
    monkeypatch.delenv("SUPABASE_URL", raising=False)
    monkeypatch.delenv("SUPABASE_KEY", raising=False)
    return tmp_path


def test_gerar_e_agendar_guarda_a_serie_e_usa_o_horario_dela(monkeypatch, fila_limpa):
    import series

    async def falso_gerar(com_video=False, serie="questao", hora=""):
        return {"imagem": f"https://x.test/{serie}.png", "legenda": "legenda", "pergunta": "vale?", "serie": serie}

    monkeypatch.setattr(questao, "gerar", falso_gerar)
    monkeypatch.setattr(questao, "_memoria", lambda: {})
    monkeypatch.setattr(questao, "_guardar_memoria", lambda dados: None)
    monkeypatch.setattr(posts, "_agora", lambda: datetime(2026, 12, 16, 9, 0, tzinfo=posts.FUSO))
    pronto = asyncio.run(questao.gerar_e_agendar(serie="brasil"))

    assert pronto["post"]["serie"] == "brasil"
    assert pronto["post"]["quando"].endswith("07:00:00-03:00")
    assert series.SERIES["brasil"]["horario"] in pronto["post"]["quando"]


def test_cada_serie_usa_um_estilo_diferente_no_mesmo_dia(monkeypatch):
    monkeypatch.setattr(questao.posts, "publicados", lambda: [])
    estilos = {questao._estilo_do_dia(nome) for nome in ("questao", "social", "reversa")}
    assert len(estilos) == 3


def test_painel_entrega_todas_as_series(client):
    dados = client.get("/painel/dados?chave=tok&tipo=posts").json()
    assert [x["id"] for x in dados["series"]] == [
        "cinema",
        "brasil",
        "guerra",
        "questao",
        "social",
        "reversa",
        "replica",
        "eugenia",
        "maquinas",
    ]
    assert dados["series"][0]["kicker"] == "CINEMA DE ARQUIVO"
    assert dados["series"][1]["kicker"] == "O BRASIL QUE PODIA SER"
    assert dados["series"][2]["kicker"] == "HISTÓRIA DA GUERRA"
    assert dados["series"][4]["kicker"] == "ENGENHARIA SOCIAL"
    assert dados["series"][5]["video"] is True
    assert "data-aba=\"posts\"" in client.get("/painel?chave=tok").text


def test_endpoint_da_questao_repassa_a_serie(client, monkeypatch):
    vistas = []

    async def falso_gerar(quando=None, com_video=None, serie="questao"):
        vistas.append(serie)
        return {"pergunta": "vale?", "imagem": "https://x.test/s.png", "post": {"id": "x"}}

    monkeypatch.setattr(questao, "gerar_e_agendar", falso_gerar)
    resposta = client.post("/painel/questao?chave=tok&serie=social")
    assert resposta.json()["ok"] is True
    assert vistas == ["social"]


def test_palavra_de_cada_serie_puxa_o_fluxo_dela():
    import series

    assert series.por_palavra("oi, quero saber da engenharia social") == "social"
    assert series.por_palavra("Engenharia Reversa, como funciona?") == "reversa"
    assert series.por_palavra("me manda a questão do dia") == "questao"
    assert series.por_palavra("bom dia, tudo certo?") is None


def test_fluxo_da_serie_responde_e_anota_o_lead(client, monkeypatch):
    enviados, leads = [], []

    async def fake_dm(conta, destino, texto):
        enviados.append(texto)

    monkeypatch.setattr(app_module, "send_dm", fake_dm)
    monkeypatch.setattr(app_module.vendas, "registrar_lead", lambda *a, **k: leads.append(a))
    monkeypatch.setenv("OFFER_KIT_LINK", "https://paga.test/manual")

    payload = {
        "object": "instagram",
        "entry": [
            {
                "id": "17841400000000000",
                "messaging": [
                    {
                        "sender": {"id": "555"},
                        "recipient": {"id": "17841400000000000"},
                        "timestamp": 1,
                        "message": {"mid": "mid.serie", "text": "quero ver a engenharia reversa"},
                    }
                ],
            }
        ],
    }
    assert client.post("/webhook", json=payload).status_code == 200

    assert leads and leads[0][3] == "serie_reversa"
    assert enviados and "abrir a caixa" in enviados[0]
    assert "https://paga.test/manual" in enviados[0]


def test_legenda_do_post_chama_a_palavra_da_serie(monkeypatch, fila_limpa):
    async def falso_formular(noticia, serie="questao", hora=""):
        # roteiro sem história e sem fato+dica é recusado antes de montar
        return {"pergunta": "vale?", "legenda": "linha um\nlinha dois",
                "historia": "o caso do dia", "fato": "", "dica": ""}

    monkeypatch.setattr(questao, "_escolher_noticia", lambda: {"fonte": "X", "titulo": "t", "link": "https://x.test/n", "resumo": "r"})
    monkeypatch.setattr(questao, "_formular", falso_formular)
    monkeypatch.setattr(questao, "_subir", lambda *a, **k: "https://x.test/reel.mp4")
    monkeypatch.setattr(questao, "_marcar_usado", lambda link, titulo="": None)

    pronto = asyncio.run(questao.gerar(serie="social"))
    assert pronto["legenda"].endswith("Comenta a palavra GOLPE que eu te mando o resto no direct.")


def test_engenharia_social_inverte_os_personagens():
    import series

    instrucao = series.dados("social")["instrucao"]
    assert "VIRE a história" in instrucao
    assert "já pensou se fosse você nesse lugar" in instrucao
    assert "invertid" in instrucao

    import temporada

    assert "INVERTE os personagens" in temporada.PLANO

def test_toda_serie_pergunta_pelo_futuro():
    import series
    for nome in ("questao", "social", "reversa"):
        instrucao = series.dados(nome)["instrucao"]
        assert instrucao.startswith("REGRA DO FUTURO")
        assert "olha para a FRENTE" in instrucao


def test_so_aceita_pergunta_que_olha_pra_frente():
    import questao
    assert questao._olha_pra_frente("O celular vai saber de você mais que sua família?")
    assert questao._olha_pra_frente("Em 2030, quem decide o que é verdade?")
    assert not questao._olha_pra_frente("Você confere quem pediu o PIX?")


def test_central_de_comando_entrega_situacao_e_limites(client):
    dados = client.get("/painel/dados?chave=tok&tipo=central").json()
    assert dados["autonomia"]["teto"]["posts"] > 0
    assert "missão" in dados["autonomia"]["missao"].lower()
    assert isinstance(dados["votos"]["placar"], list)
    assert "fila" in dados and "publicados" in dados


def test_orientacao_do_dono_fica_guardada(client):
    r = client.post("/painel/orientar?chave=tok", json={"texto": "puxar sempre para o futuro", "serie": "guerra"})
    assert r.json()["ok"] is True
    assert client.post("/painel/orientar?chave=tok", json={"texto": "  "}).json()["ok"] is False
    guardadas = client.get("/painel/dados?chave=tok&tipo=central").json()["orientacoes"]
    assert any("futuro" in o["texto"] for o in guardadas)


def test_temporada_acabada_abre_outra_no_mesmo_horario(monkeypatch):
    import grade
    import rodizio
    import temporada

    registros = []
    marcas = []
    monkeypatch.setattr(
        grade,
        "_MAPA",
        {"07:00": "brasil", "09:00": "questao", "15:00": "cinema",
         "18:00": "guerra", "02:00": "replica"},
    )
    monkeypatch.setattr(temporada, "total", lambda serie: 10)
    monkeypatch.setattr(temporada, "acabou", lambda serie: serie == "cinema")
    monkeypatch.setattr(temporada, "proximo_episodio", lambda serie: 11)
    monkeypatch.setattr(temporada, "definir_total", lambda serie, quantos: registros.append((serie, quantos)))
    monkeypatch.setattr(temporada, "marcar_nova_temporada", marcas.append)

    assert rodizio.da_vez("03:00") is None  # horário sem série na grade
    # o horário não muda de dono: cinema abre temporada nova às 15h
    assert grade.atribuir()["15:00"] == "cinema"
    assert rodizio.assumir("cinema") == "cinema"
    assert registros == [("cinema", 20)]
    assert marcas == ["cinema"]


def test_serie_volta_com_temporada_nova_de_dez(monkeypatch):
    import rodizio
    import temporada

    registros = []
    marcas = []
    monkeypatch.setattr(temporada, "total", lambda serie: 10)
    monkeypatch.setattr(temporada, "acabou", lambda serie: True)
    monkeypatch.setattr(temporada, "proximo_episodio", lambda serie: 11)
    monkeypatch.setattr(temporada, "definir_total", lambda serie, quantos: registros.append((serie, quantos)))
    monkeypatch.setattr(temporada, "marcar_nova_temporada", marcas.append)

    # fechou os dez: a própria série volta com temporada nova, tema novo
    assert rodizio.assumir("reversa") == "reversa"
    assert registros == [("reversa", 20)]
    assert marcas == ["reversa"]


def test_pesquisador_procura_o_que_contradiz_a_tese(monkeypatch):
    import pesquisador

    monkeypatch.setattr(pesquisador, "_wikitexto", lambda termo: f"trecho de {termo}" if "Críticas" in termo else "")
    achados = pesquisador._contra("eugenia burocrática")
    assert achados and "Críticas a eugenia burocrática" in achados[0]["trecho"]


def test_rumor_de_produto_nao_vira_episodio():
    import questao

    assert questao._e_rumor({"titulo": "Galaxy Z Flip 9 pode ser lançado em 2027", "resumo": ""})
    assert questao._e_rumor({"titulo": "Especulação sobre o próximo modelo", "resumo": ""})
    assert not questao._e_rumor({"titulo": "Vazamento de dados expõe clientes", "resumo": "privacidade"})
    assert not questao._e_rumor({"titulo": "Aranhas, 1938, do INCE", "resumo": "Filme educativo"})


def test_sem_video_nao_publica_card_no_lugar(monkeypatch):
    import asyncio

    import questao

    async def sem_video(*args, **kwargs):
        raise RuntimeError("motor fora")

    monkeypatch.setattr(questao, "_video_no_motor", sem_video)

    monkeypatch.setattr(questao, "montar_aqui", lambda *a, **k: (_ for _ in ()).throw(RuntimeError("sem vídeo")))
    monkeypatch.setattr(
        questao, "_escolher_noticia", lambda: {"titulo": "Fato do acervo", "link": "http://x", "fonte": "INCE", "resumo": ""}
    )

    async def formular(*args, **kwargs):
        return {"pergunta": "O que foi?", "legenda": "texto", "historia": "o caso do acervo"}

    monkeypatch.setattr(questao, "_formular", formular)
    try:
        asyncio.run(questao.gerar(com_video=True, serie="questao", hora="12:00"))
    except RuntimeError as exc:
        assert "vídeo" in str(exc)
    else:
        raise AssertionError("publicou card no lugar do vídeo")


def test_revisao_melhora_o_roteiro(monkeypatch):
    import asyncio

    import questao

    async def falso_pedir(modelo, nome, conversa):
        return {"pergunta": "Você confiaria?", "legenda": "melhor", "historia": ["a", "b"]}

    monkeypatch.setenv("ROTEIRO_REVISAO", "1")
    monkeypatch.setattr(questao, "_pedir", falso_pedir)

    dados = asyncio.run(questao._revisar(None, "m", [{"role": "system", "content": ""}, {"role": "user", "content": ""}], {"pergunta": "antiga", "legenda": "velha"}))
    assert dados["legenda"] == "melhor"


def test_revisao_ruim_devolve_o_original(monkeypatch):
    import asyncio

    import questao

    async def falso_pedir(modelo, nome, conversa):
        return {"qualquer": "coisa"}

    monkeypatch.setattr(questao, "_pedir", falso_pedir)
    original = {"pergunta": "antiga", "legenda": "velha"}
    dados = asyncio.run(questao._revisar(None, "m", [{"role": "system", "content": ""}, {"role": "user", "content": ""}], dict(original)))
    assert dados == original


def test_revisao_desligada_nao_chama_o_modelo(monkeypatch):
    import asyncio

    import questao

    chamadas = []

    async def falso_pedir(*a, **k):
        chamadas.append(1)
        return {}

    monkeypatch.setenv("ROTEIRO_REVISAO", "0")
    monkeypatch.setattr(questao, "_pedir", falso_pedir)
    original = {"pergunta": "antiga", "legenda": "velha"}
    dados = asyncio.run(questao._revisar(None, "m", [], dict(original)))
    assert dados == original
    assert chamadas == []


def test_cota_estourada_cai_para_a_conta_de_reserva(monkeypatch):
    class Conta:
        def __init__(self, conteudo=None, erro=None):
            self.conteudo = conteudo
            self.erro = erro
            self.chat = self
            self.completions = self

        async def create(self, **kwargs):
            if self.erro:
                raise self.erro
            escolha = type("Escolha", (), {"message": type("Msg", (), {"content": self.conteudo})})
            return type("Resposta", (), {"choices": [escolha]})

    monkeypatch.setattr(questao, "_ESPERA_ATE", 0.0)
    monkeypatch.setattr(questao, "_ATE_RESERVA", 0.0)
    dormir = asyncio.sleep
    monkeypatch.setattr(questao.asyncio, "sleep", lambda *_: dormir(0))
    reserva = Conta(conteudo='{"pergunta": "da reserva?"}')
    monkeypatch.setattr(questao.brain, "reservas", lambda: [(reserva, "modelo-de-reserva")])
    principal = Conta(erro=Exception("RateLimitError: Error code: 429"))

    dados = asyncio.run(questao._pedir(principal, "modelo-principal", [{"role": "user", "content": "oi"}]))

    assert dados == {"pergunta": "da reserva?"}
    assert questao._ATE_RESERVA > time.time()
