import sqlite3

DB_NAME = "vipetro_sistema.db"

def conectar():
    conn = sqlite3.connect(DB_NAME, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON;")
    return conn

def inicializar_banco():
    conn = conectar()
    cur = conn.cursor()

    cur.execute("""
        CREATE TABLE IF NOT EXISTS obras (
            codigo TEXT PRIMARY KEY,
            nome TEXT NOT NULL,
            localidade TEXT NOT NULL,
            ativa INTEGER NOT NULL DEFAULT 1
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS usuarios (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username TEXT UNIQUE NOT NULL,
            senha_hash TEXT NOT NULL,
            sal TEXT NOT NULL,
            perfil TEXT NOT NULL CHECK(perfil IN ('master', 'obra')),
            obra_codigo TEXT,
            ativo INTEGER NOT NULL DEFAULT 1,
            FOREIGN KEY (obra_codigo) REFERENCES obras(codigo)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS colaboradores (
            matricula TEXT PRIMARY KEY,
            obra_codigo TEXT NOT NULL,
            nome TEXT NOT NULL,
            setor TEXT NOT NULL,
            funcao TEXT NOT NULL,
            data_admissao TEXT NOT NULL,
            situacao TEXT NOT NULL DEFAULT 'ativo' CHECK(situacao IN ('ativo', 'inativo')),
            FOREIGN KEY (obra_codigo) REFERENCES obras(codigo)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS materiais (
            obra_codigo TEXT NOT NULL,
            codigo TEXT NOT NULL,
            descricao TEXT NOT NULL,
            unidade TEXT NOT NULL,
            estoque_minimo REAL NOT NULL CHECK(estoque_minimo >= 0),
            saldo REAL NOT NULL DEFAULT 0 CHECK(saldo >= 0),
            PRIMARY KEY (obra_codigo, codigo),
            FOREIGN KEY (obra_codigo) REFERENCES obras(codigo)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS movimentacoes_materiais (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            obra_codigo TEXT NOT NULL,
            material_codigo TEXT NOT NULL,
            tipo TEXT NOT NULL CHECK(tipo IN ('ENTRADA', 'SAIDA')),
            quantidade REAL NOT NULL CHECK(quantidade > 0),
            data_hora TEXT NOT NULL,
            usuario_responsavel TEXT NOT NULL,
            matricula_colaborador TEXT,
            finalidade TEXT,
            autorizador TEXT,
            FOREIGN KEY (obra_codigo) REFERENCES obras(codigo)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS epis (
            obra_codigo TEXT NOT NULL,
            codigo TEXT NOT NULL,
            descricao TEXT NOT NULL,
            ca TEXT NOT NULL,
            prazo_troca_dias INTEGER NOT NULL CHECK(prazo_troca_dias > 0),
            quantidade_disponivel INTEGER NOT NULL DEFAULT 0 CHECK(quantidade_disponivel >= 0),
            PRIMARY KEY (obra_codigo, codigo),
            FOREIGN KEY (obra_codigo) REFERENCES obras(codigo)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS funcao_epi (
            obra_codigo TEXT NOT NULL,
            funcao TEXT NOT NULL,
            epi_codigo TEXT NOT NULL,
            PRIMARY KEY (obra_codigo, funcao, epi_codigo),
            FOREIGN KEY (obra_codigo) REFERENCES obras(codigo)
        )
    """)

    cur.execute("""
        CREATE TABLE IF NOT EXISTS entregas_epi (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            obra_codigo TEXT NOT NULL,
            matricula_colaborador TEXT NOT NULL,
            epi_codigo TEXT NOT NULL,
            quantidade INTEGER NOT NULL CHECK(quantidade > 0),
            data_entrega TEXT NOT NULL,
            data_prevista_troca TEXT NOT NULL,
            usuario_responsavel TEXT NOT NULL,
            FOREIGN KEY (obra_codigo) REFERENCES obras(codigo)
        )
    """)

    conn.commit()
    conn.close()
