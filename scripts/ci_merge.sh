#!/usr/bin/env bash
# Merge CI artifacts -> validate DB -> sign/export profiles -> package lara -> commit.
set -euo pipefail

LARA_DEVICE="${LARA_DEVICE:-iPhone17,5}"
LARA_BUILD="${LARA_BUILD:-24A435}"
TARGET_COUNT="${TARGET_COUNT:-?}"
BATCH_COUNT="${BATCH_COUNT:-?}"
RUN_ID="${RUN_ID:-local}"

mapfile -t records < <(find artifacts -name '*.json' | sort)
[ "${#records[@]}" -gt 0 ] || { echo "::error::No records downloaded from extract jobs"; exit 1; }
args=()
for f in "${records[@]}"; do args+=(--record "$f"); done

python3 scripts/ingest.py \
  --builds-dir data/builds --db data/offsets.db \
  --csv data/offsets.csv --kexts-csv data/kexts.csv \
  --index data/index.json --readme data/README.md \
  --baseline baseline/known_24A435.json "${args[@]}"
python3 scripts/validate_db.py --db data/offsets.db --baseline baseline/known_24A435.json

if [ -z "${SIGNING_KEY:-}" ]; then
  echo "::error::OFFSETS_SIGNING_KEY repository secret is not set; refusing to publish unsigned profiles"
  exit 1
fi
key="$RUNNER_TEMP/offsets_signing_key.pem"
umask 077
printf '%s\n' "$SIGNING_KEY" > "$key"
chmod 600 "$key"
openssl pkey -in "$key" -noout
openssl pkey -in "$key" -pubout -out "$RUNNER_TEMP/derived_pub.pem"
cmp -s "$RUNNER_TEMP/derived_pub.pem" signing/public_key.pem || {
  echo "::error::signing secret does not match committed signing/public_key.pem"; exit 1;
}

rm -rf profiles
python3 scripts/export_profiles.py --db data/offsets.db --out-dir profiles \
  --signing-key "$key" --public-key signing/public_key.pem
python3 scripts/validate_profiles.py --profiles profiles --db data/offsets.db \
  --baseline baseline/known_24A435.json --public-key signing/public_key.pem
python3 scripts/package_lara.py --db data/offsets.db --profiles-dir profiles \
  --public-key signing/public_key.pem --out-dir dist/lara \
  --device "$LARA_DEVICE" --build "$LARA_BUILD" | tee dist_lara_summary.json
cat dist/lara/build_check.log

git config user.name 'github-actions[bot]'
git config user.email '41898282+github-actions[bot]@users.noreply.github.com'
git add -- data/ profiles/
if git diff --cached --quiet; then
  echo "No database/profile changes to commit"
else
  git commit -m "chore(offsets): update offsets DB + signed profiles (${TARGET_COUNT} target(s), ${BATCH_COUNT} batch(es), run ${RUN_ID})"
  pushed=0
  for attempt in 1 2 3 4 5; do
    if git push; then pushed=1; break; fi
    echo "push failed (attempt $attempt); rebasing"
    git fetch origin "${GITHUB_REF_NAME}"
    git rebase --autostash "origin/${GITHUB_REF_NAME}" || { git rebase --abort 2>/dev/null || true; exit 1; }
  done
  [ "$pushed" = "1" ] || { echo "::error::Failed to push DB changes"; exit 1; }
  git log -1 --oneline
fi

if [ -n "${GITHUB_STEP_SUMMARY:-}" ]; then
  {
    echo "### Offsets merged"
    echo "- targets: ${TARGET_COUNT}, batches: ${BATCH_COUNT}"
    echo "- DB + profiles validated/signed: PASS"
    echo "- lara drop-in: \`${LARA_DEVICE}\` \`${LARA_BUILD}\` (compile/dispatch PASS)"
    echo "```"
    cat data/README.md
    echo "```"
  } >> "$GITHUB_STEP_SUMMARY"
fi
