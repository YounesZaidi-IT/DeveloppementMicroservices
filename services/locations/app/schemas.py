
from datetime import date

from pydantic import BaseModel, ConfigDict, Field


class LocationCreate(BaseModel):
    vehicule_id: int = Field(gt=0)
    date_debut: date
    date_fin: date
    email: str = Field(min_length=3, max_length=255)


class LocationRead(LocationCreate):
    id: int
    tarif_par_jour: float
    prix_total: float
    statut: str

    model_config = ConfigDict(from_attributes=True)
