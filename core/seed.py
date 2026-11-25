from sqlmodel import Session, select

from core.models import Programa, RegraTransferencia

PROGRAMAS = [
    ("Livelo", "banco"),
    ("Azul Fidelidade", "companhia"),
    ("LATAM Pass", "companhia"),
    ("Smiles", "companhia"),
    ("Iberia Plus", "companhia"),
    ("Qatar Privilege Club", "companhia"),
]
# Livelo -> destino: pontos no destino por ponto Livelo
PARIDADES_LIVELO = {
    "Azul Fidelidade": 1.0,
    "LATAM Pass": 1.0,
    "Smiles": 1.0,
    "Iberia Plus": 1 / 3.5,
    "Qatar Privilege Club": 1 / 3,
}


def seed(session: Session) -> None:
    """Idempotente: só insere se não houver nenhum programa."""
    if session.exec(select(Programa)).first():
        return
    progs = {nome: Programa(nome=nome, tipo=tipo) for nome, tipo in PROGRAMAS}
    session.add_all(progs.values())
    session.flush()
    session.add_all(
        RegraTransferencia(origem_id=progs["Livelo"].id, destino_id=progs[d].id, paridade=p)
        for d, p in PARIDADES_LIVELO.items()
    )
    session.commit()
