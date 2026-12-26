"""Kafka with aiokafka. Import-checked only; NOT RUN (needs a broker on localhost:9092)."""
import asyncio

from aiokafka import AIOKafkaConsumer, AIOKafkaProducer


async def produce(receipt_id, text):
    producer = AIOKafkaProducer(bootstrap_servers="localhost:9092", enable_idempotence=True)
    await producer.start()
    try:
        await producer.send_and_wait("receipts", text.encode(), key=receipt_id.encode())
    finally:
        await producer.stop()


async def consume(handle):
    consumer = AIOKafkaConsumer("receipts", bootstrap_servers="localhost:9092",
                                group_id="extractors", enable_auto_commit=False)
    await consumer.start()
    try:
        async for msg in consumer:
            await handle(msg.key.decode(), msg.value.decode())   # must be safe to run twice
            await consumer.commit()                              # commit only after the work
    finally:
        await consumer.stop()
