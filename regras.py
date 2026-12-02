import hashlib
from datetime import date, datetime, timedelta
from conexao import conectar


def gerar_hash_senha(senha: str) -> str:
    return hashlib.sha256(senha.encode("utf-8")).hexdigest()


def limpar_cache_dados() -> None:
    try:
        import streamlit as st

        st.cache_data.clear()
    except Exception:
        pass


def _cache_leitura(func):
    try:
        import streamlit as st

        return st.cache_data(ttl=120, show_spinner=False)(func)
    except Exception:
        return func


def _validar_obra_empresa(
    conn,
    obra_id: int | None,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> dict:
    if not obra_id:
        raise ValueError("Selecione uma obra válida.")
    obra = conn.execute("SELECT id, empresa_id, codigo, nome FROM obras WHERE id = ?", (obra_id,)).fetchone()
    if not obra:
        raise ValueError("Obra não encontrada.")
    obra_dict = dict(obra)
    if obra_id_restrito is not None and int(obra_dict["id"]) != int(obra_id_restrito):
        raise ValueError("Sem permissão para operar em outra obra.")
    if empresa_id_restrita is not None and int(obra_dict["empresa_id"]) != int(empresa_id_restrita):
        raise ValueError("Sem permissão para operar em obra de outra empresa.")
    return obra_dict


# ==============================================================================
# AUDITORIA (CRIAÇÃO E EXCLUSÃO DE OBRAS E LOGINS)
# ==============================================================================
def registrar_auditoria(
    empresa_id: int | None,
    categoria: str,
    acao: str,
    alvo: str,
    usuario_responsavel: str = "Sistema",
    detalhes: str = "",
) -> None:
    if acao.upper() not in ("CRIADA", "EXCLUIDA", "CRIADO", "EXCLUIDO"):
        return

    conn = conectar()
    try:
        agora = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        conn.execute(
            """
            INSERT INTO audit_logs (empresa_id, categoria, acao, alvo, detalhes, usuario_responsavel, data_hora)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (empresa_id, categoria.upper(), acao.upper(), alvo, detalhes, usuario_responsavel, agora),
        )
        conn.commit()
    finally:
        conn.close()


@_cache_leitura
def listar_auditoria(empresa_id: int | None = None, categoria: str | None = None):
    conn = conectar()
    try:
        query = """
            SELECT id, empresa_id, categoria, acao, alvo, detalhes, usuario_responsavel, data_hora
            FROM audit_logs
            WHERE acao IN ('CRIADA', 'EXCLUIDA', 'CRIADO', 'EXCLUIDO')
        """
        params = []

        if empresa_id is not None:
            query += " AND empresa_id = ?"
            params.append(empresa_id)

        if categoria and categoria != "TODOS":
            query += " AND categoria = ?"
            params.append(categoria)

        query += " ORDER BY id DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ==============================================================================
# EMPRESAS (MULTI-TENANT / SUPER ADMIN)
# ==============================================================================
def criar_empresa(nome: str, cnpj: str = "", plano: str = "PROFISSIONAL", email_contato: str = "") -> int:
    if not nome or not nome.strip():
        raise ValueError("O nome da empresa é obrigatório.")
    conn = conectar()
    try:
        cur = conn.cursor()
        existente = cur.execute(
            "SELECT id FROM empresas WHERE LOWER(TRIM(nome)) = LOWER(TRIM(?))",
            (nome.strip(),),
        ).fetchone()
        if existente:
            raise ValueError("Já existe uma empresa cadastrada com este nome.")
        cur.execute(
            "INSERT INTO empresas (nome, cnpj, email_contato, plano, ativa) VALUES (?, ?, ?, ?, 1)",
            (nome.strip(), cnpj.strip(), email_contato.strip(), plano),
        )
        emp_id = cur.lastrowid
        conn.commit()
        limpar_cache_dados()
        return emp_id
    finally:
        conn.close()


@_cache_leitura
def listar_empresas():
    conn = conectar()
    try:
        rows = conn.execute(
            """
            SELECT e.*,
                   (SELECT COUNT(*) FROM obras o WHERE o.empresa_id = e.id) AS total_obras,
                   (SELECT COUNT(*) FROM usuarios u WHERE u.empresa_id = e.id) AS total_usuarios
            FROM empresas e
            ORDER BY e.id DESC
            """
        ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def alternar_status_empresa(empresa_id: int, ativa: bool) -> None:
    conn = conectar()
    try:
        conn.execute("UPDATE empresas SET ativa = ? WHERE id = ?", (1 if ativa else 0, empresa_id))
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def excluir_empresa(empresa_id: int) -> None:
    conn = conectar()
    try:
        cur = conn.cursor()
        obras_ids = [r[0] for r in cur.execute("SELECT id FROM obras WHERE empresa_id = ?", (empresa_id,)).fetchall()]
        for oid in obras_ids:
            cur.execute("DELETE FROM movimentacoes_materiais WHERE obra_id = ?", (oid,))
            cur.execute("DELETE FROM materiais WHERE obra_id = ?", (oid,))
            cur.execute("DELETE FROM entregas_epi WHERE obra_id = ?", (oid,))
            cur.execute("DELETE FROM movimentacoes_epi WHERE obra_id = ?", (oid,))
            cur.execute("DELETE FROM funcao_epi WHERE obra_id = ?", (oid,))
            cur.execute("DELETE FROM epis WHERE obra_id = ?", (oid,))
            cur.execute("DELETE FROM equipamentos_quebrados WHERE obra_id = ?", (oid,))
            cur.execute("DELETE FROM movimentacoes_equipamentos WHERE obra_id = ?", (oid,))
            cur.execute("DELETE FROM equipamentos WHERE obra_id = ?", (oid,))
            cur.execute("DELETE FROM colaboradores WHERE obra_id = ?", (oid,))
        cur.execute("DELETE FROM obras WHERE empresa_id = ?", (empresa_id,))
        cur.execute("DELETE FROM usuarios WHERE empresa_id = ?", (empresa_id,))
        cur.execute("DELETE FROM audit_logs WHERE empresa_id = ?", (empresa_id,))
        cur.execute("DELETE FROM empresas WHERE id = ?", (empresa_id,))
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


# ==============================================================================
# OBRAS E USUÁRIOS
# ==============================================================================
def criar_obra(
    empresa_id: int,
    codigo: str,
    nome: str,
    cliente: str = "",
    cidade: str = "",
    responsavel: str = "Sistema",
) -> int:
    if not empresa_id:
        raise ValueError("Selecione uma empresa válida.")
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e nome da obra são obrigatórios.")
    conn = conectar()
    try:
        cur = conn.cursor()
        emp = cur.execute("SELECT id FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
        if not emp:
            raise ValueError("Empresa não encontrada.")

        cod_limpo = codigo.strip().upper()
        nome_limpo = nome.strip()
        dup = cur.execute(
            "SELECT id FROM obras WHERE empresa_id = ? AND codigo = ?",
            (empresa_id, cod_limpo),
        ).fetchone()
        if dup:
            raise ValueError(f"Já existe uma obra com o código '{cod_limpo}' nesta empresa.")

        cur.execute(
            """
            INSERT INTO obras (empresa_id, codigo, nome, cliente, cidade, status)
            VALUES (?, ?, ?, ?, ?, 'ATIVA')
            """,
            (empresa_id, cod_limpo, nome_limpo, cliente.strip(), cidade.strip()),
        )
        obra_id = cur.lastrowid
        conn.commit()
    finally:
        conn.close()

    registrar_auditoria(
        empresa_id=empresa_id,
        categoria="OBRA",
        acao="CRIADA",
        alvo=f"{cod_limpo} - {nome_limpo}",
        usuario_responsavel=responsavel,
        detalhes=f"Cliente: {cliente.strip() or '-'} | Cidade: {cidade.strip() or '-'}",
    )
    limpar_cache_dados()
    return obra_id


@_cache_leitura
def listar_obras(empresa_id: int | None = None):
    conn = conectar()
    try:
        if empresa_id is not None:
            rows = conn.execute(
                """
                SELECT o.*, e.nome AS empresa_nome
                FROM obras o
                LEFT JOIN empresas e ON o.empresa_id = e.id
                WHERE o.empresa_id = ? AND o.status = 'ATIVA'
                ORDER BY o.nome
                """,
                (empresa_id,),
            ).fetchall()
        else:
            rows = conn.execute(
                """
                SELECT o.*, e.nome AS empresa_nome
                FROM obras o
                LEFT JOIN empresas e ON o.empresa_id = e.id
                WHERE o.status = 'ATIVA'
                ORDER BY o.nome
                """
            ).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def excluir_obra(
    obra_id: int,
    responsavel: str = "Sistema",
    empresa_id_restrita: int | None = None,
) -> None:
    conn = conectar()
    try:
        cur = conn.cursor()
        obra_info = cur.execute("SELECT * FROM obras WHERE id = ?", (obra_id,)).fetchone()
        if not obra_info:
            raise ValueError("Obra não encontrada.")

        emp_id = obra_info["empresa_id"]
        if empresa_id_restrita is not None and int(emp_id) != int(empresa_id_restrita):
            raise ValueError("Sem permissão para excluir obra de outra empresa.")

        alvo_obra = f"{obra_info['codigo']} - {obra_info['nome']}"

        cur.execute("DELETE FROM movimentacoes_materiais WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM materiais WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM entregas_epi WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM movimentacoes_epi WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM funcao_epi WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM epis WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM equipamentos_quebrados WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM movimentacoes_equipamentos WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM equipamentos WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM colaboradores WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM usuarios WHERE obra_id = ?", (obra_id,))
        cur.execute("DELETE FROM obras WHERE id = ?", (obra_id,))
        conn.commit()
    finally:
        conn.close()

    registrar_auditoria(
        empresa_id=emp_id,
        categoria="OBRA",
        acao="EXCLUIDA",
        alvo=alvo_obra,
        usuario_responsavel=responsavel,
        detalhes="Obra e dados vinculados excluídos",
    )
    limpar_cache_dados()


def criar_usuario(
    nome: str,
    usuario: str,
    senha: str,
    perfil: str,
    obra_id: int | None = None,
    empresa_id: int | None = None,
    responsavel: str = "Sistema",
) -> int:
    if not nome.strip() or not usuario.strip() or not senha.strip():
        raise ValueError("Nome, login e senha são obrigatórios.")
    if perfil not in ("master", "obra"):
        raise ValueError("Perfil inválido. Use 'master' ou 'obra'.")
    if not empresa_id:
        raise ValueError("Todo usuário Master ou de Obra deve estar vinculado a uma empresa.")
    if perfil == "obra" and not obra_id:
        raise ValueError("Selecione a obra para o usuário de perfil Obra.")

    conn = conectar()
    try:
        cur = conn.cursor()
        emp = cur.execute("SELECT id FROM empresas WHERE id = ?", (empresa_id,)).fetchone()
        if not emp:
            raise ValueError("Empresa não encontrada.")

        login_limpo = usuario.strip().lower()
        nome_limpo = nome.strip()

        dup_user = cur.execute("SELECT id FROM usuarios WHERE usuario = ?", (login_limpo,)).fetchone()
        if dup_user:
            raise ValueError(f"O login '{login_limpo}' já está em uso. Escolha outro.")

        obra_desc = "Todas as Obras da Empresa"
        obra_id_final = None
        if perfil == "obra":
            ob = cur.execute(
                "SELECT id, empresa_id, codigo, nome FROM obras WHERE id = ?",
                (obra_id,),
            ).fetchone()
            if not ob:
                raise ValueError("Obra não encontrada.")
            if int(ob["empresa_id"]) != int(empresa_id):
                raise ValueError("A obra selecionada não pertence à mesma empresa.")
            obra_id_final = ob["id"]
            obra_desc = f"{ob['codigo']} - {ob['nome']}"

        cur.execute(
            """
            INSERT INTO usuarios (empresa_id, nome, usuario, senha_hash, perfil, obra_id, ativo)
            VALUES (?, ?, ?, ?, ?, ?, 1)
            """,
            (empresa_id, nome_limpo, login_limpo, gerar_hash_senha(senha), perfil, obra_id_final),
        )
        uid = cur.lastrowid
        conn.commit()
    finally:
        conn.close()

    registrar_auditoria(
        empresa_id=empresa_id,
        categoria="USUARIO",
        acao="CRIADO",
        alvo=f"{login_limpo} ({nome_limpo})",
        usuario_responsavel=responsavel,
        detalhes=f"Perfil: {perfil.upper()} | Obra: {obra_desc}",
    )
    limpar_cache_dados()
    return uid


def autenticar_usuario(usuario: str, senha: str) -> dict | None:
    if not usuario or not senha:
        return None
    conn = conectar()
    try:
        row = conn.execute(
            """
            SELECT u.*, e.nome AS empresa_nome, e.ativa AS empresa_ativa, o.nome AS obra_nome
            FROM usuarios u
            LEFT JOIN empresas e ON u.empresa_id = e.id
            LEFT JOIN obras o ON u.obra_id = o.id
            WHERE u.usuario = ? AND u.senha_hash = ?
            """,
            (usuario.strip().lower(), gerar_hash_senha(senha)),
        ).fetchone()
        if not row:
            return None
        user_dict = dict(row)
        if user_dict.get("ativo") == 0:
            raise ValueError("Este usuário está desativado.")
        if user_dict.get("perfil") != "super_admin":
            if not user_dict.get("empresa_id"):
                raise ValueError("Usuário sem empresa vinculada. Contate o administrador.")
            if user_dict.get("empresa_ativa") == 0:
                raise ValueError("O acesso desta empresa está bloqueado. Contate o administrador.")
        return user_dict
    finally:
        conn.close()


@_cache_leitura
def listar_usuarios(empresa_id: int | None = None):
    conn = conectar()
    try:
        query = """
            SELECT u.id, u.empresa_id, COALESCE(e.nome, 'Plataforma Global') AS empresa_nome,
                   u.nome, u.usuario, u.perfil, u.ativo,
                   COALESCE(o.nome, 'Todas as Obras da Empresa') AS obra_nome
            FROM usuarios u
            LEFT JOIN empresas e ON u.empresa_id = e.id
            LEFT JOIN obras o ON u.obra_id = o.id
        """
        params = []
        if empresa_id is not None:
            query += " WHERE u.empresa_id = ? AND u.perfil != 'super_admin'"
            params.append(empresa_id)
        query += " ORDER BY u.nome"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


def excluir_usuario(
    usuario_id: int,
    usuario_logado_id: int,
    responsavel: str = "Sistema",
    empresa_id_restrita: int | None = None,
) -> None:
    if usuario_id == usuario_logado_id:
        raise ValueError("Você não pode excluir seu próprio usuário logado.")
    conn = conectar()
    try:
        cur = conn.cursor()
        usr_info = cur.execute("SELECT * FROM usuarios WHERE id = ?", (usuario_id,)).fetchone()
        if not usr_info:
            raise ValueError("Usuário não encontrado.")
        if usr_info["perfil"] == "super_admin":
            raise ValueError("Não é permitido excluir um usuário Super Admin.")

        emp_id = usr_info["empresa_id"]
        if empresa_id_restrita is not None and (emp_id is None or int(emp_id) != int(empresa_id_restrita)):
            raise ValueError("Sem permissão para excluir usuário de outra empresa.")

        alvo_usr = f"{usr_info['usuario']} ({usr_info['nome']})"
        perfil_usr = usr_info["perfil"].upper()

        cur.execute("DELETE FROM usuarios WHERE id = ?", (usuario_id,))
        conn.commit()
    finally:
        conn.close()

    registrar_auditoria(
        empresa_id=emp_id,
        categoria="USUARIO",
        acao="EXCLUIDO",
        alvo=alvo_usr,
        usuario_responsavel=responsavel,
        detalhes=f"Perfil removido: {perfil_usr}",
    )
    limpar_cache_dados()


# ==============================================================================
# COLABORADORES
# ==============================================================================
def cadastrar_colaborador(
    obra_id: int,
    matricula: str,
    nome: str,
    funcao: str,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> int:
    if not matricula.strip() or not nome.strip() or not funcao.strip():
        raise ValueError("Matrícula, nome e função são obrigatórios.")
    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        cur = conn.cursor()
        mat_limpa = matricula.strip().upper()
        dup = cur.execute(
            "SELECT id FROM colaboradores WHERE obra_id = ? AND matricula = ?",
            (obra_id, mat_limpa),
        ).fetchone()
        if dup:
            raise ValueError(f"Já existe um colaborador com a matrícula '{mat_limpa}' nesta obra.")
        cur.execute(
            """
            INSERT INTO colaboradores (obra_id, matricula, nome, funcao, ativo)
            VALUES (?, ?, ?, ?, 1)
            """,
            (obra_id, mat_limpa, nome.strip(), funcao.strip()),
        )
        cid = cur.lastrowid
        conn.commit()
        limpar_cache_dados()
        return cid
    finally:
        conn.close()


@_cache_leitura
def editar_colaborador(
    colaborador_id: int,
    matricula: str,
    nome: str,
    funcao: str,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    if not matricula.strip() or not nome.strip() or not funcao.strip():
        raise ValueError("Matrícula, nome e função são obrigatórios.")
    conn = conectar()
    try:
        cur = conn.cursor()
        colab = cur.execute("SELECT * FROM colaboradores WHERE id = ?", (colaborador_id,)).fetchone()
        if not colab:
            raise ValueError("Colaborador não encontrado.")
        _validar_obra_empresa(conn, colab["obra_id"], empresa_id_restrita, obra_id_restrito)

        mat_limpa = matricula.strip().upper()
        dup = cur.execute(
            "SELECT id FROM colaboradores WHERE obra_id = ? AND matricula = ? AND id != ?",
            (colab["obra_id"], mat_limpa, colaborador_id),
        ).fetchone()
        if dup:
            raise ValueError(f"Já existe outro colaborador com a matrícula '{mat_limpa}' nesta obra.")

        cur.execute(
            """
            UPDATE colaboradores
            SET matricula = ?, nome = ?, funcao = ?
            WHERE id = ?
            """,
            (mat_limpa, nome.strip(), funcao.strip(), colaborador_id),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def excluir_colaborador(
    colaborador_id: int,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        cur = conn.cursor()
        colab = cur.execute("SELECT id, obra_id FROM colaboradores WHERE id = ?", (colaborador_id,)).fetchone()
        if not colab:
            raise ValueError("Colaborador não encontrado.")
        _validar_obra_empresa(conn, colab["obra_id"], empresa_id_restrita, obra_id_restrito)

        eq_em_uso = cur.execute(
            "SELECT id FROM movimentacoes_equipamentos WHERE colaborador_id = ? AND status = 'EM USO' LIMIT 1",
            (colaborador_id,),
        ).fetchone()
        if eq_em_uso:
            raise ValueError("Não é possível excluir: este colaborador possui equipamento(s) EM USO pendente(s) de devolução.")

        tem_hist_epi = cur.execute(
            "SELECT id FROM movimentacoes_epi WHERE colaborador_id = ? LIMIT 1",
            (colaborador_id,),
        ).fetchone()
        tem_ent_epi = cur.execute(
            "SELECT id FROM entregas_epi WHERE colaborador_id = ? LIMIT 1",
            (colaborador_id,),
        ).fetchone()
        tem_hist_eq = cur.execute(
            "SELECT id FROM movimentacoes_equipamentos WHERE colaborador_id = ? LIMIT 1",
            (colaborador_id,),
        ).fetchone()

        if tem_hist_epi or tem_ent_epi or tem_hist_eq:
            # Inativa o colaborador para preservar todo o histórico de EPIs e equipamentos
            cur.execute("UPDATE colaboradores SET ativo = 0 WHERE id = ?", (colaborador_id,))
        else:
            cur.execute("DELETE FROM colaboradores WHERE id = ?", (colaborador_id,))

        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def listar_colaboradores(obra_id: int | None = None, empresa_id: int | None = None):
    conn = conectar()
    try:
        query = """
            SELECT c.*, o.nome AS obra_nome
            FROM colaboradores c
            JOIN obras o ON c.obra_id = o.id
            WHERE c.ativo = 1
        """
        params = []
        if empresa_id is not None:
            query += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            query += " AND c.obra_id = ?"
            params.append(obra_id)
        query += " ORDER BY o.nome, c.nome"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ==============================================================================
# MATERIAIS E ALMOXARIFADO
# ==============================================================================
def cadastrar_material(
    obra_id: int,
    codigo: str,
    nome: str,
    categoria: str = "",
    unidade: str = "UN",
    quantidade_inicial: float = 0.0,
    estoque_minimo: float = 0.0,
    valor_unitario: float = 0.0,
    responsavel: str = "Sistema",
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> int:
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e nome/descrição do material são obrigatórios.")
    qtd_ini = max(0.0, float(quantidade_inicial or 0.0))
    est_min = max(0.0, float(estoque_minimo or 0.0))
    val_unit = max(0.0, float(valor_unitario or 0.0))
    unid_limpa = (unidade or "UN").strip().upper() or "UN"
    cod_limpo = codigo.strip().upper()

    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        cur = conn.cursor()
        dup = cur.execute(
            "SELECT id FROM materiais WHERE obra_id = ? AND codigo = ?",
            (obra_id, cod_limpo),
        ).fetchone()
        if dup:
            raise ValueError(f"Já existe um material com o código '{cod_limpo}' nesta obra.")

        cur.execute(
            """
            INSERT INTO materiais (obra_id, codigo, nome, categoria, unidade, quantidade_atual, estoque_minimo, valor_unitario)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (obra_id, cod_limpo, nome.strip(), (categoria or "").strip(), unid_limpa, qtd_ini, est_min, val_unit),
        )
        mat_id = cur.lastrowid
        if qtd_ini > 0:
            cur.execute(
                """
                INSERT INTO movimentacoes_materiais (obra_id, material_id, tipo, quantidade, valor_unitario, quantidade_anterior, quantidade_nova, responsavel, observacao)
                VALUES (?, ?, 'ENTRADA', ?, ?, 0, ?, ?, 'Saldo inicial cadastrado')
                """,
                (obra_id, mat_id, qtd_ini, val_unit, qtd_ini, responsavel),
            )
        conn.commit()
        limpar_cache_dados()
        return mat_id
    finally:
        conn.close()


def editar_material(
    material_id: int,
    codigo: str,
    nome: str,
    categoria: str = "",
    unidade: str = "UN",
    estoque_minimo: float = 0.0,
    valor_unitario: float = 0.0,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e nome/descrição do material são obrigatórios.")
    cod_limpo = codigo.strip().upper()
    nome_limpo = nome.strip()
    cat_limpa = (categoria or "").strip()
    unid_limpa = (unidade or "UN").strip().upper() or "UN"
    est_min = max(0.0, float(estoque_minimo or 0.0))
    val_unit = max(0.0, float(valor_unitario or 0.0))

    conn = conectar()
    try:
        cur = conn.cursor()
        mat = cur.execute("SELECT * FROM materiais WHERE id = ?", (material_id,)).fetchone()
        if not mat:
            raise ValueError("Material não encontrado.")
        _validar_obra_empresa(conn, mat["obra_id"], empresa_id_restrita, obra_id_restrito)

        dup = cur.execute(
            "SELECT id FROM materiais WHERE obra_id = ? AND codigo = ? AND id != ?",
            (mat["obra_id"], cod_limpo, material_id),
        ).fetchone()
        if dup:
            raise ValueError(f"Já existe outro material com o código '{cod_limpo}' nesta obra.")

        cur.execute(
            """
            UPDATE materiais
            SET codigo = ?,
                nome = ?,
                categoria = ?,
                unidade = ?,
                estoque_minimo = ?,
                valor_unitario = ?
            WHERE id = ?
            """,
            (cod_limpo, nome_limpo, cat_limpa, unid_limpa, est_min, val_unit, material_id),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def excluir_material(
    material_id: int,
    obra_id_restrito: int | None = None,
    empresa_id_restrita: int | None = None,
) -> None:
    conn = conectar()
    try:
        cur = conn.cursor()
        mat = cur.execute("SELECT id, obra_id FROM materiais WHERE id = ?", (material_id,)).fetchone()
        if not mat:
            raise ValueError("Material não encontrado.")
        _validar_obra_empresa(conn, mat["obra_id"], empresa_id_restrita, obra_id_restrito)

        cur.execute("DELETE FROM movimentacoes_materiais WHERE material_id = ?", (material_id,))
        cur.execute("DELETE FROM materiais WHERE id = ?", (material_id,))
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def movimentar_material(
    obra_id: int,
    material_id: int,
    tipo: str,
    quantidade: float,
    responsavel: str = "",
    observacao: str = "",
    valor_unitario: float | None = None,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        cur = conn.cursor()
        mat = cur.execute("SELECT * FROM materiais WHERE id = ? AND obra_id = ?", (material_id, obra_id)).fetchone()
        if not mat:
            raise ValueError("Material não encontrado nesta obra.")

        qtd_ant = float(mat["quantidade_atual"])
        v_unit = float(valor_unitario) if (valor_unitario is not None and valor_unitario > 0) else float(mat["valor_unitario"])

        if tipo == "ENTRADA":
            qtd_nova = qtd_ant + quantidade
            cur.execute(
                "UPDATE materiais SET quantidade_atual = ?, valor_unitario = ? WHERE id = ?",
                (qtd_nova, v_unit, material_id),
            )
        elif tipo == "SAIDA":
            if quantidade > qtd_ant:
                raise ValueError(f"Saldo insuficiente ({qtd_ant} {mat['unidade']}).")
            qtd_nova = qtd_ant - quantidade
            cur.execute("UPDATE materiais SET quantidade_atual = ? WHERE id = ?", (qtd_nova, material_id))
        else:
            qtd_nova = quantidade
            cur.execute("UPDATE materiais SET quantidade_atual = ? WHERE id = ?", (qtd_nova, material_id))

        cur.execute(
            """
            INSERT INTO movimentacoes_materiais (obra_id, material_id, tipo, quantidade, valor_unitario, quantidade_anterior, quantidade_nova, responsavel, observacao)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (obra_id, material_id, tipo, quantidade, v_unit, qtd_ant, qtd_nova, responsavel, observacao),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def ajustar_estoque_material(
    obra_id: int,
    material_id: int,
    quantidade_real: float,
    responsavel: str,
    motivo: str,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    if not motivo or not motivo.strip():
        raise ValueError("Informe o motivo do ajuste de inventário.")
    movimentar_material(
        obra_id=obra_id,
        material_id=material_id,
        tipo="AJUSTE",
        quantidade=quantidade_real,
        responsavel=responsavel,
        observacao=f"Ajuste de inventário: {motivo.strip()}",
        empresa_id_restrita=empresa_id_restrita,
        obra_id_restrito=obra_id_restrito,
    )


@_cache_leitura
def listar_materiais(obra_id: int | None = None, empresa_id: int | None = None):
    conn = conectar()
    try:
        query = """
            SELECT m.*, o.nome AS obra_nome, (m.quantidade_atual * m.valor_unitario) AS valor_total
            FROM materiais m
            JOIN obras o ON m.obra_id = o.id
            WHERE 1=1
        """
        params = []
        if empresa_id is not None:
            query += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            query += " AND m.obra_id = ?"
            params.append(obra_id)
        query += " ORDER BY o.nome, m.nome"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@_cache_leitura
def listar_movimentacoes_materiais(
    obra_id: int | None = None,
    data_ini: str | None = None,
    data_fim: str | None = None,
    tipo: str = "TODOS",
    empresa_id: int | None = None,
):
    conn = conectar()
    try:
        query = """
            SELECT mm.data_movimentacao AS Data, o.nome AS Obra, m.codigo AS Codigo, m.nome AS Material,
                   mm.tipo AS Tipo, mm.quantidade AS Quantidade, mm.valor_unitario AS Valor_Unitario,
                   mm.quantidade_anterior AS Saldo_Anterior, mm.quantidade_nova AS Saldo_Novo,
                   mm.responsavel AS Responsavel, mm.observacao AS Observacao
            FROM movimentacoes_materiais mm
            JOIN materiais m ON mm.material_id = m.id
            JOIN obras o ON mm.obra_id = o.id
            WHERE 1=1
        """
        params = []
        if empresa_id is not None:
            query += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            query += " AND mm.obra_id = ?"
            params.append(obra_id)
        if data_ini:
            query += " AND date(mm.data_movimentacao) >= date(?)"
            params.append(data_ini)
        if data_fim:
            query += " AND date(mm.data_movimentacao) <= date(?)"
            params.append(data_fim)
        if tipo and tipo != "TODOS":
            query += " AND mm.tipo = ?"
            params.append(tipo)
        query += " ORDER BY mm.id DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ==============================================================================
# EPIS E CONTROLE DE CA
# ==============================================================================
def cadastrar_epi(
    obra_id: int,
    codigo: str,
    nome: str,
    ca: str,
    validade_dias: int,
    quantidade_inicial: int,
    estoque_minimo: int,
    valor_unitario: float,
    responsavel: str = "Sistema",
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> int:
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e nome/descrição do EPI são obrigatórios.")
    cod_limpo = codigo.strip().upper()

    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        cur = conn.cursor()
        dup = cur.execute(
            "SELECT id FROM epis WHERE obra_id = ? AND codigo = ?",
            (obra_id, cod_limpo),
        ).fetchone()
        if dup:
            raise ValueError(f"Já existe um EPI com o código '{cod_limpo}' nesta obra.")

        cur.execute(
            """
            INSERT INTO epis (obra_id, codigo, nome, ca, validade_dias, quantidade_atual, estoque_minimo, valor_unitario)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """,
            (obra_id, cod_limpo, nome.strip(), (ca or "").strip(), validade_dias, quantidade_inicial, estoque_minimo, valor_unitario),
        )
        epi_id = cur.lastrowid
        if quantidade_inicial > 0:
            cur.execute(
                """
                INSERT INTO movimentacoes_epi (obra_id, epi_id, tipo, quantidade, valor_unitario, responsavel, observacao)
                VALUES (?, ?, 'ENTRADA', ?, ?, ?, 'Saldo inicial cadastrado')
                """,
                (obra_id, epi_id, quantidade_inicial, valor_unitario, responsavel),
            )
        conn.commit()
        limpar_cache_dados()
        return epi_id
    finally:
        conn.close()


def editar_epi(
    epi_id: int,
    codigo: str,
    nome: str,
    ca: str = "",
    validade_dias: int = 90,
    estoque_minimo: int = 0,
    valor_unitario: float = 0.0,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e nome/descrição do EPI são obrigatórios.")
    cod_limpo = codigo.strip().upper()
    nome_limpo = nome.strip()
    ca_limpo = (ca or "").strip()
    val_dias = max(1, int(validade_dias or 90))
    est_min = max(0, int(estoque_minimo or 0))
    val_unit = max(0.0, float(valor_unitario or 0.0))

    conn = conectar()
    try:
        cur = conn.cursor()
        epi = cur.execute("SELECT * FROM epis WHERE id = ?", (epi_id,)).fetchone()
        if not epi:
            raise ValueError("EPI não encontrado.")
        _validar_obra_empresa(conn, epi["obra_id"], empresa_id_restrita, obra_id_restrito)

        dup = cur.execute(
            "SELECT id FROM epis WHERE obra_id = ? AND codigo = ? AND id != ?",
            (epi["obra_id"], cod_limpo, epi_id),
        ).fetchone()
        if dup:
            raise ValueError(f"Já existe outro EPI com o código '{cod_limpo}' nesta obra.")

        cur.execute(
            """
            UPDATE epis
            SET codigo = ?,
                nome = ?,
                ca = ?,
                validade_dias = ?,
                estoque_minimo = ?,
                valor_unitario = ?
            WHERE id = ?
            """,
            (cod_limpo, nome_limpo, ca_limpo, val_dias, est_min, val_unit, epi_id),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def excluir_epi(
    epi_id: int,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        cur = conn.cursor()
        epi = cur.execute("SELECT id, obra_id FROM epis WHERE id = ?", (epi_id,)).fetchone()
        if not epi:
            raise ValueError("EPI não encontrado.")
        _validar_obra_empresa(conn, epi["obra_id"], empresa_id_restrita, obra_id_restrito)

        cur.execute("DELETE FROM entregas_epi WHERE epi_id = ?", (epi_id,))
        cur.execute("DELETE FROM movimentacoes_epi WHERE epi_id = ?", (epi_id,))
        cur.execute("DELETE FROM funcao_epi WHERE epi_id = ?", (epi_id,))
        cur.execute("DELETE FROM epis WHERE id = ?", (epi_id,))
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def entrada_estoque_epi(
    obra_id: int,
    epi_id: int,
    quantidade: int,
    responsavel: str,
    observacao: str = "",
    valor_unitario: float | None = None,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        cur = conn.cursor()
        epi = cur.execute("SELECT * FROM epis WHERE id = ? AND obra_id = ?", (epi_id, obra_id)).fetchone()
        if not epi:
            raise ValueError("EPI não encontrado nesta obra.")
        v_unit = float(valor_unitario) if (valor_unitario is not None and valor_unitario > 0) else float(epi["valor_unitario"])
        cur.execute(
            "UPDATE epis SET quantidade_atual = quantidade_atual + ?, valor_unitario = ? WHERE id = ?",
            (quantidade, v_unit, epi_id),
        )
        cur.execute(
            """
            INSERT INTO movimentacoes_epi (obra_id, epi_id, tipo, quantidade, valor_unitario, responsavel, observacao)
            VALUES (?, ?, 'ENTRADA', ?, ?, ?, ?)
            """,
            (obra_id, epi_id, quantidade, v_unit, responsavel, observacao),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def vincular_epi_funcao(
    obra_id: int,
    funcao: str,
    epi_id: int,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    if not funcao.strip():
        raise ValueError("Informe a função.")
    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        epi = conn.execute("SELECT id FROM epis WHERE id = ? AND obra_id = ?", (epi_id, obra_id)).fetchone()
        if not epi:
            raise ValueError("EPI não encontrado nesta obra.")
        conn.execute(
            "INSERT OR IGNORE INTO funcao_epi (obra_id, funcao, epi_id) VALUES (?, ?, ?)",
            (obra_id, funcao.strip(), epi_id),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def entregar_epi(
    obra_id: int,
    colaborador_id: int,
    epi_id: int,
    quantidade: int,
    data_entrega_iso: str,
    observacao: str = "",
    responsavel: str = "Almoxarife",
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        cur = conn.cursor()
        epi = cur.execute("SELECT * FROM epis WHERE id = ? AND obra_id = ?", (epi_id, obra_id)).fetchone()
        if not epi:
            raise ValueError("EPI não encontrado nesta obra.")
        colab = cur.execute("SELECT id FROM colaboradores WHERE id = ? AND obra_id = ?", (colaborador_id, obra_id)).fetchone()
        if not colab:
            raise ValueError("Colaborador não encontrado nesta obra.")
        if epi["quantidade_atual"] < quantidade:
            raise ValueError(f"Saldo insuficiente de EPI ({epi['quantidade_atual']} un).")

        dt_ent = date.fromisoformat(data_entrega_iso)
        dt_val = dt_ent + timedelta(days=int(epi["validade_dias"]))

        cur.execute("UPDATE epis SET quantidade_atual = quantidade_atual - ? WHERE id = ?", (quantidade, epi_id))
        cur.execute(
            """
            INSERT INTO entregas_epi (obra_id, colaborador_id, epi_id, quantidade, data_entrega, data_validade, observacao)
            VALUES (?, ?, ?, ?, ?, ?, ?)
            """,
            (obra_id, colaborador_id, epi_id, quantidade, dt_ent.isoformat(), dt_val.isoformat(), observacao),
        )
        cur.execute(
            """
            INSERT INTO movimentacoes_epi (obra_id, epi_id, colaborador_id, tipo, quantidade, valor_unitario, responsavel, observacao)
            VALUES (?, ?, ?, 'SAIDA', ?, ?, ?, ?)
            """,
            (obra_id, epi_id, colaborador_id, quantidade, epi["valor_unitario"], responsavel, observacao),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


@_cache_leitura
def listar_epis(obra_id: int | None = None, empresa_id: int | None = None):
    conn = conectar()
    try:
        query = """
            SELECT e.*, o.nome AS obra_nome, (e.quantidade_atual * e.valor_unitario) AS valor_total
            FROM epis e
            JOIN obras o ON e.obra_id = o.id
            WHERE 1=1
        """
        params = []
        if empresa_id is not None:
            query += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            query += " AND e.obra_id = ?"
            params.append(obra_id)
        query += " ORDER BY o.nome, e.nome"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@_cache_leitura
def listar_movimentacoes_epi(
    obra_id: int | None = None,
    data_ini: str | None = None,
    data_fim: str | None = None,
    tipo: str = "TODOS",
    empresa_id: int | None = None,
):
    conn = conectar()
    try:
        query = """
            SELECT me.data_movimentacao AS Data, o.nome AS Obra, e.codigo AS Codigo, e.nome AS EPI,
                   me.tipo AS Tipo, me.quantidade AS Quantidade, me.valor_unitario AS Valor_Unitario,
                   COALESCE(c.nome, '-') AS Colaborador, me.responsavel AS Responsavel, me.observacao AS Observacao
            FROM movimentacoes_epi me
            JOIN epis e ON me.epi_id = e.id
            JOIN obras o ON me.obra_id = o.id
            LEFT JOIN colaboradores c ON me.colaborador_id = c.id
            WHERE 1=1
        """
        params = []
        if empresa_id is not None:
            query += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            query += " AND me.obra_id = ?"
            params.append(obra_id)
        if data_ini:
            query += " AND date(me.data_movimentacao) >= date(?)"
            params.append(data_ini)
        if data_fim:
            query += " AND date(me.data_movimentacao) <= date(?)"
            params.append(data_fim)
        if tipo and tipo != "TODOS":
            query += " AND me.tipo = ?"
            params.append(tipo)
        query += " ORDER BY me.id DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ==============================================================================
# EQUIPAMENTOS E FERRAMENTAS (CAUTELAS + PRÓPRIO/ALUGADO + QUEBRADOS)
# ==============================================================================
def cadastrar_equipamento(
    obra_id: int,
    codigo: str,
    nome: str,
    categoria: str = "",
    quantidade_total: int = 0,
    valor_unitario: float = 0.0,
    eh_alugado: bool = False,
    locadora: str = "",
    previsao_devolucao: str = "",
    valor_locacao: float = 0.0,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> int:
    if not codigo.strip() or not nome.strip():
        raise ValueError("Código e nome/descrição do equipamento são obrigatórios.")
    qtd_tot = max(0, int(quantidade_total or 0))
    val_unit = max(0.0, float(valor_unitario or 0.0))
    val_loc = max(0.0, float(valor_locacao or 0.0)) if eh_alugado else 0.0
    cod_limpo = codigo.strip().upper()

    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        cur = conn.cursor()
        dup = cur.execute(
            "SELECT id FROM equipamentos WHERE obra_id = ? AND codigo = ?",
            (obra_id, cod_limpo),
        ).fetchone()
        if dup:
            raise ValueError(f"Já existe um equipamento com o código '{cod_limpo}' nesta obra.")

        cur.execute(
            """
            INSERT INTO equipamentos (
                obra_id, codigo, nome, categoria, quantidade_total, quantidade_disponivel,
                quantidade_quebrada, valor_unitario, eh_alugado, locadora, previsao_devolucao, valor_locacao
            )
            VALUES (?, ?, ?, ?, ?, ?, 0, ?, ?, ?, ?, ?)
            """,
            (
                obra_id,
                cod_limpo,
                nome.strip(),
                (categoria or "").strip(),
                qtd_tot,
                qtd_tot,
                val_unit,
                1 if eh_alugado else 0,
                (locadora or "").strip() if eh_alugado else "",
                (previsao_devolucao or "").strip() if eh_alugado else "",
                val_loc,
            ),
        )
        eq_id = cur.lastrowid
        conn.commit()
        limpar_cache_dados()
        return eq_id
    finally:
        conn.close()


def atualizar_valor_equipamento(
    equipamento_id: int,
    novo_valor: float,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        eq = conn.execute("SELECT obra_id FROM equipamentos WHERE id = ?", (equipamento_id,)).fetchone()
        if not eq:
            raise ValueError("Equipamento não encontrado.")
        _validar_obra_empresa(conn, eq["obra_id"], empresa_id_restrita, obra_id_restrito)
        conn.execute("UPDATE equipamentos SET valor_unitario = ? WHERE id = ?", (max(0.0, float(novo_valor or 0.0)), equipamento_id))
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def atualizar_dados_equipamento(
    equipamento_id: int,
    novo_valor: float,
    eh_alugado: bool,
    locadora: str = "",
    previsao_devolucao: str = "",
    valor_locacao: float = 0.0,
    nome: str | None = None,
    codigo: str | None = None,
    categoria: str | None = None,
    quantidade_total: int | None = None,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        cur = conn.cursor()
        eq = cur.execute("SELECT * FROM equipamentos WHERE id = ?", (equipamento_id,)).fetchone()
        if not eq:
            raise ValueError("Equipamento não encontrado.")
        _validar_obra_empresa(conn, eq["obra_id"], empresa_id_restrita, obra_id_restrito)

        nome_final = eq["nome"] if nome is None else nome.strip()
        cod_final = eq["codigo"] if codigo is None else codigo.strip().upper()
        cat_final = (eq["categoria"] or "") if categoria is None else categoria.strip()

        if not cod_final or not nome_final:
            raise ValueError("Código e nome/descrição do equipamento são obrigatórios.")

        dup = cur.execute(
            "SELECT id FROM equipamentos WHERE obra_id = ? AND codigo = ? AND id != ?",
            (eq["obra_id"], cod_final, equipamento_id),
        ).fetchone()
        if dup:
            raise ValueError(f"Já existe outro equipamento com o código '{cod_final}' nesta obra.")

        qtd_tot_atual = int(eq["quantidade_total"] or 0)
        qtd_disp_atual = int(eq["quantidade_disponivel"] or 0)
        qtd_queb_atual = int(eq["quantidade_quebrada"] or 0)
        qtd_em_uso = max(0, qtd_tot_atual - qtd_disp_atual - qtd_queb_atual)

        if quantidade_total is not None:
            novo_total = max(0, int(quantidade_total))
            minimo_permitido = qtd_em_uso + qtd_queb_atual
            if novo_total < minimo_permitido:
                raise ValueError(
                    f"Quantidade total ({novo_total}) não pode ser menor que a soma de unidades em uso ({qtd_em_uso}) + quebradas ({qtd_queb_atual})."
                )
            nova_disp = novo_total - minimo_permitido
        else:
            novo_total = qtd_tot_atual
            nova_disp = qtd_disp_atual

        cur.execute(
            """
            UPDATE equipamentos
            SET codigo = ?,
                nome = ?,
                categoria = ?,
                quantidade_total = ?,
                quantidade_disponivel = ?,
                valor_unitario = ?,
                eh_alugado = ?,
                locadora = ?,
                previsao_devolucao = ?,
                valor_locacao = ?
            WHERE id = ?
            """,
            (
                cod_final,
                nome_final,
                cat_final,
                novo_total,
                nova_disp,
                max(0.0, float(novo_valor or 0.0)),
                1 if eh_alugado else 0,
                (locadora or "").strip() if eh_alugado else "",
                (previsao_devolucao or "").strip() if eh_alugado else "",
                max(0.0, float(valor_locacao or 0.0)) if eh_alugado else 0.0,
                equipamento_id,
            ),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def excluir_equipamento(
    equipamento_id: int,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        cur = conn.cursor()
        eq = cur.execute("SELECT id, obra_id FROM equipamentos WHERE id = ?", (equipamento_id,)).fetchone()
        if not eq:
            raise ValueError("Equipamento não encontrado.")
        _validar_obra_empresa(conn, eq["obra_id"], empresa_id_restrita, obra_id_restrito)

        cur.execute("DELETE FROM equipamentos_quebrados WHERE equipamento_id = ?", (equipamento_id,))
        cur.execute("DELETE FROM movimentacoes_equipamentos WHERE equipamento_id = ?", (equipamento_id,))
        cur.execute("DELETE FROM equipamentos WHERE id = ?", (equipamento_id,))
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def entregar_equipamento(
    obra_id: int,
    equipamento_id: int,
    colaborador_id: int,
    quantidade: int,
    responsavel_entrega: str,
    observacao: str = "",
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        cur = conn.cursor()
        eq = cur.execute("SELECT * FROM equipamentos WHERE id = ? AND obra_id = ?", (equipamento_id, obra_id)).fetchone()
        if not eq:
            raise ValueError("Equipamento não encontrado nesta obra.")
        colab = cur.execute("SELECT id FROM colaboradores WHERE id = ? AND obra_id = ?", (colaborador_id, obra_id)).fetchone()
        if not colab:
            raise ValueError("Colaborador não encontrado nesta obra.")
        if eq["quantidade_disponivel"] < quantidade:
            raise ValueError(f"Apenas {eq['quantidade_disponivel']} unidade(s) disponível(is).")

        cur.execute(
            "UPDATE equipamentos SET quantidade_disponivel = quantidade_disponivel - ? WHERE id = ?",
            (quantidade, equipamento_id),
        )
        cur.execute(
            """
            INSERT INTO movimentacoes_equipamentos (obra_id, equipamento_id, colaborador_id, quantidade, data_entrega, status, responsavel_entrega, observacao)
            VALUES (?, ?, ?, ?, ?, 'EM USO', ?, ?)
            """,
            (obra_id, equipamento_id, colaborador_id, quantidade, datetime.now().strftime("%Y-%m-%d %H:%M"), responsavel_entrega, observacao),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def devolver_equipamento(
    mov_id: int,
    responsavel_devolucao: str,
    observacao_devolucao: str = "",
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        cur = conn.cursor()
        mov = cur.execute("SELECT * FROM movimentacoes_equipamentos WHERE id = ?", (mov_id,)).fetchone()
        if not mov or mov["status"] == "DEVOLVIDO":
            raise ValueError("Cautela já devolvida ou inválida.")
        _validar_obra_empresa(conn, mov["obra_id"], empresa_id_restrita, obra_id_restrito)

        obs_final = mov["observacao"] or ""
        if observacao_devolucao.strip():
            obs_final = f"{obs_final} | Devolução: {observacao_devolucao.strip()}".strip(" |")

        cur.execute(
            """
            UPDATE movimentacoes_equipamentos
            SET status = 'DEVOLVIDO', data_devolucao = ?, responsavel_devolucao = ?, observacao = ?
            WHERE id = ?
            """,
            (datetime.now().strftime("%Y-%m-%d %H:%M"), responsavel_devolucao, obs_final, mov_id),
        )
        cur.execute(
            "UPDATE equipamentos SET quantidade_disponivel = quantidade_disponivel + ? WHERE id = ?",
            (mov["quantidade"], mov["equipamento_id"]),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


def registrar_equipamento_quebrado(
    obra_id: int,
    equipamento_id: int,
    quantidade: int,
    motivo: str,
    registrado_por: str,
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> int:
    if quantidade <= 0:
        raise ValueError("A quantidade deve ser maior que zero.")

    conn = conectar()
    try:
        _validar_obra_empresa(conn, obra_id, empresa_id_restrita, obra_id_restrito)
        cur = conn.cursor()
        eq = cur.execute("SELECT * FROM equipamentos WHERE id = ? AND obra_id = ?", (equipamento_id, obra_id)).fetchone()
        if not eq:
            raise ValueError("Equipamento não encontrado nesta obra.")
        if int(eq["quantidade_disponivel"]) < quantidade:
            raise ValueError(f"Saldo disponível insuficiente ({eq['quantidade_disponivel']} un. disponível).")

        cur.execute(
            """
            UPDATE equipamentos
            SET quantidade_disponivel = quantidade_disponivel - ?,
                quantidade_quebrada = COALESCE(quantidade_quebrada, 0) + ?
            WHERE id = ?
            """,
            (quantidade, quantidade, equipamento_id),
        )
        agora = datetime.now().strftime("%Y-%m-%d %H:%M")
        cur.execute(
            """
            INSERT INTO equipamentos_quebrados (obra_id, equipamento_id, quantidade, motivo, status, registrado_por, data_ocorrencia)
            VALUES (?, ?, ?, ?, 'QUEBRADO', ?, ?)
            """,
            (obra_id, equipamento_id, quantidade, (motivo or "").strip(), registrado_por, agora),
        )
        q_id = cur.lastrowid
        conn.commit()
        limpar_cache_dados()
        return q_id
    finally:
        conn.close()


def retornar_equipamento_quebrado(
    quebra_id: int,
    resolvido_por: str,
    observacao_resolucao: str = "",
    empresa_id_restrita: int | None = None,
    obra_id_restrito: int | None = None,
) -> None:
    conn = conectar()
    try:
        cur = conn.cursor()
        reg = cur.execute("SELECT * FROM equipamentos_quebrados WHERE id = ?", (quebra_id,)).fetchone()
        if not reg or reg["status"] == "RETORNADO":
            raise ValueError("Registro de equipamento quebrado inválido ou já retornado.")
        _validar_obra_empresa(conn, reg["obra_id"], empresa_id_restrita, obra_id_restrito)

        qtd = int(reg["quantidade"])
        eq_id = reg["equipamento_id"]
        agora = datetime.now().strftime("%Y-%m-%d %H:%M")

        cur.execute(
            """
            UPDATE equipamentos_quebrados
            SET status = 'RETORNADO',
                resolvido_por = ?,
                data_resolucao = ?,
                observacao_resolucao = ?
            WHERE id = ?
            """,
            (resolvido_por, agora, (observacao_resolucao or "").strip(), quebra_id),
        )
        cur.execute(
            """
            UPDATE equipamentos
            SET quantidade_disponivel = quantidade_disponivel + ?,
                quantidade_quebrada = CASE
                    WHEN COALESCE(quantidade_quebrada, 0) >= ? THEN quantidade_quebrada - ?
                    ELSE 0
                END
            WHERE id = ?
            """,
            (qtd, qtd, qtd, eq_id),
        )
        conn.commit()
        limpar_cache_dados()
    finally:
        conn.close()


@_cache_leitura
def listar_equipamentos_quebrados(
    obra_id: int | None = None,
    status: str = "TODOS",
    empresa_id: int | None = None,
):
    conn = conectar()
    try:
        query = """
            SELECT q.id,
                   o.nome AS obra_nome,
                   eq.codigo AS equipamento_codigo,
                   eq.nome AS equipamento_nome,
                   CASE WHEN COALESCE(eq.eh_alugado, 0) = 1 THEN 'ALUGADO' ELSE 'PRÓPRIO' END AS propriedade,
                   q.quantidade,
                   q.motivo,
                   q.status,
                   q.registrado_por,
                   q.data_ocorrencia,
                   q.resolvido_por,
                   q.data_resolucao,
                   q.observacao_resolucao
            FROM equipamentos_quebrados q
            JOIN equipamentos eq ON q.equipamento_id = eq.id
            JOIN obras o ON q.obra_id = o.id
            WHERE 1=1
        """
        params = []
        if empresa_id is not None:
            query += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            query += " AND q.obra_id = ?"
            params.append(obra_id)
        if status and status != "TODOS":
            query += " AND q.status = ?"
            params.append(status)
        query += " ORDER BY q.id DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@_cache_leitura
def listar_equipamentos(obra_id: int | None = None, empresa_id: int | None = None):
    conn = conectar()
    try:
        query = """
            SELECT eq.*,
                   o.nome AS obra_nome,
                   COALESCE(eq.quantidade_quebrada, 0) AS quantidade_quebrada_safe,
                   CASE
                       WHEN (eq.quantidade_total - eq.quantidade_disponivel - COALESCE(eq.quantidade_quebrada, 0)) > 0
                       THEN (eq.quantidade_total - eq.quantidade_disponivel - COALESCE(eq.quantidade_quebrada, 0))
                       ELSE 0
                   END AS quantidade_em_uso,
                   CASE WHEN COALESCE(eq.eh_alugado, 0) = 1 THEN 'ALUGADO' ELSE 'PRÓPRIO' END AS propriedade,
                   (eq.quantidade_total * eq.valor_unitario) AS valor_total
            FROM equipamentos eq
            JOIN obras o ON eq.obra_id = o.id
            WHERE 1=1
        """
        params = []
        if empresa_id is not None:
            query += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            query += " AND eq.obra_id = ?"
            params.append(obra_id)
        query += " ORDER BY o.nome, eq.nome"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


@_cache_leitura
def listar_movimentacoes_equipamentos(
    obra_id: int | None = None,
    status: str = "TODOS",
    empresa_id: int | None = None,
):
    conn = conectar()
    try:
        query = """
            SELECT me.id,
                   o.nome AS obra_nome,
                   eq.codigo AS equipamento_codigo,
                   eq.nome AS equipamento_nome,
                   CASE WHEN COALESCE(eq.eh_alugado, 0) = 1 THEN 'ALUGADO' ELSE 'PRÓPRIO' END AS propriedade,
                   c.matricula,
                   c.nome AS colaborador_nome,
                   me.quantidade,
                   me.data_entrega,
                   me.data_devolucao,
                   me.status,
                   me.responsavel_entrega,
                   me.responsavel_devolucao,
                   me.observacao
            FROM movimentacoes_equipamentos me
            JOIN equipamentos eq ON me.equipamento_id = eq.id
            JOIN colaboradores c ON me.colaborador_id = c.id
            JOIN obras o ON me.obra_id = o.id
            WHERE 1=1
        """
        params = []
        if empresa_id is not None:
            query += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            query += " AND me.obra_id = ?"
            params.append(obra_id)
        if status and status != "TODOS":
            query += " AND me.status = ?"
            params.append(status)
        query += " ORDER BY me.id DESC"
        rows = conn.execute(query, params).fetchall()
        return [dict(r) for r in rows]
    finally:
        conn.close()


# ==============================================================================
# ALERTAS E RESUMO FINANCEIRO / CUSTOS E PATRIMÔNIO
# ==============================================================================
@_cache_leitura
def obter_alertas(obra_id: int | None = None, empresa_id: int | None = None) -> dict:
    conn = conectar()
    try:
        filtro = "WHERE 1=1"
        params = []
        if empresa_id is not None:
            filtro += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            filtro += " AND o.id = ?"
            params.append(obra_id)

        mat_crit = conn.execute(
            f"""
            SELECT o.nome AS Obra, m.codigo AS Codigo, m.nome AS Material,
                   m.quantidade_atual AS Atual, m.estoque_minimo AS Minimo, m.unidade AS Unidade
            FROM materiais m
            JOIN obras o ON m.obra_id = o.id
            {filtro} AND m.quantidade_atual <= m.estoque_minimo
            ORDER BY o.nome, m.nome
            """,
            params,
        ).fetchall()

        hoje = date.today().isoformat()
        limite_7d = (date.today() + timedelta(days=7)).isoformat()

        epis_venc = conn.execute(
            f"""
            SELECT o.nome AS Obra, c.matricula AS Matricula, c.nome AS Colaborador,
                   e.nome AS EPI, e.ca AS CA, ent.data_validade AS Validade, 'VENCIDO' AS Status
            FROM entregas_epi ent
            JOIN colaboradores c ON ent.colaborador_id = c.id
            JOIN epis e ON ent.epi_id = e.id
            JOIN obras o ON ent.obra_id = o.id
            {filtro} AND date(ent.data_validade) < date(?)
            ORDER BY ent.data_validade ASC
            """,
            params + [hoje],
        ).fetchall()

        epis_avencer = conn.execute(
            f"""
            SELECT o.nome AS Obra, c.matricula AS Matricula, c.nome AS Colaborador,
                   e.nome AS EPI, e.ca AS CA, ent.data_validade AS Validade, 'A VENCER (7D)' AS Status
            FROM entregas_epi ent
            JOIN colaboradores c ON ent.colaborador_id = c.id
            JOIN epis e ON ent.epi_id = e.id
            JOIN obras o ON ent.obra_id = o.id
            {filtro} AND date(ent.data_validade) >= date(?) AND date(ent.data_validade) <= date(?)
            ORDER BY ent.data_validade ASC
            """,
            params + [hoje, limite_7d],
        ).fetchall()

        sem_epi = conn.execute(
            f"""
            SELECT o.nome AS Obra, c.matricula AS Matricula, c.nome AS Colaborador,
                   c.funcao AS Funcao, e.nome AS EPI_Obrigatorio
            FROM colaboradores c
            JOIN obras o ON c.obra_id = o.id
            JOIN funcao_epi fe ON fe.obra_id = c.obra_id AND LOWER(TRIM(fe.funcao)) = LOWER(TRIM(c.funcao))
            JOIN epis e ON fe.epi_id = e.id
            {filtro} AND c.ativo = 1
              AND NOT EXISTS (
                  SELECT 1 FROM entregas_epi ent
                  WHERE ent.colaborador_id = c.id AND ent.epi_id = e.id AND date(ent.data_validade) >= date(?)
              )
            ORDER BY o.nome, c.nome
            """,
            params + [hoje],
        ).fetchall()

        return {
            "materiais_criticos": [dict(r) for r in mat_crit],
            "epis_vencidos": [dict(r) for r in epis_venc],
            "epis_a_vencer": [dict(r) for r in epis_avencer],
            "sem_epi_obrigatorio": [dict(r) for r in sem_epi],
        }
    finally:
        conn.close()


@_cache_leitura
def resumo_financeiro_completo(obra_id: int | None = None, empresa_id: int | None = None) -> dict:
    mats = listar_materiais(obra_id, empresa_id=empresa_id)
    epis = listar_epis(obra_id, empresa_id=empresa_id)
    eqps = listar_equipamentos(obra_id, empresa_id=empresa_id)

    mat_atual = sum(float(m["valor_total"] or 0) for m in mats)
    epi_atual = sum(float(e["valor_total"] or 0) for e in epis)
    eqp_atual = sum(float(q["valor_total"] or 0) for q in eqps)
    total_atual = mat_atual + epi_atual + eqp_atual

    conn = conectar()
    try:
        filtro = "WHERE 1=1"
        params = []
        if empresa_id is not None:
            filtro += " AND o.empresa_id = ?"
            params.append(empresa_id)
        if obra_id is not None:
            filtro += " AND o.id = ?"
            params.append(obra_id)

        mat_ent_por_obra = {}
        for r in conn.execute(
            f"""
            SELECT mm.obra_id, COALESCE(SUM(mm.quantidade * mm.valor_unitario), 0) AS total
            FROM movimentacoes_materiais mm
            JOIN obras o ON mm.obra_id = o.id
            {filtro} AND mm.tipo = 'ENTRADA'
            GROUP BY mm.obra_id
            """,
            params,
        ).fetchall():
            mat_ent_por_obra[r["obra_id"]] = float(r["total"] or 0)

        epi_ent_por_obra = {}
        for r in conn.execute(
            f"""
            SELECT me.obra_id, COALESCE(SUM(me.quantidade * me.valor_unitario), 0) AS total
            FROM movimentacoes_epi me
            JOIN obras o ON me.obra_id = o.id
            {filtro} AND me.tipo = 'ENTRADA'
            GROUP BY me.obra_id
            """,
            params,
        ).fetchall():
            epi_ent_por_obra[r["obra_id"]] = float(r["total"] or 0)
    finally:
        conn.close()

    mat_ent = sum(mat_ent_por_obra.values())
    epi_ent = sum(epi_ent_por_obra.values())
    eqp_ent = eqp_atual
    total_entradas_geral = mat_ent + epi_ent + eqp_ent

    obras = listar_obras(empresa_id)
    if obra_id is not None:
        obras = [o for o in obras if o["id"] == obra_id]

    consolidado = []
    for o in obras:
        oid = o["id"]
        m_o = sum(float(m["valor_total"] or 0) for m in mats if m["obra_id"] == oid)
        e_o = sum(float(e["valor_total"] or 0) for e in epis if e["obra_id"] == oid)
        q_o = sum(float(q["valor_total"] or 0) for q in eqps if q["obra_id"] == oid)
        me_o = mat_ent_por_obra.get(oid, 0.0)
        ee_o = epi_ent_por_obra.get(oid, 0.0)
        consolidado.append({
            "obra": f"{o['codigo']} - {o['nome']}",
            "mat_atual": round(m_o, 2),
            "epi_atual": round(e_o, 2),
            "eqp_atual": round(q_o, 2),
            "total_atual": round(m_o + e_o + q_o, 2),
            "mat_ent": round(me_o, 2),
            "epi_ent": round(ee_o, 2),
            "eqp_ent": round(q_o, 2),
            "total_ent": round(me_o + ee_o + q_o, 2),
        })

    for m in mats:
        m["peso_percentual"] = (float(m["valor_total"] or 0) / mat_atual * 100.0) if mat_atual > 0 else 0.0
    mats_rank = sorted(mats, key=lambda x: float(x["valor_total"] or 0), reverse=True)

    for e in epis:
        e["peso_percentual"] = (float(e["valor_total"] or 0) / epi_atual * 100.0) if epi_atual > 0 else 0.0
    epis_rank = sorted(epis, key=lambda x: float(x["valor_total"] or 0), reverse=True)

    for q in eqps:
        q["peso_percentual"] = (float(q["valor_total"] or 0) / eqp_atual * 100.0) if eqp_atual > 0 else 0.0
    eqps_rank = sorted(eqps, key=lambda x: float(x["valor_total"] or 0), reverse=True)

    return {
        "materiais_atual": mat_atual,
        "epis_atual": epi_atual,
        "equipamentos_atual": eqp_atual,
        "total_atual": total_atual,
        "materiais_entradas": mat_ent,
        "epis_entradas": epi_ent,
        "equipamentos_entradas": eqp_ent,
        "total_entradas_geral": total_entradas_geral,
        "consolidado_obras": consolidado,
        "materiais_ranking": mats_rank,
        "epis_ranking": epis_rank,
        "equipamentos_ranking": eqps_rank,
    }
