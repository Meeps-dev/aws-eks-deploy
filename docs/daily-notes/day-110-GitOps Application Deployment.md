# Day 110 — GitOps Application Deployment and End-to-End Validation

**Status:** Deployment and infrastructure validation completed.

## What I learned and implemented

- Deployed Auth and Notification microservices to Amazon EKS
  using Argo CD and Kustomize.
- Configured development overlays and immutable ECR image digests.
- Validated Kubernetes sync waves, mounted secrets and database
  schema bootstrapping.
- Exposed the Auth API through an internet-facing Application
  Load Balancer with ACM TLS and HTTP-to-HTTPS redirection.
- Deployed the static frontend to private Amazon S3 through
  CloudFront using GitHub Actions and AWS OIDC.
- Configured environment-specific frontend API routing and CORS.
- Validated signup, login, JWT authentication and client-side logout.
- Verified asynchronous SQS event publishing, consumption,
  retries, dead-letter routing and SES email delivery.
- Recovered a failed welcome email using native SQS DLQ redrive.
- Confirmed Terraform convergence and Argo CD application health.

## Challenges and resolutions

| Challenge | Resolution |
|---|---|
| Argo CD rejected the Ingress resource | Extended the AppProject namespace resource allowlist |
| ALB controller encountered EC2 authorization errors | Added the required security group quota validation permission through Terraform |
| Frontend deployment skipped on the development branch | Configured an exact branch-specific GitHub OIDC trust policy |
| Frontend targeted the production API | Introduced hostname-based environment configuration |
| SES rejected the verified recipient | Authorized the exact sandbox recipient identity using a least-privilege Terraform policy |
| Welcome email exhausted its retries | Recovered the original event from the DLQ after fixing IAM |
| EKS API endpoint became unreachable | Refreshed the restricted public endpoint CIDR using the existing access script |
| Frontend incorrectly confirmed email delivery | Replaced the message with accurate asynchronous delivery information |

## Validation results

- EKS worker nodes: 2/2 Ready.
- Application deployments: 2/2 Ready.
- Application pod restarts: 0.
- Database bootstrap Job: Completed.
- Argo CD applications: 3/3 Synced and Healthy.
- Frontend HTTPS: HTTP 200.
- API readiness: HTTP 200.
- Valid login: HTTP 200.
- Invalid login and unauthenticated requests: HTTP 401.
- SQS retry attempts: 5.
- DLQ messages recovered: 1.
- Final source queue and DLQ backlog: 0.
- Welcome email: successfully received.
- Terraform validation: Passed.
- Terraform plan: No changes.

## Production limitations

- SES remains in sandbox mode.
- Sandbox recipient identities require environment-specific
  Terraform configuration.
- Transactional outbox and durable event deduplication remain
  recommended improvements.
- Client-side logout does not revoke JWTs server-side.
- Application-level observability and alerting remain upcoming work.

## Next steps

Implement monitoring, logging, dashboards and alerting using
CloudWatch, Prometheus and Grafana.