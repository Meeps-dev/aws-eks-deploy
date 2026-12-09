# SocialApp — AWS EKS GitOps Implementation Handover

> **Project:** `aws-eks-gitops-deployment` | **Learning track:** Week 16 | **Days:** 106–115
>
> **Status:** Implementation plan, not completed work. No source files in the uploaded ZIP have been modified, tests have not been run, and no AWS resources have been created by preparing this document.
>
> **Architecture.** Use the [deployment architecture](../architecture/architecture.md)
> with this handover to resume at the next unpassed checkpoint.

## 1. Mission and constraints

Deploy the existing SocialApp microservices to Amazon EKS using Terraform, GitHub Actions and Argo CD. Complete the original Week 16 learning objectives in the first seven days, including a practical GitOps release and rollback. Use the last three days for CloudWatch, Prometheus, Grafana, operational drills and interview readiness.

- One repository, one dev environment, one EKS cluster, two backend services, no additional application microservices.
- Use Kustomize for application manifests and Helm for third-party packages. Direct Argo CD Applications, not ApplicationSet or App-of-Apps.
- Add Standard SQS and DLQ to decouple welcome email delivery. Preserve the existing frontend and API behavior. Existing HTTP notification remains a local development mode, not a second cloud delivery path.
- Infrastructure is Terraform-owned; application delivery is Argo CD-owned. GitHub Actions must not deploy application manifests directly to Kubernetes.
- Reuse known VPC, Terraform, EKS, OIDC, ALB Controller and CSI patterns from previous projects, but do not assume earlier resources still exist or blindly destroy them.
- Use professional resource names with prefix `meeps-gitops-dev`; never include curriculum day/week numbers in resource names, GitHub workflow names or image tags. Day numbers are allowed in learning notes/evidence.
- Approximately 5–6 focused hours per day is a planning assumption, not a guarantee. DNS, SES approval, AWS quotas, baseline tests and image build issues can affect the schedule. Prioritize passing the seven core GitOps checkpoints over optional refinements.
- Work checkpoint by checkpoint: **learn -> implement -> verify -> collect minimal evidence -> commit -> move on**. The next session starts at the first unchecked checkpoint.

## 2. Source baseline — read before editing

The archive contains `aws-eks-gitops-deployment/social-app/` with:

| Path | Confirmed existing behavior |
| --- | --- |
| `Dockerfile` | Python 3.12 slim base; build targets `auth`, `notification`, `frontend`; named non-root `meeps` user; Python dependencies installed using pip from `pyproject.toml`, not Poetry locks |
| `compose.yml` | Four services; frontend loopback `5500`, Auth `8001`, Notification `8002`, PostgreSQL 16 with `pgdata`; local HTTP notification and console sender |
| `Makefile` | `install`, `test`, `cov`, `lint`, native dev run targets |
| `services/auth/app/routers/auth.py` | `POST /api/v1/auth/signup`, `/login`, `GET /me`; duplicate checks; commit then FastAPI `BackgroundTasks` notification call |
| `services/auth/app/crud.py` | `create_user()` commits and refreshes ORM User before returning |
| `services/auth/app/clients/notifications.py` | Async HTTP client; errors are swallowed/logged, returns boolean; DI dependency `get_notification_client()` |
| `services/auth/app/database.py` | Async engine; `init_models()` calls `Base.metadata.create_all()` |
| `services/auth/app/main.py` | Calls `init_models()` in lifespan; CORS middleware |
| `services/auth/app/routers/health.py` | `/health` liveness, `/health/ready` checks PostgreSQL with `SELECT 1` |
| `services/notification/app/schemas.py` | `WelcomeEmailRequest` and existing `WelcomeEmailEvent` with `event_type: Literal["welcome_email.v1"]` |
| `services/notification/app/routers/notifications.py` | `POST /api/v1/notifications/welcome`; invokes template and sender; `202` or `502` |
| `services/notification/app/senders/` | Console sender and async SES v2 sender (Boto3 inside `asyncio.to_thread`); `SendResult.ok` and provider message ID |
| `services/notification/app/main.py` | FastAPI lifespan currently logs startup/shutdown; no SQS consumer |
| `services/notification/app/routers/health.py` | `/health` with provider name, no worker-specific readiness yet |
| `frontend/config.js` | Local API `http://localhost:8001`; non-local API hardcoded to `https://api.meepschat.live` |
| `scripts/smoke_test.py` | Local Compose smoke test verifies frontend, readiness, signup/login/me and console email log |
| `services/*/tests/` | Auth tests use in-memory SQLite and fake NotificationClient; Notification tests use fake sender; no external AWS needed |
| `services/*/pyproject.toml` | Auth already includes Alembic but not Boto3; Notification includes Boto3. Both include pytest and Ruff |
| `.gitignore`, `.dockerignore` | Current source excludes Poetry locks and Docker build context is allowlisted; adjust both deliberately when adding dependency locking or new assets |

The archive also contains `.venv`, cache directories, and `__MACOSX` metadata. Exclude these from Git and any extracted workspace. Do not delete useful source or regenerate lockfiles until baseline is recorded. See original `social-app/docs/ARCHITECTURE.md` for the local HTTP flow; the new architecture document is the target deployment design.

## 3. Ten-day schedule and checkpoint tracker

| Day | Main work | Exit gate | Status |
| --- | --- | --- | --- |
| 106 | GitOps fundamentals and baseline | Local smoke/tests, repo and ADRs ready | Not started |
| 107 | Terraform AWS + SQS | Infrastructure and cluster prerequisites validated | Not started |
| 108 | Argo CD fundamentals/bootstrap | Restricted test Application synced | Not started |
| 109 | SQS app changes, Kustomize, secrets | Tests pass, manifests render, bootstrap plan ready | Not started |
| 110 | First GitOps deployment | Working HTTPS flow, SQS recovery/DLQ proof | Not started |
| 111 | GitHub Actions delivery | CI artifact -> digest PR -> Argo sync | Not started |
| 112 | Reconciliation and recovery | All original GitOps objectives covered | Not started |
| 113 | CloudWatch | Logs, dashboard and alarms verified | Not started |
| 114 | Prometheus/Grafana | Metrics scraped, dashboards and alert tested | Not started |
| 115 | Reliability, documentation, teardown | Evidence, interview readiness, cleanup verified | Not started |

### Working rules and variables

All commands below are examples to run from the repository root unless a subshell changes directory. Resolve required placeholders from actual infrastructure outputs; do not copy literal dummy IDs, digests, IAM ARNs or fake certificate values into deployed manifests. Set a verified profile and region before using AWS. Use Bash for the fenced command examples on macOS or Linux. Do not enable `set -x` around credentials. Commands that change cloud state require review and confirmation by the operator.

```bash
# Set these to your actual lab values; never use an unverified account.
export AWS_PROFILE="your-lab-profile"
export AWS_REGION="your-selected-region"
export AWS_DEFAULT_REGION="$AWS_REGION"
export CLUSTER_NAME="meeps-gitops-dev"
export NAMESPACE="meeps-dev"
export ARGO_NAMESPACE="argocd"
export FRONTEND_HOST="dev.meepschat.live"
export API_HOST="api-dev.meepschat.live"
export TF_ROOT="infrastructure/terraform/environments/dev"
aws sts get-caller-identity
```

After provisioning, capture non-secret outputs as `QUEUE_URL`, `DLQ_URL`, `AUTH_ECR_URI`, `NOTIFICATION_ECR_URI`, `FRONTEND_BUCKET`, `DISTRIBUTION_ID` and certificate ARN. Set these in your shell or approved CI variables. Keep account IDs/ARNs as necessary for configurations, never passwords or tokens. Review any output before saving public evidence.

---

## Day 106 — GitOps foundations, architecture and local application preflight

**Goal:** Start with a known-working application and understand the difference between infrastructure provisioning, CI and GitOps reconciliation. Do not create AWS resources yet.

### Learn

- The OpenGitOps principles: declarative, versioned and immutable, automatically pulled, continuously reconciled.
- Desired vs actual state, pull vs push, reconciliation loop, CI vs CD and continuous delivery vs deployment.
- Compare Argo CD and Flux at a conceptual level. Explain the monorepo choice and its access-control trade-offs.
- Review SQS as a practical integration, not a new learning week: durable enqueue, at-least-once delivery, visibility, retries, DLQ and DB/event dual-write gap.

### Checkpoint 106.1 — Repository hygiene and tooling

- Extract only project files; avoid bundling `.venv`, `__MACOSX`, caches and `.DS_Store`. Confirm Git status and intended remote before creating a feature branch. Do not overwrite an existing checkout.
- Keep `social-app/` intact. Create `infrastructure/terraform/`, `gitops/`, `.github/workflows/` and `docs/` structure from the architecture document. Add both documents under `docs/`.
- Root ignore rules: `.env*` except examples, `.terraform/`, `*.tfstate*`, saved plans, local kubeconfigs, `.venv/`, caches, generated secret material and OS metadata. Do **not** ignore all YAML or `.terraform.lock.hcl`. Remove the nested `poetry.lock` exclusion before committing verified lockfiles. Keep evidence selective and sanitized.
- Confirm local laptop capacity. Previous local labs used an 8 GiB Intel machine; do not allocate all RAM to Docker. This project can use Compose locally and EKS for Kubernetes; no second local kind cluster is necessary.

```bash
aws --version
terraform version
kubectl version --client
helm version
kustomize version
argocd version --client
docker version
docker compose version
python3 --version
poetry --version
git --version
```

Install missing tools from official sources; choose compatible versions and record them in `docs/daily-notes/day106.md`. Check the EKS supported version, managed add-on/chart compatibility and node architecture before provisioning, not based on an old hardcoded version.

### Checkpoint 106.2 — Verify the unmodified application

```bash
cd social-app
make install
make test
make lint
docker compose config --quiet
docker compose up -d --build --wait
python3 scripts/smoke_test.py
docker compose ps
docker compose down
cd ..
```

- If `make lint` fails on pre-existing issues, record the actual findings and fix minimally; do not silently claim it passed. Do not use `docker compose down -v` unless you intend to delete the local test database.
- Verify real routes: `/api/v1/auth/signup`, `/api/v1/auth/login`, `/api/v1/auth/me`, `/health`, `/health/ready`; Notification `/health` and local `/api/v1/notifications/welcome`.
- Local Compose smoke test checks the console sender's `To:` log, so preserve this behavior in local HTTP mode.
- Capture pytest result totals, lint status, Compose health and smoke summary. Avoid raw user/JWT/password outputs.

### Checkpoint 106.3 — Prerequisites and design decisions

- Confirm AWS account/region, billing access/budget, EKS/EC2/RDS quotas, operator permissions, DNS authority and ability to add proposed dev records. Confirm SES sender identity and sandbox status in the selected region. Start ACM/SES DNS verification as early as practical; no new paid compute until ready.
- Establish an existing or new isolated remote-state key and locking strategy. Do not delete or take ownership of shared infrastructure from prior projects.
- Write concise ADRs in `docs/decisions/`: monorepo; Kustomize; Terraform/Argo ownership; Standard SQS/DLQ and intentional dual-write/dedup limitations; CSI/Pod Identity; observability split.
- Decide dev spending cap and expected resource lifetime. A budget alert is not a hard spending limit.

**Exit gate:** local baseline passes (or documented blocker resolved), design reviewed, no secrets committed, AWS/DNS prerequisites understood. Commit suggested message: `docs: establish gitops architecture and application baseline`.

**Evidence:** `day106.md` containing tool versions, pytest/lint/smoke results, architecture decision links. **Interview:** explain why GitOps when CI/CD already exists.

---

## Day 107 — Terraform foundation, EKS and SQS

**Goal:** Provision the minimum secure platform. Reuse earlier Terraform patterns instead of rebuilding infrastructure expertise from scratch.

### Learn

- Terraform state and resource ownership vs Argo's live Kubernetes reconciliation; remote locking; bootstrap lifecycle.
- EKS private networking and managed nodes; workload IAM vs node IAM; GitHub OIDC; controller-created AWS resources.

### Checkpoint 107.1 — Terraform bootstrap and modules

Implement `infrastructure/terraform/bootstrap/` and `environments/dev/` with provider/version constraints, `.terraform.lock.hcl`, backend config, variables, outputs and tags (`project=meeps-gitops`, `environment=dev`, owner, managed-by). Reuse existing authorized state bucket and GitHub OIDC provider where appropriate, with a new state key. Enable S3 versioning, encryption and public access block; use S3 native locking (`use_lockfile = true`) on compatible Terraform, or the established locking mechanism if reusing a legacy setup. State may contain sensitive material; protect it even when variables are marked sensitive.

Implement these modules in dependency order:

| Module | Required resources and configuration |
| --- | --- |
| `vpc-networking` | Two AZs; public/application/database subnet pairs; IGW, routing, one NAT for dev; subnet discovery tags; SGs |
| `eks` | Supported Kubernetes version; private endpoint + trusted public CIDR if needed; access entries, control-plane logs, private managed On-Demand node group, pinned VPC CNI/CoreDNS/kube-proxy/Pod Identity Agent |
| `ecr` | Separate Auth and Notification repos; immutable tags, scanning, encryption, lifecycle retention (retain rollback images) |
| `rds` | Private PostgreSQL, subnet group, encrypted storage, no public access, Single-AZ for cost, short backup retention, RDS-managed master secret where supported |
| `sqs` | Standard source + DLQ; SSE-SQS, redrive allow policy, TLS-only access, long polling, retention; outputs URLs and ARNs |
| `iam` | GitHub OIDC roles, controller IRSA, separate Auth/Notification Pod Identity associations, operator permissions |
| `frontend` | Private S3, OAC policy, CloudFront, ACM with us-east-1 provider alias, dev DNS validation; regional API cert |
| `monitoring` | Baseline log groups/retention, later CloudWatch dashboard/alarms and monitoring IAM |

Terraform must not create the ALB directly; leave that to AWS Load Balancer Controller. DNS alias to the API ALB is a second apply after it exists. Keep `api_alb_dns_name` and `api_alb_zone_id` as optional verified inputs. Do not perform an apply with unapproved DNS changes.

### Checkpoint 107.2 — SQS infrastructure

Implement `modules/sqs/main.tf` and outputs using a naming variable `var.name_prefix`. This is a starting HCL example for the module; integrate provider, variables, tags and policy resources in your code.

```hcl
resource "aws_sqs_queue" "dlq" {
  name                      = "${var.name_prefix}-welcome-email-dlq"
  message_retention_seconds = 1209600
  sqs_managed_sse_enabled    = true
  tags                      = var.tags
}

resource "aws_sqs_queue" "welcome" {
  name                       = "${var.name_prefix}-welcome-email"
  receive_wait_time_seconds  = 20
  visibility_timeout_seconds = 60
  message_retention_seconds  = 345600
  sqs_managed_sse_enabled     = true
  redrive_policy = jsonencode({
    deadLetterTargetArn = aws_sqs_queue.dlq.arn
    maxReceiveCount     = 5
  })
  tags = var.tags
}

resource "aws_sqs_queue_redrive_allow_policy" "dlq" {
  queue_url = aws_sqs_queue.dlq.url
  redrive_allow_policy = jsonencode({
    redrivePermission = "byQueue"
    sourceQueueArns   = [aws_sqs_queue.welcome.arn]
  })
}

output "queue_url" { value = aws_sqs_queue.welcome.url }
output "queue_arn" { value = aws_sqs_queue.welcome.arn }
output "dlq_url" { value = aws_sqs_queue.dlq.url }
output "dlq_arn" { value = aws_sqs_queue.dlq.arn }
```

Attach a queue resource policy on each queue that denies `sqs:*` when `aws:SecureTransport` is `false`, with the appropriate queue ARN and `Principal = "*"`. This is a conditional deny, not public allow. Keep application roles separate: Auth `sqs:SendMessage` only on the source ARN; Notification `ReceiveMessage`, `DeleteMessage`, `GetQueueAttributes` only on source ARN. Add `ChangeMessageVisibility` only if implementing visibility extension. DLQ inspection/redrive belongs to the operator; SSE-SQS avoids KMS key-policy complexity for this lab.

### Checkpoint 107.3 — IAM and secrets foundation

- Create dedicated IAM roles for Auth and Notification; trust `pods.eks.amazonaws.com` for `sts:AssumeRole` and `sts:TagSession`. Scope associations to `meeps-dev/auth` and `meeps-dev/notification` for the actual EKS cluster. Kubernetes ServiceAccounts will be created by Argo later. Auth additionally reads only its secret ARN; Notification sends email only through verified SES identity in its region. No shared credentials.
- GitHub OIDC trust must bind exact repository and trusted ref/environment; environment subject differs from branch subject. Separate image-publish and frontend permissions from Terraform apply. Use protected GitHub environment/manual review for infrastructure changes where available. Avoid broad `AdministratorAccess` for runtime roles.
- Create Auth Secrets Manager metadata but not plaintext values in Terraform. Plan secure operator creation of the application database role and `database_url`/`jwt_secret` secret values after RDS is ready. RDS encryption, TLS verification and role creation are validated Day 109–110.

### Checkpoint 107.4 — Plan, apply and validate

```bash
terraform -chdir="$TF_ROOT" fmt -check -recursive
terraform -chdir="$TF_ROOT" init
terraform -chdir="$TF_ROOT" validate
terraform -chdir="$TF_ROOT" plan -out=dev.tfplan
# Review every planned resource and cost. Only then:
terraform -chdir="$TF_ROOT" apply dev.tfplan
aws eks update-kubeconfig --region "$AWS_REGION" --name "$CLUSTER_NAME"
kubectl config current-context
kubectl get nodes -o wide
kubectl -n kube-system get pods
aws eks list-addons --cluster-name "$CLUSTER_NAME"
aws eks list-pod-identity-associations --cluster-name "$CLUSTER_NAME"
aws ecr describe-repositories --query 'repositories[].repositoryName'
aws sqs get-queue-attributes --queue-url "$QUEUE_URL" \
  --attribute-names QueueArn RedrivePolicy ReceiveMessageWaitTimeSeconds VisibilityTimeout MessageRetentionPeriod SqsManagedSseEnabled
```

Export queue URLs from the actual Terraform outputs before the SQS validation command. Confirm the DLQ's retention/redrive allow policy, RDS public accessibility disabled, SG access, subnet routes and nodes Ready. Validate that AWS API/GitHub egress works. Do not print `terraform output -json` wholesale if it contains sensitive outputs.

Install AWS Load Balancer Controller (pinned Helm or Terraform-managed release, dedicated IRSA), verify CRDs/Deployment and CSI driver + AWS provider versions; enable the CSI provider for Pod Identity. If a Helm release is managed by Terraform, don't also install it manually. Create `meeps-dev` with restricted PSA labels when compatible and ensure kube-system add-ons remain in their permitted namespace.

**Exit gate:** approved Terraform apply; ready EKS nodes, working foundational controllers, private RDS, two ECR repositories, SQS/DLQ with correct encryption and policy, no unexpected AWS resources. **Evidence:** selected infrastructure summary and queue attributes (no secrets). Suggested commit: `infra: provision eks and notification queue foundation`.

**Interview:** why use Terraform for AWS infrastructure and Argo CD for workloads?

---

## Day 108 — Argo CD bootstrap and internal architecture

**Goal:** Understand Argo CD's components and reconcile a harmless test resource before deploying the real app.

### Learn

- API server, repository server, application controller, Redis, optional Dex, Application and AppProject.
- Sync status vs health status, targetRevision, refresh/reconciliation, manual vs automated sync. Git connection and cluster destination.

### Checkpoint 108.1 — Install and secure Argo CD

- Choose pinned chart/version compatible with EKS. Store values under `gitops/argocd/values.yaml` (ClusterIP server, dev resource requests, no public Ingress, disable Dex if not needed). Bootstrap using Helm once; record ownership.

```bash
helm repo add argo https://argoproj.github.io/argo-helm
helm repo update
helm search repo argo/argo-cd --versions
# Set ARGO_CHART_VERSION to the reviewed version.
helm upgrade --install argocd argo/argo-cd \
  --version "$ARGO_CHART_VERSION" --namespace argocd --create-namespace \
  -f gitops/argocd/values.yaml --wait --timeout 10m
kubectl -n argocd get pods,svc
kubectl get crd applications.argoproj.io appprojects.argoproj.io
kubectl -n argocd port-forward svc/argocd-server 8080:443
```

Open `https://localhost:8080`; use separate terminal for CLI login. Retrieve initial admin credential privately, rotate it, and avoid saving credential commands/output in evidence. Use appropriate local TLS trust or explicit lab-only handling for port-forwarded self-signed certificate. Do not expose Argo CD publicly. If private repository, register read-only repo credentials using secure operator steps outside Git; use public repository only if source is safe to publish. Verify Argo repo connectivity.

### Checkpoint 108.2 — Project and test Application

Create `gitops/argocd/project.yaml` allowing only exact repository URL and destination cluster `https://kubernetes.default.svc`, namespace `meeps-dev`, permitted namespaced resources, and no unnecessary cluster-scoped resources. Do not use the default unrestricted project for apps. Platform bootstrap owns namespace and AppProject; app Applications do not create competing namespaces. Create `gitops/apps/smoke/` with a harmless ConfigMap and Kustomization, then commit it to `main`.

Example Application template (replace `REPO_URL` and path with actual Git values):

```yaml
apiVersion: argoproj.io/v1alpha1
kind: Application
metadata:
  name: socialapp-smoke
  namespace: argocd
spec:
  project: socialapp-dev
  source:
    repoURL: REPO_URL
    targetRevision: main
    path: gitops/apps/smoke
  destination:
    server: https://kubernetes.default.svc
    namespace: meeps-dev
```

```bash
kubectl apply -f gitops/argocd/project.yaml
kubectl apply -f gitops/argocd/applications/smoke.yaml
argocd app get socialapp-smoke
argocd app sync socialapp-smoke
argocd app wait socialapp-smoke --sync --health --timeout 180
kubectl -n meeps-dev get configmaps
```

Enable automated sync for the test Application through its declarative file, merge a ConfigMap data change and verify the new revision reaches live state. Remove test resources/Application after confirming cleanup; keep actual app definitions declarative.

**Exit gate:** Argo components Ready, repo accessible, restricted project works, manual and automatic sync demonstrated. **Evidence:** Argo UI/CLI showing synced test Application and Git commit. Suggested commit: `gitops: bootstrap argocd and dev project`.

**Interview:** explain how Argo CD discovers Git changes, renders Kustomize and applies resource diffs.

---

## Day 109 — SQS integration, Kustomize, secret injection and workload hardening

**Goal:** Make the existing code queue-aware while preserving local behavior, and prepare manifests for Argo CD. Split this into application, tests and manifests checkpoints. Do not start adding unrelated features.

### Learn

- Declarative manifests, Kustomize overlays and image digests; secret delivery alternatives (SOPS, External Secrets, CSI); IAM permissions; worker shutdown; at-least-once delivery and retry boundaries.

### Checkpoint 109.1 — Application changes (Auth producer)

Work in `social-app/services/auth/`:

1. Add Boto3 using Poetry, commit updated `pyproject.toml` and `poetry.lock`. Pin compatible dependencies; use a locked dependency build rather than unbounded `pip install .`. Do likewise for Notification if dependency changes. Update Docker ignore allowlist for lockfiles, RDS CA bundle and new source assets.
2. Extend `app/config.py` with `notification_transport: Literal["http", "sqs"] = "http"`, `aws_region`, `welcome_queue_url`, and explicit dev validation requiring region/queue and non-default secrets. Keep HTTP default locally. Add Pydantic secrets-directory support and `db_ca_file`/schema bootstrap toggle; see Checkpoint 109.4.
3. Add `app/clients/sqs_notifications.py` with an injectable queue client/publisher. Keep the existing HTTP `NotificationClient` and its tests. Do not initialize live AWS clients during test imports or in local HTTP mode.
4. In signup, build the event only **after** `crud.create_user()` returns successfully. Derive `event_id` as `welcome_email.v1:<user_id>`. Pass the stable ID, user ID, email, username and full name. In SQS mode call the bounded publisher and return the existing AuthResponse whether enqueue succeeds or fails. In HTTP mode retain the old `BackgroundTasks.add_task()` call. Make sure a false return or exception is measured; do not log addresses or token payloads. Do not fallback to HTTP on SQS timeout because SQS may already have accepted the event.
5. Use Boto3 SDK config with short timeouts and limited attempts. Wrap network operations in `asyncio.to_thread`; an application-level deadline limits caller wait but does not cancel a running SDK thread, so configure underlying timeouts and record ambiguous outcomes. Do not promise a strict end-to-end time bound on DNS/credential resolution without measuring it.

Illustrative publisher shape (integrate into DI and logging, not a complete drop-in file):

```python
import asyncio
import json

import boto3
from botocore.config import Config


def make_sqs_client(region: str):
    return boto3.client(
        "sqs",
        region_name=region,
        config=Config(
            connect_timeout=2,
            read_timeout=2,
            retries={"total_max_attempts": 1},
        ),
    )


async def publish_welcome(client, queue_url: str, event: dict) -> str:
    response = await asyncio.wait_for(
        asyncio.to_thread(
            client.send_message,
            QueueUrl=queue_url,
            MessageBody=json.dumps(event),
        ),
        timeout=5,
    )
    return response["MessageId"]
```

The caller handles failures without undoing signup; log `publish_failed` vs `publish_accepted` with event ID for correlation. Add Prometheus counters on Day 114. A stable event ID is not a dedup store. Future transactional outbox is deliberately outside this lab.

### Checkpoint 109.2 — Notification consumer

Work in `social-app/services/notification/`:

1. Extend `app/config.py` with transport, `welcome_queue_url` and validation. Reuse existing region, provider and sender configuration. Extend existing `WelcomeEmailEvent` with validated `event_id` and `user_id`; reject unknown versions. Add `app/worker.py` for long polling and `process_message()`.
2. Reuse `WelcomeEmailEvent.model_validate_json`, `app.templates.welcome_email()` and existing `get_sender()`; do not duplicate email composition or SES SDK logic. Confirm `SendResult.ok` before acknowledgement. One message/receive keeps the initial visibility budget simple.
3. Build one SQS client per worker (read timeout >20 s, e.g. 25 s, bounded attempts), reuse it, use `asyncio.to_thread` for blocking receive/delete. Receive with `WaitTimeSeconds=20`, `MaxNumberOfMessages=1`, `MessageSystemAttributeNames=["ApproximateReceiveCount"]`. Use backoff with jitter on receive errors and avoid tight loops.
4. On malformed message or sender failure, log safe error category/event ID when available (add metric counters on Day 114) and **do not delete**; SQS retries and redrives after five receives. A delete failure leaves possible duplicate delivery. Do not manually send to DLQ or increment an in-memory retry counter as a substitute for SQS redrive.
5. Start exactly one worker task in FastAPI lifespan in SQS mode. Stop new receives on shutdown, await in-flight work with explicit SDK deadlines and adequate termination grace (`terminationGracePeriodSeconds: 90`, align Uvicorn graceful shutdown timeout). A forcibly terminated Pod leaves the message for retry. Keep single Uvicorn worker process per Pod; scale with Pods, not multiple uncoordinated process lifespans.
6. Add `/health/ready` to verify the worker task exists and has not unexpectedly stopped; `/health` remains process-level. A transient SES/SQS failure should not cause a restart storm. Only include HTTP welcome route in HTTP mode, keep metrics/health internal. Sanitize cloud logs; console sender's full body output is local-only. Use synthetic accounts.

Core consumer logic example (lifecycle, backoff and metrics implemented around it):

```python
import asyncio

from app.schemas import WelcomeEmailEvent
from app.templates import welcome_email


async def process_message(client, queue_url, raw_message, sender):
    # Exceptions propagate to the polling loop, which records failure
    # and leaves the message unacknowledged.
    event = WelcomeEmailEvent.model_validate_json(raw_message["Body"])
    message = welcome_email(
        to=event.email,
        username=event.username,
        full_name=event.full_name,
    )
    result = await sender.send(message)
    if not result.ok:
        raise RuntimeError("email_provider_failed")
    await asyncio.to_thread(
        client.delete_message,
        QueueUrl=queue_url,
        ReceiptHandle=raw_message["ReceiptHandle"],
    )
    return event.event_id
```

### Checkpoint 109.3 — Tests and local regression

Add tests under each service's `tests/` using injected fake SDK clients or Botocore Stubber. Do not require live AWS credentials for unit tests. Ensure auth's current HTTP DI fixture remains usable.

| Test | Expected outcome |
| --- | --- |
| Successful signup in SQS mode | User committed; one enqueue attempt; stable event fields; original `201` and token |
| DB commit/duplicate/invalid signup | No enqueue on failed creation |
| SendMessage timeout / AccessDenied | Signup still returns `201` after commit, error recorded, no HTTP fallback |
| HTTP local mode | Existing fake HTTP client test and smoke test still pass |
| Valid event, sender returns OK | Exactly one delete attempt using received receipt handle |
| Invalid event/version / sender exception / `ok=False` | No delete, failure recorded |
| Delete failure / replay of same event | Failure or possible repeated email; no unsupported dedup claim |
| Worker receive exception and stop | Backoff, graceful stop, no duplicate worker task |
| Worker readiness / HTTP route mode | Readiness reflects task, HTTP endpoint not usable in SQS mode |

```bash
cd social-app
make test
make lint
docker compose up -d --build --wait
python3 scripts/smoke_test.py
docker compose down
cd ..
```

Optional LocalStack integration only if existing tool/setup makes it inexpensive; not required. Real queue retry and DLQ proof is Day 110. Do not pretend unit stubs prove live AWS delivery.

### Checkpoint 109.4 — Schema initialization, secrets and Docker

- Baseline `init_models()` runs on every Auth startup; set a `DB_AUTO_CREATE` flag (true locally, false in dev) and make the startup conditional. Add a simple explicit `python -m app.init_db` entrypoint calling `init_models()` for the fresh schema. A one-off Git-managed Job runs once using the Auth image/SA/secret mount. Include its manifest in the initial dev overlay: prerequisites (ServiceAccount, ConfigMap, SecretProviderClass) wave `-2`, ordinary Job wave `-1`, Deployment wave `0`. Argo CD waits for successful completion before proceeding. After validation, remove the completed Job through Git and prune it. Do not use a TTL that causes the controller to recreate the Job. This is not a schema migration framework. If changing the schema later, add versioned Alembic migrations and test forward/backward compatibility; Git rollback does not revert DB schema.
- Create an application database role using a secure admin connection from inside the VPC (temporary approved private bootstrap Pod with narrowly scoped master-secret access; delete its resources/permissions immediately). Give app role ownership of its app schema or appropriate create/CRUD privileges, not global RDS administration. Use SSL/TLS CA verification: add RDS CA bundle from [AWS RDS certificates](https://docs.aws.amazon.com/AmazonRDS/latest/UserGuide/UsingWithRDS.SSL.html), verify it and use `ssl.create_default_context(cafile=...)` as `connect_args={"ssl": ssl_context}` for the dev asyncpg engine; use host DNS matching the certificate. SQLite test engine/local Compose must not require this TLS config.
- Create Auth secret values securely in Secrets Manager (JSON keys `database_url`, `jwt_secret`); percent-encode special characters in DB URL, generate strong JWT secret, never echo them or commit them. No Terraform secret value resources for these credentials.
- Use Secrets Store CSI `SecretProviderClass` with `provider: aws`, `parameters.usePodIdentity: "true"`, secret ARN and JMESPath aliases `database_url`/`jwt_secret`. Mount read-only volume `/mnt/secrets-store`; Pydantic Settings reads files (configure `secrets_dir` in dev, reject missing/default secret values, avoid env overriding them). Ensure permissions allow numeric non-root UID read without making secrets globally accessible unnecessarily. Test existence/readability with `test -r`, never `cat`.
- Dockerfile: use fixed numeric UID/GID (e.g. 10001), Python 3.12 base pinned by reviewed digest, use Poetry lock-driven dependency installation in image build, preserve both build targets and entrypoints. Test read-only root filesystem and writable `/tmp` if needed. Keep frontend target for local Compose. Include necessary new files in `.dockerignore` allowlist.

### Checkpoint 109.5 — Kustomize and declarative applications

Build `gitops/apps/{auth,notification}/base/` with Deployment, Service, ServiceAccount, ConfigMap and `kustomization.yaml`. Auth base also references `SecretProviderClass` via overlay; add Ingress in dev overlay only after DB/app validation. Each service overlay sets namespace `meeps-dev`, exact config values, image digest, requests/limits and dev replicas. Do not commit AWS credentials.

| Workload | Initial settings (tune based on tests) |
| --- | --- |
| Auth | 1 replica initially, then 2 after schema bootstrap; container port 8001; startup `/health`, liveness `/health`, readiness `/health/ready` |
| Notification | 1 replica initially, then 2 if capacity permits; port 8002; startup/liveness `/health`, readiness `/health/ready`; one consumer/Pod |
| Requests / limits | e.g. CPU 100m/500m and memory 128Mi/512Mi per service initially; measure OOM, throttling, scheduling |
| Rolling update | `maxSurge: 1`, `maxUnavailable: 0` when cluster capacity permits; progress deadline and revision history |
| Security context | numeric UID/GID, non-root, drop ALL caps, no privilege escalation, seccomp RuntimeDefault; read-only FS if tested |
| Replicas | No HPA during drift lab; when two replicas are used, consider topology spread and PDB only if capacity/availability requirements justify them |

ConfigMaps: Auth `ENVIRONMENT=dev`, `DEBUG=false`, `NOTIFICATION_TRANSPORT=sqs`, `AWS_REGION`, `WELCOME_QUEUE_URL`, `CORS_ORIGINS=["https://dev.meepschat.live"]`, `DB_AUTO_CREATE=false`, CA path. Notification same transport/region/queue plus `EMAIL_PROVIDER=ses`, verified `EMAIL_FROM`, `APP_URL=https://dev.meepschat.live`, `DEBUG=false`. Use controlled/sanitized console mode only for initial test if SES unavailable. Keep Auth and Notification SA names matching Pod Identity associations. Keep `/metrics` private; ingress only Auth API paths, not `/metrics`, `/docs` or `/openapi.json`.

Example overlay (replace image name and digest with actual values before commit):

```yaml
apiVersion: kustomize.config.k8s.io/v1beta1
kind: Kustomization
namespace: meeps-dev
resources:
  - ../../base
  - secret-provider-class.yaml
images:
  - name: socialapp-auth
    newName: ACCOUNT.dkr.ecr.REGION.amazonaws.com/meeps-gitops-dev-auth
    digest: sha256:REPLACE_WITH_ACTUAL_64_HEX_DIGEST
```

Use a base placeholder image name matching `images[].name`; render both overlays during Day 109 using a syntactically valid placeholder image reference, then replace it with the actual digest and use a server-side dry run before first live sync on Day 110. Never merge an Application targeting an unreviewed placeholder image. Do not apply application resources directly (dry run only); the namespace and Argo Application objects are platform bootstrap exceptions. The schema Job itself is managed by Argo CD in the initial sync. For initial schema Job, reference same published digest and secret mount as Deployment. Direct Applications read their own service overlay, use `project: socialapp-dev`, namespace `meeps-dev`, no auto-prune until initial review.

```bash
kustomize build gitops/apps/auth/overlays/dev > /tmp/auth-rendered.yaml
kustomize build gitops/apps/notification/overlays/dev > /tmp/notification-rendered.yaml
# After replacing placeholders and installing prerequisite CRDs:
kubectl apply --dry-run=server -f /tmp/auth-rendered.yaml
kubectl apply --dry-run=server -f /tmp/notification-rendered.yaml
```

**Exit gate:** baseline and new tests pass, SQS behavior tested with fakes, both manifests render with a valid image reference, secret/bootstrap path ready, local HTTP smoke unchanged. Final server dry run with actual image digests is required on Day 110. **Evidence:** pytest summaries, rendered resource list (no secrets), code-change explanation. Suggested commit: `feat: add sqs-backed welcome notifications and dev manifests`.

**Interview:** explain why SQS does not solve the database/event dual-write problem and how a transactional outbox would improve it.

---

## Day 110 — First GitOps deployment and end-to-end SQS verification

**Goal:** Deploy the application from Git, bootstrap its schema, expose the HTTPS frontend/API, and prove queue-backed notification recovery. No manual application `kubectl apply`.

### Learn

- Argo CD Application lifecycle, resource health, sync waves, EKS service discovery, ALB target health, RDS and secret integration.
- AWS service acceptance vs actual email delivery; visibility retry and DLQ semantics.

### Checkpoint 110.1 — Publish initial images and set desired state

From the repository root, authenticate using the approved lab role. Set `AUTH_ECR_URI` and `NOTIFICATION_ECR_URI` to repository URIs without tag, and `NODE_PLATFORM` to the verified node architecture (`linux/amd64` for x86 nodes). Use the exact Git commit containing the reviewed application source; build from a clean checkout. Avoid multi-platform manifest/attestation surprises in this initial lab by publishing a single-platform image with Buildx provenance disabled for this step; add provenance/signing as a later improvement if desired.

```bash
export IMAGE_TAG="$(git rev-parse HEAD)"
aws ecr get-login-password --region "$AWS_REGION" | \
  docker login --username AWS --password-stdin "${AUTH_ECR_URI%%/*}"
docker buildx build --platform "$NODE_PLATFORM" --target auth \
  --provenance=false --sbom=false \
  --tag "${AUTH_ECR_URI}:${IMAGE_TAG}" --push social-app
docker buildx build --platform "$NODE_PLATFORM" --target notification \
  --provenance=false --sbom=false \
  --tag "${NOTIFICATION_ECR_URI}:${IMAGE_TAG}" --push social-app
AUTH_DIGEST=$(aws ecr describe-images --repository-name "${AUTH_ECR_URI#*/}" \
  --image-ids imageTag="$IMAGE_TAG" --query 'imageDetails[0].imageDigest' --output text)
NOTIFICATION_DIGEST=$(aws ecr describe-images --repository-name "${NOTIFICATION_ECR_URI#*/}" \
  --image-ids imageTag="$IMAGE_TAG" --query 'imageDetails[0].imageDigest' --output text)
```

Run a container vulnerability scan (local Trivy or equivalent with reviewed policy), then check ECR scan results when the configured scanning mode makes them available. Record findings and fix blocking vulnerabilities; a scan-in-progress/unsupported result is not a pass. Verify each digest matches a published image. If the immutable SHA tag already exists, verify and reuse the exact image, do not overwrite. Use the two real digests in the service dev Kustomizations; render and validate as in Day 109. Commit and merge desired state before syncing. Never put `latest` in the dev manifest.

### Checkpoint 110.2 — First sync, schema and health

Create declarative `gitops/argocd/applications/auth.yaml` and `notification.yaml`. Both use the `socialapp-dev` AppProject, source repo/branch `main`, exact overlay path and cluster destination. Start with manual sync. Namespace already exists. Use Git-managed resources only for workload creation; `kubectl apply` below bootstraps the Argo Application objects, not the Deployments.

```bash
kubectl apply -f gitops/argocd/applications/notification.yaml
argocd app sync socialapp-notification
argocd app wait socialapp-notification --sync --health --timeout 300
kubectl apply -f gitops/argocd/applications/auth.yaml
argocd app sync socialapp-auth
argocd app wait socialapp-auth --sync --health --timeout 600
kubectl -n meeps-dev get deploy,pods,svc,jobs
kubectl -n meeps-dev get events --sort-by=.lastTimestamp
```

Bootstrap database schema through the one-time Auth Job in the initial Git revision: ServiceAccount, ConfigMap and SecretProviderClass sync wave `-2`; ordinary Job wave `-1`; Deployment wave `0`. The Job uses the published Auth image and mounted secret. Argo waits for the Job to succeed before deploying Auth. After confirming Job success, remove its manifest via Git and prune that completed Job in a controlled sync; do not leave a TTL that fights self-heal or rerun initialization on every release. If bootstrap fails, inspect Job events/logs and resolve connectivity, IAM or schema permissions before proceeding. The DB role creation precedes schema Job. The initial sync must not expose public ingress yet.

```bash
kubectl -n meeps-dev get secretproviderclass
kubectl -n meeps-dev rollout status deployment/auth --timeout=180s
kubectl -n meeps-dev rollout status deployment/notification --timeout=180s
kubectl -n meeps-dev exec deployment/auth -- sh -c \
  'test -r /mnt/secrets-store/database_url && test -r /mnt/secrets-store/jwt_secret'
kubectl -n meeps-dev port-forward svc/auth 8001:8001
# Separate terminal:
curl --fail http://127.0.0.1:8001/health/ready
```

Verify database TLS from the application connection (e.g. query `pg_stat_ssl` for the app session, report only boolean and protocol); do not print DSN. Confirm secret access from the expected identity by application behavior and scoped association, not broad debug IAM credentials. Check internal Notification health and consumer logs. Increase replicas through Git after capacity and bootstrap success; leave one consumer during the deterministic queue drills if helpful.

### Checkpoint 110.3 — HTTPS, frontend and SES

- Commit Auth ALB Ingress with `ingressClassName: alb`, public scheme, `ip` target type, health `/health/ready`, HTTPS certificate ARN, redirect from HTTP to HTTPS. Use `/api/v1/auth` Prefix and `/health` Prefix or narrowly scoped exact health paths; no public metrics/docs routes. Confirm controller creates healthy IP targets. Do not make Notification public.
- Use verified ALB DNS and hosted-zone ID as Terraform inputs and apply the API dev DNS alias. Confirm DNS resolution and certificate validation. CloudFront must have dev ACM certificate in `us-east-1`; API cert in EKS region. If DNS is not ready, use port forwarding for functional proof and record HTTPS as blocked, not passed.
- Update frontend config for `dev.meepschat.live` -> `https://api-dev.meepschat.live`; preserve localhost mapping. Set exact `CORS_ORIGINS` and Notification `APP_URL`. Upload static assets to the private bucket and invalidate CloudFront after review. Do not publish `.env`, source secrets or backend files.

```bash
kubectl -n meeps-dev get ingress
aws s3 sync social-app/frontend/ "s3://${FRONTEND_BUCKET}/" --dryrun
aws s3 sync social-app/frontend/ "s3://${FRONTEND_BUCKET}/"
aws cloudfront create-invalidation --distribution-id "$DISTRIBUTION_ID" --paths '/*'
curl --fail --silent --show-error "https://${API_HOST}/health/ready"
curl --fail --silent --show-error "https://${FRONTEND_HOST}/config.js"
curl -i -X OPTIONS "https://${API_HOST}/api/v1/auth/signup" \
  -H "Origin: https://${FRONTEND_HOST}" \
  -H 'Access-Control-Request-Method: POST' \
  -H 'Access-Control-Request-Headers: content-type'
```

Verify SES identity/region and production-access state. Use a verified recipient in sandbox, or a supported SES simulator address for an appropriate controlled send. Never send unsolicited mail. If approval is delayed, use sanitized console mode in dev to demonstrate consumer and retries, then mark actual SES inbox delivery as outstanding. Test the existing signup -> login -> `/me` flow in the browser; use fresh test users. Add `social-app/scripts/cloud_smoke_test.py` that uses provided base URL and authorized test recipient, asserts status/body contract without printing passwords/JWTs, and leaves email evidence to safe logs or SES provider acceptance. Do not point the old local-only smoke script at cloud unchanged.

### Checkpoint 110.4 — SQS recovery proof (the added architecture value)

Use only the isolated dev queue and synthetic/authorized addresses. Obtain queue counts without retrieving message bodies:

```bash
aws sqs get-queue-attributes --queue-url "$QUEUE_URL" \
  --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible
aws sqs get-queue-attributes --queue-url "$DLQ_URL" \
  --attribute-names ApproximateNumberOfMessages
```

| Drill | Procedure | Expected result |
| --- | --- | --- |
| Normal signup | Signup with a fresh authorized test account | 201; producer acceptance; consumer accepts provider result and deletes message |
| Notification unavailable | Temporarily set Notification replica count to 0 through Git and sync; create one test account | Auth 201 and source queue holds message; no direct HTTP dependency |
| Worker recovery | Revert temporary replica change in Git and sync | Worker receives the buffered message, SES/console acceptance, delete; backlog drains |
| Poison event | Send a synthetic invalid-version event to the source queue using an authorized operator | No delete on validation failure; visibility retry; eventual DLQ after configured receives |
| Publication failure | Unit-test AccessDenied or a controlled dev-only permission drill | User still committed and 201; enqueue failure is observable; no claim that DLQ catches unpublished events |

For the poison event, first confirm no unrelated messages, then use a body containing no personal data:

```bash
aws sqs send-message --queue-url "$QUEUE_URL" \
  --message-body '{"event_type":"invalid.test.v1","event_id":"lab-poison-test"}' \
  --query MessageId --output text
```

Allow enough time for receives, visibility expiry and approximate metrics (five receives at 60 seconds may take several minutes or longer). Observe via worker safe logs and DLQ attributes; avoid manually receiving the source message during the test because that changes visibility and receive counts. Do not redrive a deliberately invalid event: inspect and remove only that test message after explicit approval, or leave it in the isolated lab DLQ for the monitoring exercise. Do not purge a shared queue. Test redrive later only with a valid recoverable synthetic message after fixing its failure condition. Never equate an empty approximate queue with guaranteed processing; corroborate with producer/consumer logs and message acceptance.

**Exit gate:** both Applications Synced/Healthy; Auth readiness and signup/login/me work; backlog recovery proven; poison event observed in DLQ or explicitly pending due to visibility timing; SES/HTTPS limitations recorded honestly. Enable automatic sync through Application manifest only after the resources and desired state have been reviewed. **Evidence:** Argo status, HTTPS response, sanitized enqueue/consume IDs and queue drill results. Suggested commit: `gitops: deploy socialapp and validate queue-backed notifications`.

**Interview:** how does SQS change the failure behavior when Notification is unavailable?

---

## Day 111 — CI, ECR and automated GitOps delivery

**Goal:** A code change automatically produces a tested immutable artifact and a reviewed GitOps change; Argo CD performs the deployment without CI cluster credentials.

### Learn

- Git SHA tags, immutable digests, path filters, OIDC, artifact promotion, PR checks, GitHub token event behavior, release race prevention and Argo CD Image Updater alternatives.

### Checkpoint 111.1 — Workflow structure and security

Create `.github/workflows/`:

| Workflow | Trigger and ownership |
| --- | --- |
| `auth-ci.yml` | Auth code/lockfile or shared Dockerfile/context changes; PR tests; publish on trusted `main` push only |
| `notification-ci.yml` | Notification code/lockfile or shared Dockerfile/context changes; same gates |
| `frontend-deploy.yml` | Frontend paths and approved workflow changes; publish on main only |
| `gitops-validation.yml` | PRs modifying GitOps paths; render both overlays, schema/policy checks and Application validation |
| `terraform-plan.yml` | IaC changes; fmt, validate, reviewed plan with restricted auth; no secret output |
| `terraform-apply.yml` | Approved infrastructure change; environment approval/manual review, scoped OIDC, locking and apply reviewed plan or re-plan with explicit review |

Use minimal permissions (`contents: read` by default, `id-token: write` only in AWS-authenticated jobs), pin trusted actions to reviewed full commit SHAs, and never expose AWS tokens to untrusted fork PRs. For source PR checks use no publish permissions. Test the actual `social-app/services/<service>` path with locked Poetry dependencies. Shared `social-app/Dockerfile` and `.dockerignore` changes can trigger both image builds; manifest-only updates must not trigger builds. Avoid making required checks permanently pending on skipped path-filtered workflows: use a stable always-running PR gate or configure branch protection accordingly.

### Checkpoint 111.2 — Image build and publication

For each service, implement independent jobs: checkout -> install Python/Poetry -> Ruff and pytest -> dependency scan -> single-platform Docker build -> image vulnerability scan -> OIDC -> ECR login -> push Git SHA tag -> obtain actual repository digest. Scan the built image before publishing or gate digest promotion on the scan result. Treat critical findings as blocking unless explicitly reviewed/documented; no silent bypass. ECR's repository scan is additional verification. Use immutable tags and lifecycle retention adequate for rollback.

Illustrative workflow shape (not a complete workflow; replace action refs with reviewed pinned commit SHAs and add per-service setup):

```yaml
name: Auth CI
on:
  pull_request:
    paths:
      - 'social-app/services/auth/**'
      - 'social-app/Dockerfile'
      - 'social-app/.dockerignore'
      - '.github/workflows/auth-ci.yml'
  push:
    branches: [main]
    paths:
      - 'social-app/services/auth/**'
      - 'social-app/Dockerfile'
      - 'social-app/.dockerignore'
      - '.github/workflows/auth-ci.yml'
permissions:
  contents: read
concurrency:
  group: auth-ci-${{ github.ref }}
  cancel-in-progress: true
jobs:
  test:
    runs-on: ubuntu-latest
    steps:
      # Pinned checkout, Python setup and Poetry installation go here.
      - name: Validate auth
        working-directory: social-app/services/auth
        run: |
          poetry install
          poetry run ruff check app tests
          poetry run pytest
  publish:
    if: github.event_name == 'push' && github.ref == 'refs/heads/main'
    needs: test
    runs-on: ubuntu-latest
    permissions:
      contents: read
      id-token: write
    steps:
      # Pinned checkout, build/scan, AWS OIDC, ECR login, push and digest lookup.
      # Expose the validated digest as a step/job output for the PR job.
      - run: echo 'Implement reviewed build and publish steps before enabling workflow'
```

Use this only as a scaffold; an echo placeholder is not a completed publish job. The complete publish steps are the reviewed Day 110 build/scan/push commands converted into workflow steps, with OIDC in place of local credentials. Notification mirrors the pattern with its own path, target, ECR repo and overlay. On retries, handle an existing immutable tag by verifying its provenance/scan/digest rather than force-pushing.

### Checkpoint 111.3 — Automated image digest PR

- Create a dedicated GitOps update job with minimal GitHub write permissions or GitHub App installation token. Use `kustomize edit set image socialapp-auth=<repository>@sha256:<digest>` from the corresponding overlay, commit only the relevant Kustomization, and open/update a per-service PR against `main`. Use actual digests, no secrets. A PR branch name can include service and SHA; do not deploy from this branch.
- Prevent stale releases: use per-service concurrency, check the candidate commit against current main/source revision before proposing and re-check when merging. Do not let a slow older workflow overwrite a newer desired digest. Update from current main to avoid clobbering the other service's overlay. Require GitOps validation and manual merge for this lab.
- GitHub's built-in token may create approval-required PR workflow runs; approve them as needed or use a narrowly scoped GitHub App token for automatic checks. Never assume bot-created PR checks run without verification. No broad PAT or branch-protection bypass. See [GitHub token behavior](https://docs.github.com/en/actions/concepts/security/github_token).
- Argo CD tracks `main`. Configure reviewed automated sync policy on the two app definitions (initially `selfHeal: true`, `prune: true`, `allowEmpty: false` after bootstrap cleanup). Commit the policy and apply the Application objects as a platform bootstrap update. No `kubectl apply`, Helm upgrade, or Argo API deploy call in the image CI workflow. Use repo polling; webhook optional and not required for private Argo access.

```yaml
syncPolicy:
  automated:
    prune: true
    selfHeal: true
    allowEmpty: false
  retry:
    limit: 3
    backoff:
      duration: 5s
      factor: 2
      maxDuration: 1m
```

The retry policy is illustrative; validate against installed Argo version. Argo may not automatically resync the same failed commit indefinitely; diagnose the reason and commit the fix rather than repeatedly force-syncing. No HPA yet, so replica drift test is deterministic.

### Checkpoint 111.4 — End-to-end change and frontend workflow

- Make a harmless Auth code change (e.g. version in root response or safe log), open source PR, run tests and merge. Verify build/scan/push and bot PR. Review rendered manifest change, merge and watch Argo CD. Verify running digest with Pod `imageID` and endpoint behavior. Repeat independent Notification change or verify its unchanged digest. Ensure GitOps-only merge did not rebuild both services.
- Frontend workflow uses scoped OIDC permissions for private bucket objects and specific CloudFront invalidation. Publish only `frontend/` contents after trusted merge; review deletion behavior (initially no `--delete`); update `config.js` from known dev configuration and test HTTPS. Argo CD does not manage static S3 objects.

```bash
argocd app get socialapp-auth
argocd app wait socialapp-auth --sync --health --timeout 300
kubectl -n meeps-dev rollout status deployment/auth --timeout=180s
kubectl -n meeps-dev get pods -l app=auth \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{.status.containerStatuses[*].imageID}{"\n"}{end}'
curl --fail --silent --show-error "https://${API_HOST}/health/ready"
```

Use actual labels if they differ from `app=auth`. A running image ID may reflect the selected manifest/platform digest; verify correspondence to the published artifact and the Deployment spec. Record CI commit, ECR digest, GitOps PR/merge revision and Argo status.

**Exit gate:** successful source PR -> image publication -> digest PR -> merge -> automatic sync -> healthy Pods, without application deployment credentials in CI; validation and path filters proven. **Evidence:** GitHub run, GitOps diff, Argo revision and live image digest. Suggested commit: `ci: automate immutable image delivery through gitops`.

**Interview:** why should the deployment manifest reference a digest rather than a mutable tag, and how does CI avoid looping?

---

## Day 112 — Reconciliation, drift, pruning and Git rollback

**Goal:** Complete all original Week 16 GitOps learning objectives by the end of this day. Work only on the isolated lab. Run destructive drills on safe test resources or clearly designated dev workloads.

### Learn

- Argo CD sync vs health, drift vs Kubernetes self-healing, resource tracking and orphaned resources, automated sync/prune/self-heal, revision history, Git revert, declarative Application ownership.
- Flux basics: sources and reconciliation, Kustomization/HelmRelease concept, image automation. Compare with Argo CD; no installation required.
- SOPS encrypts versioned secret content with a key; External Secrets Operator reconciles external values into Kubernetes Secrets; CSI mounts secrets at runtime. Explain why the selected AWS CSI approach suits this lab. Understand image update strategies (CI digest PR vs Image Updater). No second controller or secrets system needed.

### Checkpoint 112.1 — Drift correction

Inspect desired replicas in Git and confirm there is no HPA or conflicting controller before manually editing. Capture baseline, change a non-secret ConfigMap or Deployment replica count, observe OutOfSync/reconciliation and final desired values. Automated self-healing may be fast; capture events/controller logs if the UI state is missed. Use controlled capacity-safe replica numbers.

```bash
argocd app get socialapp-auth
kubectl -n meeps-dev get deployment auth -o wide
# If Git specifies 2 replicas and capacity is adequate:
kubectl -n meeps-dev scale deployment/auth --replicas=1
kubectl -n meeps-dev get deployment auth --watch
```

Stop watch after recovery. Delete a managed harmless ConfigMap or a designated dev Deployment only if the impact is accepted; Argo should recreate Git-managed resources. Deleting an individual Pod demonstrates Kubernetes ReplicaSet self-healing, not Argo CD drift correction. Compare both. Do not edit AWS security groups or secrets for a simple drift demonstration.

### Checkpoint 112.2 — Pruning and orphan distinction

Commit a disposable ConfigMap in an app overlay, sync and verify it exists. Remove it from Git and merge; automated prune should remove the previously tracked object. Create a harmless unmanaged ConfigMap only if needed to compare orphan detection; Argo pruning does not mean deleting every unmanaged resource in a namespace. Remove that temporary object explicitly afterward. Verify no resources outside the intended app were deleted.

### Checkpoint 112.3 — Bad release and Git rollback

- Commit a syntactically valid but nonexistent image digest in the Auth overlay. Let Argo sync; inspect rollout, `ImagePullBackOff`/events, and health. A successful sync of invalid runtime content can still be Degraded/Progressing; `Synced` does not mean healthy.
- Confirm the previous immutable image is retained in ECR. Revert only the faulty GitOps commit via a new PR, review and merge. Argo reconciles to previous digest automatically; verify healthy rollout and end-to-end readiness. Do not use `kubectl rollout undo` as permanent recovery while Git declares the bad version; do not revert an unrelated source commit or database schema.

```bash
argocd app get socialapp-auth
kubectl -n meeps-dev get pods
kubectl -n meeps-dev describe deployment auth
kubectl -n meeps-dev get events --sort-by=.lastTimestamp
# Create a rollback branch and revert the verified bad GitOps commit:
git switch -c fix/revert-faulty-gitops-release
git revert "$BAD_GITOPS_COMMIT"
git push -u origin fix/revert-faulty-gitops-release
# Open/review/merge the PR, then:
argocd app wait socialapp-auth --sync --health --timeout 300
```

If the bad change was merged via a merge commit, inspect Git history and use the correct revert approach (mainline only after verifying parent); do not blindly pass `-m`. Record recovery duration and actual availability from tests, not assumptions about zero downtime.

### Checkpoint 112.4 — Week 16 syllabus audit

- [ ] GitOps principles, desired vs actual state, pull-based deployment
- [ ] Argo CD architecture and conceptual Flux basics
- [ ] Application/AppProject manifests and repository structure
- [ ] Environment overlays with Kustomize
- [ ] Automated sync, drift correction, pruning and Git rollback
- [ ] Image update strategy, digest-based CI delivery and Image Updater introduction
- [ ] SOPS and External Secrets introduction; practical AWS CSI integration
- [ ] GitHub Actions vs Argo CD roles documented; application independently deployed
- [ ] Queue-backed microservices acceptance from Day 110 documented

**Exit gate:** all original Week 16 syllabus items covered, with hands-on proof for Argo CD, sync/drift/prune/revert and CI artifact flow. Conceptual alternatives are intentionally not deployed. **Evidence:** before/after drift, prune, failed rollout and recovered revision; write `docs/troubleshooting/gitops-recovery.md`. Suggested commit: `docs: demonstrate reconciliation and git-based recovery`.

**Interview:** explain Kubernetes self-healing vs GitOps self-healing, and why Git revert is the recovery source of truth.

---

## Day 113 — CloudWatch logging, dashboards and queue alarms

**Goal:** Add AWS-level operational visibility without duplicating all Prometheus telemetry. Ensure queue behavior is observable when email delivery fails.

### Learn

- CloudWatch Logs, Logs Insights, infrastructure metrics, alarms, EKS control-plane vs container logs, Fluent Bit, Container Insights, SQS approximate metrics and ingestion costs.

### Checkpoint 113.1 — Logging and identity

- Verify EKS control-plane logging categories configured by Terraform; set seven-day retention for project-owned log groups. Install a pinned compatible `amazon-cloudwatch-observability` EKS add-on via Terraform with a dedicated approved IAM identity (Pod Identity or IRSA according to supported add-on version). Use Fluent Bit for container logs, configure Container Insights to the agreed level, and disable optional Application Signals, OTLP and duplicate Prometheus scraping where supported if not needed. Inspect configuration schema rather than copying old defaults; avoid deploying a second Fluent Bit collector.
- Application logs: structure timestamp, service, environment, event ID, outcome, safe error category and provider acceptance ID if appropriate. No request bodies, Authorization headers, JWTs, full email body/recipient or mounted secrets. Replace cloud console sender logs with a sanitized summary; preserve existing local smoke expectations.
- Confirm log groups exist and data arrives. Create/filter with Logs Insights on safe log fields; retention controls ongoing ingestion/storage cost but does not cap ingestion.

```bash
aws eks describe-addon-versions --addon-name amazon-cloudwatch-observability
aws eks describe-addon --cluster-name "$CLUSTER_NAME" \
  --addon-name amazon-cloudwatch-observability
kubectl get pods -A | grep -E 'cloudwatch|fluent-bit'
aws logs describe-log-groups --log-group-name-prefix "/aws/containerinsights/${CLUSTER_NAME}/"
```

After log groups exist, manage retention in Terraform (import/adopt controller-created group if necessary; don't create duplicates). Example Logs Insights query for the sanitized structured logs (field names must match actual implementation):

```text
fields @timestamp, service, event_id, outcome, error_type
| filter outcome = "publish_failed" or outcome = "processing_failed"
| sort @timestamp desc
| limit 20
```

### Checkpoint 113.2 — CloudWatch dashboard and alarms

Extend `infrastructure/terraform/modules/monitoring/` with dashboard, alarm variables and actual resource dimensions. ALB is controller-created: obtain load balancer and target-group dimension suffixes after creation and pass reviewed values to Terraform. RDS uses DBInstanceIdentifier; SQS uses QueueName. Do not use an unrelated resource's dimensions.

| Alarm / metric | Starting lab condition | Notes |
| --- | --- | --- |
| ALB `HTTPCode_Target_5XX_Count` | Sum >= 5 per minute for 2 periods | Distinguish target errors from ALB-generated 5xx |
| ALB `UnHealthyHostCount` | Maximum >= 1 for 2 periods | Correct LoadBalancer/TargetGroup dimensions |
| RDS `CPUUtilization` | Average > 80% for 2 x 5 min | Tune to workload |
| RDS `FreeStorageSpace` | Below agreed byte threshold (e.g. 2 GiB for lab) | Adjust to provisioned storage |
| Source SQS `ApproximateAgeOfOldestMessage` | Maximum > 120 seconds for 2 x 60 s | Approximate signal; poison messages can affect interpretation |
| Source SQS `ApproximateNumberOfMessagesVisible` | Plot backlog; alarm only if threshold is meaningful | Also display in-flight count |
| DLQ `ApproximateNumberOfMessagesVisible` | Maximum >= 1 for 1 x 60 s | Missing data not breaching for idle queue; alert state can lag |

Example Terraform alarm (module variable supplies actual queue name):

```hcl
resource "aws_cloudwatch_metric_alarm" "dlq_visible" {
  alarm_name          = "${var.name_prefix}-dlq-visible"
  namespace           = "AWS/SQS"
  metric_name         = "ApproximateNumberOfMessagesVisible"
  dimensions          = { QueueName = var.dlq_name }
  statistic           = "Maximum"
  period              = 60
  evaluation_periods  = 1
  threshold           = 1
  comparison_operator = "GreaterThanOrEqualToThreshold"
  treat_missing_data  = "notBreaching"
  alarm_description   = "A welcome email message requires investigation"
  tags                = var.tags
}
```

For this lab no SNS paging integration is required; demonstrate CloudWatch alarm state and document the missing external notification route. Add SNS only if an explicit notification endpoint is authorized later. Verify dashboard/alarms against the actual dimensions using CloudWatch console and CLI.

### Checkpoint 113.3 — Failure and verification

- Reuse Day 110's synthetic poison DLQ message (or controlled test event) to observe DLQ alarm and queue dashboard. If a message has expired, regenerate only a safe test event. Confirm alarm state returns after approved targeted cleanup or retention expiry; metrics can lag.
- Trigger a safe controlled app failure and correlate Kubernetes events and CloudWatch log entries. Do not intentionally expose account data in logs. Review estimated log/metric costs and retention.

```bash
aws cloudwatch describe-alarms --alarm-name-prefix meeps-gitops-dev \
  --query 'MetricAlarms[].{Name:AlarmName,State:StateValue}'
```

**Exit gate:** app/container logs and control-plane logs available, dashboard uses actual AWS resource metrics, at least DLQ alarm evaluation observed, log retention/cost reviewed. **Evidence:** one dashboard, one sanitized Logs Insights query and alarm transition; record actual test times. Suggested commit: `observability: add cloudwatch logs and infrastructure alarms`.

**Interview:** what does the queue age alarm tell you that HTTP error rate alone does not?

---

## Day 114 — Prometheus, Grafana and Alertmanager

**Goal:** Monitor application RED metrics, queue consumer behavior, Kubernetes health and Argo CD reconciliation. Keep the stack declarative and private.

### Learn

- Scraping, exporters, time-series, counters/gauges/histograms, labels/cardinality, ServiceMonitor, PromQL, RED and USE metrics, alert evaluation and routing.

### Checkpoint 114.1 — Monitoring bootstrap through Argo CD

- Confirm available node resources before installing; scale the managed node group through Terraform only if needed and approved. Configure short retention (e.g. 24h) and resource requests. Use ephemeral Prometheus storage for this lab; note history disappears if the Pod is replaced. Disable optional chart components not required; keep kube-state-metrics and node exporter, Prometheus, Grafana and Alertmanager. Ensure monitoring namespace policy permits the reviewed chart's required privileged/host resources without relaxing application namespace.
- Create `gitops/argocd/monitoring-project.yaml` with exact allowed Git repo and Helm repo, destination `monitoring` and necessary cluster-scoped resource kinds. Separate from the restricted application project. Review rendered CRDs/RBAC before sync; namespace created by platform bootstrap.
- Pin chart version in `gitops/argocd/applications/monitoring.yaml`. Use Argo multi-source Helm chart + Git values (`$values/gitops/observability/values.yaml`) or a single local wrapper chart; choose multi-source for this plan. Do not also install the same chart manually. Example:

```yaml
spec:
  project: socialapp-monitoring
  sources:
    - repoURL: https://prometheus-community.github.io/helm-charts
      chart: kube-prometheus-stack
      targetRevision: REPLACE_WITH_PINNED_CHART_VERSION
      helm:
        valueFiles:
          - $values/gitops/observability/values.yaml
    - repoURL: REPO_URL
      targetRevision: main
      ref: values
  destination:
    server: https://kubernetes.default.svc
    namespace: monitoring
```

- Set private ClusterIP services, no Ingress, strong Grafana admin credentials delivered by secure bootstrap Secret (not plaintext values in Git); no anonymous access. If using chart-generated admin password, retrieve privately and rotate. Set Prometheus selectors deliberately so monitors in `meeps-dev`/`argocd` are discovered (namespace selector plus explicit labels, avoid indiscriminate cross-namespace scraping).
- Sync monitoring chart Application first; confirm CRDs and operator Ready. Then create/sync `monitoring-resources.yaml` for Git-managed ServiceMonitors, PrometheusRule and Grafana dashboard definitions. This is a separate lifecycle only for third-party CRD dependencies, not another cluster or repo. If Argo CD metrics need chart config changes, update its bootstrap values through the same Helm owner, not a second controller.

```bash
kubectl apply -f gitops/argocd/monitoring-project.yaml
kubectl apply -f gitops/argocd/applications/monitoring.yaml
argocd app sync socialapp-monitoring
argocd app wait socialapp-monitoring --sync --health --timeout 600
kubectl -n monitoring get pods,svc
kubectl get crd servicemonitors.monitoring.coreos.com prometheusrules.monitoring.coreos.com
```

### Checkpoint 114.2 — Application instrumentation and release

- Add compatible `prometheus-client` and/or reviewed FastAPI instrumentation to both Poetry manifests and lockfiles. Use middleware to measure request count, errors and latency by bounded method/route-template/status labels. Exclude metrics/probes from business RED metrics where practical; avoid raw dynamic paths. Export `/metrics` internally and do not expose via ALB. Use one process per Pod so metrics registry has straightforward semantics.
- Standardize metric names deliberately (examples below are target names, not existing metrics): `socialapp_http_requests_total`, `socialapp_http_request_duration_seconds_bucket`, `socialapp_notification_publish_total{outcome}`, `socialapp_notification_poll_total{outcome}`, `socialapp_notification_process_total{outcome}`, `socialapp_notification_delete_total{outcome}`. Choose a small fixed outcome vocabulary such as `accepted`, `failed`, `invalid`, `deleted`, `empty` as appropriate. Count an error at the correct boundary; one message can produce multiple attempts. Avoid user ID, event ID and email labels.
- Use independent CI release workflow for the changed services, verify digest PRs and Argo sync. Do not manually change running images. Add a test verifying `/metrics` returns valid exposition and failure counters increment using fake SDK/sender. Queue metrics in CloudWatch remain the source for broker age/depth; Prometheus tracks application-side attempts and errors, not a duplicate AWS exporter.

### Checkpoint 114.3 — ServiceMonitor, Grafana dashboards and PromQL

Create internal Service named ports (e.g. `http`) on Auth and Notification. Label Services for explicit ServiceMonitor discovery. Example, adapt labels to the selected chart configuration and namespace policies:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: ServiceMonitor
metadata:
  name: socialapp-auth
  namespace: monitoring
  labels:
    monitoring: socialapp
spec:
  namespaceSelector:
    matchNames: [meeps-dev]
  selector:
    matchLabels:
      app: auth
  endpoints:
    - port: http
      path: /metrics
      interval: 30s
```

Create equivalent Notification monitor and Argo CD monitors for enabled metric Services. Ensure `spec.serviceMonitorSelector` in Prometheus matches the monitor labels and namespace selector allows `monitoring`; NetworkPolicy must allow scraping. Commit monitoring resources, sync their Application and inspect Prometheus Targets UI. Use port-forward to selected Grafana/Prometheus service names from `kubectl get svc` (chart-generated names vary). No public dashboard.

Example queries using the target metric names (adapt to the actual exported labels):

```text
# Requests per second by service
sum by (service) (rate(socialapp_http_requests_total[5m]))

# Error proportion; clamp denominator to avoid zero-traffic division
sum by (service) (rate(socialapp_http_requests_total{status=~"5.."}[5m]))
/ clamp_min(sum by (service) (rate(socialapp_http_requests_total[5m])), 1e-9)

# p95 latency (seconds)
histogram_quantile(0.95,
  sum by (service, le) (rate(socialapp_http_request_duration_seconds_bucket[5m])))

# Publish failures and processing failures
sum(increase(socialapp_notification_publish_total{outcome="failed"}[5m]))
sum(increase(socialapp_notification_process_total{outcome=~"failed|invalid"}[5m]))

# Unavailable Deployment replicas in dev
kube_deployment_status_replicas_unavailable{namespace="meeps-dev"}
```

Build Grafana dashboards for application RED, worker publish/process/delete results, Kubernetes deployment/pod resource health and Argo CD sync/health. Use actual Argo metrics from its endpoint/documentation (e.g. app info gauges) and confirm label names; do not assume exact version-specific metric names. Store dashboard JSON in Git and provision via ConfigMaps/sidecar configuration matching chart values. Generate low-volume test traffic to populate panels; don't fabricate metrics or confuse test observations with production benchmarks.

### Checkpoint 114.4 — Alertmanager and validation

Create `PrometheusRule` for unavailable replicas and enqueue failures, then a worker processing failure rule. Choose thresholds from observed test load; examples:

```yaml
apiVersion: monitoring.coreos.com/v1
kind: PrometheusRule
metadata:
  name: socialapp-alerts
  namespace: monitoring
  labels:
    monitoring: socialapp
spec:
  groups:
    - name: socialapp
      rules:
        - alert: WelcomeEmailPublishFailed
          expr: sum(increase(socialapp_notification_publish_total{outcome="failed"}[5m])) > 0
          for: 1m
          labels:
            severity: warning
          annotations:
            summary: "Welcome event publication failed"
        - alert: SocialAppDeploymentUnavailable
          expr: kube_deployment_status_replicas_unavailable{namespace="meeps-dev"} > 0
          for: 2m
          labels:
            severity: warning
          annotations:
            summary: "SocialApp Deployment has unavailable replicas"
```

Ensure rule selectors match configured labels. Test one real controlled failure (e.g. readiness failure or poison message with the worker alert configured), observe Pending -> Firing -> Resolved in Prometheus/Alertmanager. Use an authorized temporary receiver if testing external delivery; otherwise use Alertmanager UI, explicitly noting no paging destination. Remove any test-only alert rules through Git. Verify CPU/memory usage and retention after load test.

**Exit gate:** scrape targets UP, service dashboards show measured signals, Argo/Kubernetes health visible, at least one actual alert fires and resolves, dashboards/rules are versioned. **Evidence:** one Grafana screenshot, one targets screenshot and alert transition. Suggested commit: `observability: add prometheus grafana and application metrics`.

**Interview:** explain why CloudWatch and Prometheus both exist and where you would look for a growing SQS backlog.

---

## Day 115 — Operational drills, project completion and teardown

**Goal:** Prove operational understanding and reproducibility, then clean up costly resources. This is a consolidation day, not a new technology day.

### Checkpoint 115.1 — Failure drills and runbooks

Reuse evidence from earlier days where valid; do not repeat every expensive test just for screenshots. Perform a small integrated failure/recovery exercise from logs/metrics, not random guessing. For each drill write expected behavior, actual symptom, detection, root cause, fix via Git/Terraform as appropriate, and measured recovery. Use only the dev environment and synthetic messages.

| Scenario | Detection | Recovery |
| --- | --- | --- |
| Incorrect image digest | Argo health, events, ImagePullBackOff | Git revert to retained digest |
| Invalid readiness path | Pod readiness and ALB unhealthy targets | Correct Git manifest; verify target health |
| Broken Service selector | Service/endpoints/ALB target status | Restore selector through Git |
| Auth secret denied | CSI mount events; Pod Identity association; IAM policy | Fix scoped IAM in Terraform; no administrator shortcut |
| Notification stopped | SQS backlog/age, Auth remains ready | Restore desired replicas through Git; verify drain |
| Invalid message / SES failure | Worker errors, retries, DLQ alarm | Fix validation/provider issue; replay only valid authorized events after review |
| GitOps drift | OutOfSync / self-heal | Let controller restore Git; verify final spec |
| Argo/GitHub outage | Stale revision or controller unavailable | Existing Pods continue under Kubernetes; recovery resumes desired reconciliation after service restoration |

SQS redrive drill (optional if time permits): use a valid synthetic event with a controlled recoverable consumer failure, confirm DLQ, fix root cause, redrive at low velocity using an operator role and monitor source/DLQ. For SSE-SQS queues, operator permissions include the source DLQ redrive actions and destination send rights. Confirm exact permissions and queue ARNs before invoking redrive. Never redrive a malformed test message or real personal data without authorization. If a provider result was ambiguous, assess duplicate email risk before redrive.

Create runbooks under `docs/runbooks/`:

- `application-unavailable.md`: start with DNS/TLS/ALB, ingress/service/endpoints, Pods, readiness, logs, RDS/secret access; restore last good Git revision.
- `gitops-sync-failed.md`: inspect Git revision, repo access, manifest rendering, AppProject permission, resource events, health; distinguish rendering failure vs rollout failure; Git revert.
- `notification-backlog-dlq.md`: inspect age/depth, receive count, worker availability, SES limits/rejection, SQS permissions; fix before redrive; acknowledge dual-write and duplicate limitations.
- `teardown.md`: approved cleanup, resources retained, verification commands.

### Checkpoint 115.2 — Security, cost and documentation review

- Verify no public RDS, no public Notification/Argo/Grafana/Prometheus, no public S3, no long-lived AWS keys, scoped workload IAM, expected network rules, numeric non-root containers, probes, and pinned dependencies/images. Review repository for `.env`, keys, state, kubeconfig, credentials and personal data (include history if applicable). If a secret was exposed, rotate/revoke rather than only deleting a file.
- Review budget/Cost Explorer and tagged resources. Record actual costs if available (billing data may lag); do not guess or promise zero cost. Document Single-AZ RDS, one NAT, short retention, non-durable metrics, duplicate delivery possibility, DB/SQS dual-write gap, schema-migration limits and frontend auth/rate-limit trade-offs.
- Write final root README: project overview, architecture link, how to run locally, Terraform bootstrap, GitOps repo layout, CI/CD flow, security decisions, SQS failure/retry behavior, observability, lessons learned, reproduction and cleanup instructions. Update `social-app/docs/ARCHITECTURE.md` to distinguish HTTP local and SQS dev mode so old docs don't conflict. Include selected redacted evidence, not all command outputs. Create a professional architecture diagram if desired; the Markdown diagrams are sufficient for initial documentation.

### Checkpoint 115.3 — Interview readiness

Prepare concise answers that reference implemented evidence. Recommended practice questions:

| Topic | Question |
| --- | --- |
| GitOps | What are the four principles and how does Argo CD reconcile Git to EKS? |
| Ownership | Why Terraform vs Argo CD vs GitHub Actions? |
| Repo design | Why one repo and Kustomize overlays? When would you split repos? |
| Deployment | Why immutable digests, reviewable GitOps PRs and path filters? |
| Drift | How is Argo self-heal different from Kubernetes Pod self-heal? |
| Rollback | Why Git revert, and what about incompatible database migrations? |
| Secrets | How does Pod Identity + CSI prevent static AWS credentials? What alternatives exist? |
| Networking | Why public ALB, private nodes/RDS and internal Notification? |
| SQS | Why Standard, long polling, visibility timeout and DLQ? When would FIFO be appropriate? |
| Consistency | What if the DB commits but enqueue fails? What if SES accepts but delete fails? |
| Monitoring | Why CloudWatch plus Prometheus/Grafana? How do you distinguish queue lag from HTTP failure? |
| Resilience | What happens if GitHub, Argo CD or Notification is unavailable? |
| Production | What would you change for HA, security, data recovery, and scale? |

Practice a three-minute project walkthrough: problem -> architecture -> release flow -> queue failure drill -> observability -> trade-offs. Explain what you personally implemented and what remains deferred. Record two short incident stories using situation, task, action, result, and real measured data where available. No invented production usage or uptime.

### Checkpoint 115.4 — Final evidence and ordered teardown

Before any destructive operation verify current AWS identity, Terraform state key and cluster context. Ensure all required evidence is captured, any data that must be kept is backed up, and the operator explicitly approves deleting lab resources. Do not run destruction against shared resources or live application data.

1. Stop delivery triggers / protect the GitOps branch against accidental redeploy. Remove or disable root application bootstrap/reconciliation as needed so resources cannot be recreated unexpectedly.
2. Remove Auth Ingress from Git, reconcile/prune and verify ALB, target groups and related controller resources are gone while the ALB controller is still running. Resolve stuck finalizers through the proper controller, not blind finalizer removal. Remove API alias through Terraform with awareness of DNS ownership.
3. Stop workload consumers after deciding what to do with test messages. Verify the dev queue and DLQ contents/counts; preserve any required data intentionally. Remove app and monitoring Applications with deliberate cascade behavior, then monitoring stack and platform releases/add-ons in dependency order. Do not destroy Argo before its managed resources and AWS controller cleanup are complete. Inspect PVCs and underlying volumes.
4. Review RDS snapshot/retention/deletion protection settings and CloudFront deletion dependencies. Decide explicitly whether to retain snapshots, ECR images, log groups, S3 content, SES identity or DNS records; retained resources may cost money. Do not use force deletion on a shared bucket/repository.
5. Terraform destroy the project dev root after reviewing saved plan and dependency order; keep state bucket/locking and shared GitHub OIDC provider unless separately approved. A saved destroy plan can contain sensitive metadata; keep it out of Git.

```bash
aws sts get-caller-identity
kubectl config current-context
terraform -chdir="$TF_ROOT" state list
terraform -chdir="$TF_ROOT" plan -destroy -out=dev-destroy.tfplan
# Review plan and explicitly confirm intended lab deletion before applying:
terraform -chdir="$TF_ROOT" apply dev-destroy.tfplan
```

6. Verify cleanup using exact project resource identifiers/tags in the intended AWS region and `us-east-1` where appropriate. Do not assume all listed resources belong to this project. Check any controller-created ALBs, NAT Gateways, Elastic IPs, EBS volumes, EKS nodes/cluster, RDS, ECR, SQS/DLQ, CloudFront distributions, S3, ACM and log groups. Record intentionally retained items and cost implications.

```bash
aws eks list-clusters
aws elbv2 describe-load-balancers --query 'LoadBalancers[].LoadBalancerName'
aws ec2 describe-nat-gateways --filter Name=state,Values=available,pending,deleting
aws rds describe-db-instances --query 'DBInstances[].DBInstanceIdentifier'
aws sqs list-queues --queue-name-prefix meeps-gitops-dev
aws ecr describe-repositories --query 'repositories[].repositoryName'
aws cloudfront list-distributions --query 'DistributionList.Items[].Id'
```

These are read-only inventory examples; compare against the actual project IDs and verify remaining resources separately. Do not delete unrelated infrastructure. Check billing again after data refresh. If intentionally retaining a demo environment, record explicit owner, budget and planned cleanup instead of calling teardown complete.

**Exit gate:** repository is reproducible, selected evidence and runbooks complete, final security/cost review documented, interview walkthrough practiced, cleanup verified or approved retention documented. Suggested commit: `docs: finalize gitops platform handover and operational runbooks`.

---

## 4. Final acceptance checklist

Use this only after completing the corresponding validation, not as a claim that implementation has occurred.

- [ ] Baseline and new producer/consumer tests pass; local Compose smoke passes.
- [ ] Terraform can plan/provision the isolated dev infrastructure; state and IAM are protected.
- [ ] EKS workloads use private nodes, private RDS and correctly scoped Pod Identity.
- [ ] Auth secret is mounted through CSI and no credential is committed or printed.
- [ ] Both services run on reviewed immutable ECR image digests.
- [ ] Argo CD Applications are `Synced` and `Healthy` at the intended revision.
- [ ] HTTPS frontend/API signup, login and `/me` tested, or outstanding DNS/SES blocker recorded.
- [ ] SQS enqueue, consumer acknowledgement, worker outage/recovery and DLQ retry behavior demonstrated with synthetic data.
- [ ] CI builds and opens digest PR; approved merge triggers Argo; CI never applies app manifests.
- [ ] Drift, pruning, faulty release and Git revert recovery proven.
- [ ] CloudWatch logs/dashboard and queue/ALB/RDS alarms validated.
- [ ] Prometheus targets, Grafana dashboards and at least one alert evaluation proven.
- [ ] Security/cost/limitation review and runbooks complete.
- [ ] Cleanup verified or retained resources explicitly approved.

## 5. Evidence and resumption format

Avoid an oversized evidence requirement. One daily Markdown note and a small set of representative screenshots/log summaries are sufficient. Keep evidence containing secrets, user records or account-sensitive metadata out of public Git.

```text
docs/
|-- architecture/architecture.md
|-- daily-notes/day106.md ... day115.md
|-- decisions/
|-- runbooks/handover.md
|-- troubleshooting/
|-- interview-prep/
`-- evidence/
    |-- day106/  # baseline pytest + local smoke summary
    |-- day107/  # infrastructure and queue configuration
    |-- day108/  # Argo test sync
    |-- day109/  # test summary and manifest validation
    |-- day110/  # end-to-end, queue recovery and DLQ
    |-- day111/  # CI, digest PR, Argo revision
    |-- day112/  # drift/prune/revert
    |-- day113/  # CloudWatch dashboard/alarm
    |-- day114/  # Prometheus targets, Grafana and alert
    `-- day115/  # final runbook, security/cost and cleanup
```

Daily note template:

```markdown
# Day NNN — Topic

## Goal

## Learning outcomes

## Implementation and files changed

## Commands and observed results (sanitized)

## Checkpoints
- [ ] Checkpoint ID — validation result

## Failure / diagnosis / fix

## Evidence links

## Decisions, limitations and open blockers

## Next checkpoint
```

When continuing in a new session, provide this handover, the architecture file, the latest daily note and actual command outputs for the current checkpoint. Start from the first incomplete checkpoint. Do not claim AWS resources exist based on the plan alone. Don't start the next day without confirming the previous day's exit gate or documenting a conscious exception.

## 6. Official references and deferred scope

- [OpenGitOps principles](https://opengitops.dev/)
- [Argo CD documentation](https://argo-cd.readthedocs.io/en/stable/) and [automated synchronization](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- [Flux concepts](https://fluxcd.io/flux/concepts/)
- [Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)
- [EKS best practices](https://docs.aws.amazon.com/eks/latest/best-practices/introduction.html), [Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html), [ASCP Pod Identity](https://docs.aws.amazon.com/systems-manager/latest/userguide/ascp-pod-identity-integration.html)
- [SQS Standard queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues.html), [SQS configuration](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-configure-queue-parameters.html), [transactional outbox](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)
- [GitHub Actions token behavior](https://docs.github.com/en/actions/concepts/security/github_token)
- [CloudWatch Observability add-on](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/install-CloudWatch-Observability-EKS-addon.html)
- [Prometheus documentation](https://prometheus.io/docs/), [Grafana documentation](https://grafana.com/docs/grafana/latest/)

**Deliberately deferred:** separate GitOps repo, staging/prod clusters, ApplicationSet, service mesh, Argo Rollouts, Image Updater installation, additional brokers, transactional outbox, durable consumer deduplication, production migration pipeline, distributed tracing, external paging, multi-region DR and fully managed Prometheus/Grafana. These can be evaluated in subsequent reliability/capstone work. The original Week 17 observability curriculum is broader than the selected EKS/SQS subset covered here.

**Source basis:** uploaded SocialApp ZIP and original *Meeps Cloud/Platform Engineering Roadmap*, pages 14–15. The handover describes all ten planned implementation days with checkpoints and illustrative commands/configuration, not a fully generated Terraform/Kubernetes/Python codebase. Account-specific values, dependency/chart versions, AWS region, DNS authority, SES access, available capacity and actual test results remain unverified until the relevant checkpoint is executed.
