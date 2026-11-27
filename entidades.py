from dataclasses import dataclass

@dataclass
class Obra:
    codigo: str
    nome: str
    localidade: str
    ativa: int = 1

@dataclass
class Colaborador:
    matricula: str
    obra_codigo: str
    nome: str
    setor: str
    funcao: str
    data_admissao: str
    situacao: str = "ativo"

@dataclass
class MaterialObra:
    obra_codigo: str
    codigo: str
    descricao: str
    unidade: str
    estoque_minimo: float
    saldo: float = 0.0

@dataclass
class EpiObra:
    obra_codigo: str
    codigo: str
    descricao: str
    ca: str
    prazo_troca_dias: int
    quantidade_disponivel: int = 0
