import asyncio
from unittest.mock import Mock

from app import main
from app.config import Settings


async def test_http_mode_does_not_start_consumer(monkeypatch):
    monkeypatch.setattr(
        main, "settings", Settings(notification_mode="http")
    )

    factory = Mock()
    monkeypatch.setattr(main, "SQSConsumer", factory)

    async with main.app.router.lifespan_context(main.app):
        assert main.app.state.sqs_consumer_task is None

    factory.assert_not_called()


async def test_sqs_consumer_starts_and_stops(monkeypatch):
    monkeypatch.setattr(
        main,
        "settings",
        Settings(
            notification_mode="sqs",
            aws_region="eu-west-1",
            sqs_queue_url="https://example.com/queue",
        ),
    )

    started = asyncio.Event()
    finished = asyncio.Event()

    async def run(stop):
        started.set()
        await stop.wait()
        finished.set()

    consumer = Mock()
    consumer.run = run

    monkeypatch.setattr(
        main, "SQSConsumer", Mock(return_value=consumer)
    )

    async with main.app.router.lifespan_context(main.app):
        await asyncio.wait_for(started.wait(), timeout=2)

        task = main.app.state.sqs_consumer_task
        assert not task.done()

    assert finished.is_set()
    assert task.done()
    assert main.app.state.sqs_consumer_task is None