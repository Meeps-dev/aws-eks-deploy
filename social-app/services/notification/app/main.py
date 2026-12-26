"""Notification service entrypoint."""

import asyncio
import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.consumers.sqs import SQSConsumer
from app.routers import health, notifications
from app.senders.factory import get_sender

settings = get_settings()

logging.basicConfig(
    level=logging.DEBUG if settings.debug else logging.INFO,
    format="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    sender = get_sender()

    logger.info(
        "starting %s (%s) — email provider: %s",
        settings.service_name,
        settings.environment,
        sender.name,
    )

    stop = asyncio.Event()
    task: asyncio.Task | None = None

    app.state.sqs_consumer_task = None

    if settings.notification_mode == "sqs":
        assert settings.sqs_queue_url is not None

        consumer = SQSConsumer(
            queue_url=settings.sqs_queue_url,
            region=settings.aws_region,
            sender=sender,
        )

        task = asyncio.create_task(
            consumer.run(stop),
            name="notification-sqs-consumer",
        )

        app.state.sqs_consumer_task = task
        logger.info("SQS consumer task started")

    try:
        yield
    finally:
        if task is not None:
            logger.info("Stopping SQS consumer")
            stop.set()

            try:
                await task
            finally:
                app.state.sqs_consumer_task = None

        logger.info("stopping %s", settings.service_name)


app = FastAPI(
    title="socialapp — Notification Service",
    description="Transactional email for socialapp",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router)
app.include_router(notifications.router)
