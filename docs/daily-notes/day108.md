# Day 108 — Argo CD and GitOps Platform Bootstrap

## What I learned

- Argo CD architecture and reconciliation.
- Desired state versus live state.
- Sync status versus application health.
- Restricted AppProjects and read-only Git access.
- Manual synchronization and Git-based version changes.

## Implementation

- Installed AWS Load Balancer Controller 3.6.3.
- Installed Secrets Store CSI Driver 1.6.2 and AWS Provider 4.0.0.
- Verified EKS Pod Identity Agent and CSI node registration.
- Installed Argo CD v3.6.7 using Helm.
- Configured authenticated localhost access and read-only SSH.
- Bootstrapped the meeps-dev namespace and socialapp AppProject.
- Validated GitOps reconciliation using a smoke ConfigMap.

## Challenges and resolutions

- Helm repository timeouts: downloaded pinned chart packages directly.
- EKS API connectivity: refreshed restricted endpoint access.
- Missing Helm package path: recreated the temporary working directory.
- Base64 compatibility: used the --decode option.

## Outcome

Argo CD successfully detected Git changes and synchronized
the smoke Application on Amazon EKS.

Final status: Synced and Healthy.

Automated synchronization remains disabled intentionally.
No additional AWS infrastructure was provisioned.