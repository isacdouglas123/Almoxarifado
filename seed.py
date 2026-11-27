import hashlib
import secrets
from datetime import datetime, timedelta
from conexao import conectar, inicializar_banco

def gerar_hash_senha(senha: str, sal: str = None):
    if not sal:
        sal = secrets.token_hex(16)
    h = hashlib.sha256((sal + senha).encode("utf-8")).hexdigest()
    return h, sal

def popular_banco():
    inicializar_banco()
    conn = conectar()
    cur = conn.cursor()

    if cur.execute("SELECT COUNT(*) FROM usuarios").fetchone()[0] > 0:
        conn.close()
        return

    # Obras iniciais de exemplo
    obras = [
        ("OBRA-01", "Unidade Refinaria Potiguar", "Guamaré / RN", 1),
        ("OBRA-02", "Base Operacional Mossoró", "Mossoró / RN", 1),
    ]
    cur.executemany("INSERT INTO obras VALUES (?, ?, ?, ?)", obras)

    # Login Master exclusivo + logins das obras de exemplo
    usuarios = [
        ("master", "vipetro2026", "master", None),
        ("obra1", "obra123", "obra", "OBRA-01"),
        ("obra2", "obra123", "obra", "OBRA-02"),
    ]
    for user, pwd, perf, obra in usuarios:
        h, s = gerar_hash_senha(pwd)
        cur.execute(
            "INSERT INTO usuarios (username, senha_hash, sal, perfil, obra_codigo, ativo) VALUES (?, ?, ?, ?, ?, 1)",
            (user, h, s, perf, obra)
        )

    # Colaboradores isolados por obra
    colaboradores = [
        ("VIP101", "OBRA-01", "Carlos Silva", "Manutenção", "Eletricista Industrial", "2025-01-10", "ativo"),
        ("VIP102", "OBRA-01", "João Pereira", "Montagem", "Soldador", "2025-02-15", "ativo"),
        ("VIP103", "OBRA-01", "Roberto Lima", "Operações", "Auxiliar", "2024-11-20", "inativo"),
        ("VIP201", "OBRA-02", "Marcos Souza", "Caldeiraria", "Soldador", "2025-03-01", "ativo"),
        ("VIP202", "OBRA-02", "Ana Oliveira", "SMS", "Técnico de Segurança", "2025-03-10", "ativo"),
    ]
    cur.executemany("INSERT INTO colaboradores VALUES (?, ?, ?, ?, ?, ?, ?)", colaboradores)

    # Materiais próprios de cada obra
    materiais = [
        ("OBRA-01", "MAT-E01", "Cabo Flexível 2,5mm Preto", "m", 100.0, 250.0),
        ("OBRA-01", "MAT-E02", "Disjuntor DIN 20A Monopolar", "un", 15.0, 8.0),
        ("OBRA-01", "MAT-M01", "Válvula Esfera Aço Inox 2\"", "un", 10.0, 24.0),
        ("OBRA-02", "MAT-S01", "Eletrodo E7018 3,25mm", "kg", 20.0, 50.0),
        ("OBRA-02", "MAT-M02", "Flange Cego Aço Carbono 4\"", "un", 12.0, 6.0),
    ]
    cur.executemany("INSERT INTO materiais VALUES (?, ?, ?, ?, ?, ?)", materiais)

    # EPIs próprios de cada obra
    epis = [
        ("OBRA-01", "EPI-01", "Capacete de Segurança Classe B", "CA-31469", 365, 40),
        ("OBRA-01", "EPI-02", "Luva Isolante de Borracha Classe 0", "CA-28910", 180, 15),
        ("OBRA-01", "EPI-05", "Protetor Auricular Plug Silicone", "CA-18189", 30, 100),
        ("OBRA-02", "EPI-01", "Capacete de Segurança Classe B", "CA-31469", 365, 25),
        ("OBRA-02", "EPI-03", "Óculos de Proteção Antirrisco", "CA-11268", 90, 35),
    ]
    cur.executemany("INSERT INTO epis VALUES (?, ?, ?, ?, ?, ?)", epis)

    matriz = [
        ("OBRA-01", "Eletricista Industrial", "EPI-01"),
        ("OBRA-01", "Eletricista Industrial", "EPI-02"),
        ("OBRA-01", "Soldador", "EPI-01"),
        ("OBRA-01", "Soldador", "EPI-05"),
        ("OBRA-02", "Soldador", "EPI-01"),
        ("OBRA-02", "Soldador", "EPI-03"),
    ]
    cur.executemany("INSERT INTO funcao_epi VALUES (?, ?, ?)", matriz)

    hoje = datetime.now()
    entregas = [
        ("OBRA-01", "VIP101", "EPI-01", 1, (hoje - timedelta(days=30)).strftime("%Y-%m-%d"), (hoje + timedelta(days=335)).strftime("%Y-%m-%d"), "obra1"),
        ("OBRA-01", "VIP102", "EPI-05", 1, (hoje - timedelta(days=35)).strftime("%Y-%m-%d"), (hoje - timedelta(days=5)).strftime("%Y-%m-%d"), "obra1"),
        ("OBRA-02", "VIP201", "EPI-03", 1, (hoje - timedelta(days=80)).strftime("%Y-%m-%d"), (hoje + timedelta(days=10)).strftime("%Y-%m-%d"), "obra2"),
    ]
    cur.executemany(
        "INSERT INTO entregas_epi (obra_codigo, matricula_colaborador, epi_codigo, quantidade, data_entrega, data_prevista_troca, usuario_responsavel) VALUES (?, ?, ?, ?, ?, ?, ?)",
        entregas
    )

    conn.commit()
    conn.close()
