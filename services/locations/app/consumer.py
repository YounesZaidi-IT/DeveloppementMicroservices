
import asyncio
import contextlib
import json
import logging
import os

import aio_pika

from app.db import SessionLocal
from app.events.publisher import publier
from app.models import Location, StatutLocation


logger = logging.getLogger("locations")
RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq/")
arret = asyncio.Event()


async def traiter(message: aio_pika.abc.AbstractIncomingMessage):
    async with message.process(requeue=True):
        evenement = json.loads(message.body)
        location_id = evenement["location_id"]
        evenement_type = message.routing_key

        async with SessionLocal() as session:
            location = await session.get(Location, location_id)

            if not location:
                logger.warning("Location %s introuvable", location_id)
                return

            if evenement_type == "vehicle.reserved":
                if location.statut == StatutLocation.CREATED.value:
                    location.statut = StatutLocation.RESERVED.value

            elif evenement_type == "vehicle.rejected":
                if location.statut == StatutLocation.CREATED.value:
                    location.statut = StatutLocation.CANCELLED.value

            elif evenement_type == "payment.processed":
                if location.statut == StatutLocation.RESERVED.value:
                    location.statut = StatutLocation.PAID.value

            elif evenement_type == "payment.failed":
                if location.statut == StatutLocation.RESERVED.value:
                    location.statut = StatutLocation.CANCELLED.value

            await session.commit()

            logger.info(
                "Location %s : statut %s",
                location.id,
                location.statut,
            )

        # Compensation après un paiement refusé
        if evenement_type == "payment.failed":
            await publier(
                "vehicle.release",
                {"location_id": location_id},
            )

            logger.info(
                "Compensation demandée : location %s",
                location_id,
            )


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
                    "statuts-locations",
                    durable=True,
                )

                await file.bind(exchange, routing_key="vehicle.reserved")
                await file.bind(exchange, routing_key="vehicle.rejected")
                await file.bind(exchange, routing_key="payment.processed")
                await file.bind(exchange, routing_key="payment.failed")

                await file.consume(traiter)

                logger.info("Consumer locations connecté à RabbitMQ")

                while not arret.is_set() and not connexion.is_closed:
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(arret.wait(), timeout=5)

        except asyncio.CancelledError:
            return
        except Exception as exc:
            logger.warning("RabbitMQ : %s", exc)
            await asyncio.sleep(5)
