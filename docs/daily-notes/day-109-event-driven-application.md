# Day 109 — Event-Driven Application and Secure Kubernetes Configuration

**Status:** Implementation and local validation completed.

## What I learned and implemented

- Migrated welcome email notifications from HTTP background requests to asynchronous Amazon SQS communication.
- Implemented the Auth producer and Notification consumer while preserving HTTP mode for local development.
- Extended the `welcome_email.v1` event contract with event identity and timestamp metadata.
- Implemented long polling, acknowledgement after successful processing, retry behaviour and DLQ handling.
- Configured AWS Secrets Manager with EKS Pod Identity and mounted secret files.
- Separated PostgreSQL bootstrap operations from normal application startup using a dedicated application database role.
- Configured certificate-verified RDS TLS connectivity.
- Hardened containers with numeric UID/GID `10001`, resource limits, health probes and graceful shutdown.
- Built and published both application images to Amazon ECR.

## Challenges and resolutions

| Challenge | Resolution |
|---|---|
| Pytest unavailable in the virtual environment | Installed locked Poetry dependencies |
| Notification consumer imported into Auth | Corrected service ownership and test locations |
| Bootstrap module import failure | Corrected the implementation and validated its tests |
| PyPI timeouts and dependency resolution failures | Increased retries and timeouts, and introduced BuildKit caching |
| Missing `make smoke` target | Executed the existing smoke test script directly |

## Validation evidence

- Auth: 60 tests passed.
- Notification: 37 tests passed.
- Docker Compose: 4 healthy containers.
- Integration smoke tests: 11 passed.
- Local graceful shutdown: verified.
- Runtime architecture: linux/amd64.
- RDS CA certificate: loaded successfully.
- Both service images published to ECR.

## Production limitations

SQS Standard provides at-least-once delivery, so duplicate messages remain possible.

A database commit followed by a failed queue publication can result in a missing welcome email. A transactional outbox and durable consumer deduplication are recommended production improvements.

Database bootstrap is not a substitute for version-controlled schema migrations.

## Next steps

Perform the first Argo CD application synchronization and validate mounted secrets, PostgreSQL role permissions, live RDS TLS connectivity, SQS message processing and SES delivery.