import os
from sqlalchemy import create_engine, text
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


def executar_migracoes_seguras():
    """Adiciona novas colunas sem apagar dados existentes em PostgreSQL ou SQLite."""
    comandos = [
        "ALTER TABLE equipamentos ADD COLUMN status_operacional VARCHAR(30) DEFAULT 'EM FUNCIONAMENTO'",
        "ALTER TABLE equipamentos ADD COLUMN tipo_posse VARCHAR(20) DEFAULT 'PROPRIO'",
        "ALTER TABLE equipamentos ADD COLUMN empresa_locadora VARCHAR(120)",
    ]
    with engine.begin() as conn:
        for sql in comandos:
            try:
                conn.execute(text(sql))
            except Exception:
                # Coluna já existe
                pass
