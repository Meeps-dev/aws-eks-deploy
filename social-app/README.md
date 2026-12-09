# socialapp

socialapp is a signup and login app that sends a welcome email when someone
creates an account.

- **Frontend** serves the signup, login, and welcome pages.
- **Auth** stores accounts in PostgreSQL and issues JWTs.
- **Notification** sends welcome emails through Amazon SES. In local testing
  it writes the email to its log.

## Run and test locally

Start Docker Desktop and open a terminal in the project root. The smoke test
also needs Python 3.

### Build, start, and check the whole stack

```bash
EMAIL_PROVIDER=console docker compose up -d --build --wait \
  && python3 scripts/smoke_test.py
```

The command prints a `PASS` line for each check.

- Signup, login, and welcome pages are served with the correct API config.
- Auth can reach PostgreSQL, and the browser's CORS preflight succeeds.
- Signup creates a fresh account, login works, and `/me` accepts its JWT.
- The signup triggers a welcome email in the Notification log.

The stack stays running so you can try it in a browser. Each run creates a
fresh test account in local PostgreSQL. The console sender needs no AWS
credentials.

### Try it in your browser

| Component | Local URL |
|---|---|
| Signup | [http://localhost:5500](http://localhost:5500) |
| Login | [http://localhost:5500/login.html](http://localhost:5500/login.html) |
| Auth API docs | [http://localhost:8001/docs](http://localhost:8001/docs) |
| Notification API docs | [http://localhost:8002/docs](http://localhost:8002/docs) |

1. Sign up with a new email and username. The welcome page opens.
2. Run `docker compose logs -f notification` and look for your welcome email.
3. Sign out and log in again with the same account.

### Check status, build images, or stop

- `docker compose ps` shows the running services and their health status.
- `docker compose build` builds the frontend, Auth, and Notification images.
- `docker build --target auth -t socialapp-auth:local .` builds only Auth.
- `docker compose down` stops the stack and keeps the PostgreSQL data in
  the `pgdata` volume.

## API

| Method and path | Expected result |
|---|---|
| `POST /api/v1/auth/signup` | `201` with a new account and JWT. A duplicate email or username returns `409`. |
| `POST /api/v1/auth/login` | `200` with the account and JWT. Send `identifier` and `password`. |
| `GET /api/v1/auth/me` | `200` with the account. Send `Authorization: Bearer <token>`. |
| `POST /api/v1/notifications/welcome` | Internal route. `202` after the provider accepts the welcome email. |
| `GET /health/ready` on Auth | `200` when Auth can reach PostgreSQL. |
| `GET /health` on Notification | `200` with the configured email provider. |

## Run the service test suites

With Python 3.10+ and Poetry installed, run these from the project root.

```bash
make install && make test
```

- Auth tests use SQLite.
- Notification tests stub the SES API.
- Both suites run without the Compose stack.

## Send real email with Amazon SES

### Set up your AWS sender

- **Verify a sender.** In your SES region, verify `meepschat.live` with the
  DKIM records SES supplies, or verify `hello@meepschat.live` for an initial
  test. [Amazon SES identity setup](https://docs.aws.amazon.com/ses/latest/dg/creating-identities.html)
- **Choose your test recipient.** In the sandbox, use a verified recipient
  or the SES mailbox simulator. Request production access in the same region
  before sending welcome emails to arbitrary signup addresses.
  [SES sandbox and production access](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html)
- **Grant send permission.** Give the sending IAM role `ses:SendEmail` for
  the verified identity. On EKS, associate the role with Notification's
  Kubernetes ServiceAccount using EKS Pod Identity.
  [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)

### Try SES from your local stack

Set these values in a root `.env` for Compose or in
`services/notification/.env` for native development. Use the region where
you verified the sender.

```dotenv
EMAIL_PROVIDER=ses
AWS_REGION=us-east-1
EMAIL_FROM="socialapp <hello@meepschat.live>"
APP_URL=http://localhost:5500
```

Compose forwards `AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`, and
`AWS_SESSION_TOKEN` from your shell to Notification. The commands below
load temporary credentials from a configured AWS CLI profile. Replace
`socialapp-dev` with your profile name.
[AWS CLI credential export](https://docs.aws.amazon.com/cli/latest/reference/configure/export-credentials.html)

```bash
ses_credentials="$(aws configure export-credentials --profile socialapp-dev --format env)" \
  && eval "$ses_credentials" \
  && docker compose up -d --wait notification
unset ses_credentials
```

- Sign up with a fresh username and a verified recipient.
- Notification returns `202` with a message ID when SES accepts the message.
  Check the inbox to confirm delivery.
- If sending fails, look for the SES error code in
  `docker compose logs notification`.

## Run without Docker

- Install Python 3.10+, Poetry, and PostgreSQL.
- Start PostgreSQL, then run `make db` and `make install` from the project root.
- For custom settings, copy each service's block from `.env.example` into
  its own `.env`.
- Start `make notify`, `make auth`, and `make web` in separate terminals.
- Open [http://localhost:5500](http://localhost:5500).

## Architecture and EKS deployment

- [Component layout and ASCII request flows](docs/ARCHITECTURE.md)
- [EKS deployment order and DNS for `meepschat.live`](docs/ARCHITECTURE.md#deployment-order)
