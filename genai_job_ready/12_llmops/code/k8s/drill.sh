#!/usr/bin/env bash
# Deploy, break a rollout on purpose, roll back. Run from the code/ folder.
set -euo pipefail
k() { ${KUBECTL:-kubectl} "$@"; }
k create namespace llmops
k -n llmops create secret generic app-secrets --from-literal=user-hash-salt=demo-only
k -n llmops create configmap releases --from-file=app/releases/
k apply -f - < k8s/app.yaml
k -n llmops rollout status deploy/policy-assistant --timeout=180s
k -n llmops get pods
echo "--- bad change: the new pods cannot load a release"
k -n llmops set env deploy/policy-assistant RELEASE_DIR=/nowhere
k -n llmops rollout status deploy/policy-assistant --timeout=40s || echo "rollout stalled, as it should"
k -n llmops get pods
k -n llmops exec deploy/policy-assistant -c app -- python -c \
  "import urllib.request as u; print(u.urlopen('http://policy-assistant/readyz').status)"
echo "--- roll back"
k -n llmops rollout undo deploy/policy-assistant
k -n llmops rollout status deploy/policy-assistant --timeout=120s
k -n llmops rollout history deploy/policy-assistant
