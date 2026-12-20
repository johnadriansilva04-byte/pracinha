"""Configuração do Pracinha novo: MESMAS variáveis que já existem.

Nenhuma variável nova, nada pro dono configurar. Os padrões são os
mesmos do código anterior (bucket docs, fila-posts.json, DRY_RUN=0
publica de verdade).
"""
import os
from pathlib import Path

RAIZ = Path(__file__).resolve().parent.parent


def _int(nome, padrao):
    try:
        return int(os.environ.get(nome, "") or padrao)
    except ValueError:
        return padrao


def _bool(nome, padrao=False):
    v = os.environ.get(nome)
    if v is None or v.strip() == "":
        return padrao
    return v.strip().lower() in ("1", "true", "sim", "on", "yes")


class Config:
    def __init__(self):
        self.data_dir = Path(os.environ.get("DATA_DIR") or RAIZ / "dados")
        # PRODUCAO_AUTO: no código anterior, só "0" desliga.
        self.producao_auto = (os.environ.get("PRODUCAO_AUTO") or "1").strip() != "0"
        self.estoque_total = _int("ESTOQUE_TOTAL", 25)
        self.estoque_minimo = _int("ESTOQUE_MINIMO", 8)
        self.dry_run = _bool("DRY_RUN", False)
        self.port = _int("PORT", 8000)
        self.supabase_url = (os.environ.get("SUPABASE_URL") or "").strip().rstrip("/")
        self.supabase_key = (os.environ.get("SUPABASE_KEY") or "").strip()
        self.posts_bucket = os.environ.get("POSTS_BUCKET", "docs")
        self.posts_objeto = os.environ.get("POSTS_OBJETO", "fila-posts.json")
        self.publicados_objeto = os.environ.get(
            "POSTS_PUBLICADOS_OBJETO", "posts-publicados.json")
        self.cortes_url = (os.environ.get("CORTES_URL")
                           or "http://motor:8000").strip().rstrip("/")
        self.cortes_chave = os.environ.get("CORTES_CHAVE") or ""
        # Chave da extensão do Muse. Reaproveita a chave que já existe
        # (CORTES_CHAVE/PAINEL_SENHA) pra não inventar variável nova.
        self.muse_chave = (os.environ.get("MUSE_CHAVE")
                           or os.environ.get("CORTES_CHAVE")
                           or os.environ.get("PAINEL_SENHA") or "").strip()
        self.teto_trabalho = _int("PRACINHA_TETO_TRABALHO_SEG", 1800)
        # contas (mesmas variáveis do bot anterior)
        self.ig_id = (os.environ.get("IG_ID") or "").strip()
        self.ig_token = (os.environ.get("IG_ACCESS_TOKEN") or "").strip()
        self.graph_url = (os.environ.get("IG_GRAPH_URL")
                          or "https://graph.facebook.com/v27.0").strip().rstrip("/")
        self.fb_page_id = (os.environ.get("FB_PAGE_ID")
                           or os.environ.get("PAGE_ID") or "").strip()
        self.page_token = (os.environ.get("PAGE_ACCESS_TOKEN") or "").strip()
        # modelo de roteiro (mesmas variáveis do cérebro anterior)
        self.modelo_chave = (os.environ.get("MODEL_API_KEY")
                             or os.environ.get("OPENAI_API_KEY") or "").strip()
        self.modelo_url = (os.environ.get("LLM_BASE_URL")
                           or "https://api.meta.ai/v1").strip().rstrip("/")
        self.modelo_nome = os.environ.get("LLM_MODEL") or "muse-spark-1.3"

    @property
    def cofre_ligado(self):
        return bool(self.supabase_url and self.supabase_key)
