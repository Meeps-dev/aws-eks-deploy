# ADR-002: Kustomize and Helm

Date: 2026-12-14
Status: Accepted

## Context
Application workloads require environment-specific configuration,
while third-party platform components require reusable packaging.

## Decision
Use Kustomize bases and dev overlays for Auth and Notification.

Use pinned Helm charts for Argo CD, AWS Load Balancer Controller,
Secrets Store CSI components and kube-prometheus-stack.

Argo CD renders and reconciles application manifests and designated monitoring resources. Bootstrap components have an explicit owner to prevent competing reconciliation.

## Alternatives
- Raw Kubernetes manifests only.
- Helm charts for every application.
- Kustomize for every platform component.

## Consequences
- Reduced application configuration duplication.
- Readable environment-specific patches.
- Reusable third-party packages with pinned versions.
- Two configuration tools must be maintained and understood.
