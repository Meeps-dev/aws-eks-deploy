# Day 106 — Application Baseline Validation

## Pytest Results

- Auth service: 45 passed
- Notification service: 27 passed
- Total: 72 passed
- Known issue: JWT signing-key length warnings in Auth tests.

## Docker Compose

- Auth: Healthy
- Notification: Healthy
- PostgreSQL: Healthy
- Frontend: Healthy

## Smoke Test Output

PASS  Frontend serves / with socialapp branding
PASS  Frontend serves /login.html with socialapp branding
PASS  Frontend serves /welcome.html with socialapp branding
PASS  Frontend serves /config.js with socialapp branding
PASS  Auth can reach PostgreSQL
PASS  Notification uses the console sender
PASS  Browser CORS preflight
PASS  Signup creates an account (201)
PASS  Login returns the same account (200)
PASS  Bearer token resolves the user (200)
PASS  Signup produced a welcome email in the Notification logs

Exit code: 0

## Conclusion

The local HTTP-based microservices architecture is validated
before AWS provisioning, SQS integration and GitOps deployment.

Actual SES email delivery and AWS infrastructure remain untested.

## Engineering Hygiene and Locked Docker Builds

- Both Poetry lockfiles validated and staged.
- JWT test signing keys corrected.
- Auth regression tests: 45/45 passed without JWT key-length warnings.
- Multi-stage Docker builds implemented.
- Runtime dependencies installed from Poetry lockfiles.
- Python runtime: 3.12.14.
- Runtime UID: 999 (non-root).
- Poetry and pytest excluded from runtime images.
- Both API images passed pip dependency checks.
- Docker Compose: 4/4 healthy containers.
- Post-rebuild smoke test: 11/11 passed.
- Smoke test exit code: 0.

## Known Limitations

- Poetry metadata deprecation warnings remain non-blocking.
- Runtime JWT key length verified; production secret generation
  and management remain pending.
- Base images use version tags rather than immutable digests.
- Non-root pip cache permission warning is non-blocking.

## Engineering Hygiene and Locked Docker Builds

- Both Poetry lockfiles validated and staged.
- JWT test signing keys corrected.
- Auth regression tests: 45/45 passed without JWT key-length warnings.
- Multi-stage Docker builds implemented.
- Runtime dependencies installed from Poetry lockfiles.
- Python runtime: 3.12.14.
- Runtime UID: 999 (non-root).
- Poetry and pytest excluded from runtime images.
- Both API images passed pip dependency checks.
- Docker Compose: 4/4 healthy containers.
- Post-rebuild smoke test: 11/11 passed.
- Smoke test exit code: 0.

## Known Limitations

- Poetry metadata deprecation warnings remain non-blocking.
- Runtime JWT key length verified; production secret generation
  and management remain pending.
- Base images use version tags rather than immutable digests.
- Non-root pip cache permission warning is non-blocking.
