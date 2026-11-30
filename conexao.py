import os
from sqlalchemy import create_engine, text, inspect, Integer
from sqlalchemy.orm import sessionmaker, declarative_base
from sqlalchemy.types import TypeDecorator

# Lê DATABASE_URL das variáveis de ambiente / Streamlit Secrets, ou usa SQLite local como fallback
DATABASE_URL = os.getenv("DATABASE_URL", "").strip()
if not DATABASE_URL:
    try:
        import streamlit as st
        if "DATABASE_URL" in st.secrets:
            DATABASE_URL = str(st.secrets["DATABASE_URL"]).strip()
    except Exception:
        pass

if not DATABASE_URL:
    DATABASE_URL = "sqlite:///obracontrol.db"

# Normaliza URL PostgreSQL para usar o driver psycopg (v3), compatível com Python 3.13/3.14 e SQLAlchemy 2.0
if DATABASE_URL.startswith("postgres://"):
    DATABASE_URL = DATABASE_URL.replace("postgres://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql://", "postgresql+psycopg://", 1)
elif DATABASE_URL.startswith("postgresql+psycopg2://"):
    DATABASE_URL = DATABASE_URL.replace("postgresql+psycopg2://", "postgresql+psycopg://", 1)

connect_args = {"check_same_thread": False} if DATABASE_URL.startswith("sqlite") else {}

engine = create_engine(DATABASE_URL, pool_pre_ping=True, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


class IntBool(TypeDecorator):
    """Armazena True/False como INTEGER (1/0) para compatibilidade com tabelas PostgreSQL/SQLite existentes."""
    impl = Integer
    cache_ok = True

    def process_bind_param(self, value, dialect):
        if value is None:
            return None
        return 1 if bool(value) else 0

    def process_result_value(self, value, dialect):
        if value is None:
            return False
        return bool(value)


def get_db():
    db = SessionLocal()
    try:
        return db
    except Exception:
        db.close()
        raise


def _sql_type_para_coluna(col, is_sqlite: bool) -> str:
    if isinstance(col.type, IntBool):
        return "INTEGER DEFAULT 1"
    tipo_str = str(col.type).upper()
    if "BOOL" in tipo_str:
        return "INTEGER DEFAULT 1" if is_sqlite else "BOOLEAN DEFAULT TRUE"
    if "INT" in tipo_str:
        default_val = " DEFAULT 0" if col.default is not None and isinstance(getattr(col.default, "arg", None), int) else ""
        return f"INTEGER{default_val}"
    if "FLOAT" in tipo_str or "NUMERIC" in tipo_str or "REAL" in tipo_str:
        return "FLOAT DEFAULT 0.0"
    if "DATETIME" in tipo_str or "TIMESTAMP" in tipo_str:
        return "TIMESTAMP"
    if "TEXT" in tipo_str:
        return "TEXT"
    length = getattr(col.type, "length", None) or 150
    default_arg = getattr(col.default, "arg", None)
    if isinstance(default_arg, str):
        safe_def = default_arg.replace("'", "''")
        return f"VARCHAR({length}) DEFAULT '{safe_def}'"
    return f"VARCHAR({length})"


def executar_migracoes_seguras():
    """Adiciona colunas novas e libera restrições NOT NULL de colunas legadas sem apagar dados."""
    insp = inspect(engine)
    tabelas_existentes = set(insp.get_table_names())
    is_sqlite = DATABASE_URL.startswith("sqlite")

    for table_name, table in Base.metadata.tables.items():
        if table_name not in tabelas_existentes:
            continue

        cols_db = insp.get_columns(table_name)
        colunas_existentes = {c["name"] for c in cols_db}
        colunas_modelo = {c.name for c in table.columns}

        # 1. Adiciona colunas novas que ainda não existem no banco
        for col in table.columns:
            if col.name not in colunas_existentes:
                col_def = _sql_type_para_coluna(col, is_sqlite)
                sql = f'ALTER TABLE "{table_name}" ADD COLUMN "{col.name}" {col_def}'
                try:
                    with engine.begin() as conn:
                        conn.execute(text(sql))
                except Exception:
                    pass

        # 2. No PostgreSQL, remove NOT NULL de colunas antigas que não pertencem ao modelo atual
        if not is_sqlite:
            for c_info in cols_db:
                cname = c_info["name"]
                if cname not in colunas_modelo and not c_info.get("nullable", True):
                    try:
                        with engine.begin() as conn:
                            conn.execute(text(f'ALTER TABLE "{table_name}" ALTER COLUMN "{cname}" DROP NOT NULL'))
                    except Exception:
                        pass