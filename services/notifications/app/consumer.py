
import asyncio
import contextlib
import json
import logging
import os

import aio_pika

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
logger = logging.getLogger("notifications")

RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq/")

arret = asyncio.Event()
_messages_traites: set[str] = set()


async def traiter(message: aio_pika.abc.AbstractIncomingMessage) -> None:
    async with message.process():
        evenement = json.loads(message.body)
        message_id = evenement["message_id"]

        if message_id in _messages_traites:
            logger.info("message déjà traité : %s", message_id)
            return

        logger.info(
            "notification envoyée : location %s -> %s",
            evenement["location_id"],
            evenement["email"],
        )

        _messages_traites.add(message_id)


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
                    "notifications",
                    durable=True,
                )

                await file.bind(exchange, routing_key="location.*")

                logger.info("connecté à RabbitMQ, en attente de messages…")

                await file.consume(traiter)

                while not arret.is_set() and not connexion.is_closed:
                    with contextlib.suppress(asyncio.TimeoutError):
                        await asyncio.wait_for(arret.wait(), timeout=5)

        except asyncio.CancelledError:
            return
        except Exception as exc:
            logger.warning(
                "RabbitMQ injoignable (%s), nouvel essai dans 5 s",
                exc,
            )
            with contextlib.suppress(asyncio.TimeoutError):
                await asyncio.wait_for(arret.wait(), timeout=5)
