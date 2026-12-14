# SocialApp on AWS EKS

This is the target design for the dev deployment. The existing SocialApp is
the application baseline. AWS deployment and SQS integration are planned.

- **Scope.** Two repositories, one EKS cluster, and one development environment
  with application namespace `meeps-dev`.
- **Infrastructure.** Terraform provisions AWS resources.
- **Delivery.** GitHub Actions validates and publishes artifacts. Argo CD keeps
  Kubernetes workloads aligned with Git.
- **Observability.** CloudWatch, Prometheus, and Grafana cover AWS infrastructure
  and application health.
- **Delivery plan.** The [implementation handover](../runbooks/handover.md)
  contains the ten-day schedule and checkpoints.

## Design objectives

- Independently build and deploy Auth and Notification without introducing a third application service.
- Route public Auth traffic through an HTTPS Application Load Balancer (ALB).
  Keep Notification, RDS, Argo CD, and monitoring endpoints private.
- Decouple signup from email delivery using Amazon SQS and a dead-letter queue (DLQ).
- Use short-lived AWS credentials, least-privilege access and no plaintext credentials in Git.
- Demonstrate Git-driven releases, reconciliation, pruning, drift correction and Git-based recovery.
- Monitor application, queue, cluster, and AWS infrastructure health
  within the dev budget.

## Application baseline and proposed changes

SocialApp has a static frontend, two FastAPI services, and PostgreSQL. Auth
currently sends a best-effort HTTP welcome request in a background task.
The dev deployment keeps the signup, login, and current-user API contracts.
[Local application architecture](../../social-app/docs/ARCHITECTURE.md)

| Component | Existing implementation | Target implementation |
| --- | --- | --- |
| Frontend | Nginx container locally; HTML, CSS and JavaScript; JWT in `sessionStorage` | Local Compose unchanged; deploy static files to private S3 behind CloudFront |
| Auth | FastAPI, bcrypt, JWT, async SQLAlchemy, PostgreSQL; listens on `8001` | EKS Deployment; publishes welcome-email events to SQS after user commit |
| Notification | FastAPI on `8002`; `welcome_email` template, console and SES v2 senders | Same image and Deployment; SQS consumer runs within the FastAPI process; HTTP welcome route local-only |
| Database | PostgreSQL 16 in Compose; `Base.metadata.create_all()` on startup | Private RDS PostgreSQL; TLS with CA verification; Git-managed one-time schema bootstrap Job; future schema migrations |
| Email | Existing Boto3 SES v2 sender or console sender | Existing sender reused by the consumer; SES in dev with verified identities |
| Message transport | `POST /api/v1/notifications/welcome` after signup response | Standard SQS queue + DLQ in dev; HTTP mode retained for local compatibility |
| Observability | Basic process logs and health routes | Structured safe logs, internal Prometheus metrics, CloudWatch dashboards and alarms |

- **Event contract.** Extend `WelcomeEmailEvent` in
  `social-app/services/notification/app/schemas.py`. Keep the existing
  `welcome_email.v1` event type.
- **AWS SDK.** Add Boto3 to Auth's dependency manifest and lockfile.
  Notification already uses Boto3.
- **Schema.** Auth initializes its schema at startup today. The baseline
  includes Alembic, and migration history is still to be established.

## Target AWS architecture

```text
                          [Browser / User]
                                 |
                     [DNS: Route 53 if authoritative]
                        /                       \
           dev.meepschat.live             api-dev.meepschat.live
                   | HTTPS                       | HTTPS
             [CloudFront]                        |
                 | OAC                           |
           [Private S3]                          |
          HTML / CSS / JS                        |
                                                 v
+---------------------------- AWS VPC ----------------------------+
| Public subnets (two AZs)                                        |
|                 [ALB :443]           [NAT Gateway]             |
|                     |                       ^                   |
|                     | IP targets :8001      | outbound HTTPS    |
|---------------------|-----------------------|-------------------|
| Private application subnets (two AZs)       |                   |
|  +---------------- Amazon EKS -------------|----------------+  |
|  | EC2 managed nodes                         |               |  |
|  | namespace: meeps-dev                      |               |  |
|  | [Auth Service] -> [Auth Pods :8001] ------+               |  |
|  |                         | SQL/TLS                        |  |
|  | [Notification Pods :8002] ---------------+               |  |
|  |   internal health/metrics Service         |               |  |
|  | [Argo CD] [Prometheus / Grafana / Alertmanager]            |  |
|  +-------------------------|---------------------------------+  |
|----------------------------|------------------------------------|
| Private database subnets   v                                    |
|               [RDS PostgreSQL :5432]                            |
|               no public access                                  |
+-----------------------------------------------------------------+

              Regional AWS APIs (outside VPC subnet boundary)

 [Auth Pods] -- SendMessage --> [SQS welcome queue]
                                    |        |
                              long polling   +-- retry limit --> [DLQ]
                                    v
                         [Notification Pods] -- SendEmail --> [SES]
                                    |                            |
                             DeleteMessage                      Inbox
                             on provider OK

 Outbound API paths use the approved NAT/egress route.
 Supporting services: ECR, IAM / Pod Identity, Secrets Manager,
 ACM, CloudWatch and Terraform remote-state S3 bucket.
 The EKS managed control plane is AWS-managed, not on worker nodes.
```

### Networking and ingress

- **Subnets.** Place public ALB, private application, and private database
  subnets across two Availability Zones. Start with two managed On-Demand EKS
  nodes and size the group for the observability workloads.
- **Outbound access.** Use one NAT Gateway for dev. Private subnets need
  routes to GitHub, ECR/S3, EKS Auth, Secrets Manager, SQS, SES, and CloudWatch.
  The shared NAT is a cost and availability trade-off. Evaluate VPC endpoints
  and per-AZ NAT for production.
- **EKS API.** Enable private access. If operators need public access, limit it
  to their trusted CIDR. Application CI/CD works through Git and ECR.
- **Ownership.** The Terraform `vpc-networking` module owns the VPC and network
  resources. Terraform also provisions EKS. The AWS Load Balancer Controller
  creates the ALB, target groups, and listener rules from the Git-managed
  Ingress.

### Traffic and access boundaries

- **Auth Ingress.** Use `ingressClassName: alb`, scheme `internet-facing`,
  target type `ip`, a regional ACM certificate, and an HTTP-to-HTTPS redirect.
  Use `/health/ready` for ALB health checks. Route only the intended Auth API
  and health paths. Keep metrics, debug, and documentation routes internal.
- **Security groups.** Allow public HTTPS and HTTP for redirection on the ALB.
  Allow Auth target traffic on `8001` from the ALB and database traffic on
  `5432` from the selected EKS workload or node security group. Use tested
  NetworkPolicy or security groups for Pods when per-Pod isolation is required.
- **Notification.** Use a private ClusterIP Service for health and metrics.
  In dev, Auth sends events through SQS. If enabling a default-deny policy,
  test DNS, AWS endpoints, ALB probes, and monitoring traffic.

### DNS, certificates and frontend

| Host | Destination | Certificate region |
| --- | --- | --- |
| `dev.meepschat.live` | CloudFront | `us-east-1` |
| `api-dev.meepschat.live` | ALB | Same region as EKS |

- **DNS.** Confirm control and availability of the dev names. Keep the
  original apex, `www`, and `api.meepschat.live` records. Use Route 53
  aliases when Route 53 is authoritative, or the existing DNS provider.
- **Certificates.** Complete ACM validation before enabling HTTPS. Create the dev DNS CNAME records in Name.com once the ALB
  and CloudFront endpoints are available.
- **Static hosting.** Block public access on S3 and grant CloudFront access
  using Origin Access Control (OAC). The frontend workflow uploads files with
  the correct content types and invalidates CloudFront after publishing.
- **Browser configuration.** Update `social-app/frontend/config.js` to use
  the dev API for the dev hostname while preserving local behavior. Set
  `CORS_ORIGINS` to the exact dev HTTPS frontend origin. Keep the existing
  JWT and `sessionStorage` approach. Evaluate stronger sessions, rate
  limiting, and WAF for a public production deployment.

## Event-driven notifications

### Signup and message lifecycle

```text
[Browser] -- POST /api/v1/auth/signup --> [Auth]
                                            |
                                 Validate + hash password
                                            |
                                Commit user to PostgreSQL
                                            |
                               Publish welcome_email.v1
                              (bounded SQS SendMessage)
                                     /            \
                              accepted           failed/unknown
                                 |                    |
                      [SQS durable message]     metric + safe log
                                 |                    |
                                 +--------+-----------+
                                          |
                               Return HTTP 201 + JWT
                                          |
                                  Browser continues

[SQS source queue] -- long poll --> [Notification consumer]
         ^                              |
         |                         Validate event
         |                              |
         |                       Render email + SES
         |                           /         \
         |                   accepted/ok     failure/invalid
         |                        |                 |
         |                  DeleteMessage     no DeleteMessage
         |                  (acknowledge)          |
         +---------------- visibility expires -----+
                                                    |
                                    receive limit reached
                                                    v
                                              [SQS DLQ]
```

- **Dev SQS mode.** Auth commits the account, then makes a short, bounded
  enqueue attempt before returning `201` and the JWT. Run blocking Boto3
  calls in a thread to keep the asyncio event loop available.
- **Enqueue failure.** Return the same success response for the committed
  account. Log the event ID in a sanitized error and add a failure counter
  during Day 114 instrumentation.
- **Local HTTP mode.** Keep the original background task. Select one transport
  per environment.

### Queue and worker configuration

| Setting | Proposed dev value |
| --- | --- |
| Source queue | `meeps-gitops-dev-welcome-email` (Standard) |
| Dead-letter queue | `meeps-gitops-dev-welcome-email-dlq` (Standard) |
| Long polling | 20 seconds |
| Visibility timeout | 60 seconds; validate against total processing time |
| Source retention | 4 days |
| DLQ retention | 14 days |
| Redrive threshold | `maxReceiveCount = 5` |
| Encryption | SSE-SQS (SQS-managed server-side encryption); enforce TLS |
| Consumer concurrency | One polling loop per single-process Notification Pod, one message per receive initially |
| Shutdown | Stop new receives, finish in-flight bounded work, use 90-second Pod termination grace and explicit SDK timeouts |

#### Receive, send, and acknowledge

- **Start the consumer.** Each Notification Pod starts one polling loop when
  `NOTIFICATION_TRANSPORT=sqs`. Run blocking Boto3 receive and delete calls
  with `asyncio.to_thread`.
- **Receive.** Start with one message per call. Set `WaitTimeSeconds=20`,
  request the approximate receive count, and put the SDK read timeout above
  the long-poll window.
- **Send.** Reuse `welcome_email()` and `get_sender().send()`.
- **Acknowledge.** Call `DeleteMessage` after `SendResult.ok`. On validation,
  SES, or delete failure, log and measure the failure safely. An
  unacknowledged message can return after the visibility timeout.
- **Handle delays.** Back off on AWS API failures. If processing takes longer
  than the visibility timeout, tune it or extend visibility before raising
  throughput.

#### Health and HTTP routes

- Keep `/health` focused on the process. Add readiness for whether the
  consumer task has started and is still running.
- Allow healthy workers to survive temporary AWS outages. Alert on polling
  failures and queue age.
- Serve the HTTP welcome route in local HTTP mode. In SQS mode, leave it
  unmounted or explicitly reject the request. Keep the internal health and
  metrics Service available in both modes.

### Message contract

```json
{
  "event_type": "welcome_email.v1",
  "event_id": "welcome_email.v1:00000000-0000-4000-8000-000000000001",
  "user_id": "00000000-0000-4000-8000-000000000001",
  "email": "test-recipient@example.com",
  "username": "testuser",
  "full_name": "Test User"
}
```

- The example uses synthetic account data. Derive `event_id` from the
  committed user ID and event type so retries can be correlated.
- Validate the version, IDs, and existing field lengths in the consumer.
  Keep passwords, hashes, JWTs, and database credentials out of messages.
- Treat the email address and name as personal data. Use synthetic test
  accounts, limit retention, and encrypt queues. Keep full-body console
  output local or sanitize it for the cloud lab.

### Reliability boundaries

- **Delivery guarantees.** Standard SQS can redeliver and reorder messages.
  Welcome emails can be processed independently. Queue and DLQ retention
  limit how long an accepted message is stored.
  [SQS Standard queues](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/standard-queues.html)
  [Queue parameters](https://docs.aws.amazon.com/AWSSimpleQueueService/latest/SQSDeveloperGuide/sqs-configure-queue-parameters.html)
- **Duplicate email.** A worker can send an email and crash before
  `DeleteMessage`. A retry can send it again. The event ID tracks retries.
  Inbox delivery happens after provider acceptance.
- **Database commit and enqueue.** Either write can succeed on its own.
  Failed or interrupted publication can leave a committed user without a
  welcome email. A timeout can also hide a successful enqueue. The DLQ only
  handles failures after enqueue. Signup remains successful once committed.
- **Deferred production work.** Write an outbox record in the same database
  transaction as the user. Publish asynchronously with retries and
  implement durable consumer deduplication. Define how to handle ambiguous
  SES outcomes, which can occur even with FIFO deduplication.
  [Transactional outbox pattern](https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html)
- **DLQ recovery.** Use the operator role to inspect sanitized failure details,
  fix the cause, and redrive at a controlled rate. Review messages for
  validity and recipient impact before replaying them.

## GitOps, CI/CD, and resource ownership

```text
[Developer] -- source PR --> [aws-eks-deploy: main]
                                  |
                       [GitHub Actions CI]
                   lint/test/build/security scan
                                  |
                          OIDC -> AWS role
                                  |
                       [ECR immutable images]
                                  |
                           obtain digest
                                  |
                     [socialapp-gitops: image-update PR]
                                  |
                   render/validate + review/merge
                                  |
                       [socialapp-gitops: main, desired state]
                                  ^
                                  | pull Git / render Kustomize
                         [Argo CD repo-server]
                                  |
                         [Application controller]
                                  |
                             reconcile
                                  v
                  [EKS Auth / Notification Deployments]
                                  |
                             live status
                                  +--> Argo CD health / sync status

[Separate Terraform workflow] --> AWS resources + platform bootstrap
[Separate frontend workflow]  --> private S3 --> CloudFront invalidation
```

### Build and release

- **Build each service independently.** GitHub Actions tests, builds, and
  scans each service image. It publishes a Git-SHA tag to that service's
  ECR repository.
- **Update the desired image.** CI opens a PR in `socialapp-gitops` that sets the immutable digest
  in the service's dev overlay. Argo CD reconciles the new version after merge.
- **Preserve PR checks.** Use a GitHub App installation token or a narrowly
  scoped alternative if the bot PR needs to trigger checks automatically.
  Use a scoped token with write access to the GitOps repository.
  Keep branch protections in place.
  [GitHub token behavior](https://docs.github.com/en/actions/concepts/security/github_token)
- **Scope CI triggers.** Use path filters and concurrency controls for service
  builds and overlay PRs. Run manifest validation separately on GitOps changes.

### Resource ownership

| Owner | Resources / responsibility |
| --- | --- |
| Terraform | Remote state, VPC, EKS, ECR, RDS, IAM, Pod Identity associations, Secrets Manager metadata, SQS/DLQ, S3, CloudFront, ACM, CloudWatch resources |
| Platform bootstrap (Terraform or pinned Helm/CLI; one owner per release) | EKS add-ons, AWS Load Balancer Controller, CSI driver/provider, Argo CD installation, namespaces, AppProjects and root Application objects |
| GitHub Actions | Test, build, scan, publish images, propose overlay updates; deploy static frontend; approved Terraform plans/applies |
| Argo CD | Auth and Notification application manifests, Ingress, ServiceAccounts, SecretProviderClass, and monitoring Helm release/resources |
| AWS controllers | ALB/target groups, dynamic volumes and other resources reconciled by their owning controllers |

### Set up Argo CD applications

- **Application manifests.** Use direct Applications `socialapp-auth` and
  `socialapp-notification` in the `argocd` namespace. Point each at its
  `applications/<service>/overlays/dev` path in `socialapp-gitops` on `main`, with destination
  namespace `meeps-dev`.
- **Project boundaries.** Restrict the application AppProject to the repository,
  destination namespace, and permitted namespaced kinds. Give monitoring a
  separate AppProject for the chart's required cluster-scoped resources.
- **Manifest tools.** Use Kustomize for Auth and Notification and Helm for
  third-party packages. Keep Kubernetes delivery definitions in `socialapp-gitops`.
  [Kustomize](https://kubernetes.io/docs/tasks/manage-kubernetes-objects/kustomization/)

### First sync and recovery

- **Bootstrap the schema once.** In wave `-2`, create the ServiceAccount,
  ConfigMap, and SecretProviderClass. Run the schema Job in wave `-1` and
  deploy Auth in wave `0`. Remove and prune the completed Job through Git.
- **Enable automated sync.** Start with manual sync. After reviewing resource
  scope, enable `automated.prune` and `automated.selfHeal`. Set
  `allowEmpty: false`.
  [Argo CD automated sync](https://argo-cd.readthedocs.io/en/stable/user-guide/auto_sync/)
- **Recover through Git.** Revert a bad change in Git to restore the previous
  desired state. Kubernetes restarts failed Pods, and Argo CD corrects drift
  in declarative resources.

## Security, identity, and secrets

```text
[GitHub Actions] -- OIDC --> [Scoped CI role] --> ECR / frontend S3

[Auth ServiceAccount] -- EKS Pod Identity --> [Auth role]
       |                                      |-- sqs:SendMessage (source only)
       |                                      +-- secretsmanager:GetSecretValue
       |                                          / DescribeSecret (Auth secret)
       +-- CSI mount: database_url, jwt_secret

[Notification ServiceAccount] -- Pod Identity --> [Notification role]
                                               |-- sqs:ReceiveMessage
                                               |-- sqs:DeleteMessage
                                               |-- sqs:GetQueueAttributes
                                               +-- ses:SendEmail (verified identity)

[ALB Controller ServiceAccount] -- IRSA --> [Dedicated controller role]
[CloudWatch agent identity] -----------------> [Dedicated telemetry role]
[Operator role] -----------------------------> DLQ inspection / redrive
```

### Workload identity

- **Application roles.** Install the EKS Pod Identity Agent. Trust
  `pods.eks.amazonaws.com` for `sts:AssumeRole` and `sts:TagSession`. Bind
  each role to its exact cluster, namespace, and ServiceAccount.
  [EKS Pod Identity](https://docs.aws.amazon.com/eks/latest/userguide/pod-identities.html)
- **Platform roles.** Use a dedicated IRSA role for the ALB controller.
  Limit the worker node role to platform duties and restrict workload access
  to EC2 instance metadata.
- **SES.** Verify the sender identity in the selected region. Use verified
  recipients or simulator addresses in the sandbox. Scope sender access to
  the SES identity and optionally `ses:FromAddress`.
  [SES production access](https://docs.aws.amazon.com/ses/latest/dg/request-production-access.html)

### Configuration and secrets

- **ConfigMaps.** Store queue URL, region, transport, application URL, and
  CORS settings as non-secret configuration.
- **Secret delivery.** Store Auth's database URL and JWT secret in Secrets
  Manager. Mount `database_url` and `jwt_secret` with the CSI driver and AWS
  Secrets and Configuration Provider using `usePodIdentity: "true"`. Keep
  secret values out of native Kubernetes Secret objects.
  [ASCP with Pod Identity](https://docs.aws.amazon.com/systems-manager/latest/userguide/ascp-pod-identity-integration.html)
- **Runtime settings.** Read the mounted files with Pydantic Settings. Give
  mounted dev secrets priority over environment values. Fail startup for
  missing or default credentials. Restart Pods deliberately after changing
  cached settings.
- **Operator setup.** Populate secret values outside Terraform. Keep them out
  of state, plans, logs, screenshots, and Git.
- **Database access.** Use RDS-managed master credentials where supported.
  Create a dedicated application role and initialize the schema once.
  Require an RDS CA bundle and TLS hostname verification with
  SQLAlchemy and asyncpg.

### Pod and dashboard access

- **Container settings.** Use a numeric non-root UID and GID, seccomp
  `RuntimeDefault`, dropped capabilities, and `allowPrivilegeEscalation: false`.
  Use a read-only filesystem where tested and writable `emptyDir` where
  required. Test probes and CSI permissions as the non-root user.
- **Namespace policy.** Apply restricted Pod Security Admission to
  `meeps-dev` after validation. Review separate policies for system and
  monitoring namespaces. Pin compatible versions, image digests, and
  dependency locks.
- **Admin access.** Keep Argo CD and Grafana private. Use authorized
  port-forwarding, disable anonymous access, rotate bootstrap credentials,
  and limit RBAC and public Kubernetes API exposure.

## Observability

```text
[Auth / Notification / Argo CD / EKS system logs]
                       |
                  [Fluent Bit] --> [CloudWatch Logs + Logs Insights]

[ALB / RDS / SQS / EKS AWS metrics] --> [CloudWatch dashboards + alarms]
                                                   |
                                             SNS optional / deferred

[Auth /metrics] [Notification /metrics] [Argo CD /metrics]
           \             |                  /
            +------------+-----------------+
                         v
                [Prometheus Operator]
              [ServiceMonitor / exporters]
                         |
                   [Prometheus]
                     /       \
                [Grafana]  [Alertmanager]
                private      private
```

### Collection and dashboards

- **CloudWatch.** Install a compatible CloudWatch Observability EKS add-on
  with Fluent Bit. Keep the required logs and infrastructure metrics.
  Review defaults and disable duplicate Prometheus collection, Application
  Signals, and OTLP features when supported and unnecessary. Use seven-day
  log retention and track ingestion cost. Terraform owns log-group policies,
  retention, dashboards, and AWS alarms.
  [CloudWatch Observability EKS add-on](https://docs.aws.amazon.com/AmazonCloudWatch/latest/monitoring/install-CloudWatch-Observability-EKS-addon.html)
- **Prometheus and Grafana.** Install a pinned `kube-prometheus-stack` chart
  through Argo CD. Scrape the app and Argo CD with ServiceMonitors. Use
  kube-state-metrics and node exporter. Set short retention, resource
  requests, and ephemeral storage for dev. Keep Prometheus, Grafana, and
  Alertmanager private. Store dashboards and alert rules in Git.
  [Prometheus documentation](https://prometheus.io/docs/introduction/overview/)
- **Application metrics.** Expose `/metrics` on both FastAPI services. Record
  HTTP rate, errors, and duration. Record Auth publish results and Notification
  poll, processing, sender, and delete outcomes. Use bounded labels such as
  service, route template, and outcome. Keep personal data, IDs, and tokens
  out of labels. Keep liveness independent of email delivery.

### Initial dev alarms

| Signal | Monitoring location | Initial dev alarm / alert |
| --- | --- | --- |
| ALB target health and 5xx | CloudWatch | Unhealthy targets sustained; 5xx above test threshold |
| RDS CPU / free storage | CloudWatch | CPU > 80% sustained; free storage below agreed threshold |
| SQS backlog age | CloudWatch | Oldest message > 120 seconds for two datapoints (tune after testing) |
| DLQ depth | CloudWatch | `ApproximateNumberOfMessagesVisible >= 1` |
| Publish failure / worker failure | Prometheus | Counter increases across 5 minutes |
| HTTP RED metrics | Prometheus/Grafana | Error ratio and p95 latency using measured baseline |
| Pod/Deployment health | Prometheus/Grafana | Unavailable replicas, restarts and unschedulable Pods |
| GitOps sync/health | Argo CD metrics | Sustained OutOfSync/Degraded or failed synchronization |

- **SQS alerts.** Allow for approximate metrics and reporting delays. Verify
  alarm state in CloudWatch and alert transitions in Alertmanager.
- **Alert routing.** Keep external notification routing optional in dev.
  Use CloudWatch for AWS signals and Prometheus for application metrics to
  avoid duplicate ingestion.

### Monitoring Applications

- **Chart.** Use `clusters/dev/applications/monitoring.yaml` to install the
  pinned Helm chart. Provide values from Git through Argo CD multi-source
  support, or select a single local wrapper chart.
- **Resources.** After the chart CRDs exist, sync
  `clusters/dev/applications/monitoring-resources.yaml` to manage dashboards,
  rules, and ServiceMonitors.

## Repository layout

| Repository | Responsibility |
| --- | --- |
| `aws-eks-deploy` | Application source, tests, Docker, Terraform, CI and architecture documentation |
| `socialapp-gitops` | Kubernetes manifests, Kustomize overlays, Argo CD Applications, platform configuration and observability |

The GitOps repository is the authoritative source of Kubernetes desired state.
Application CI proposes image digest updates through cross-repository pull requests.
Argo CD pulls and reconciles approved changes.


The project uses two Git repositories and one Terraform dev environment.
See the [repository tree](../../README.md#repository-tree) for the current
paths.

- Keep generated secrets, kubeconfigs, Terraform state and plans, local
  virtual environments, and customer data out of Git.
- Commit verified Poetry lockfiles after updating the application ignore
  rule that excludes them. Use the locked dependencies in the Docker build.

## Implementation order

| Day | Deliverable |
| --- | --- |
| 106 | GitOps foundations, baseline tests, local smoke test, architecture decisions |
| 107 | Terraform AWS foundation, including encrypted SQS/DLQ and scoped IAM |
| 108 | Argo CD installed, repo connected, AppProject, test Application |
| 109 | Producer/consumer implementation, local tests, Kustomize, secrets and schema bootstrap preparation |
| 110 | First GitOps sync, complete HTTPS signup/login/email and queue recovery proof |
| 111 | GitHub Actions CI, ECR digest PR and automatic GitOps delivery |
| 112 | Drift, pruning, rollback, image update strategies and conceptual Flux/SOPS review |
| 113 | CloudWatch logs, dashboard, ALB/RDS/SQS alarms |
| 114 | Prometheus, Grafana, Alertmanager and service/queue-worker metrics |
| 115 | Integrated failure drills, documentation, interview rehearsal and teardown |

### Acceptance checks

- Both app Applications report `Synced` and `Healthy`. An image change
  ships through Git, Argo CD corrects manual drift, and a Git revert restores
  a previous release.
- Signup and login keep working during Notification downtime. The worker
  processes an enqueued message after recovery. An unprocessable test
  message reaches the DLQ.
- CloudWatch and Prometheus show the expected signals.
- The database and monitoring services remain private. Cloud credentials
  are supplied through workload and CI identities.
- Record actual results in the daily notes and evidence folders during
  implementation.

### Example validation commands

Run these commands after configuring the AWS CLI profile, selecting the
intended account and region, and provisioning the resources. Set shell
variables to verified values before running the checks.

```bash
aws sts get-caller-identity
kubectl config current-context
kubectl get nodes
kubectl -n meeps-dev get deploy,svc,ingress,pods
argocd app get socialapp-auth
argocd app get socialapp-notification
aws sqs get-queue-attributes --queue-url "$QUEUE_URL" \
  --attribute-names ApproximateNumberOfMessages ApproximateNumberOfMessagesNotVisible
curl --fail --silent --show-error "https://${API_HOST}/health/ready"
```

## Cost and production trade-offs

- **Recurring costs.** Track the EKS control plane and nodes, NAT Gateway,
  RDS, ALB, CloudFront, logs, and monitoring compute. SQS charges by request,
  and long polling reduces empty requests.
- **Dev sizing.** Set a budget, tag resources, limit retention, and start
  with small supported instances. Keep one dev cluster, one NAT Gateway,
  and Single-AZ RDS. Check quotas and capacity before scaling or installing
  monitoring.
- **Production changes to evaluate.** Consider Multi-AZ RDS, redundant
  nodes and networking, tested backup and restore, an outbox and deduplication,
  secret rotation, stricter GitOps access controls, durable metrics, safer rollouts,
  and incident paging.

### Teardown order

1. Remove the Argo-managed Ingress. Verify the ALB is gone before deleting
   the controller or cluster.
2. Drain test queues and confirm approval before deleting them. Retain or
   snapshot required data.
3. Destroy project-specific resources and verify the state of the ALB, NAT
   Gateway, volumes, EKS, RDS, ECR, CloudFront, and intentionally retained
   resources. Preserve shared DNS, state storage, and GitHub OIDC unless
   independently confirmed unused.

See the [ordered teardown in the handover](../runbooks/handover.md#checkpoint-1154--final-evidence-and-ordered-teardown).

## Source and design notes

- **Application baseline.** The supplied SocialApp archive includes the
  local architecture, Compose setup, Dockerfile, both service trees, tests,
  and frontend configuration.
  [Local application architecture](../../social-app/docs/ARCHITECTURE.md)
- **Curriculum.** The design adapts the GitOps and introductory observability
  exercises in the *Meeps Cloud/Platform Engineering Roadmap*, pages 14–15,
  to one developer and one dev environment.
- **Open checks.** Verify versions, the AWS account, DNS authority, SES
  approval, quotas, costs, and actual test results during implementation.
