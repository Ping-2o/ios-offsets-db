# Third-party notices

This repository does not vendor third-party source. The CI workflow and local
launcher fetch the following tools at runtime from pinned commits:

- **OffsetFinder2** — https://github.com/c22dev/OffsetFinder2 — GPL-3.0,
  Copyright Constantin Clerc (c22dev). Uses Revealer-team/Terminus resources
  (GPL-3.0). Pinned by default to `fc5e8ed065ff9cd209a3bfe817911bf621119136`.
  `scripts/of2_parse.py` invokes `terminus_profile.py` and parses its stdout.
- **Terminus symbolicator signatures** — https://github.com/blacktop/symbolicator
  — MIT. Pinned by default to `72fb30ae623e1c5bdbbd882accb8a58fa12ff66f`;
  only `kernel/27.0`, `27.2`, `27.3`, `27.4` are sparse-checked out.
- **ipsw** — https://github.com/blacktop/ipsw — MIT. Linux release .deb
  installed in CI at runtime.
- **AppleDB** — https://github.com/littlebyteorg/appledb — used at runtime
  (shallow clone cached in Actions) to resolve public IPSW URLs, including
  RC/beta builds not listed on ipsw.me.

Offsets are facts derived from Apple's publicly shipped firmware; the generated
database contains only offsets/metadata, never Apple binaries.
