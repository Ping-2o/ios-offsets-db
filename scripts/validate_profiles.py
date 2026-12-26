#!/usr/bin/env python3
"""Validate generated Terminus + lara profiles against the DB and baseline."""
from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import export_profiles as ep
import signing


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--profiles", default="profiles")
    ap.add_argument("--db", default="data/offsets.db")
    ap.add_argument("--baseline", default="baseline/known_24A435.json")
    ap.add_argument("--public-key", default=signing.PUBLIC_KEY_DEFAULT)
    args = ap.parse_args(argv)

    errs: list[str] = []
    checks: list[str] = []
    pdir = Path(args.profiles)
    builds = ep.load_db(Path(args.db))
    manifest = json.loads((pdir / "index.json").read_text())
    by_key = {(b["build"]["device"], b["build"]["build"]): b for b in builds}
    pubkey = Path(args.public_key)
    if not pubkey.is_file():
        errs.append(f"public key missing: {pubkey}")
    else:
        checks.append(f"public key {pubkey} sha256={hashlib.sha256(pubkey.read_bytes()).hexdigest()[:16]}")
    ok_idx, msg_idx = signing.verify_index_envelope(manifest, pubkey) if pubkey.is_file() else (False, "no pubkey")
    if not ok_idx:
        errs.append(f"index signature verification failed: {msg_idx}")
    else:
        checks.append("index.json Ed25519 signature PASS")
    if len(manifest.get("builds", [])) != len(builds):
        errs.append(f"profile manifest builds={len(manifest.get('builds', []))} db builds={len(builds)}")
    manifest_by_key = {(e.get("device"), e.get("build")): e for e in manifest.get("builds", [])}

    for b in builds:
        dev, bld = b["build"]["device"], b["build"]["build"]
        ident = ep.sanitize_id(dev, bld)
        tpath = pdir / "terminus" / "device_profiles" / f"{ident}.json"
        if not tpath.is_file():
            errs.append(f"missing {tpath}")
            continue
        tprof = json.loads(tpath.read_text())
        # Terminus schema keys
        for key in ("schema", "status", "machine", "build", "kernel_sha256", "ane_interface", "addresses", "evidence", "templates_validated"):
            if key not in tprof:
                errs.append(f"{ident}: Terminus JSON missing key {key}")
        if tprof.get("schema") != 1 or tprof.get("machine") != dev or tprof.get("build") != bld:
            errs.append(f"{ident}: Terminus identity mismatch")
        if tprof.get("kernel_sha256") != b["build"]["kernel_sha256"]:
            errs.append(f"{ident}: kernel_sha256 mismatch")
        for key in ep.TERMINUS_ADDRESS_KEYS:
            if key not in tprof.get("addresses", {}):
                errs.append(f"{ident}: Terminus addresses missing {key}")
        # Compare generated values to DB for every struct field
        expected_prof, expected_entry, _ = ep.build_terminus(b)
        for k in ("addresses", "evidence", "templates", "ane_interface"):
            if tprof.get(k) != expected_prof.get(k):
                errs.append(f"{ident}: Terminus JSON {k} differs from DB-derived expectation")
        entry_path = pdir / "terminus" / "entries" / f"{ident}.c"
        if not entry_path.is_file() or expected_entry not in entry_path.read_text():
            errs.append(f"{ident}: Terminus C entry mismatch")
        # Check every expected struct field appears in entry
        for field, _, _ in ep.TERMINUS_FIELDS:
            if f".{field} =" not in expected_entry:
                errs.append(f"{ident}: Terminus entry missing field {field}")
        for field in ("identifier", "machine", "build", "capabilities"):
            if f".{field} =" not in expected_entry:
                errs.append(f"{ident}: Terminus entry missing field {field}")

        # lara signed profile envelope
        lpath = pdir / "lara" / f"{ident}.json"
        if not lpath.is_file():
            errs.append(f"missing {lpath}")
            continue
        envelope = json.loads(lpath.read_text())
        ok_sig, msg_sig = signing.verify_profile_envelope(envelope, pubkey) if pubkey.is_file() else (False, "no pubkey")
        if not ok_sig:
            errs.append(f"{ident}: signed profile verification failed: {msg_sig}")
        if envelope.get("machine") != dev or envelope.get("build") != bld:
            errs.append(f"{ident}: signed envelope identity mismatch")
        if envelope.get("kernel_uuid") != (b["build"].get("kernel_uuid") or ""):
            errs.append(f"{ident}: signed envelope kernel_uuid mismatch")
        lman = envelope.get("profile", {})
        exp_lman, exp_block, fn = ep.build_lara(b)
        for k in ("lara_offsets", "missing", "completeness", "carrier_offsets", "kernel_sha256"):
            if lman.get(k) != exp_lman.get(k):
                errs.append(f"{ident}: lara profile {k} differs from DB-derived expectation")
        cpath = pdir / "lara" / f"offsets_{ident.replace(',', '_')}.m"
        if not cpath.is_file() or exp_block not in cpath.read_text():
            errs.append(f"{ident}: lara C block mismatch")
        if lman.get("missing"):
            errs.append(f"{ident}: lara profile incomplete, missing {lman['missing']}")
        if fn:
            if f"apply_offsets_{ep.c_ident(dev, bld)}" not in (pdir / "lara" / "offsets_generated.m").read_text():
                errs.append(f"{ident}: lara dispatch missing complete build")
        else:
            errs.append(f"{ident}: lara profile incomplete (no dispatch function)")
        # index entry must reference the same signed profile sha/signature
        ent = manifest_by_key.get((dev, bld))
        if not ent:
            errs.append(f"{ident}: missing from index.json builds")
        else:
            if ent.get("sha256") != envelope.get("sha256") or ent.get("signature_ed25519") != envelope.get("signature_ed25519"):
                errs.append(f"{ident}: index.json sha256/signature mismatch with signed profile")
            if ent.get("profile") != f"lara/{ident}.json":
                errs.append(f"{ident}: index.json profile path mismatch")
        checks.append(f"{ident}: terminus fields={len(ep.TERMINUS_FIELDS)} lara={lman['completeness']['covered']}/{lman['completeness']['total']} missing={len(lman['missing'])} signed={'PASS' if ok_sig else 'FAIL'} sha256={envelope.get('sha256','')[:12]}")
    for req in ("lara/offsets_generated.m", "lara/offsets_generated.h", "lara/offsets_all.json"):
        if not (pdir / req).is_file():
            errs.append(f"missing generated lara file {req}")

    # Baseline cross-check for 24A435 lara profile
    base_path = Path(args.baseline)
    if base_path.is_file():
        base = json.loads(base_path.read_text())
        dev, bld = base["device"], base["build"]
        if (dev, bld) in by_key:
            ident = ep.sanitize_id(dev, bld)
            lman = json.loads((pdir / "lara" / f"{ident}.json").read_text()).get("profile", {})
            ref = base.get("lara_offsets_27_0_reference", {})
            for var, exp in ref.items():
                got = lman["lara_offsets"].get(var)
                if got is None or int(got) != int(exp, 0):
                    errs.append(f"lara baseline {ident}: {var} got {got}, expected {exp}")
            if lman["missing"]:
                errs.append(f"lara baseline {ident}: missing {lman['missing']}")
            else:
                checks.append(f"lara baseline {ident}: {len(ref)}/{len(ref)} lara offsets PASS")
            # Terminus baseline strict addresses/fields where present
            tprof = json.loads((pdir / "terminus" / "device_profiles" / f"{ident}.json").read_text())
            strict = base.get("strict", {})
            for key, exp in strict.items():
                cat, name = key.split(".", 1)
                if cat == "kernel" and name in tprof["addresses"]:
                    if int(tprof["addresses"][name], 0) != int(exp, 0):
                        errs.append(f"Terminus baseline {ident}: addresses.{name} got {tprof['addresses'][name]}, expected {exp}")
                if cat == "ane" and name in tprof["evidence"]:
                    ev = tprof["evidence"][name]
                    vals = ev if isinstance(ev, list) else [ev]
                    if all(isinstance(x, int) for x in vals) and int(exp, 0) not in vals:
                        errs.append(f"Terminus baseline {ident}: evidence.{name} got {ev}, expected {exp}")
            checks.append(f"Terminus baseline {ident}: checked")

    for c in checks:
        print("CHECK", c)
    if errs:
        for e in errs:
            print("FAIL", e, file=sys.stderr)
        print(f"RESULT: FAIL ({len(errs)} errors)", file=sys.stderr)
        sys.exit(1)
    print(f"RESULT: PASS ({len(builds)} build profile(s))")


if __name__ == "__main__":
    main()
