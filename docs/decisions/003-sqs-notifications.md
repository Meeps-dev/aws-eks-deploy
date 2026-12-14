# ADR-003: Asynchronous Notifications Using Amazon SQS

Date: 2026-12-14
Status: Accepted

## Context
The existing HTTP-based notification flow lacks durable buffering
and managed retry handling when Notification becomes unavailable.

## Decision
Use an Amazon SQS Standard queue and a dead-letter queue.

Auth publishes a welcome_email.v1 event after committing the user.
Notification consumes messages using long polling and sends email
through SES. Acknowledge messages only after provider acceptance.

Retain HTTP transport for local development.

## Alternatives
- Existing HTTP background notification.
- Amazon SNS.
- Amazon MSK or self-managed Kafka.

## Consequences
- Improved failure isolation and durable buffering after enqueue.
- Independent service scaling and managed retries.
- At-least-once delivery introduces possible duplicate processing.
- Failed messages require monitoring and controlled DLQ recovery.
- Database commit and SQS publication are not atomic.

## Production Considerations
Introduce a transactional outbox and durable consumer deduplication.
The DLQ cannot recover events that were never successfully enqueued.
