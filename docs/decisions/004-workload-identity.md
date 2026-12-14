# ADR-004: AWS Workload Identity and Least Privilege

Date: 2026-12-14
Status: Accepted

## Context
Long-lived AWS access keys introduce credential leakage,
rotation and privilege-management risks.

## Decision
Use GitHub OIDC federation for CI workflows.
Use EKS Pod Identity for Auth and Notification workloads.
Use IRSA for the AWS Load Balancer Controller.

Create separate IAM roles with scoped permissions per workload.
Store application credentials in AWS Secrets Manager and mount
them using Secrets Store CSI Driver and the AWS provider.

Use MFA-protected administrative access for infrastructure operations.

## Alternatives
- Static AWS access keys.
- Shared application IAM role.
- Application permissions attached to the EC2 node role.
- IRSA for every workload.

## Consequences
- Short-lived AWS credentials.
- Reduced credential exposure and workload blast radius.
- Improved permission boundaries and auditability.
- Additional identity configuration and troubleshooting.
- No plaintext credentials committed to Git or embedded in images.
