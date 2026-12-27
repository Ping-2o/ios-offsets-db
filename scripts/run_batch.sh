#!/usr/bin/env bash
# Convenient batch launcher for the offsets DB pipeline.
#
# CI mode (default): triggers GitHub Actions workflow_dispatch on Ping-2o/ios-offsets-db
#   scripts/run_batch.sh --ci --devices "iPhone17,5" --builds "24A435 24A437" --batch-size 1
#   scripts/run_batch.sh --ci --devices "iPhone17,5" --version-range "27.0-27.3" --batch-size 4
#
# Local mode: runs the same plan -> fetch/extract -> ingest -> validate pipeline
# on this machine (needs `ipsw`, python3 + capstone, git, jq; mode=full needs aria2c/curl):
#   scripts/run_batch.sh --local --devices "iPhone17,5" --builds "24A435" --force
#   scripts/run_batch.sh --local --devices "iPhone17,5" --builds "24A437" --mode remote --force
#
# All arguments are forwarded as workflow inputs in --ci mode.
set -euo pipefail

HERE="$(cd "$(dirname "$0")/.." && pwd)"
REPO="${REPO:-Ping-2o/ios-offsets-db}"
WORKFLOW="${WORKFLOW:-offsets.yml}"
MODE_RUN="ci"
DEVICES="iPhone17,5"
BUILDS="24A435"
VERSION_RANGE=""
LATEST="0"
BATCH_SIZE="2"
MAX_PARALLEL="4"
MODE="remote"
EXTRACT_DYLD="false"
FORCE="false"
COMMIT_DB="true"
OF2_REF="fc5e8ed065ff9cd209a3bfe817911bf621119136"
SYMBOLICATOR_REF="72fb30ae623e1c5bdbbd882accb8a58fa12ff66f"
IPSW_TAG=""
OF2_ARGS=""
WATCH="true"
NIGHTLY_ACTION=""
SIGNING_KEY="${OFFSETS_SIGNING_KEY:-}"

usage() {
  sed -n '2,20p' "$0"
  cat <<'EOF'
Options:
  --ci | --local            run via GitHub Actions (default) or locally
  --devices "A B"           space-separated device IDs (default iPhone17,5)
  --builds "B1 B2"          space-separated build IDs or DEVICE:BUILD (empty = version-range)
  --version-range "lo-hi"   version filter when builds empty (e.g. 27.0-27.3)
  --latest N                when builds empty, latest N builds per device (0=all)
  --batch-size N            targets per matrix job (default 2)
  --max-parallel N          max parallel CI jobs (default 4)
  --mode remote|full        kernelcache-only HTTP ranges or full IPSW (+dyld)
  --extract-dyld            extract dyld cache metadata (requires --mode full)
  --force                   re-extract builds already in the DB
  --no-commit               do not commit DB updates (CI mode)
  --of2-ref SHA             OffsetFinder2 ref (default pinned)
  --symbolicator-ref SHA    symbolicator ref (default pinned)
  --ipsw-tag TAG            ipsw release tag (empty=latest)
  --of2-args "ARGS"         extra OffsetFinder2 args (e.g. "--read-sink 237,238" for fixed 27.3+ ANE)
  --signing-key PATH        Ed25519 private key for local profile signing (or env OFFSETS_SIGNING_KEY)
  --devices-file FILE       read device IDs from FILE (whitespace/comma separated, # comments skipped)
  --builds-file FILE        read build IDs from FILE (whitespace/comma separated, # comments skipped)
  --nightly-on              set repo variable OFFSETS_NIGHTLY=true (enables cron 03:17 UTC sweep)
  --nightly-off             set repo variable OFFSETS_NIGHTLY=false
  --repo OWNER/REPO         GitHub repo for --ci (default Ping-2o/ios-offsets-db)
  --no-watch                do not `gh run watch` in --ci mode
EOF
}

read_list_file() {
  sed 's/#.*//' "$1" | tr ',\n' '  ' | xargs
}

while [ $# -gt 0 ]; do
  case "$1" in
    --ci) MODE_RUN="ci"; shift ;;
    --local) MODE_RUN="local"; shift ;;
    --devices) DEVICES="$2"; shift 2 ;;
    --builds) BUILDS="$2"; shift 2 ;;
    --version-range) VERSION_RANGE="$2"; shift 2 ;;
    --latest) LATEST="$2"; shift 2 ;;
    --batch-size) BATCH_SIZE="$2"; shift 2 ;;
    --max-parallel) MAX_PARALLEL="$2"; shift 2 ;;
    --mode) MODE="$2"; shift 2 ;;
    --extract-dyld) EXTRACT_DYLD="true"; shift ;;
    --force) FORCE="true"; shift ;;
    --no-commit) COMMIT_DB="false"; shift ;;
    --of2-ref) OF2_REF="$2"; shift 2 ;;
    --symbolicator-ref) SYMBOLICATOR_REF="$2"; shift 2 ;;
    --ipsw-tag) IPSW_TAG="$2"; shift 2 ;;
    --of2-args) OF2_ARGS="$2"; shift 2 ;;
    --signing-key) SIGNING_KEY="$2"; shift 2 ;;
    --devices-file) DEVICES="$(read_list_file "$2")"; shift 2 ;;
    --builds-file) BUILDS="$(read_list_file "$2")"; shift 2 ;;
    --nightly-on) NIGHTLY_ACTION="on"; shift ;;
    --nightly-off) NIGHTLY_ACTION="off"; shift ;;
    --repo) REPO="$2"; shift 2 ;;
    --no-watch) WATCH="false"; shift ;;
    -h|--help) usage; exit 0 ;;
    *) echo "unknown option: $1" >&2; usage >&2; exit 2 ;;
  esac
done

if [ -n "$NIGHTLY_ACTION" ]; then
  command -v gh >/dev/null || { echo "gh CLI required for --nightly-*" >&2; exit 1; }
  val=false; [ "$NIGHTLY_ACTION" = "on" ] && val=true
  gh variable set OFFSETS_NIGHTLY --repo "$REPO" --body "$val"
  echo "OFFSETS_NIGHTLY=${val} on ${REPO}; configure optional vars OFFSETS_DEVICES/OFFSETS_BUILDS/OFFSETS_VERSION_RANGE/OFFSETS_LATEST/OFFSETS_BATCH_SIZE/OFFSETS_MAX_PARALLEL/OFFSETS_OF2_ARGS"
  [ -z "$DEVICES$BUILDS$VERSION_RANGE" ] && exit 0
fi

if [ "$MODE_RUN" = "ci" ]; then
  command -v gh >/dev/null || { echo "gh CLI required for --ci" >&2; exit 1; }
  args=(
    -f "devices=${DEVICES}"
    -f "builds=${BUILDS}"
    -f "version_range=${VERSION_RANGE}"
    -f "latest=${LATEST}"
    -f "batch_size=${BATCH_SIZE}"
    -f "max_parallel=${MAX_PARALLEL}"
    -f "mode=${MODE}"
    -f "extract_dyld=${EXTRACT_DYLD}"
    -f "force=${FORCE}"
    -f "commit_db=${COMMIT_DB}"
    -f "of2_ref=${OF2_REF}"
    -f "symbolicator_ref=${SYMBOLICATOR_REF}"
    -f "ipsw_tag=${IPSW_TAG}"
    -f "of2_args=${OF2_ARGS}"
  )
  echo "Triggering ${REPO} ${WORKFLOW}: devices='${DEVICES}' builds='${BUILDS}' range='${VERSION_RANGE}' batch_size=${BATCH_SIZE} mode=${MODE} force=${FORCE}"
  gh workflow run "$WORKFLOW" --repo "$REPO" "${args[@]}"
  sleep 3
  run_id="$(gh run list --repo "$REPO" --workflow "$WORKFLOW" --limit 1 --json databaseId --jq '.[0].databaseId')"
  echo "run: https://github.com/${REPO}/actions/runs/${run_id}"
  if [ "$WATCH" = "true" ]; then
    gh run watch "$run_id" --repo "$REPO" --exit-status
  fi
  exit 0
fi

# ------------------------------- local mode -------------------------------
cd "$HERE"
command -v ipsw >/dev/null || { echo "local mode needs ipsw CLI (brew install blacktop/tap/ipsw)" >&2; exit 1; }
command -v jq >/dev/null || { echo "local mode needs jq" >&2; exit 1; }
python3 -c 'import capstone' 2>/dev/null || { echo "local mode needs python3 capstone (pip install capstone)" >&2; exit 1; }

CACHE_ROOT="${XDG_CACHE_HOME:-$HOME/.cache}/offsets-db"
OF2_DIR="$CACHE_ROOT/OffsetFinder2"
SIG_DIR="$CACHE_ROOT/symbolicator/kernel"
mkdir -p "$CACHE_ROOT"
if [ ! -f "$OF2_DIR/terminus_profile.py" ]; then
  rm -rf "$OF2_DIR"; git init -q "$OF2_DIR"
  git -C "$OF2_DIR" remote add origin https://github.com/c22dev/OffsetFinder2.git
  git -C "$OF2_DIR" fetch --depth 1 origin "$OF2_REF" || git -C "$OF2_DIR" fetch --depth 1 origin HEAD
  git -C "$OF2_DIR" checkout -q --detach FETCH_HEAD
fi
if [ ! -f "$SIG_DIR/27.0/xnu.json" ]; then
  rm -rf "$CACHE_ROOT/symbolicator"; git init -q "$CACHE_ROOT/symbolicator"
  git -C "$CACHE_ROOT/symbolicator" remote add origin https://github.com/blacktop/symbolicator.git
  git -C "$CACHE_ROOT/symbolicator" fetch --depth 1 --filter=blob:none origin "$SYMBOLICATOR_REF" || git -C "$CACHE_ROOT/symbolicator" fetch --depth 1 --filter=blob:none origin HEAD
  git -C "$CACHE_ROOT/symbolicator" checkout -q --detach FETCH_HEAD
  git -C "$CACHE_ROOT/symbolicator" sparse-checkout init --cone
  git -C "$CACHE_ROOT/symbolicator" sparse-checkout set kernel/27.0 kernel/27.2 kernel/27.3 kernel/27.4
fi

PLAN="$CACHE_ROOT/local-plan.json"
force_arg=""; [ "$FORCE" = "true" ] && force_arg="--force"
python3 scripts/batch.py plan \
  --devices "$DEVICES" --builds "$BUILDS" --version-range "$VERSION_RANGE" --latest "$LATEST" \
  --batch-size "$BATCH_SIZE" --db data/offsets.db.gz --ipsw-bin ipsw $force_arg \
  --out "$PLAN"
count="$(jq -r '.target_count' "$PLAN")"
if [ "$count" = "0" ]; then echo "no targets selected"; exit 0; fi

RECORDS_DIR="$CACHE_ROOT/local-records"
mkdir -p "$RECORDS_DIR"
fail=0
while IFS= read -r t; do
  device="$(jq -r '.device' <<<"$t")"
  build="$(jq -r '.build' <<<"$t")"
  version="$(jq -r '.version // ""' <<<"$t")"
  url="$(jq -r '.url' <<<"$t")"
  key="$(printf '%s_%s' "$device" "$build" | tr ',' '_')"
  work="$CACHE_ROOT/local-work/$key"
  mkdir -p "$work"
  echo "=== local target: $device $version $build ==="
  dyld_args=()
  [ "$EXTRACT_DYLD" = "true" ] && dyld_args+=(--extract-dyld)
  if python3 scripts/fetch_extract.py --device "$device" --build "$build" --url "$url" \
       --mode "$MODE" --out-dir "$work/kc" --cache-dir "$CACHE_ROOT/kernelcache" \
       --ipsw-bin ipsw "${dyld_args[@]}" > "$work/fetch.json"; then
    kc="$(jq -r '.kernelcache' "$work/fetch.json")"
    if python3 scripts/extract_build.py --device "$device" --build "$build" --version "$version" --url "$url" \
         --kernelcache "$kc" --of2-dir "$OF2_DIR" --sig-dir "$SIG_DIR" --ipsw-bin ipsw \
         --of2-args "$OF2_ARGS" --kexts-dir "$work/kexts" --out "$work/record.json"; then
      python3 - "$work/record.json" "$work/fetch.json" "$MODE" <<'PY'
import json, sys
rec_path, fetch_path, mode = sys.argv[1:4]
rec = json.load(open(rec_path)); fetch = json.load(open(fetch_path))
rec.setdefault("source", {})["mode"] = mode
rec["source"]["kernelcache_sha256"] = fetch.get("sha256")
rec["source"]["cache_hit"] = fetch.get("cache_hit")
rec["source"]["dyld"] = fetch.get("dyld", [])
json.dump(rec, open(rec_path, "w"), indent=2); open(rec_path, "a").write("\n")
PY
      cp "$work/record.json" "$RECORDS_DIR/${key}.json"
    else
      echo "FAIL extract $device $build" >&2; fail=1
    fi
  else
    echo "FAIL fetch $device $build" >&2; fail=1
  fi
done < <(jq -c '.targets[]' "$PLAN")
[ "$fail" = "0" ] || { echo "one or more targets failed" >&2; exit 1; }

args=()
for f in "$RECORDS_DIR"/*.json; do [ -f "$f" ] && args+=(--record "$f"); done
python3 scripts/apply_aliases.py --builds-dir data/builds --aliases data/aliases.json
python3 scripts/ingest.py --builds-dir data/builds --db data/offsets.db.gz \
  --csv data/offsets.csv --kexts-csv data/kexts.csv --index data/index.json --readme data/README.md \
  --baseline baseline/known_24A435.json "${args[@]}"
python3 scripts/validate_db.py --db data/offsets.db.gz --baseline baseline/known_24A435.json
if [ -z "$SIGNING_KEY" ] || [ ! -f "$SIGNING_KEY" ]; then
  echo "local mode needs --signing-key PATH (or OFFSETS_SIGNING_KEY) to sign profiles" >&2
  exit 1
fi
rm -rf profiles
python3 scripts/export_profiles.py --db data/offsets.db.gz --out-dir profiles \
  --signing-key "$SIGNING_KEY" --public-key signing/public_key.pem
python3 scripts/validate_profiles.py --profiles profiles --db data/offsets.db.gz \
  --baseline baseline/known_24A435.json --public-key signing/public_key.pem
echo "local batch done; inspect data/offsets.db.gz, data/builds/ and profiles/"
