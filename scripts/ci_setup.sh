#!/usr/bin/env bash
# CI tool setup helpers (kept out of the workflow YAML).
set -euo pipefail

OF2_REF="${OF2_REF:-fc5e8ed065ff9cd209a3bfe817911bf621119136}"
SYMBOLICATOR_REF="${SYMBOLICATOR_REF:-72fb30ae623e1c5bdbbd882accb8a58fa12ff66f}"

is_elf() {
  [ -f "$1" ] && python3 -c 'import sys; f=open(sys.argv[1],"rb"); sys.exit(0 if f.read(4)==b"\x7fELF" else 1)' "$1"
}

resolve_refs() {
  local ipsw_json ipsw_tag ipsw_url appledb_sha
  if [ -n "${IPSW_TAG:-}" ]; then
    ipsw_json="$(gh api "repos/blacktop/ipsw/releases/tags/${IPSW_TAG}")"
  else
    ipsw_json="$(gh api repos/blacktop/ipsw/releases/latest)"
  fi
  ipsw_tag="$(jq -r '.tag_name // empty' <<<"$ipsw_json")"
  ipsw_url="$(jq -r '.assets[] | select(.name | test("^ipsw_.*linux_x86_64\\.deb$")) | .browser_download_url' <<<"$ipsw_json" | head -n1)"
  appledb_sha="$(git ls-remote https://github.com/littlebyteorg/appledb.git HEAD | awk '{print $1}')"
  [ -n "$ipsw_tag" ] && [ -n "$ipsw_url" ] && [ -n "$appledb_sha" ] || {
    echo "::error::failed to resolve upstream tool revisions"; exit 1;
  }
  {
    echo "ipsw_tag=${ipsw_tag}"
    echo "ipsw_url=${ipsw_url}"
    echo "appledb_sha=${appledb_sha}"
  } >> "${GITHUB_OUTPUT:-/dev/stdout}"
}

install_ipsw() {
  mkdir -p "$HOME/.local/bin"
  if [ -n "${GITHUB_PATH:-}" ]; then
    grep -qxF "$HOME/.local/bin" "$GITHUB_PATH" || echo "$HOME/.local/bin" >> "$GITHUB_PATH"
  fi
  if ! is_elf "$HOME/.local/bin/ipsw"; then
    [ -n "${IPSW_URL:-}" ] || { echo "::error::IPSW_URL is empty"; exit 1; }
    curl -fsSL --retry 4 --retry-delay 3 -o /tmp/ipsw.deb "$IPSW_URL"
    rm -rf "$RUNNER_TEMP/ipsw-pkg" && mkdir -p "$RUNNER_TEMP/ipsw-pkg"
    dpkg-deb -x /tmp/ipsw.deb "$RUNNER_TEMP/ipsw-pkg"
    local bin_path
    bin_path="$(find "$RUNNER_TEMP/ipsw-pkg" -type f \( -path '*/usr/bin/ipsw' -o -path '*/usr/local/bin/ipsw' -o -path '*/bin/ipsw' -o -name ipsw \) | while read -r c; do if is_elf "$c"; then echo "$c"; break; fi; done | head -n1)"
    [ -n "$bin_path" ] || { echo "::error::ELF ipsw binary not found in .deb"; exit 1; }
    install -m 0755 "$bin_path" "$HOME/.local/bin/ipsw"
    rm -rf /tmp/ipsw.deb "$RUNNER_TEMP/ipsw-pkg"
  fi
  "$HOME/.local/bin/ipsw" version
}

install_appledb() {
  local dir="$HOME/.config/ipsw/appledb"
  if [ -d "$dir/.git" ]; then return 0; fi
  rm -rf "$dir" && mkdir -p "$(dirname "$dir")"
  git init -q "$dir"
  git -C "$dir" remote add origin https://github.com/littlebyteorg/appledb.git
  if [ -n "${APPLEDB_SHA:-}" ] && git -C "$dir" fetch --depth 1 origin "$APPLEDB_SHA"; then
    git -C "$dir" checkout -q --detach FETCH_HEAD
  else
    rm -rf "$dir"
    git clone -q --depth 1 https://github.com/littlebyteorg/appledb.git "$dir"
  fi
}

install_tools() {
  local cache="$HOME/.cache/offsets-db"
  mkdir -p "$cache"
  local sig="$cache/symbolicator"
  if [ ! -f "$sig/kernel/27.0/xnu.json" ]; then
    rm -rf "$sig"; git init -q "$sig"
    git -C "$sig" remote add origin https://github.com/blacktop/symbolicator.git
    git -C "$sig" fetch --depth 1 --filter=blob:none origin "$SYMBOLICATOR_REF" 2>/dev/null \
      || git -C "$sig" fetch --depth 1 --filter=blob:none origin HEAD
    git -C "$sig" checkout -q --detach FETCH_HEAD
    git -C "$sig" sparse-checkout init --cone
    git -C "$sig" sparse-checkout set kernel/27.0 kernel/27.2 kernel/27.3 kernel/27.4
  fi
  local of2="$cache/OffsetFinder2"
  if [ ! -f "$of2/terminus_profile.py" ]; then
    rm -rf "$of2"; git init -q "$of2"
    git -C "$of2" remote add origin https://github.com/c22dev/OffsetFinder2.git
    git -C "$of2" fetch --depth 1 origin "$OF2_REF" 2>/dev/null \
      || git -C "$of2" fetch --depth 1 origin HEAD
    git -C "$of2" checkout -q --detach FETCH_HEAD
    test -f "$of2/terminus_profile.py"
    test -d "$of2/terminus/resources"
  fi
}

case "${1:-}" in
  resolve) resolve_refs ;;
  ipsw) install_ipsw ;;
  appledb) install_appledb ;;
  tools) install_tools ;;
  *) echo "usage: $0 {resolve|ipsw|appledb|tools}" >&2; exit 2 ;;
esac
