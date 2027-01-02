"""Vigia do Oracle: tenta até criar, para em erro de chave, avisa no celular."""
import os

from oracle import vm


class Instancia:
    def __init__(self, id="i-1", estado="RUNNING", nome="pracinha-vm"):
        self.id = id
        self.lifecycle_state = estado
        self.display_name = nome


class Falsa:
    """Nuvem de mentira: erra o que mandarem errar, sem tocar na Oracle."""

    def __init__(self, erros=(), ip="1.2.3.4", existe=None, ades=("AD-1", "AD-2")):
        self.cfg = {"nome": "pracinha-vm", "intervalo": 0, "jitter": 0,
                    "aviso_segundos": 0}
        self.erros = list(erros)
        self.ip_falso = ip
        self.existente_falso = existe
        self.ades_falsas = list(ades)
        self.criadas = []

    def existente(self, nome):
        return self.existente_falso

    def imagem(self):
        return "img-1"

    def ades(self):
        return self.ades_falsas

    def criar(self, ad, imagem):
        if self.erros:
            raise self.erros.pop(0)
        self.criadas.append(ad)
        return Instancia()

    def ip(self, id_instancia):
        return self.ip_falso


def test_cria_na_segunda_ad_quando_a_primeira_nao_tem_capacidade():
    nuvem = Falsa(erros=[RuntimeError("Out of host capacity")])
    avisos = []

    codigo = vm.laco(nuvem, notificar=avisos.append, dormir=lambda s: None,
                     sorteio=lambda: 0, limite=4, log=lambda t: None)

    assert codigo == 0
    assert nuvem.criadas == ["AD-2"]
    assert "VM criada" in avisos[-1] and "1.2.3.4" in avisos[-1]


def test_vm_que_ja_existe_nao_cria_outra():
    nuvem = Falsa(existe=Instancia())
    avisos = []

    codigo = vm.laco(nuvem, notificar=avisos.append, dormir=lambda s: None,
                     sorteio=lambda: 0, limite=4, log=lambda t: None)

    assert codigo == 0 and nuvem.criadas == []
    assert "já existe" in avisos[-1]


def test_limite_do_free_tier_para_na_hora():
    nuvem = Falsa(erros=[RuntimeError("LimitExceeded: out of A1 capacity quota")])
    avisos = []

    codigo = vm.laco(nuvem, notificar=avisos.append, dormir=lambda s: None,
                     sorteio=lambda: 0, limite=8, log=lambda t: None)

    assert codigo == 1
    assert "Limite" in avisos[-1]


def test_chave_recusada_avisa_e_nao_insiste():
    nuvem = Falsa(erros=[RuntimeError("NotAuthenticated: bad key")])
    avisos, dormidas = [], []

    vm.laco(nuvem, notificar=avisos.append, dormir=dormidas.append,
            sorteio=lambda: 0, limite=2, log=lambda t: None)

    assert "Chave recusada" in avisos[0]
    assert 3600 in dormidas


def test_sem_capacidade_manda_sinal_de_vida():
    nuvem = Falsa(erros=[RuntimeError("Out of host capacity")] * 4)
    nuvem.cfg["aviso_segundos"] = 1
    avisos = []
    relogio = iter([0.0, 0.0, 9999.0, 9999.0])

    codigo = vm.laco(nuvem, notificar=avisos.append, dormir=lambda s: None,
                     sorteio=lambda: 0, limite=4, log=lambda t: None,
                     agora=lambda: next(relogio))

    assert codigo == 2
    assert any("Ainda tentando" in a for a in avisos)


def test_classifica_os_erros_da_oracle():
    assert vm._classificar(RuntimeError("Out of host capacity for shape")) == "capacidade"
    assert vm._classificar(RuntimeError("NotAuthorizedOrNotFound")) == "credencial"
    assert vm._classificar(RuntimeError("LimitExceeded")) == "limite"
    assert vm._classificar(RuntimeError("qualquer outra coisa")) == "outro"
    # 500 InternalError da Oracle no launch quase sempre é falta de
    # capacidade; a mensagem pode ter "invalid" sem ser chave ruim
    erro = RuntimeError("{'status': 500, 'code': 'InternalError', "
                        "'message': 'invalid allocation'}")
    assert vm._classificar(erro) == "capacidade"


def test_chave_ssh_vem_do_arquivo_quando_o_env_esta_vazio(monkeypatch, tmp_path):
    chave = tmp_path / "ssh.pub"
    chave.write_text("ssh-ed25519 AAAA dono@maquina\n", encoding="utf-8")
    monkeypatch.delenv("OCI_CHAVE_SSH", raising=False)
    monkeypatch.setenv("OCI_CHAVE_SSH_ARQUIVO", str(chave))

    assert vm.config()["ssh"] == "ssh-ed25519 AAAA dono@maquina"


def test_sem_telegram_o_recado_fica_no_log(monkeypatch, capsys):
    monkeypatch.delenv("TELEGRAM_TOKEN", raising=False)
    monkeypatch.delenv("TELEGRAM_DONO", raising=False)

    vm.avisar("teste")

    assert "sem Telegram configurado: teste" in capsys.readouterr().out


def test_padrao_cabe_no_free_tier_de_hoje(monkeypatch):
    for chave in ("OCI_OCPUS", "OCI_MEMORIA_GB", "OCI_DISCO_GB"):
        monkeypatch.delenv(chave, raising=False)

    cfg = vm.config()

    # 1.500 OCPU-hora e 9.000 GB-hora por mês: 2 OCPU / 12 GB no mês inteiro
    assert cfg["ocpus"] == 2.0 and cfg["memoria"] == 12.0
    assert cfg["disco"] <= 200


def test_clientes_oracle_usam_timeout_de_20_segundos(monkeypatch):
    import sys
    import types

    chamadas = []

    class Cliente:
        def __init__(self, chave, **kwargs):
            chamadas.append(kwargs)

    oci = types.SimpleNamespace(
        config=types.SimpleNamespace(from_file=lambda *a: {}),
        retry=types.SimpleNamespace(NoneRetryStrategy=lambda: None),
        core=types.SimpleNamespace(ComputeClient=Cliente,
                                   VirtualNetworkClient=Cliente),
        identity=types.SimpleNamespace(IdentityClient=Cliente),
    )
    monkeypatch.setitem(sys.modules, "oci", oci)

    vm.Nuvem({"config": "config", "perfil": "DEFAULT"})

    assert vm.TIMEOUT_ORACLE_SEG == 20
    assert [c["timeout"] for c in chamadas] == [20, 20, 20]
