from datetime import date, datetime


from pydantic import NaiveDatetime
from sqlmodel import Field, SQLModel

TIPOS_PROGRAMA = ("banco", "companhia")
ORIGENS_MILHEIRO = ("compra direta", "pontos+dinheiro", "cartão", "outro")


class Programa(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    nome: str = Field(unique=True)
    tipo: str  # TIPOS_PROGRAMA
    clube_ativo: bool = False
    observacoes: str = ""


class Saldo(SQLModel, table=True):
    """O registro mais recente por programa é o saldo atual; os anteriores são histórico."""

    id: int | None = Field(default=None, primary_key=True)
    programa_id: int = Field(foreign_key="programa.id", index=True)
    pontos: int
    validade: date | None = None
    registrado_em: NaiveDatetime = Field(default_factory=datetime.now)


class RegraTransferencia(SQLModel, table=True):
    __tablename__ = "regra_transferencia"
    id: int | None = Field(default=None, primary_key=True)
    origem_id: int = Field(foreign_key="programa.id")
    destino_id: int = Field(foreign_key="programa.id")
    paridade: float  # pontos no destino por ponto de origem (3,5:1 -> 1/3.5)
    minimo: int = 0
    multiplo: int = 1


class Promocao(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    origem_id: int = Field(foreign_key="programa.id")
    destino_id: int = Field(foreign_key="programa.id")
    bonus_pct: float
    bonus_pct_clube: float | None = None
    inicio: date
    fim: date
    validade_bonus_meses: int | None = None
    limite_bonus: int | None = None
    link: str = ""
    observacoes: str = ""


class CustoMilheiro(SQLModel, table=True):
    __tablename__ = "custo_milheiro"
    id: int | None = Field(default=None, primary_key=True)
    programa_id: int = Field(foreign_key="programa.id", index=True)
    valor_centavos: int
    origem: str = "compra direta"  # ORIGENS_MILHEIRO
    data: date = Field(default_factory=date.today)


class Cotacao(SQLModel, table=True):
    id: int | None = Field(default=None, primary_key=True)
    data_pesquisa: date = Field(default_factory=date.today)
    origem: str  # IATA
    destino: str  # IATA
    data_ida: date
    data_volta: date | None = None
    companhia: str = ""
    programa_id: int | None = Field(default=None, foreign_key="programa.id")  # None = dinheiro
    pontos: int | None = None
    taxas_centavos: int = 0
    preco_dinheiro_centavos: int | None = None
    passageiros: int = 1
    bagagem: bool = False
    link: str = ""
    notas: str = ""
