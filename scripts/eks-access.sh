#!/usr/bin/env bash

set -euo pipefail
umask 077

export AWS_PROFILE=meeps-cloud-admin
export AWS_REGION=eu-west-1
export AWS_DEFAULT_REGION="$AWS_REGION"
export AWS_PAGER=""
unset AWS_DEFAULT_PROFILE AWS_ACCESS_KEY_ID AWS_SECRET_ACCESS_KEY AWS_SESSION_TOKEN

fail() {
  printf 'ERROR: %s\n' "$*" >&2
  exit 1
}

describe_cluster() {
  aws eks describe-cluster --name "$CLUSTER" --query cluster --output json
}

check_endpoint() {
  jq -e '
    .resourcesVpcConfig |
    .endpointPublicAccess == true and
    .endpointPrivateAccess == true and
    (.publicAccessCidrs |
      type == "array" and length == 1 and
      (.[0] | test("^([0-9]{1,3}\\.){3}[0-9]{1,3}/32$")))
  ' <<< "$1" >/dev/null || fail "Expected public and private access with one IPv4 /32. Review the cluster endpoint configuration."
}

wait_for_update() {
  local update_id="$1" update status
  local deadline=$((SECONDS + 600))

  while (( SECONDS < deadline )); do
    update="$(aws eks describe-update --name "$CLUSTER" --update-id "$update_id" --query update --output json)"
    status="$(jq -r '.status' <<< "$update")"
    case "$status" in
      Successful) return ;;
      InProgress) sleep 10 ;;
      *)
        jq -r '.errors[]? | .errorMessage' <<< "$update" >&2
        fail "EKS update $update_id ended with status $status."
        ;;
    esac
  done

  fail "EKS update $update_id is still pending. Rerun when the cluster is active."
}

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT/infrastructure/terraform/environments/dev"

ACCESS_FILE="access.auto.tfvars.json"
git check-ignore -q -- "$ACCESS_FILE" || fail "Ignore $ACCESS_FILE before running this script."

LOCK_DIR=".terraform/eks-access.lock"
[[ -d .terraform ]] || fail "Run terraform init for the dev environment first."
mkdir "$LOCK_DIR" 2>/dev/null || fail "Another access update may be running. Check $LOCK_DIR."
ACCESS_TEMP="$LOCK_DIR/access.auto.tfvars.json"
trap 'rm -f -- "$ACCESS_TEMP"; rmdir "$LOCK_DIR"' EXIT
trap 'exit 130' INT
trap 'exit 143' TERM

if [[ -e "$ACCESS_FILE" ]]; then
  jq -e 'type == "object" and keys == ["cluster_endpoint_public_access_cidrs"]' \
    "$ACCESS_FILE" >/dev/null || fail "$ACCESS_FILE contains unexpected settings."
fi

if ! ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"; then
  aws login --profile "$AWS_PROFILE"
  ACCOUNT="$(aws sts get-caller-identity --query Account --output text)"
fi

CLUSTER="$(terraform output -raw cluster_name)"
ROLE="$(terraform output -raw eks_administrator_role_arn)"
[[ -n "$CLUSTER" && "$ROLE" == arn:aws:iam::"$ACCOUNT":role/* ]] || \
  fail "Terraform's cluster or administrator role does not match AWS profile $AWS_PROFILE."

IP="$(curl -4fsS --max-time 15 https://checkip.amazonaws.com)"
CIDR="$(python3 -c '
import ipaddress
import sys

address = ipaddress.IPv4Address(sys.argv[1].strip())
if not address.is_global or address.is_multicast:
    sys.exit("Expected a public IPv4 address.")
print(f"{address}/32")
' "$IP")"

CONFIG="$(describe_cluster)"
check_endpoint "$CONFIG"

if jq -e --arg cidr "$CIDR" '.resourcesVpcConfig.publicAccessCidrs == [$cidr]' <<< "$CONFIG" >/dev/null; then
  printf 'Current public IP is already allowed.\n'
else
  jq -e '.status == "ACTIVE"' <<< "$CONFIG" >/dev/null || \
    fail "The cluster already has an operation in progress. Rerun when it is active."

  printf 'Updating the EKS public endpoint to allow %s.\n' "$CIDR"
  VPC_UPDATE="$(jq -cn --arg cidr "$CIDR" '{publicAccessCidrs: [$cidr]}')"
  UPDATE_ID="$(aws eks update-cluster-config --name "$CLUSTER" --resources-vpc-config "$VPC_UPDATE" \
    --query update.id --output text)"
  [[ -n "$UPDATE_ID" && "$UPDATE_ID" != None ]] || fail "EKS did not return an update ID."
  wait_for_update "$UPDATE_ID"

  CONFIG="$(describe_cluster)"
  check_endpoint "$CONFIG"
  jq -e --arg cidr "$CIDR" '.resourcesVpcConfig.publicAccessCidrs == [$cidr]' <<< "$CONFIG" >/dev/null || \
    fail "The current hotspot CIDR is not yet visible in EKS. Rerun once the update has propagated."
fi

# Record the confirmed AWS value for subsequent Terraform plans.
jq -cn --arg cidr "$CIDR" '{cluster_endpoint_public_access_cidrs: [$cidr]}' > "$ACCESS_TEMP"
mv -f -- "$ACCESS_TEMP" "$ACCESS_FILE"

aws eks update-kubeconfig \
  --region "$AWS_REGION" \
  --name "$CLUSTER" \
  --role-arn "$ROLE" \
  --alias meeps-gitops-dev

kubectl --context meeps-gitops-dev --request-timeout=30s get nodes
