import sqlite3
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent
DB_PATH = BASE_DIR / "vipetro_sistema.db"


def conectar() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn


def _adicionar_coluna_se_nao_existir(conn: sqlite3.Connection, tabela: str, coluna: str, definicao: str) -> None:
    cur = conn.execute(f"PRAGMA table_info({tabela})")
    colunas = [row["name"] for row in cur.fetchall()]
    if coluna not in colunas:
        conn.execute(f"ALTER TABLE {tabela} ADD COLUMN {coluna} {definicao}")


def inicializar_banco() -> None:
    conn = conectar()
    cur = conn.cursor()

    cur.executescript(
        """
        CREATE TABLE IF NOT EXISTS obras (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            codigo TEXT NOT NULL UNIQUE,
            nome TEXT NOT NULL,
            cliente TEXT,
            cidade TEXT,
            status TEXT NOT NULL DEFAULT 'ATIVA',
            criado_em TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
        );

        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            nome TEXT NOT NULL,
            usuario TEXT NOT NULL UNIQUE,
            senha_hash TEXT NOT NULL,
            perfil TEXT NOT NULL CHECK(perfil IN ('master', 'obra')),
            obra_id INTEGER,
            ativo INTEGER NOT NULL DEFAULT 1,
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
            valor_unitario REAL NOT NULL DEFAULT 0,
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
        """
    )

    _adicionar_coluna_se_nao_existir(conn, "materiais", "valor_unitario", "REAL NOT NULL DEFAULT 0")
    _adicionar_coluna_se_nao_existir(conn, "movimentacoes_materiais", "valor_unitario", "REAL NOT NULL DEFAULT 0")
    _adicionar_coluna_se_nao_existir(conn, "movimentacoes_materiais", "quantidade_anterior", "REAL")
    _adicionar_coluna_se_nao_existir(conn, "movimentacoes_materiais", "quantidade_nova", "REAL")
    _adicionar_coluna_se_nao_existir(conn, "epis", "valor_unitario", "REAL NOT NULL DEFAULT 0")
    _adicionar_coluna_se_nao_existir(conn, "movimentacoes_epi", "valor_unitario", "REAL NOT NULL DEFAULT 0")
    _adicionar_coluna_se_nao_existir(conn, "equipamentos", "valor_unitario", "REAL NOT NULL DEFAULT 0")

    conn.commit()
    conn.close()
  
