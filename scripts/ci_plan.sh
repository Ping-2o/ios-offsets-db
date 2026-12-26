#!/usr/bin/env bash
# Plan matrix batches for CI (complexity kept out of workflow YAML).
set -euo pipefail

DEVICES="${DEVICES:-iPhone17,5}"
BUILDS="${BUILDS:-24A435 24A437 24B115 24B156 24C69}"
BATCH_SIZE="${BATCH_SIZE:-2}"
FORCE="${FORCE:-false}"

args=(
  --devices "$DEVICES"
  --builds "$BUILDS"
  --batch-size "$BATCH_SIZE"
  --db data/offsets.db
  --ipsw-bin ipsw
  --out plan.json
  --github-output "${GITHUB_OUTPUT:-/dev/stdout}"
)
[ "$FORCE" = "true" ] && args+=(--force)

python3 scripts/batch.py plan "${args[@]}"

tc="$(jq -r '.target_count' plan.json)"
bc="$(jq -r '.batch_count' plan.json)"
if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "### Offsets plan: ${tc} target(s) in ${bc} batch(es)"
    jq -r '.targets[] | "- `\(.device)` `\(.version)` `\(.build)`"' plan.json
  } >> "$GITHUB_STEP_SUMMARY"
fi
cat plan.json
