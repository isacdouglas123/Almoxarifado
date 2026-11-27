import csv
import io
from datetime import datetime, timedelta
from conexao import conectar
from entidades import Obra, Colaborador, MaterialObra, EpiObra
from seed import gerar_hash_senha

class ErroRegraNegocio(Exception):
    pass

def autenticar_usuario(username: str, senha: str) -> dict:
    if not username.strip() or not senha.strip():
        raise ErroRegraNegocio("Informe usuário e senha.")
    conn = conectar()
    row = conn.execute("""
        SELECT u.id, u.username, u.senha_hash, u.sal, u.perfil, u.obra_codigo, u.ativo,
               o.nome AS obra_nome
        FROM usuarios u
        LEFT JOIN obras o ON u.obra_codigo = o.codigo
        WHERE u.username = ?
    """, (username.strip(),)).fetchone()
    conn.close()
    if not row or not row["ativo"]:
        raise ErroRegraNegocio("Usuário não encontrado ou inativo.")
    h, _ = gerar_hash_senha(senha.strip(), row["sal"])
    if h != row["senha_hash"]:
        raise ErroRegraNegocio("Senha incorreta.")
    return {
        "id": row["id"],
        "username": row["username"],
        "perfil": row["perfil"],
        "obra_codigo": row["obra_codigo"],
        "obra_nome": row["obra_nome"] or "Acesso Master — Todas as Obras"
    }

def listar_obras(apenas_ativas: bool = True) -> list:
    conn = conectar()
    sql = "SELECT * FROM obras" + (" WHERE ativa = 1" if apenas_ativas else "") + " ORDER BY codigo"
    rows = conn.execute(sql).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def cadastrar_obra(o: Obra):
    if not o.codigo.strip() or not o.nome.strip() or not o.localidade.strip():
        raise ErroRegraNegocio("Preencha Código, Nome e Localidade da Obra.")
    conn = conectar()
    try:
        conn.execute(
            "INSERT INTO obras (codigo, nome, localidade, ativa) VALUES (?, ?, ?, 1)",
            (o.codigo.strip().upper(), o.nome.strip(), o.localidade.strip())
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise ErroRegraNegocio(f"Erro ao cadastrar obra: {e}")
    finally:
        conn.close()

def cadastrar_usuario_sistema(username: str, senha: str, perfil: str, obra_codigo: str = None):
    if not username.strip() or not senha.strip():
        raise ErroRegraNegocio("Usuário e senha são obrigatórios.")
    if perfil == "obra" and not obra_codigo:
        raise ErroRegraNegocio("Selecione a obra vinculada a este login.")
    conn = conectar()
    try:
        h, s = gerar_hash_senha(senha.strip())
        conn.execute(
            "INSERT INTO usuarios (username, senha_hash, sal, perfil, obra_codigo, ativo) VALUES (?, ?, ?, ?, ?, 1)",
            (username.strip(), h, s, perfil, obra_codigo if perfil == "obra" else None)
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise ErroRegraNegocio(f"Erro ao criar login: {e}")
    finally:
        conn.close()

def cadastrar_colaborador(c: Colaborador):
    if not c.matricula.strip() or not c.nome.strip() or not c.funcao.strip() or not c.obra_codigo:
        raise ErroRegraNegocio("Obra, Matrícula, Nome e Função são obrigatórios.")
    conn = conectar()
    try:
        conn.execute(
            "INSERT INTO colaboradores (matricula, obra_codigo, nome, setor, funcao, data_admissao, situacao) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (c.matricula.strip().upper(), c.obra_codigo, c.nome.strip(), c.setor.strip(), c.funcao.strip(), c.data_admissao, c.situacao)
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise ErroRegraNegocio(f"Erro ao cadastrar colaborador: {e}")
    finally:
        conn.close()

def alterar_situacao_colaborador(matricula: str, obra_codigo_restrita: str = None) -> str:
    matricula = matricula.strip().upper()
    conn = conectar()
    try:
        row = conn.execute("SELECT obra_codigo, situacao FROM colaboradores WHERE matricula = ?", (matricula,)).fetchone()
        if not row:
            raise ErroRegraNegocio("Colaborador não encontrado.")
        if obra_codigo_restrita and row["obra_codigo"] != obra_codigo_restrita:
            raise ErroRegraNegocio("Acesso negado: este colaborador não pertence a esta obra.")
        nova_situacao = "inativo" if row["situacao"] == "ativo" else "ativo"
        conn.execute("UPDATE colaboradores SET situacao = ? WHERE matricula = ?", (nova_situacao, matricula))
        conn.commit()
        return nova_situacao
    except ErroRegraNegocio:
        conn.rollback()
        raise
    finally:
        conn.close()

def cadastrar_material_obra(m: MaterialObra):
    if not m.obra_codigo:
        raise ErroRegraNegocio("Selecione uma obra específica para cadastrar o material.")
    if not m.codigo.strip() or not m.descricao.strip() or not m.unidade.strip():
        raise ErroRegraNegocio("Preencha Código, Descrição e Unidade do material.")
    if m.estoque_minimo < 0 or m.saldo < 0:
        raise ErroRegraNegocio("Saldo e estoque mínimo não podem ser negativos.")
    conn = conectar()
    try:
        cod = m.codigo.strip().upper()
        conn.execute(
            "INSERT INTO materiais (obra_codigo, codigo, descricao, unidade, estoque_minimo, saldo) VALUES (?, ?, ?, ?, ?, ?)",
            (m.obra_codigo, cod, m.descricao.strip(), m.unidade.strip(), m.estoque_minimo, m.saldo)
        )
        conn.commit()
    except Exception as e:
        conn.rollback()
        raise ErroRegraNegocio(f"Erro ao cadastrar material (verifique se o código já existe nesta obra): {e}")
    finally:
        conn.close()

def excluir_material_obra(obra_codigo: str, codigo: str):
    if not obra_codigo:
        raise ErroRegraNegocio("Selecione uma obra específica para excluir o material.")
    codigo = codigo.strip().upper()
    conn = conectar()
    try:
        row = conn.execute("SELECT codigo FROM materiais WHERE obra_codigo = ? AND codigo = ?", (obra_codigo, codigo)).fetchone()
        if not row:
            raise ErroRegraNegocio("Material não encontrado nesta obra.")
        conn.execute("DELETE FROM movimentacoes_materiais WHERE obra_codigo = ? AND material_codigo = ?", (obra_codigo, codigo))
        conn.execute("DELETE FROM materiais WHERE obra_codigo = ? AND codigo = ?", (obra_codigo, codigo))
        conn.commit()
    except ErroRegraNegocio:
        conn.rollback()
        raise
    except Exception as e:
        conn.rollback()
        raise ErroRegraNegocio(f"Erro ao excluir material: {e}")
    finally:
        conn.close()

def registrar_movimentacao_material(obra_codigo: str, codigo: str, tipo: str, qtd: float, usuario: str,
                                    matricula: str = None, finalidade: str = None, autorizador: str = None):
    if not obra_codigo:
        raise ErroRegraNegocio("Selecione uma obra específica para movimentar estoque.")
    codigo = codigo.strip().upper()
    if qtd <= 0:
        raise ErroRegraNegocio("Quantidade deve ser maior que zero.")
    conn = conectar()
    try:
        mat = conn.execute(
            "SELECT saldo FROM materiais WHERE obra_codigo = ? AND codigo = ?",
            (obra_codigo, codigo)
        ).fetchone()
        if not mat:
            raise ErroRegraNegocio("Material não encontrado nesta obra.")
        saldo_atual = mat["saldo"]

        if tipo == "SAIDA":
            if not matricula or not finalidade or not autorizador:
                raise ErroRegraNegocio("Para SAÍDA, informe Matrícula, Finalidade e Autorizador.")
            col = conn.execute(
                "SELECT situacao, obra_codigo FROM colaboradores WHERE matricula = ?",
                (matricula.strip().upper(),)
            ).fetchone()
            if not col or col["obra_codigo"] != obra_codigo:
                raise ErroRegraNegocio("Colaborador não encontrado nesta obra.")
            if col["situacao"] != "ativo":
                raise ErroRegraNegocio("Colaborador está INATIVO.")
            if saldo_atual < qtd:
                raise ErroRegraNegocio(f"Saldo insuficiente! Disponível: {saldo_atual}")
            novo_saldo = saldo_atual - qtd
        else:
            novo_saldo = saldo_atual + qtd

        conn.execute(
            "UPDATE materiais SET saldo = ? WHERE obra_codigo = ? AND codigo = ?",
            (novo_saldo, obra_codigo, codigo)
        )
        conn.execute("""
            INSERT INTO movimentacoes_materiais
            (obra_codigo, material_codigo, tipo, quantidade, data_hora, usuario_responsavel, matricula_colaborador, finalidade, autorizador)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (obra_codigo, codigo, tipo, qtd, datetime.now().strftime("%Y-%m-%d %H:%M:%S"), usuario,
              matricula.strip().upper() if matricula else None, finalidade, autorizador))
        conn.commit()
    except ErroRegraNegocio:
        conn.rollback()
        raise
    finally:
        conn.close()

def cadastrar_epi_obra(e: EpiObra):
    if not e.obra_codigo:
        raise ErroRegraNegocio("Selecione uma obra específica.")
    if not e.codigo.strip() or not e.descricao.strip() or not e.ca.strip():
        raise ErroRegraNegocio("Preencha Código, Descrição e CA do EPI.")
    conn = conectar()
    try:
        cod = e.codigo.strip().upper()
        conn.execute(
            "INSERT INTO epis (obra_codigo, codigo, descricao, ca, prazo_troca_dias, quantidade_disponivel) VALUES (?, ?, ?, ?, ?, ?)",
            (e.obra_codigo, cod, e.descricao.strip(), e.ca.strip(), e.prazo_troca_dias, e.quantidade_disponivel)
        )
        conn.commit()
    except Exception as err:
        conn.rollback()
        raise ErroRegraNegocio(f"Erro ao cadastrar EPI: {err}")
    finally:
        conn.close()

def registrar_entrada_epi(obra_codigo: str, codigo: str, qtd: int):
    if not obra_codigo:
        raise ErroRegraNegocio("Selecione uma obra específica.")
    codigo = codigo.strip().upper()
    if qtd <= 0:
        raise ErroRegraNegocio("Quantidade deve ser maior que zero.")
    conn = conectar()
    try:
        est = conn.execute(
            "SELECT quantidade_disponivel FROM epis WHERE obra_codigo = ? AND codigo = ?",
            (obra_codigo, codigo)
        ).fetchone()
        if not est:
            raise ErroRegraNegocio("EPI não encontrado nesta obra.")
        conn.execute(
            "UPDATE epis SET quantidade_disponivel = quantidade_disponivel + ? WHERE obra_codigo = ? AND codigo = ?",
            (qtd, obra_codigo, codigo)
        )
        conn.commit()
    except ErroRegraNegocio:
        conn.rollback()
        raise
    finally:
        conn.close()

def associar_funcao_epi(obra_codigo: str, funcao: str, epi_codigo: str):
    if not obra_codigo:
        raise ErroRegraNegocio("Selecione uma obra específica.")
    conn = conectar()
    try:
        conn.execute(
            "INSERT OR IGNORE INTO funcao_epi (obra_codigo, funcao, epi_codigo) VALUES (?, ?, ?)",
            (obra_codigo, funcao.strip(), epi_codigo.strip().upper())
        )
        conn.commit()
    finally:
        conn.close()

def registrar_entrega_epi(obra_codigo: str, matricula: str, epi_codigo: str, qtd: int, usuario: str):
    if not obra_codigo:
        raise ErroRegraNegocio("Selecione uma obra específica.")
    matricula = matricula.strip().upper()
    epi_codigo = epi_codigo.strip().upper()
    if qtd <= 0:
        raise ErroRegraNegocio("Quantidade deve ser maior que zero.")
    conn = conectar()
    try:
        col = conn.execute("SELECT situacao, obra_codigo FROM colaboradores WHERE matricula = ?", (matricula,)).fetchone()
        if not col or col["obra_codigo"] != obra_codigo:
            raise ErroRegraNegocio("Colaborador não encontrado nesta obra.")
        if col["situacao"] != "ativo":
            raise ErroRegraNegocio("Colaborador está INATIVO.")

        epi = conn.execute(
            "SELECT prazo_troca_dias, quantidade_disponivel FROM epis WHERE obra_codigo = ? AND codigo = ?",
            (obra_codigo, epi_codigo)
        ).fetchone()
        if not epi:
            raise ErroRegraNegocio("EPI não encontrado nesta obra.")
        if epi["quantidade_disponivel"] < qtd:
            raise ErroRegraNegocio(f"Estoque de EPI insuficiente! Disponível: {epi['quantidade_disponivel']}")

        hoje = datetime.now()
        data_troca = (hoje + timedelta(days=epi["prazo_troca_dias"])).strftime("%Y-%m-%d")

        conn.execute(
            "UPDATE epis SET quantidade_disponivel = quantidade_disponivel - ? WHERE obra_codigo = ? AND codigo = ?",
            (qtd, obra_codigo, epi_codigo)
        )
        conn.execute("""
            INSERT INTO entregas_epi (obra_codigo, matricula_colaborador, epi_codigo, quantidade, data_entrega, data_prevista_troca, usuario_responsavel)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (obra_codigo, matricula, epi_codigo, qtd, hoje.strftime("%Y-%m-%d"), data_troca, usuario))
        conn.commit()
    except ErroRegraNegocio:
        conn.rollback()
        raise
    finally:
        conn.close()

def verificar_alertas_estoque(obra_codigo: str = None) -> list:
    conn = conectar()
    if obra_codigo:
        rows = conn.execute("""
            SELECT obra_codigo, codigo, descricao, unidade, saldo, estoque_minimo
            FROM materiais WHERE obra_codigo = ? AND saldo < estoque_minimo
            ORDER BY codigo
        """, (obra_codigo,)).fetchall()
    else:
        rows = conn.execute("""
            SELECT obra_codigo, codigo, descricao, unidade, saldo, estoque_minimo
            FROM materiais WHERE saldo < estoque_minimo
            ORDER BY obra_codigo, codigo
        """).fetchall()
    conn.close()
    return [dict(r) for r in rows]

def avaliar_alertas_epi(obra_codigo: str = None) -> list:
    conn = conectar()
    base_sql = """
        SELECT en.id, en.obra_codigo, en.matricula_colaborador AS matricula, col.nome AS colaborador,
               ep.descricao AS epi, ep.ca, en.data_prevista_troca AS data_troca
        FROM entregas_epi en
        JOIN colaboradores col ON en.matricula_colaborador = col.matricula
        JOIN epis ep ON en.obra_codigo = ep.obra_codigo AND en.epi_codigo = ep.codigo
    """
    if obra_codigo:
        rows = conn.execute(base_sql + " WHERE en.obra_codigo = ? ORDER BY en.data_prevista_troca ASC", (obra_codigo,)).fetchall()
    else:
        rows = conn.execute(base_sql + " ORDER BY en.obra_codigo, en.data_prevista_troca ASC").fetchall()
    conn.close()

    hoje = datetime.now().date()
    resultado = []
    for r in rows:
        dt_troca = datetime.strptime(r["data_troca"], "%Y-%m-%d").date()
        dias = (dt_troca - hoje).days
        if dias < 0:
            status = "VENCIDO"
        elif dias <= 15:
            status = "PRÓXIMO DO VENCIMENTO"
        else:
            status = "REGULAR"
        resultado.append({
            "id": r["id"], "obra_codigo": r["obra_codigo"], "matricula": r["matricula"],
            "colaborador": r["colaborador"], "epi": r["epi"], "ca": r["ca"],
            "data_troca": r["data_troca"], "dias_restantes": dias, "status": status
        })
    return resultado

def verificar_pendencias_epi(obra_codigo: str, matricula: str) -> dict:
    matricula = matricula.strip().upper()
    conn = conectar()
    col = conn.execute("SELECT obra_codigo, nome, funcao, situacao FROM colaboradores WHERE matricula = ?", (matricula,)).fetchone()
    if not col or (obra_codigo and col["obra_codigo"] != obra_codigo):
        conn.close()
        raise ErroRegraNegocio("Colaborador não encontrado nesta obra.")
    obrigatorios = [
        r["epi_codigo"] for r in conn.execute(
            "SELECT epi_codigo FROM funcao_epi WHERE obra_codigo = ? AND funcao = ?",
            (col["obra_codigo"], col["funcao"])
        )
    ]
    hoje = datetime.now().strftime("%Y-%m-%d")
    ativos = [r["epi_codigo"] for r in conn.execute(
        "SELECT epi_codigo FROM entregas_epi WHERE obra_codigo = ? AND matricula_colaborador = ? AND data_prevista_troca >= ?",
        (col["obra_codigo"], matricula, hoje)
    )]
    conn.close()
    pendentes = [epi for epi in obrigatorios if epi not in ativos]
    return {"obra_codigo": col["obra_codigo"], "nome": col["nome"], "funcao": col["funcao"], "situacao": col["situacao"], "pendentes": pendentes}

def gerar_csv_memoria(dados: list) -> bytes:
    if not dados:
        return b""
    output = io.StringIO()
    writer = csv.DictWriter(output, fieldnames=dados[0].keys(), delimiter=";")
    writer.writeheader()
    writer.writerows(dados)
    return output.getvalue().encode("utf-8-sig")
