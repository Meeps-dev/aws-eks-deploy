# Notification Service

Notification is a stateless FastAPI service on port `8002`. Auth calls it over internal HTTP after signup.

| Method | Path | Behavior |
|---|---|---|
| `POST` | `/api/v1/notifications/welcome` | Builds the HTML and text welcome message. Returns `202` when the provider accepts it or `502` on provider failure. |
| `GET` | `/health` | Reports liveness and the configured provider. |

## Email configuration

| Variable | Purpose |
|---|---|
| `EMAIL_PROVIDER` | `console` logs the welcome message. `ses` sends through the Amazon SES v2 API. |
| `AWS_REGION` | Required for SES. Use the region where the sender identity is verified. |
| `EMAIL_FROM` | Required for SES. The sender, such as `socialapp <hello@meepschat.live>`. |
| `EMAIL_REPLY_TO` | Optional reply-to address. |
| `APP_URL` | Link placed in the welcome email. |

- **On EKS**, run Notification Pods with a dedicated Kubernetes
  ServiceAccount. Use EKS Pod Identity to associate it with an IAM role that
  has `ses:SendEmail` for the verified identity. Boto3 loads the role's
  temporary credentials through its default credential chain.
  [EKS Pod Identity with the AWS SDK](https://docs.aws.amazon.com/eks/latest/userguide/pod-id-minimum-sdk.html)
- **Locally**, use the console sender or follow
  [Send real email with Amazon SES](../../README.md#send-real-email-with-amazon-ses)
  to configure credentials and a verified sender.

## Run and test

```bash
poetry install
poetry run uvicorn app.main:app --reload --port 8002
poetry run pytest
```

The tests use a stubbed SES client. The API docs are available at [http://localhost:8002/docs](http://localhost:8002/docs).
