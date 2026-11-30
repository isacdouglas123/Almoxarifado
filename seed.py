from conexao import engine, SessionLocal, Base, executar_migracoes_seguras
from regras import (
    Empresa,
    Obra,
    Usuario,
    Colaborador,
    Material,
    EPI,
    Equipamento,
    registrar_auditoria,
)


def inicializar_banco():
    Base.metadata.create_all(bind=engine)
    executar_migracoes_seguras()

    db = SessionLocal()
    try:
        # 1. Garante usuário Desenvolvedor (super_admin)
        dev = db.query(Usuario).filter(Usuario.login == "dev").first()
        if not dev:
            dev = Usuario(
                empresa_id=None,
                obra_id=None,
                nome="Desenvolvedor SaaS",
                login="dev",
                senha="123456",
                perfil="super_admin",
                ativo=True,
            )
            db.add(dev)
            db.commit()

        # 2. Cria empresa e dados iniciais apenas se não existir nenhuma empresa
        if db.query(Empresa).count() == 0:
            emp = Empresa(
                nome="Construtora Modelo Engenharia LTDA",
                cnpj="12.345.678/0001-90",
                plano="Enterprise",
                email_contato="engenharia@construtoramodelo.com.br",
                ativa=True,
            )
            db.add(emp)
            db.flush()

            obra1 = Obra(
                empresa_id=emp.id,
                codigo="OBRA-01",
                nome="Residencial Atlântico Sul",
                cliente="Incorporadora Atlântico",
                cidade_uf="Natal/RN",
            )
            obra2 = Obra(
                empresa_id=emp.id,
                codigo="OBRA-02",
                nome="Galpão Industrial BR-101",
                cliente="Logística Nordeste S/A",
                cidade_uf="Parnamirim/RN",
            )
            db.add_all([obra1, obra2])
            db.flush()

            u_master = Usuario(
                empresa_id=emp.id,
                obra_id=None,
                nome="Eng. Carlos Mendes (Master)",
                login="master",
                senha="123456",
                perfil="master",
                ativo=True,
            )
            u_obra1 = Usuario(
                empresa_id=emp.id,
                obra_id=obra1.id,
                nome="Almoxarife João Pedro",
                login="obra1",
                senha="123456",
                perfil="obra",
                ativo=True,
            )
            u_obra2 = Usuario(
                empresa_id=emp.id,
                obra_id=obra2.id,
                nome="Almoxarife Marcos Silva",
                login="obra2",
                senha="123456",
                perfil="obra",
                ativo=True,
            )
            db.add_all([u_master, u_obra1, u_obra2])

            registrar_auditoria(
                db,
                emp.id,
                emp.nome,
                dev.id,
                dev.nome,
                dev.perfil,
                "OBRA",
                "CRIACAO",
                obra1.codigo,
                obra1.nome,
                f"Cliente: {obra1.cliente} | Local: {obra1.cidade_uf}",
            )
            registrar_auditoria(
                db,
                emp.id,
                emp.nome,
                dev.id,
                dev.nome,
                dev.perfil,
                "USUARIO",
                "CRIACAO",
                u_master.login,
                u_master.nome,
                "Perfil: master | Acesso total à empresa",
            )

            colabs = [
                Colaborador(empresa_id=emp.id, obra_id=obra1.id, matricula="MAT-101", nome="José Ferreira", funcao="Pedreiro"),
                Colaborador(empresa_id=emp.id, obra_id=obra1.id, matricula="MAT-102", nome="Antônio Lima", funcao="Armador"),
                Colaborador(empresa_id=emp.id, obra_id=obra2.id, matricula="MAT-201", nome="Rafael Souza", funcao="Soldador"),
            ]
            db.add_all(colabs)

            mats = [
                Material(empresa_id=emp.id, obra_id=obra1.id, codigo="MAT-001", nome="Cimento CP-II 50kg", unidade="SC", estoque_atual=180, estoque_minimo=50, valor_unitario=38.50),
                Material(empresa_id=emp.id, obra_id=obra1.id, codigo="MAT-002", nome="Vergalhão CA-50 10mm (12m)", unidade="BR", estoque_atual=95, estoque_minimo=30, valor_unitario=54.00),
                Material(empresa_id=emp.id, obra_id=obra2.id, codigo="MAT-003", nome="Eletrodo E7018 3,25mm", unidade="KG", estoque_atual=40, estoque_minimo=15, valor_unitario=29.90),
            ]
            db.add_all(mats)

            epis = [
                EPI(empresa_id=emp.id, obra_id=obra1.id, codigo="EPI-001", nome="Capacete de Segurança Aba Frontal", ca="31469", validade_ca="15/10/2028", estoque_atual=45, estoque_minimo=10, valor_unitario=24.90),
                EPI(empresa_id=emp.id, obra_id=obra1.id, codigo="EPI-002", nome="Botina de Segurança Bico Composite", ca="42105", validade_ca="20/05/2028", estoque_atual=28, estoque_minimo=8, valor_unitario=89.00),
            ]
            db.add_all(epis)

            equips = [
                Equipamento(
                    empresa_id=emp.id,
                    obra_id=obra1.id,
                    codigo="EQP-001",
                    nome="Martelete Perfurador Rompedor 800W",
                    categoria="Ferramenta Elétrica",
                    qtd_total=4,
                    qtd_disponivel=4,
                    valor_unitario=950.00,
                    status_operacional="EM FUNCIONAMENTO",
                    tipo_posse="PROPRIO",
                    empresa_locadora="",
                ),
                Equipamento(
                    empresa_id=emp.id,
                    obra_id=obra1.id,
                    codigo="EQP-002",
                    nome="Betoneira 400L Monofásica",
                    categoria="Equipamento Pesado",
                    qtd_total=2,
                    qtd_disponivel=2,
                    valor_unitario=3800.00,
                    status_operacional="EM FUNCIONAMENTO",
                    tipo_posse="ALUGADO",
                    empresa_locadora="Casa do Construtor Locação",
                ),
                Equipamento(
                    empresa_id=emp.id,
                    obra_id=obra1.id,
                    codigo="EQP-003",
                    nome="Esmerilhadeira Angular 7 Pol.",
                    categoria="Ferramenta Elétrica",
                    qtd_total=2,
                    qtd_disponivel=1,
                    valor_unitario=620.00,
                    status_operacional="QUEBRADO",
                    tipo_posse="PROPRIO",
                    empresa_locadora="",
                ),
            ]
            db.add_all(equips)
            db.commit()
    finally:
        db.close()


if __name__ == "__main__":
    inicializar_banco()
    print("Banco OBRACONTROL inicializado com sucesso!")
