import urllib.parse
from datetime import datetime, date
import pandas as pd
import streamlit as st

from conexao import get_db
from seed import inicializar_banco
from regras import (
    Empresa,
    Obra,
    Usuario,
    Colaborador,
    Material,
    MovimentacaoMaterial,
    EPI,
    EntregaEPI,
    Equipamento,
    CautelaEquipamento,
    HistoricoAuditoria,
    registrar_auditoria,
)

st.set_page_config(
    page_title="OBRACONTROL • Plataforma de Engenharia",
    page_icon="🏗️",
    layout="wide",
    initial_sidebar_state="expanded",
)

# Inicializa tabelas e migrações seguras uma vez por sessão
if "db_ready" not in st.session_state:
    inicializar_banco()
    st.session_state["db_ready"] = True


def to_csv_bytes(df: pd.DataFrame) -> bytes:
    return df.to_csv(index=False, sep=";").encode("utf-8-sig")


def badge_status_equipamento(status: str) -> str:
    if (status or "").upper() == "QUEBRADO":
        return "🔴 QUEBRADO"
    return "🟢 EM FUNCIONAMENTO"


def badge_posse_equipamento(posse: str, locadora: str = "") -> str:
    if (posse or "").upper() == "ALUGADO":
        extra = f" ({locadora})" if locadora else ""
        return f"🏷️ ALUGADO{extra}"
    return "🏢 PRÓPRIO"


def render_relatorio_corporativo(titulo: str, empresa_nome: str, obra_nome: str, df: pd.DataFrame, resumo_dict: dict):
    st.markdown(
        f"""
        <div style="border:1px solid #cbd5e1; border-radius:8px; padding:16px; background:#ffffff; margin-top:12px;">
            <div style="display:flex; justify-content:space-between; align-items:center; border-bottom:2px solid #0f172a; padding-bottom:8px;">
                <div>
                    <div style="font-size:11px; font-weight:700; color:#2563eb; letter-spacing:1px;">PLATAFORMA OBRACONTROL • ENGENHARIA E ALMOXARIFADO</div>
                    <div style="font-size:18px; font-weight:800; color:#0f172a;">{titulo}</div>
                </div>
                <div style="text-align:right; font-size:12px; color:#475569;">
                    <div><strong>Empresa:</strong> {empresa_nome}</div>
                    <div><strong>Escopo:</strong> {obra_nome}</div>
                    <div><strong>Emissão:</strong> {datetime.now().strftime('%d/%m/%Y %H:%M')}</div>
                </div>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )
    if resumo_dict:
        cols = st.columns(len(resumo_dict))
        for idx, (k, v) in enumerate(resumo_dict.items()):
            cols[idx].metric(k, v)
    st.dataframe(df, use_container_width=True, hide_index=True)


# ==============================================================================
# TELA INICIAL (PORTAL COMERCIAL + LOGIN)
# ==============================================================================
def render_landing_page():
    st.markdown(
        """
        <style>
        #MainMenu, footer, header {visibility: hidden;}
        .block-container {padding-top: 1.2rem; padding-bottom: 2rem; max-width: 1200px;}
        .top-nav {
            display:flex; justify-content:space-between; align-items:center;
            padding:12px 24px; background:#050B14; border-radius:10px; margin-bottom:18px;
        }
        .brand-title {color:#ffffff; font-size:22px; font-weight:800; letter-spacing:0.5px;}
        .brand-badge {
            background:#1d4ed8; color:#ffffff; font-size:10px; font-weight:700;
            padding:4px 10px; border-radius:20px; margin-left:10px; letter-spacing:1px;
        }
        .nav-links a {
            color:#cbd5e1; text-decoration:none; margin-left:18px; font-size:13px; font-weight:600;
        }
        .nav-links a:hover {color:#ffffff;}
        .hero-box {
            background: linear-gradient(135deg, #050B14 0%, #0f172a 60%, #1e3a8a 100%);
            color:#ffffff; padding:34px; border-radius:14px; height:100%;
        }
        .mod-card {
            background:#f8fafc; border:1px solid #e2e8f0; border-radius:10px;
            padding:18px; height:100%;
        }
        .diff-card {
            background:#ffffff; border-left:4px solid #2563eb; border-top:1px solid #e2e8f0;
            border-right:1px solid #e2e8f0; border-bottom:1px solid #e2e8f0;
            border-radius:8px; padding:14px; height:100%;
        }
        </style>

        <div class="top-nav">
            <div>
                <span class="brand-title">OBRACONTROL</span>
                <span class="brand-badge">PLATAFORMA DE ENGENHARIA</span>
            </div>
            <div class="nav-links">
                <a href="#almoxarifado">Almoxarifado</a>
                <a href="#epis">Controle de EPIs</a>
                <a href="#ferramentas">Ferramentas</a>
                <a href="#custos-patrimonio">Custos e Patrimônio</a>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    col_hero, col_login = st.columns([1.45, 1], gap="large")

    with col_hero:
        st.markdown(
            """
            <div class="hero-box">
                <div style="color:#60a5fa; font-weight:700; font-size:12px; letter-spacing:1.2px; margin-bottom:8px;">
                    GESTÃO DE CANTEIROS • MULTIEMPRESA NA NUVEM
                </div>
                <h1 style="color:#ffffff; font-size:32px; line-height:1.2; margin-bottom:14px;">
                    Controle total do almoxarifado, EPIs, equipamentos e custos de cada obra.
                </h1>
                <p style="color:#cbd5e1; font-size:15px; line-height:1.6; margin-bottom:20px;">
                    Substitua planilhas soltas por rastreabilidade real no canteiro: saiba exatamente quem retirou cada ferramenta,
                    quais equipamentos estão <strong>em funcionamento ou quebrados</strong>, se são <strong>próprios ou alugados</strong>
                    e o saldo financeiro consolidado por obra.
                </p>
                <div style="display:flex; gap:18px; flex-wrap:wrap; font-size:13px; color:#e2e8f0;">
                    <span>✅ Acesso isolado por obra</span>
                    <span>✅ Controle de CA e EPIs</span>
                    <span>✅ Relatórios executivos em 1 clique</span>
                </div>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_login:
        with st.container(border=True):
            st.markdown("### 🔐 Acessar Plataforma")
            st.caption("Entre com suas credenciais corporativas.")
            with st.form("form_login"):
                login_input = st.text_input("Usuário", placeholder="")
                senha_input = st.text_input("Senha", type="password", placeholder="Digite sua senha")
                submitted = st.form_submit_button("ENTRAR NO SISTEMA", use_container_width=True, type="primary")

                if submitted:
                    db = get_db()
                    try:
                        user = (
                            db.query(Usuario)
                            .filter(Usuario.login == login_input.strip(), Usuario.senha == senha_input.strip())
                            .first()
                        )
                        if not user:
                            st.error("Usuário ou senha inválidos.")
                        elif not user.ativo:
                            st.error("Este usuário está desativado. Procure o gestor Master.")
                        else:
                            if user.perfil != "super_admin" and user.empresa_id:
                                emp = db.query(Empresa).filter(Empresa.id == user.empresa_id).first()
                                if not emp or not emp.ativa:
                                    st.error("Acesso da empresa suspenso/bloqueado. Entre em contato com o suporte.")
                                    return
                            st.session_state["usuario_id"] = user.id
                            st.session_state["usuario_nome"] = user.nome
                            st.session_state["usuario_login"] = user.login
                            st.session_state["usuario_perfil"] = user.perfil
                            st.session_state["usuario_empresa_id"] = user.empresa_id
                            st.session_state["usuario_obra_id"] = user.obra_id
                            st.rerun()
                    finally:
                        db.close()

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("### Módulos Integrados")
    c1, c2, c3, c4 = st.columns(4)
    with c1:
        st.markdown(
            """<div id="almoxarifado" class="mod-card">
            <h4>📦 01. Almoxarifado</h4>
            <p style="font-size:13px; color:#475569;">Entradas, baixas de consumo por canteiro, estoque mínimo e saldo físico atualizado em tempo real.</p>
            </div>""",
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """<div id="epis" class="mod-card">
            <h4>🦺 02. Segurança (EPIs)</h4>
            <p style="font-size:13px; color:#475569;">Ficha digital de entrega por colaborador com registro de Certificado de Aprovação (CA) e validade.</p>
            </div>""",
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            """<div id="ferramentas" class="mod-card">
            <h4>🛠️ 03. Ferramentas</h4>
            <p style="font-size:13px; color:#475569;">Cautela e devolução de máquinas, status operacional (funcionando/quebrado) e controle de itens próprios ou alugados.</p>
            </div>""",
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            """<div id="custos-patrimonio" class="mod-card">
            <h4>💰 04. Custos e Patrimônio</h4>
            <p style="font-size:13px; color:#475569;">Visão financeira consolidada por obra, curva de peso percentual e exportação corporativa.</p>
            </div>""",
            unsafe_allow_html=True,
        )

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("### Diferenciais OBRACONTROL")
    d1, d2, d3, d4 = st.columns(4)
    d1.markdown('<div class="diff-card"><strong>⚡ Implantação no Mesmo Dia</strong><br><span style="font-size:12px; color:#475569;">Ambiente liberado em minutos, sem burocracia ou configurações demoradas.</span></div>', unsafe_allow_html=True)
    d2.markdown('<div class="diff-card"><strong>📱 Sem Equipamentos Caros</strong><br><span style="font-size:12px; color:#475569;">Roda direto no navegador do computador ou celular do almoxarife.</span></div>', unsafe_allow_html=True)
    d3.markdown('<div class="diff-card"><strong>📊 Saldo em Reais por Obra</strong><br><span style="font-size:12px; color:#475569;">Saiba quanto dinheiro está parado em materiais, EPIs e ferramentas em cada canteiro.</span></div>', unsafe_allow_html=True)
    d4.markdown('<div class="diff-card"><strong>🔒 Acesso Isolado por Canteiro</strong><br><span style="font-size:12px; color:#475569;">Cada almoxarife enxerga apenas a sua obra; o Master acompanha tudo.</span></div>', unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    assunto = urllib.parse.quote("Solicitação de Implantação / Teste Gratuito - OBRACONTROL")
    corpo = urllib.parse.quote(
        "Olá, equipe OBRACONTROL!\n\n"
        "Gostaria de solicitar a implantação / teste gratuito da plataforma:\n"
        "- Nome da Empresa:\n"
        "- CNPJ:\n"
        "- Responsável Master:\n"
        "- E-mail:\n"
        "- Telefone/WhatsApp:\n"
        "- Cidade/UF:\n"
        "- Quantidade estimada de obras:\n"
    )
    mailto_link = f"mailto:suportealm2@gmail.com?subject={assunto}&body={corpo}"

    st.markdown(
        f"""
        <div style="background:#0f172a; color:#ffffff; padding:24px; border-radius:12px; display:flex; justify-content:space-between; align-items:center; flex-wrap:wrap; gap:16px;">
            <div>
                <div style="font-size:18px; font-weight:800;">Quer testar o OBRACONTROL gratuitamente na sua obra?</div>
                <div style="font-size:13px; color:#cbd5e1;">Solicite agora a criação do ambiente exclusivo da sua empresa com suporte direto.</div>
            </div>
            <a href="{mailto_link}" style="background:#2563eb; color:#ffffff; padding:12px 22px; border-radius:8px; text-decoration:none; font-weight:700; font-size:14px;">
                SOLICITAR IMPLANTAÇÃO
            </a>
        </div>
        """,
        unsafe_allow_html=True,
    )


# ==============================================================================
# APLICAÇÃO INTERNA (AUTENTICADA)
# ==============================================================================
def render_app():
    st.markdown(
        """
        <style>
        [data-testid="stSidebar"] {background-color: #050B14;}
        [data-testid="stSidebar"] * {color: #f8fafc;}
        [data-testid="stSidebar"] input, [data-testid="stSidebar"] select {color: #0f172a !important;}
        div[role="radiogroup"] label > div:first-child {display: none !important;}
        div[role="radiogroup"] label {
            padding: 8px 12px; border-radius: 8px; margin-bottom: 4px;
            background: rgba(255,255,255,0.04); border: 1px solid rgba(255,255,255,0.06);
        }
        div[role="radiogroup"] label:hover {background: rgba(37,99,235,0.25);}
        </style>
        """,
        unsafe_allow_html=True,
    )

    perfil = st.session_state["usuario_perfil"]
    user_id = st.session_state["usuario_id"]
    user_nome = st.session_state["usuario_nome"]
    user_empresa_id = st.session_state["usuario_empresa_id"]
    user_obra_id = st.session_state["usuario_obra_id"]

    db = get_db()
    try:
        # ----------------------------------------------------------------------
        # SIDEBAR: IDENTIDADE, SELETOR DE EMPRESA (DEV) E FILTRO DE OBRA
        # ----------------------------------------------------------------------
        with st.sidebar:
            st.markdown(
                """
                <div style="padding:6px 0 12px 0; border-bottom:1px solid rgba(255,255,255,0.12);">
                    <div style="font-size:18px; font-weight:800; color:#ffffff;">OBRACONTROL</div>
                    <div style="font-size:10px; font-weight:700; color:#60a5fa; letter-spacing:1px;">PLATAFORMA DE ENGENHARIA</div>
                </div>
                """,
                unsafe_allow_html=True,
            )

            empresa_ativa_id = user_empresa_id
            empresa_ativa_nome = "Visão Global (Todas as Empresas)"

            if perfil == "super_admin":
                empresas = db.query(Empresa).order_by(Empresa.nome).all()
                opcoes_emp = {"Visão Global (Todas as Empresas)": None}
                for e in empresas:
                    opcoes_emp[f"{e.nome} ({'Ativa' if e.ativa else 'Bloqueada'})"] = e.id
                escolha_emp = st.selectbox("🏢 Empresa Ativa (SaaS)", list(opcoes_emp.keys()))
                empresa_ativa_id = opcoes_emp[escolha_emp]
                if empresa_ativa_id:
                    emp_obj = db.query(Empresa).filter(Empresa.id == empresa_ativa_id).first()
                    empresa_ativa_nome = emp_obj.nome if emp_obj else escolha_emp
            else:
                emp_obj = db.query(Empresa).filter(Empresa.id == user_empresa_id).first()
                empresa_ativa_nome = emp_obj.nome if emp_obj else "Empresa"

            # Filtro de Obra
            obra_ativa_id = None
            obra_ativa_nome = "Todas as Obras"

            if perfil == "obra":
                obra_obj = db.query(Obra).filter(Obra.id == user_obra_id).first()
                obra_ativa_id = user_obra_id
                obra_ativa_nome = f"{obra_obj.codigo} - {obra_obj.nome}" if obra_obj else "Obra Vinculada"
                st.info(f"🏗️ **Obra:** {obra_ativa_nome}")
            else:
                q_obras = db.query(Obra)
                if empresa_ativa_id:
                    q_obras = q_obras.filter(Obra.empresa_id == empresa_ativa_id)
                obras_disp = q_obras.order_by(Obra.codigo).all()
                opcoes_obra = {"Todas as Obras": None}
                for o in obras_disp:
                    opcoes_obra[f"{o.codigo} - {o.nome}"] = o.id
                escolha_obra = st.selectbox("🏗️ Escopo de Obra", list(opcoes_obra.keys()))
                obra_ativa_id = opcoes_obra[escolha_obra]
                obra_ativa_nome = escolha_obra

            # Menu de Navegação
            menus = []
            if perfil == "super_admin":
                menus.append("🌐 Painel SaaS (Empresas)")
            menus.extend(
                [
                    "📊 Dashboard Gerencial",
                    "📦 Materiais e Estoque",
                    "💰 Custos e Patrimônio",
                    "🦺 Controle de EPIs",
                    "🛠️ Equipamentos e Ferramentas",
                    "👷 Colaboradores",
                ]
            )
            if perfil in ("super_admin", "master"):
                menus.append("🏗️ Obras e Acessos")

            menu_selecionado = st.radio("Navegação", menus, label_visibility="collapsed")

            st.markdown("---")
            st.caption(f"👤 **{user_nome}** (`{perfil}`)")
            st.caption(f"🏢 {empresa_ativa_nome}")
            if st.button("🚪 Sair do Sistema", use_container_width=True):
                for k in list(st.session_state.keys()):
                    del st.session_state[k]
                st.rerun()

        # Helpers de filtro por escopo
        def filtrar_escopo(query, model):
            if empresa_ativa_id is not None and hasattr(model, "empresa_id"):
                query = query.filter(model.empresa_id == empresa_ativa_id)
            if obra_ativa_id is not None and hasattr(model, "obra_id"):
                query = query.filter(model.obra_id == obra_ativa_id)
            return query

        def obter_obras_validas():
            q = db.query(Obra)
            if empresa_ativa_id is not None:
                q = q.filter(Obra.empresa_id == empresa_ativa_id)
            if obra_ativa_id is not None:
                q = q.filter(Obra.id == obra_ativa_id)
            return q.order_by(Obra.codigo).all()

        # ======================================================================
        # MÓDULO 1: PAINEL SAAS (EXCLUSIVO SUPER_ADMIN)
        # ======================================================================
        if menu_selecionado == "🌐 Painel SaaS (Empresas)" and perfil == "super_admin":
            st.title("🌐 Painel SaaS — Administração Global")
            empresas = db.query(Empresa).order_by(Empresa.id.desc()).all()
            total_obras = db.query(Obra).count()
            total_users = db.query(Usuario).filter(Usuario.ativo == True).count()

            m1, m2, m3, m4 = st.columns(4)
            m1.metric("Empresas Cadastradas", len(empresas))
            m2.metric("Empresas Ativas", sum(1 for e in empresas if e.ativa))
            m3.metric("Obras na Plataforma", total_obras)
            m4.metric("Usuários Ativos", total_users)

            tab_cad, tab_lista = st.tabs(["➕ Nova Empresa & Master", "📋 Empresas Cadastradas"])
            with tab_cad:
                with st.form("form_nova_empresa"):
                    c1, c2 = st.columns(2)
                    emp_nome = c1.text_input("Nome / Razão Social da Empresa *")
                    emp_cnpj = c2.text_input("CNPJ")
                    c3, c4 = st.columns(2)
                    emp_plano = c3.selectbox("Plano", ["Starter", "Pro", "Enterprise"])
                    emp_email = c4.text_input("E-mail de Contato")

                    st.markdown("**Primeiro Acesso Master da Empresa:**")
                    u1, u2, u3 = st.columns(3)
                    m_nome = u1.text_input("Nome do Responsável Master *")
                    m_login = u2.text_input("Login Master *")
                    m_senha = u3.text_input("Senha Inicial *", value="123456")

                    if st.form_submit_button("Cadastrar Empresa e Liberar Acesso", type="primary"):
                        if not emp_nome or not m_nome or not m_login or not m_senha:
                            st.error("Preencha todos os campos obrigatórios (*).")
                        elif db.query(Usuario).filter(Usuario.login == m_login.strip()).first():
                            st.error("Este login já está em uso por outro usuário.")
                        else:
                            nova_emp = Empresa(
                                nome=emp_nome.strip(),
                                cnpj=emp_cnpj.strip(),
                                plano=emp_plano,
                                email_contato=emp_email.strip(),
                                ativa=True,
                            )
                            db.add(nova_emp)
                            db.flush()

                            novo_master = Usuario(
                                empresa_id=nova_emp.id,
                                obra_id=None,
                                nome=m_nome.strip(),
                                login=m_login.strip(),
                                senha=m_senha.strip(),
                                perfil="master",
                                ativo=True,
                            )
                            db.add(novo_master)
                            registrar_auditoria(
                                db,
                                nova_emp.id,
                                nova_emp.nome,
                                user_id,
                                user_nome,
                                perfil,
                                "EMPRESA",
                                "CRIACAO",
                                nova_emp.cnpj or f"ID-{nova_emp.id}",
                                nova_emp.nome,
                                f"Plano: {emp_plano} | Master criado: {m_login.strip()}",
                            )
                            registrar_auditoria(
                                db,
                                nova_emp.id,
                                nova_emp.nome,
                                user_id,
                                user_nome,
                                perfil,
                                "USUARIO",
                                "CRIACAO",
                                m_login.strip(),
                                m_nome.strip(),
                                "Perfil: master (criação inicial da empresa)",
                            )
                            db.commit()
                            st.success(f"Empresa '{emp_nome}' e acesso master '{m_login}' criados com sucesso!")
                            st.rerun()

            with tab_lista:
                for e in empresas:
                    with st.container(border=True):
                        col_a, col_b, col_c = st.columns([3, 1, 1])
                        status_txt = "🟢 ATIVA" if e.ativa else "🔴 BLOQUEADA"
                        col_a.markdown(f"**{e.nome}** • CNPJ: `{e.cnpj or '-'}` • Plano: `{e.plano}` • {status_txt}")
                        if col_b.button("Ativar / Bloquear", key=f"tog_emp_{e.id}"):
                            e.ativa = not e.ativa
                            db.commit()
                            st.rerun()
                        if col_c.button("🗑️ Excluir", key=f"del_emp_{e.id}"):
                            registrar_auditoria(
                                db,
                                e.id,
                                e.nome,
                                user_id,
                                user_nome,
                                perfil,
                                "EMPRESA",
                                "EXCLUSAO",
                                e.cnpj or f"ID-{e.id}",
                                e.nome,
                                "Exclusão de empresa pelo painel super_admin",
                            )
                            db.query(Usuario).filter(Usuario.empresa_id == e.id).delete()
                            db.query(Obra).filter(Obra.empresa_id == e.id).delete()
                            db.delete(e)
                            db.commit()
                            st.rerun()

        # ======================================================================
        # MÓDULO 2: DASHBOARD GERENCIAL
        # ======================================================================
        elif menu_selecionado == "📊 Dashboard Gerencial":
            st.title("📊 Dashboard Gerencial")
            st.caption(f"Empresa: **{empresa_ativa_nome}** | Escopo: **{obra_ativa_nome}**")

            mats = filtrar_escopo(db.query(Material), Material).all()
            epis = filtrar_escopo(db.query(EPI), EPI).all()
            equips = filtrar_escopo(db.query(Equipamento), Equipamento).all()

            val_mats = sum(m.estoque_atual * m.valor_unitario for m in mats)
            val_epis = sum(e.estoque_atual * e.valor_unitario for e in epis)
            val_equips = sum(q.qtd_total * q.valor_unitario for q in equips)
            total_patrimonio = val_mats + val_epis + val_equips

            k1, k2, k3, k4 = st.columns(4)
            k1.metric("Saldo Materiais", f"R$ {val_mats:,.2f}")
            k2.metric("Saldo EPIs", f"R$ {val_epis:,.2f}")
            k3.metric("Patrimônio Equipamentos", f"R$ {val_equips:,.2f}")
            k4.metric("Total Consolidado", f"R$ {total_patrimonio:,.2f}")

            st.markdown("---")
            st.subheader("🛠️ Resumo Rápido da Frota / Ferramentas (Status e Posse)")
            total_un_eqp = sum(q.qtd_total for q in equips)
            func_un = sum(q.qtd_total for q in equips if (q.status_operacional or "EM FUNCIONAMENTO") == "EM FUNCIONAMENTO")
            queb_un = sum(q.qtd_total for q in equips if q.status_operacional == "QUEBRADO")
            prop_un = sum(q.qtd_total for q in equips if (q.tipo_posse or "PROPRIO") == "PROPRIO")
            alug_un = sum(q.qtd_total for q in equips if q.tipo_posse == "ALUGADO")

            e1, e2, e3, e4, e5 = st.columns(5)
            e1.metric("Total Equipamentos", total_un_eqp)
            e2.metric("🟢 Em Funcionamento", func_un)
            e3.metric("🔴 Quebrados", queb_un)
            e4.metric("🏢 Próprios", prop_un)
            e5.metric("🏷️ Alugados", alug_un)

        # ======================================================================
        # MÓDULO 3: MATERIAIS E ESTOQUE
        # ======================================================================
        elif menu_selecionado == "📦 Materiais e Estoque":
            st.title("📦 Materiais e Estoque")
            obras_validas = obter_obras_validas()

            tab_est, tab_mov, tab_cad = st.tabs(["📋 Posição de Estoque", "🔄 Entrada / Saída", "➕ Cadastrar Material"])

            with tab_est:
                mats = filtrar_escopo(db.query(Material), Material).all()
                mapa_obras = {o.id: f"{o.codigo} - {o.nome}" for o in db.query(Obra).all()}
                rows = [
                    {
                        "Obra": mapa_obras.get(m.obra_id, "-"),
                        "Código": m.codigo,
                        "Material": m.nome,
                        "Unid.": m.unidade,
                        "Estoque Atual": m.estoque_atual,
                        "Mínimo": m.estoque_minimo,
                        "Status": "⚠️ BAIXO" if m.estoque_atual <= m.estoque_minimo else "✅ OK",
                        "Valor Unit. (R$)": round(m.valor_unitario, 2),
                        "Valor Total (R$)": round(m.estoque_atual * m.valor_unitario, 2),
                    }
                    for m in mats
                ]
                df_m = pd.DataFrame(rows)
                st.dataframe(df_m, use_container_width=True, hide_index=True)
                if not df_m.empty:
                    st.download_button("📥 Exportar Estoque (CSV)", to_csv_bytes(df_m), "estoque_materiais.csv", "text/csv")

            with tab_mov:
                mats = filtrar_escopo(db.query(Material), Material).all()
                if not mats:
                    st.info("Cadastre um material primeiro.")
                else:
                    with st.form("form_mov_mat"):
                        op_m = {f"{m.codigo} - {m.nome} (Saldo: {m.estoque_atual} {m.unidade})": m for m in mats}
                        sel_m = st.selectbox("Material", list(op_m.keys()))
                        c1, c2, c3 = st.columns(3)
                        tipo_mov = c1.selectbox("Operação", ["ENTRADA", "SAIDA"])
                        qtd_mov = c2.number_input("Quantidade", min_value=0.1, step=1.0)
                        obs_mov = c3.text_input("Observação / Destino")
                        if st.form_submit_button("Registrar Movimentação", type="primary"):
                            m_obj = op_m[sel_m]
                            if tipo_mov == "SAIDA" and qtd_mov > m_obj.estoque_atual:
                                st.error("Saldo insuficiente em estoque para esta saída.")
                            else:
                                m_obj.estoque_atual += qtd_mov if tipo_mov == "ENTRADA" else -qtd_mov
                                mov = MovimentacaoMaterial(
                                    empresa_id=m_obj.empresa_id,
                                    obra_id=m_obj.obra_id,
                                    material_id=m_obj.id,
                                    tipo=tipo_mov,
                                    quantidade=qtd_mov,
                                    valor_unitario=m_obj.valor_unitario,
                                    responsavel=user_nome,
                                    observacao=obs_mov,
                                )
                                db.add(mov)
                                db.commit()
                                st.success("Movimentação registrada com sucesso!")
                                st.rerun()

            with tab_cad:
                if not obras_validas:
                    st.warning("Selecione uma empresa com obra cadastrada.")
                else:
                    with st.form("form_cad_mat"):
                        op_o = {f"{o.codigo} - {o.nome}": o for o in obras_validas}
                        sel_o = st.selectbox("Obra *", list(op_o.keys()))
                        c1, c2, c3 = st.columns(3)
                        cod = c1.text_input("Código *")
                        nome = c2.text_input("Descrição do Material *")
                        unid = c3.selectbox("Unidade", ["UN", "SC", "KG", "M", "M²", "M³", "BR", "CX", "LT"])
                        c4, c5, c6 = st.columns(3)
                        qtd_ini = c4.number_input("Estoque Inicial", min_value=0.0, step=1.0)
                        qtd_min = c5.number_input("Estoque Mínimo", min_value=0.0, step=1.0)
                        val_un = c6.number_input("Valor Unitário (R$)", min_value=0.0, step=1.0)
                        if st.form_submit_button("Salvar Material", type="primary"):
                            if not cod or not nome:
                                st.error("Informe código e descrição.")
                            else:
                                o_obj = op_o[sel_o]
                                novo_m = Material(
                                    empresa_id=o_obj.empresa_id,
                                    obra_id=o_obj.id,
                                    codigo=cod.strip(),
                                    nome=nome.strip(),
                                    unidade=unid,
                                    estoque_atual=qtd_ini,
                                    estoque_minimo=qtd_min,
                                    valor_unitario=val_un,
                                )
                                db.add(novo_m)
                                db.commit()
                                st.success("Material cadastrado!")
                                st.rerun()

        # ======================================================================
        # MÓDULO 4: CUSTOS E PATRIMÔNIO
        # ======================================================================
        elif menu_selecionado == "💰 Custos e Patrimônio":
            st.title("💰 Custos e Patrimônio")
            t1, t2, t3, t4 = st.tabs(
                ["🏗️ Consolidado por Obra", "📦 Custos Materiais", "🦺 Custos EPIs", "🛠️ Patrimônio Equipamentos"]
            )
            obras_validas = obter_obras_validas()

            with t1:
                rows_c = []
                for o in obras_validas:
                    vm = sum(m.estoque_atual * m.valor_unitario for m in db.query(Material).filter(Material.obra_id == o.id).all())
                    ve = sum(e.estoque_atual * e.valor_unitario for e in db.query(EPI).filter(EPI.obra_id == o.id).all())
                    vq = sum(q.qtd_total * q.valor_unitario for q in db.query(Equipamento).filter(Equipamento.obra_id == o.id).all())
                    rows_c.append(
                        {
                            "Obra": f"{o.codigo} - {o.nome}",
                            "Materiais (R$)": round(vm, 2),
                            "EPIs (R$)": round(ve, 2),
                            "Equipamentos (R$)": round(vq, 2),
                            "Total Atual (R$)": round(vm + ve + vq, 2),
                        }
                    )
                df_c = pd.DataFrame(rows_c)
                render_relatorio_corporativo("Consolidado de Custos e Patrimônio por Obra", empresa_ativa_nome, obra_ativa_nome, df_c, {})
                if not df_c.empty:
                    st.download_button("📥 Exportar CSV", to_csv_bytes(df_c), "consolidado_custos_patrimonio_obras.csv", "text/csv")

            with t2:
                mats = filtrar_escopo(db.query(Material), Material).all()
                tot = sum(m.estoque_atual * m.valor_unitario for m in mats) or 1.0
                df_cm = pd.DataFrame(
                    [
                        {
                            "Código": m.codigo,
                            "Material": m.nome,
                            "Saldo": m.estoque_atual,
                            "Valor Total (R$)": round(m.estoque_atual * m.valor_unitario, 2),
                            "Peso no Estoque (%)": round((m.estoque_atual * m.valor_unitario / tot) * 100, 2),
                        }
                        for m in mats
                    ]
                )
                st.dataframe(df_cm, use_container_width=True, hide_index=True)

            with t3:
                epis = filtrar_escopo(db.query(EPI), EPI).all()
                tot = sum(e.estoque_atual * e.valor_unitario for e in epis) or 1.0
                df_ce = pd.DataFrame(
                    [
                        {
                            "Código": e.codigo,
                            "EPI": e.nome,
                            "CA": e.ca,
                            "Saldo": e.estoque_atual,
                            "Valor Total (R$)": round(e.estoque_atual * e.valor_unitario, 2),
                            "Peso (%)": round((e.estoque_atual * e.valor_unitario / tot) * 100, 2),
                        }
                        for e in epis
                    ]
                )
                st.dataframe(df_ce, use_container_width=True, hide_index=True)

            with t4:
                equips = filtrar_escopo(db.query(Equipamento), Equipamento).all()
                tot = sum(q.qtd_total * q.valor_unitario for q in equips) or 1.0
                df_cq = pd.DataFrame(
                    [
                        {
                            "Código": q.codigo,
                            "Equipamento": q.nome,
                            "Posse": badge_posse_equipamento(q.tipo_posse, q.empresa_locadora),
                            "Condição": badge_status_equipamento(q.status_operacional),
                            "Qtd Total": q.qtd_total,
                            "Patrimônio (R$)": round(q.qtd_total * q.valor_unitario, 2),
                            "Peso (%)": round((q.qtd_total * q.valor_unitario / tot) * 100, 2),
                        }
                        for q in equips
                    ]
                )
                st.dataframe(df_cq, use_container_width=True, hide_index=True)

        # ======================================================================
        # MÓDULO 5: CONTROLE DE EPIs
        # ======================================================================
        elif menu_selecionado == "🦺 Controle de EPIs":
            st.title("🦺 Controle de EPIs")
            obras_validas = obter_obras_validas()
            tab_inv, tab_ent, tab_cad = st.tabs(["📋 Estoque de EPIs", "👷 Entregar EPI", "➕ Cadastrar EPI"])

            with tab_inv:
                epis = filtrar_escopo(db.query(EPI), EPI).all()
                df_e = pd.DataFrame(
                    [
                        {
                            "Código": e.codigo,
                            "EPI": e.nome,
                            "CA": e.ca,
                            "Validade CA": e.validade_ca,
                            "Disponível": e.estoque_atual,
                            "Valor Unit. (R$)": e.valor_unitario,
                        }
                        for e in epis
                    ]
                )
                st.dataframe(df_e, use_container_width=True, hide_index=True)

            with tab_ent:
                epis = filtrar_escopo(db.query(EPI), EPI).all()
                colabs = filtrar_escopo(db.query(Colaborador), Colaborador).all()
                if not epis or not colabs:
                    st.info("Cadastre EPIs e Colaboradores na obra para registrar entregas.")
                else:
                    with st.form("form_entrega_epi"):
                        op_e = {f"{e.codigo} - {e.nome} (CA {e.ca} | Disp: {e.estoque_atual})": e for e in epis}
                        op_c = {f"{c.matricula} - {c.nome} ({c.funcao})": c for c in colabs}
                        sel_e = st.selectbox("EPI", list(op_e.keys()))
                        sel_c = st.selectbox("Colaborador", list(op_c.keys()))
                        qtd = st.number_input("Quantidade", min_value=1, step=1, value=1)
                        obs = st.text_input("Observação")
                        if st.form_submit_button("Registrar Entrega de EPI", type="primary"):
                            e_obj = op_e[sel_e]
                            c_obj = op_c[sel_c]
                            if qtd > e_obj.estoque_atual:
                                st.error("Quantidade indisponível em estoque.")
                            else:
                                e_obj.estoque_atual -= qtd
                                ent = EntregaEPI(
                                    empresa_id=e_obj.empresa_id,
                                    obra_id=e_obj.obra_id,
                                    epi_id=e_obj.id,
                                    colaborador_id=c_obj.id,
                                    quantidade=qtd,
                                    responsavel_entrega=user_nome,
                                    observacao=obs,
                                )
                                db.add(ent)
                                db.commit()
                                st.success("Entrega de EPI registrada!")
                                st.rerun()

            with tab_cad:
                if obras_validas:
                    with st.form("form_cad_epi"):
                        op_o = {f"{o.codigo} - {o.nome}": o for o in obras_validas}
                        sel_o = st.selectbox("Obra *", list(op_o.keys()))
                        c1, c2, c3 = st.columns(3)
                        cod = c1.text_input("Código *")
                        nome = c2.text_input("Descrição do EPI *")
                        ca = c3.text_input("Número do CA")
                        c4, c5, c6 = st.columns(3)
                        val_ca = c4.text_input("Validade CA (DD/MM/AAAA)")
                        qtd = c5.number_input("Quantidade Inicial", min_value=0, step=1)
                        vu = c6.number_input("Valor Unitário (R$)", min_value=0.0, step=1.0)
                        if st.form_submit_button("Salvar EPI", type="primary"):
                            if cod and nome:
                                o_obj = op_o[sel_o]
                                db.add(
                                    EPI(
                                        empresa_id=o_obj.empresa_id,
                                        obra_id=o_obj.id,
                                        codigo=cod.strip(),
                                        nome=nome.strip(),
                                        ca=ca.strip(),
                                        validade_ca=val_ca.strip(),
                                        estoque_atual=qtd,
                                        valor_unitario=vu,
                                    )
                                )
                                db.commit()
                                st.success("EPI cadastrado!")
                                st.rerun()

        # ======================================================================
        # MÓDULO 6: EQUIPAMENTOS E FERRAMENTAS (COM STATUS QUEBRADO/FUNCIONANDO E ALUGADO/PRÓPRIO)
        # ======================================================================
        elif menu_selecionado == "🛠️ Equipamentos e Ferramentas":
            st.title("🛠️ Equipamentos e Ferramentas")
            obras_validas = obter_obras_validas()
            mapa_obras = {o.id: f"{o.codigo} - {o.nome}" for o in db.query(Obra).all()}

            tab_inv, tab_cautela, tab_dev, tab_hist, tab_cad = st.tabs(
                [
                    "📋 Inventário & Condição",
                    "📤 Entrega / Cautela",
                    "📥 Devolução",
                    "📑 Histórico de Movimentações",
                    "➕ Cadastrar Equipamento",
                ]
            )

            # --- ABA 1: INVENTÁRIO, FILTRO DE CONDIÇÃO/POSSE E ATUALIZAÇÃO RÁPIDA ---
            with tab_inv:
                equips = filtrar_escopo(db.query(Equipamento), Equipamento).all()

                f1, f2 = st.columns(2)
                filtro_cond = f1.selectbox("Filtrar por Condição Operacional", ["TODOS", "EM FUNCIONAMENTO", "QUEBRADO"])
                filtro_posse = f2.selectbox("Filtrar por Tipo de Posse", ["TODOS", "PROPRIO", "ALUGADO"])

                equips_filtrados = []
                for q in equips:
                    cond_atual = (q.status_operacional or "EM FUNCIONAMENTO").upper()
                    posse_atual = (q.tipo_posse or "PROPRIO").upper()
                    if filtro_cond != "TODOS" and cond_atual != filtro_cond:
                        continue
                    if filtro_posse != "TODOS" and posse_atual != filtro_posse:
                        continue
                    equips_filtrados.append(q)

                rows_eq = [
                    {
                        "Obra": mapa_obras.get(q.obra_id, "-"),
                        "Código": q.codigo,
                        "Equipamento": q.nome,
                        "Categoria": q.categoria or "-",
                        "Condição": badge_status_equipamento(q.status_operacional),
                        "Posse": badge_posse_equipamento(q.tipo_posse, q.empresa_locadora),
                        "Locadora": q.empresa_locadora or "-",
                        "Qtd Total": q.qtd_total,
                        "Disponível": q.qtd_disponivel,
                        "Valor Unit. (R$)": round(q.valor_unitario, 2),
                    }
                    for q in equips_filtrados
                ]
                df_eq = pd.DataFrame(rows_eq)
                st.dataframe(df_eq, use_container_width=True, hide_index=True)

                if not df_eq.empty:
                    st.download_button(
                        "📥 Exportar Inventário de Equipamentos (CSV)",
                        to_csv_bytes(df_eq),
                        "inventario_equipamentos.csv",
                        "text/csv",
                    )

                st.markdown("---")
                st.subheader("🔧 Atualizar Condição (Funcionando / Quebrado) ou Posse (Próprio / Alugado)")
                if equips:
                    with st.form("form_atualizar_equipamento"):
                        op_eq_edit = {
                            f"{q.codigo} - {q.nome} [{badge_status_equipamento(q.status_operacional)} | {badge_posse_equipamento(q.tipo_posse, q.empresa_locadora)}]": q
                            for q in equips
                        }
                        sel_eq_edit = st.selectbox("Selecione o Equipamento", list(op_eq_edit.keys()))
                        eq_sel_obj = op_eq_edit[sel_eq_edit]

                        c_ed1, c_ed2, c_ed3 = st.columns(3)
                        novo_status_op = c_ed1.selectbox(
                            "Condição Operacional",
                            ["EM FUNCIONAMENTO", "QUEBRADO"],
                            index=0 if (eq_sel_obj.status_operacional or "EM FUNCIONAMENTO") == "EM FUNCIONAMENTO" else 1,
                        )
                        nova_posse = c_ed2.selectbox(
                            "Propriedade / Posse",
                            ["PROPRIO", "ALUGADO"],
                            index=0 if (eq_sel_obj.tipo_posse or "PROPRIO") == "PROPRIO" else 1,
                        )
                        nova_locadora = c_ed3.text_input(
                            "Empresa Locadora (se alugado)",
                            value=eq_sel_obj.empresa_locadora or "",
                            placeholder="Ex: Casa do Construtor / Mills",
                        )

                        if st.form_submit_button("Salvar Alteração do Equipamento", type="primary"):
                            eq_sel_obj.status_operacional = novo_status_op
                            eq_sel_obj.tipo_posse = nova_posse
                            eq_sel_obj.empresa_locadora = nova_locadora.strip() if nova_posse == "ALUGADO" else ""
                            db.commit()
                            st.success(f"Equipamento '{eq_sel_obj.nome}' atualizado com sucesso!")
                            st.rerun()

            # --- ABA 2: ENTREGA / CAUTELA ---
            with tab_cautela:
                equips = filtrar_escopo(db.query(Equipamento), Equipamento).all()
                colabs = filtrar_escopo(db.query(Colaborador), Colaborador).all()
                if not equips or not colabs:
                    st.info("É necessário ter equipamentos e colaboradores cadastrados na obra.")
                else:
                    with st.form("form_cautela_eq"):
                        op_q = {
                            f"{q.codigo} - {q.nome} | {badge_status_equipamento(q.status_operacional)} | {badge_posse_equipamento(q.tipo_posse, q.empresa_locadora)} (Disp: {q.qtd_disponivel})": q
                            for q in equips
                        }
                        op_c = {f"{c.matricula} - {c.nome} ({c.funcao})": c for c in colabs}
                        sel_q = st.selectbox("Equipamento", list(op_q.keys()))
                        sel_c = st.selectbox("Colaborador", list(op_c.keys()))
                        qtd = st.number_input("Quantidade", min_value=1, step=1, value=1)
                        obs = st.text_input("Observação da Entrega")
                        if st.form_submit_button("Registrar Cautela", type="primary"):
                            q_obj = op_q[sel_q]
                            c_obj = op_c[sel_c]
                            if (q_obj.status_operacional or "EM FUNCIONAMENTO") == "QUEBRADO":
                                st.error("Este equipamento está marcado como QUEBRADO e não pode ser entregue até manutenção.")
                            elif qtd > q_obj.qtd_disponivel:
                                st.error("Quantidade indisponível no almoxarifado.")
                            else:
                                q_obj.qtd_disponivel -= qtd
                                cau = CautelaEquipamento(
                                    empresa_id=q_obj.empresa_id,
                                    obra_id=q_obj.obra_id,
                                    equipamento_id=q_obj.id,
                                    colaborador_id=c_obj.id,
                                    quantidade=qtd,
                                    status="EM USO",
                                    responsavel_entrega=user_nome,
                                    observacao=obs,
                                )
                                db.add(cau)
                                db.commit()
                                st.success("Cautela registrada com sucesso!")
                                st.rerun()

            # --- ABA 3: DEVOLUÇÃO ---
            with tab_dev:
                cautelas_abertas = filtrar_escopo(
                    db.query(CautelaEquipamento).filter(CautelaEquipamento.status == "EM USO"),
                    CautelaEquipamento,
                ).all()
                if not cautelas_abertas:
                    st.info("Nenhuma cautela em aberto no momento.")
                else:
                    mapa_q = {q.id: q for q in db.query(Equipamento).all()}
                    mapa_c = {c.id: c for c in db.query(Colaborador).all()}
                    with st.form("form_dev_eq"):
                        op_cau = {}
                        for ca in cautelas_abertas:
                            eq = mapa_q.get(ca.equipamento_id)
                            co = mapa_c.get(ca.colaborador_id)
                            label = f"#{ca.id} | {eq.codigo if eq else ''} - {eq.nome if eq else ''} → {co.nome if co else ''} (Qtd: {ca.quantidade})"
                            op_cau[label] = ca
                        sel_ca = st.selectbox("Cautela em Uso", list(op_cau.keys()))
                        cond_retorno = st.selectbox(
                            "Condição do Equipamento na Devolução",
                            ["EM FUNCIONAMENTO", "QUEBRADO"],
                        )
                        if st.form_submit_button("Confirmar Devolução", type="primary"):
                            ca_obj = op_cau[sel_ca]
                            ca_obj.status = "DEVOLVIDO"
                            ca_obj.data_devolucao = datetime.now()
                            ca_obj.responsavel_devolucao = user_nome
                            eq_obj = mapa_q.get(ca_obj.equipamento_id)
                            if eq_obj:
                                eq_obj.qtd_disponivel += ca_obj.quantidade
                                eq_obj.status_operacional = cond_retorno
                            db.commit()
                            st.success(f"Devolução confirmada! Condição registrada: {cond_retorno}.")
                            st.rerun()

            # --- ABA 4: HISTÓRICO ---
            with tab_hist:
                cautelas = filtrar_escopo(db.query(CautelaEquipamento), CautelaEquipamento).order_by(CautelaEquipamento.id.desc()).all()
                mapa_q = {q.id: q for q in db.query(Equipamento).all()}
                mapa_c = {c.id: c for c in db.query(Colaborador).all()}
                rows_h = []
                for ca in cautelas:
                    eq = mapa_q.get(ca.equipamento_id)
                    co = mapa_c.get(ca.colaborador_id)
                    rows_h.append(
                        {
                            "ID": ca.id,
                            "Data Entrega": ca.data_entrega.strftime("%d/%m/%Y %H:%M") if ca.data_entrega else "-",
                            "Equipamento": f"{eq.codigo} - {eq.nome}" if eq else "-",
                            "Posse": badge_posse_equipamento(eq.tipo_posse, eq.empresa_locadora) if eq else "-",
                            "Condição Atual": badge_status_equipamento(eq.status_operacional) if eq else "-",
                            "Colaborador": co.nome if co else "-",
                            "Qtd": ca.quantidade,
                            "Status Cautela": ca.status,
                            "Data Devolução": ca.data_devolucao.strftime("%d/%m/%Y %H:%M") if ca.data_devolucao else "-",
                        }
                    )
                df_h = pd.DataFrame(rows_h)
                st.dataframe(df_h, use_container_width=True, hide_index=True)
                if not df_h.empty:
                    st.download_button("📥 Exportar Histórico (CSV)", to_csv_bytes(df_h), "historico_equipamentos.csv", "text/csv")

            # --- ABA 5: CADASTRAR NOVO EQUIPAMENTO ---
            with tab_cad:
                if not obras_validas:
                    st.warning("Nenhuma obra disponível para cadastro.")
                else:
                    with st.form("form_cad_eq"):
                        op_o = {f"{o.codigo} - {o.nome}": o for o in obras_validas}
                        sel_o = st.selectbox("Obra *", list(op_o.keys()))
                        c1, c2, c3 = st.columns(3)
                        cod = c1.text_input("Código Patrimonial *")
                        nome = c2.text_input("Nome do Equipamento / Ferramenta *")
                        cat = c3.text_input("Categoria", value="Ferramenta Elétrica")

                        c4, c5, c6 = st.columns(3)
                        status_op_cad = c4.selectbox("Condição Operacional *", ["EM FUNCIONAMENTO", "QUEBRADO"])
                        tipo_posse_cad = c5.selectbox("Tipo de Posse *", ["PROPRIO", "ALUGADO"])
                        locadora_cad = c6.text_input("Empresa Locadora (preencher se ALUGADO)", placeholder="Ex: Casa do Construtor")

                        c7, c8 = st.columns(2)
                        qtd = c7.number_input("Quantidade Total *", min_value=1, step=1, value=1)
                        vu = c8.number_input("Valor Unitário / Referência (R$)", min_value=0.0, step=10.0)

                        if st.form_submit_button("Cadastrar Equipamento", type="primary"):
                            if not cod or not nome:
                                st.error("Informe o código e o nome do equipamento.")
                            else:
                                o_obj = op_o[sel_o]
                                novo_eq = Equipamento(
                                    empresa_id=o_obj.empresa_id,
                                    obra_id=o_obj.id,
                                    codigo=cod.strip(),
                                    nome=nome.strip(),
                                    categoria=cat.strip(),
                                    qtd_total=qtd,
                                    qtd_disponivel=qtd,
                                    valor_unitario=vu,
                                    status_operacional=status_op_cad,
                                    tipo_posse=tipo_posse_cad,
                                    empresa_locadora=locadora_cad.strip() if tipo_posse_cad == "ALUGADO" else "",
                                )
                                db.add(novo_eq)
                                db.commit()
                                st.success(f"Equipamento '{nome}' cadastrado ({status_op_cad} | {tipo_posse_cad})!")
                                st.rerun()

        # ======================================================================
        # MÓDULO 7: COLABORADORES
        # ======================================================================
        elif menu_selecionado == "👷 Colaboradores":
            st.title("👷 Colaboradores")
            obras_validas = obter_obras_validas()
            tab_l, tab_c = st.tabs(["📋 Equipe Cadastrada", "➕ Novo Colaborador"])

            with tab_l:
                colabs = filtrar_escopo(db.query(Colaborador), Colaborador).all()
                mapa_obras = {o.id: f"{o.codigo} - {o.nome}" for o in db.query(Obra).all()}
                df_col = pd.DataFrame(
                    [
                        {
                            "Obra": mapa_obras.get(c.obra_id, "-"),
                            "Matrícula": c.matricula,
                            "Nome": c.nome,
                            "Função": c.funcao or "-",
                        }
                        for c in colabs
                    ]
                )
                st.dataframe(df_col, use_container_width=True, hide_index=True)

            with tab_c:
                if obras_validas:
                    with st.form("form_cad_colab"):
                        op_o = {f"{o.codigo} - {o.nome}": o for o in obras_validas}
                        sel_o = st.selectbox("Obra *", list(op_o.keys()))
                        c1, c2, c3 = st.columns(3)
                        mat = c1.text_input("Matrícula *")
                        nome = c2.text_input("Nome Completo *")
                        func = c3.text_input("Função / Cargo")
                        if st.form_submit_button("Cadastrar Colaborador", type="primary"):
                            if mat and nome:
                                o_obj = op_o[sel_o]
                                db.add(
                                    Colaborador(
                                        empresa_id=o_obj.empresa_id,
                                        obra_id=o_obj.id,
                                        matricula=mat.strip(),
                                        nome=nome.strip(),
                                        funcao=func.strip(),
                                    )
                                )
                                db.commit()
                                st.success("Colaborador cadastrado!")
                                st.rerun()

        # ======================================================================
        # MÓDULO 8: OBRAS E ACESSOS + HISTÓRICO DE AUDITORIA (DEV E MASTER)
        # ======================================================================
        elif menu_selecionado == "🏗️ Obras e Acessos" and perfil in ("super_admin", "master"):
            st.title("🏗️ Obras, Acessos e Auditoria")
            st.caption(f"Empresa: **{empresa_ativa_nome}**")

            tab_obras, tab_users, tab_auditoria = st.tabs(
                [
                    "🏗️ Obras Cadastradas",
                    "🔐 Usuários e Permissões",
                    "📜 Histórico de Criação e Exclusão (Auditoria)",
                ]
            )

            # --- ABA 1: OBRAS ---
            with tab_obras:
                if not empresa_ativa_id:
                    st.info("Selecione uma empresa específica na barra lateral para cadastrar novas obras.")
                else:
                    with st.form("form_nova_obra"):
                        st.subheader("➕ Cadastrar Nova Obra")
                        c1, c2 = st.columns(2)
                        cod_o = c1.text_input("Código da Obra * (ex: OBRA-03)")
                        nome_o = c2.text_input("Nome da Obra *")
                        c3, c4 = st.columns(2)
                        cli_o = c3.text_input("Cliente / Contratante")
                        cid_o = c4.text_input("Cidade / UF")
                        if st.form_submit_button("Criar Obra", type="primary"):
                            if not cod_o or not nome_o:
                                st.error("Informe Código e Nome da Obra.")
                            else:
                                emp_obj = db.query(Empresa).filter(Empresa.id == empresa_ativa_id).first()
                                nova_o = Obra(
                                    empresa_id=empresa_ativa_id,
                                    codigo=cod_o.strip(),
                                    nome=nome_o.strip(),
                                    cliente=cli_o.strip(),
                                    cidade_uf=cid_o.strip(),
                                )
                                db.add(nova_o)
                                registrar_auditoria(
                                    db,
                                    empresa_ativa_id,
                                    emp_obj.nome if emp_obj else empresa_ativa_nome,
                                    user_id,
                                    user_nome,
                                    perfil,
                                    "OBRA",
                                    "CRIACAO",
                                    cod_o.strip(),
                                    nome_o.strip(),
                                    f"Cliente: {cli_o.strip() or '-'} | Local: {cid_o.strip() or '-'}",
                                )
                                db.commit()
                                st.success(f"Obra '{cod_o} - {nome_o}' criada e registrada no histórico!")
                                st.rerun()

                st.markdown("---")
                q_o = db.query(Obra)
                if empresa_ativa_id:
                    q_o = q_o.filter(Obra.empresa_id == empresa_ativa_id)
                obras_lista = q_o.order_by(Obra.codigo).all()

                for o in obras_lista:
                    with st.container(border=True):
                        c_a, c_b = st.columns([4, 1])
                        c_a.markdown(f"**{o.codigo} — {o.nome}** | Cliente: `{o.cliente or '-'}` | Local: `{o.cidade_uf or '-'}`")
                        if c_b.button("🗑️ Excluir Obra", key=f"del_obra_{o.id}"):
                            emp_obj = db.query(Empresa).filter(Empresa.id == o.empresa_id).first()
                            registrar_auditoria(
                                db,
                                o.empresa_id,
                                emp_obj.nome if emp_obj else empresa_ativa_nome,
                                user_id,
                                user_nome,
                                perfil,
                                "OBRA",
                                "EXCLUSAO",
                                o.codigo,
                                o.nome,
                                f"Cliente: {o.cliente or '-'} | Local: {o.cidade_uf or '-'}",
                            )
                            # Desvincula usuários desta obra antes de excluir
                            db.query(Usuario).filter(Usuario.obra_id == o.id).update({"obra_id": None})
                            db.delete(o)
                            db.commit()
                            st.warning(f"Obra '{o.codigo} - {o.nome}' excluída e registrada no histórico.")
                            st.rerun()

            # --- ABA 2: USUÁRIOS ---
            with tab_users:
                if not empresa_ativa_id:
                    st.info("Selecione uma empresa específica na barra lateral para criar usuários.")
                else:
                    obras_emp = db.query(Obra).filter(Obra.empresa_id == empresa_ativa_id).order_by(Obra.codigo).all()
                    with st.form("form_novo_usuario"):
                        st.subheader("➕ Cadastrar Novo Usuário")
                        u1, u2, u3 = st.columns(3)
                        u_nome = u1.text_input("Nome Completo *")
                        u_login = u2.text_input("Login de Acesso *")
                        u_senha = u3.text_input("Senha *", value="123456")

                        u4, u5 = st.columns(2)
                        u_perf = u4.selectbox("Perfil de Acesso", ["obra", "master"])
                        op_ob = {"Nenhuma (Acesso Geral Master)": None}
                        for ob in obras_emp:
                            op_ob[f"{ob.codigo} - {ob.nome}"] = ob.id
                        sel_ob_u = u5.selectbox("Obra Vinculada (obrigatório para perfil 'obra')", list(op_ob.keys()))

                        if st.form_submit_button("Criar Usuário", type="primary"):
                            if not u_nome or not u_login or not u_senha:
                                st.error("Preencha Nome, Login e Senha.")
                            elif u_perf == "obra" and op_ob[sel_ob_u] is None:
                                st.error("Para perfil 'obra', selecione a obra vinculada ao almoxarife.")
                            elif db.query(Usuario).filter(Usuario.login == u_login.strip()).first():
                                st.error("Este login já está em uso.")
                            else:
                                emp_obj = db.query(Empresa).filter(Empresa.id == empresa_ativa_id).first()
                                novo_u = Usuario(
                                    empresa_id=empresa_ativa_id,
                                    obra_id=op_ob[sel_ob_u] if u_perf == "obra" else None,
                                    nome=u_nome.strip(),
                                    login=u_login.strip(),
                                    senha=u_senha.strip(),
                                    perfil=u_perf,
                                    ativo=True,
                                )
                                db.add(novo_u)
                                registrar_auditoria(
                                    db,
                                    empresa_ativa_id,
                                    emp_obj.nome if emp_obj else empresa_ativa_nome,
                                    user_id,
                                    user_nome,
                                    perfil,
                                    "USUARIO",
                                    "CRIACAO",
                                    u_login.strip(),
                                    u_nome.strip(),
                                    f"Perfil: {u_perf} | Obra: {sel_ob_u}",
                                )
                                db.commit()
                                st.success(f"Usuário '{u_login}' criado e registrado no histórico!")
                                st.rerun()

                st.markdown("---")
                q_u = db.query(Usuario).filter(Usuario.perfil != "super_admin")
                if empresa_ativa_id:
                    q_u = q_u.filter(Usuario.empresa_id == empresa_ativa_id)
                users_lista = q_u.order_by(Usuario.nome).all()
                mapa_o = {o.id: f"{o.codigo} - {o.nome}" for o in db.query(Obra).all()}

                for u in users_lista:
                    with st.container(border=True):
                        c_a, c_b = st.columns([4, 1])
                        obra_txt = mapa_o.get(u.obra_id, "Todas (Master)") if u.perfil == "obra" else "Todas as Obras"
                        c_a.markdown(f"**{u.nome}** • Login: `{u.login}` • Perfil: `{u.perfil}` • Obra: `{obra_txt}`")
                        if u.id != user_id:
                            if c_b.button("🗑️ Excluir Usuário", key=f"del_user_{u.id}"):
                                emp_obj = db.query(Empresa).filter(Empresa.id == u.empresa_id).first()
                                registrar_auditoria(
                                    db,
                                    u.empresa_id,
                                    emp_obj.nome if emp_obj else empresa_ativa_nome,
                                    user_id,
                                    user_nome,
                                    perfil,
                                    "USUARIO",
                                    "EXCLUSAO",
                                    u.login,
                                    u.nome,
                                    f"Perfil: {u.perfil} | Obra: {obra_txt}",
                                )
                                db.delete(u)
                                db.commit()
                                st.warning(f"Usuário '{u.login}' excluído e registrado no histórico.")
                                st.rerun()

            # --- ABA 3: HISTÓRICO DE AUDITORIA (CRIAÇÃO E EXCLUSÃO) ---
            with tab_auditoria:
                st.subheader("📜 Histórico de Criação e Exclusão (Obras e Usuários)")
                st.caption("Trilha de auditoria imutável visível para o Desenvolvedor (dev) e Gestor Master.")

                fa1, fa2, fa3 = st.columns(3)
                ent_options = ["TODOS", "OBRA", "USUARIO"]
                if perfil == "super_admin":
                    ent_options.append("EMPRESA")
                filtro_ent = fa1.selectbox("Entidade", ent_options)
                filtro_acao = fa2.selectbox("Ação", ["TODAS", "CRIACAO", "EXCLUSAO"])
                busca_txt = fa3.text_input("Buscar por nome, código ou responsável")

                q_log = db.query(HistoricoAuditoria)
                if perfil != "super_admin":
                    q_log = q_log.filter(HistoricoAuditoria.empresa_id == user_empresa_id)
                elif empresa_ativa_id is not None:
                    q_log = q_log.filter(HistoricoAuditoria.empresa_id == empresa_ativa_id)

                if filtro_ent != "TODOS":
                    q_log = q_log.filter(HistoricoAuditoria.entidade == filtro_ent)
                if filtro_acao != "TODAS":
                    q_log = q_log.filter(HistoricoAuditoria.acao == filtro_acao)

                logs = q_log.order_by(HistoricoAuditoria.data_hora.desc()).all()

                rows_log = []
                for lg in logs:
                    texto_completo = f"{lg.alvo_identificador} {lg.alvo_nome} {lg.ator_nome} {lg.detalhes}".lower()
                    if busca_txt and busca_txt.strip().lower() not in texto_completo:
                        continue
                    acao_badge = "🟢 CRIAÇÃO" if lg.acao == "CRIACAO" else "🔴 EXCLUSÃO"
                    item = {
                        "Data / Hora": lg.data_hora.strftime("%d/%m/%Y %H:%M:%S") if lg.data_hora else "-",
                        "Ação": acao_badge,
                        "Tipo": lg.entidade,
                        "Código / Login": lg.alvo_identificador or "-",
                        "Nome (Obra / Usuário)": lg.alvo_nome,
                        "Executado por": f"{lg.ator_nome} ({lg.ator_perfil})",
                        "Detalhes": lg.detalhes or "-",
                    }
                    if perfil == "super_admin" and empresa_ativa_id is None:
                        item = {"Empresa": lg.empresa_nome or "-", **item}
                    rows_log.append(item)

                df_logs = pd.DataFrame(rows_log)
                if df_logs.empty:
                    st.info("Nenhum registro de criação ou exclusão encontrado para os filtros aplicados.")
                else:
                    m_tot, m_cri, m_exc = st.columns(3)
                    m_tot.metric("Total de Eventos", len(df_logs))
                    m_cri.metric("🟢 Criações", sum(1 for r in rows_log if "CRIAÇÃO" in r["Ação"]))
                    m_exc.metric("🔴 Exclusões", sum(1 for r in rows_log if "EXCLUSÃO" in r["Ação"]))

                    render_relatorio_corporativo(
                        "Relatório de Auditoria — Criação e Exclusão de Obras e Usuários",
                        empresa_ativa_nome,
                        "Governança e Acessos",
                        df_logs,
                        {},
                    )
                    st.download_button(
                        "📥 Exportar Auditoria (CSV)",
                        to_csv_bytes(df_logs),
                        "historico_auditoria_obras_usuarios.csv",
                        "text/csv",
                    )
    finally:
        db.close()


if "usuario_id" not in st.session_state:
    render_landing_page()
else:
    render_app()
