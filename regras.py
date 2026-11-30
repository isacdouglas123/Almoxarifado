from datetime import datetime
from sqlalchemy import Column, Integer, String, Float, Boolean, DateTime, ForeignKey, Text
from sqlalchemy.orm import relationship
from conexao import Base


class Empresa(Base):
    __tablename__ = "empresas"

    id = Column(Integer, primary_key=True, index=True)
    nome = Column(String(150), nullable=False)
    cnpj = Column(String(30), nullable=True)
    plano = Column(String(50), default="Pro")
    email_contato = Column(String(150), nullable=True)
    ativa = Column(Boolean, default=True)
    criado_em = Column(DateTime, default=datetime.now)


class Obra(Base):
    __tablename__ = "obras"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=False)
    codigo = Column(String(50), nullable=False)
    nome = Column(String(150), nullable=False)
    cliente = Column(String(150), nullable=True)
    cidade_uf = Column(String(100), nullable=True)
    ativa = Column(Boolean, default=True)
    criado_em = Column(DateTime, default=datetime.now)


class Usuario(Base):
    __tablename__ = "usuarios"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=True)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=True)
    nome = Column(String(150), nullable=False)
    login = Column(String(80), unique=True, nullable=False, index=True)
    senha = Column(String(120), nullable=False)
    perfil = Column(String(30), nullable=False)  # super_admin, master, obra
    ativo = Column(Boolean, default=True)
    criado_em = Column(DateTime, default=datetime.now)


class Colaborador(Base):
    __tablename__ = "colaboradores"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=False)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    matricula = Column(String(50), nullable=False)
    nome = Column(String(150), nullable=False)
    funcao = Column(String(100), nullable=True)
    ativo = Column(Boolean, default=True)


class Material(Base):
    __tablename__ = "materiais"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=False)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    codigo = Column(String(50), nullable=False)
    nome = Column(String(150), nullable=False)
    unidade = Column(String(20), default="UN")
    estoque_atual = Column(Float, default=0.0)
    estoque_minimo = Column(Float, default=0.0)
    valor_unitario = Column(Float, default=0.0)


class MovimentacaoMaterial(Base):
    __tablename__ = "movimentacoes_materiais"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=False)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    material_id = Column(Integer, ForeignKey("materiais.id"), nullable=False)
    tipo = Column(String(20), nullable=False)  # ENTRADA / SAIDA
    quantidade = Column(Float, nullable=False)
    valor_unitario = Column(Float, default=0.0)
    responsavel = Column(String(120), nullable=True)
    observacao = Column(String(255), nullable=True)
    data_hora = Column(DateTime, default=datetime.now)


class EPI(Base):
    __tablename__ = "epis"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=False)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    codigo = Column(String(50), nullable=False)
    nome = Column(String(150), nullable=False)
    ca = Column(String(50), nullable=True)
    validade_ca = Column(String(30), nullable=True)
    estoque_atual = Column(Integer, default=0)
    estoque_minimo = Column(Integer, default=0)
    valor_unitario = Column(Float, default=0.0)


class EntregaEPI(Base):
    __tablename__ = "entregas_epis"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=False)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    epi_id = Column(Integer, ForeignKey("epis.id"), nullable=False)
    colaborador_id = Column(Integer, ForeignKey("colaboradores.id"), nullable=False)
    quantidade = Column(Integer, default=1)
    responsavel_entrega = Column(String(120), nullable=True)
    observacao = Column(String(255), nullable=True)
    data_hora = Column(DateTime, default=datetime.now)


class Equipamento(Base):
    __tablename__ = "equipamentos"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=False)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    codigo = Column(String(50), nullable=False)
    nome = Column(String(150), nullable=False)
    categoria = Column(String(100), nullable=True)
    qtd_total = Column(Integer, default=1)
    qtd_disponivel = Column(Integer, default=1)
    valor_unitario = Column(Float, default=0.0)
    # Novos campos solicitados:
    status_operacional = Column(String(30), default="EM FUNCIONAMENTO")  # EM FUNCIONAMENTO | QUEBRADO
    tipo_posse = Column(String(20), default="PROPRIO")  # PROPRIO | ALUGADO
    empresa_locadora = Column(String(120), nullable=True)


class CautelaEquipamento(Base):
    __tablename__ = "cautelas_equipamentos"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, ForeignKey("empresas.id"), nullable=False)
    obra_id = Column(Integer, ForeignKey("obras.id"), nullable=False)
    equipamento_id = Column(Integer, ForeignKey("equipamentos.id"), nullable=False)
    colaborador_id = Column(Integer, ForeignKey("colaboradores.id"), nullable=False)
    quantidade = Column(Integer, default=1)
    status = Column(String(30), default="EM USO")  # EM USO | DEVOLVIDO
    responsavel_entrega = Column(String(120), nullable=True)
    responsavel_devolucao = Column(String(120), nullable=True)
    observacao = Column(String(255), nullable=True)
    data_entrega = Column(DateTime, default=datetime.now)
    data_devolucao = Column(DateTime, nullable=True)


class HistoricoAuditoria(Base):
    """Log imutável de criação e exclusão de Obras e Usuários (visível para dev e master)."""
    __tablename__ = "historico_auditoria"

    id = Column(Integer, primary_key=True, index=True)
    empresa_id = Column(Integer, nullable=True)
    empresa_nome = Column(String(150), nullable=True)
    data_hora = Column(DateTime, default=datetime.now)
    ator_id = Column(Integer, nullable=True)
    ator_nome = Column(String(150), nullable=False)
    ator_perfil = Column(String(30), nullable=False)
    entidade = Column(String(30), nullable=False)  # OBRA | USUARIO | EMPRESA
    acao = Column(String(30), nullable=False)      # CRIACAO | EXCLUSAO
    alvo_identificador = Column(String(100), nullable=True)
    alvo_nome = Column(String(150), nullable=False)
    detalhes = Column(Text, nullable=True)


def registrar_auditoria(
    db,
    empresa_id,
    empresa_nome,
    ator_id,
    ator_nome,
    ator_perfil,
    entidade,
    acao,
    alvo_identificador,
    alvo_nome,
    detalhes="",
):
    log = HistoricoAuditoria(
        empresa_id=empresa_id,
        empresa_nome=empresa_nome or "Plataforma Global",
        data_hora=datetime.now(),
        ator_id=ator_id,
        ator_nome=ator_nome,
        ator_perfil=ator_perfil,
        entidade=entidade,
        acao=acao,
        alvo_identificador=alvo_identificador,
        alvo_nome=alvo_nome,
        detalhes=detalhes,
    )
    db.add(log)
