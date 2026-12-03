
from datetime import date

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Vehicule(Base):
    __tablename__ = "vehicules"

    id: Mapped[int] = mapped_column(primary_key=True)
    modele: Mapped[str]
    tarif_par_jour: Mapped[float]
    places: Mapped[int]


class ReservationVehicule(Base):
    __tablename__ = "reservations_vehicules"

    id: Mapped[int] = mapped_column(primary_key=True)
    location_id: Mapped[int] = mapped_column(unique=True)
    vehicule_id: Mapped[int]
    date_debut: Mapped[date]
    date_fin: Mapped[date]
    statut: Mapped[str] = mapped_column(default="RESERVED")
