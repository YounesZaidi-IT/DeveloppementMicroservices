
import asyncio
import contextlib
import json
import logging
import os
from datetime import date

import aio_pika
from sqlalchemy import select

from app.db import SessionLocal
from app.events.publisher import publier
from app.models import ReservationVehicule, Vehicule


logger = logging.getLogger("vehicules")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq/")
arret = asyncio.Event()


async def traiter(message: aio_pika.abc.AbstractIncomingMessage):
    async with message.process(requeue=True):
        evenement = json.loads(message.body)
        location_id = evenement["location_id"]

        # Compensation : libérer le véhicule
        if message.routing_key == "vehicle.release":
            async with SessionLocal() as session:
                reservation = await session.scalar(
                    select(ReservationVehicule).where(
                        ReservationVehicule.location_id == location_id
                    )
                )

                if not reservation:
                    logger.info("Réservation %s introuvable", location_id)
                    return

                if reservation.statut == "CANCELLED":
                    logger.info("Réservation %s déjà libérée", location_id)
                    return

                reservation.statut = "CANCELLED"
                await session.commit()

                logger.info("Véhicule libéré : location %s", location_id)
            return

        # Réserver le véhicule
        if message.routing_key == "location.created":
            vehicule_id = evenement["vehicule_id"]
            debut = date.fromisoformat(evenement["date_debut"])
            fin = date.fromisoformat(evenement["date_fin"])

            async with SessionLocal() as session:
                reservation = await session.scalar(
                    select(ReservationVehicule).where(
                        ReservationVehicule.location_id == location_id
                    )
                )

                if reservation:
                    logger.info("Location %s déjà traitée", location_id)
                    return

                vehicule = await session.get(Vehicule, vehicule_id)

                conflit = await session.scalar(
                    select(ReservationVehicule).where(
                        ReservationVehicule.vehicule_id == vehicule_id,
                        ReservationVehicule.statut.in_(["RESERVED", "PAID"]),
                        ReservationVehicule.date_debut < fin,
                        ReservationVehicule.date_fin > debut,
                    )
                )

                if not vehicule or conflit:
                    await publier(
                        "vehicle.rejected",
                        {"location_id": location_id},
                    )
                    logger.info("Réservation refusée : %s", location_id)
                    return

                reservation = ReservationVehicule(
                    location_id=location_id,
                    vehicule_id=vehicule_id,
                    date_debut=debut,
                    date_fin=fin,
                    statut="RESERVED",
                )

                session.add(reservation)
                await session.commit()

            await publier(
                "vehicle.reserved",
                {
                    "location_id": location_id,
                    "total": evenement["total"],
                },
            )

            logger.info("Véhicule réservé : location %s", location_id)


async def consommer():
    while not arret.is_set():
        try:
            connexion = await aio_pika.connect(RABBITMQ_URL)

            async with connexion:
                canal = await connexion.channel()
                await canal.set_qos(prefetch_count=1)

                exchange = await canal.declare_exchange(
                    "events",
                    aio_pika.ExchangeType.TOPIC,
                    durable=False,
                )

                file = await canal.declare_queue(
                    "reservations-vehicules",
                    durable=True,
                )

                await file.bind(exchange, routing_key="location.created")
                await file.bind(exchange, routing_key="vehicle.release")

                await file.consume(traiter)

                logger.info("Consumer vehicules connecté à RabbitMQ")

                while not arret.is_set() and not connexion.is_closed:
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(arret.wait(), timeout=5)

        except asyncio.CancelledError:
            return
        except Exception as exc:
            logger.warning("RabbitMQ : %s", exc)
            await asyncio.sleep(5)
