import hashlib
import os
import re
import sqlite3
import threading
import time
from pathlib import Path

BASE_DIR = Path.cwd()
DB_PATH = BASE_DIR / "obracontrol_saas.db"

_FALLBACK_POOLS: dict[str, object] = {}
_CONN_LAST_USED: dict[int, float] = {}
_IDLE_CHECK_SECONDS = 30.0
_POOL_LOCK = threading.Lock()


def _obter_database_url() -> str | None:
    url = os.environ.get("DATABASE_URL")
    if url:
        return url.strip()
    try:
        import streamlit as st

        if "DATABASE_URL" in st.secrets:
            return str(st.secrets["DATABASE_URL"]).strip()
    except Exception:
        pass
    return None


def _criar_pool_postgres(database_url: str):
    import psycopg2.pool
    from psycopg2.extras import DictCursor

    kwargs = {
        "cursor_factory": DictCursor,
        "connect_timeout": 10,
    }
    if "sslmode=" not in database_url:
        kwargs["sslmode"] = "require"
    return psycopg2.pool.ThreadedConnectionPool(
        minconn=1,
        maxconn=20,
        dsn=database_url,
        **kwargs,
    )


def _obter_pool_postgres(database_url: str, forcar_novo: bool = False):
    with _POOL_LOCK:
        if forcar_novo:
            pool_antigo = _FALLBACK_POOLS.pop(database_url, None)
            if pool_antigo is not None:
                try:
                    pool_antigo.closeall()
                except Exception:
                    pass
            _CONN_LAST_USED.clear()

        pool = _FALLBACK_POOLS.get(database_url)
        if pool is None or getattr(pool, "closed", False):
            pool = _criar_pool_postgres(database_url)
            _FALLBACK_POOLS[database_url] = pool
        return pool


def _conectar_direto_postgres(database_url: str):
    import psycopg2
    from psycopg2.extras import DictCursor

    kwargs = {
        "cursor_factory": DictCursor,
        "connect_timeout": 10,
    }
    if "sslmode=" not in database_url:
        kwargs["sslmode"] = "require"
    return psycopg2.connect(dsn=database_url, **kwargs)


def _substituir_parametros_pg(sql: str) -> str:
    resultado = []
    em_aspas = False
    i = 0
    tamanho = len(sql)
    while i < tamanho:
        ch = sql[i]
        if ch == "'":
            resultado.append(ch)
            if em_aspas and i + 1 < tamanho and sql[i + 1] == "'":
                resultado.append("'")
                i += 2
                continue
            em_aspas = not em_aspas
        elif ch == "%":
            resultado.append("%%")
        elif ch == "?" and not em_aspas:
            resultado.append("%s")
        else:
            resultado.append(ch)
        i += 1
    return "".join(resultado)


def _traduzir_sql_para_pg(sql: str, tem_params: bool) -> tuple[str, bool]:
    sql_limpo = sql.strip()
    if sql_limpo.endswith(";"):
        sql_limpo = sql_limpo[:-1].strip()

    ignorar_conflito = False
    if re.match(r"(?i)^INSERT\s+OR\s+IGNORE\s+INTO\b", sql_limpo):
        sql_limpo = re.sub(r"(?i)^INSERT\s+OR\s+IGNORE\s+INTO\b", "INSERT INTO", sql_limpo)
        if "ON CONFLICT" not in sql_limpo.upper():
            sql_limpo += " ON CONFLICT DO NOTHING"
        ignorar_conflito = True

    sql_limpo = re.sub(
        r"(?i)datetime\(\s*'now'\s*,\s*'localtime'\s*\)",
        "TO_CHAR(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')",
        sql_limpo,
    )

    if tem_params:
        sql_limpo = _substituir_parametros_pg(sql_limpo)

    precisa_returning_id = (
        bool(re.match(r"(?i)^INSERT\s+INTO\b", sql_limpo))
        and not ignorar_conflito
        and "ON CONFLICT" not in sql_limpo.upper()
        and "RETURNING" not in sql_limpo.upper()
    )
    if precisa_returning_id:
        sql_limpo += " RETURNING id"

    return sql_limpo, precisa_returning_id


class _PostgresCursorWrapper:
    def __init__(self, cur):
        self._cur = cur
        self.lastrowid = None

    def execute(self, sql: str, params=None):
        tem_params = params is not None and len(params) > 0
        sql_pg, precisa_returning_id = _traduzir_sql_para_pg(sql, tem_params)

        if tem_params:
            self._cur.execute(sql_pg, tuple(params))
        else:
            self._cur.execute(sql_pg)

        if precisa_returning_id:
            row = self._cur.fetchone()
            self.lastrowid = row["id"] if row else None
        else:
            self.lastrowid = None

        return self

    def executescript(self, sql: str):
        self._cur.execute(sql)
        return self

    def fetchone(self):
        return self._cur.fetchone()

    def fetchall(self):
        return self._cur.fetchall()

    def fetchmany(self, size=None):
        return self._cur.fetchmany(size)

    def close(self):
        return self._cur.close()

    @property
    def rowcount(self):
        return self._cur.rowcount

    @property
    def description(self):
        return self._cur.description


class _PostgresConnectionWrapper:
    is_postgres = True

    def __init__(self, raw_conn, pool=None):
        self._conn = raw_conn
        self._pool = pool

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if exc_type is not None:
            try:
                self.rollback()
            except Exception:
                pass
        self.close()
        return False

    def cursor(self):
        return _PostgresCursorWrapper(self._conn.cursor())

    def execute(self, sql: str, params=None):
        cur = self.cursor()
        cur.execute(sql, params)
        return cur

    def commit(self):
        self._conn.commit()

    def rollback(self):
        self._conn.rollback()

    def close(self):
        if self._conn is None:
            return
        if self._pool is not None:
            conn_id = id(self._conn)
            try:
                if getattr(self._conn, "closed", 0) == 0 and not getattr(self._pool, "closed", False):
                    self._conn.rollback()
                    _CONN_LAST_USED[conn_id] = time.monotonic()
                    self._pool.putconn(self._conn)
                else:
                    _CONN_LAST_USED.pop(conn_id, None)
                    self._pool.putconn(self._conn, close=True)
            except Exception:
                _CONN_LAST_USED.pop(conn_id, None)
                try:
                    self._conn.close()
                except Exception:
                    pass
            finally:
                self._conn = None
        else:
            try:
                self._conn.close()
            except Exception:
                pass
            self._conn = None


def conectar():
    database_url = _obter_database_url()
    if database_url:
        import psycopg2.pool

        pool = _obter_pool_postgres(database_url)
        try:
            raw_conn = pool.getconn()
        except psycopg2.pool.PoolError:
            # Se o pool esgotou por conexões órfãs, reinicia o pool e usa conexão direta de backup
            pool = _obter_pool_postgres(database_url, forcar_novo=True)
            try:
                raw_conn = pool.getconn()
            except Exception:
                return _PostgresConnectionWrapper(_conectar_direto_postgres(database_url), pool=None)

        conn_id = id(raw_conn)
        agora = time.monotonic()

        if getattr(raw_conn, "closed", 0) != 0:
            _CONN_LAST_USED.pop(conn_id, None)
            try:
                pool.putconn(raw_conn, close=True)
            except Exception:
                pass
            raw_conn = _conectar_direto_postgres(database_url)
            return _PostgresConnectionWrapper(raw_conn, pool=None)

        if agora - _CONN_LAST_USED.get(conn_id, 0.0) > _IDLE_CHECK_SECONDS:
            try:
                with raw_conn.cursor() as cur:
                    cur.execute("SELECT 1")
                raw_conn.commit()
            except Exception:
                _CONN_LAST_USED.pop(conn_id, None)
                try:
                    pool.putconn(raw_conn, close=True)
                except Exception:
                    pass
                raw_conn = _conectar_direto_postgres(database_url)
                return _PostgresConnectionWrapper(raw_conn, pool=None)

        return _PostgresConnectionWrapper(raw_conn, pool=pool)

    conn = sqlite3.connect(DB_PATH, check_same_thread=False, timeout=10)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA journal_mode = WAL;")
    conn.execute("PRAGMA synchronous = NORMAL;")
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _adicionar_coluna_se_nao_existir(conn, tabela: str, coluna: str, definicao: str) -> None:
    if getattr(conn, "is_postgres", False):
        definicao_pg = definicao.replace("REAL", "DOUBLE PRECISION")
        conn.execute(f"ALTER TABLE {tabela} ADD COLUMN IF NOT EXISTS {coluna} {definicao_pg}")
        return

    cur = conn.execute(f"PRAGMA table_info({tabela})")
    colunas = [row["name"] for row in cur.fetchall()]
    if coluna not in colunas:
        conn.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")


def gerar_hash_senha(senha: str) -> str:
    return hashlib.sha256(senha.encode("utf-8")).hexdigest()


def inicializar_banco() -> None:
    conn = conectar()
    try:
        cur = conn.cursor()

        if getattr(conn, "is_postgres", False):
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS empresas (
                    id SERIAL PRIMARY KEY,
                    nome TEXT NOT NULL UNIQUE,
                    cnpj TEXT,
                    email_contato TEXT,
                    plano TEXT NOT NULL DEFAULT 'PROFISSIONAL',
                    ativa INTEGER NOT NULL DEFAULT 1,
                    criado_em TEXT NOT NULL DEFAULT TO_CHAR(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
                );

                CREATE TABLE IF NOT EXISTS obras (
                    id SERIAL PRIMARY KEY,
                    empresa_id INTEGER NOT NULL DEFAULT 1,
                    codigo TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    cliente TEXT,
                    cidade TEXT,
                    status TEXT NOT NULL DEFAULT 'ATIVA',
                    criado_em TEXT NOT NULL DEFAULT TO_CHAR(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS'),
                    UNIQUE(empresa_id, codigo),
                    FOREIGN KEY (empresa_id) REFERENCES empresas(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS usuarios (
                    id SERIAL PRIMARY KEY,
                    empresa_id INTEGER,
                    nome TEXT NOT NULL,
                    usuario TEXT NOT NULL UNIQUE,
                    senha_hash TEXT NOT NULL,
                    perfil TEXT NOT NULL CHECK(perfil IN ('super_admin', 'master', 'obra')),
                    obra_id INTEGER,
                    ativo INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY (empresa_id) REFERENCES empresas(id) ON DELETE CASCADE,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS colaboradores (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    matricula TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    funcao TEXT NOT NULL,
                    ativo INTEGER NOT NULL DEFAULT 1,
                    UNIQUE(obra_id, matricula),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS materiais (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    codigo TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    categoria TEXT,
                    unidade TEXT NOT NULL DEFAULT 'UN',
                    quantidade_atual DOUBLE PRECISION NOT NULL DEFAULT 0,
                    estoque_minimo DOUBLE PRECISION NOT NULL DEFAULT 0,
                    valor_unitario DOUBLE PRECISION NOT NULL DEFAULT 0,
                    UNIQUE(obra_id, codigo),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS movimentacoes_materiais (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    material_id INTEGER NOT NULL,
                    tipo TEXT NOT NULL CHECK(tipo IN ('ENTRADA', 'SAIDA', 'AJUSTE')),
                    quantidade DOUBLE PRECISION NOT NULL,
                    valor_unitario DOUBLE PRECISION NOT NULL DEFAULT 0,
                    quantidade_anterior DOUBLE PRECISION,
                    quantidade_nova DOUBLE PRECISION,
                    responsavel TEXT,
                    solicitante TEXT,
                    observacao TEXT,
                    data_movimentacao TEXT NOT NULL DEFAULT TO_CHAR(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS'),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (material_id) REFERENCES materiais(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS epis (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    codigo TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    ca TEXT,
                    validade_dias INTEGER NOT NULL DEFAULT 90,
                    quantidade_atual INTEGER NOT NULL DEFAULT 0,
                    estoque_minimo INTEGER NOT NULL DEFAULT 0,
                    valor_unitario DOUBLE PRECISION NOT NULL DEFAULT 0,
                    UNIQUE(obra_id, codigo),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS movimentacoes_epi (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    epi_id INTEGER NOT NULL,
                    colaborador_id INTEGER,
                    tipo TEXT NOT NULL CHECK(tipo IN ('ENTRADA', 'SAIDA')),
                    quantidade INTEGER NOT NULL,
                    valor_unitario DOUBLE PRECISION NOT NULL DEFAULT 0,
                    responsavel TEXT,
                    observacao TEXT,
                    data_movimentacao TEXT NOT NULL DEFAULT TO_CHAR(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS'),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (epi_id) REFERENCES epis(id) ON DELETE CASCADE,
                    FOREIGN KEY (colaborador_id) REFERENCES colaboradores(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS funcao_epi (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    funcao TEXT NOT NULL,
                    epi_id INTEGER NOT NULL,
                    UNIQUE(obra_id, funcao, epi_id),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (epi_id) REFERENCES epis(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS entregas_epi (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    colaborador_id INTEGER NOT NULL,
                    epi_id INTEGER NOT NULL,
                    quantidade INTEGER NOT NULL DEFAULT 1,
                    data_entrega TEXT NOT NULL,
                    data_validade TEXT NOT NULL,
                    observacao TEXT,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (colaborador_id) REFERENCES colaboradores(id) ON DELETE CASCADE,
                    FOREIGN KEY (epi_id) REFERENCES epis(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS equipamentos (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    codigo TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    categoria TEXT,
                    quantidade_total INTEGER NOT NULL DEFAULT 1,
                    quantidade_disponivel INTEGER NOT NULL DEFAULT 1,
                    quantidade_quebrada INTEGER NOT NULL DEFAULT 0,
                    valor_unitario DOUBLE PRECISION NOT NULL DEFAULT 0,
                    propriedade TEXT NOT NULL DEFAULT 'PROPRIO',
                    fornecedor_locacao TEXT,
                    data_devolucao_locacao TEXT,
                    valor_locacao DOUBLE PRECISION NOT NULL DEFAULT 0,
                    UNIQUE(obra_id, codigo),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS movimentacoes_equipamentos (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    equipamento_id INTEGER NOT NULL,
                    colaborador_id INTEGER NOT NULL,
                    quantidade INTEGER NOT NULL DEFAULT 1,
                    data_entrega TEXT NOT NULL,
                    data_devolucao TEXT,
                    status TEXT NOT NULL DEFAULT 'EM USO' CHECK(status IN ('EM USO', 'DEVOLVIDO')),
                    responsavel_entrega TEXT,
                    responsavel_devolucao TEXT,
                    observacao TEXT,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id) ON DELETE CASCADE,
                    FOREIGN KEY (colaborador_id) REFERENCES colaboradores(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS equipamentos_quebrados (
                    id SERIAL PRIMARY KEY,
                    obra_id INTEGER NOT NULL,
                    equipamento_id INTEGER NOT NULL,
                    quantidade INTEGER NOT NULL DEFAULT 1,
                    motivo TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'QUEBRADO',
                    registrado_por TEXT,
                    data_ocorrencia TEXT NOT NULL DEFAULT TO_CHAR(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS'),
                    resolvido_por TEXT,
                    data_resolucao TEXT,
                    observacao_resolucao TEXT,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id SERIAL PRIMARY KEY,
                    empresa_id INTEGER,
                    categoria TEXT NOT NULL,
                    acao TEXT NOT NULL,
                    alvo TEXT NOT NULL,
                    detalhes TEXT,
                    usuario_responsavel TEXT NOT NULL,
                    data_hora TEXT NOT NULL DEFAULT TO_CHAR(CURRENT_TIMESTAMP, 'YYYY-MM-DD HH24:MI:SS')
                );
                """
            )
        else:
            cur.executescript(
                """
                CREATE TABLE IF NOT EXISTS empresas (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    nome TEXT NOT NULL UNIQUE,
                    cnpj TEXT,
                    email_contato TEXT,
                    plano TEXT NOT NULL DEFAULT 'PROFISSIONAL',
                    ativa INTEGER NOT NULL DEFAULT 1,
                    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );

                CREATE TABLE IF NOT EXISTS obras (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    empresa_id INTEGER NOT NULL DEFAULT 1,
                    codigo TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    cliente TEXT,
                    cidade TEXT,
                    status TEXT NOT NULL DEFAULT 'ATIVA',
                    criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    UNIQUE(empresa_id, codigo),
                    FOREIGN KEY (empresa_id) REFERENCES empresas(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS usuarios (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    empresa_id INTEGER,
                    nome TEXT NOT NULL,
                    usuario TEXT NOT NULL UNIQUE,
                    senha_hash TEXT NOT NULL,
                    perfil TEXT NOT NULL CHECK(perfil IN ('super_admin', 'master', 'obra')),
                    obra_id INTEGER,
                    ativo INTEGER NOT NULL DEFAULT 1,
                    FOREIGN KEY (empresa_id) REFERENCES empresas(id) ON DELETE CASCADE,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS colaboradores (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    matricula TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    funcao TEXT NOT NULL,
                    ativo INTEGER NOT NULL DEFAULT 1,
                    UNIQUE(obra_id, matricula),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS materiais (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    codigo TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    categoria TEXT,
                    unidade TEXT NOT NULL DEFAULT 'UN',
                    quantidade_atual REAL NOT NULL DEFAULT 0,
                    estoque_minimo REAL NOT NULL DEFAULT 0,
                    valor_unitario REAL NOT NULL DEFAULT 0,
                    UNIQUE(obra_id, codigo),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS movimentacoes_materiais (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    material_id INTEGER NOT NULL,
                    tipo TEXT NOT NULL CHECK(tipo IN ('ENTRADA', 'SAIDA', 'AJUSTE')),
                    quantidade REAL NOT NULL,
                    valor_unitario REAL NOT NULL DEFAULT 0,
                    quantidade_anterior REAL,
                    quantidade_nova REAL,
                    responsavel TEXT,
                    solicitante TEXT,
                    observacao TEXT,
                    data_movimentacao TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (material_id) REFERENCES materiais(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS epis (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    codigo TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    ca TEXT,
                    validade_dias INTEGER NOT NULL DEFAULT 90,
                    quantidade_atual INTEGER NOT NULL DEFAULT 0,
                    estoque_minimo INTEGER NOT NULL DEFAULT 0,
                    valor_unitario REAL NOT NULL DEFAULT 0,
                    UNIQUE(obra_id, codigo),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS movimentacoes_epi (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    epi_id INTEGER NOT NULL,
                    colaborador_id INTEGER,
                    tipo TEXT NOT NULL CHECK(tipo IN ('ENTRADA', 'SAIDA')),
                    quantidade INTEGER NOT NULL,
                    valor_unitario REAL NOT NULL DEFAULT 0,
                    responsavel TEXT,
                    observacao TEXT,
                    data_movimentacao TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (epi_id) REFERENCES epis(id) ON DELETE CASCADE,
                    FOREIGN KEY (colaborador_id) REFERENCES colaboradores(id) ON DELETE SET NULL
                );

                CREATE TABLE IF NOT EXISTS funcao_epi (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    funcao TEXT NOT NULL,
                    epi_id INTEGER NOT NULL,
                    UNIQUE(obra_id, funcao, epi_id),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (epi_id) REFERENCES epis(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS entregas_epi (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    colaborador_id INTEGER NOT NULL,
                    epi_id INTEGER NOT NULL,
                    quantidade INTEGER NOT NULL DEFAULT 1,
                    data_entrega TEXT NOT NULL,
                    data_validade TEXT NOT NULL,
                    observacao TEXT,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (colaborador_id) REFERENCES colaboradores(id) ON DELETE CASCADE,
                    FOREIGN KEY (epi_id) REFERENCES epis(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS equipamentos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    codigo TEXT NOT NULL,
                    nome TEXT NOT NULL,
                    categoria TEXT,
                    quantidade_total INTEGER NOT NULL DEFAULT 1,
                    quantidade_disponivel INTEGER NOT NULL DEFAULT 1,
                    quantidade_quebrada INTEGER NOT NULL DEFAULT 0,
                    valor_unitario REAL NOT NULL DEFAULT 0,
                    propriedade TEXT NOT NULL DEFAULT 'PROPRIO',
                    fornecedor_locacao TEXT,
                    data_devolucao_locacao TEXT,
                    valor_locacao REAL NOT NULL DEFAULT 0,
                    UNIQUE(obra_id, codigo),
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS movimentacoes_equipamentos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    equipamento_id INTEGER NOT NULL,
                    colaborador_id INTEGER NOT NULL,
                    quantidade INTEGER NOT NULL DEFAULT 1,
                    data_entrega TEXT NOT NULL,
                    data_devolucao TEXT,
                    status TEXT NOT NULL DEFAULT 'EM USO' CHECK(status IN ('EM USO', 'DEVOLVIDO')),
                    responsavel_entrega TEXT,
                    responsavel_devolucao TEXT,
                    observacao TEXT,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id) ON DELETE CASCADE,
                    FOREIGN KEY (colaborador_id) REFERENCES colaboradores(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS equipamentos_quebrados (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    obra_id INTEGER NOT NULL,
                    equipamento_id INTEGER NOT NULL,
                    quantidade INTEGER NOT NULL DEFAULT 1,
                    motivo TEXT NOT NULL,
                    status TEXT NOT NULL DEFAULT 'QUEBRADO',
                    registrado_por TEXT,
                    data_ocorrencia TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
                    resolvido_por TEXT,
                    data_resolucao TEXT,
                    observacao_resolucao TEXT,
                    FOREIGN KEY (obra_id) REFERENCES obras(id) ON DELETE CASCADE,
                    FOREIGN KEY (equipamento_id) REFERENCES equipamentos(id) ON DELETE CASCADE
                );

                CREATE TABLE IF NOT EXISTS audit_logs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    empresa_id INTEGER,
                    categoria TEXT NOT NULL,
                    acao TEXT NOT NULL,
                    alvo TEXT NOT NULL,
                    detalhes TEXT,
                    usuario_responsavel TEXT NOT NULL,
                    data_hora TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
                );
                """
            )

        # Migrações seguras (para bancos já existentes)
        _adicionar_coluna_se_nao_existir(conn, "empresas", "email_contato", "TEXT")
        _adicionar_coluna_se_nao_existir(conn, "obras", "empresa_id", "INTEGER NOT NULL DEFAULT 1")
        _adicionar_coluna_se_nao_existir(conn, "usuarios", "empresa_id", "INTEGER")
        _adicionar_coluna_se_nao_existir(conn, "materiais", "valor_unitario", "REAL NOT NULL DEFAULT 0")
        _adicionar_coluna_se_nao_existir(conn, "movimentacoes_materiais", "valor_unitario", "REAL NOT NULL DEFAULT 0")
        _adicionar_coluna_se_nao_existir(conn, "movimentacoes_materiais", "quantidade_anterior", "REAL")
        _adicionar_coluna_se_nao_existir(conn, "movimentacoes_materiais", "quantidade_nova", "REAL")
        _adicionar_coluna_se_nao_existir(conn, "movimentacoes_materiais", "solicitante", "TEXT")
        _adicionar_coluna_se_nao_existir(conn, "epis", "valor_unitario", "REAL NOT NULL DEFAULT 0")
        _adicionar_coluna_se_nao_existir(conn, "movimentacoes_epi", "valor_unitario", "REAL NOT NULL DEFAULT 0")
        _adicionar_coluna_se_nao_existir(conn, "equipamentos", "valor_unitario", "REAL NOT NULL DEFAULT 0")
        _adicionar_coluna_se_nao_existir(conn, "equipamentos", "quantidade_quebrada", "INTEGER NOT NULL DEFAULT 0")
        _adicionar_coluna_se_nao_existir(conn, "equipamentos", "propriedade", "TEXT NOT NULL DEFAULT 'PROPRIO'")
        _adicionar_coluna_se_nao_existir(conn, "equipamentos", "fornecedor_locacao", "TEXT")
        _adicionar_coluna_se_nao_existir(conn, "equipamentos", "data_devolucao_locacao", "TEXT")
        _adicionar_coluna_se_nao_existir(conn, "equipamentos", "valor_locacao", "REAL NOT NULL DEFAULT 0")

        conn.commit()
    finally:
        conn.close()