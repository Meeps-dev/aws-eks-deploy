# AWS EKS GitOps Deployment

This repository contains the existing Social App and the scaffold for its
Amazon EKS development environment.

- **Local app.** The frontend, Auth, Notification, and PostgreSQL run through
  Docker Compose. [Social App README](social-app/README.md)
- **Deployment plan.** Terraform will define the AWS infrastructure, including
  the VPC network and SQS queues. GitHub Actions will handle CI, and Argo CD
  will reconcile the Kubernetes workloads.

## Repository tree

The tree shows the main app paths and the empty files for planned deployment,
runbook, and evidence work. Empty evidence folders are kept with placeholders.

```text
aws-eks-gitops-deployment/
├── social-app/
│   ├── .env.example
│   ├── Dockerfile
│   ├── Makefile
│   ├── README.md
│   ├── compose.yml
│   ├── docs/
│   │   └── ARCHITECTURE.md
│   ├── frontend/
│   ├── scripts/
│   └── services/
│       ├── auth/
│       └── notification/
├── infrastructure/
│   └── terraform/
│       ├── bootstrap/
│       │   ├── backend.tf
│       │   ├── main.tf
│       │   ├── outputs.tf
│       │   ├── providers.tf
│       │   ├── variables.tf
│       │   └── versions.tf
│       ├── environments/
│       │   └── dev/
│       │       ├── backend.example.s3.tfbackend
│       │       ├── backend.tf
│       │       ├── main.tf
│       │       ├── outputs.tf
│       │       ├── providers.tf
│       │       ├── variables.tf
│       │       └── versions.tf
│       └── modules/
│           ├── ecr/
│           │   ├── main.tf
│           │   ├── outputs.tf
│           │   ├── variables.tf
│           │   └── versions.tf
│           ├── eks/
│           │   ├── main.tf
│           │   ├── outputs.tf
│           │   ├── variables.tf
│           │   └── versions.tf
│           ├── frontend/
│           │   ├── main.tf
│           │   ├── outputs.tf
│           │   ├── variables.tf
│           │   └── versions.tf
│           ├── iam/
│           │   ├── main.tf
│           │   ├── outputs.tf
│           │   ├── variables.tf
│           │   └── versions.tf
│           ├── monitoring/
│           │   ├── main.tf
│           │   ├── outputs.tf
│           │   ├── variables.tf
│           │   └── versions.tf
│           ├── rds/
│           │   ├── main.tf
│           │   ├── outputs.tf
│           │   ├── variables.tf
│           │   └── versions.tf
│           ├── sqs/
│           │   ├── main.tf
│           │   ├── outputs.tf
│           │   ├── variables.tf
│           │   └── versions.tf
│           └── vpc-networking/
│               ├── main.tf
│               ├── outputs.tf
│               ├── variables.tf
│               └── versions.tf
├── gitops/
│   ├── apps/
│   │   ├── auth/
│   │   │   ├── base/
│   │   │   │   ├── configmap.yaml
│   │   │   │   ├── deployment.yaml
│   │   │   │   ├── kustomization.yaml
│   │   │   │   ├── service-account.yaml
│   │   │   │   └── service.yaml
│   │   │   └── overlays/
│   │   │       └── dev/
│   │   │           ├── ingress.yaml
│   │   │           ├── kustomization.yaml
│   │   │           ├── schema-bootstrap-job.yaml
│   │   │           └── secret-provider-class.yaml
│   │   ├── notification/
│   │   │   ├── base/
│   │   │   │   ├── configmap.yaml
│   │   │   │   ├── deployment.yaml
│   │   │   │   ├── kustomization.yaml
│   │   │   │   ├── service-account.yaml
│   │   │   │   └── service.yaml
│   │   │   └── overlays/
│   │   │       └── dev/
│   │   │           └── kustomization.yaml
│   │   └── smoke/
│   │       ├── configmap.yaml
│   │       └── kustomization.yaml
│   ├── argocd/
│   │   ├── applications/
│   │   │   ├── auth.yaml
│   │   │   ├── monitoring-resources.yaml
│   │   │   ├── monitoring.yaml
│   │   │   ├── notification.yaml
│   │   │   └── smoke.yaml
│   │   ├── monitoring-project.yaml
│   │   ├── project.yaml
│   │   └── values.yaml
│   └── observability/
│       ├── alerts/
│       │   └── prometheus-rules.yml
│       ├── dashboards/
│       ├── grafana/
│       │   └── datasources.yml
│       ├── monitors/
│       ├── prometheus/
│       │   └── prometheus.yml
│       ├── kustomization.yaml
│       └── values.yaml
├── .github/
│   └── workflows/
│       ├── auth-ci.yml
│       ├── frontend-deploy.yml
│       ├── gitops-validation.yml
│       ├── notification-ci.yml
│       ├── terraform-apply.yml
│       └── terraform-plan.yml
├── docs/
│   ├── architecture/
│   │   └── architecture.md
│   ├── daily-notes/
│   │   ├── day106.md
│   │   ├── day107.md
│   │   ├── day108.md
│   │   ├── day109.md
│   │   ├── day110.md
│   │   ├── day111.md
│   │   ├── day112.md
│   │   ├── day113.md
│   │   ├── day114.md
│   │   └── day115.md
│   ├── decisions/
│   ├── evidence/
│   │   ├── day106/
│   │   ├── day107/
│   │   ├── day108/
│   │   ├── day109/
│   │   ├── day110/
│   │   ├── day111/
│   │   ├── day112/
│   │   ├── day113/
│   │   ├── day114/
│   │   └── day115/
│   ├── interview-prep/
│   ├── runbooks/
│   │   ├── application-unavailable.md
│   │   ├── gitops-sync-failed.md
│   │   ├── handover.md
│   │   ├── notification-backlog-dlq.md
│   │   └── teardown.md
│   └── troubleshooting/
│       └── gitops-recovery.md
├── .gitignore
├── AGENTS.md
└── README.md
```

## Project docs

- **Architecture.** AWS design, SQS delivery, GitOps flow, and monitoring.
  [Deployment architecture](docs/architecture/architecture.md)
- **Handover.** Implementation order, daily checkpoints, and verification steps.
  [Implementation handover](docs/runbooks/handover.md)
