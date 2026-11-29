#!/usr/bin/env bash
# Run from the repository root against a locally built image.
set -euo pipefail

image=${1:-garudasense:ci}
container="garudasense-smoke-$$"
volume="$container-data"
json_python=${PYTHON:-python3}
cleanup() {
  if docker container inspect "$container" >/dev/null 2>&1; then
    if [[ $1 != 0 ]]; then docker logs "$container"; fi
    docker rm -f "$container" >/dev/null
  fi
  docker volume rm "$volume" >/dev/null 2>&1 || true
}
trap 'cleanup "$?"' EXIT

docker volume create "$volume" >/dev/null
docker run -d --name "$container" -p 127.0.0.1::8000 -v "$volume:/data" \
  -e GARUDASENSE_REQUIRE_AUTH=1 "$image" >/dev/null
base="http://$(docker port "$container" 8000/tcp)"
wait_until_ready() {
  for _ in $(seq 1 60); do
    if curl -fsS --max-time 3 "$base/healthz" >/dev/null 2>&1; then return 0; fi
    sleep 2
  done
  return 1
}

wait_until_ready
uid=$(docker exec "$container" id -u)
test "$uid" != 0
echo "Non-root startup passed (UID $uid)"
token=$(curl -fsS -H 'Content-Type: application/json' \
  -d '{"username":"operator","password":"operator123"}' "$base/api/v1/auth/login" |
  "$json_python" -c 'import json, sys; print(json.load(sys.stdin)["access_token"])')
curl -fsS -F 'file=@backend/media/surveillance_sample_1.mp4;type=video/mp4' \
  "$base/api/v1/media/upload" |
  "$json_python" -c 'import json, sys; assert json.load(sys.stdin)["status"] == "uploaded_and_active"'
curl -fsS --retry 12 --retry-all-errors --retry-delay 2 "$base/api/v1/telemetry/latest" >/dev/null
echo "Upload and replay passed"

eid=EV-CONTAINER-CI
digest=$(curl -fsS -H "Authorization: Bearer $token" \
  -X POST "$base/api/v1/evidence/seal/M-HYD-2026-01/$eid" |
  "$json_python" -c 'import json, sys; print(json.load(sys.stdin)["raw_file_sha256"])')
docker restart "$container" >/dev/null
base="http://$(docker port "$container" 8000/tcp)"
wait_until_ready
curl -fsS -X POST "$base/api/v1/evidence/$eid/verify-original" |
  "$json_python" -c 'import json, sys; p=json.load(sys.stdin); assert p["status"] == "VERIFIED_INTACT" and p["computed_sha256"] == sys.argv[1]' "$digest"
echo "Seal, container restart and persisted SHA-256 verification passed"
