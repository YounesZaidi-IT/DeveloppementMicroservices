
import enum
from datetime import date

from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class StatutLocation(str, enum.Enum):
    CREATED = "CREATED"
    RESERVED = "RESERVED"
    PAID = "PAID"
    CANCELLED = "CANCELLED"


class Base(DeclarativeBase):
    pass


class Location(Base):
    __tablename__ = "locations"

    id: Mapped[int] = mapped_column(primary_key=True)
    vehicule_id: Mapped[int]
    date_debut: Mapped[date]
    date_fin: Mapped[date]
    tarif_par_jour: Mapped[float]
    prix_total: Mapped[float]

    statut: Mapped[str] = mapped_column(
        default=StatutLocation.CREATED.value
    )

    email: Mapped[str] = mapped_column(
        server_default="client@demo.shop"
    )

    user_id: Mapped[int] = mapped_column(
        server_default="0"
    )
