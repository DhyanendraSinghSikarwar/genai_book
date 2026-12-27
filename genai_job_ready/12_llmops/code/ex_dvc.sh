#!/usr/bin/env bash
# Data versioning with DVC: Git stores a small pointer, DVC stores the file. Runs in a temp folder.
set -euo pipefail
d=$(mktemp -d) && cd "$d"
git init -q && git config user.email demo@example.com && git config user.name demo
dvc init -q && dvc config core.analytics false && mkdir store && dvc remote add -q -d local "$d/store"
echo '{"q": "How many leave days?", "expected": "24"}' > golden.jsonl
dvc add -q golden.jsonl && git add -A && git commit -qm "golden set v1" && git tag v1 && dvc push -q
echo '{"q": "Passwords rotate every?", "expected": "180"}' >> golden.jsonl
dvc add -q golden.jsonl && git commit -qam "golden set v2" && git tag v2 && dvc push -q
echo "pointer file in git:"; cat golden.jsonl.dvc
git checkout -q v1 && dvc checkout -q && echo "at v1: $(wc -l < golden.jsonl) case(s)"
git checkout -q v2 && dvc checkout -q && echo "at v2: $(wc -l < golden.jsonl) case(s)"
rm -rf "$d"
