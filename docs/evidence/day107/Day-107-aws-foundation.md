# Day 107 — Terraform AWS Infrastructure Foundation

## Objective

Provision a secure, modular and cost-conscious AWS foundation
for a microservices application deployed through GitOps and Argo CD.

**Environment:** Development
**AWS Region:** eu-west-1
**Infrastructure ownership:** Terraform

## Infrastructure provisioned

| Component | Configuration |
|---|---|
| Terraform backend | Private, encrypted, versioned S3 with native state locking |
| Networking | VPC spanning two AZs with six subnets |
| NAT Gateway | Single NAT for private application subnet egress |
| Amazon EKS | Kubernetes 1.36 |
| Managed node group | Two private t3.small nodes |
| Core add-ons | VPC CNI, CoreDNS, kube-proxy, Pod Identity Agent |
| Amazon ECR | Immutable Auth and Notification repositories |
| Amazon RDS | Private encrypted PostgreSQL 16, Single-AZ |
| Amazon SQS | Standard welcome-email queue and DLQ |
| IAM | Workload roles, controller IRSA and CI publisher roles |
| GitHub Actions | OIDC-based temporary AWS authentication |
| Secrets Manager | Application secret metadata |
| AWS SES | Verified domain identity |
| Amazon S3 | Private frontend artifact bucket |
| CloudFront | OAC-protected origin and custom-domain HTTPS |
| ACM | Regional API certificate and us-east-1 frontend certificate |
| DNS | Name.com |

## Security decisions

- No public IP addresses on EKS worker nodes.
- Private database with restricted PostgreSQL ingress.
- Short-lived AWS credentials instead of static access keys.
- Dedicated workload identities following least privilege.
- Private S3 origin accessible through CloudFront OAC.
- EKS public endpoint restricted to a single administrator IPv4 /32.
- Private EKS endpoint enabled for internal connectivity.

## Challenges and resolutions

### AWS account verification and ACM authorization

ACM certificate requests through Terraform encountered KMS
authorization errors. CloudFront provisioning also encountered
account verification restrictions.

After AWS Support verified the account, certificates were requested
successfully through the AWS Console, validated through Name.com
DNS and imported into Terraform state.

### CloudFront certificate integration

Created the distribution using its default certificate before
attaching the issued custom-domain certificate and reconciling
the configuration with Terraform.

### Terraform configuration cleanup

Removed temporary infrastructure recovery flags and migrated
three resource addresses without recreating existing resources.

Restored the CloudFront OAC reference and eliminated unnecessary
conditional resource definitions.

### Dynamic administrator IP addresses

Implemented scripts/eks-access.sh to:

- Detect the current public IPv4 address.
- Update the EKS endpoint to allow only that address.
- Wait for AWS to confirm the update.
- Synchronize the ignored local Terraform CIDR variable.
- Refresh kubeconfig using the administrator IAM role.
- Verify Kubernetes connectivity.

Removed the dedicated CloudShell networking resources.

The access script is an intentional operational exception to
Terraform ownership. Terraform and the script must not run
concurrently.

## Verification evidence

| Check | Result |
|---|---|
| Terraform refactoring | 0 additions, 0 modifications, 0 destructions |
| Resource address migrations | 3 completed |
| EKS managed nodes | 2 Ready |
| Frontend HTTPS smoke test | Passed |
| HTTP-to-HTTPS redirect | 301 |
| Direct anonymous S3 access | 403 Forbidden |
| Temporary smoke-test object | Removed |
| Final infrastructure drift check | No changes |

## Cost and availability trade-offs

- AWS Free account plan retained.
- Project budget: USD 100.
- Last observed credits on 19 December 2026: USD 183.14.
- Budget-reported actual usage: approximately USD 14.84.
- Single NAT Gateway introduces an Availability Zone dependency.
- Single-AZ RDS does not provide Multi-AZ database failover.

For production, use resilient NAT architecture, Multi-AZ RDS,
appropriate scaling, backups and controlled private administration.

## Ownership boundaries

- Terraform: AWS infrastructure.
- GitHub Actions: application validation, builds and artifact publication.
- Argo CD: Kubernetes desired-state reconciliation.
- Name.com: external DNS management.

## Outcome

The AWS foundation is ready for GitOps platform bootstrapping.
Application workloads, the Application Load Balancer and API
traffic routing are deferred to subsequent deployment checkpoints.

## Managed resource inventory

- Development: 83
- Bootstrap: 6
