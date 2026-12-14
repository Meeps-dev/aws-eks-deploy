# ADR-005: Immutable Container Image Promotion

Date: 2026-12-14
Status: Accepted

## Context
Mutable image tags make deployments difficult to reproduce,
audit and roll back.

## Decision
Build, test and scan each service independently through CI.

Publish images to Amazon ECR using immutable Git-SHA tags.
Reference the resulting image digest in the GitOps dev overlay.

Use a narrowly scoped cross-repository credential to open
an image promotion pull request.

Validate, review and merge the change before Argo CD reconciles it.
Use manual synchronization initially, followed by automated sync
after validating resource ownership and reconciliation behavior.

Recover from unsuccessful releases by reverting the GitOps change.

## Alternatives
- Mutable latest tags.
- Direct Kubernetes deployment from CI.
- Automatic image updates without pull request review.

## Consequences
- Traceability from source commit to deployed image.
- Reproducible image selection.
- Auditable deployment history.
- Git-driven application rollback.
- Additional pull request automation and access management.

Database changes must remain compatible with application rollback.
