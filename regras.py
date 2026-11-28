
import hashlib
from datetime import date, datetime, timedelta
from typing import Optional

from conexao import conectar


def gerar_hash_senha(senha: str) -> str:
    sal = "vipetro_obra_2026"
    return hashlib.sha256(f"{sal}:{senha}".encode("utf-8")).hexdigest()


def autenticar_usuario(usuario: str, senha: str) -> Optional[dict]:
    conn = conectar()
    cur = conn.execute(
        """
        SELECT u.id, u.nome, u.usuario, u.perfil, u.obra_id, o.nome AS obra_nome, o.codigo AS obra_codigo
        FROM usuarios u
        LEFT JOIN obras o ON o.id = u.obra_id
        WHERE u.usuario = ? AND u.senha_hash = ? AND u.ativo = 1
        """,
        (usuario.strip(), gerar_hash_senha(senha)),
    )
    row = cur.fetchone()
    conn.close()
    return dict(row) if row else None


# ===================== OBRAS E USUÁRIOS =====================

def listar_obras() -> list[dict]:
    conn = conectar()
    rows = conn.execute("SELECT * FROM obras ORDER BY nome").fetchall()
    conn.close()
    return [dict(r) for r in rows]


def criar_obra(codigo: str, nome: str, cliente: str = "", cidade: str = "") -> int:
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e Nome da obra são obrigatórios.")
    conn = conectar()
    cur = conn.execute(
        "INSERT INTO obras (codigo, nome, cliente, cidade) VALUES (?, ?, ?, ?)",
        (codigo.strip().upper(), nome.strip(), cliente.strip(), cidade.strip()),
    )
    obra_id = cur.lastrowid
    conn.commit()
    conn.close()
    return obra_id


def excluir_obra(obra_id: int) -> None:
    conn = conectar()
    conn.execute("DELETE FROM movimentacoes_equipamentos WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM equipamentos WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM entregas_epi WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM funcao_epi WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM movimentacoes_epi WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM epis WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM movimentacoes_materiais WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM materiais WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM colaboradores WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM usuarios WHERE obra_id = ?", (obra_id,))
    conn.execute("DELETE FROM obras WHERE id = ?", (obra_id,))
    conn.commit()
    conn.close()


def criar_usuario(nome: str, usuario: str, senha: str, perfil: str, obra_id: Optional[int] = None) -> int:
    if not nome.strip() or not usuario.strip() or not senha.strip():
        raise ValueError("Preencha Nome, Usuário e Senha.")
    if perfil == "obra" and not obra_id:
        raise ValueError("Usuário do perfil 'obra' precisa estar vinculado a uma obra.")
    if perfil == "master":
        obra_id = None
    conn = conectar()
    cur = conn.execute(
        """
        INSERT INTO usuarios (nome, usuario, senha_hash, perfil, obra_id)
        VALUES (?, ?, ?, ?, ?)
        """,
        (nome.strip(), usuario.strip(), gerar_hash_senha(senha), perfil, obra_id),
    )
    uid = cur.lastrowid
    conn.commit()
    conn.close()
    return uid


def excluir_usuario(usuario_id: int, usuario_logado_id: int) -> None:
    if usuario_id == usuario_logado_id:
        raise ValueError("Você não pode excluir o próprio login que está conectado no momento.")
    conn = conectar()
    alvo = conn.execute("SELECT id, perfil FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
    if not alvo:
        conn.close()
        raise ValueError("Usuário não encontrado.")
    if alvo["perfil"] == "master":
        qtd_masters = conn.execute(
            "SELECT COUNT(*) AS total FROM usuarios WHERE perfil = 'master' AND ativo = 1"
        ).fetchone()["total"]
        if qtd_masters <= 1:
            conn.close()
            raise ValueError("Não é possível excluir o único usuário Master ativo do sistema.")
    conn.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))
    conn.commit()
    conn.close()


def listar_usuarios() -> list[dict]:
    conn = conectar()
    rows = conn.execute(
        """
        SELECT u.id, u.nome, u.usuario, u.perfil, u.obra_id, u.ativo,
               COALESCE(o.nome, 'TODAS (MASTER)') AS obra_nome
        FROM usuarios u
        LEFT JOIN obras o ON o.id = u.obra_id
        ORDER BY u.perfil DESC, u.nome
        """
    ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ===================== COLABORADORES =====================

def cadastrar_colaborador(obra_id: int, matricula: str, nome: str, funcao: str) -> int:
    if not matricula.strip() or not nome.strip() or not funcao.strip():
        raise ValueError("Preencha Matrícula, Nome e Função.")
    conn = conectar()
    cur = conn.execute(
        """
        INSERT INTO colaboradores (obra_id, matricula, nome, funcao)
        VALUES (?, ?, ?, ?)
        """,
        (obra_id, matricula.strip().upper(), nome.strip(), funcao.strip()),
    )
    cid = cur.lastrowid
    conn.commit()
    conn.close()
    return cid


def listar_colaboradores(obra_id: Optional[int] = None) -> list[dict]:
    conn = conectar()
    if obra_id:
        rows = conn.execute(
            """
            SELECT c.*, o.nome AS obra_nome
            FROM colaboradores c
            JOIN obras o ON o.id = c.obra_id
            WHERE c.obra_id = ? AND c.ativo = 1
            ORDER BY c.nome
            """,
            (obra_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT c.*, o.nome AS obra_nome
            FROM colaboradores c
            JOIN obras o ON o.id = c.obra_id
            WHERE c.ativo = 1
            ORDER BY o.nome, c.nome
            """
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ===================== MATERIAIS, FINANCEIRO E AJUSTES =====================

def cadastrar_material(
    obra_id: int,
    codigo: str,
    nome: str,
    categoria: str,
    unidade: str,
    quantidade_inicial: float,
    estoque_minimo: float,
    valor_unitario: float = 0.0,
    responsavel: str = "Sistema",
) -> int:
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e Nome do material são obrigatórios.")
    conn = conectar()
    cur = conn.execute(
        """
        INSERT INTO materiais (obra_id, codigo, nome, categoria, unidade, quantidade_atual, estoque_minimo, valor_unitario)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            obra_id,
            codigo.strip().upper(),
            nome.strip(),
            categoria.strip(),
            unidade.strip().upper(),
            float(quantidade_inicial),
            float(estoque_minimo),
            float(valor_unitario),
        ),
    )
    mid = cur.lastrowid
    if float(quantidade_inicial) > 0:
        conn.execute(
            """
            INSERT INTO movimentacoes_materiais
            (obra_id, material_id, tipo, quantidade, valor_unitario, quantidade_anterior, quantidade_nova, responsavel, observacao)
            VALUES (?, ?, 'ENTRADA', ?, ?, 0, ?, ?, 'Saldo inicial do cadastro')
            """,
            (obra_id, mid, float(quantidade_inicial), float(valor_unitario), float(quantidade_inicial), responsavel),
        )
    conn.commit()
    conn.close()
    return mid


def excluir_material(material_id: int, obra_id: Optional[int] = None) -> None:
    conn = conectar()
    if obra_id is not None:
        row = conn.execute("SELECT id FROM materiais WHERE id = ? AND obra_id = ?", (material_id, obra_id)).fetchone()
        if not row:
            conn.close()
            raise ValueError("Material não encontrado ou não pertence a esta obra.")
    conn.execute("DELETE FROM movimentacoes_materiais WHERE material_id = ?", (material_id,))
    conn.execute("DELETE FROM materiais WHERE id = ?", (material_id,))
    conn.commit()
    conn.close()


def listar_materiais(obra_id: Optional[int] = None) -> list[dict]:
    conn = conectar()
    if obra_id:
        rows = conn.execute(
            """
            SELECT m.*, o.codigo AS obra_codigo, o.nome AS obra_nome,
                   (m.quantidade_atual * COALESCE(m.valor_unitario, 0)) AS valor_total
            FROM materiais m
            JOIN obras o ON o.id = m.obra_id
            WHERE m.obra_id = ?
            ORDER BY m.nome
            """,
            (obra_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT m.*, o.codigo AS obra_codigo, o.nome AS obra_nome,
                   (m.quantidade_atual * COALESCE(m.valor_unitario, 0)) AS valor_total
            FROM materiais m
            JOIN obras o ON o.id = m.obra_id
            ORDER BY o.nome, m.nome
            """
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def movimentar_material(
    obra_id: int,
    material_id: int,
    tipo: str,
    quantidade: float,
    responsavel: str,
    observacao: str = "",
    valor_unitario: Optional[float] = None,
) -> None:
    tipo = tipo.upper()
    if tipo not in ("ENTRADA", "SAIDA"):
        raise ValueError("Tipo inválido. Use ENTRADA ou SAIDA.")
    if quantidade <= 0:
        raise ValueError("Quantidade deve ser maior que zero.")

    conn = conectar()
    mat = conn.execute(
        "SELECT quantidade_atual, valor_unitario FROM materiais WHERE id = ? AND obra_id = ?",
        (material_id, obra_id),
    ).fetchone()
    if not mat:
        conn.close()
        raise ValueError("Material não encontrado para esta obra.")

    qtd_anterior = float(mat["quantidade_atual"])
    val_atual = float(mat["valor_unitario"] or 0.0)

    if tipo == "SAIDA" and qtd_anterior < quantidade:
        conn.close()
        raise ValueError(f"Estoque insuficiente. Disponível: {qtd_anterior}")

    nova_qtd = qtd_anterior + quantidade if tipo == "ENTRADA" else qtd_anterior - quantidade

    if tipo == "ENTRADA" and valor_unitario is not None and valor_unitario > 0:
        novo_valor_unit = float(valor_unitario)
    else:
        novo_valor_unit = val_atual

    conn.execute(
        "UPDATE materiais SET quantidade_atual = ?, valor_unitario = ? WHERE id = ?",
        (nova_qtd, novo_valor_unit, material_id),
    )
    conn.execute(
        """
        INSERT INTO movimentacoes_materiais
        (obra_id, material_id, tipo, quantidade, valor_unitario, quantidade_anterior, quantidade_nova, responsavel, observacao)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            obra_id,
            material_id,
            tipo,
            float(quantidade),
            novo_valor_unit,
            qtd_anterior,
            nova_qtd,
            responsavel,
            observacao.strip(),
        ),
    )
    conn.commit()
    conn.close()


def ajustar_estoque_material(
    obra_id: int,
    material_id: int,
    quantidade_real: float,
    responsavel: str,
    motivo: str,
) -> None:
    if quantidade_real < 0:
        raise ValueError("A quantidade real não pode ser negativa.")
    if not motivo.strip():
        raise ValueError("Informe o motivo/justificativa do ajuste de estoque.")

    conn = conectar()
    mat = conn.execute(
        "SELECT quantidade_atual, valor_unitario FROM materiais WHERE id = ? AND obra_id = ?",
        (material_id, obra_id),
    ).fetchone()
    if not mat:
        conn.close()
        raise ValueError("Material não encontrado para esta obra.")

    qtd_anterior = float(mat["quantidade_atual"])
    diferenca = float(quantidade_real) - qtd_anterior
    val_unit = float(mat["valor_unitario"] or 0.0)

    conn.execute(
        "UPDATE materiais SET quantidade_atual = ? WHERE id = ?",
        (float(quantidade_real), material_id),
    )
    obs_completa = (
        f"Ajuste de inventário (Sistema: {qtd_anterior} -> Real: {quantidade_real} | Dif: {diferenca:+.2f}) - {motivo.strip()}"
    )
    conn.execute(
        """
        INSERT INTO movimentacoes_materiais
        (obra_id, material_id, tipo, quantidade, valor_unitario, quantidade_anterior, quantidade_nova, responsavel, observacao)
        VALUES (?, ?, 'AJUSTE', ?, ?, ?, ?, ?, ?)
        """,
        (
            obra_id,
            material_id,
            diferenca,
            val_unit,
            qtd_anterior,
            float(quantidade_real),
            responsavel,
            obs_completa,
        ),
    )
    conn.commit()
    conn.close()


def listar_movimentacoes_materiais(
    obra_id: Optional[int] = None,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
    tipo: Optional[str] = None,
) -> list[dict]:
    conn = conectar()
    query = """
        SELECT mm.id, mm.data_movimentacao, o.nome AS obra_nome,
               m.codigo AS material_codigo, m.nome AS material_nome, m.unidade,
               mm.tipo, mm.quantidade, mm.valor_unitario,
               (ABS(mm.quantidade) * COALESCE(mm.valor_unitario, 0)) AS valor_movimentado,
               mm.quantidade_anterior, mm.quantidade_nova,
               mm.responsavel, mm.observacao
        FROM movimentacoes_materiais mm
        JOIN materiais m ON m.id = mm.material_id
        JOIN obras o ON o.id = mm.obra_id
        WHERE 1=1
    """
    params = []
    if obra_id:
        query += " AND mm.obra_id = ?"
        params.append(obra_id)
    if data_inicio:
        query += " AND DATE(mm.data_movimentacao) >= DATE(?)"
        params.append(data_inicio)
    if data_fim:
        query += " AND DATE(mm.data_movimentacao) <= DATE(?)"
        params.append(data_fim)
    if tipo and tipo != "TODOS":
        query += " AND mm.tipo = ?"
        params.append(tipo)

    query += " ORDER BY mm.data_movimentacao DESC, mm.id DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def resumo_financeiro_completo(obra_id: Optional[int] = None) -> dict:
    materiais = listar_materiais(obra_id)
    epis = listar_epis(obra_id)
    equipamentos = listar_equipamentos(obra_id)

    mat_atual = sum(float(m["valor_total"] or 0) for m in materiais)
    epi_atual = sum(float(e["valor_total"] or 0) for e in epis)
    eqp_atual = sum(float(eq["valor_total"] or 0) for eq in equipamentos)
    total_atual = mat_atual + epi_atual + eqp_atual

    conn = conectar()
    filtro_mm = "WHERE obra_id = ?" if obra_id else ""
    params = (obra_id,) if obra_id else ()

    mm_totais = conn.execute(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN tipo = 'ENTRADA' THEN ABS(quantidade) * COALESCE(valor_unitario, 0) ELSE 0 END), 0) AS entradas
        FROM movimentacoes_materiais
        {filtro_mm}
        """,
        params,
    ).fetchone()

    me_totais = conn.execute(
        f"""
        SELECT
            COALESCE(SUM(CASE WHEN tipo = 'ENTRADA' THEN quantidade * COALESCE(valor_unitario, 0) ELSE 0 END), 0) AS entradas
        FROM movimentacoes_epi
        {filtro_mm}
        """,
        params,
    ).fetchone()

    obras_rows = conn.execute(
        "SELECT id, codigo, nome FROM obras WHERE id = ? ORDER BY nome" if obra_id else "SELECT id, codigo, nome FROM obras ORDER BY nome",
        params,
    ).fetchall()

    consolidado_obras = []
    for ob in obras_rows:
        oid = ob["id"]
        chave = f"{ob['codigo']} - {ob['nome']}"
        v_mat = sum(float(m["valor_total"] or 0) for m in materiais if m["obra_id"] == oid)
        v_epi = sum(float(e["valor_total"] or 0) for e in epis if e["obra_id"] == oid)
        v_eqp = sum(float(eq["valor_total"] or 0) for eq in equipamentos if eq["obra_id"] == oid)
        v_atual_ob = v_mat + v_epi + v_eqp

        ent_mat = conn.execute(
            "SELECT COALESCE(SUM(ABS(quantidade) * COALESCE(valor_unitario, 0)), 0) AS total FROM movimentacoes_materiais WHERE obra_id = ? AND tipo = 'ENTRADA'",
            (oid,),
        ).fetchone()["total"]
        ent_epi = conn.execute(
            "SELECT COALESCE(SUM(quantidade * COALESCE(valor_unitario, 0)), 0) AS total FROM movimentacoes_epi WHERE obra_id = ? AND tipo = 'ENTRADA'",
            (oid,),
        ).fetchone()["total"]
        ent_eqp = float(v_eqp)

        consolidado_obras.append({
            "obra": chave,
            "materiais_atual": float(v_mat),
            "epis_atual": float(v_epi),
            "equipamentos_atual": float(v_eqp),
            "total_atual": float(v_atual_ob),
            "materiais_entradas": float(ent_mat),
            "epis_entradas": float(ent_epi),
            "equipamentos_entradas": ent_eqp,
            "total_entradas": float(ent_mat) + float(ent_epi) + ent_eqp,
        })

    conn.close()

    mat_entradas = float(mm_totais["entradas"])
    epi_entradas = float(me_totais["entradas"])
    eqp_entradas = eqp_atual
    total_entradas_geral = mat_entradas + epi_entradas + eqp_entradas

    materiais_rank = sorted(materiais, key=lambda x: float(x["valor_total"] or 0), reverse=True)
    for m in materiais_rank:
        m["peso_percentual"] = (float(m["valor_total"] or 0) / mat_atual * 100.0) if mat_atual > 0 else 0.0

    epis_rank = sorted(epis, key=lambda x: float(x["valor_total"] or 0), reverse=True)
    for e in epis_rank:
        e["peso_percentual"] = (float(e["valor_total"] or 0) / epi_atual * 100.0) if epi_atual > 0 else 0.0

    eqp_rank = sorted(equipamentos, key=lambda x: float(x["valor_total"] or 0), reverse=True)
    for eq in eqp_rank:
        eq["peso_percentual"] = (float(eq["valor_total"] or 0) / eqp_atual * 100.0) if eqp_atual > 0 else 0.0

    return {
        "materiais_atual": mat_atual,
        "epis_atual": epi_atual,
        "equipamentos_atual": eqp_atual,
        "total_atual": total_atual,
        "materiais_entradas": mat_entradas,
        "epis_entradas": epi_entradas,
        "equipamentos_entradas": eqp_entradas,
        "total_entradas_geral": total_entradas_geral,
        "consolidado_obras": consolidado_obras,
        "materiais_ranking": materiais_rank,
        "epis_ranking": epis_rank,
        "equipamentos_ranking": eqp_rank,
    }


# ===================== EPIs =====================

def cadastrar_epi(
    obra_id: int,
    codigo: str,
    nome: str,
    ca: str,
    validade_dias: int,
    quantidade_inicial: int,
    estoque_minimo: int,
    valor_unitario: float = 0.0,
    responsavel: str = "Sistema",
) -> int:
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e Nome do EPI são obrigatórios.")
    conn = conectar()
    cur = conn.execute(
        """
        INSERT INTO epis (obra_id, codigo, nome, ca, validade_dias, quantidade_atual, estoque_minimo, valor_unitario)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
        """,
        (
            obra_id,
            codigo.strip().upper(),
            nome.strip(),
            ca.strip(),
            int(validade_dias),
            int(quantidade_inicial),
            int(estoque_minimo),
            float(valor_unitario),
        ),
    )
    eid = cur.lastrowid
    if int(quantidade_inicial) > 0:
        conn.execute(
            """
            INSERT INTO movimentacoes_epi (obra_id, epi_id, tipo, quantidade, valor_unitario, responsavel, observacao)
            VALUES (?, ?, 'ENTRADA', ?, ?, ?, 'Saldo inicial do cadastro')
            """,
            (obra_id, eid, int(quantidade_inicial), float(valor_unitario), responsavel),
        )
    conn.commit()
    conn.close()
    return eid


def listar_epis(obra_id: Optional[int] = None) -> list[dict]:
    conn = conectar()
    if obra_id:
        rows = conn.execute(
            """
            SELECT e.*, o.codigo AS obra_codigo, o.nome AS obra_nome,
                   (e.quantidade_atual * COALESCE(e.valor_unitario, 0)) AS valor_total
            FROM epis e
            JOIN obras o ON o.id = e.obra_id
            WHERE e.obra_id = ?
            ORDER BY e.nome
            """,
            (obra_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT e.*, o.codigo AS obra_codigo, o.nome AS obra_nome,
                   (e.quantidade_atual * COALESCE(e.valor_unitario, 0)) AS valor_total
            FROM epis e
            JOIN obras o ON o.id = e.obra_id
            ORDER BY o.nome, e.nome
            """
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def entrada_estoque_epi(
    obra_id: int,
    epi_id: int,
    quantidade: int,
    responsavel: str = "Sistema",
    observacao: str = "",
    valor_unitario: Optional[float] = None,
) -> None:
    if quantidade <= 0:
        raise ValueError("Quantidade deve ser maior que zero.")
    conn = conectar()
    epi = conn.execute(
        "SELECT valor_unitario FROM epis WHERE id = ? AND obra_id = ?",
        (epi_id, obra_id),
    ).fetchone()
    if not epi:
        conn.close()
        raise ValueError("EPI não encontrado para esta obra.")

    val_atual = float(epi["valor_unitario"] or 0.0)
    novo_valor_unit = float(valor_unitario) if (valor_unitario is not None and valor_unitario > 0) else val_atual

    conn.execute(
        "UPDATE epis SET quantidade_atual = quantidade_atual + ?, valor_unitario = ? WHERE id = ? AND obra_id = ?",
        (int(quantidade), novo_valor_unit, epi_id, obra_id),
    )
    conn.execute(
        """
        INSERT INTO movimentacoes_epi (obra_id, epi_id, tipo, quantidade, valor_unitario, responsavel, observacao)
        VALUES (?, ?, 'ENTRADA', ?, ?, ?, ?)
        """,
        (obra_id, epi_id, int(quantidade), novo_valor_unit, responsavel, observacao.strip() or "Reposição de estoque"),
    )
    conn.commit()
    conn.close()


def vincular_epi_funcao(obra_id: int, funcao: str, epi_id: int) -> None:
    if not funcao.strip():
        raise ValueError("Informe o nome da função.")
    conn = conectar()
    conn.execute(
        "INSERT OR IGNORE INTO funcao_epi (obra_id, funcao, epi_id) VALUES (?, ?, ?)",
        (obra_id, funcao.strip(), epi_id),
    )
    conn.commit()
    conn.close()


def entregar_epi(
    obra_id: int,
    colaborador_id: int,
    epi_id: int,
    quantidade: int = 1,
    data_entrega: Optional[str] = None,
    observacao: str = "",
    responsavel: str = "Sistema",
) -> None:
    if quantidade <= 0:
        raise ValueError("Quantidade deve ser maior que zero.")

    conn = conectar()
    epi = conn.execute(
        "SELECT quantidade_atual, validade_dias, valor_unitario FROM epis WHERE id = ? AND obra_id = ?",
        (epi_id, obra_id),
    ).fetchone()
    if not epi:
        conn.close()
        raise ValueError("EPI não encontrado para esta obra.")
    if epi["quantidade_atual"] < quantidade:
        conn.close()
        raise ValueError(f"Estoque insuficiente de EPI. Disponível: {epi['quantidade_atual']}")

    dt_entrega = date.fromisoformat(data_entrega) if data_entrega else date.today()
    dt_validade = dt_entrega + timedelta(days=int(epi["validade_dias"]))
    val_unit = float(epi["valor_unitario"] or 0.0)

    conn.execute(
        "UPDATE epis SET quantidade_atual = quantidade_atual - ? WHERE id = ?",
        (int(quantidade), epi_id),
    )
    conn.execute(
        """
        INSERT INTO entregas_epi (obra_id, colaborador_id, epi_id, quantidade, data_entrega, data_validade, observacao)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (obra_id, colaborador_id, epi_id, int(quantidade), dt_entrega.isoformat(), dt_validade.isoformat(), observacao.strip()),
    )
    conn.execute(
        """
        INSERT INTO movimentacoes_epi (obra_id, epi_id, colaborador_id, tipo, quantidade, valor_unitario, responsavel, observacao, data_movimentacao)
        VALUES (?, ?, ?, 'SAIDA', ?, ?, ?, ?, ?)
        """,
        (
            obra_id,
            epi_id,
            colaborador_id,
            int(quantidade),
            val_unit,
            responsavel,
            observacao.strip() or "Entrega ao colaborador",
            f"{dt_entrega.isoformat()} 12:00:00",
        ),
    )
    conn.commit()
    conn.close()


def listar_movimentacoes_epi(
    obra_id: Optional[int] = None,
    data_inicio: Optional[str] = None,
    data_fim: Optional[str] = None,
    tipo: Optional[str] = None,
) -> list[dict]:
    conn = conectar()
    query = """
        SELECT me.id, me.data_movimentacao, o.nome AS obra_nome,
               e.codigo AS epi_codigo, e.nome AS epi_nome, e.ca,
               me.tipo, me.quantidade, me.valor_unitario,
               (me.quantidade * COALESCE(me.valor_unitario, 0)) AS valor_movimentado,
               COALESCE(c.nome, '-') AS colaborador_nome,
               me.responsavel, me.observacao
        FROM movimentacoes_epi me
        JOIN epis e ON e.id = me.epi_id
        JOIN obras o ON o.id = me.obra_id
        LEFT JOIN colaboradores c ON c.id = me.colaborador_id
        WHERE 1=1
    """
    params = []
    if obra_id:
        query += " AND me.obra_id = ?"
        params.append(obra_id)
    if data_inicio:
        query += " AND DATE(me.data_movimentacao) >= DATE(?)"
        params.append(data_inicio)
    if data_fim:
        query += " AND DATE(me.data_movimentacao) <= DATE(?)"
        params.append(data_fim)
    if tipo and tipo != "TODOS":
        query += " AND me.tipo = ?"
        params.append(tipo)

    query += " ORDER BY me.data_movimentacao DESC, me.id DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ===================== EQUIPAMENTOS E FERRAMENTAS =====================

def cadastrar_equipamento(
    obra_id: int,
    codigo: str,
    nome: str,
    categoria: str,
    quantidade_total: int,
    valor_unitario: float = 0.0,
) -> int:
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e Nome do equipamento são obrigatórios.")
    if quantidade_total <= 0:
        raise ValueError("Quantidade total deve ser maior que zero.")
    conn = conectar()
    cur = conn.execute(
        """
        INSERT INTO equipamentos (obra_id, codigo, nome, categoria, quantidade_total, quantidade_disponivel, valor_unitario)
        VALUES (?, ?, ?, ?, ?, ?, ?)
        """,
        (
            obra_id,
            codigo.strip().upper(),
            nome.strip(),
            categoria.strip(),
            int(quantidade_total),
            int(quantidade_total),
            float(valor_unitario),
        ),
    )
    eq_id = cur.lastrowid
    conn.commit()
    conn.close()
    return eq_id


def atualizar_valor_equipamento(equipamento_id: int, valor_unitario: float) -> None:
    if valor_unitario < 0:
        raise ValueError("O valor unitário não pode ser negativo.")
    conn = conectar()
    conn.execute(
        "UPDATE equipamentos SET valor_unitario = ? WHERE id = ?",
        (float(valor_unitario), equipamento_id),
    )
    conn.commit()
    conn.close()


def listar_equipamentos(obra_id: Optional[int] = None) -> list[dict]:
    conn = conectar()
    if obra_id:
        rows = conn.execute(
            """
            SELECT eq.*, o.codigo AS obra_codigo, o.nome AS obra_nome,
                   (eq.quantidade_total - eq.quantidade_disponivel) AS quantidade_em_uso,
                   (eq.quantidade_total * COALESCE(eq.valor_unitario, 0)) AS valor_total,
                   (eq.quantidade_disponivel * COALESCE(eq.valor_unitario, 0)) AS valor_disponivel
            FROM equipamentos eq
            JOIN obras o ON o.id = eq.obra_id
            WHERE eq.obra_id = ?
            ORDER BY eq.nome
            """,
            (obra_id,),
        ).fetchall()
    else:
        rows = conn.execute(
            """
            SELECT eq.*, o.codigo AS obra_codigo, o.nome AS obra_nome,
                   (eq.quantidade_total - eq.quantidade_disponivel) AS quantidade_em_uso,
                   (eq.quantidade_total * COALESCE(eq.valor_unitario, 0)) AS valor_total,
                   (eq.quantidade_disponivel * COALESCE(eq.valor_unitario, 0)) AS valor_disponivel
            FROM equipamentos eq
            JOIN obras o ON o.id = eq.obra_id
            ORDER BY o.nome, eq.nome
            """
        ).fetchall()
    conn.close()
    return [dict(r) for r in rows]


def entregar_equipamento(
    obra_id: int,
    equipamento_id: int,
    colaborador_id: int,
    quantidade: int,
    responsavel_entrega: str,
    observacao: str = "",
) -> None:
    if quantidade <= 0:
        raise ValueError("Quantidade deve ser maior que zero.")
    conn = conectar()
    eq = conn.execute(
        "SELECT quantidade_disponivel FROM equipamentos WHERE id = ? AND obra_id = ?",
        (equipamento_id, obra_id),
    ).fetchone()
    if not eq:
        conn.close()
        raise ValueError("Equipamento não encontrado para esta obra.")
    if eq["quantidade_disponivel"] < quantidade:
        conn.close()
        raise ValueError(f"Quantidade indisponível. Disponível no almoxarifado: {eq['quantidade_disponivel']}")

    conn.execute(
        "UPDATE equipamentos SET quantidade_disponivel = quantidade_disponivel - ? WHERE id = ?",
        (int(quantidade), equipamento_id),
    )
    conn.execute(
        """
        INSERT INTO movimentacoes_equipamentos
        (obra_id, equipamento_id, colaborador_id, quantidade, data_entrega, status, responsavel_entrega, observacao)
        VALUES (?, ?, ?, ?, ?, 'EM USO', ?, ?)
        """,
        (
            obra_id,
            equipamento_id,
            colaborador_id,
            int(quantidade),
            datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            responsavel_entrega,
            observacao.strip(),
        ),
    )
    conn.commit()
    conn.close()


def devolver_equipamento(
    movimentacao_id: int,
    responsavel_devolucao: str,
    observacao_devolucao: str = "",
) -> None:
    conn = conectar()
    mov = conn.execute(
        "SELECT equipamento_id, quantidade, status, observacao FROM movimentacoes_equipamentos WHERE id = ?",
        (movimentacao_id,),
    ).fetchone()
    if not mov:
        conn.close()
        raise ValueError("Registro de empréstimo não encontrado.")
    if mov["status"] == "DEVOLVIDO":
        conn.close()
        raise ValueError("Este equipamento já foi devolvido.")

    nova_obs = mov["observacao"] or ""
    if observacao_devolucao.strip():
        nova_obs = f"{nova_obs} | Devolução: {observacao_devolucao.strip()}".strip(" |")

    conn.execute(
        "UPDATE equipamentos SET quantidade_disponivel = quantidade_disponivel + ? WHERE id = ?",
        (int(mov["quantidade"]), mov["equipamento_id"]),
    )
    conn.execute(
        """
        UPDATE movimentacoes_equipamentos
        SET status = 'DEVOLVIDO',
            data_devolucao = ?,
            responsavel_devolucao = ?,
            observacao = ?
        WHERE id = ?
        """,
        (datetime.now().strftime("%Y-%m-%d %H:%M:%S"), responsavel_devolucao, nova_obs, movimentacao_id),
    )
    conn.commit()
    conn.close()


def listar_movimentacoes_equipamentos(
    obra_id: Optional[int] = None,
    status: Optional[str] = None,
) -> list[dict]:
    conn = conectar()
    query = """
        SELECT me.id, o.nome AS obra_nome,
               eq.codigo AS equipamento_codigo, eq.nome AS equipamento_nome,
               c.matricula, c.nome AS colaborador_nome, c.funcao,
               me.quantidade, me.data_entrega, me.data_devolucao,
               me.status, me.responsavel_entrega, me.responsavel_devolucao, me.observacao
        FROM movimentacoes_equipamentos me
        JOIN equipamentos eq ON eq.id = me.equipamento_id
        JOIN colaboradores c ON c.id = me.colaborador_id
        JOIN obras o ON o.id = me.obra_id
        WHERE 1=1
    """
    params = []
    if obra_id:
        query += " AND me.obra_id = ?"
        params.append(obra_id)
    if status and status != "TODOS":
        query += " AND me.status = ?"
        params.append(status)

    query += " ORDER BY me.status DESC, me.data_entrega DESC"
    rows = conn.execute(query, params).fetchall()
    conn.close()
    return [dict(r) for r in rows]


# ===================== ALERTAS E RESUMOS =====================

def obter_alertas(obra_id: Optional[int] = None, dias_aviso_epi: int = 15) -> dict:
    conn = conectar()
    hoje = date.today()
    limite_vencer = (hoje + timedelta(days=dias_aviso_epi)).isoformat()

    filtro = "WHERE m.obra_id = ?" if obra_id else ""
    params = (obra_id,) if obra_id else ()
    materiais_criticos = [
        dict(r)
        for r in conn.execute(
            f"""
            SELECT o.nome AS obra_nome, m.codigo, m.nome, m.unidade, m.quantidade_atual, m.estoque_minimo
            FROM materiais m
            JOIN obras o ON o.id = m.obra_id
            {filtro} {"AND" if filtro else "WHERE"} m.quantidade_atual <= m.estoque_minimo
            ORDER BY o.nome, m.nome
            """,
            params,
        ).fetchall()
    ]

    filtro_e = "WHERE e.obra_id = ?" if obra_id else ""
    epis_criticos = [
        dict(r)
        for r in conn.execute(
            f"""
            SELECT o.nome AS obra_nome, e.codigo, e.nome, e.ca, e.quantidade_atual, e.estoque_minimo
            FROM epis e
            JOIN obras o ON o.id = e.obra_id
            {filtro_e} {"AND" if filtro_e else "WHERE"} e.quantidade_atual <= e.estoque_minimo
            ORDER BY o.nome, e.nome
            """,
            params,
        ).fetchall()
    ]

    filtro_ent = "WHERE ee.obra_id = ?" if obra_id else ""
    entregas_atuais = conn.execute(
        f"""
        SELECT o.nome AS obra_nome, c.matricula, c.nome AS colaborador, c.funcao,
               e.nome AS epi_nome, MAX(ee.data_validade) AS ultima_validade
        FROM entregas_epi ee
        JOIN colaboradores c ON c.id = ee.colaborador_id
        JOIN epis e ON e.id = ee.epi_id
        JOIN obras o ON o.id = ee.obra_id
        {filtro_ent}
        GROUP BY ee.obra_id, ee.colaborador_id, ee.epi_id
        """,
        params,
    ).fetchall()

    epis_vencidos = []
    epis_a_vencer = []
    for row in entregas_atuais:
        item = dict(row)
        val = item["ultima_validade"]
        if val < hoje.isoformat():
            item["status"] = "VENCIDO"
            epis_vencidos.append(item)
        elif val <= limite_vencer:
            item["status"] = "A VENCER"
            epis_a_vencer.append(item)

    filtro_f = "WHERE c.obra_id = ?" if obra_id else ""
    sem_epi_obrigatorio = [
        dict(r)
        for r in conn.execute(
            f"""
            SELECT o.nome AS obra_nome, c.matricula, c.nome AS colaborador, c.funcao, e.nome AS epi_nome
            FROM colaboradores c
            JOIN funcao_epi fe ON fe.obra_id = c.obra_id AND LOWER(fe.funcao) = LOWER(c.funcao)
            JOIN epis e ON e.id = fe.epi_id
            JOIN obras o ON o.id = c.obra_id
            LEFT JOIN entregas_epi ee
              ON ee.obra_id = c.obra_id AND ee.colaborador_id = c.id AND ee.epi_id = fe.epi_id
            {filtro_f} {"AND" if filtro_f else "WHERE"} c.ativo = 1 AND ee.id IS NULL
            ORDER BY o.nome, c.nome
            """,
            params,
        ).fetchall()
    ]

    conn.close()
    return {
        "materiais_criticos": materiais_criticos,
        "epis_criticos": epis_criticos,
        "epis_vencidos": epis_vencidos,
        "epis_a_vencer": epis_a_vencer,
        "sem_epi_obrigatorio": sem_epi_obrigatorio,
    }