
import json
import os
import uuid

import aio_pika


RABBITMQ_URL = os.getenv("RABBITMQ_URL", "amqp://guest:guest@rabbitmq/")


async def publier(routing_key: str, payload: dict):
    connexion = await aio_pika.connect(RABBITMQ_URL, timeout=2)

    async with connexion:
        canal = await connexion.channel()

        exchange = await canal.declare_exchange(
            "events",
            aio_pika.ExchangeType.TOPIC,
            durable=False,
        )

        message = aio_pika.Message(
            body=json.dumps({
                "message_id": str(uuid.uuid4()),
                **payload,
            }).encode(),
            content_type="application/json",
            delivery_mode=aio_pika.DeliveryMode.PERSISTENT,
        )

        await exchange.publish(message, routing_key=routing_key)
