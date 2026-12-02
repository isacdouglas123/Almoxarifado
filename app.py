import base64
from datetime import date, timedelta
import re
import time
from io import BytesIO
from pathlib import Path

import altair as alt
import pandas as pd
import streamlit as st
import streamlit.components.v1 as components
from PIL import Image, ImageChops

from regras import (
    ajustar_estoque_material,
    alternar_status_empresa,
    atualizar_dados_equipamento,
    atualizar_valor_equipamento,
    autenticar_usuario,
    cadastrar_colaborador,
    cadastrar_epi,
    cadastrar_equipamento,
    cadastrar_material,
    criar_empresa,
    criar_obra,
    criar_usuario,
    devolver_equipamento,
    editar_colaborador,
    editar_epi,
    editar_material,
    entrada_estoque_epi,
    entregar_epi,
    entregar_equipamento,
    excluir_colaborador,
    excluir_empresa,
    excluir_epi,
    excluir_equipamento,
    excluir_material,
    excluir_obra,
    excluir_usuario,
    listar_auditoria,
    listar_colaboradores,
    listar_empresas,
    listar_epis,
    listar_equipamentos,
    listar_equipamentos_quebrados,
    listar_materiais,
    listar_movimentacoes_epi,
    listar_movimentacoes_equipamentos,
    listar_movimentacoes_materiais,
    listar_obras,
    listar_usuarios,
    movimentar_material,
    obter_alertas,
    registrar_equipamento_quebrado,
    resumo_financeiro_completo,
    retornar_equipamento_quebrado,
    vincular_epi_funcao,
)
from email_utils import EmailNaoConfigurado, enviar_solicitacao_implantacao
from relatorios import formatar_brl, gerar_csv_com_cabecalho, montar_html_relatorio_executivo
from seed import popular_dados_iniciais

BASE_DIR = Path(__file__).resolve().parent

st.set_page_config(
    page_title="OBRACONTROL | Sistema de Gestão de Obras e Almoxarifado",
    layout="wide",
    initial_sidebar_state="expanded",
)

st.markdown(
    '<meta name="google-site-verification" content="M9JXkbPt2z-5Cf3jxqbhvlsHrgWziNZ2gPDi6Ku2hjs" />',
    unsafe_allow_html=True,
)

if "banco_inicializado" not in st.session_state:
    popular_dados_iniciais()
    st.session_state["banco_inicializado"] = True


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


@st.cache_data(show_spinner=False)
def _preparar_logo_transparente(path_str: str | None) -> str:
    if not path_str:
        return ""
    path = Path(path_str)
    if not path.exists():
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


@st.cache_data(show_spinner=False)
def _obter_fundo_login_css(path_str: str | None) -> str:
    if path_str:
        path = Path(path_str)
        if path.exists():
            b64 = base64.b64encode(path.read_bytes()).decode("utf-8")
            ext = path.suffix.lstrip(".").lower()
            mime = "jpeg" if ext in ("jpg", "jpeg") else ext
            return f"url('data:image/{mime};base64,{b64}')"

    svg = (
        '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 1600 900" preserveAspectRatio="xMidYMid slice">'
        '<defs><linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        '<stop offset="0%" stop-color="#071934"/><stop offset="100%" stop-color="#12408F"/>'
        '</linearGradient></defs><rect width="1600" height="900" fill="url(#bg)"/></svg>'
    )
    b64_svg = base64.b64encode(svg.encode("utf-8")).decode("utf-8")
    return f"url('data:image/svg+xml;base64,{b64_svg}')"


LOGO_PATH = _encontrar_arquivo_imagem(["logo", "vipetro", "whatsapp"], ignorar=["fundo", "banner"])
FUNDO_PATH = _encontrar_arquivo_imagem(["fundo", "banner"])
LOGO_B64 = _preparar_logo_transparente(str(LOGO_PATH) if LOGO_PATH else None)


def formatar_moeda(valor: float) -> str:
    return f"R$ {valor:,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def render_subnav(label: str, options: list[str], key: str) -> str:
    if hasattr(st, "segmented_control"):
        escolha = st.segmented_control(
            label,
            options=options,
            default=options[0],
            label_visibility="collapsed",
            key=key,
        )
        return escolha if escolha in options else options[0]
    return st.radio(
        label,
        options=options,
        horizontal=True,
        label_visibility="collapsed",
        key=key,
    )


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


def _serie_numerica_por_padrao(df: pd.DataFrame, padroes: tuple[str, ...]) -> pd.Series:
    for col in df.columns:
        col_low = str(col).strip().lower()
        if any(p in col_low for p in padroes):
            return pd.to_numeric(df[col], errors="coerce").fillna(0.0)
    return pd.Series([0.0] * len(df), index=df.index, dtype="float64")


def _resumo_movimentacoes_seguro(df: pd.DataFrame) -> tuple[float, float]:
    qtd_s = _serie_numerica_por_padrao(df, ("quantidade", "qtd"))
    val_total_s = _serie_numerica_por_padrao(df, ("valor_total", "valortotal", "total"))
    val_unit_s = _serie_numerica_por_padrao(df, ("valor_unitario", "valorunitario", "unitario", "valor"))

    qtd_soma = float(qtd_s.sum())
    if float(val_total_s.abs().sum()) > 0:
        val_soma = float(val_total_s.sum())
    else:
        val_soma = float((qtd_s * val_unit_s).sum())
    return qtd_soma, val_soma


def _filtrar_df_por_data(df: pd.DataFrame, dt_ini: date, dt_fim: date) -> pd.DataFrame:
    if df.empty:
        return df

    col_data = None
    prioridades = ("data_entrega", "data_ocorrencia", "data", "criado_em", "data_movimentacao", "data_devolucao")
    cols_lower = {str(c).strip().lower(): c for c in df.columns}
    for chave in prioridades:
        if chave in cols_lower:
            col_data = cols_lower[chave]
            break
    if col_data is None:
        for c in df.columns:
            if "data" in str(c).lower():
                col_data = c
                break
    if col_data is None:
        return df

    datas_parseadas = pd.to_datetime(df[col_data], errors="coerce").dt.date
    mascara_valida = datas_parseadas.notna()
    if not mascara_valida.any():
        return df

    mascara_periodo = mascara_valida & (datas_parseadas >= dt_ini) & (datas_parseadas <= dt_fim)
    return df[mascara_periodo].copy()


# ===================== LANDING PAGE + LOGIN =====================
@st.dialog("Solicitar implantação")
def dialog_solicitar_implantacao():
    st.caption("Preencha os dados abaixo e nossa equipe entrará em contato para liberar o acesso da sua empresa.")
    with st.form("form_solicitar_implantacao"):
        empresa = st.text_input("Nome da empresa *")
        cnpj = st.text_input("CNPJ *", placeholder="00.000.000/0000-00")
        responsavel = st.text_input("Nome do responsável (Master) *")
        c1, c2 = st.columns(2)
        email = c1.text_input("E-mail para contato *")
        telefone = c2.text_input("Telefone / WhatsApp *")
        cidade = st.text_input("Cidade / UF", placeholder="Ex: Mossoró-RN")
        c3, c4 = st.columns(2)
        qtd_obras = c3.number_input("Quantidade de obras", min_value=1, value=1, step=1)
        qtd_almox = c4.number_input("Quantidade de almoxarifes", min_value=1, value=1, step=1)
        observacoes = st.text_area("Observações (opcional)", height=80)
        enviar = st.form_submit_button("ENVIAR SOLICITAÇÃO", type="primary", use_container_width=True)

    if not enviar:
        return

    ultimo = st.session_state.get("ultima_solicitacao_ts", 0)
    if time.time() - ultimo < 60:
        st.warning("Aguarde um minuto antes de enviar uma nova solicitação.")
        return

    erros = []
    if not empresa.strip():
        erros.append("Informe o nome da empresa.")
    if len(re.sub(r"\D", "", cnpj)) != 14:
        erros.append("CNPJ inválido (deve ter 14 dígitos).")
    if not responsavel.strip():
        erros.append("Informe o nome do responsável.")
    if not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", email.strip()):
        erros.append("E-mail inválido.")
    if len(re.sub(r"\D", "", telefone)) < 10:
        erros.append("Informe um telefone/WhatsApp com DDD.")
    if erros:
        for e in erros:
            st.error(e)
        return

    try:
        enviar_solicitacao_implantacao(
            {
                "empresa": empresa,
                "cnpj": cnpj,
                "responsavel": responsavel,
                "email": email,
                "telefone": telefone,
                "cidade": cidade or "-",
                "qtd_obras": int(qtd_obras),
                "qtd_almoxarifes": int(qtd_almox),
                "observacoes": observacoes,
            }
        )
        st.session_state["ultima_solicitacao_ts"] = time.time()
        st.success("Solicitação enviada com sucesso! Entraremos em contato em breve.")
    except EmailNaoConfigurado:
        st.error("O envio automático ainda não está configurado. Escreva para suportealm2@gmail.com.")
    except Exception:
        st.error("Não foi possível enviar agora. Tente novamente ou escreva para suportealm2@gmail.com.")


def tela_landing_e_login():
    fundo_css = _obter_fundo_login_css(str(FUNDO_PATH) if FUNDO_PATH else None)
    marca_html = (
        '<div style="line-height:1.1;">'
        '<div style="font-weight:900;font-size:1.75rem;letter-spacing:2.5px;">'
        '<span style="color:#0B1F3A;">OBRA</span><span style="color:#1649B8;">CONTROL</span>'
        '</div>'
        '<div style="font-size:0.68rem;font-weight:700;letter-spacing:3.2px;color:#64748B;margin-top:5px;">'
        'ERP E ALMOXARIFADO'
        '</div>'
        '</div>'
    )

    st.markdown(
        f"""
        <style>
        html {{ scroll-behavior: smooth; }}
        .stAppDeployButton, #MainMenu, footer {{ display: none !important; }}
        header[data-testid="stHeader"] {{ background: transparent !important; }}
        section[data-testid="stSidebar"] {{ display: none !important; }}
        .stApp {{
            background-color: #F8FAFC;
        }}
        .block-container {{ padding: 0 !important; max-width: 100% !important; }}
        html, body, .stApp, [data-testid="stAppViewContainer"], [data-testid="stMain"] {{
            overflow-x: hidden !important;
        }}

        .lp-navbar {{
            width: 100%;
            background-color: #FFFFFF;
            padding: 1rem 4.5rem;
            display: flex;
            justify-content: space-between;
            align-items: center;
            border-bottom: 1px solid #E2E8F0;
            box-sizing: border-box;
            flex-wrap: wrap;
            gap: 1rem;
        }}
        .lp-nav-right {{
            display: flex;
            gap: 2rem;
            align-items: center;
            flex-wrap: wrap;
        }}
        .lp-nav-links {{
            display: flex;
            gap: 1.8rem;
            align-items: center;
        }}
        .lp-nav-links a {{
            color: #334155;
            text-decoration: none;
            font-weight: 600;
            font-size: 0.93rem;
        }}
        .lp-nav-links a:hover {{
            color: #1649B8;
        }}
        .lp-nav-badge {{
            background-color: #0B1F3A;
            color: #FFFFFF;
            padding: 0.6rem 1.15rem;
            font-size: 0.75rem;
            font-weight: 800;
            letter-spacing: 0.8px;
            border-radius: 6px;
        }}

        .st-key-hero_bg {{
            background-image: linear-gradient(120deg, rgba(7, 25, 52, 0.96) 0%,
                rgba(12, 43, 91, 0.92) 55%, rgba(18, 64, 143, 0.88) 100%), {fundo_css};
            background-size: cover;
            background-position: center;
            padding: 5.5rem 4.5rem 7rem 4.5rem !important;
            min-height: 100vh;
            justify-content: center;
            margin-bottom: 0;
        }}
        .st-key-hero_bg [data-testid="stHeaderActionElements"] {{ display: none !important; }}
        .hero-tag {{
            display: inline-block;
            background-color: #E0F2FE;
            color: #0369A1;
            font-size: 0.74rem;
            font-weight: 800;
            letter-spacing: 1px;
            padding: 0.4rem 0.95rem;
            border-radius: 6px;
            margin-bottom: 1.3rem;
        }}
        .hero-title {{
            color: #FFFFFF !important;
            font-size: 2.8rem;
            font-weight: 800;
            line-height: 1.15;
            margin: 0 0 1.1rem 0;
        }}
        .hero-desc {{
            color: #CBD5E1 !important;
            font-size: 1.05rem;
            line-height: 1.6;
            margin: 0 0 1.8rem 0;
            max-width: 590px;
        }}
        .hero-pills {{
            display: grid;
            grid-template-columns: repeat(2, minmax(0, 1fr));
            gap: 0.8rem;
            max-width: 560px;
        }}
        .hero-pill {{
            background: rgba(255, 255, 255, 0.08);
            border: 1px solid rgba(255, 255, 255, 0.16);
            color: #FFFFFF !important;
            padding: 0.7rem 0.95rem;
            border-radius: 7px;
            font-size: 0.88rem;
            font-weight: 600;
        }}

        div[data-testid="stForm"] {{
            background-color: #FFFFFF !important;
            border: none !important;
            border-top: 5px solid #1649B8 !important;
            border-radius: 12px !important;
            padding: 2rem 2rem 1.8rem 2rem !important;
            box-shadow: 0 22px 48px rgba(0, 0, 0, 0.35) !important;
            max-width: 430px !important;
            margin: 0 auto !important;
        }}
        .card-login-titulo {{
            color: #0F172A;
            font-size: 1.4rem;
            font-weight: 800;
            text-align: center;
            margin: 0 0 0.25rem 0;
        }}
        .card-login-sub {{
            color: #64748B;
            font-size: 0.86rem;
            text-align: center;
            margin: 0 0 1.2rem 0;
        }}
        div[data-testid="stForm"] input {{
            border-radius: 7px !important;
            background-color: #F1F5F9 !important;
            border: 1px solid #CBD5E1 !important;
            color: #0F172A !important;
        }}
        div[data-testid="stForm"] [data-testid="stTextInput"] button {{
            background: transparent !important;
            border: none !important;
            color: #64748B !important;
            box-shadow: none !important;
        }}
        div[data-testid="stForm"] button[kind="primaryFormSubmit"] {{
            background-color: #1649B8 !important;
            border-color: #1649B8 !important;
            color: #FFFFFF !important;
            border-radius: 7px !important;
            font-weight: 800 !important;
            letter-spacing: 0.6px !important;
            padding: 0.7rem 1rem !important;
            margin-top: 0.5rem !important;
        }}

        .lp-section {{
            padding: 4rem 4rem 2.2rem 4rem;
        }}
        .lp-section-header {{
            text-align: center;
            max-width: 720px;
            margin: 0 auto 2rem auto;
        }}
        .lp-section-tag {{
            color: #1649B8;
            font-weight: 800;
            font-size: 0.8rem;
            letter-spacing: 1.2px;
            text-transform: uppercase;
        }}
        .lp-section-title {{
            color: #0B1F3A;
            font-size: 2rem;
            font-weight: 800;
            margin: 0.3rem 0 0.6rem 0;
        }}
        .lp-section-sub {{
            color: #475569;
            font-size: 1rem;
        }}
        .feature-card {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-top: 4px solid #1649B8;
            border-radius: 10px;
            padding: 1.6rem;
            height: 100%;
            box-shadow: 0 6px 18px rgba(15, 23, 42, 0.04);
            scroll-margin-top: 24px;
        }}
        .feature-icon {{
            display: inline-block;
            background: #EFF6FF;
            color: #1649B8;
            font-weight: 800;
            font-size: 0.82rem;
            padding: 0.35rem 0.7rem;
            border-radius: 6px;
            margin-bottom: 0.9rem;
        }}
        .feature-card h3 {{
            color: #0F172A;
            font-size: 1.15rem;
            font-weight: 700;
            margin: 0 0 0.6rem 0;
        }}
        .feature-card p {{
            color: #475569;
            font-size: 0.92rem;
            line-height: 1.55;
            margin: 0;
        }}
        .why-card {{
            background: #FFFFFF;
            border: 1px solid #E2E8F0;
            border-left: 4px solid #0B1F3A;
            border-radius: 10px;
            padding: 1.45rem 1.5rem;
            height: 100%;
            box-shadow: 0 4px 14px rgba(15, 23, 42, 0.04);
        }}
        .why-badge {{
            display: inline-block;
            background: #E0F2FE;
            color: #0369A1;
            font-weight: 800;
            font-size: 0.76rem;
            letter-spacing: 0.6px;
            padding: 0.3rem 0.65rem;
            border-radius: 5px;
            margin-bottom: 0.75rem;
        }}
        .why-card h3 {{
            color: #0B1F3A;
            font-size: 1.08rem;
            font-weight: 800;
            margin: 0 0 0.5rem 0;
        }}
        .why-card p {{
            color: #475569;
            font-size: 0.9rem;
            line-height: 1.55;
            margin: 0;
        }}
        .st-key-cta_banner {{
            background: linear-gradient(90deg, #071934 0%, #1649B8 100%);
            border-radius: 12px;
            padding: 2rem 3rem !important;
            margin: 2.2rem 4rem 2.5rem 4rem;
            align-items: center;
        }}
        .st-key-cta_banner h3, .st-key-cta_banner p {{ color: #FFFFFF !important; margin: 0 0 0.4rem 0; }}
        .st-key-cta_banner p {{ color: #DBEAFE !important; font-size: 0.95rem; }}
        .st-key-cta_banner button {{
            background: #FFFFFF !important;
            color: #0B1F3A !important;
            border: none !important;
            border-radius: 8px !important;
            font-weight: 800 !important;
            padding: 0.85rem 1.4rem !important;
            width: 100%;
        }}
        .st-key-cta_banner button:hover,
        .st-key-cta_banner button:focus,
        .st-key-cta_banner button:active {{
            background: #E0F2FE !important;
            color: #0B1F3A !important;
            border: none !important;
            box-shadow: none !important;
        }}
        .st-key-cta_banner button p,
        .st-key-cta_banner button span,
        .st-key-cta_banner button div {{
            color: #0B1F3A !important;
            font-weight: 800 !important;
            letter-spacing: 0.6px;
        }}
        div[role="dialog"] div[data-testid="stForm"] {{
            max-width: 100% !important;
            border: none !important;
            box-shadow: none !important;
            padding: 0 !important;
            margin: 0 !important;
        }}

        .lp-footer {{
            background: #071934;
            color: #94A3B8;
            text-align: center;
            padding: 1.4rem;
            font-size: 0.85rem;
        }}
        </style>

        <div class="lp-navbar">
            <div>{marca_html}</div>
            <div class="lp-nav-right">
                <div class="lp-nav-links">
                    <a href="#almoxarifado">Almoxarifado</a>
                    <a href="#epis">Controle de EPIs</a>
                    <a href="#ferramentas">Ferramentas</a>
                    <a href="#custos-patrimonio">Financeiro por Obra</a>
                </div>
                <span class="lp-nav-badge">PLATAFORMA DE ENGENHARIA</span>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    with st.container(key="hero_bg"):
        col_esq, col_dir = st.columns([1.35, 0.95], gap="large")
        with col_esq:
            st.markdown(
                """
                <div style="padding-top: 0.5rem;">
                    <div class="hero-tag">SOFTWARE DE GESTÃO PARA ENGENHARIA E CONSTRUÇÃO</div>
                    <h1 class="hero-title">Controle total das suas obras, almoxarifado e custos em um só lugar.</h1>
                    <p class="hero-desc">
                        Elimine planilhas descentralizadas e perdas de materiais. Gerencie múltiplos canteiros de obras em tempo real,
                        rastreie entregas de EPIs com validade de CA, controle cautelas de ferramentas e acompanhe o patrimônio por unidade.
                    </p>
                    <div class="hero-pills">
                        <span class="hero-pill">✓ Multi-Obras e Multi-Empresas</span>
                        <span class="hero-pill">✓ Alerta de Estoque Mínimo e CA</span>
                        <span class="hero-pill">✓ Relatórios CSV Instantâneos</span>
                        <span class="hero-pill">✓ Controle de Acesso por Perfil</span>
                    </div>
                </div>
                """,
                unsafe_allow_html=True,
            )

        with col_dir:
            with st.form("form_login"):
                st.markdown(
                    """
                    <div class="card-login-titulo">Acessar Plataforma</div>
                    <div class="card-login-sub">Entre com seu usuário corporativo ou de obra</div>
                    """,
                    unsafe_allow_html=True,
                )
                usuario = st.text_input("Usuário", placeholder="Ex: dev, master ou obra1")
                senha = st.text_input("Senha", type="password", placeholder="Digite sua senha")
                entrar = st.form_submit_button("ENTRAR NO SISTEMA", type="primary", use_container_width=True)
                if entrar:
                    try:
                        user = autenticar_usuario(usuario, senha)
                        if user:
                            st.session_state["usuario_logado"] = user
                            st.rerun()
                        else:
                            st.error("Usuário ou senha inválidos.")
                    except Exception as e:
                        st.error(str(e))

    st.markdown(
        """
        <div class="lp-section">
            <div class="lp-section-header">
                <div class="lp-section-tag">MÓDULOS INTEGRADOS</div>
                <h2 class="lp-section-title">Tudo o que o canteiro de obras precisa para operar sem desperdício</h2>
                <p class="lp-section-sub">
                    Desenvolvido na prática da engenharia para conectar o almoxarife na ponta ao gestor no escritório.
                </p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, c1, c2, c3, c4, _ = st.columns([0.12, 1, 1, 1, 1, 0.12], gap="medium")
    with c1:
        st.markdown(
            """
            <div id="almoxarifado" class="feature-card">
                <div class="feature-icon">01 • ALMOXARIFADO</div>
                <h3>Materiais e Estoque</h3>
                <p>Entradas com atualização de custo unitário, baixas por frente de serviço, ajuste de inventário auditado e alertas automáticos de estoque mínimo.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c2:
        st.markdown(
            """
            <div id="epis" class="feature-card">
                <div class="feature-icon">02 • SEGURANÇA</div>
                <h3>Controle de EPIs e CA</h3>
                <p>Vínculo de EPI obrigatório por função, controle de validade em dias, alerta de vencimento e histórico completo de entregas por matrícula.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c3:
        st.markdown(
            """
            <div id="ferramentas" class="feature-card">
                <div class="feature-icon">03 • PATRIMÔNIO</div>
                <h3>Equipamentos e Ferramentas</h3>
                <p>Gestão de cautelas (empréstimo e devolução), rastreamento de equipamentos próprios e alugados, controle de quebras e cálculo patrimonial.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with c4:
        st.markdown(
            """
            <div id="custos-patrimonio" class="feature-card">
                <div class="feature-icon">04 • GESTÃO</div>
                <h3>Custos e Patrimônio</h3>
                <p>Visão consolidada do saldo atual em mãos vs. acumulado de entradas, curva de peso percentual dos itens mais caros e exportação em CSV.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    st.markdown(
        """
        <div class="lp-section" style="padding-top: 3.2rem; padding-bottom: 1.8rem;">
            <div class="lp-section-header">
                <div class="lp-section-tag">DIFERENCIAIS OBRACONTROL</div>
                <h2 class="lp-section-title">Por que construtoras e engenheiros escolhem o OBRACONTROL</h2>
                <p class="lp-section-sub">
                    Sem implantação demorada, sem hardware caro e com visibilidade financeira imediata da sua operação.
                </p>
            </div>
        </div>
        """,
        unsafe_allow_html=True,
    )

    _, w1, w2, w3, w4, _ = st.columns([0.12, 1, 1, 1, 1, 0.12], gap="medium")
    with w1:
        st.markdown(
            """
            <div class="why-card">
                <div class="why-badge">AGILIDADE</div>
                <h3>Implantação no Mesmo Dia</h3>
                <p>Esqueça semanas de configuração ou consultorias complexas. Sua empresa recebe o ambiente e os acessos prontos em minutos.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with w2:
        st.markdown(
            """
            <div class="why-card">
                <div class="why-badge">100% NA NUVEM</div>
                <h3>Sem Equipamentos Caros</h3>
                <p>Funciona direto no navegador do computador, tablet ou celular do canteiro, sem exigir coletores de dados ou leitores biométricos.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with w3:
        st.markdown(
            """
            <div class="why-card">
                <div class="why-badge">FINANCEIRO REAL</div>
                <h3>Saldo em Reais por Obra</h3>
                <p>Acompanhe na hora o valor parado em materiais, EPIs e ferramentas por unidade e no consolidado geral da construtora.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )
    with w4:
        st.markdown(
            """
            <div class="why-card">
                <div class="why-badge">SEGURANÇA</div>
                <h3>Acesso Isolado por Canteiro</h3>
                <p>Cada almoxarife movimenta apenas a sua própria obra, enquanto o gestor Master acompanha todas as frentes em um único painel.</p>
            </div>
            """,
            unsafe_allow_html=True,
        )

    with st.container(key="cta_banner"):
        col_txt, col_btn = st.columns([3, 1], vertical_alignment="center")
        with col_txt:
            st.markdown(
                """
                <h3>Quer testar o OBRACONTROL gratuitamente na sua obra?</h3>
                <p>Solicite uma demonstração sem compromisso e tenha controle isolado de todas as suas obras com logins dedicados para cada almoxarife.</p>
                """,
                unsafe_allow_html=True,
            )
        with col_btn:
            if st.button("SOLICITAR IMPLANTAÇÃO", key="btn_solicitar_implantacao"):
                dialog_solicitar_implantacao()

    st.markdown(
        """
        <div class="lp-footer">
            OBRACONTROL • Plataforma de Engenharia • Suporte e Implantação: suportealm2@gmail.com
        </div>
        """,
        unsafe_allow_html=True,
    )


if "usuario_logado" not in st.session_state:
    tela_landing_e_login()
    st.stop()

user = st.session_state["usuario_logado"]

if user.get("perfil") != "super_admin" and not user.get("empresa_id"):
    del st.session_state["usuario_logado"]
    st.error("Sessão inválida: usuário sem empresa vinculada.")
    st.stop()

# ===================== ESTILO PRINCIPAL INTERNO =====================
st.markdown(
    """
    <style>
    .stAppDeployButton, #MainMenu, footer { display: none !important; }
    .stApp { background-color: #F4F7FB; }

    section[data-testid="stSidebar"] {
        background-color: #06173A !important;
        border-right: 1px solid #14305C !important;
    }
    section[data-testid="stSidebar"] > div:first-child {
        padding-top: 0 !important;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarHeader"] {
        position: absolute !important;
        top: 0;
        right: 0;
        width: auto !important;
        height: auto !important;
        min-height: 0 !important;
        padding: 0.5rem 0.75rem !important;
        z-index: 5;
    }
    section[data-testid="stSidebar"] [data-testid="stSidebarUserContent"] {
        padding-top: 0 !important;
    }
    section[data-testid="stSidebar"] .stMarkdown p,
    section[data-testid="stSidebar"] .stMarkdown span,
    section[data-testid="stSidebar"] label[data-testid="stWidgetLabel"] p {
        color: #CBD5E1 !important;
    }

    .sb-brand-header {
        text-align: center;
        display: flex;
        flex-direction: column;
        justify-content: center;
        align-items: center;
        width: 100%;
        min-height: 130px;
        padding: 0 0.2rem;
        border-bottom: 1px solid #14305C;
        margin-bottom: 1rem;
    }
    .sb-brand-name {
        color: #FFFFFF !important;
        font-size: 1.85rem;
        font-weight: 900;
        letter-spacing: 2.2px;
        line-height: 1.1;
    }
    .sb-brand-desc {
        color: #38BDF8 !important;
        font-size: 0.72rem;
        font-weight: 700;
        letter-spacing: 2.2px;
        margin-top: 8px;
    }

    section[data-testid="stSidebar"] div[data-baseweb="select"] > div {
        background-color: #0C2552 !important;
        border-radius: 6px !important;
        border: 1px solid #214070 !important;
    }
    section[data-testid="stSidebar"] div[data-baseweb="select"] span,
    section[data-testid="stSidebar"] div[data-baseweb="select"] div {
        color: #F8FAFC !important;
        font-weight: 600 !important;
    }

    section[data-testid="stSidebar"] div[role="radiogroup"] {
        gap: 3px;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label > div:first-child {
        display: none !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label {
        background-color: transparent;
        padding: 9px 12px;
        border-radius: 7px;
        border-left: 3px solid transparent;
        transition: background-color 0.15s ease;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label:hover {
        background-color: rgba(255, 255, 255, 0.06);
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label[data-checked="true"],
    section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) {
        background-color: rgba(22, 73, 184, 0.60);
        border-left: 3px solid #38BDF8;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label p {
        color: #CBD5E1 !important;
        font-size: 0.93rem !important;
        font-weight: 500 !important;
    }
    section[data-testid="stSidebar"] div[role="radiogroup"] label:has(input:checked) p {
        color: #FFFFFF !important;
        font-weight: 700 !important;
    }

    .sb-client-footer {
        border-top: 1px solid #14305C;
        padding-top: 10px;
        margin-top: 12px;
        margin-bottom: 10px;
        font-size: 0.8rem;
        color: #94A3B8 !important;
    }
    .sb-client-footer strong {
        color: #FFFFFF !important;
    }

    section[data-testid="stSidebar"] .stButton > button {
        background-color: rgba(255, 255, 255, 0.07) !important;
        color: #E2E8F0 !important;
        border: 1px solid rgba(255, 255, 255, 0.16) !important;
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


def _fazer_logout() -> None:
    st.session_state.clear()
    st.session_state["banco_inicializado"] = True
    st.rerun()


def _escopo_seguranca() -> tuple[int | None, int | None]:
    """Retorna (empresa_id_restrita, obra_id_restrito) conforme o perfil logado."""
    if user["perfil"] == "super_admin":
        return None, None
    if user["perfil"] == "master":
        return user["empresa_id"], None
    return user["empresa_id"], user["obra_id"]


# ===================== SIDEBAR: SUPER ADMIN (DESENVOLVEDOR) =====================
if user["perfil"] == "super_admin":
    with st.sidebar:
        st.markdown(
            """
            <div class="sb-brand-header">
                <div class="sb-brand-name">OBRACONTROL</div>
                <div class="sb-brand-desc">PLATAFORMA DE ENGENHARIA</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        empresas_todas = listar_empresas()
        opcoes_emp = {"Visão Global (Todas as Empresas)": None}
        for emp in empresas_todas:
            opcoes_emp[f"{emp['nome']} ({'ATIVA' if emp['ativa'] else 'BLOQUEADA'})"] = emp["id"]

        emp_sel_label = st.selectbox("Inspecionar Empresa", list(opcoes_emp.keys()))
        empresa_ativa_id = opcoes_emp[emp_sel_label]

        obras = listar_obras(empresa_ativa_id)
        opcoes_obra_dev = {"Todas as Obras (Geral)": None}
        for o in obras:
            pref_emp = f"[{o['empresa_nome']}] " if (empresa_ativa_id is None and o.get("empresa_nome")) else ""
            opcoes_obra_dev[f"{pref_emp}{o['codigo']} - {o['nome']}"] = o["id"]
        obra_dev_label = st.selectbox("Unidade / Obra", list(opcoes_obra_dev.keys()))
        obra_filtro_id = opcoes_obra_dev[obra_dev_label]

        st.markdown("<hr style='border-color:#14305C;margin:10px 0;'>", unsafe_allow_html=True)

        paginas_dev = [
            "Painel SaaS (Empresas)",
            "Dashboard Gerencial",
            "Materiais e Estoque",
            "Custos e Patrimônio",
            "Controle de EPIs",
            "Equipamentos e Ferramentas",
            "Colaboradores",
            "Obras e Acessos",
        ]
        pagina = st.radio("Menu Desenvolvedor", paginas_dev, label_visibility="collapsed")

        st.markdown(
            f"""
            <div class="sb-client-footer">
                Cliente: <strong>{emp_sel_label}</strong> • Super Admin
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Sair do Sistema", use_container_width=True):
            _fazer_logout()

    subtitulo_unidade = f"{emp_sel_label} • {obra_dev_label}" if obra_filtro_id is not None else emp_sel_label
else:
    # ===================== SIDEBAR EMPRESA CLIENTE (MASTER / OBRA) =====================
    empresa_ativa_id = user["empresa_id"]
    nome_cliente = user.get("empresa_nome") or "Empresa Cliente"
    with st.sidebar:
        st.markdown(
            """
            <div class="sb-brand-header">
                <div class="sb-brand-name">OBRACONTROL</div>
                <div class="sb-brand-desc">PLATAFORMA DE ENGENHARIA</div>
            </div>
            """,
            unsafe_allow_html=True,
        )

        obras = listar_obras(empresa_ativa_id)
        if user["perfil"] == "master":
            opcoes_obra = {"Todas as Obras (Geral)": None}
            for o in obras:
                opcoes_obra[f"{o['codigo']} - {o['nome']}"] = o["id"]
            obra_label = st.selectbox("Unidade / Obra", list(opcoes_obra.keys()))
            obra_filtro_id = opcoes_obra[obra_label]
            subtitulo_unidade = f"{nome_cliente} • {obra_label}"
        else:
            obra_filtro_id = user["obra_id"]
            subtitulo_unidade = f"{nome_cliente} • {user['obra_nome']}"

        st.markdown("<hr style='border-color:#14305C;margin:10px 0;'>", unsafe_allow_html=True)

        paginas = [
            "Dashboard Gerencial",
            "Materiais e Estoque",
            "Custos e Patrimônio",
            "Controle de EPIs",
            "Equipamentos e Ferramentas",
            "Colaboradores",
        ]
        if user["perfil"] == "master":
            paginas.append("Obras e Acessos")

        pagina = st.radio("Menu Principal", paginas, label_visibility="collapsed")

        perfil_rodape = "Master" if user["perfil"] == "master" else (user.get("obra_nome") or "Obra")
        st.markdown(
            f"""
            <div class="sb-client-footer">
                Cliente: <strong>{nome_cliente}</strong> • {perfil_rodape}
            </div>
            """,
            unsafe_allow_html=True,
        )
        if st.button("Sair do Sistema", use_container_width=True):
            _fazer_logout()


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


def _resolver_contexto_relatorio(obra_alvo_id: int | None = None) -> tuple[str, str, str]:
    empresa_sistema = "OBRACONTROL"
    if user["perfil"] == "super_admin":
        empresa_obra = emp_sel_label if empresa_ativa_id else "Todas as Empresas"
    else:
        empresa_obra = user.get("empresa_nome") or "Empresa Cliente"

    oid = obra_alvo_id if obra_alvo_id is not None else obra_filtro_id
    if oid is not None:
        obra_obj = next((o for o in obras if o["id"] == oid), None)
        if not obra_obj and user.get("obra_id") == oid:
            obra_label = user.get("obra_nome") or str(oid)
        else:
            obra_label = f"{obra_obj['codigo']} - {obra_obj['nome']}" if obra_obj else str(oid)
    else:
        obra_label = "Todas as Obras (Consolidado)"

    return empresa_sistema, empresa_obra, obra_label


def _exibir_relatorio_padrao(
    titulo: str,
    df: pd.DataFrame,
    nome_arquivo_csv: str,
    resumo_cards: list[dict],
    totais_rodape: list[str] | None = None,
    obra_alvo_id: int | None = None,
    subtitulo_extra: str = "",
    chave_exp: str = "exp_rel",
) -> None:
    emp_sis, emp_obr, obr_lbl = _resolver_contexto_relatorio(obra_alvo_id)
    st.dataframe(df, use_container_width=True, hide_index=True)
    csv_bytes = gerar_csv_com_cabecalho(titulo, emp_sis, emp_obr, obr_lbl, df)
    st.download_button("Baixar Relatório CSV", csv_bytes, file_name=nome_arquivo_csv, mime="text/csv", key=chave_exp)

    with st.expander("Visualizar Relatório Padrão Corporativo (Impressão / PDF)", expanded=False):
        html_doc = montar_html_relatorio_executivo(
            titulo_relatorio=titulo,
            empresa_sistema=emp_sis,
            empresa_obra=emp_obr,
            obra_label=obr_lbl,
            resumo_cards=resumo_cards,
            colunas=list(df.columns),
            linhas=df.values.tolist(),
            totais_rodape=totais_rodape,
            subtitulo_extra=subtitulo_extra,
        )
        components.html(html_doc, height=620, scrolling=True)


# ===================== FRAGMENTOS DE MÓDULOS =====================
@st.fragment
def _render_dashboard_gerencial(obra_id_atual: int | None, emp_id_atual: int | None) -> None:
    alertas = obter_alertas(obra_id_atual, empresa_id=emp_id_atual)
    fin = resumo_financeiro_completo(obra_id_atual, empresa_id=emp_id_atual)
    eqps = listar_movimentacoes_equipamentos(obra_id_atual, status="EM USO", empresa_id=emp_id_atual)
    quebrados_abertos = listar_equipamentos_quebrados(obra_id_atual, status="QUEBRADO", empresa_id=emp_id_atual)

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
        ("Equipamentos Quebrados", str(sum(int(q["quantidade"]) for q in quebrados_abertos))),
    ])

    st.subheader("Alertas Ativos")
    alerta_sub = render_subnav(
        "Alertas Ativos",
        [
            "Materiais Abaixo do Mínimo",
            "EPIs Vencidos / A Vencer",
            "Colaboradores sem EPI Obrigatório",
        ],
        key="nav_sub_dashboard_alertas",
    )

    if alerta_sub == "Materiais Abaixo do Mínimo":
        df_mc = pd.DataFrame(alertas["materiais_criticos"])
        if not df_mc.empty:
            st.dataframe(df_mc, use_container_width=True, hide_index=True)
        else:
            st.success("Nenhum material abaixo do estoque mínimo.")
    elif alerta_sub == "EPIs Vencidos / A Vencer":
        df_ev = pd.DataFrame(alertas["epis_vencidos"] + alertas["epis_a_vencer"])
        if not df_ev.empty:
            st.dataframe(df_ev, use_container_width=True, hide_index=True)
        else:
            st.success("Nenhum EPI vencido ou próximo do vencimento.")
    elif alerta_sub == "Colaboradores sem EPI Obrigatório":
        df_so = pd.DataFrame(alertas["sem_epi_obrigatorio"])
        if not df_so.empty:
            st.dataframe(df_so, use_container_width=True, hide_index=True)
        else:
            st.success("Todos os colaboradores estão com os EPIs obrigatórios entregues.")


@st.fragment
def _render_materiais_estoque(obra_id_atual: int | None, emp_id_atual: int | None) -> None:
    emp_rest, obr_rest = _escopo_seguranca()
    mats = listar_materiais(obra_id_atual, empresa_id=emp_id_atual)
    valor_total_mat = sum(float(m["valor_total"] or 0) for m in mats)
    criticos_mat = sum(1 for m in mats if float(m["quantidade_atual"]) <= float(m["estoque_minimo"]))

    render_kpi_cards([
        ("Valor Total em Estoque", formatar_moeda(valor_total_mat)),
        ("Materiais Cadastrados", str(len(mats))),
        ("Abaixo do Estoque Mínimo", str(criticos_mat)),
    ])

    mat_sub = render_subnav(
        "Seção Materiais e Estoque",
        [
            "Estoque Atual",
            "Cadastrar / Editar / Excluir",
            "Entrada / Saída",
            "Ajuste de Inventário",
            "Relatório por Período",
        ],
        key="nav_sub_materiais",
    )

    if mat_sub == "Estoque Atual":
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

    elif mat_sub == "Cadastrar / Editar / Excluir":
        col_cad, col_ed_exc = st.columns(2)
        with col_cad:
            st.subheader("Novo Material")
            st.caption("Apenas Código e Nome/Descrição são obrigatórios. Quantidade e Valor Unitário podem ficar em 0.")
            obra_id_cad = selecionar_obra_acao("mat_cad_obra")
            with st.form("form_cad_mat"):
                codigo = st.text_input("Código *", placeholder="Ex: MAT-010")
                nome = st.text_input("Nome / Descrição do Material *")
                categoria = st.text_input("Categoria (opcional)", placeholder="Civil, Elétrica, Solda...")
                unidade = st.text_input("Unidade", value="UN")
                c_a, c_b, c_c = st.columns(3)
                qtd_ini = c_a.number_input("Qtd. Inicial (opcional)", min_value=0.0, value=0.0, step=1.0)
                est_min = c_b.number_input("Est. Mínimo (opcional)", min_value=0.0, value=0.0, step=1.0)
                val_unit = c_c.number_input("Valor Unit. (R$) (opcional)", min_value=0.0, value=0.0, step=0.50, format="%.2f")
                if st.form_submit_button("Cadastrar Material", type="primary"):
                    try:
                        cadastrar_material(
                            obra_id_cad,
                            codigo,
                            nome,
                            categoria,
                            unidade,
                            qtd_ini,
                            est_min,
                            val_unit,
                            user["nome"],
                            empresa_id_restrita=emp_rest,
                            obra_id_restrito=obr_rest,
                        )
                        st.success("Material cadastrado com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col_ed_exc:
            st.subheader("Editar Material")
            if mats:
                op_ed = {
                    f"{m['obra_nome']} | {m['codigo']} - {m['nome']}": m
                    for m in mats
                }
                esc_ed = st.selectbox("Selecione o material para editar", list(op_ed.keys()), key="mat_sel_edit")
                m_ed = op_ed[esc_ed]
                with st.form(f"form_edit_mat_{m_ed['id']}"):
                    ed_codigo = st.text_input("Código *", value=m_ed["codigo"])
                    ed_nome = st.text_input("Nome / Descrição do Material *", value=m_ed["nome"])
                    c_e1, c_e2 = st.columns(2)
                    ed_cat = c_e1.text_input("Categoria", value=m_ed.get("categoria") or "")
                    ed_unid = c_e2.text_input("Unidade", value=m_ed.get("unidade") or "UN")
                    c_e3, c_e4 = st.columns(2)
                    ed_min = c_e3.number_input(
                        "Estoque Mínimo",
                        min_value=0.0,
                        value=float(m_ed.get("estoque_minimo") or 0.0),
                        step=1.0,
                    )
                    ed_val = c_e4.number_input(
                        "Valor Unit. (R$)",
                        min_value=0.0,
                        value=float(m_ed.get("valor_unitario") or 0.0),
                        step=0.50,
                        format="%.2f",
                    )
                    if st.form_submit_button("Salvar Alterações do Material", type="primary"):
                        try:
                            editar_material(
                                material_id=m_ed["id"],
                                codigo=ed_codigo,
                                nome=ed_nome,
                                categoria=ed_cat,
                                unidade=ed_unid,
                                estoque_minimo=ed_min,
                                valor_unitario=ed_val,
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Material atualizado com sucesso!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")

                st.divider()
                st.subheader("Excluir Material")
                op_exc = {
                    f"{m['obra_nome']} | {m['codigo']} - {m['nome']} (Saldo: {m['quantidade_atual']})": m
                    for m in mats
                }
                esc_exc = st.selectbox("Selecione o material para excluir", list(op_exc.keys()), key="mat_sel_del")
                confirmar = st.checkbox("Confirmo que desejo excluir este material e seu histórico.")
                if st.button("Excluir Material", type="secondary", disabled=not confirmar):
                    try:
                        m_sel = op_exc[esc_exc]
                        excluir_material(
                            m_sel["id"],
                            obra_id_restrito=obr_rest,
                            empresa_id_restrita=emp_rest,
                        )
                        st.success("Material excluído com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
            else:
                st.info("Nenhum material disponível para edição ou exclusão.")

    elif mat_sub == "Entrada / Saída":
        st.subheader("Registrar Entrada ou Saída")
        obra_id_mov = selecionar_obra_acao("mat_mov_obra")
        mats_mov = listar_materiais(obra_id_mov, empresa_id=emp_id_atual) if obra_id_mov else []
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
                            obra_id_mov,
                            mat_sel["id"],
                            tipo_mov,
                            qtd_mov,
                            user["nome"],
                            obs_mov,
                            val_unit_mov,
                            empresa_id_restrita=emp_rest,
                            obra_id_restrito=obr_rest,
                        )
                        st.success(f"{tipo_mov} registrada com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
        else:
            st.info("Cadastre materiais nesta obra primeiro.")

    elif mat_sub == "Ajuste de Inventário":
        st.subheader("Ajuste de Estoque (Inventário Real)")
        st.caption("Utilize esta opção quando a contagem física divergir da quantidade registrada no sistema.")
        obra_id_aj = selecionar_obra_acao("mat_aj_obra")
        mats_aj = listar_materiais(obra_id_aj, empresa_id=emp_id_atual) if obra_id_aj else []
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
                        ajustar_estoque_material(
                            obra_id_aj,
                            mat_aj["id"],
                            qtd_real,
                            user["nome"],
                            motivo,
                            empresa_id_restrita=emp_rest,
                            obra_id_restrito=obr_rest,
                        )
                        st.success("Ajuste registrado e estoque atualizado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
        else:
            st.info("Nenhum material encontrado.")

    elif mat_sub == "Relatório por Período":
        st.subheader("Relatório de Entradas, Saídas e Ajustes")
        f1, f2, f3 = st.columns(3)
        dt_ini = f1.date_input("Data Inicial", value=date.today() - timedelta(days=30), key="mat_dt_ini")
        dt_fim = f2.date_input("Data Final", value=date.today(), key="mat_dt_fim")
        tipo_f = f3.selectbox("Tipo", ["TODOS", "ENTRADA", "SAIDA", "AJUSTE"], key="mat_tipo_f")

        movs = listar_movimentacoes_materiais(obra_id_atual, dt_ini.isoformat(), dt_fim.isoformat(), tipo_f, empresa_id=emp_id_atual)
        if movs:
            df_m = pd.DataFrame(movs)
            qtd_soma, val_soma = _resumo_movimentacoes_seguro(df_m)
            _exibir_relatorio_padrao(
                titulo="Relatório de Movimentação de Materiais",
                df=df_m,
                nome_arquivo_csv="relatorio_materiais.csv",
                resumo_cards=[
                    {"valor": str(len(df_m)), "label": "Registros", "sub": tipo_f},
                    {"valor": f"{qtd_soma:,.2f}".replace(",", "X").replace(".", ",").replace("X", "."), "label": "Qtd. Movimentada", "sub": "Período"},
                    {"valor": formatar_brl(val_soma), "label": "Valor Movimentado", "sub": "Total / Qtd × Unit."},
                ],
                subtitulo_extra=f"Período: {dt_ini.strftime('%d/%m/%Y')} a {dt_fim.strftime('%d/%m/%Y')}",
                chave_exp="exp_rel_mat_aba5",
            )
        else:
            st.info("Nenhuma movimentação encontrada no período selecionado.")


@st.fragment
def _render_custos_patrimonio(obra_id_atual: int | None, emp_id_atual: int | None) -> None:
    if user["perfil"] in ("master", "super_admin"):
        opcoes_fin = {"Visão Geral (Todas as Obras)": None}
        for o in obras:
            opcoes_fin[f"{o['codigo']} - {o['nome']}"] = o["id"]

        chaves_fin = list(opcoes_fin.keys())
        idx_padrao = 0
        if obra_id_atual is not None:
            for idx, k in enumerate(chaves_fin):
                if opcoes_fin[k] == obra_id_atual:
                    idx_padrao = idx
                    break

        visao_fin_label = st.selectbox("Escopo da Análise de Custos e Patrimônio", chaves_fin, index=idx_padrao)
        obra_fin_id = opcoes_fin[visao_fin_label]
    else:
        obra_fin_id = user["obra_id"]

    fin = resumo_financeiro_completo(obra_fin_id, empresa_id=emp_id_atual)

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

    fin_sub = render_subnav(
        "Seção Custos e Patrimônio",
        [
            "Consolidado por Obra",
            "Custos de Materiais",
            "Custos de EPIs",
            "Patrimônio Equipamentos",
        ],
        key="nav_sub_custos_patrimonio",
    )

    if fin_sub == "Consolidado por Obra":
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
            _exibir_relatorio_padrao(
                titulo="Consolidado de Custos e Patrimônio por Obra",
                df=df_cons,
                nome_arquivo_csv="consolidado_custos_patrimonio_obras.csv",
                resumo_cards=[
                    {"valor": str(len(df_cons)), "label": "Obras", "sub": "Escopo"},
                    {"valor": formatar_brl(fin["total_atual"]), "label": "Total Atual", "sub": "Em Mãos"},
                    {"valor": formatar_brl(fin["total_entradas_geral"]), "label": "Total Entradas", "sub": "Acumulado"},
                ],
                totais_rodape=[
                    "TOTAL GERAL",
                    formatar_brl(fin["materiais_atual"]),
                    formatar_brl(fin["epis_atual"]),
                    formatar_brl(fin["equipamentos_atual"]),
                    formatar_brl(fin["total_atual"]),
                    formatar_brl(fin["materiais_entradas"]),
                    formatar_brl(fin["epis_entradas"]),
                    formatar_brl(fin["equipamentos_entradas"]),
                    formatar_brl(fin["total_entradas_geral"]),
                ],
                obra_alvo_id=obra_fin_id,
                chave_exp="exp_fin_cons",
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
            st.info("Nenhum dado disponível.")

    elif fin_sub == "Custos de Materiais":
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
            _exibir_relatorio_padrao(
                titulo="Custos de Materiais em Estoque",
                df=df_fin_mat,
                nome_arquivo_csv="custos_materiais.csv",
                resumo_cards=[
                    {"valor": str(len(df_fin_mat)), "label": "Itens", "sub": "Materiais"},
                    {"valor": formatar_brl(fin["materiais_atual"]), "label": "Valor Total", "sub": "Estoque Atual"},
                ],
                obra_alvo_id=obra_fin_id,
                chave_exp="exp_fin_mat",
            )
        else:
            st.info("Nenhum material cadastrado.")

    elif fin_sub == "Custos de EPIs":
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
            _exibir_relatorio_padrao(
                titulo="Custos de EPIs em Estoque",
                df=df_fin_epi,
                nome_arquivo_csv="custos_epis.csv",
                resumo_cards=[
                    {"valor": str(len(df_fin_epi)), "label": "Tipos de EPI", "sub": "Estoque"},
                    {"valor": formatar_brl(fin["epis_atual"]), "label": "Valor Total", "sub": "Estoque Atual"},
                ],
                obra_alvo_id=obra_fin_id,
                chave_exp="exp_fin_epi",
            )
        else:
            st.info("Nenhum EPI cadastrado.")

    elif fin_sub == "Patrimônio Equipamentos":
        ranking_eqp = fin["equipamentos_ranking"]
        if ranking_eqp:
            df_fin_eqp = pd.DataFrame(ranking_eqp)[
                ["obra_nome", "codigo", "nome", "propriedade", "categoria", "quantidade_total", "quantidade_disponivel", "valor_unitario", "valor_total", "peso_percentual"]
            ]
            df_fin_eqp.columns = [
                "Obra", "Código", "Equipamento", "Condição", "Categoria", "Qtd. Total", "Disponível",
                "Valor Unit. (R$)", "Valor Total (R$)", "Peso no Patrimônio (%)",
            ]
            df_fin_eqp["Peso no Patrimônio (%)"] = df_fin_eqp["Peso no Patrimônio (%)"].round(2)
            _exibir_relatorio_padrao(
                titulo="Patrimônio de Equipamentos e Ferramentas",
                df=df_fin_eqp,
                nome_arquivo_csv="patrimonio_equipamentos.csv",
                resumo_cards=[
                    {"valor": str(len(df_fin_eqp)), "label": "Itens", "sub": "Patrimônio"},
                    {"valor": formatar_brl(fin["equipamentos_atual"]), "label": "Valor Patrimonial", "sub": "Total"},
                ],
                obra_alvo_id=obra_fin_id,
                chave_exp="exp_fin_eqp",
            )
        else:
            st.info("Nenhum equipamento cadastrado.")


@st.fragment
def _render_controle_epis(obra_id_atual: int | None, emp_id_atual: int | None) -> None:
    emp_rest, obr_rest = _escopo_seguranca()
    epis = listar_epis(obra_id_atual, empresa_id=emp_id_atual)
    total_unid_epi = sum(int(e["quantidade_atual"]) for e in epis)
    valor_total_epi = sum(float(e["valor_total"] or 0) for e in epis)
    criticos_epi = sum(1 for e in epis if int(e["quantidade_atual"]) <= int(e["estoque_minimo"]))

    render_kpi_cards([
        ("Valor em Estoque de EPIs", formatar_moeda(valor_total_epi)),
        ("Tipos de EPI Cadastrados", str(len(epis))),
        ("Unidades Disponíveis", str(total_unid_epi)),
        ("EPIs Abaixo do Mínimo", str(criticos_epi)),
    ])

    epi_sub = render_subnav(
        "Seção Controle de EPIs",
        [
            "Estoque de EPIs",
            "Cadastrar / Entrada",
            "Editar / Excluir EPI",
            "Entregar EPI / Função",
            "Relatório Entrada e Saída",
        ],
        key="nav_sub_epis",
    )

    if epi_sub == "Estoque de EPIs":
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

    elif epi_sub == "Cadastrar / Entrada":
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Cadastrar Novo EPI")
            obra_id_e = selecionar_obra_acao("epi_cad_obra")
            with st.form("form_cad_epi"):
                cod = st.text_input("Código", placeholder="EPI-01")
                nome = st.text_input("Nome / Descrição do EPI")
                ca = st.text_input("Número do CA")
                c1_e, c2_e = st.columns(2)
                val_d = c1_e.number_input("Validade (dias)", min_value=1, value=90)
                val_u_epi = c2_e.number_input("Valor Unit. (R$)", min_value=0.0, step=0.50, format="%.2f")
                c3_e, c4_e = st.columns(2)
                qtd_i = c3_e.number_input("Qtd. Inicial", min_value=0, value=10)
                est_m = c4_e.number_input("Estoque Mínimo", min_value=0, value=5)
                if st.form_submit_button("Cadastrar EPI", type="primary"):
                    try:
                        cadastrar_epi(
                            obra_id_e,
                            cod,
                            nome,
                            ca,
                            val_d,
                            qtd_i,
                            est_m,
                            val_u_epi,
                            user["nome"],
                            empresa_id_restrita=emp_rest,
                            obra_id_restrito=obr_rest,
                        )
                        st.success("EPI cadastrado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col2:
            st.subheader("Entrada de Estoque de EPI")
            obra_id_ee = selecionar_obra_acao("epi_ent_obra")
            epis_ee = listar_epis(obra_id_ee, empresa_id=emp_id_atual) if obra_id_ee else []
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
                            entrada_estoque_epi(
                                obra_id_ee,
                                epi_sel["id"],
                                qtd_add,
                                user["nome"],
                                obs_e,
                                val_u_ent,
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Entrada de EPI registrada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.info("Cadastre EPIs nesta obra primeiro.")

    elif epi_sub == "Editar / Excluir EPI":
        col_ep_ed, col_ep_exc = st.columns(2)
        with col_ep_ed:
            st.subheader("Editar EPI")
            if epis:
                op_ep_ed = {
                    f"{e['obra_nome']} | {e['codigo']} - {e['nome']} (CA: {e.get('ca') or '-'})": e
                    for e in epis
                }
                ep_ed_label = st.selectbox("Selecione o EPI para editar", list(op_ep_ed.keys()), key="epi_sel_edit")
                ep_ed = op_ep_ed[ep_ed_label]
                with st.form(f"form_edit_epi_{ep_ed['id']}"):
                    ed_cod_epi = st.text_input("Código *", value=ep_ed["codigo"])
                    ed_nome_epi = st.text_input("Nome / Descrição do EPI *", value=ep_ed["nome"])
                    ed_ca_epi = st.text_input("Número do CA", value=ep_ed.get("ca") or "")
                    c_ee1, c_ee2 = st.columns(2)
                    ed_val_dias = c_ee1.number_input(
                        "Validade (dias)",
                        min_value=1,
                        value=max(1, int(ep_ed.get("validade_dias") or 90)),
                        step=1,
                    )
                    ed_val_unit_epi = c_ee2.number_input(
                        "Valor Unit. (R$)",
                        min_value=0.0,
                        value=float(ep_ed.get("valor_unitario") or 0.0),
                        step=0.50,
                        format="%.2f",
                    )
                    ed_est_min_epi = st.number_input(
                        "Estoque Mínimo",
                        min_value=0,
                        value=max(0, int(ep_ed.get("estoque_minimo") or 0)),
                        step=1,
                    )
                    if st.form_submit_button("Salvar Alterações do EPI", type="primary"):
                        try:
                            editar_epi(
                                epi_id=ep_ed["id"],
                                codigo=ed_cod_epi,
                                nome=ed_nome_epi,
                                ca=ed_ca_epi,
                                validade_dias=int(ed_val_dias),
                                estoque_minimo=int(ed_est_min_epi),
                                valor_unitario=ed_val_unit_epi,
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("EPI atualizado com sucesso!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.info("Nenhum EPI cadastrado para editar.")

        with col_ep_exc:
            st.subheader("Excluir EPI")
            if epis:
                op_ep_del = {
                    f"{e['obra_nome']} | {e['codigo']} - {e['nome']} (Saldo: {e['quantidade_atual']})": e["id"]
                    for e in epis
                }
                ep_del_label = st.selectbox("Selecione o EPI para excluir", list(op_ep_del.keys()), key="epi_sel_del")
                conf_ep_del = st.checkbox("Confirmo que desejo excluir este EPI e seu histórico.")
                if st.button("Excluir EPI", type="secondary", disabled=not conf_ep_del):
                    try:
                        excluir_epi(
                            op_ep_del[ep_del_label],
                            empresa_id_restrita=emp_rest,
                            obra_id_restrito=obr_rest,
                        )
                        st.success("EPI excluído com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
            else:
                st.info("Nenhum EPI disponível para exclusão.")

    elif epi_sub == "Entregar EPI / Função":
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Entregar EPI ao Colaborador")
            obra_id_de = selecionar_obra_acao("epi_del_obra")
            colabs = listar_colaboradores(obra_id_de, empresa_id=emp_id_atual) if obra_id_de else []
            epis_d = listar_epis(obra_id_de, empresa_id=emp_id_atual) if obra_id_de else []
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
                            entregar_epi(
                                obra_id_de,
                                op_c[c_sel],
                                op_e[e_sel],
                                qtd,
                                dt_ent.isoformat(),
                                obs,
                                user["nome"],
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Entrega registrada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.info("Cadastre colaboradores e EPIs nesta obra primeiro.")

        with col2:
            st.subheader("Vincular EPI Obrigatório por Função")
            obra_id_vf = selecionar_obra_acao("epi_vf_obra")
            epis_vf = listar_epis(obra_id_vf, empresa_id=emp_id_atual) if obra_id_vf else []
            if epis_vf:
                op_vf = {f"{e['codigo']} - {e['nome']}": e["id"] for e in epis_vf}
                with st.form("form_vf"):
                    funcao = st.text_input("Função", placeholder="Ex: Soldador")
                    e_vf = st.selectbox("EPI Obrigatório", list(op_vf.keys()))
                    if st.form_submit_button("Vincular"):
                        try:
                            vincular_epi_funcao(
                                obra_id_vf,
                                funcao,
                                op_vf[e_vf],
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Vínculo salvo!")
                        except Exception as e:
                            st.error(f"Erro: {e}")

    elif epi_sub == "Relatório Entrada e Saída":
        st.subheader("Relatório de Entradas e Saídas de EPI")
        ef1, ef2, ef3 = st.columns(3)
        edt_ini = ef1.date_input("Data Inicial", value=date.today() - timedelta(days=30), key="epi_dt_ini")
        edt_fim = ef2.date_input("Data Final", value=date.today(), key="epi_dt_fim")
        etipo = ef3.selectbox("Tipo", ["TODOS", "ENTRADA", "SAIDA"], key="epi_tipo_f")

        movs_epi = listar_movimentacoes_epi(obra_id_atual, edt_ini.isoformat(), edt_fim.isoformat(), etipo, empresa_id=emp_id_atual)
        if movs_epi:
            df_epi = pd.DataFrame(movs_epi)
            qtd_epi_soma, val_epi_soma = _resumo_movimentacoes_seguro(df_epi)
            _exibir_relatorio_padrao(
                titulo="Relatório de Entradas e Saídas de EPIs",
                df=df_epi,
                nome_arquivo_csv="relatorio_epis.csv",
                resumo_cards=[
                    {"valor": str(len(df_epi)), "label": "Registros", "sub": etipo},
                    {"valor": str(int(qtd_epi_soma)), "label": "Unidades", "sub": "Período"},
                    {"valor": formatar_brl(val_epi_soma), "label": "Valor Total", "sub": "Total / Qtd × Unit."},
                ],
                subtitulo_extra=f"Período: {edt_ini.strftime('%d/%m/%Y')} a {edt_fim.strftime('%d/%m/%Y')}",
                chave_exp="exp_rel_epi_aba4",
            )
        else:
            st.info("Nenhuma movimentação de EPI encontrada no período.")


@st.fragment
def _render_equipamentos_ferramentas(obra_id_atual: int | None, emp_id_atual: int | None) -> None:
    emp_rest, obr_rest = _escopo_seguranca()
    eqps = listar_equipamentos(obra_id_atual, empresa_id=emp_id_atual)
    total_eq = sum(int(e["quantidade_total"]) for e in eqps)
    disp_eq = sum(int(e["quantidade_disponivel"]) for e in eqps)
    uso_eq = sum(int(e["quantidade_em_uso"]) for e in eqps)
    queb_eq = sum(int(e.get("quantidade_quebrada_safe", 0)) for e in eqps)
    alugados_itens = sum(1 for e in eqps if int(e.get("eh_alugado") or 0) == 1)
    valor_patrimonio_eq = sum(float(e["valor_total"] or 0) for e in eqps)

    render_kpi_cards([
        ("Valor Patrimonial Total", formatar_moeda(valor_patrimonio_eq), f"{alugados_itens} item(ns) alugado(s)"),
        ("Patrimônio Total (Unid.)", str(total_eq)),
        ("Disponíveis", str(disp_eq)),
        ("Em Uso / Quebrados", f"{uso_eq} uso • {queb_eq} quebr."),
    ])

    eq_sub = render_subnav(
        "Seção Equipamentos e Ferramentas",
        [
            "Inventário",
            "Cadastrar / Editar",
            "Entrega e Devolução",
            "Quebrados / Retorno",
            "Histórico",
        ],
        key="nav_sub_equipamentos",
    )

    if eq_sub == "Inventário":
        if eqps:
            filtro_prop = st.radio(
                "Filtrar por Condição:",
                ["Todos", "Apenas Próprios", "Apenas Alugados"],
                horizontal=True,
                key="filtro_prop_inv",
            )
            eqps_filtrados = eqps
            if filtro_prop == "Apenas Próprios":
                eqps_filtrados = [e for e in eqps if int(e.get("eh_alugado") or 0) == 0]
            elif filtro_prop == "Apenas Alugados":
                eqps_filtrados = [e for e in eqps if int(e.get("eh_alugado") or 0) == 1]

            if eqps_filtrados:
                df_eq = pd.DataFrame(eqps_filtrados)
                df_eq["condicao_badge"] = df_eq["eh_alugado"].apply(
                    lambda x: "🟠 ALUGADO" if int(x or 0) == 1 else "🔵 PRÓPRIO"
                )
                df_eq["locadora_fmt"] = df_eq.apply(
                    lambda r: (r["locadora"] or "-") if int(r.get("eh_alugado") or 0) == 1 else "-",
                    axis=1,
                )
                df_eq["prev_dev_fmt"] = df_eq.apply(
                    lambda r: (r["previsao_devolucao"] or "-") if int(r.get("eh_alugado") or 0) == 1 else "-",
                    axis=1,
                )
                df_view = df_eq[
                    [
                        "obra_nome",
                        "codigo",
                        "nome",
                        "condicao_badge",
                        "locadora_fmt",
                        "prev_dev_fmt",
                        "categoria",
                        "quantidade_total",
                        "quantidade_disponivel",
                        "quantidade_em_uso",
                        "quantidade_quebrada_safe",
                        "valor_unitario",
                        "valor_total",
                    ]
                ]
                df_view.columns = [
                    "Obra",
                    "Código",
                    "Equipamento",
                    "Condição",
                    "Locadora",
                    "Prev. Devolução",
                    "Categoria",
                    "Total",
                    "Disponível",
                    "Em Uso",
                    "Quebrados",
                    "Valor Unit. (R$)",
                    "Valor Total (R$)",
                ]
                st.dataframe(df_view, use_container_width=True, hide_index=True)
            else:
                st.info("Nenhum equipamento encontrado para este filtro.")
        else:
            st.info("Nenhum equipamento cadastrado.")

    elif eq_sub == "Cadastrar / Editar":
        col_eq1, col_eq2 = st.columns(2)
        with col_eq1:
            st.subheader("Novo Equipamento / Ferramenta")
            st.caption("Apenas Código e Nome/Descrição são obrigatórios. Quantidade Total e Valor Unitário podem ficar em 0.")
            obra_id_eq = selecionar_obra_acao("eq_cad_obra")
            tipo_prop_cad = st.radio(
                "Tipo de Equipamento",
                ["🔵 Próprio", "🟠 Alugado"],
                horizontal=True,
                key="eq_cad_tipo_prop",
            )
            eh_alugado_cad = tipo_prop_cad == "🟠 Alugado"

            with st.form("form_cad_eq"):
                cod = st.text_input("Código / Patrimônio *", placeholder="EQP-001")
                nome = st.text_input("Nome / Descrição do Equipamento *")
                cat = st.text_input("Categoria (opcional)", placeholder="Elétrica, Manual, Medição...")
                c_q1, c_q2 = st.columns(2)
                qtd = c_q1.number_input("Quantidade Total (opcional)", min_value=0, value=0, step=1)
                val_u_eq = c_q2.number_input("Valor Unitário (R$) (opcional)", min_value=0.0, value=0.0, step=1.0, format="%.2f")

                locadora_cad = ""
                prev_dev_cad = ""
                val_loc_cad = 0.0
                if eh_alugado_cad:
                    st.markdown("**Dados da Locação (Opcional)**")
                    locadora_cad = st.text_input("Fornecedor / Locadora", placeholder="Ex: Casa do Construtor")
                    c_l1, c_l2 = st.columns(2)
                    prev_dev_dt = c_l1.date_input("Previsão de Devolução", value=date.today() + timedelta(days=30), key="eq_cad_prev")
                    prev_dev_cad = prev_dev_dt.isoformat()
                    val_loc_cad = c_l2.number_input("Valor Locação (R$)", min_value=0.0, value=0.0, step=10.0, format="%.2f")

                if st.form_submit_button("Cadastrar", type="primary"):
                    try:
                        cadastrar_equipamento(
                            obra_id=obra_id_eq,
                            codigo=cod,
                            nome=nome,
                            categoria=cat,
                            quantidade_total=qtd,
                            valor_unitario=val_u_eq,
                            eh_alugado=eh_alugado_cad,
                            locadora=locadora_cad,
                            previsao_devolucao=prev_dev_cad,
                            valor_locacao=val_loc_cad,
                            empresa_id_restrita=emp_rest,
                            obra_id_restrito=obr_rest,
                        )
                        st.success("Equipamento cadastrado com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col_eq2:
            st.subheader("Editar Equipamento / Ferramenta")
            if eqps:
                op_val_eq = {
                    f"{e['obra_nome']} | {e['codigo']} - {e['nome']} [{e['propriedade']}]": e
                    for e in eqps
                }
                eq_v_label = st.selectbox("Selecione o equipamento", list(op_val_eq.keys()), key="eq_edit_sel")
                eq_v_sel = op_val_eq[eq_v_label]

                idx_prop_edit = 1 if int(eq_v_sel.get("eh_alugado") or 0) == 1 else 0
                tipo_prop_edit = st.radio(
                    "Condição do Equipamento",
                    ["🔵 Próprio", "🟠 Alugado"],
                    index=idx_prop_edit,
                    horizontal=True,
                    key=f"eq_edit_prop_{eq_v_sel['id']}",
                )
                eh_alugado_edit = tipo_prop_edit == "🟠 Alugado"

                with st.form(f"form_att_val_eq_{eq_v_sel['id']}"):
                    ed_cod_eq = st.text_input("Código / Patrimônio *", value=eq_v_sel["codigo"])
                    ed_nome_eq = st.text_input("Nome / Descrição do Equipamento *", value=eq_v_sel["nome"])
                    ed_cat_eq = st.text_input("Categoria", value=eq_v_sel.get("categoria") or "")
                    c_ed_q1, c_ed_q2 = st.columns(2)
                    ed_qtd_eq = c_ed_q1.number_input(
                        "Quantidade Total",
                        min_value=0,
                        value=int(eq_v_sel.get("quantidade_total") or 0),
                        step=1,
                    )
                    novo_v_eq = c_ed_q2.number_input(
                        "Valor Unitário (R$)",
                        min_value=0.0,
                        value=float(eq_v_sel["valor_unitario"] or 0.0),
                        step=1.0,
                        format="%.2f",
                    )
                    loc_edit = ""
                    prev_edit = ""
                    vloc_edit = 0.0
                    if eh_alugado_edit:
                        loc_edit = st.text_input("Fornecedor / Locadora", value=eq_v_sel.get("locadora") or "")
                        c_ed1, c_ed2 = st.columns(2)
                        prev_edit = c_ed1.text_input("Previsão Devolução (AAAA-MM-DD)", value=eq_v_sel.get("previsao_devolucao") or "")
                        vloc_edit = c_ed2.number_input(
                            "Valor Locação (R$)",
                            min_value=0.0,
                            value=float(eq_v_sel.get("valor_locacao") or 0.0),
                            step=10.0,
                            format="%.2f",
                        )

                    if st.form_submit_button("Salvar Alterações", type="primary"):
                        try:
                            atualizar_dados_equipamento(
                                equipamento_id=eq_v_sel["id"],
                                novo_valor=novo_v_eq,
                                eh_alugado=eh_alugado_edit,
                                locadora=loc_edit,
                                previsao_devolucao=prev_edit,
                                valor_locacao=vloc_edit,
                                nome=ed_nome_eq,
                                codigo=ed_cod_eq,
                                categoria=ed_cat_eq,
                                quantidade_total=int(ed_qtd_eq),
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Equipamento atualizado com sucesso!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")

                st.divider()
                st.subheader("Excluir Equipamento")
                conf_eq_del = st.checkbox("Confirmo que desejo excluir este equipamento e seu histórico.", key=f"conf_del_eq_{eq_v_sel['id']}")
                if st.button("Excluir Equipamento Selecionado", type="secondary", disabled=not conf_eq_del):
                    try:
                        excluir_equipamento(
                            eq_v_sel["id"],
                            empresa_id_restrita=emp_rest,
                            obra_id_restrito=obr_rest,
                        )
                        st.success("Equipamento excluído com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
            else:
                st.info("Cadastre equipamentos para editar.")

    elif eq_sub == "Entrega e Devolução":
        col_ent, col_dev = st.columns(2)
        with col_ent:
            st.subheader("Entregar (Empréstimo)")
            obra_id_em = selecionar_obra_acao("eq_ent_obra")
            eqs_disp = [e for e in listar_equipamentos(obra_id_em, empresa_id=emp_id_atual) if e["quantidade_disponivel"] > 0] if obra_id_em else []
            colabs_eq = listar_colaboradores(obra_id_em, empresa_id=emp_id_atual) if obra_id_em else []
            if eqs_disp and colabs_eq:
                op_eq = {
                    f"{e['codigo']} - {e['nome']} [{e['propriedade']}] (Disp: {e['quantidade_disponivel']})": e["id"]
                    for e in eqs_disp
                }
                op_cl = {f"{c['matricula']} - {c['nome']}": c["id"] for c in colabs_eq}
                with st.form("form_ent_eq"):
                    eq_s = st.selectbox("Equipamento", list(op_eq.keys()))
                    cl_s = st.selectbox("Colaborador", list(op_cl.keys()))
                    qtd_e = st.number_input("Quantidade", min_value=1, value=1)
                    obs_e = st.text_input("Observação / Estado na entrega")
                    if st.form_submit_button("Registrar Entrega", type="primary"):
                        try:
                            entregar_equipamento(
                                obra_id_em,
                                op_eq[eq_s],
                                op_cl[cl_s],
                                qtd_e,
                                user["nome"],
                                obs_e,
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Entrega registrada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.info("Necessário ter equipamentos disponíveis e colaboradores cadastrados.")

        with col_dev:
            st.subheader("Registrar Devolução")
            em_uso = listar_movimentacoes_equipamentos(obra_id_atual, status="EM USO", empresa_id=emp_id_atual)
            if em_uso:
                op_dev = {
                    f"#{m['id']} | {m['equipamento_nome']} [{m['propriedade']}] (x{m['quantidade']}) — {m['colaborador_nome']} ({str(m['data_entrega'])[:10]})": m["id"]
                    for m in em_uso
                }
                with st.form("form_dev_eq"):
                    dev_s = st.selectbox("Selecione o empréstimo em aberto", list(op_dev.keys()))
                    obs_d = st.text_input("Estado na devolução (Ex: OK, avariado...)")
                    if st.form_submit_button("Confirmar Devolução", type="primary"):
                        try:
                            devolver_equipamento(
                                op_dev[dev_s],
                                user["nome"],
                                obs_d,
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Devolução registrada!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.success("Nenhum equipamento pendente de devolução.")

    elif eq_sub == "Quebrados / Retorno":
        col_q1, col_q2 = st.columns(2)
        with col_q1:
            st.subheader("Marcar Equipamento como Quebrado")
            obra_id_q = selecionar_obra_acao("eq_queb_obra")
            eqs_disp_q = [e for e in listar_equipamentos(obra_id_q, empresa_id=emp_id_atual) if int(e["quantidade_disponivel"]) > 0] if obra_id_q else []
            if eqs_disp_q:
                op_eq_q = {
                    f"{e['codigo']} - {e['nome']} [{e['propriedade']}] (Disp: {e['quantidade_disponivel']})": e
                    for e in eqs_disp_q
                }
                eq_q_label = st.selectbox("Equipamento", list(op_eq_q.keys()), key="sel_eq_quebrar")
                eq_q_obj = op_eq_q[eq_q_label]
                with st.form("form_marcar_quebrado"):
                    qtd_q = st.number_input(
                        "Quantidade Quebrada",
                        min_value=1,
                        max_value=int(eq_q_obj["quantidade_disponivel"]),
                        value=1,
                        step=1,
                    )
                    motivo_q = st.text_input("Defeito / Observação", placeholder="Ex: Cabo rompido, motor queimado...")
                    if st.form_submit_button("Confirmar Quebrado", type="primary"):
                        try:
                            registrar_equipamento_quebrado(
                                obra_id=obra_id_q,
                                equipamento_id=eq_q_obj["id"],
                                quantidade=int(qtd_q),
                                motivo=motivo_q,
                                registrado_por=user["nome"],
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Equipamento marcado como quebrado e descontado do disponível!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.info("Nenhum equipamento disponível nesta obra para marcar como quebrado.")

        with col_q2:
            st.subheader("Tirar da Condição de Quebrado (Retorno)")
            quebrados_em_aberto = listar_equipamentos_quebrados(obra_id_atual, status="QUEBRADO", empresa_id=emp_id_atual)
            if quebrados_em_aberto:
                op_ret = {
                    f"#{q['id']} | {q['equipamento_codigo']} - {q['equipamento_nome']} [{q['propriedade']}] (x{q['quantidade']}) — {str(q['data_ocorrencia'])[:16]}": q["id"]
                    for q in quebrados_em_aberto
                }
                with st.form("form_retornar_quebrado"):
                    ret_sel = st.selectbox("Selecione o equipamento quebrado", list(op_ret.keys()))
                    obs_ret = st.text_input("Observação do retorno", placeholder="Ex: Consertado na assistência / liberado para uso")
                    if st.form_submit_button("Confirmar Retorno ao Estoque", type="primary"):
                        try:
                            retornar_equipamento_quebrado(
                                quebra_id=op_ret[ret_sel],
                                resolvido_por=user["nome"],
                                observacao_resolucao=obs_ret,
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Equipamento retirado da condição de quebrado e devolvido ao disponível!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")
            else:
                st.success("Nenhum equipamento quebrado aguardando retorno.")

        st.divider()
        st.subheader("Registro de Equipamentos Quebrados / Retornados")
        st_q_filtro = st.selectbox("Filtrar por Situação", ["TODOS", "QUEBRADO", "RETORNADO"], key="filtro_queb_lista")
        lista_queb = listar_equipamentos_quebrados(obra_id_atual, status=st_q_filtro, empresa_id=emp_id_atual)
        if lista_queb:
            df_q = pd.DataFrame(lista_queb)[
                [
                    "id",
                    "obra_nome",
                    "equipamento_codigo",
                    "equipamento_nome",
                    "propriedade",
                    "quantidade",
                    "status",
                    "motivo",
                    "registrado_por",
                    "data_ocorrencia",
                    "resolvido_por",
                    "data_resolucao",
                    "observacao_resolucao",
                ]
            ]
            df_q.columns = [
                "ID",
                "Obra",
                "Código",
                "Equipamento",
                "Condição",
                "Qtd.",
                "Status",
                "Motivo / Defeito",
                "Registrado Por",
                "Data Quebra",
                "Retorno Por",
                "Data Retorno",
                "Obs. Retorno",
            ]
            st.dataframe(df_q, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum registro encontrado.")

    elif eq_sub == "Histórico":
        st.subheader("Histórico de Entregas e Devoluções")
        hf1, hf2, hf3 = st.columns(3)
        hdt_ini = hf1.date_input("Data Inicial", value=date.today() - timedelta(days=30), key="eq_dt_ini")
        hdt_fim = hf2.date_input("Data Final", value=date.today(), key="eq_dt_fim")
        st_f = hf3.selectbox("Status", ["TODOS", "EM USO", "DEVOLVIDO"], key="eq_status_f")

        hist_eq = listar_movimentacoes_equipamentos(obra_id_atual, status=st_f, empresa_id=emp_id_atual)
        if hist_eq:
            df_heq_base = pd.DataFrame(hist_eq)
            df_heq = _filtrar_df_por_data(df_heq_base, hdt_ini, hdt_fim)
            if not df_heq.empty:
                qtd_heq_soma, _ = _resumo_movimentacoes_seguro(df_heq)
                _exibir_relatorio_padrao(
                    titulo="Histórico de Equipamentos e Ferramentas",
                    df=df_heq,
                    nome_arquivo_csv="historico_equipamentos.csv",
                    resumo_cards=[
                        {"valor": str(len(df_heq)), "label": "Movimentações", "sub": st_f},
                        {"valor": str(int(qtd_heq_soma)), "label": "Unidades", "sub": "Período"},
                    ],
                    subtitulo_extra=f"Status: {st_f} • Período: {hdt_ini.strftime('%d/%m/%Y')} a {hdt_fim.strftime('%d/%m/%Y')}",
                    chave_exp="exp_rel_eq_q4",
                )
            else:
                st.info("Nenhuma movimentação encontrada para o status e período selecionados.")
        else:
            st.info("Nenhuma movimentação registrada.")


@st.fragment
def _render_colaboradores(obra_id_atual: int | None, emp_id_atual: int | None) -> None:
    emp_rest, obr_rest = _escopo_seguranca()
    colabs = listar_colaboradores(obra_id_atual, empresa_id=emp_id_atual)
    funcoes_distintas = len({c["funcao"].strip().upper() for c in colabs})

    render_kpi_cards([
        ("Colaboradores Ativos", str(len(colabs))),
        ("Funções Cadastradas", str(funcoes_distintas)),
    ])

    col_sub = render_subnav(
        "Seção Colaboradores",
        [
            "Lista e Cadastro",
            "Editar / Excluir Colaborador",
        ],
        key="nav_sub_colaboradores",
    )

    if col_sub == "Lista e Cadastro":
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
                        cadastrar_colaborador(
                            obra_id_c,
                            mat,
                            nome,
                            funcao,
                            empresa_id_restrita=emp_rest,
                            obra_id_restrito=obr_rest,
                        )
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

    elif col_sub == "Editar / Excluir Colaborador":
        if not colabs:
            st.info("Nenhum colaborador ativo cadastrado para editar ou excluir.")
        else:
            col_ed, col_ex = st.columns(2)
            with col_ed:
                st.subheader("Editar Colaborador")
                op_col_ed = {
                    f"{c['obra_nome']} | {c['matricula']} - {c['nome']} ({c['funcao']})": c
                    for c in colabs
                }
                esc_col_ed = st.selectbox("Selecione o colaborador", list(op_col_ed.keys()), key="col_sel_edit")
                c_ed = op_col_ed[esc_col_ed]
                with st.form(f"form_edit_colab_{c_ed['id']}"):
                    ed_mat = st.text_input("Matrícula *", value=c_ed["matricula"])
                    ed_nome = st.text_input("Nome Completo *", value=c_ed["nome"])
                    ed_funcao = st.text_input("Função *", value=c_ed["funcao"])
                    if st.form_submit_button("Salvar Alterações", type="primary"):
                        try:
                            editar_colaborador(
                                colaborador_id=c_ed["id"],
                                matricula=ed_mat,
                                nome=ed_nome,
                                funcao=ed_funcao,
                                empresa_id_restrita=emp_rest,
                                obra_id_restrito=obr_rest,
                            )
                            st.success("Colaborador atualizado com sucesso!")
                            st.rerun()
                        except Exception as e:
                            st.error(f"Erro: {e}")

            with col_ex:
                st.subheader("Excluir Colaborador")
                op_col_del = {
                    f"{c['obra_nome']} | {c['matricula']} - {c['nome']} ({c['funcao']})": c
                    for c in colabs
                }
                esc_col_del = st.selectbox("Selecione o colaborador para excluir", list(op_col_del.keys()), key="col_sel_del")
                c_del = op_col_del[esc_col_del]
                st.caption("Se o colaborador já tiver histórico de EPIs ou equipamentos devolvidos, ele será inativado para preservar os relatórios.")
                conf_col_del = st.checkbox("Confirmo que desejo excluir/inativar este colaborador.", key=f"conf_del_col_{c_del['id']}")
                if st.button("Excluir Colaborador", type="secondary", disabled=not conf_col_del):
                    try:
                        excluir_colaborador(
                            colaborador_id=c_del["id"],
                            empresa_id_restrita=emp_rest,
                            obra_id_restrito=obr_rest,
                        )
                        st.success("Colaborador removido da lista de ativos!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")


st.markdown(
    f"""
    <div class="vipetro-header">
        <h1>{pagina}</h1>
        <p>Escopo: {subtitulo_unidade} • Operador: {user['nome']}</p>
    </div>
    """,
    unsafe_allow_html=True,
)


# ===================== 0. PAINEL SAAS (SUPER ADMIN) =====================
if pagina == "Painel SaaS (Empresas)" and user["perfil"] == "super_admin":
    empresas = listar_empresas()
    todas_obras = listar_obras()
    todos_users = listar_usuarios()

    render_kpi_cards([
        ("Empresas Cadastradas", str(len(empresas)), "Clientes ativos e inativos", True),
        ("Obras Ativas na Plataforma", str(len(todas_obras)), "Total em todas as empresas", False),
        ("Usuários Totais", str(len(todos_users)), "Masters, Obras e Devs", False),
    ])

    dev_sub = render_subnav(
        "Seção Painel SaaS",
        [
            "Empresas Clientes",
            "Nova Empresa + Master",
            "Status / Bloqueio de Acesso",
        ],
        key="nav_sub_painel_saas",
    )

    if dev_sub == "Empresas Clientes":
        if empresas:
            df_emp = pd.DataFrame(empresas)[["id", "nome", "cnpj", "plano", "ativa", "total_obras", "total_usuarios", "criado_em"]]
            df_emp["ativa"] = df_emp["ativa"].map({1: "ATIVA", 0: "BLOQUEADA"})
            df_emp.columns = ["ID", "Empresa", "CNPJ", "Plano", "Status", "Obras", "Usuários", "Criado em"]
            st.dataframe(df_emp, use_container_width=True, hide_index=True)

            st.divider()
            st.subheader("Obras Cadastradas por Empresa")
            if todas_obras:
                df_obras_saas = pd.DataFrame(todas_obras)
                mapa_cols_ob = {
                    "empresa_nome": "Empresa",
                    "codigo": "Código",
                    "nome": "Nome da Obra",
                    "cliente": "Cliente",
                    "cidade": "Cidade",
                    "criado_em": "Criado em",
                }
                cols_existentes = [c for c in mapa_cols_ob if c in df_obras_saas.columns]
                df_obras_view = df_obras_saas[cols_existentes].rename(columns=mapa_cols_ob)
                st.dataframe(df_obras_view, use_container_width=True, hide_index=True)
            else:
                st.info("Nenhuma obra cadastrada em nenhuma empresa ainda.")
        else:
            st.info("Nenhuma empresa cadastrada.")

    elif dev_sub == "Nova Empresa + Master":
        st.subheader("Cadastrar Nova Empresa Cliente")
        with st.form("form_nova_empresa_saas"):
            c1, c2, c3 = st.columns([2, 1, 1])
            nome_emp = c1.text_input("Nome da Empresa", placeholder="Ex: Construtora Alfa Ltda")
            cnpj_emp = c2.text_input("CNPJ", placeholder="00.000.000/0001-00")
            plano_emp = c3.selectbox("Plano", ["STARTER", "PROFISSIONAL", "ENTERPRISE"])

            st.markdown("**Acesso Inicial do Gestor Master da Empresa**")
            u1, u2, u3 = st.columns(3)
            nome_m = u1.text_input("Nome do Gestor Master", placeholder="Ex: João Diretor")
            login_m = u2.text_input("Login Master", placeholder="Ex: alfa_master")
            senha_m = u3.text_input("Senha Inicial", type="password", value="123456")

            if st.form_submit_button("Criar Empresa e Login Master", type="primary"):
                try:
                    nova_emp_id = criar_empresa(nome_emp, cnpj_emp, plano_emp)
                    if nome_m.strip() and login_m.strip() and senha_m.strip():
                        criar_usuario(
                            nome_m,
                            login_m,
                            senha_m,
                            "master",
                            empresa_id=nova_emp_id,
                            responsavel=user["nome"],
                        )
                    st.success(f"Empresa '{nome_emp}' criada com sucesso!")
                    st.rerun()
                except Exception as e:
                    st.error(f"Erro: {e}")

    elif dev_sub == "Status / Bloqueio de Acesso":
        col_st1, col_st2 = st.columns(2)
        with col_st1:
            st.subheader("Ativar / Bloquear Empresa")
            if empresas:
                op_st = {f"{e['nome']} ({'ATIVA' if e['ativa'] else 'BLOQUEADA'})": e for e in empresas}
                sel_st = st.selectbox("Selecione a empresa", list(op_st.keys()))
                emp_obj = op_st[sel_st]
                novo_status = st.radio("Definir Status", ["ATIVA", "BLOQUEADA"], index=0 if emp_obj["ativa"] else 1, horizontal=True)
                if st.button("Salvar Status da Empresa", type="primary"):
                    alternar_status_empresa(emp_obj["id"], novo_status == "ATIVA")
                    st.success("Status atualizado!")
                    st.rerun()

        with col_st2:
            st.subheader("Excluir Empresa Permanentemente")
            if empresas:
                op_del_e = {f"{e['id']} - {e['nome']}": e["id"] for e in empresas}
                sel_del_e = st.selectbox("Empresa para excluir", list(op_del_e.keys()))
                conf_del_e = st.checkbox("Confirmo excluir esta empresa, suas obras, estoques e usuários.")
                if st.button("Excluir Empresa", disabled=not conf_del_e):
                    try:
                        excluir_empresa(op_del_e[sel_del_e])
                        st.success("Empresa removida!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")


# ===================== 1. DASHBOARD GERENCIAL =====================
elif pagina == "Dashboard Gerencial":
    _render_dashboard_gerencial(obra_filtro_id, empresa_ativa_id)


# ===================== 2. MATERIAIS E ESTOQUE =====================
elif pagina == "Materiais e Estoque":
    _render_materiais_estoque(obra_filtro_id, empresa_ativa_id)


# ===================== 3. CUSTOS E PATRIMÔNIO (GERAL E POR OBRA) =====================
elif pagina == "Custos e Patrimônio":
    _render_custos_patrimonio(obra_filtro_id, empresa_ativa_id)


# ===================== 4. CONTROLE DE EPIs =====================
elif pagina == "Controle de EPIs":
    _render_controle_epis(obra_filtro_id, empresa_ativa_id)


# ===================== 5. EQUIPAMENTOS E FERRAMENTAS =====================
elif pagina == "Equipamentos e Ferramentas":
    _render_equipamentos_ferramentas(obra_filtro_id, empresa_ativa_id)


# ===================== 6. COLABORADORES =====================
elif pagina == "Colaboradores":
    _render_colaboradores(obra_filtro_id, empresa_ativa_id)


# ===================== 7. OBRAS E ACESSOS (MASTER / SUPER ADMIN) =====================
elif pagina == "Obras e Acessos" and user["perfil"] in ("master", "super_admin"):
    emp_rest_oa = None if user["perfil"] == "super_admin" else user["empresa_id"]
    if user["perfil"] == "master":
        st.info(f"Gestão isolada da empresa: **{user.get('empresa_nome') or 'Sua Empresa'}**. Apenas obras e logins desta empresa são exibidos e gerenciados aqui.")

    oa_sub = render_subnav(
        "Seção Obras e Acessos",
        [
            "Gerenciar Obras",
            "Gerenciar Logins",
            "Histórico (Obras e Logins)",
        ],
        key="nav_sub_obras_acessos",
    )

    if oa_sub == "Gerenciar Obras":
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Nova Obra")
            if user["perfil"] == "super_admin":
                emps_disp = listar_empresas()
                if not emps_disp:
                    st.warning("Cadastre uma empresa primeiro no Painel SaaS.")
                    emp_destino_id = None
                else:
                    mapa_emp = {e["nome"]: e["id"] for e in emps_disp}
                    emp_esc = st.selectbox("Empresa Proprietária", list(mapa_emp.keys()), key="obra_emp_dev")
                    emp_destino_id = mapa_emp[emp_esc]
            else:
                emp_destino_id = user["empresa_id"]

            with st.form("form_nova_obra"):
                cod = st.text_input("Código da Obra", placeholder="OBRA-03")
                nome = st.text_input("Nome da Obra")
                cli = st.text_input("Cliente", value=user.get("empresa_nome") or "")
                cid = st.text_input("Cidade")
                if st.form_submit_button("Criar Obra", type="primary"):
                    try:
                        criar_obra(emp_destino_id, cod, nome, cli, cid, responsavel=user["nome"])
                        st.success("Obra criada com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col2:
            st.subheader("Excluir Obra")
            obras_atuais = listar_obras(empresa_ativa_id)
            if obras_atuais:
                op_ob = {f"{o['codigo']} - {o['nome']}": o["id"] for o in obras_atuais}
                ob_del = st.selectbox("Selecione a obra para excluir", list(op_ob.keys()))
                conf_ob = st.checkbox("Confirmo que desejo excluir esta obra e todos os dados vinculados.")
                if st.button("Excluir Obra", disabled=not conf_ob):
                    try:
                        excluir_obra(
                            op_ob[ob_del],
                            responsavel=user["nome"],
                            empresa_id_restrita=emp_rest_oa,
                        )
                        st.success("Obra excluída com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        st.divider()
        st.subheader("Obras Cadastradas")
        obras_df = listar_obras(empresa_ativa_id)
        if obras_df:
            st.dataframe(pd.DataFrame(obras_df), use_container_width=True, hide_index=True)

    elif oa_sub == "Gerenciar Logins":
        col1, col2 = st.columns(2)
        with col1:
            st.subheader("Criar Novo Login")
            if user["perfil"] == "super_admin":
                emps_u = listar_empresas()
                mapa_eu = {e["nome"]: e["id"] for e in emps_u}
                emp_u_esc = st.selectbox("Empresa do Usuário", list(mapa_eu.keys()), key="usr_emp_dev") if mapa_eu else None
                emp_u_id = mapa_eu[emp_u_esc] if emp_u_esc else None
            else:
                emp_u_id = user["empresa_id"]

            obras_u = listar_obras(emp_u_id) if emp_u_id else []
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
                            empresa_id=emp_u_id,
                            responsavel=user["nome"],
                        )
                        st.success("Usuário criado!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")

        with col2:
            st.subheader("Excluir Login")
            todos_usuarios = listar_usuarios(empresa_ativa_id)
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
                        excluir_usuario(
                            op_u_del[u_del_label],
                            user["id"],
                            responsavel=user["nome"],
                            empresa_id_restrita=emp_rest_oa,
                        )
                        st.success("Login excluído com sucesso!")
                        st.rerun()
                    except Exception as e:
                        st.error(f"Erro: {e}")
            else:
                st.info("Não há outros logins disponíveis para exclusão.")

        st.divider()
        st.subheader("Logins Cadastrados")
        usuarios_list = listar_usuarios(empresa_ativa_id)
        if usuarios_list:
            df_usr = pd.DataFrame(usuarios_list)[["id", "empresa_nome", "nome", "usuario", "perfil", "obra_nome"]]
            df_usr.columns = ["ID", "Empresa", "Nome", "Login", "Perfil", "Obra Vinculada"]
            st.dataframe(df_usr, use_container_width=True, hide_index=True)

    elif oa_sub == "Histórico (Obras e Logins)":
        st.subheader("Histórico de Criação e Exclusão de Obras e Logins")
        st.caption("Exibe exclusivamente registros de criação e exclusão de obras e usuários/logins.")

        cat_escolha = st.radio(
            "Filtrar Histórico por:",
            ["Todos", "Obras", "Logins / Usuários"],
            horizontal=True,
            key="filtro_auditoria_cat",
        )
        mapa_cat = {
            "Todos": "TODOS",
            "Obras": "OBRA",
            "Logins / Usuários": "USUARIO",
        }
        logs = listar_auditoria(empresa_ativa_id, categoria=mapa_cat[cat_escolha])
        if logs:
            df_logs = pd.DataFrame(logs)
            df_logs["categoria_fmt"] = df_logs["categoria"].map({"OBRA": "Obra", "USUARIO": "Login / Usuário"}).fillna(df_logs["categoria"])
            df_logs["acao_fmt"] = df_logs["acao"].map({
                "CRIADA": "🟢 CRIADA",
                "CRIADO": "🟢 CRIADO",
                "EXCLUIDA": "🔴 EXCLUÍDA",
                "EXCLUIDO": "🔴 EXCLUÍDO",
            }).fillna(df_logs["acao"])

            df_logs_view = df_logs[["data_hora", "categoria_fmt", "acao_fmt", "alvo", "detalhes", "usuario_responsavel"]]
            df_logs_view.columns = ["Data / Hora", "Tipo", "Ação", "Item Afetado", "Detalhes", "Realizado Por"]
            st.dataframe(df_logs_view, use_container_width=True, hide_index=True)
        else:
            st.info("Nenhum registro de criação ou exclusão encontrado até o momento.")
