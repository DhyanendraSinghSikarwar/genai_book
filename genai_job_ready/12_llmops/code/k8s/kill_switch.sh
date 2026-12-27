#!/usr/bin/env bash
# Pause the assistant in a running cluster without a deploy:  ./k8s/kill_switch.sh true|false
set -euo pipefail
k() { ${KUBECTL:-kubectl} -n llmops "$@"; }
# Anything else (say "on") would write invalid JSON and break every request.
case "${1:-}" in true|false) ;; *) echo "usage: $0 true|false" >&2; exit 2 ;; esac
new=$(k get configmap releases -o jsonpath='{.data.aliases\.json}' | sed "s/\"kill_switch\": *[a-z]*/\"kill_switch\": $1/")
k patch configmap releases --type merge -p "$(python3 -c 'import json,sys; print(json.dumps({"data": {"aliases.json": sys.argv[1]}}))' "$new")"
