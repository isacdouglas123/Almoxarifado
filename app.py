import os
import io
import glob
import base64
from datetime import datetime
import streamlit as st
import pandas as pd
import altair as alt
from PIL import Image, ImageChops
from conexao import conectar
from entidades import Obra, Colaborador, MaterialObra, EpiObra
from seed import popular_banco
from regras import (
    ErroRegraNegocio, autenticar_usuario, listar_obras, cadastrar_obra,
    cadastrar_colaborador, alterar_situacao_colaborador, cadastrar_usuario_sistema,
    cadastrar_material_obra, excluir_material_obra, registrar_movimentacao_material,
    cadastrar_epi_obra, registrar_entrada_epi, registrar_entrega_epi,
    associar_funcao_epi, verificar_alertas_estoque, avaliar_alertas_epi,
    verificar_pendencias_epi, gerar_csv_memoria
)

st.set_page_config(
    page_title="SISTEMA DE GESTÃO DE OBRAS VIPETRO",
    layout="wide",
    initial_sidebar_state="expanded"
)

popular_banco()


def obter_imagem_logo():
    base_dir = os.path.dirname(os.path.abspath(__file__))
    padroes = ["*vipetro*.*", "logo*.*", "WhatsApp Image*.*"]
    exts = (".jpg", ".jpeg", ".png", ".webp")
    for padrao in padroes:
        for caminho in sorted(glob.glob(os.path.join(base_dir, padrao))):
            if os.path.basename(caminho).lower().startswith("fundo"):
                continue
            if caminho.lower().endswith(exts) and os.path.isfile(caminho):
                img = Image.open(caminho).convert("RGB")
                fundo = Image.new("RGB", img.size, (255, 255, 255))
                bbox = ImageChops.difference(img, fundo).getbbox()
                if bbox:
                    w, h = img.size
                    img = img.crop((
                        max(0, bbox[0] - 10),
                        max(0, bbox[1] - 10),
                        min(w, bbox[2] + 10),
                        min(h, bbox[3] + 10),
                    ))
                return img
    return None


def logo_para_base64() -> str:
    img = obter_imagem_logo()
    if img is None:
        return ""
    img.thumbnail((300, 110), Image.LANCZOS)
    rgba = img.convert("RGBA")
    rgba.putdata([
        (255, 255, 255, 0) if (r > 235 and g > 235 and b > 235) else (r, g, b, a)
        for (r, g, b, a) in rgba.getdata()
    ])
    buf = io.BytesIO()
    rgba.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def obter_fundo_login_css() -> str:
    base_dir = os.path.dirname(os.path.abspath(__file__))
    for padrao in ["fundo_vipetro*.*", "banner_vipetro*.*"]:
        for caminho in sorted(glob.glob(os.path.join(base_dir, padrao))):
            if caminho.lower().endswith((".jpg", ".jpeg", ".png", ".webp")):
                with open(caminho, "rb") as f:
                    b64 = base64.b64encode(f.read()).decode("utf-8")
                ext = caminho.split(".")[-1].lower()
                mime = "jpeg" if ext in ("jpg", "jpeg") else ext
                return f"url('data:image/{mime};base64,{b64}')"

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" '
        'preserveAspectRatio="xMidYMid slice">'
        '<defs>'
        '<linearGradient id="sky" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#1E4E8C"/>'
        '<stop offset="55%" stop-color="#4A89C8"/>'
        '<stop offset="100%" stop-color="#9BC4E2"/>'
        '</linearGradient>'
        '<linearGradient id="water" x1="0" y1="0" x2="0" y2="1">'
        '<stop offset="0%" stop-color="#27496D"/>'
        '<stop offset="50%" stop-color="#1B3654"/>'
        '<stop offset="100%" stop-color="#0F2238"/>'
        '</linearGradient>'
        '</defs>'
        '<rect width="1600" height="520" fill="url(#sky)"/>'
        '<ellipse cx="320" cy="150" rx="220" ry="55" fill="#FFFFFF" opacity="0.22"/>'
        '<ellipse cx="950" cy="120" rx="280" ry="65" fill="#FFFFFF" opacity="0.18"/>'
        '<path d="M0 470 Q350 400 720 455 T1600 430 L1600 530 L0 530 Z" fill="#1E4620"/>'
        '<path d="M0 490 Q480 440 960 480 T1600 465 L1600 535 L0 535 Z" fill="#2D5A27"/>'
        '<rect y="520" width="1600" height="380" fill="url(#water)"/>'
        '<g stroke="#0D1B2A" stroke-width="7" fill="none" opacity="0.92">'
        '<line x1="0" y1="340" x2="1600" y2="395"/>'
        '<line x1="0" y1="365" x2="1600" y2="415"/>'
        '<line x1="120" y1="344" x2="120" y2="760"/>'
        '<line x1="155" y1="345" x2="155" y2="760"/>'
        '<line x1="340" y1="352" x2="340" y2="730"/>'
        '<line x1="370" y1="353" x2="370" y2="730"/>'
        '<line x1="560" y1="360" x2="560" y2="700"/>'
        '<line x1="780" y1="367" x2="780" y2="675"/>'
        '<line x1="1000" y1="375" x2="1000" y2="650"/>'
        '<line x1="1220" y1="382" x2="1220" y2="630"/>'
        '<line x1="1420" y1="389" x2="1420" y2="615"/>'
        '</g></svg>'
    )
    b64_svg = base64.b64encode(svg.encode("utf-8")).decode("utf-8")
    return f"url('data:image/svg+xml;base64,{b64_svg}')"


def exibir_logo():
    img = obter_imagem_logo()
    if img is not None:
        st.image(img, use_container_width=True)


if "usuario_logado" not in st.session_state:
    st.session_state.usuario_logado = None


def tela_login():
    logo_b64 = logo_para_base64()
    fundo_css = obter_fundo_login_css()
    if logo_b64:
        logo_html = (
            f'<img src="data:image/png;base64,{logo_b64}" '
            'alt="VIPETRO" style="height:52px;width:auto;display:block;">'
        )
    else:
        logo_html = (
            '<span style="font-weight:900;font-size:1.6rem;color:#0F172A;">'
            'VIPETRO</span>'
        )

    st.markdown(f"""
<style>
*, *::before, *::after {{ transition: none !important; animation: none !important; }}
.stAppDeployButton, #MainMenu, footer {{ display: none !important; }}
header[data-testid="stHeader"] {{ background: transparent !important; }}
.stApp {{
    background-image: linear-gradient(90deg, rgba(10,22,42,0.78) 0%,
        rgba(15,34,62,0.56) 55%, rgba(10,22,42,0.68) 100%), {fundo_css};
    background-size: cover;
    background-position: center;
}}
.block-container {{ padding: 0 !important; max-width: 100% !important; }}
.vipetro-topbar {{
    width: 100%; background-color: #EAEAEA; padding: 0.85rem 3.5rem;
    display: flex; justify-content: space-between; align-items: center;
    border-bottom: 1px solid #D4D4D8; box-shadow: 0 2px 8px rgba(0,0,0,0.12);
    margin-bottom: 4.5rem;
}}
.vipetro-topbar-btn {{
    background-color: #1649B8; color: #FFFFFF; padding: 0.7rem 1.5rem;
    font-size: 0.8rem; font-weight: 700; letter-spacing: 0.8px;
}}
.hero-left {{ padding-left: 4.5rem; padding-top: 2rem; padding-right: 1.5rem; }}
.hero-left h1 {{
    color: #FFFFFF; font-size: 3rem; font-weight: 800; line-height: 1.15;
    margin: 0 0 1rem 0; text-shadow: 0 3px 12px rgba(0,0,0,0.45);
}}
.hero-left p {{
    color: #F1F5F9; font-size: 1.15rem; margin: 0;
    text-shadow: 0 2px 8px rgba(0,0,0,0.45);
}}
div[data-testid="stForm"] {{
    background-color: #FFFFFF !important; border: none !important;
    border-top: 5px solid #1649B8 !important; border-radius: 0px !important;
    padding: 2rem 2rem 1.8rem 2rem !important;
    box-shadow: 0 16px 40px rgba(0,0,0,0.35) !important; margin-right: 4.5rem;
}}
.card-login-titulo {{
    color: #0F172A; font-size: 1.45rem; font-weight: 700; margin: 0 0 1.1rem 0;
}}
div[data-testid="stForm"] input {{
    border-radius: 0px !important; background-color: #F8FAFC !important;
}}
div[data-testid="stForm"] button[kind="primaryFormSubmit"] {{
    background-color: #1649B8 !important; border-color: #1649B8 !important;
    border-radius: 0px !important; font-weight: 700 !important;
    letter-spacing: 0.6px !important; padding: 0.65rem 1rem !important;
    margin-top: 0.5rem !important;
}}
</style>
<div class="vipetro-topbar">
    <div>{logo_html}</div>
    <div class="vipetro-topbar-btn">PORTAL CORPORATIVO</div>
</div>
""", unsafe_allow_html=True)

    col_esq, col_dir = st.columns([1.45, 0.95], gap="large")
    with col_esq:
        st.markdown("""
<div class="hero-left">
    <h1>SISTEMA DE GESTÃO<br>DE OBRAS VIPETRO</h1>
    <p>Vipetro Construções e Montagens • Controle Operacional</p>
</div>
""", unsafe_allow_html=True)

    with col_dir:
        with st.form("form_login"):
            st.markdown(
                '<div class="card-login-titulo">Acesso Restrito</div>',
                unsafe_allow_html=True,
            )
            usuario = st.text_input("Usuário", placeholder="Digite seu login")
            senha = st.text_input("Senha", type="password", placeholder="Digite sua senha")
            entrar = st.form_submit_button(
                "ENTRAR NO SISTEMA", type="primary", use_container_width=True
            )
            if entrar:
                try:
                    st.session_state.usuario_logado = autenticar_usuario(usuario, senha)
                    st.rerun()
                except ErroRegraNegocio as e:
                    st.error(str(e))


def tela_principal():
    st.markdown("""
<style>
*, *::before, *::after { transition: none !important; animation: none !important; }
.stAppDeployButton, #MainMenu { display: none !important; }
.vipetro-banner {
    background: linear-gradient(90deg, #003366 0%, #00529B 65%, #0073E6 100%);
    padding: 1.35rem 2rem; border-radius: 10px; color: #FFFFFF;
    margin-bottom: 1.5rem; box-shadow: 0 4px 12px rgba(0,51,102,0.14);
}
.vipetro-banner h1 { margin: 0; font-size: 1.55rem; font-weight: 700; color: #FFFFFF; }
.vipetro-banner p { margin: 0.25rem 0 0 0; font-size: 0.95rem; color: #E2E8F0; }
div[data-testid="stMetric"] {
    background-color: #FFFFFF; border: 1px solid #E2E8F0; border-left: 5px solid #00529B;
    padding: 1rem 1.2rem; border-radius: 8px; box-shadow: 0 2px 6px rgba(15,23,42,0.04);
}
section[data-testid="stSidebar"] { background-color: #FFFFFF; border-right: 1px solid #E2E8F0; }
[data-testid="stSidebarUserContent"] { display: flex; flex-direction: column; min-height: 92vh; }
.sidebar-spacer { flex-grow: 1; min-height: 110px; }
section[data-testid="stSidebar"] div[role="radiogroup"] { gap: 0.65rem; margin-top: 0.5rem; }
section[data-testid="stSidebar"] div[role="radiogroup"] label {
    padding: 0.55rem 0.65rem; border-radius: 6px; border: 1px solid transparent;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
    background-color: #F1F5F9; border-color: #CBD5E1;
}
section[data-testid="stSidebar"] div[role="radiogroup"] label p {
    font-size: 1.15rem !important; font-weight: 600 !important; color: #0F172A !important;
}
.stButton > button { border-radius: 6px; font-weight: 600; }
</style>
""", unsafe_allow_html=True)

    user = st.session_state.usuario_logado
    eh_master = user["perfil"] == "master"

    with st.sidebar:
        exibir_logo()
        st.markdown("<div style='height: 8px;'></div>", unsafe_allow_html=True)
        if eh_master:
            st.info(f"Usuário: **{user['username']}** (MASTER)")
            obras_disp = listar_obras(apenas_ativas=False)
            opcoes_obra = {"TODAS": "Todas as Obras (Visão Geral)"}
            for ob in obras_disp:
                opcoes_obra[ob["codigo"]] = f"{ob['codigo']} - {ob['nome']}"
            chave_sel = st.selectbox(
                "Obra em visualização:",
                list(opcoes_obra.keys()),
                format_func=lambda k: opcoes_obra[k],
            )
            obra_ativa = None if chave_sel == "TODAS" else chave_sel
            titulo_unidade = opcoes_obra[chave_sel]
        else:
            st.info(f"Usuário: **{user['username']}**\n\nUnidade: **{user['obra_nome']}**")
            obra_ativa = user["obra_codigo"]
            titulo_unidade = f"{user['obra_codigo']} — {user['obra_nome']}"

        opcoes_menu = [
            "Dashboard Gerencial",
            "Materiais e Estoque",
            "Controle de EPIs",
            "Colaboradores",
        ]
        if eh_master:
            opcoes_menu.append("Obras e Acessos")

        menu = st.radio("Navegação", opcoes_menu, label_visibility="collapsed")
        st.markdown('<div class="sidebar-spacer"></div>', unsafe_allow_html=True)
        st.divider()
        if st.button("Sair / Trocar Usuário", use_container_width=True):
            st.session_state.usuario_logado = None
            st.rerun()

    st.markdown(f"""
<div class="vipetro-banner">
    <h1>SISTEMA DE GESTÃO DE OBRAS VIPETRO — {titulo_unidade}</h1>
    <p>{menu} • Operador: {user['username']}</p>
</div>
""", unsafe_allow_html=True)

    if menu == "Dashboard Gerencial":
        conn = conectar()
        criticos = verificar_alertas_estoque(obra_ativa)
        epis_status = avaliar_alertas_epi(obra_ativa)
        vencidos = [e for e in epis_status if e["status"] == "VENCIDO"]
        vencendo = [e for e in epis_status if e["status"] == "PRÓXIMO DO VENCIMENTO"]

        if obra_ativa:
            total_mat = conn.execute(
                "SELECT COUNT(*) FROM materiais WHERE obra_codigo = ?", (obra_ativa,)
            ).fetchone()[0]
            colab_ativos = conn.execute(
                "SELECT COUNT(*) FROM colaboradores WHERE obra_codigo = ? AND situacao = 'ativo'",
                (obra_ativa,),
            ).fetchone()[0]
            df_est = pd.read_sql_query(
                'SELECT descricao AS Material, saldo AS "Saldo Atual", '
                'estoque_minimo AS "Estoque Mínimo" '
                'FROM materiais WHERE obra_codigo = ? ORDER BY codigo',
                conn,
                params=(obra_ativa,),
            )
        else:
            total_mat = conn.execute("SELECT COUNT(*) FROM materiais").fetchone()[0]
            colab_ativos = conn.execute(
                "SELECT COUNT(*) FROM colaboradores WHERE situacao = 'ativo'"
            ).fetchone()[0]
            df_est = pd.read_sql_query(
                'SELECT obra_codigo || " - " || codigo AS Material, '
                'saldo AS "Saldo Atual", estoque_minimo AS "Estoque Mínimo" '
                'FROM materiais ORDER BY obra_codigo, codigo',
                conn,
            )
        conn.close()

        c1, c2, c3, c4 = st.columns(4)
        c1.metric("Materiais Cadastrados", total_mat)
        c2.metric(
            "Abaixo do Estoque Mínimo",
            len(criticos),
            delta=f"-{len(criticos)} críticos" if criticos else "Estoque regular",
            delta_color="inverse",
        )
        c3.metric(
            "EPIs Vencidos / A Vencer",
            f"{len(vencidos)} / {len(vencendo)}",
            delta="Atenção SMS" if (vencidos or vencendo) else "Em dia",
            delta_color="inverse",
        )
        c4.metric("Colaboradores Ativos", colab_ativos)

        st.markdown("<br>", unsafe_allow_html=True)
        col_esq, col_dir = st.columns([1.35, 1])
        with col_esq:
            with st.container(border=True):
                st.subheader("Saldo Real vs. Estoque Mínimo")
                if not df_est.empty:
                    df_melted = df_est.melt(
                        id_vars=["Material"],
                        value_vars=["Saldo Atual", "Estoque Mínimo"],
                        var_name="Indicador",
                        value_name="Quantidade",
                    )
                    grafico = (
                        alt.Chart(df_melted)
                        .mark_bar(cornerRadiusTopLeft=4, cornerRadiusTopRight=4)
                        .encode(
                            x=alt.X("Material:N", title=None, axis=alt.Axis(labelAngle=-25)),
                            y=alt.Y("Quantidade:Q", title="Quantidade"),
                            xOffset="Indicador:N",
                            color=alt.Color(
                                "Indicador:N",
                                scale=alt.Scale(
                                    domain=["Saldo Atual", "Estoque Mínimo"],
                                    range=["#00529B", "#7DD3FC"],
                                ),
                                legend=alt.Legend(orient="top", title=None),
                            ),
                            tooltip=["Material", "Indicador", "Quantidade"],
                        )
                        .properties(height=340)
                    )
                    st.altair_chart(grafico, use_container_width=True)
                else:
                    st.info("Nenhum material cadastrado ainda.")

        with col_dir:
            with st.container(border=True):
                st.subheader("Alertas Prioritários")
                if criticos:
                    for item in criticos:
                        pref = f"[{item['obra_codigo']}] " if eh_master and not obra_ativa else ""
                        st.warning(
                            f"**{pref}{item['codigo']}** ({item['descricao']}): "
                            f"Saldo **{item['saldo']}** / Mín. {item['estoque_minimo']}"
                        )
                else:
                    st.success("Nenhum material abaixo do estoque mínimo.")
                for epi in vencidos:
                    pref = f"[{epi['obra_codigo']}] " if eh_master and not obra_ativa else ""
                    st.error(f"**{pref}EPI Vencido:** {epi['epi']} — {epi['colaborador']}")
                for epi in vencendo:
                    pref = f"[{epi['obra_codigo']}] " if eh_master and not obra_ativa else ""
                    st.warning(
                        f"**{pref}Vence em {epi['dias_restantes']}d:** "
                        f"{epi['epi']} — {epi['colaborador']}"
                    )

    elif menu == "Materiais e Estoque":
        tab_est, tab_mov, tab_cad_exc, tab_hist = st.tabs([
            "Posição de Estoque",
            "Entrada / Saída",
            "Cadastrar ou Excluir Material",
            "Histórico de Movimentações",
        ])

        with tab_est:
            conn = conectar()
            if obra_ativa:
                rows = conn.execute(
                    "SELECT obra_codigo, codigo, descricao, unidade, saldo, estoque_minimo "
                    "FROM materiais WHERE obra_codigo = ? ORDER BY codigo",
                    (obra_ativa,),
                ).fetchall()
            else:
                rows = conn.execute(
                    "SELECT obra_codigo, codigo, descricao, unidade, saldo, estoque_minimo "
                    "FROM materiais ORDER BY obra_codigo, codigo"
                ).fetchall()
            conn.close()
            dados = []
            for r in rows:
                d = {
                    "Código": r["codigo"],
                    "Descrição": r["descricao"],
                    "Unidade": r["unidade"],
                    "Saldo Atual": r["saldo"],
                    "Estoque Mínimo": r["estoque_minimo"],
                    "Status": "CRÍTICO" if r["saldo"] < r["estoque_minimo"] else "OK",
                }
                if eh_master and not obra_ativa:
                    d = {"Obra": r["obra_codigo"], **d}
                dados.append(d)
            c_busca, c_dl = st.columns([3, 1])
            filtro = c_busca.text_input("Buscar material por código ou descrição:")
            alertas = verificar_alertas_estoque(obra_ativa)
            if alertas:
                c_dl.markdown("<br>", unsafe_allow_html=True)
                c_dl.download_button(
                    "Baixar Alertas (CSV)",
                    data=gerar_csv_memoria(alertas),
                    file_name="alertas_vipetro.csv",
                    mime="text/csv",
                    use_container_width=True,
                )
            if filtro:
                dados = [
                    d for d in dados
                    if filtro.lower() in d["Código"].lower()
                    or filtro.lower() in d["Descrição"].lower()
                ]
            st.dataframe(dados, use_container_width=True, hide_index=True)

        with tab_mov:
            if not obra_ativa:
                st.info("Selecione uma obra específica no menu lateral.")
            else:
                conn = conectar()
                mats = conn.execute(
                    "SELECT codigo, descricao, saldo, unidade FROM materiais "
                    "WHERE obra_codigo = ? ORDER BY codigo",
                    (obra_ativa,),
                ).fetchall()
                conn.close()
                if not mats:
                    st.warning("Cadastre um material primeiro.")
                else:
                    opcoes_mat = {
                        m["codigo"]: f"{m['codigo']} — {m['descricao']} (Saldo: {m['saldo']} {m['unidade']})"
                        for m in mats
                    }
                    with st.container(border=True):
                        st.subheader("Movimentação de Material")
                        tipo = st.radio("Operação:", ["ENTRADA", "SAIDA"], horizontal=True)
                        with st.form("form_mov_mat"):
                            c1, c2 = st.columns([2, 1])
                            cod_mat = c1.selectbox(
                                "Material*",
                                list(opcoes_mat.keys()),
                                format_func=lambda k: opcoes_mat[k],
                            )
                            qtd_mat = c2.number_input("Quantidade*", min_value=0.1, step=1.0)
                            if tipo == "ENTRADA":
                                matr, fin, aut = None, None, None
                            else:
                                c3, c4, c5 = st.columns(3)
                                matr = c3.text_input("Matrícula*", placeholder="Ex: VIP101")
                                fin = c4.text_input("Finalidade*", placeholder="Ex: Montagem")
                                aut = c5.text_input("Autorizador*", placeholder="Ex: Eng. Carlos")
                            if st.form_submit_button("Confirmar Movimentação", type="primary"):
                                try:
                                    registrar_movimentacao_material(
                                        obra_ativa, cod_mat, tipo, qtd_mat,
                                        user["username"], matr, fin, aut
                                    )
                                    st.success("Movimentação registrada!")
                                    st.rerun()
                                except ErroRegraNegocio as e:
                                    st.error(str(e))

        with tab_cad_exc:
            if not obra_ativa:
                st.info("Selecione uma obra específica no menu lateral.")
            else:
                col_c, col_e = st.columns([1.5, 1])
                with col_c:
                    with st.container(border=True):
                        st.subheader("Cadastrar Novo Material")
                        with st.form("form_cad_mat"):
                            c1, c2 = st.columns([1, 2])
                            cod = c1.text_input("Código*", placeholder="Ex: MAT-010")
                            desc = c2.text_input("Descrição*", placeholder="Ex: Chave 19mm")
                            c3, c4, c5 = st.columns(3)
                            un = c3.text_input("Unidade*", placeholder="un / m / kg")
                            minimo = c4.number_input("Estoque Mínimo*", min_value=0.0, step=1.0)
                            saldo_ini = c5.number_input("Saldo Inicial", min_value=0.0, step=1.0)
                            if st.form_submit_button(
                                "Cadastrar Material", type="primary", use_container_width=True
                            ):
                                try:
                                    cadastrar_material_obra(
                                        MaterialObra(obra_ativa, cod, desc, un, minimo, saldo_ini)
                                    )
                                    st.success("Material cadastrado!")
                                    st.rerun()
                                except ErroRegraNegocio as e:
                                    st.error(str(e))
                with col_e:
                    with st.container(border=True):
                        st.subheader("Excluir Material")
                        conn = conectar()
                        mats_exc = conn.execute(
                            "SELECT codigo, descricao FROM materiais "
                            "WHERE obra_codigo = ? ORDER BY codigo",
                            (obra_ativa,),
                        ).fetchall()
                        conn.close()
                        if not mats_exc:
                            st.info("Nenhum material para excluir.")
                        else:
                            mapa_exc = {
                                m["codigo"]: f"{m['codigo']} — {m['descricao']}"
                                for m in mats_exc
                            }
                            cod_del = st.selectbox(
                                "Material:",
                                list(mapa_exc.keys()),
                                format_func=lambda k: mapa_exc[k],
                            )
                            ok_del = st.checkbox("Confirmo a exclusão permanente.")
                            if st.button("Excluir Material", type="primary", use_container_width=True):
                                if not ok_del:
                                    st.warning("Marque a confirmação acima.")
                                else:
                                    try:
                                        excluir_material_obra(obra_ativa, cod_del)
                                        st.success("Material excluído!")
                                        st.rerun()
                                    except ErroRegraNegocio as e:
                                        st.error(str(e))

        with tab_hist:
            conn = conectar()
            if obra_ativa:
                hist = conn.execute(
                    "SELECT data_hora AS Data, tipo AS Tipo, material_codigo AS Código, "
                    "quantidade AS Qtd, matricula_colaborador AS Matrícula, "
                    "finalidade AS Finalidade, autorizador AS Autorizador, "
                    "usuario_responsavel AS Operador "
                    "FROM movimentacoes_materiais WHERE obra_codigo = ? ORDER BY id DESC LIMIT 100",
                    (obra_ativa,),
                ).fetchall()
            else:
                hist = conn.execute(
                    "SELECT obra_codigo AS Obra, data_hora AS Data, tipo AS Tipo, "
                    "material_codigo AS Código, quantidade AS Qtd, "
                    "matricula_colaborador AS Matrícula, finalidade AS Finalidade, "
                    "autorizador AS Autorizador, usuario_responsavel AS Operador "
                    "FROM movimentacoes_materiais ORDER BY id DESC LIMIT 100"
                ).fetchall()
            conn.close()
            st.dataframe([dict(h) for h in hist], use_container_width=True, hide_index=True)

    elif menu == "Controle de EPIs":
        tab_ent, tab_est_epi, tab_cad_epi, tab_matriz = st.tabs([
            "Entrega e Validade",
            "Estoque e Entrada de EPI",
            "Cadastrar Tipo de EPI",
            "Matriz Função x EPI",
        ])

        with tab_ent:
            col_esq, col_dir = st.columns([1, 1.3])
            with col_esq:
                with st.container(border=True):
                    st.subheader("Consultar Pendências")
                    matr_c = st.text_input("Matrícula", placeholder="Ex: VIP101")
                    if st.button("Verificar Obrigatoriedade", use_container_width=True):
                        try:
                            res = verificar_pendencias_epi(obra_ativa, matr_c)
                            st.write(f"**Nome:** {res['nome']} ({res['situacao'].upper()})")
                            st.write(f"**Função:** {res['funcao']}")
                            if res["pendentes"]:
                                st.warning(f"**Pendentes:** {', '.join(res['pendentes'])}")
                            else:
                                st.success("Todos os EPIs obrigatórios em dia!")
                        except ErroRegraNegocio as e:
                            st.error(str(e))
            with col_dir:
                with st.container(border=True):
                    st.subheader("Registrar Entrega de EPI")
                    if not obra_ativa:
                        st.info("Selecione uma obra específica no menu lateral.")
                    else:
                        with st.form("form_entrega_epi"):
                            c1, c2, c3 = st.columns([1.2, 1.2, 0.8])
                            matr_e = c1.text_input("Matrícula*", placeholder="VIP101")
                            cod_e = c2.text_input("Código EPI*", placeholder="EPI-01")
                            qtd_e = c3.number_input("Qtd*", min_value=1, step=1, value=1)
                            if st.form_submit_button(
                                "Confirmar Entrega", type="primary", use_container_width=True
                            ):
                                try:
                                    registrar_entrega_epi(
                                        obra_ativa, matr_e, cod_e, int(qtd_e), user["username"]
                                    )
                                    st.success("Entrega registrada!")
                                    st.rerun()
                                except ErroRegraNegocio as e:
                                    st.error(str(e))
            st.subheader("Controle de Vencimentos")
            lista_epi = []
            for a in avaliar_alertas_epi(obra_ativa):
                item_e = {
                    "Matrícula": a["matricula"],
                    "Colaborador": a["colaborador"],
                    "EPI": a["epi"],
                    "CA": a["ca"],
                    "Previsão Troca": a["data_troca"],
                    "Dias Restantes": a["dias_restantes"],
                    "Situação": a["status"],
                }
                if eh_master and not obra_ativa:
                    item_e = {"Obra": a["obra_codigo"], **item_e}
                lista_epi.append(item_e)
            st.dataframe(lista_epi, use_container_width=True, hide_index=True)

        with tab_est_epi:
            c_form, c_tab = st.columns([1, 2])
            with c_form:
                with st.container(border=True):
                    st.subheader("Entrada de EPI")
                    if not obra_ativa:
                        st.info("Selecione uma obra no menu lateral.")
                    else:
                        with st.form("form_compra_epi"):
                            cod_in = st.text_input("Código EPI*", placeholder="EPI-01")
                            qtd_in = st.number_input("Quantidade*", min_value=1, step=1)
                            if st.form_submit_button(
                                "Adicionar ao Estoque", type="primary", use_container_width=True
                            ):
                                try:
                                    registrar_entrada_epi(obra_ativa, cod_in, int(qtd_in))
                                    st.success("Saldo atualizado!")
                                    st.rerun()
                                except ErroRegraNegocio as e:
                                    st.error(str(e))
            with c_tab:
                conn = conectar()
                if obra_ativa:
                    epis_est = conn.execute(
                        "SELECT codigo AS Código, descricao AS Descrição, ca AS CA, "
                        "prazo_troca_dias AS Validade_Dias, quantidade_disponivel AS Disponível "
                        "FROM epis WHERE obra_codigo = ? ORDER BY codigo",
                        (obra_ativa,),
                    ).fetchall()
                else:
                    epis_est = conn.execute(
                        "SELECT obra_codigo AS Obra, codigo AS Código, descricao AS Descrição, "
                        "ca AS CA, prazo_troca_dias AS Validade_Dias, "
                        "quantidade_disponivel AS Disponível FROM epis ORDER BY obra_codigo, codigo"
                    ).fetchall()
                conn.close()
                st.dataframe([dict(r) for r in epis_est], use_container_width=True, hide_index=True)

        with tab_cad_epi:
            if not obra_ativa:
                st.info("Selecione uma obra específica no menu lateral.")
            else:
                with st.container(border=True):
                    st.subheader("Cadastrar Novo Tipo de EPI")
                    with st.form("form_cad_epi"):
                        c1, c2, c3, c4, c5 = st.columns([1, 2.2, 1.1, 1.1, 1])
                        cod = c1.text_input("Código*", placeholder="EPI-06")
                        desc = c2.text_input("Descrição*", placeholder="Cinto Paraquedista")
                        ca = c3.text_input("CA*", placeholder="CA-35120")
                        dias = c4.number_input("Validade (Dias)*", min_value=1, step=30, value=180)
                        qtd_i = c5.number_input("Saldo Inicial", min_value=0, step=1, value=0)
                        if st.form_submit_button("Cadastrar EPI", type="primary"):
                            try:
                                cadastrar_epi_obra(
                                    EpiObra(obra_ativa, cod, desc, ca, int(dias), int(qtd_i))
                                )
                                st.success("EPI cadastrado!")
                                st.rerun()
                            except ErroRegraNegocio as e:
                                st.error(str(e))

        with tab_matriz:
            if not obra_ativa:
                st.info("Selecione uma obra específica no menu lateral.")
            else:
                with st.container(border=True):
                    st.subheader("Vincular EPI Obrigatório por Função")
                    with st.form("form_matriz"):
                        c1, c2 = st.columns(2)
                        func = c1.text_input("Função*", placeholder="Ex: Soldador")
                        epi_c = c2.text_input("Código EPI*", placeholder="Ex: EPI-01")
                        if st.form_submit_button("Salvar Regra", type="primary"):
                            if func.strip() and epi_c.strip():
                                associar_funcao_epi(obra_ativa, func, epi_c)
                                st.success("Regra salva!")
                                st.rerun()
                conn = conectar()
                m_rows = conn.execute(
                    "SELECT funcao AS Função, epi_codigo AS EPI "
                    "FROM funcao_epi WHERE obra_codigo = ? ORDER BY funcao",
                    (obra_ativa,),
                ).fetchall()
                conn.close()
                st.dataframe([dict(m) for m in m_rows], use_container_width=True, hide_index=True)

    elif menu == "Colaboradores":
        col_cad, col_st = st.columns([2, 1])
        with col_cad:
            with st.container(border=True):
                st.subheader("Cadastrar Trabalhador")
                if not obra_ativa:
                    st.info("Selecione uma obra específica no menu lateral.")
                else:
                    with st.form("form_colab"):
                        c1, c2 = st.columns([1, 2])
                        mat = c1.text_input("Matrícula*", placeholder="VIP105")
                        nome = c2.text_input("Nome Completo*")
                        c3, c4 = st.columns(2)
                        setor = c3.text_input("Setor*", placeholder="Montagem")
                        funcao = c4.text_input("Função*", placeholder="Soldador")
                        if st.form_submit_button("Cadastrar Trabalhador", type="primary"):
                            try:
                                hoje = datetime.now().strftime("%Y-%m-%d")
                                cadastrar_colaborador(
                                    Colaborador(mat, obra_ativa, nome, setor, funcao, hoje, "ativo")
                                )
                                st.success("Trabalhador cadastrado!")
                                st.rerun()
                            except ErroRegraNegocio as e:
                                st.error(str(e))
        with col_st:
            with st.container(border=True):
                st.subheader("Ativar / Inativar")
                mat_alt = st.text_input("Matrícula", placeholder="Ex: VIP103")
                if st.button("Alternar Status", use_container_width=True):
                    try:
                        nova = alterar_situacao_colaborador(mat_alt, obra_ativa)
                        st.success(f"Status alterado para {nova.upper()}!")
                        st.rerun()
                    except ErroRegraNegocio as e:
                        st.error(str(e))

        conn = conectar()
        if obra_ativa:
            colabs = conn.execute(
                "SELECT * FROM colaboradores WHERE obra_codigo = ? ORDER BY matricula",
                (obra_ativa,),
            ).fetchall()
        else:
            colabs = conn.execute(
                "SELECT * FROM colaboradores ORDER BY obra_codigo, matricula"
            ).fetchall()
        conn.close()
        lista_col = []
        for c in colabs:
            item_c = {
                "Matrícula": c["matricula"],
                "Nome": c["nome"],
                "Setor": c["setor"],
                "Função": c["funcao"],
                "Admissão": c["data_admissao"],
                "Situação": c["situacao"].upper(),
            }
            if eh_master and not obra_ativa:
                item_c = {"Obra": c["obra_codigo"], **item_c}
            lista_col.append(item_c)
        st.dataframe(lista_col, use_container_width=True, hide_index=True)

    elif menu == "Obras e Acessos" and eh_master:
        c_obra, c_usr = st.columns(2)
        with c_obra:
            with st.container(border=True):
                st.subheader("Cadastrar Nova Obra")
                with st.form("form_nova_obra"):
                    cod_o = st.text_input("Código da Obra*", placeholder="Ex: OBRA-03")
                    nome_o = st.text_input("Nome do Contrato*", placeholder="Ex: Parada UPGN")
                    loc_o = st.text_input("Cidade / Estado*", placeholder="Ex: Natal / RN")
                    if st.form_submit_button("Criar Obra", type="primary", use_container_width=True):
                        try:
                            cadastrar_obra(Obra(cod_o, nome_o, loc_o))
                            st.success(f"Obra {cod_o.upper()} cadastrada!")
                            st.rerun()
                        except ErroRegraNegocio as e:
                            st.error(str(e))
        with c_usr:
            with st.container(border=True):
                st.subheader("Criar Login de Acesso")
                obras_lista = listar_obras(apenas_ativas=True)
                mapa_obras = {o["codigo"]: f"{o['codigo']} - {o['nome']}" for o in obras_lista}
                with st.form("form_novo_usr"):
                    u_login = st.text_input("Login*", placeholder="Ex: almox_obra3")
                    u_senha = st.text_input("Senha*", type="password")
                    u_perf = st.selectbox("Tipo de Acesso", ["obra", "master"])
                    u_obra = st.selectbox(
                        "Obra Vinculada",
                        list(mapa_obras.keys()),
                        format_func=lambda k: mapa_obras[k],
                    )
                    if st.form_submit_button(
                        "Criar Acesso", type="primary", use_container_width=True
                    ):
                        try:
                            cadastrar_usuario_sistema(u_login, u_senha, u_perf, u_obra)
                            st.success(f"Login '{u_login}' criado!")
                            st.rerun()
                        except ErroRegraNegocio as e:
                            st.error(str(e))

        col_t1, col_t2 = st.columns(2)
        with col_t1:
            st.subheader("Obras Cadastradas na Vipetro")
            st.dataframe(listar_obras(apenas_ativas=False), use_container_width=True, hide_index=True)
        with col_t2:
            st.subheader("Usuários Cadastrados")
            conn = conectar()
            usrs = conn.execute(
                "SELECT username AS Login, perfil AS Perfil, "
                "COALESCE(obra_codigo, 'TODAS') AS Obra FROM usuarios ORDER BY id"
            ).fetchall()
            conn.close()
            st.dataframe([dict(u) for u in usrs], use_container_width=True, hide_index=True)


if st.session_state.usuario_logado is None:
    tela_login()
else:
    tela_principal()