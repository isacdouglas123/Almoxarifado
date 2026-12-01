from datetime import datetime
import html
import pandas as pd


def formatar_brl(valor: float) -> str:
    return f"R$ {float(valor or 0):,.2f}".replace(",", "X").replace(".", ",").replace("X", ".")


def montar_html_relatorio_executivo(
    titulo_relatorio: str,
    empresa_sistema: str,
    empresa_obra: str,
    obra_label: str,
    resumo_cards: list[dict],
    colunas: list[str],
    linhas: list[list],
    totais_rodape: list[str] | None = None,
    subtitulo_extra: str = "",
) -> str:
    emissao = datetime.now().strftime("%d/%m/%Y %H:%M")

    cards_html = "".join(
        f"""
        <div class="card">
            <div class="card-val">{html.escape(str(c.get("valor", "")))}</div>
            <div class="card-lbl">{html.escape(str(c.get("label", "")))}</div>
            <div class="card-sub">{html.escape(str(c.get("sub", "")))}</div>
        </div>
        """
        for c in resumo_cards
    )

    ths = "".join(f"<th>{html.escape(str(col))}</th>" for col in colunas)

    trs = []
    for idx, row in enumerate(linhas):
        classe = ' class="alt"' if idx % 2 == 1 else ""
        tds = "".join(f"<td>{html.escape(str(cell))}</td>" for cell in row)
        trs.append(f"<tr{classe}>{tds}</tr>")
    tbody_html = "".join(trs)

    tfoot_html = ""
    if totais_rodape:
        tfoot_tds = "".join(f"<td>{html.escape(str(val))}</td>" for val in totais_rodape)
        tfoot_html = f"<tfoot><tr class='total-row'>{tfoot_tds}</tr></tfoot>"

    info_extra = f" • {html.escape(subtitulo_extra)}" if subtitulo_extra else ""

    return f"""
    <!DOCTYPE html>
    <html lang="pt-BR">
    <head>
    <meta charset="utf-8">
    <style>
        body {{ font-family: Arial, sans-serif; background: #FFFFFF; color: #0F172A; margin: 0; padding: 16px; }}
        .top-brand {{ text-align: center; border-bottom: 2px solid #0B1F3A; padding-bottom: 10px; margin-bottom: 12px; }}
        .brand-title {{ font-size: 22px; font-weight: 900; color: #0B1F3A; letter-spacing: 2px; }}
        .brand-sub {{ font-size: 11px; font-weight: 700; color: #1649B8; letter-spacing: 2px; margin-top: 2px; }}
        .rep-title {{ font-size: 15px; font-weight: 800; color: #0B1F3A; margin-top: 8px; }}
        .meta-bar {{ background: #0B1F3A; color: #FFFFFF; border-radius: 6px; padding: 10px 14px; display: flex; flex-wrap: wrap; gap: 18px; font-size: 12px; margin-bottom: 14px; }}
        .meta-item strong {{ color: #38BDF8; display: block; font-size: 10px; text-transform: uppercase; }}
        .cards {{ display: grid; grid-template-columns: repeat(auto-fit, minmax(150px, 1fr)); gap: 10px; margin-bottom: 14px; }}
        .card {{ border: 1px solid #CBD5E1; border-top: 3px solid #1649B8; border-radius: 6px; padding: 10px; text-align: center; }}
        .card-val {{ font-size: 16px; font-weight: 800; color: #0B1F3A; }}
        .card-lbl {{ font-size: 11px; font-weight: 700; color: #334155; margin-top: 2px; }}
        .card-sub {{ font-size: 10px; color: #38BDF8; font-weight: 700; margin-top: 4px; }}
        table {{ width: 100%; border-collapse: collapse; font-size: 12px; }}
        thead th {{ background: #0B1F3A; color: #FFFFFF; padding: 8px 10px; text-align: left; font-weight: 700; }}
        tbody td {{ padding: 7px 10px; border-bottom: 1px solid #E2E8F0; }}
        tbody tr.alt {{ background: #F8FAFC; }}
        tfoot tr.total-row td {{ background: #0B1F3A; color: #FFFFFF; font-weight: 800; padding: 9px 10px; }}
        .print-btn {{ background: #1649B8; color: #FFF; border: none; padding: 7px 14px; border-radius: 5px; font-weight: 700; cursor: pointer; margin-bottom: 10px; }}
        @media print {{ .no-print {{ display: none; }} body {{ padding: 0; }} }}
    </style>
    </head>
    <body>
        <div class="no-print">
            <button class="print-btn" onclick="window.print()">Imprimir / Salvar PDF</button>
        </div>
        <div class="top-brand">
            <div class="brand-title">OBRACONTROL</div>
            <div class="brand-sub">PLATAFORMA DE ENGENHARIA</div>
            <div class="rep-title">{html.escape(titulo_relatorio)}</div>
        </div>
        <div class="meta-bar">
            <div class="meta-item"><strong>Sistema / Empresa</strong>{html.escape(empresa_sistema)}</div>
            <div class="meta-item"><strong>Empresa da Obra</strong>{html.escape(empresa_obra)}</div>
            <div class="meta-item"><strong>Obra</strong>{html.escape(obra_label)}</div>
            <div class="meta-item"><strong>Emissão</strong>{html.escape(emissao)}{info_extra}</div>
        </div>
        <div class="cards">{cards_html}</div>
        <table>
            <thead><tr>{ths}</tr></thead>
            <tbody>{tbody_html}</tbody>
            {tfoot_html}
        </table>
    </body>
    </html>
    """


def gerar_csv_com_cabecalho(
    titulo: str,
    empresa_sistema: str,
    empresa_obra: str,
    obra_label: str,
    df: pd.DataFrame,
) -> bytes:
    linhas_topo = [
        f"Sistema / Empresa;{empresa_sistema}",
        f"Empresa da Obra;{empresa_obra}",
        f"Obra;{obra_label}",
        f"Relatório;{titulo}",
        "",
    ]
    corpo_csv = df.to_csv(index=False, sep=";")
    conteudo = "\n".join(linhas_topo) + corpo_csv
    return conteudo.encode("utf-8-sig")
