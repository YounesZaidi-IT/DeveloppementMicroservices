
import asyncio
import contextlib
import json
import logging
import os

import aio_pika

from app.events.publisher import publier


logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("paiement")

arret = asyncio.Event()

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq/")
SEUIL_REFUS = float(os.getenv("SEUIL_REFUS", "1000"))


async def traiter(message: aio_pika.abc.AbstractIncomingMessage) -> None:
    async with message.process(requeue=True):
        evenement = json.loads(message.body)

        location_id = evenement["location_id"]
        total = float(evenement["total"])

        accepte = total <= SEUIL_REFUS

        logger.info(
            "Paiement location %s (total=%s) : %s",
            location_id,
            total,
            "ACCEPTÉ" if accepte else "REFUSÉ",
        )

        await publier(
            "payment.processed" if accepte else "payment.failed",
            {"location_id": location_id},
        )


async def consommer() -> None:
    while not arret.is_set():
        try:
            connexion = await aio_pika.connect(RABBITMQ_URL)

            async with connexion:
                canal = await connexion.channel()

                exchange = await canal.declare_exchange(
                    "events",
                    aio_pika.ExchangeType.TOPIC,
                    durable=False,
                )

                file = await canal.declare_queue(
                    "paiement",
                    durable=True,
                )

                await file.bind(exchange, routing_key="vehicle.reserved")

                logger.info("Consumer paiement connecté à RabbitMQ")

                await file.consume(traiter)

                while not arret.is_set() and not connexion.is_closed:
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(arret.wait(), timeout=5)

        except asyncio.CancelledError:
            return
        except Exception as exc:
            logger.warning(
                "RabbitMQ indisponible : %s",
                exc,
            )

            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(arret.wait(), timeout=5)
