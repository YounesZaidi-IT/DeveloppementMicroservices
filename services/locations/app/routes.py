
import logging

import httpx
import pybreaker

from fastapi import APIRouter, HTTPException
from sqlalchemy import select

from app.clients.vehicules import get_vehicule
from app.db import SessionLocal
from app.events.publisher import publier
from app.models import Location
from app.schemas import LocationCreate, LocationRead


logger = logging.getLogger(__name__)
router = APIRouter(prefix="/locations", tags=["locations"])


@router.get("", response_model=list[LocationRead])
async def lister():
    async with SessionLocal() as session:
        result = await session.execute(select(Location))
        return result.scalars().all()


@router.get("/{location_id}", response_model=LocationRead)
async def consulter(location_id: int):
    async with SessionLocal() as session:
        location = await session.get(Location, location_id)

        if not location:
            raise HTTPException(
                status_code=404,
                detail="Location introuvable",
            )

        return location


@router.post("", response_model=LocationRead, status_code=201)
async def creer(location: LocationCreate):
    try:
        vehicule = await get_vehicule(location.vehicule_id)
    except (httpx.HTTPError, pybreaker.CircuitBreakerError):
        raise HTTPException(
            status_code=503,
            detail="Service vehicules momentanément indisponible",
        )

    if not vehicule:
        raise HTTPException(
            status_code=422,
            detail="Véhicule introuvable",
        )

    if location.date_fin <= location.date_debut:
        raise HTTPException(
            status_code=422,
            detail="La date de fin doit être supérieure à la date de début",
        )

    nb_jours = (location.date_fin - location.date_debut).days
    tarif_par_jour = vehicule["tarif_par_jour"]
    prix_total = nb_jours * tarif_par_jour

    async with SessionLocal() as session:
        nouvelle_location = Location(
            vehicule_id=location.vehicule_id,
            date_debut=location.date_debut,
            date_fin=location.date_fin,
            tarif_par_jour=tarif_par_jour,
            prix_total=prix_total,
            email=location.email,
        )

        session.add(nouvelle_location)
        await session.commit()
        await session.refresh(nouvelle_location)

        try:

            await publier(
                "location.created",
                {
                    "location_id": nouvelle_location.id,
                    "vehicule_id": nouvelle_location.vehicule_id,
                    "date_debut": nouvelle_location.date_debut.isoformat(),
                    "date_fin": nouvelle_location.date_fin.isoformat(),
                    "total": nouvelle_location.prix_total,
                    "email": nouvelle_location.email,
                },
            )
        except Exception as e:
            logger.warning("RabbitMQ indisponible : %s", e)

        return nouvelle_location
