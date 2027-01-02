#!/usr/bin/env bash

set -euo pipefail

: "${SERVICE:?SERVICE is required}"
: "${IMAGE_DIGEST:?IMAGE_DIGEST is required}"
: "${IMAGE_REFERENCE:?IMAGE_REFERENCE is required}"
: "${GITHUB_SHA:?GITHUB_SHA is required}"
: "${GH_TOKEN:?GH_TOKEN is required}"

case "$SERVICE" in
  auth|notification) ;;
  *) echo "Unsupported service: $SERVICE"; exit 1 ;;
esac

GITOPS_REPO="Meeps-dev/socialapp-gitops"
BASE_BRANCH="work/application-manifests"
BRANCH="promotion/dev/${SERVICE}/${GITHUB_SHA}"
EXPECTED_REPOSITORY="086486762066.dkr.ecr.eu-west-1.amazonaws.com/meeps-gitops-dev-${SERVICE}"

[[ "$IMAGE_DIGEST" =~ ^sha256:[0-9a-f]{64}$ ]]
[[ "$IMAGE_REFERENCE" == "${EXPECTED_REPOSITORY}@${IMAGE_DIGEST}" ]]

cd gitops

FILE="applications/${SERVICE}/overlays/dev/kustomization.yaml"

EXISTING_PR=$(gh pr list \
  --repo "$GITOPS_REPO" \
  --base "$BASE_BRANCH" \
  --head "$BRANCH" \
  --state open \
  --json url \
  --jq '.[0].url // ""')

if [[ -n "$EXISTING_PR" ]]; then
  echo "Promotion PR already exists: $EXISTING_PR"
  exit 0
fi

git switch -c "$BRANCH"

python3 - "$FILE" "$IMAGE_DIGEST" "$EXPECTED_REPOSITORY" <<'PY'
import re
import sys
from pathlib import Path

path = Path(sys.argv[1])
digest = sys.argv[2]
repository = sys.argv[3]
content = path.read_text()

if f"newName: {repository}" not in content:
    raise SystemExit("Unexpected image repository")

updated, count = re.subn(
    r"(?m)^([ \t]+digest:[ \t]*)sha256:[0-9a-f]{64}$",
    lambda match: match.group(1) + digest,
    content,
)

if count != 1:
    raise SystemExit("Expected exactly one image digest")

path.write_text(updated)
PY

if git diff --quiet -- "$FILE"; then
  echo "Image digest is already current"
  exit 0
fi

git diff --check
git diff -- "$FILE"

git config user.name "meeps-gitops-image-promoter[bot]"
git config user.email "meeps-gitops-image-promoter[bot]@users.noreply.github.com"

git add "$FILE"

git commit -m "deploy(dev): promote ${SERVICE} ${GITHUB_SHA:0:7}"

git push origin "$BRANCH"

gh pr create \
  --repo "$GITOPS_REPO" \
  --base "$BASE_BRANCH" \
  --head "$BRANCH" \
  --title "deploy(dev): promote ${SERVICE} ${GITHUB_SHA:0:7}" \
  --body "Automated image promotion.

Service: ${SERVICE}
Source commit: ${GITHUB_SHA}
Image: ${IMAGE_REFERENCE}

This image passed application CI and vulnerability scanning."