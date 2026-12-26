#!/usr/bin/env bash
# Fetch + extract one CI batch (targets JSON in $TARGETS). Remote mode only.
set -uo pipefail

OF2_DIR="$HOME/.cache/offsets-db/OffsetFinder2"
SIG_DIR="$HOME/.cache/offsets-db/symbolicator/kernel"
CACHE_DIR="$HOME/.cache/offsets-db/kernelcache"
DIST="$GITHUB_WORKSPACE/dist"
OF2_ARGS="${OF2_ARGS:---read-sink 237,238}"
mkdir -p "$DIST/records" "$DIST/logs"

fail=0
n=0
while IFS= read -r t; do
  n=$((n + 1))
  device="$(jq -r '.device' <<<"$t")"
  build="$(jq -r '.build' <<<"$t")"
  version="$(jq -r '.version // ""' <<<"$t")"
  url="$(jq -r '.url' <<<"$t")"
  key="$(printf '%s_%s' "$device" "$build" | tr ',' '_')"
  work="$RUNNER_TEMP/work/${key}"
  log="$DIST/logs/${key}.log"
  mkdir -p "$work"
  echo "=== [$BATCH_ID] $device $version $build ===" | tee "$log"
  if python3 scripts/fetch_extract.py \
       --device "$device" --build "$build" --url "$url" \
       --mode remote --out-dir "$work/kc" --cache-dir "$CACHE_DIR" --ipsw-bin ipsw \
       > "$work/fetch.json" 2>>"$log" \
    && python3 scripts/extract_build.py \
       --device "$device" --build "$build" --version "$version" --url "$url" \
       --kernelcache "$(jq -r '.kernelcache' "$work/fetch.json")" \
       --of2-dir "$OF2_DIR" --sig-dir "$SIG_DIR" --ipsw-bin ipsw \
       --kexts-dir "$work/kexts" --of2-args "$OF2_ARGS" \
       --out "$work/record.json" 2>>"$log"; then
    python3 - "$work/record.json" "$work/fetch.json" <<'PY'
import json, sys
rec_path, fetch_path = sys.argv[1:3]
rec = json.load(open(rec_path))
fetch = json.load(open(fetch_path))
rec.setdefault("source", {})["mode"] = "remote"
rec["source"]["kernelcache_sha256"] = fetch.get("sha256")
rec["source"]["cache_hit"] = fetch.get("cache_hit")
json.dump(rec, open(rec_path, "w"), indent=2)
open(rec_path, "a").write("\n")
PY
    cp "$work/record.json" "$DIST/records/${key}.json"
    echo "OK $device $version $build" | tee -a "$log"
  else
    echo "FAIL $device $version $build" | tee -a "$log"
    fail=1
  fi
done < <(echo "$TARGETS" | jq -c '.[]')

echo "batch $BATCH_ID: $(ls "$DIST/records" | wc -l) record(s), fail=$fail"
exit "$fail"
