# ADR-001: Two-Repository GitOps Architecture

Date: 2026-12-14
Status: Accepted

## Context
Application development and Kubernetes deployment configuration
have different responsibilities, permissions and release lifecycles.

## Decision
Maintain two independent repositories:

- aws-eks-deploy: application source, tests, Docker, Terraform and CI.
- socialapp-gitops: Kubernetes manifests, environment overlays,
  Argo CD Applications, platform configuration and monitoring.

Argo CD reconciles Kubernetes desired state from the GitOps repository.
Terraform provisions AWS infrastructure. Name.com remains the
authoritative DNS provider.

## Alternatives
- Single application and deployment repository.
- Separate repositories for every microservice.

## Consequences
- Clear separation of responsibilities.
- Independent access controls and deployment auditing.
- Application CI does not require Kubernetes deployment credentials.
- Cross-repository authentication and coordination are required.
