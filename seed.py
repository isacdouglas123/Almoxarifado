from datetime import date, timedelta
from conexao import conectar, inicializar_banco
from regras import (
    cadastrar_colaborador,
    cadastrar_epi,
    cadastrar_equipamento,
    cadastrar_material,
    criar_obra,
    criar_usuario,
    entregar_epi,
    entregar_equipamento,
    vincular_epi_funcao,
)


def popular_dados_iniciais() -> None:
    inicializar_banco()
    conn = conectar()
    qtd_users = conn.execute("SELECT COUNT(*) AS total FROM usuarios").fetchone()["total"]
    conn.close()

    if qtd_users > 0:
        return

    obra1 = criar_obra("OBRA-01", "Obra Base Mossoró", "Vipetro", "Mossoró-RN")
    obra2 = criar_obra("OBRA-02", "Obra Estação Canto do Amaro", "Vipetro", "Mossoró-RN")

    criar_usuario("Gestor Master Vipetro", "master", "123456", "master")
    criar_usuario("Almoxarife Obra 01", "obra1", "123456", "obra", obra1)
    criar_usuario("Almoxarife Obra 02", "obra2", "123456", "obra", obra2)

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


if __name__ == "__main__":
    popular_dados_iniciais()
    print("Banco populado com sucesso!")
