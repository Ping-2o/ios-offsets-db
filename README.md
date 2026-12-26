# ios-offsets-db — batch iOS firmware offset extraction (CI + SQLite)

GitHub Actions pipeline that extracts kernel/kext/ANE offsets across iOS firmwares
in batches, validates them fail-closed, and stores them in a queryable database
(`data/offsets.db` + per-build JSON + CSV).

**No Apple firmware binaries are committed or uploaded as artifacts.** The workflow
downloads kernelcaches/IPSWs from Apple's public CDN at runtime, keeps only JSON
records/logs/SQLite in git, and caches downloads/extractions in the Actions cache.
Kext files extracted for hashing stay in the ephemeral runner work dir.

## Quick start (run batches yourself)

```bash
# 1) GitHub Actions (workflow_dispatch) via gh
gh workflow run offsets.yml --repo Ping-2o/ios-offsets-db \
  -f devices="iPhone17,5" -f builds="24A435 24A437" -f batch_size=1

# 2) Convenience launcher (CI mode by default; prints run URL and watches)
scripts/run_batch.sh --ci --devices "iPhone17,5" --builds "24A435 24A437" --batch-size 1

# 3) Version-range batch (resolved from ipsw.me; builds empty)
scripts/run_batch.sh --ci --devices "iPhone17,5" --version-range "27.0-27.3" --batch-size 2 --max-parallel 4

# 4) Full IPSW mode (+dyld cache metadata)
scripts/run_batch.sh --ci --devices "iPhone17,5" --builds "24A435" --mode full --extract-dyld

# 5) Local run (same scripts; needs ipsw CLI, python3 + capstone, jq)
scripts/run_batch.sh --local --devices "iPhone17,5" --builds "24A437" --force --mode remote
```

Workflow inputs (`workflow_dispatch`): `devices`, `builds` (supports `DEVICE:BUILD`
tokens; empty = resolve via `version_range`/`latest` from ipsw.me), `version_range`,
`latest`, `batch_size`, `max_parallel`, `mode` (`remote`/`full`), `extract_dyld`,
`force`, `commit_db`, `of2_ref`, `symbolicator_ref`, `ipsw_tag`.

`remote` mode uses `ipsw extract --kernel --remote` (HTTP range reads, ~10–30 s and
~74 MB per kernelcache instead of a ~9 GB IPSW). `full` mode downloads the whole
IPSW with aria2c (fallback curl) and extracts kernelcache (+ `--dyld-arch arm64e`
when `extract_dyld=true`). Builds already in `data/offsets.db` are skipped unless
`force=true`.

## Pipeline

1. **prepare** — resolves pinned tool revisions (`blacktop/ipsw` release, AppleDB
   HEAD, OffsetFinder2, symbolicator), caches/installs `ipsw` + AppleDB, runs
   `scripts/batch.py plan` to resolve public IPSW URLs (AppleDB local checkout
   first, AppleDB `--api` fallback, then ipsw.me) and chunk targets into matrix
   batches (`batch_size` targets per leg, `max_parallel` legs).
2. **extract** (matrix, one job per batch) — caches `ipsw`, symbolicator 27.x
   signatures (sparse `kernel/27.0..27.4`), OffsetFinder2, and fetched
   kernelcaches keyed by batch target hash. For each target:
   - `scripts/fetch_extract.py`: retry/backoff/timeout download + extraction,
     Mach-O magic verification, kernelcache cache hit by device/build/url hash;
   - `scripts/extract_build.py`: `ipsw kernel kexts --json` +
     `ipsw kernel symbolicate` + OffsetFinder2 `terminus_profile.py` +
     `scripts/offsets_extract.py` pattern probes + `ipsw kernel extract --all`
     for canonical kext hashes; validates required offsets fail-closed.
   - uploads only `dist/records/*.json` + logs (never binaries/kexts).
3. **merge** — downloads records, `scripts/ingest.py` upserts into
   `data/offsets.db` and regenerates `data/builds/`, `data/offsets.csv`,
   `data/kexts.csv`, `data/index.json`, `data/README.md`; runs
   `scripts/validate_db.py` incl. the 24A435 known-good cross-check; commits to
   `main` with push/rebase retries when `commit_db=true`; uploads the DB bundle.

Concurrency group `offsets-db-<ref>` serializes DB commits. Jobs are
`fail-fast: false`; any failed target fails its batch job and blocks the merge.

## Database schema (`data/offsets.db`, SQLite)

```sql
builds(device, build, version, kernel_sha256, kernel_size, kernel_uuid,
       darwin_version, xnu_version, fileset_text_base, kernel_text_base,
       image_size, kext_count, ipsw_url, symbolicator_matched,
       symbolicator_total, generated_at, ingested_at,
       PRIMARY KEY(device, build));

offsets(device, build, version, category, name, value_int, value_text,
        value_type, provenance, confidence, evidence, kernel_sha256, updated_at,
        PRIMARY KEY(device, build, category, name));

kexts(device, build, bundle_id, version, short_version, vmaddr, size,
      sha256, is_ane, hash_method, PRIMARY KEY(device, build, bundle_id));

meta(key, value);
```

- `value_text` is canonical (`0x...` hex for integers, string otherwise).
  `value_int` is populated only for values <= 2^63-1 (SQLite INTEGER is signed
  64-bit; kernel VAs live in `value_text`). `evidence` is the instruction/function
  address the probe matched (for pattern-derived offsets) or OF2 field source.
- `category` ∈ `symbol` (allproc/kernproc/rootvnode), `kernel` (Terminus bases,
  host vm info, bulk read, host stats), `ane` (OffsetFinder2 ANE kext geometry,
  sink planes, post-object link, templates, capabilities, helper/caller/consumer
  VAs), `thread`, `task`, `ipc`, `vm`, plus `proc` reserved for future probes.
- Upsert semantics: each `(device, build)` record replaces that build's rows in
  one transaction; repeated runs are idempotent and dedupe by primary key.
- `data/builds/<device>/<version>_<build>.json` is the source of truth (full
  record: kernel metadata, segments, kexts, anchor symbols, OffsetFinder2 raw
  fields/notes, offsets with provenance/evidence, warnings). `data/offsets.csv`
  and `data/kexts.csv` are flat exports; `data/index.json` is a build summary.

Query examples:

```sql
SELECT category,name,value_text,provenance FROM offsets
 WHERE device='iPhone17,5' AND build='24A435' ORDER BY category,name;

SELECT device,build,value_text FROM offsets
 WHERE category='symbol' AND name='allproc' ORDER BY build;

SELECT o.name, a.value_text AS a435, b.value_text AS b115
  FROM offsets o
  JOIN offsets a ON a.device=o.device AND a.build='24A435' AND a.category=o.category AND a.name=o.name
  JOIN offsets b ON b.device=o.device AND b.build='24B115' AND b.category=o.category AND b.name=o.name
 WHERE o.device='iPhone17,5' AND o.build='24A435' AND a.value_text != b.value_text;
```

## What is extracted

- **Terminus / ANE profile (OffsetFinder2 `terminus_profile.py`)**: static kernel
  base, image size, textExec base/probe, trace ring base/counter, scratch,
  hostVMInfo64 control/data/size, bulkRead / bulkReadAck control/data/flavor/count,
  read/write sink planes, readPostObjectLinkOffset, exactBindVectorOffset,
  hwxCPUSubtype, capabilities mask + names, zeroMapCount, template names/sizes/
  sha256, ANE kext helper/immediate caller/consumer/frame VAs, host_stats site.
- **Kernel symbols**: `allproc` and `kernproc` derived from the `pinsertchild`
  function pattern; `rootvnode` from `imageboot_mount_image` load/store pattern;
  anchor function addresses from `ipsw kernel symbolicate`.
- **Thread/exception**: options, ctid, mutex lock word (+lck_mtx_s), mach_exc_info
  os_reason/exception_type/code/subcode, ast, machine CpuDatap/kstackptr/rop_pid/
  jop_pid, thread_id, cthread_self, arm_kernel_saved_state sp.
- **Task**: task_exc_guard, security_config.
- **IPC**: ipc_space.is_table, sizeof(ipc_entry), ie_object, ie_bits.
- **VM**: vm_map page_shift/lock/pmap; vm_map_entry start/end/object_or_delta/
  alias/flags/wired_count; vm_object vo_un1_vou_size/ref_count.
- **Kexts**: all fileset kexts (bundle id, version, vmaddr, size, canonical
  `ipsw kernel extract` sha256; ANE kexts flagged).

`baseline/known_24A435.json` records the 27.0 RC 24A435 known-good values
(slopius/80, 60, 62 incl. erratum, 85, lara offsets.m) used by
`scripts/validate_db.py` (61 strict offsets + kernel meta). Known tool variance
(`scratchBase` auto ring-tail vs slopius/85, capabilities `0xfef` vs `0xbe7`) and
not-yet-probed lara fields (vm_map header links/nentries, proc/vnode extras) are
documented there rather than silently asserted.

## Limitations / notes

- Target range is iOS 27.0–27.3 (OffsetFinder2 + symbolicator `kernel/27.x` +
  probe anchors). Older iOS is not supported by this workflow as configured.
- Probes are static instruction-pattern matchers anchored on symbolicator names
  (`pinsertchild`, `imageboot_mount_image`, `vm_map_protect`,
  `vm_object_deallocate`, `vm_object_compressor_pager_create`) plus unique
  raw-word scans (options/mach_exc/mutex/machine_load/guard/ipc). If a future
  build changes those code shapes, the probe fails closed (missing required
  offset => build validation fails) rather than emitting a wrong value.
- Not yet auto-probed: vm_map header first-entry/links/nentries (report 62
  erratum vs lara offsets.m 0x8/0x20; verify read-only on device), proc
  p_name/p_textvp/p_fd/proc_ro, thread t_tro/tro_proc/task/upcb/contextdata,
  task map/threads/itk_space, ipc_port ip_kobject, vnode/namecache/APFS extras.
  Values are documented in `baseline/known_24A435.json` for future probes.
- OffsetFinder2 and Terminus are GPL-3.0; they are fetched at runtime at pinned
  commits and not vendored here. Our scripts are MIT (see `LICENSE` and
  `THIRD_PARTY_NOTICES.md`). No secrets are used; the workflow uses the default
  `GITHUB_TOKEN` with minimal permissions (`contents: write` only in merge).
- Apple CDN/AppleDB rate limits: `batch.py` prefers a local AppleDB checkout
  (cached in Actions, cloned shallow in prepare) and only falls back to the
  AppleDB API / ipsw.me. Use reasonable `batch_size`/`max_parallel`.
- `mode=full` downloads multi-GB IPSWs and requires aria2c (installed by the
  workflow) or curl; `extract_dyld` requires `mode=full` and records dyld cache
  file names/sizes only (the multi-GB cache itself is deleted, never uploaded).
