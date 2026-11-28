
import base64
from datetime import date, timedelta
from io import BytesIO
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
from PIL import Image, ImageChops

from regras import (
    ajustar_estoque_material,
    atualizar_valor_equipamento,
    autenticar_usuario,
    cadastrar_colaborador,
    cadastrar_epi,
    cadastrar_equipamento,
    cadastrar_material,
    criar_obra,
    criar_usuario,
    devolver_equipamento,
    entrada_estoque_epi,
    entregar_epi,
    entregar_equipamento,
    excluir_material,
    excluir_obra,
    excluir_usuario,
    listar_colaboradores,
    listar_epis,
    listar_equipamentos,
    listar_materiais,
    listar_movimentacoes_epi,
    listar_movimentacoes_equipamentos,
    listar_movimentacoes_materiais,
    listar_obras,
    listar_usuarios,
    movimentar_material,
    obter_alertas,
    resumo_financeiro_completo,
    vincular_epi_funcao,
)
from seed import popular_dados_iniciais

BASE_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title="Vipetro | Gestão de Obras",
    layout="wide",
    initial_sidebar_state="expanded",
)

popular_dados_iniciais()


def _encontrar_arquivo_imagem(palavras_chave: list[str], ignorar: list[str] | None = None) -> Path | None:
    ignorar = ignorar or []
    exts = {".jpg", ".jpeg", ".png", ".webp"}
    for arq in sorted(BASE_DIR.iterdir()):
        if not arq.is_file():
            continue
        nome_low = arq.name.lower()
        if arq.suffix.lower() not in exts:
            continue
        if any(ig in nome_low for ig in ignorar):
            continue
        if any(chave in nome_low for chave in palavras_chave):
            return arq
    return None


def _preparar_logo_transparente(path: Path | None) -> str:
    if not path or not path.exists():
        return ""
    img = Image.open(path).convert("RGB")
    fundo = Image.new("RGB", img.size, (255, 255, 255))
    bbox = ImageChops.difference(img, fundo).getbbox()
    if bbox:
        w, h = img.size
        img = img.crop((
            max(0, bbox[0] - 8),
            max(0, bbox[1] - 8),
            min(w, bbox[2] + 8),
            min(h, bbox[3] + 8),
        ))
    img.thumbnail((340, 130), Image.LANCZOS)
    rgba = img.convert("RGBA")
    rgba.putdata([
        (255, 255, 255, 0) if (r > 235 and g > 235 and b > 235) else (r, g, b, a)
        for (r, g, b, a) in rgba.getdata()
    ])
    buf = BytesIO()
    rgba.save(buf, format="PNG")
    return base64.b64encode(buf.getvalue()).decode("utf-8")


def _obter_fundo_login_css(path: Path | None) -> str:
    if path and path.exists():
        b64 = base64.b64encode(path.read_bytes()).decode("utf-8")
        ext = path.suffix.lstrip(".").lower()
        mime = "jpeg" if ext in ("jpg", "jpeg") else ext
        return f"url('data:image/{mime};base64,{b64}')"

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice">'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#0B1F3A"/><stop offset="100%" stop-color="#1E4E8C"/>'
        '</linearGradient></defs><rect width="1600" height="900" fill="url(#bg)"/></svg>'
    )
    b64_svg = base64.b64encode(svg.encode("utf-8")).decode("utf-8")
    return f"url('data:image/svg+xml;base64,{b64_svg}')"


LOGO_PATH = _encontrar_arquivo_imagem(["logo", "vipetro", "whatsapp"], ignorar=["fundo", "banner"])
FUNDO_PATH = _encontrar_arquivo_imagem(["fundo", "banner"])
LOGO_B64 = _preparar_logo_transparente(LOGO_PATH)


def formatar_moeda(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def render_kpi_cards(cards: list[tuple]) -> None:
    cols = st.columns(len(cards))
    for col, item in zip(cols, cards):
        titulo = item[0]
        valor = item[1]
        subtitulo = item[2] if len(item) > 2 else ""
        destaque = item[3] if len(item) > 3 else False
        classe_card = "kpi-card kpi-card-highlight" if destaque else "kpi-card"
        sub_html = f'<div class="kpi-sub">{subtitulo}</div>' if subtitulo else ""
        with col:
            st.markdown(
                f"""
                <div class="{classe_card}">
                    <div class="kpi-title">{titulo}</div>
                    <div class="kpi-value">{valor}</div>
                    {sub_html}
                </div>
                """,
                unsafe_allow_html=True,
            )


def tela_login():
    fundo_css = _obter_fundo_login_css(FUNDO_PATH)
    logo_top_html = (
        f'<img src="data:image/png;base64,{LOGO_B64}" alt="VIPETRO" style="height:50px;width:auto;display:block;">'
        if LOGO_B64
        else '<span style="font-weight:900;font-size:1.55rem;color:#0B1F3A;letter-spacing:1px;">VIPETRO</span>'
    )
    logo_card_html = (
        f'<div style="text-align:center;margin-bottom:0.8rem;"><img src="data:image/png;base64,{LOGO_B64}" alt="VIPETRO" style="height:64px;width:auto;"></div>'
        if LOGO_B64
        else ""
    )

    st.markdown(
        f"""
        <style>
        .stAppDeployButton, #MainMenu, footer {{ display: none !important; }}
        header[data-testid="stHeader"] {{ background: transparent !important; }}
        .stApp {{
            background-image: linear-gradient(95deg, rgba(8, 20, 38, 0.84) 0%,
                rgba(13, 33, 63, 0.68) 52%, rgba(8, 20, 38, 0.78) 100%), {fundo_css};
            background-size: cover;
            background-position: center;
        }}
        .block-container {{ padding: 0 !important; max-width: 100% !important; }}
        .vipetro-topbar {{
            width: 100%;
            background-color: #FFFFFF;
            padding: 0.85rem 3.5rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 3px solid #1649B8;
            box-shadow: 0 4px 14px rgba(0, 0, 0, 0.16);
            margin-bottom: 4.2rem;
        }}
        .vipetro-topbar-badge {{
            background-color: #0B1F3A;
            color: #FFFFFF;
            padding: 0.55rem 1.25rem;
            font-size: 0.78rem;
            font-weight: 700;
            letter-spacing: 1px;
            border-radius: 4px;
        }}
        .hero-left {{
            padding-top: 2.2rem;
            padding-right: 1rem;
        }}
        .hero-tag {{
            display: inline-block;
            background-color: rgba(22, 73, 184, 0.88);
            color: #FFFFFF;
            font-size: 0.75rem;
            font-weight: 700;
            letter-spacing: 1.2px;
            padding: 0.35rem 0.85rem;
            border-radius: 4px;
            margin-bottom: 1rem;
        }}
        .hero-left h1 {{
            color: #FFFFFF;
            font-size: 2.85rem;
            font-weight: 800;
            line-height: 1.15;
            margin: 0 0 1rem 0;
            text-shadow: 0 3px 14px rgba(0, 0, 0, 0.45);
        }}
        .hero-left p {{
            color: #E2E8F0;
            font-size: 1.1rem;
            line-height: 1.5;
            margin: 0;
            max-width: 540px;
            text-shadow: 0 2px 8px rgba(0, 0, 0, 0.45);
        }}
        div[data-testid="stForm"] {{
            background-color: #FFFFFF !important;
            border: none !important;
            border-top: 5px solid #1649B8 !important;
            border-radius: 10px !important;
            padding: 2.2rem 2.1rem 2rem 2.1rem !important;
            box-shadow: 0 20px 45px rgba(0, 0, 0, 0.38) !important;
            max-width: 440px !important;
            margin: 0 auto !important;
        }}
        .card-login-titulo {{
            color: #0F172A;
            font-size: 1.35rem;
            font-weight: 700;
            text-align: center;
            margin: 0 0 0.25rem 0;
        }}
        .card-login-sub {{
            color: #64748B;
            font-size: 0.88rem;
            text-align: center;
            margin: 0 0 1.3rem 0;
        }}
        div[data-testid="stForm"] input {{
            border-radius: 6px !important;
            background-color: #F8FAFC !important;
            color: #0F172A !important;
        }}
        div[data-testid="stForm"] button[kind="primaryFormSubmit"] {{
            background-color: #1649B8 !important;
            border-color: #1649B8 !important;
            border-radius: 6px !important;
            font-weight: 700 !important;
            letter-spacing: 0.6px !important;
            padding: 0.65rem 1rem !important;
            margin-top: 0.6rem !important;
        }}
        </style>
        <div class="vipetro-topbar">
            <div>{logo_top_html}</div>
            <div class="vipetro-topbar-badge">PORTAL CORPORATIVO</div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, col_esq, col_dir, _ = st.columns([0.14, 1.35, 0.95, 0.22], gap="large")
    with col_esq:
        st.markdown(
            """
            <div class="hero-left">
                <div class="hero-tag">VIPETRO CONSTRUÇÕES E MONTAGENS</div>
                <h1>SISTEMA DE GESTÃO<br>DE OBRAS VIPETRO</h1>
                <p>Controle integrado de materiais, custos de estoque, EPIs, equipamentos e efetivo operacional por unidade.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with col_dir:
        with st.form("form_login"):
            st.markdown(
                f"""
                {logo_card_html}
                <div class="card-login-titulo">Acesso ao Sistema</div>
                <div class="card-login-sub">Insira suas credenciais corporativas</div>
                """,
                unsafe_allow_html=True,
            )
            usuario = st.text_input("Usuário", placeholder="Digite seu login")
            senha = st.text_input("Senha", type="password", placeholder="Digite sua senha")
            entrar = st.form_submit_button("ENTRAR NO SISTEMA", type="primary", use_container_width=True)
            if entrar:
                user = autenticar_usuario(usuario, senha)
                if user:
                    st.session_state["usuario_logado"] = user
                    st.rerun()
                else:
                    st.error("Usuário ou senha inválidos.")


if "usuario_logado" not in st.session_state:
    tela_login()
    st.stop()

user = st.session_state["usuario_logado"]

# ===================== ESTILO PRINCIPAL =====================
st.markdown(
    """
    <style>
    .stAppDeployButton, #MainMenu, footer { display: none !important; }
    .stApp { background-color: #F4F7FB; }

    section[data-testid="stSidebar"] {
        background: linear-gradient(180deg, #0B1F3A 0%, #102A4C 100%);
        border-right: 1px solid #1E3A5F;
    }
    section[data-testid="stSidebar"] > div:first-child {
        padding-top: 1.1rem !important;
    }
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stMarkdown span,
    section[data-testid="stSidebar"] label[data-testid="stWidgetLabel"] p {
        color: #E2E8F0 !important;
    }

    .sidebar-logo-box {
        background-color: #FFFFFF;
        padding: 12px 14px;
        border-radius: 8px;
        text-align: center;
        margin-bottom: 14px;
        box-shadow: 0 3px 10px rgba(0, 0, 0, 0.22);
    }

    .sidebar-user-card {
        background: rgba(255, 255, 255, 0.07);
        border: 1px solid rgba(255, 255, 255, 0.14);
        border-radius: 8px;
        padding: 12px 14px;
        margin-bottom: 12px;
    }
    .sidebar-user-name {
        color: #FFFFFF;
        font-weight: 700;
        font-size: 0.95rem;
        margin-bottom: 4px;
    }
    .sidebar-user-role {
        display: inline-block;
        background-color: #1649B8;
        color: #FFFFFF;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 0.8px;
        padding: 2px 8px;
        border-radius: 4px;
    }

    section[data-testid="stSidebar"] div[data-baseweb="select"] > div {
        background-color: #FFFFFF !important;
        border-radius: 6px !important;
        border: none !important;
    }
    section[data-testid="stSidebar"] div[data-baseweb="select"] span,
    section[data-testid="stSidebar"] div[data-baseweb="select"] div {
        color: #0F172A !important;
        font-weight: 600 !important;
    }

    section[data-testid="stSidebar"] div[role="radiogroup"] {
        gap: 4px;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label {
        background-color: transparent;
        padding: 9px 12px;
        border-radius: 6px;
        border-left: 3px solid transparent;
        transition: background-color 0.15s ease;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
        background-color: rgba(255, 255, 255, 0.08);
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label[data-checked="true"],
    section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
        background-color: rgba(22, 73, 184, 0.45);
        border-left: 3px solid #38BDF8;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label p {
        color: #F8FAFC !important;
        font-size: 0.95rem !important;
        font-weight: 500 !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {
        color: #FFFFFF !important;
        font-weight: 700 !important;
    }

    section[data-testid="stSidebar"] .stButton > button {
        background-color: rgba(255, 255, 255, 0.10) !important;
        color: #FFFFFF !important;
        border: 1px solid rgba(255, 255, 255, 0.25) !important;
        border-radius: 6px !important;
        font-weight: 600 !important;
    }
    section[data-testid="stSidebar"] .stButton > button:hover {
        background-color: #DC2626 !important;
        border-color: #DC2626 !important;
        color: #FFFFFF !important;
    }

    .vipetro-header {
        background: linear-gradient(90deg, #0B1F3A 0%, #1649B8 100%);
        padding: 1.2rem 1.8rem;
        border-radius: 10px;
        color: #FFFFFF;
        margin-bottom: 1.3rem;
        box-shadow: 0 4px 12px rgba(11, 31, 58, 0.12);
    }
    .vipetro-header h1 {
        margin: 0;
        font-size: 1.45rem;
        font-weight: 700;
        color: #FFFFFF;
    }
    .vipetro-header p {
        margin: 0.25rem 0 0 0;
        font-size: 0.88rem;
        color: #DBEAFE;
    }

    .kpi-card {
        background: #FFFFFF;
        padding: 15px 17px;
        border-radius: 10px;
        border: 1px solid #E2E8F0;
        border-left: 5px solid #1649B8;
        box-shadow: 0 2px 8px rgba(15, 39, 68, 0.05);
        margin-bottom: 12px;
    }
    .kpi-card-highlight {
        background: linear-gradient(135deg, #0B1F3A 0%, #1649B8 100%);
        border: none;
        border-left: 5px solid #38BDF8;
    }
    .kpi-card-highlight .kpi-title {
        color: #BAE6FD;
    }
    .kpi-card-highlight .kpi-value {
        color: #FFFFFF;
    }
    .kpi-card-highlight .kpi-sub {
        color: #E2E8F0;
    }
    .kpi-title {
        font-size: 0.76rem;
        color: #64748B;
        font-weight: 700;
        text-transform: uppercase;
        letter-spacing: 0.5px;
    }
    .kpi-value {
        font-size: 1.45rem;
        color: #0F172A;
        font-weight: 800;
        margin-top: 4px;
    }
    .kpi-sub {
        font-size: 0.75rem;
        color: #64748B;
        margin-top: 4px;
    }
    .section-label {
        font-size: 0.82rem;
        font-weight: 700;
        color: #475569;
        text-transform: uppercase;
        letter-spacing: 0.6px;
        margin: 6px 0 8px 0;
    }
    </style>
    """,
    unsafe_allow_html=True,
)

# ===================== SIDEBAR =====================
with st.sidebar:
    if LOGO_B64:
        st.markdown(
            f'<div class="sidebar-logo-box"><img src="data:image/png;base64,{LOGO_B64}" style="max-height:56px;width:auto;"></div>',
            unsafe_allow_html=True,
        )
    else:
        st.markdown(
            '<div class="sidebar-logo-box"><span style="font-weight:900;font-size:1.3rem;color:#0B1F3A;">VIPETRO</span></div>',
            unsafe_allow_html=True,
        )

    st.markdown(
        f"""
        <div class="sidebar-user-card">
            <div class="sidebar-user-name">{user['nome']}</div>
            <span class="sidebar-user-role">PERFIL {user['perfil'].upper()}</span>
        </div>
        """,
        unsafe_allow_html=True,
    )

    obras = listar_obras()
    if user["perfil"] == "master":
        opcoes_obra = {"Todas as Obras (Geral)": None}
        for o in obras:
            opcoes_obra[f"{o['codigo']} - {o['nome']}"] = o["id"]
        obra_label = st.selectbox("Unidade / Obra", list(opcoes_obra.keys()))
        obra_filtro_id = opcoes_obra[obra_label]
        subtitulo_unidade = obra_label
    else:
        obra_filtro_id = user["obra_id"]
        subtitulo_unidade = user["obra_nome"]
        st.markdown(
            f"<div style='font-size:0.85rem;color:#CBD5E1;margin-bottom:8px;'>Unidade: <strong style='color:#FFFFFF;'>{user['obra_nome']}</strong></div>",
            unsafe_allow_html=True,
        )

    st.markdown("<hr style='border-color:rgba(255,255,255,0.14);margin:10px 0;'>", unsafe_allow_html=True)

    paginas = [
        "Dashboard Gerencial",
        "Materiais e Estoque",
        "Financeiro",
        "Controle de EPIs",
        "Equipamentos e Ferramentas",
        "Colaboradores",
    ]
    if user["perfil"] == "master":
        paginas.append("Obras e Acessos")

    pagina = st.radio("Menu Principal", paginas, label_visibility="collapsed")

    st.markdown("<hr style='border-color:rgba(255,255,255,0.14);margin:14px 0;'>", unsafe_allow_html=True)
    if st.button("Sair do Sistema", use_container_width=True):
        del st.session_state["usuario_logado"]
        st.rerun()


def selecionar_obra_acao(chave: str) -> int | None:
    if user["perfil"] == "obra":
        return user["obra_id"]
    if obra_filtro_id is not None:
        return obra_filtro_id
    if not obras:
        st.warning("Cadastre uma obra primeiro.")
        return None
    mapa = {f"{o['codigo']} - {o['nome']}": o["id"] for o in obras}
    esc = st.selectbox("Selecione a Obra", list(mapa.keys()), key=chave)
    return mapa[esc]


st.markdown(
    f"""
    <div class="vipetro-header">
        <h1>{pagina}</h1>
        <p>Unidade: {subtitulo_unidade} • Operador: {user['nome']}</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ===================== 1. DASHBOARD GERENCIAL =====================
if pagina == "Dashboard Gerencial":
    alertas = obter_alertas(obra_filtro_id)
    fin = resumo_financeiro_completo(obra_filtro_id)
    eqps = listar_movimentacoes_equipamentos(obra_filtro_id, status="EM USO")

    st.markdown('<div class="section-label">Patrimônio e Estoque Atual (Quanto Tenho Agora)</div>', unsafe_allow_html=True)
    render_kpi_cards([
        ("Estoque de Materiais", formatar_moeda(fin["materiais_atual"]), "Saldo atual em almoxarifado", False),
        ("Estoque de EPIs", formatar_moeda(fin["epis_atual"]), "Saldo atual disponível", False),
        ("Equipamentos e Ferramentas", formatar_moeda(fin["equipamentos_atual"]), "Patrimônio atual cadastrado", False),
        ("Total Atual (Soma dos 3)", formatar_moeda(fin["total_atual"]), "Materiais + EPIs + Equipamentos", True),
    ])

    st.markdown('<div class="section-label">Total de Entradas (Acumulado)</div>', unsafe_allow_html=True)
    render_kpi_cards([
        ("Entrada de Materiais", formatar_moeda(fin["materiais_entradas"]), "Total de entradas de materiais", False),
        ("Entrada de EPIs", formatar_moeda(fin["epis_entradas"]), "Total de entradas de EPIs", False),
        ("Entrada de Equip. / Ferramentas", formatar_moeda(fin["equipamentos_entradas"]), "Total cadastrado / adquirido", False),
        ("Total de Entradas (Soma dos 3)", formatar_moeda(fin["total_entradas_geral"]), "Materiais + EPIs + Equipamentos", True),
    ])

    st.markdown('<div class="section-label">Indicadores Operacionais</div>', unsafe_allow_html=True)
    render_kpi_cards([
        ("Materiais Críticos", str(len(alertas["materiais_criticos"]))),
        ("EPIs Vencidos", str(len(alertas["epis_vencidos"]))),
        ("Equipamentos em Uso", str(len(eqps))),
    ])

    st.subheader("Alertas Ativos")
    t1, t2, t3 = st.tabs([
        "Materiais Abaixo do Mínimo",
        "EPIs Vencidos / A Vencer",
        "Colaboradores sem EPI Obrigatório",
    ])
    with t1:
        df_mc = pd.DataFrame(alertas["materiais_criticos"])
        if not df_mc.empty:
            st.dataframe(df_mc, use_container_width=True, hide_index=True)
        else:
            st.success("Nenhum material abaixo do estoque mínimo.")
    with t2:
        df_ev = pd.DataFrame(alertas["epis_vencidos"] + alertas["epis_a_vencer"])
        if not df_ev.empty:
            st.dataframe(df_ev, use_container_width=True, hide_index=True)
        else:
            st.success("Nenhum EPI vencido ou próximo do vencimento.")
    with t3:
        df_so = pd.DataFrame(alertas["sem_epi_obrigatorio"])
        if not df_so.empty:
            st.dataframe(df_so, use_container_width=True, hide_index=True)
        else:
            st.success("Todos os colaboradores estão com os EPIs obrigatórios entregues.")


# ===================== 2. MATERIAIS E ESTOQUE =====================
elif pagina == "Materiais e Estoque":
    mats = listar_materiais(obra_filtro_id)
    valor_total_mat = sum(float(m["valor_total"] or 0) for m in mats)
    criticos_mat = sum(1 for m in mats if float(m["quantidade_atual"]) <= float(m["estoque_minimo"]))

    render_kpi_cards([
        ("Valor Total em Estoque", formatar_moeda(valor_total_mat)),
        ("Materiais Cadastrados", str(len(mats))),
        ("Abaixo do Estoque Mínimo", str(criticos_mat)),
    ])

    aba1, aba2, aba3, aba4, aba5 = st.tabs([
        "Estoque Atual",
        "Cadastrar / Excluir Material",
        "Entrada / Saída",
        "Ajuste de Inventário",
        "Relatório por Período",
    ])

    with aba1:
        if mats:
            df = pd.DataFrame(mats)[
                ["obra_nome", "codigo", "nome", "categoria", "unidade", "quantidade_atual", "estoque_minimo", "valor_unitario", "valor_total"]
            ]
            df.columns = [
                "Obra", "Código", "Material", "Categoria", "Unid.",
                "Qtd. Atual", "Est. Mínimo", "Valor Unit. (R$)", "Valor Total (R$)",
            ]
            st.dataframe(df, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum material cadastrado.")

    with aba2:
        col_cad, col_exc = st.columns(2)
        with col_cad:
            st.subheader("Novo Material")
            obra_id_cad = selecionar_obra_acao("mat_cad_obra")
            with st.form("form_cad_mat"):
                codigo = st.text_input("Código", placeholder="Ex: MAT-010")
                nome = st.text_input("Nome do Material")
                categoria = st.text_input("Categoria", placeholder="Civil, Elétrica, Solda...")
                unidade = st.text_input("Unidade", value="UN")
                c_a, c_b, c_c = st.columns(3)
                qtd_ini = c_a.number_input("Qtd. Inicial", min_value=0.0, step=1.0)
                est_min = c_b.number_input("Est. Mínimo", min_value=0.0, step=1.0)
                val_unit = c_c.number_input("Valor Unit. (R$)", min_value=0.0, step=0.50, format="%.2f")
                if st.form_submit_button("Cadastrar Material", type="primary"):
                    try:
                        cadastrar_material(
                            obra_id_cad, codigo, nome, categoria, unidade, qtd_ini, est_min, val_unit, user["nome"]
                        )
                        st.success("Material cadastrado com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col_exc:
            st.subheader("Excluir Material")
            if mats:
                op_exc = {
                    f"{m['obra_nome']} | {m['codigo']} - {m['nome']} (Saldo: {m['quantidade_atual']})": m
                    for m in mats
                }
                esc_exc = st.selectbox("Selecione o material para excluir", list(op_exc.keys()))
                confirmar = st.checkbox("Confirmo que desejo excluir este material e seu histórico.")
                if st.button("Excluir Material", type="secondary", disabled=not confirmar):
                    try:
                        m_sel = op_exc[esc_exc]
                        excluir_material(m_sel["id"], None if user["perfil"] == "master" else user["obra_id"])
                        st.success("Material excluído com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
            else:
                st.info("Nenhum material disponível para exclusão.")

    with aba3:
        st.subheader("Registrar Entrada ou Saída")
        obra_id_mov = selecionar_obra_acao("mat_mov_obra")
        mats_mov = listar_materiais(obra_id_mov) if obra_id_mov else []
        if mats_mov:
            op_mov = {
                f"{m['codigo']} - {m['nome']} (Atual: {m['quantidade_atual']} {m['unidade']} | Unit: {formatar_moeda(m['valor_unitario'])})": m
                for m in mats_mov
            }
            mat_sel_label = st.selectbox("Material", list(op_mov.keys()))
            mat_sel = op_mov[mat_sel_label]
            tipo_mov = st.radio("Tipo de Movimentação", ["ENTRADA", "SAIDA"], horizontal=True)
            with st.form("form_mov_mat"):
                qtd_mov = st.number_input("Quantidade", min_value=0.01, step=1.0)
                val_unit_mov = None
                if tipo_mov == "ENTRADA":
                    val_unit_mov = st.number_input(
                        "Valor Unitário na Entrada (R$) — deixe 0 para manter o atual",
                        min_value=0.0,
                        value=float(mat_sel["valor_unitario"] or 0.0),
                        step=0.50,
                        format="%.2f",
                    )
                obs_mov = st.text_input("Observação (NF, frente de serviço, solicitante...)")
                if st.form_submit_button("Registrar Movimentação", type="primary"):
                    try:
                        movimentar_material(
                            obra_id_mov, mat_sel["id"], tipo_mov, qtd_mov, user["nome"], obs_mov, val_unit_mov
                        )
                        st.success(f"{tipo_mov} registrada com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
        else:
            st.info("Cadastre materiais nesta obra primeiro.")

    with aba4:
        st.subheader("Ajuste de Estoque (Inventário Real)")
        st.caption("Utilize esta opção quando a contagem física divergir da quantidade registrada no sistema.")
        obra_id_aj = selecionar_obra_acao("mat_aj_obra")
        mats_aj = listar_materiais(obra_id_aj) if obra_id_aj else []
        if mats_aj:
            op_aj = {f"{m['codigo']} - {m['nome']} (No sistema: {m['quantidade_atual']} {m['unidade']})": m for m in mats_aj}
            aj_label = st.selectbox("Material para ajustar", list(op_aj.keys()))
            mat_aj = op_aj[aj_label]
            with st.form("form_ajuste_mat"):
                qtd_real = st.number_input(
                    "Quantidade Real Encontrada",
                    min_value=0.0,
                    value=float(mat_aj["quantidade_atual"]),
                    step=1.0,
                )
                motivo = st.text_area(
                    "Motivo do Ajuste (obrigatório)",
                    placeholder="Ex: Divergência de inventário mensal / perda / erro de contagem anterior",
                )
                if st.form_submit_button("Confirmar Ajuste", type="primary"):
                    try:
                        ajustar_estoque_material(obra_id_aj, mat_aj["id"], qtd_real, user["nome"], motivo)
                        st.success("Ajuste registrado e estoque atualizado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
        else:
            st.info("Nenhum material encontrado.")

    with aba5:
        st.subheader("Relatório de Entradas, Saídas e Ajustes")
        f1, f2, f3 = st.columns(3)
        dt_ini = f1.date_input("Data Inicial", value=date.today() - timedelta(days=30), key="mat_dt_ini")
        dt_fim = f2.date_input("Data Final", value=date.today(), key="mat_dt_fim")
        tipo_f = f3.selectbox("Tipo", ["TODOS", "ENTRADA", "SAIDA", "AJUSTE"], key="mat_tipo_f")

        movs = listar_movimentacoes_materiais(obra_filtro_id, dt_ini.isoformat(), dt_fim.isoformat(), tipo_f)
        if movs:
            df_m = pd.DataFrame(movs)
            st.dataframe(df_m, use_container_width=True, hide_index=True)
            csv_bytes = df_m.to_csv(index=False).encode("utf-8-sig")
            st.download_button("Baixar Relatório CSV", csv_bytes, file_name="relatorio_materiais.csv", mime="text/csv")
        else:
            st.info("Nenhuma movimentação encontrada no período selecionado.")


# ===================== 3. FINANCEIRO (GERAL E POR OBRA) =====================
elif pagina == "Financeiro":
    if user["perfil"] == "master":
        opcoes_fin = {"Visão Geral (Todas as Obras)": None}
        for o in obras:
            opcoes_fin[f"{o['codigo']} - {o['nome']}"] = o["id"]

        chaves_fin = list(opcoes_fin.keys())
        idx_padrao = 0
        if obra_filtro_id is not None:
            for idx, k in enumerate(chaves_fin):
                if opcoes_fin[k] == obra_filtro_id:
                    idx_padrao = idx
                    break

        visao_fin_label = st.selectbox("Escopo da Análise Financeira", chaves_fin, index=idx_padrao)
        obra_fin_id = opcoes_fin[visao_fin_label]
    else:
        obra_fin_id = user["obra_id"]

    fin = resumo_financeiro_completo(obra_fin_id)

    st.markdown('<div class="section-label">Saldo Atual por Categoria (Quanto Tenho Agora)</div>', unsafe_allow_html=True)
    render_kpi_cards([
        ("Estoque de Materiais", formatar_moeda(fin["materiais_atual"]), "", False),
        ("Estoque de EPIs", formatar_moeda(fin["epis_atual"]), "", False),
        ("Equipamentos e Ferramentas", formatar_moeda(fin["equipamentos_atual"]), "", False),
        ("Total Atual (Soma dos 3)", formatar_moeda(fin["total_atual"]), "Patrimônio líquido em mãos", True),
    ])

    st.markdown('<div class="section-label">Total de Entradas por Categoria (Acumulado)</div>', unsafe_allow_html=True)
    render_kpi_cards([
        ("Entrada de Materiais", formatar_moeda(fin["materiais_entradas"]), "Total acumulado de entradas", False),
        ("Entrada de EPIs", formatar_moeda(fin["epis_entradas"]), "Total acumulado de entradas", False),
        ("Entrada de Equip. / Ferramentas", formatar_moeda(fin["equipamentos_entradas"]), "Total cadastrado / adquirido", False),
        ("Total de Entradas (Soma dos 3)", formatar_moeda(fin["total_entradas_geral"]), "Materiais + EPIs + Equipamentos", True),
    ])

    f_tab1, f_tab2, f_tab3, f_tab4 = st.tabs([
        "Consolidado por Obra",
        "Custos de Materiais",
        "Custos de EPIs",
        "Patrimônio Equipamentos",
    ])

    with f_tab1:
        if fin["consolidado_obras"]:
            df_cons = pd.DataFrame(fin["consolidado_obras"])
            df_cons.columns = [
                "Obra",
                "Materiais Atual (R$)",
                "EPIs Atual (R$)",
                "Equipamentos Atual (R$)",
                "Total Atual (R$)",
                "Entrada Materiais (R$)",
                "Entrada EPIs (R$)",
                "Entrada Equipamentos (R$)",
                "Total Entradas (R$)",
            ]
            st.dataframe(df_cons, use_container_width=True, hide_index=True)
            st.download_button(
                "Baixar Consolidado Financeiro CSV",
                df_cons.to_csv(index=False).encode("utf-8-sig"),
                file_name="consolidado_financeiro_obras.csv",
                mime="text/csv",
            )

            df_chart = pd.DataFrame([
                {"Categoria": "Entrada Materiais", "Valor (R$)": fin["materiais_entradas"]},
                {"Categoria": "Entrada EPIs", "Valor (R$)": fin["epis_entradas"]},
                {"Categoria": "Entrada Equipamentos", "Valor (R$)": fin["equipamentos_entradas"]},
            ])
            if df_chart["Valor (R$)"].sum() > 0:
                st.subheader("Composição de Entradas por Categoria")
                chart_comp = (
                    alt.Chart(df_chart)
                    .mark_bar(color="#1649B8")
                    .encode(
                        x=alt.X("Valor (R$):Q", title="Valor (R$)"),
                        y=alt.Y("Categoria:N", sort="-x", title=None),
                        tooltip=["Categoria", "Valor (R$)"],
                    )
                    .properties(height=210)
                )
                st.altair_chart(chart_comp, use_container_width=True)
        else:
            st.info("Nenhum dado financeiro disponível.")

    with f_tab2:
        ranking_mat = fin["materiais_ranking"]
        if ranking_mat:
            df_fin_mat = pd.DataFrame(ranking_mat)[
                ["obra_nome", "codigo", "nome", "quantidade_atual", "unidade", "valor_unitario", "valor_total", "peso_percentual"]
            ]
            df_fin_mat.columns = [
                "Obra", "Código", "Material", "Qtd. Atual", "Unid.",
                "Valor Unit. (R$)", "Valor Total (R$)", "Peso no Estoque Mat. (%)",
            ]
            df_fin_mat["Peso no Estoque Mat. (%)"] = df_fin_mat["Peso no Estoque Mat. (%)"].round(2)
            st.dataframe(df_fin_mat, use_container_width=True, hide_index=True)
            st.download_button(
                "Baixar Financeiro Materiais CSV",
                df_fin_mat.to_csv(index=False).encode("utf-8-sig"),
                file_name="financeiro_materiais.csv",
                mime="text/csv",
            )
        else:
            st.info("Nenhum material cadastrado.")

    with f_tab3:
        ranking_epi = fin["epis_ranking"]
        if ranking_epi:
            df_fin_epi = pd.DataFrame(ranking_epi)[
                ["obra_nome", "codigo", "nome", "ca", "quantidade_atual", "valor_unitario", "valor_total", "peso_percentual"]
            ]
            df_fin_epi.columns = [
                "Obra", "Código", "EPI", "CA", "Qtd. Atual",
                "Valor Unit. (R$)", "Valor Total (R$)", "Peso no Estoque EPI (%)",
            ]
            df_fin_epi["Peso no Estoque EPI (%)"] = df_fin_epi["Peso no Estoque EPI (%)"].round(2)
            st.dataframe(df_fin_epi, use_container_width=True, hide_index=True)
            st.download_button(
                "Baixar Financeiro EPIs CSV",
                df_fin_epi.to_csv(index=False).encode("utf-8-sig"),
                file_name="financeiro_epis.csv",
                mime="text/csv",
            )
        else:
            st.info("Nenhum EPI cadastrado.")

    with f_tab4:
        ranking_eqp = fin["equipamentos_ranking"]
        if ranking_eqp:
            df_fin_eqp = pd.DataFrame(ranking_eqp)[
                ["obra_nome", "codigo", "nome", "categoria", "quantidade_total", "quantidade_disponivel", "valor_unitario", "valor_total", "peso_percentual"]
            ]
            df_fin_eqp.columns = [
                "Obra", "Código", "Equipamento", "Categoria", "Qtd. Total", "Disponível",
                "Valor Unit. (R$)", "Valor Total (R$)", "Peso no Patrimônio (%)",
            ]
            df_fin_eqp["Peso no Patrimônio (%)"] = df_fin_eqp["Peso no Patrimônio (%)"].round(2)
            st.dataframe(df_fin_eqp, use_container_width=True, hide_index=True)
            st.download_button(
                "Baixar Financeiro Equipamentos CSV",
                df_fin_eqp.to_csv(index=False).encode("utf-8-sig"),
                file_name="financeiro_equipamentos.csv",
                mime="text/csv",
            )
        else:
            st.info("Nenhum equipamento cadastrado.")


# ===================== 4. CONTROLE DE EPIs =====================
elif pagina == "Controle de EPIs":
    epis = listar_epis(obra_filtro_id)
    total_unid_epi = sum(int(e["quantidade_atual"]) for e in epis)
    valor_total_epi = sum(float(e["valor_total"] or 0) for e in epis)
    criticos_epi = sum(1 for e in epis if int(e["quantidade_atual"]) <= int(e["estoque_minimo"]))

    render_kpi_cards([
        ("Valor em Estoque de EPIs", formatar_moeda(valor_total_epi)),
        ("Tipos de EPI Cadastrados", str(len(epis))),
        ("Unidades Disponíveis", str(total_unid_epi)),
        ("EPIs Abaixo do Mínimo", str(criticos_epi)),
    ])

    e_aba1, e_aba2, e_aba3, e_aba4 = st.tabs([
        "Estoque de EPIs",
        "Cadastrar / Entrada",
        "Entregar EPI / Função",
        "Relatório Entrada e Saída",
    ])

    with e_aba1:
        if epis:
            df_ep_list = pd.DataFrame(epis)[
                ["obra_nome", "codigo", "nome", "ca", "validade_dias", "quantidade_atual", "estoque_minimo", "valor_unitario", "valor_total"]
            ]
            df_ep_list.columns = [
                "Obra", "Código", "EPI", "CA", "Validade (dias)",
                "Qtd. Atual", "Est. Mínimo", "Valor Unit. (R$)", "Valor Total (R$)",
            ]
            st.dataframe(df_ep_list, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum EPI cadastrado.")

    with e_aba2:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Cadastrar Novo EPI")
            obra_id_e = selecionar_obra_acao("epi_cad_obra")
            with st.form("form_cad_epi"):
                cod = st.text_input("Código", placeholder="EPI-01")
                nome = st.text_input("Nome do EPI")
                ca = st.text_input("Número do CA")
                c1_e, c2_e = st.columns(2)
                val_d = c1_e.number_input("Validade (dias)", min_value=1, value=90)
                val_u_epi = c2_e.number_input("Valor Unit. (R$)", min_value=0.0, step=0.50, format="%.2f")
                c3_e, c4_e = st.columns(2)
                qtd_i = c3_e.number_input("Qtd. Inicial", min_value=0, value=10)
                est_m = c4_e.number_input("Estoque Mínimo", min_value=0, value=5)
                if st.form_submit_button("Cadastrar EPI", type="primary"):
                    try:
                        cadastrar_epi(obra_id_e, cod, nome, ca, val_d, qtd_i, est_m, val_u_epi, user["nome"])
                        st.success("EPI cadastrado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col2:
            st.subheader("Entrada de Estoque de EPI")
            obra_id_ee = selecionar_obra_acao("epi_ent_obra")
            epis_ee = listar_epis(obra_id_ee) if obra_id_ee else []
            if epis_ee:
                op_ee = {
                    f"{e['codigo']} - {e['nome']} (Atual: {e['quantidade_atual']} | Unit: {formatar_moeda(e['valor_unitario'])})": e
                    for e in epis_ee
                }
                e_sel_label = st.selectbox("EPI", list(op_ee.keys()))
                epi_sel = op_ee[e_sel_label]
                with st.form("form_entrada_epi"):
                    qtd_add = st.number_input("Quantidade de Entrada", min_value=1, value=10)
                    val_u_ent = st.number_input(
                        "Valor Unitário na Entrada (R$) — deixe 0 para manter o atual",
                        min_value=0.0,
                        value=float(epi_sel["valor_unitario"] or 0.0),
                        step=0.50,
                        format="%.2f",
                    )
                    obs_e = st.text_input("Observação (NF / fornecedor)")
                    if st.form_submit_button("Registrar Entrada", type="primary"):
                        try:
                            entrada_estoque_epi(obra_id_ee, epi_sel["id"], qtd_add, user["nome"], obs_e, val_u_ent)
                            st.success("Entrada de EPI registrada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")

    with e_aba3:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Entregar EPI ao Colaborador")
            obra_id_de = selecionar_obra_acao("epi_del_obra")
            colabs = listar_colaboradores(obra_id_de) if obra_id_de else []
            epis_d = listar_epis(obra_id_de) if obra_id_de else []
            if colabs and epis_d:
                op_c = {f"{c['matricula']} - {c['nome']} ({c['funcao']})": c["id"] for c in colabs}
                op_e = {f"{e['codigo']} - {e['nome']} (Disp: {e['quantidade_atual']})": e["id"] for e in epis_d}
                with st.form("form_entregar_epi"):
                    c_sel = st.selectbox("Colaborador", list(op_c.keys()))
                    e_sel = st.selectbox("EPI", list(op_e.keys()))
                    qtd = st.number_input("Quantidade", min_value=1, value=1)
                    dt_ent = st.date_input("Data da Entrega", value=date.today())
                    obs = st.text_input("Observação")
                    if st.form_submit_button("Confirmar Entrega", type="primary"):
                        try:
                            entregar_epi(obra_id_de, op_c[c_sel], op_e[e_sel], qtd, dt_ent.isoformat(), obs, user["nome"])
                            st.success("Entrega registrada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.info("Cadastre colaboradores e EPIs nesta obra primeiro.")

        with col2:
            st.subheader("Vincular EPI Obrigatório por Função")
            obra_id_vf = selecionar_obra_acao("epi_vf_obra")
            epis_vf = listar_epis(obra_id_vf) if obra_id_vf else []
            if epis_vf:
                op_vf = {f"{e['codigo']} - {e['nome']}": e["id"] for e in epis_vf}
                with st.form("form_vf"):
                    funcao = st.text_input("Função", placeholder="Ex: Soldador")
                    e_vf = st.selectbox("EPI Obrigatório", list(op_vf.keys()))
                    if st.form_submit_button("Vincular"):
                        try:
                            vincular_epi_funcao(obra_id_vf, funcao, op_vf[e_vf])
                            st.success("Vínculo salvo!")
                        except Exception as e:
                            st.error(f"Erro: {e}")

    with e_aba4:
        st.subheader("Relatório de Entradas e Saídas de EPI")
        ef1, ef2, ef3 = st.columns(3)
        edt_ini = ef1.date_input("Data Inicial", value=date.today() - timedelta(days=30), key="epi_dt_ini")
        edt_fim = ef2.date_input("Data Final", value=date.today(), key="epi_dt_fim")
        etipo = ef3.selectbox("Tipo", ["TODOS", "ENTRADA", "SAIDA"], key="epi_tipo_f")

        movs_epi = listar_movimentacoes_epi(obra_filtro_id, edt_ini.isoformat(), edt_fim.isoformat(), etipo)
        if movs_epi:
            df_epi = pd.DataFrame(movs_epi)
            st.dataframe(df_epi, use_container_width=True, hide_index=True)
            st.download_button(
                "Baixar Relatório EPI CSV",
                df_epi.to_csv(index=False).encode("utf-8-sig"),
                file_name="relatorio_epis.csv",
                mime="text/csv",
            )
        else:
            st.info("Nenhuma movimentação de EPI encontrada no período.")


# ===================== 5. EQUIPAMENTOS E FERRAMENTAS =====================
elif pagina == "Equipamentos e Ferramentas":
    eqps = listar_equipamentos(obra_filtro_id)
    total_eq = sum(int(e["quantidade_total"]) for e in eqps)
    disp_eq = sum(int(e["quantidade_disponivel"]) for e in eqps)
    uso_eq = sum(int(e["quantidade_em_uso"]) for e in eqps)
    valor_patrimonio_eq = sum(float(e["valor_total"] or 0) for e in eqps)

    render_kpi_cards([
        ("Valor Patrimonial Total", formatar_moeda(valor_patrimonio_eq)),
        ("Patrimônio Total (Unid.)", str(total_eq)),
        ("Disponíveis no Almoxarifado", str(disp_eq)),
        ("Em Uso nas Frentes", str(uso_eq)),
    ])

    q1, q2, q3, q4 = st.tabs([
        "Inventário",
        "Cadastrar / Valor",
        "Entrega e Devolução",
        "Histórico",
    ])

    with q1:
        if eqps:
            df_eq = pd.DataFrame(eqps)[
                ["obra_nome", "codigo", "nome", "categoria", "quantidade_total", "quantidade_disponivel", "quantidade_em_uso", "valor_unitario", "valor_total"]
            ]
            df_eq.columns = [
                "Obra", "Código", "Equipamento", "Categoria", "Total",
                "Disponível", "Em Uso", "Valor Unit. (R$)", "Valor Total (R$)",
            ]
            st.dataframe(df_eq, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum equipamento cadastrado.")

    with q2:
        col_eq1, col_eq2 = st.columns(2)
        with col_eq1:
            st.subheader("Novo Equipamento / Ferramenta")
            obra_id_eq = selecionar_obra_acao("eq_cad_obra")
            with st.form("form_cad_eq"):
                cod = st.text_input("Código / Patrimônio", placeholder="EQP-001")
                nome = st.text_input("Nome do Equipamento/Ferramenta")
                cat = st.text_input("Categoria", placeholder="Elétrica, Manual, Medição...")
                c_q1, c_q2 = st.columns(2)
                qtd = c_q1.number_input("Quantidade Total", min_value=1, value=1)
                val_u_eq = c_q2.number_input("Valor Unitário (R$)", min_value=0.0, step=1.0, format="%.2f")
                if st.form_submit_button("Cadastrar", type="primary"):
                    try:
                        cadastrar_equipamento(obra_id_eq, cod, nome, cat, qtd, val_u_eq)
                        st.success("Equipamento cadastrado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col_eq2:
            st.subheader("Atualizar Valor Unitário")
            if eqps:
                op_val_eq = {
                    f"{e['obra_nome']} | {e['codigo']} - {e['nome']} (Atual: {formatar_moeda(e['valor_unitario'])})": e
                    for e in eqps
                }
                eq_v_label = st.selectbox("Selecione o equipamento", list(op_val_eq.keys()))
                eq_v_sel = op_val_eq[eq_v_label]
                with st.form("form_att_val_eq"):
                    novo_v_eq = st.number_input(
                        "Novo Valor Unitário (R$)",
                        min_value=0.0,
                        value=float(eq_v_sel["valor_unitario"] or 0.0),
                        step=1.0,
                        format="%.2f",
                    )
                    if st.form_submit_button("Salvar Novo Valor", type="primary"):
                        try:
                            atualizar_valor_equipamento(eq_v_sel["id"], novo_v_eq)
                            st.success("Valor unitário atualizado!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.info("Cadastre equipamentos para atualizar valores.")

    with q3:
        col_ent, col_dev = st.columns(2)
        with col_ent:
            st.subheader("Entregar (Empréstimo)")
            obra_id_em = selecionar_obra_acao("eq_ent_obra")
            eqs_disp = [e for e in listar_equipamentos(obra_id_em) if e["quantidade_disponivel"] > 0] if obra_id_em else []
            colabs_eq = listar_colaboradores(obra_id_em) if obra_id_em else []
            if eqs_disp and colabs_eq:
                op_eq = {f"{e['codigo']} - {e['nome']} (Disp: {e['quantidade_disponivel']})": e["id"] for e in eqs_disp}
                op_cl = {f"{c['matricula']} - {c['nome']}": c["id"] for c in colabs_eq}
                with st.form("form_ent_eq"):
                    eq_s = st.selectbox("Equipamento", list(op_eq.keys()))
                    cl_s = st.selectbox("Colaborador", list(op_cl.keys()))
                    qtd_e = st.number_input("Quantidade", min_value=1, value=1)
                    obs_e = st.text_input("Observação / Estado na entrega")
                    if st.form_submit_button("Registrar Entrega", type="primary"):
                        try:
                            entregar_equipamento(obra_id_em, op_eq[eq_s], op_cl[cl_s], qtd_e, user["nome"], obs_e)
                            st.success("Entrega registrada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.info("Necessário ter equipamentos disponíveis e colaboradores cadastrados.")

        with col_dev:
            st.subheader("Registrar Devolução")
            em_uso = listar_movimentacoes_equipamentos(obra_filtro_id, status="EM USO")
            if em_uso:
                op_dev = {
                    f"#{m['id']} | {m['equipamento_nome']} (x{m['quantidade']}) — {m['colaborador_nome']} ({m['data_entrega'][:10]})": m["id"]
                    for m in em_uso
                }
                with st.form("form_dev_eq"):
                    dev_s = st.selectbox("Selecione o empréstimo em aberto", list(op_dev.keys()))
                    obs_d = st.text_input("Estado na devolução (Ex: OK, avariado...)")
                    if st.form_submit_button("Confirmar Devolução", type="primary"):
                        try:
                            devolver_equipamento(op_dev[dev_s], user["nome"], obs_d)
                            st.success("Devolução registrada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.success("Nenhum equipamento pendente de devolução.")

    with q4:
        st.subheader("Histórico de Entregas e Devoluções")
        st_f = st.selectbox("Status", ["TODOS", "EM USO", "DEVOLVIDO"])
        hist_eq = listar_movimentacoes_equipamentos(obra_filtro_id, status=st_f)
        if hist_eq:
            df_heq = pd.DataFrame(hist_eq)
            st.dataframe(df_heq, use_container_width=True, hide_index=True)
            st.download_button(
                "Baixar Histórico CSV",
                df_heq.to_csv(index=False).encode("utf-8-sig"),
                file_name="historico_equipamentos.csv",
                mime="text/csv",
            )
        else:
            st.info("Nenhuma movimentação registrada.")


# ===================== 6. COLABORADORES =====================
elif pagina == "Colaboradores":
    colabs = listar_colaboradores(obra_filtro_id)
    funcoes_distintas = len({c["funcao"].strip().upper() for c in colabs})

    render_kpi_cards([
        ("Colaboradores Ativos", str(len(colabs))),
        ("Funções Cadastradas", str(funcoes_distintas)),
    ])

    c1, c2 = st.columns([1, 2])
    with c1:
        st.subheader("Novo Colaborador")
        obra_id_c = selecionar_obra_acao("col_cad_obra")
        with st.form("form_cad_colab"):
            mat = st.text_input("Matrícula")
            nome = st.text_input("Nome Completo")
            funcao = st.text_input("Função")
            if st.form_submit_button("Cadastrar", type="primary"):
                try:
                    cadastrar_colaborador(obra_id_c, mat, nome, funcao)
                    st.success("Colaborador cadastrado!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro: {e}")
    with c2:
        st.subheader("Lista de Colaboradores")
        if colabs:
            df_col = pd.DataFrame(colabs)[["obra_nome", "matricula", "nome", "funcao"]]
            df_col.columns = ["Obra", "Matrícula", "Nome", "Função"]
            st.dataframe(df_col, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum colaborador cadastrado.")


# ===================== 7. OBRAS E ACESSOS (MASTER) =====================
elif pagina == "Obras e Acessos" and user["perfil"] == "master":
    o_aba1, o_aba2 = st.tabs(["Gerenciar Obras", "Gerenciar Logins"])

    with o_aba1:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Nova Obra")
            with st.form("form_nova_obra"):
                cod = st.text_input("Código da Obra", placeholder="OBRA-03")
                nome = st.text_input("Nome da Obra")
                cli = st.text_input("Cliente", value="Vipetro")
                cid = st.text_input("Cidade")
                if st.form_submit_button("Criar Obra", type="primary"):
                    try:
                        criar_obra(cod, nome, cli, cid)
                        st.success("Obra criada com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col2:
            st.subheader("Excluir Obra")
            obras_atuais = listar_obras()
            if obras_atuais:
                op_ob = {f"{o['codigo']} - {o['nome']}": o["id"] for o in obras_atuais}
                ob_del = st.selectbox("Selecione a obra para excluir", list(op_ob.keys()))
                conf_ob = st.checkbox("Confirmo que desejo excluir esta obra e todos os dados vinculados.")
                if st.button("Excluir Obra", disabled=not conf_ob):
                    try:
                        excluir_obra(op_ob[ob_del])
                        st.success("Obra excluída com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        st.divider()
        st.subheader("Obras Cadastradas")
        st.dataframe(pd.DataFrame(listar_obras()), use_container_width=True, hide_index=True)

    with o_aba2:
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Criar Novo Login")
            obras_u = listar_obras()
            op_ou = {f"{o['codigo']} - {o['nome']}": o["id"] for o in obras_u}
            with st.form("form_novo_user"):
                nome_u = st.text_input("Nome do Responsável")
                login_u = st.text_input("Usuário (login)")
                senha_u = st.text_input("Senha", type="password")
                perfil_u = st.selectbox("Perfil", ["obra", "master"])
                obra_u = st.selectbox("Obra (se perfil = obra)", list(op_ou.keys())) if op_ou else None
                if st.form_submit_button("Criar Usuário", type="primary"):
                    try:
                        criar_usuario(
                            nome_u,
                            login_u,
                            senha_u,
                            perfil_u,
                            op_ou[obra_u] if (perfil_u == "obra" and obra_u) else None,
                        )
                        st.success("Usuário criado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col2:
            st.subheader("Excluir Login")
            todos_usuarios = listar_usuarios()
            usuarios_excluiveis = [u for u in todos_usuarios if u["id"] != user["id"]]
            if usuarios_excluiveis:
                op_u_del = {
                    f"{u['usuario']} — {u['nome']} ({u['perfil'].upper()} | {u['obra_nome']})": u["id"]
                    for u in usuarios_excluiveis
                }
                u_del_label = st.selectbox("Selecione o login para excluir", list(op_u_del.keys()))
                conf_u_del = st.checkbox("Confirmo a exclusão permanente deste login de acesso.")
                if st.button("Excluir Login", disabled=not conf_u_del):
                    try:
                        excluir_usuario(op_u_del[u_del_label], user["id"])
                        st.success("Login excluído com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
            else:
                st.info("Não há outros logins disponíveis para exclusão.")

        st.divider()
        st.subheader("Logins Cadastrados")
        df_usr = pd.DataFrame(listar_usuarios())[["id", "nome", "usuario", "perfil", "obra_nome"]]
        df_usr.columns = ["ID", "Nome", "Login", "Perfil", "Obra Vinculada"]
        st.dataframe(df_usr, use_container_width=True, hide_index=True)