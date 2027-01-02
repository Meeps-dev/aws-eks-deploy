#!/usr/bin/env bash

set -euo pipefail

: "${SERVICE:?SERVICE is required}"
: "${AWS_REGION:?AWS_REGION is required}"
: "${AWS_ACCOUNT_ID:?AWS_ACCOUNT_ID is required}"
: "${EXPECTED_IMAGE_ID:?EXPECTED_IMAGE_ID is required}"
: "${GITHUB_SHA:?GITHUB_SHA is required}"
: "${GITHUB_OUTPUT:?GITHUB_OUTPUT is required}"

case "$SERVICE" in
  auth|notification) ;;
  *) echo "Unsupported service: $SERVICE"; exit 1 ;;
esac

REGISTRY="${AWS_ACCOUNT_ID}.dkr.ecr.${AWS_REGION}.amazonaws.com"
REPOSITORY="meeps-gitops-dev-${SERVICE}"
LOCAL_IMAGE="meeps-${SERVICE}:ci"
TAGGED_IMAGE="${REGISTRY}/${REPOSITORY}:${GITHUB_SHA}"

LOCAL_IMAGE_ID=$(docker image inspect \
  --format '{{.Id}}' "$LOCAL_IMAGE")

if [[ "$LOCAL_IMAGE_ID" != "$EXPECTED_IMAGE_ID" ]]; then
  echo "Image integrity verification failed"
  exit 1
fi

if describe_error=$(aws ecr describe-images \
    --region "$AWS_REGION" \
    --repository-name "$REPOSITORY" \
    --image-ids "imageTag=$GITHUB_SHA" \
    2>&1 >/dev/null); then
  echo "Immutable image tag already exists."
elif [[ "$describe_error" == *ImageNotFoundException* ]]; then
  aws ecr get-login-password --region "$AWS_REGION" |
    docker login --username AWS --password-stdin "$REGISTRY"

  docker tag "$LOCAL_IMAGE" "$TAGGED_IMAGE"
  if ! docker push --platform linux/amd64 "$TAGGED_IMAGE"; then
    echo "Push did not complete. Checking whether the tag is present in ECR." >&2
  fi
else
  echo "$describe_error" >&2
  exit 1
fi

RESPONSE=$(aws ecr batch-get-image \
  --region "$AWS_REGION" \
  --repository-name "$REPOSITORY" \
  --image-ids "imageTag=$GITHUB_SHA" \
  --output json)

REMOTE_IMAGE_ID=$(jq -er \
  '.images[0].imageManifest | fromjson | .config.digest' \
  <<< "$RESPONSE")

DIGEST=$(jq -er \
  '.images[0].imageId.imageDigest' \
  <<< "$RESPONSE")

if [[ "$REMOTE_IMAGE_ID" != "$LOCAL_IMAGE_ID" ]]; then
  echo "Published image does not match the scanned image"
  exit 1
fi

IMAGE_REFERENCE="${REGISTRY}/${REPOSITORY}@${DIGEST}"

echo "image_digest=$DIGEST" >> "$GITHUB_OUTPUT"
echo "image_reference=$IMAGE_REFERENCE" >> "$GITHUB_OUTPUT"

echo "Published image: $TAGGED_IMAGE"
echo "Verified digest: $DIGEST"
echo "Immutable reference: $IMAGE_REFERENCE"
