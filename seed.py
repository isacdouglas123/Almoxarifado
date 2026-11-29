from datetime import date, timedelta
from conexao import conectar, gerar_hash_senha, inicializar_banco
from regras import (
    cadastrar_colaborador,
    cadastrar_epi,
    cadastrar_equipamento,
    cadastrar_material,
    criar_empresa,
    criar_obra,
    criar_usuario,
    entregar_epi,
    entregar_equipamento,
    limpar_cache_dados,
    vincular_epi_funcao,
)

USUARIO_DEV = "Isac.Douglas"
SENHA_DEV = "53105310aA@"


def _garantir_super_admin() -> None:
    usuario_login = USUARIO_DEV.strip().lower()
    conn = conectar()
    cur = conn.cursor()
    existente = cur.execute(
        "SELECT id FROM usuarios WHERE usuario = ?",
        (usuario_login,),
    ).fetchone()
    if not existente:
        cur.execute(
            """
            INSERT INTO usuarios (empresa_id, nome, usuario, senha_hash, perfil, obra_id, ativo)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            (
                None,
                "Desenvolvedor (Super Admin)",
                usuario_login,
                gerar_hash_senha(SENHA_DEV),
                "super_admin",
                None,
            ),
        )
        conn.commit()
    conn.close()


def popular_dados_iniciais() -> None:
    inicializar_banco()
    _garantir_super_admin()

    conn = conectar()
    qtd_empresas = conn.execute("SELECT COUNT(*) AS total FROM empresas").fetchone()["total"]
    conn.close()

    if qtd_empresas > 0:
        limpar_cache_dados()
        return

    # Empresa Inicial de Demonstração (Vipetro)
    emp1 = criar_empresa(
        "Vipetro Construções e Montagens",
        "00.000.000/0001-00",
        "ENTERPRISE",
        "contato@vipetro.com.br",
    )

    obra1 = criar_obra(emp1, "OBRA-01", "Obra Base Mossoró", "Vipetro", "Mossoró-RN")
    obra2 = criar_obra(emp1, "OBRA-02", "Obra Estação Canto do Amaro", "Vipetro", "Mossoró-RN")

    criar_usuario("Gestor Master Vipetro", "master", "123456", "master", empresa_id=emp1)
    criar_usuario("Almoxarife Obra 01", "obra1", "123456", "obra", obra_id=obra1, empresa_id=emp1)
    criar_usuario("Almoxarife Obra 02", "obra2", "123456", "obra", obra_id=obra2, empresa_id=emp1)

    c1 = cadastrar_colaborador(obra1, "MAT001", "Carlos Henrique", "Soldador")
    cadastrar_colaborador(obra1, "MAT002", "João Batista", "Ajudante")
    cadastrar_colaborador(obra2, "MAT003", "Marcos Silva", "Eletricista")

    cadastrar_material(obra1, "MAT-CIM", "Cimento CP II 50kg", "Civil", "SC", 40, 15, 38.50)
    cadastrar_material(obra1, "MAT-ELE", "Eletrodo 7018 3,25mm", "Solda", "KG", 12, 20, 42.00)
    cadastrar_material(obra2, "MAT-CAB", "Cabo Flexível 4mm", "Elétrica", "M", 180, 100, 4.90)

    e1 = cadastrar_epi(obra1, "EPI-CAP", "Capacete Classe B", "CA 31469", 365, 25, 10, 45.00)
    e2 = cadastrar_epi(obra1, "EPI-LUV", "Luva de Raspa", "CA 15220", 30, 6, 10, 18.50)
    cadastrar_epi(obra2, "EPI-BOT", "Bota com Biqueira Composite", "CA 40120", 180, 14, 5, 115.00)

    vincular_epi_funcao(obra1, "Soldador", e1)
    vincular_epi_funcao(obra1, "Soldador", e2)
    vincular_epi_funcao(obra1, "Ajudante", e1)

    entregar_epi(obra1, c1, e1, 1, (date.today() - timedelta(days=10)).isoformat(), "Entrega inicial")
    entregar_epi(obra1, c1, e2, 1, (date.today() - timedelta(days=40)).isoformat(), "Troca mensal")

    eq1 = cadastrar_equipamento(obra1, "EQP-FUR", "Furadeira de Impacto Bosch", "Elétrica", 4, 680.00)
    cadastrar_equipamento(obra1, "EQP-ESM", "Esmerilhadeira 4.1/2", "Elétrica", 3, 420.00)
    entregar_equipamento(obra1, eq1, c1, 1, "Almoxarife Obra 01", "Uso na frente de solda")
    limpar_cache_dados()


if __name__ == "__main__":
    popular_dados_iniciais()
    print("Banco OBRACONTROL populado com sucesso!")