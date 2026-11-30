import os
from sqlalchemy import create_engine, text, inspect
from sqlalchemy.orm import sessionmaker, declarative_base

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


def get_db():
    db = SessionLocal()
    try:
        return db
    except Exception:
        db.close()
        raise


def _sql_type_para_coluna(col, is_sqlite: bool) -> str:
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
    # VARCHAR / String
    length = getattr(col.type, "length", None) or 150
    default_arg = getattr(col.default, "arg", None)
    if isinstance(default_arg, str):
        safe_def = default_arg.replace("'", "''")
        return f"VARCHAR({length}) DEFAULT '{safe_def}'"
    return f"VARCHAR({length})"


def executar_migracoes_seguras():
    """Sincroniza automaticamente qualquer coluna nova em tabelas já existentes no PostgreSQL ou SQLite."""
    insp = inspect(engine)
    tabelas_existentes = set(insp.get_table_names())
    is_sqlite = DATABASE_URL.startswith("sqlite")

    for table_name, table in Base.metadata.tables.items():
        if table_name not in tabelas_existentes:
            continue
        colunas_existentes = {c["name"] for c in insp.get_columns(table_name)}
        for col in table.columns:
            if col.name not in colunas_existentes:
                col_def = _sql_type_para_coluna(col, is_sqlite)
                sql = f'ALTER TABLE "{table_name}" ADD COLUMN "{col.name}" {col_def}'
                try:
                    with engine.begin() as conn:
                        conn.execute(text(sql))
                except Exception:
                    pass
