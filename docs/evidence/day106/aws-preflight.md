# Day 106 — AWS Preflight Validation

## Account and Region
- Account: Meeps-Cloud-Lab
- Plan: Free (Active)
- Credits at last verification: $120
- Region: eu-west-1
- Availability Zones: 3

## Security
- Dedicated IAM administrator configured.
- Root and administrator MFA enabled.
- Administrator permanent access keys: 0.
- Temporary CLI authentication established.

## Service Quotas
- EC2 On-Demand: 5 vCPUs.
- Elastic IP addresses: 5.
- Application Load Balancers: 50.
- EKS clusters: 100.
- Proposed EKS version: 1.36.

## Cost Management
- Monthly budget: $100.
- Target credit reserve: $20.
- Actual-spend alerts: $25, $50, $75, $90, $100.
- Notification email verified.
- Cost metric: UnblendedCost.
- Credit and Refund charge types excluded.

## DNS and SES
- Domain: meepschat.live.
- Authoritative DNS provider: Name.com.
- DNS management access confirmed.
- SES sandbox enabled.
- SES email identity successfully verified.
- SES quota: 200 emails/day, 1 email/second.

## Tooling
- AWS CLI: 2.34.57
- Terraform: 1.15.8
- kubectl: 1.36.1
- Helm: 4.2.3
- Kustomize: 5.8.1
- Argo CD CLI: 3.6.6
- Docker: 29.8.0
- Docker Compose: 5.5.1
- Poetry: 2.3.1

## Outstanding Deployment Gates
- Infrastructure cost estimation.
- Free-plan resource creation eligibility.
- Remaining service quota checks.
- Kubernetes and platform add-on compatibility.

## Result
AWS preflight passed. Infrastructure provisioning remains pending.
