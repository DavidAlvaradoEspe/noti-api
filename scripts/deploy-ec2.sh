#!/usr/bin/env bash
set -euo pipefail

IMAGE_URI="${1:?Usage: deploy-ec2.sh <ecr-image-uri>}"
APP_DIR="${APP_DIR:-/home/ec2-user/noti-api}"
ENV_FILE="${ENV_FILE:-${APP_DIR}/.env}"
CONTAINER_NAME="${CONTAINER_NAME:-noti-api}"
HEALTH_URL="${HEALTH_URL:-http://127.0.0.1:8000/health/ready}"
AWS_REGION="${AWS_REGION:-us-east-1}"

if [[ ! "$IMAGE_URI" =~ ^[0-9]{12}\.dkr\.ecr\.[a-z0-9-]+\.amazonaws\.com/[a-zA-Z0-9._/-]+:[a-zA-Z0-9._-]+$ ]]; then
  echo "ERROR: Invalid ECR image URI: ${IMAGE_URI}" >&2
  exit 1
fi

if [[ ! -f "$ENV_FILE" ]]; then
  echo "ERROR: ${ENV_FILE} not found." >&2
  exit 1
fi

ECR_REGISTRY="${IMAGE_URI%%/*}"
IMAGE_REPO="${IMAGE_URI%:*}"
PREV_IMAGE_ID="$(docker inspect --format='{{.Image}}' "$CONTAINER_NAME" 2>/dev/null || true)"

start_container() {
  local image_ref="$1"
  docker rm -f "$CONTAINER_NAME" >/dev/null 2>&1 || true
  docker run -d \
    --name "$CONTAINER_NAME" \
    --restart unless-stopped \
    --env-file "$ENV_FILE" \
    -p 127.0.0.1:8000:8000 \
    "$image_ref" >/dev/null
}

wait_for_ready() {
  local body=""
  for attempt in $(seq 1 20); do
    if body="$(curl -fsS --connect-timeout 2 --max-time 3 "$HEALTH_URL" 2>/dev/null)"; then
      echo "==> Readiness check passed on attempt ${attempt}:"
      echo "$body"
      return 0
    fi
    sleep 1
  done
  return 1
}

echo "==> Logging in to Amazon ECR (${ECR_REGISTRY} in ${AWS_REGION})..."
aws ecr get-login-password --region "$AWS_REGION" \
  | docker login --username AWS --password-stdin "$ECR_REGISTRY"

echo "==> Pulling immutable image ${IMAGE_URI}..."
docker pull "$IMAGE_URI"

echo "==> Applying Alembic migrations against RDS..."
docker run --rm --env-file "$ENV_FILE" "$IMAGE_URI" python -m alembic upgrade head

echo "==> Starting container ${CONTAINER_NAME} with ${IMAGE_URI} and waiting for readiness (${HEALTH_URL})..."
if start_container "$IMAGE_URI" && wait_for_ready; then
  docker images "$IMAGE_REPO" --format '{{.Repository}}:{{.Tag}}' \
    | grep -Fxv "$IMAGE_URI" \
    | grep -v '<none>' \
    | xargs -r docker rmi >/dev/null 2>&1 || true
  docker image prune -f >/dev/null 2>&1 || true
  echo "==> Deploy of ${IMAGE_URI} completed successfully."
  exit 0
fi

echo "ERROR: Deployment failed for ${IMAGE_URI}. Container logs:" >&2
docker logs --tail 50 "$CONTAINER_NAME" >&2 || true

if [[ -n "$PREV_IMAGE_ID" ]]; then
  echo "==> Rolling back ${CONTAINER_NAME} to previous image ${PREV_IMAGE_ID}..." >&2
  if start_container "$PREV_IMAGE_ID" && wait_for_ready; then
    echo "==> Rollback succeeded; service restored to previous image." >&2
  else
    echo "ERROR: Rollback container also failed to start or become ready." >&2
  fi
fi

exit 1
