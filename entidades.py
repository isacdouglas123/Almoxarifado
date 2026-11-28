from dataclasses import dataclass
from typing import Optional


@dataclass
class Obra:
    id: Optional[int]
    codigo: str
    nome: str
    cliente: str = ""
    cidade: str = ""
    status: str = "ATIVA"


@dataclass
class Colaborador:
    id: Optional[int]
    obra_id: int
    matricula: str
    nome: str
    funcao: str
    ativo: int = 1


@dataclass
class MaterialObra:
    id: Optional[int]
    obra_id: int
    codigo: str
    nome: str
    categoria: str
    unidade: str
    quantidade_atual: float
    estoque_minimo: float
    valor_unitario: float = 0.0


@dataclass
class EpiObra:
    id: Optional[int]
    obra_id: int
    codigo: str
    nome: str
    ca: str
    validade_dias: int
    quantidade_atual: int
    estoque_minimo: int
    valor_unitario: float = 0.0


@dataclass
class EquipamentoObra:
    id: Optional[int]
    obra_id: int
    codigo: str
    nome: str
    categoria: str
    quantidade_total: int
    quantidade_disponivel: int
    valor_unitario: float = 0.0
