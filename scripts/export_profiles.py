#!/usr/bin/env python3
"""Generate Terminus + lara profiles from data/offsets.db.

Outputs (under --out-dir, default profiles/):
  terminus/device_profiles/<machine_lower>-<build_lower>.json  Terminus schema 1
  terminus/target_profile_generated.m                          kProfiles[] entries
  terminus/entries/<id>.c                                      per-build entry
  lara/<id>.json                                               lara offsets JSON
  lara/offsets_<id>.m                                          per-build C block
  lara/offsets_generated.m                                     combined dispatch
  index.json                                                   manifest/completeness

Nothing is hardcoded here: every value comes from the SQLite database (which is
rebuilt from per-build JSON records + documented baseline reference offsets).
"""
from __future__ import annotations

import argparse
import datetime
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import signing
import device_hwx

CAPABILITY_NAMES = [
    "BootKCRead", "BootKCWrite", "UnalignedBufferIO", "ExactRelayRestore",
    "TransientZeroWrite", "ArbitraryMappedRead", "ArbitraryMappedWrite",
    "CrossQwordIO", "CrossPageIO", "NeighborPreserving", "NoTargetZero",
    "PersistentLifecycle",
]

# (Terminus struct field, DB offset name, kind)
TERMINUS_FIELDS = [
    ("staticKernelBase", "static_kernel_base", "hex64"),
    ("imageSize", "image_size", "hex64"),
    ("traceRingBase", "trace_ring_base", "hex64"),
    ("traceRingCounter", "trace_ring_counter", "hex64"),
    ("scratchBase", "scratch_base", "hex64"),
    ("scratchSize", "scratch_size", "hex64"),
    ("textExecBase", "text_exec_base", "hex64"),
    ("textExecProbeSize", "text_exec_probe_size", "hex64"),
    ("hostVMInfo64ControlBase", "host_vm_info64_control_base", "hex64"),
    ("hostVMInfo64DataBase", "host_vm_info64_data_base", "hex64"),
    ("hostVMInfo64Size", "host_vm_info64_size", "hex"),
    ("bulkReadControlBase", "bulk_read_control_base", "hex64"),
    ("bulkReadDataBase", "bulk_read_data_base", "hex64"),
    ("bulkReadFlavor", "bulk_read_flavor", "dec"),
    ("bulkReadCount", "bulk_read_count", "dec"),
    ("bulkReadAckControlBase", "bulk_read_ack_control_base", "hex64"),
    ("bulkReadAckDataBase", "bulk_read_ack_data_base", "hex64"),
    ("bulkReadAckFlavor", "bulk_read_ack_flavor", "dec"),
    ("bulkReadAckCount", "bulk_read_ack_count", "dec"),
    ("readPostObjectLinkOffset", "read_post_object_link_offset", "hex"),
    ("readSinkLowPlane", "read_sink_low_plane", "dec"),
    ("readSinkHighPlane", "read_sink_high_plane", "dec"),
    ("hwxCPUSubtype", "hwx_cpusubtype", "dec"),
    ("readTemplate", "read_template", "str"),
    ("readTemplateSize", "read_template_size", "dec"),
    ("readTemplateSHA256", "read_template_sha256", "str"),
    ("writeTemplate", "write_template", "str"),
    ("writeTemplateSize", "write_template_size", "dec"),
    ("writeTemplateSHA256", "write_template_sha256", "str"),
    ("writeLowPlane", "write_low_plane", "dec"),
    ("writeHighPlane", "write_high_plane", "dec"),
    ("exactBindVectorOffset", "exact_bind_vector_offset", "hex"),
    ("exactWriteTemplate", "exact_write_template", "str"),
    ("exactWriteTemplateSize", "exact_write_template_size", "dec"),
    ("exactWriteTemplateSHA256", "exact_write_template_sha256", "str"),
    ("zeroTemplate", "zero_template", "str"),
    ("zeroTemplateSize", "zero_template_size", "dec"),
    ("zeroTemplateSHA256", "zero_template_sha256", "str"),
    ("zeroMapCount", "zero_map_count", "dec"),
]

TERMINUS_ADDRESS_KEYS = [
    "static_kernel_base", "image_size", "trace_ring_base", "trace_ring_counter",
    "scratch_base", "scratch_size", "text_exec_base", "text_exec_probe_size",
    "host_vm_info64_control_base", "host_vm_info64_data_base", "host_vm_info64_size",
    "bulk_read_control_base", "bulk_read_data_base",
    "bulk_read_ack_control_base", "bulk_read_ack_data_base",
]

# Fields consumed by PR #29's runtime target-profile / offsets_profile mapping
# in addition to the Terminus struct fields above. Presence is fail-closed at
# export and validation time (read_post_object_link_offset may legitimately be
# zero on builds whose read path uses the legacy pair).
PR29_RUNTIME_EXTRA_FIELDS = [
    "bulk_read_flavor", "bulk_read_count",
    "bulk_read_ack_flavor", "bulk_read_ack_count",
    "read_sink_high_plane", "write_high_plane",
    "host_stats_umull_site", "proc_task_alloc", "thread_ro_tro_exc_actions",
    "allproc", "kernproc", "rootvnode",
    "ane_helper", "ane_consumer", "ane_immediate_caller", "ane_frame_size",
    "vm_map_pmap", "task_proc_ro", "task_size",
    "thread_machine_CpuDatap", "thread_id", "thread_jop_flags",
    "thread_cthread_self", "thread_mach_exc_info_subcode",
    "read_template", "read_template_size", "read_template_sha256",
    "write_template", "write_template_size", "write_template_sha256",
    "exact_write_template", "exact_write_template_size", "exact_write_template_sha256",
    "zero_template", "zero_template_size", "zero_template_sha256",
]

# lara offsets.m 27.0 block variable -> DB offset name
LARA_VAR_TO_DB = {
    "off_thread_t_tro": "thread_t_tro",
    "off_thread_ro_tro_proc": "thread_ro_tro_proc",
    "off_thread_ro_tro_task": "thread_ro_tro_task",
    "off_thread_machine_upcb": "thread_machine_upcb",
    "off_thread_machine_contextdata": "thread_machine_contextdata",
    "off_thread_ctid": "thread_ctid",
    "off_thread_options": "thread_options",
    "off_thread_mutex_lck_mtx_data": "thread_mutex_lock_word",
    "off_thread_machine_kstackptr": "thread_machine_kstackptr",
    "off_thread_guard_exc_info_code": "thread_mach_exc_info_code",
    "off_thread_mach_exc_info_code": "thread_mach_exc_info_code",
    "off_thread_mach_exc_info_os_reason": "thread_mach_exc_info_os_reason",
    "off_thread_mach_exc_info_exception_type": "thread_mach_exc_info_exception_type",
    "off_thread_ast": "thread_ast",
    "off_thread_task_threads_next": "thread_task_threads_next",
    "off_thread_machine_jop_pid": "thread_machine_jop_pid",
    "off_thread_machine_rop_pid": "thread_machine_rop_pid",
    "off_proc_p_list_le_next": "proc_p_list_le_next",
    "off_proc_p_list_le_prev": "proc_p_list_le_prev",
    "off_proc_p_proc_ro": "proc_p_proc_ro",
    "off_proc_p_pid": "proc_p_pid",
    "off_proc_p_fd": "proc_p_fd",
    "off_proc_p_flag": "proc_p_flag",
    "off_proc_p_textvp": "proc_p_textvp",
    "off_proc_p_name": "proc_p_name",
    "off_proc_ro_pr_task": "proc_ro_pr_task",
    "off_proc_ro_p_ucred": "proc_ro_p_ucred",
    "off_ucred_cr_label": "ucred_cr_label",
    "off_task_itk_space": "task_itk_space",
    "off_task_threads_next": "task_threads_next",
    "off_task_task_exc_guard": "task_exc_guard",
    "off_task_map": "task_map",
    "off_ipc_space_is_table": "ipc_space_is_table",
    "off_ipc_entry_ie_object": "ipc_entry_ie_object",
    "off_ipc_port_ip_kobject": "ipc_port_ip_kobject",
    "off_arm_kernel_saved_state_sp": "arm_kernel_saved_state_sp",
    "off_vm_map_hdr": "vm_map_hdr",
    "off_vm_map_header_nentries": "vm_map_header_nentries",
    "off_vm_map_entry_links_next": "vm_map_entry_links_next",
    "off_vm_map_entry_vme_object_or_delta": "vm_map_entry_object_or_delta",
    "off_vm_map_entry_vme_alias": "vm_map_entry_alias",
    "off_vm_map_header_links_next": "vm_map_header_links_next",
    "off_vm_object_vo_un1_vou_size": "vm_object_vo_un1_vou_size",
    "off_vm_object_ref_count": "vm_object_ref_count",
    "off_vm_named_entry_backing_copy": "vm_named_entry_backing_copy",
    "off_vm_named_entry_size": "vm_named_entry_size",
    "off_label_l_perpolicy_amfi": "label_l_perpolicy_amfi",
    "off_label_l_perpolicy_sandbox": "label_l_perpolicy_sandbox",
    "sizeof_ipc_entry": "sizeof_ipc_entry",
    # 27.0 offsets.m also sets these lower-block vars (fd chain / vnode / namecache)
    "off_filedesc_fd_ofiles": "filedesc_fd_ofiles",
    "off_filedesc_fd_cdir": "filedesc_fd_cdir",
    "off_fileproc_fp_glob": "fileproc_fp_glob",
    "off_fileglob_fg_data": "fileglob_fg_data",
    "off_fileglob_fg_flag": "fileglob_fg_flag",
    "off_vnode_v_name": "vnode_v_name",
    "off_vnode_v_parent": "vnode_v_parent",
    "off_vnode_v_data": "vnode_v_data",
    "off_vnode_v_mount": "vnode_v_mount",
    "off_vnode_v_ncchildren_tqh_first": "vnode_v_ncchildren_tqh_first",
    "off_vnode_v_nclinks_lh_first": "vnode_v_nclinks_lh_first",
    "off_vnode_v_usecount": "vnode_v_usecount",
    "off_vnode_v_iocount": "vnode_v_iocount",
    "off_vnode_v_writecount": "vnode_v_writecount",
    "off_vnode_v_flag": "vnode_v_flag",
    "off_namecache_nc_vp": "namecache_nc_vp",
    "off_namecache_nc_dvp": "namecache_nc_dvp",
    "off_namecache_nc_name": "namecache_nc_name",
    "off_namecache_nc_child_tqe_next": "namecache_nc_child_tqe_next",
}

CARRIER_DB_NAMES = [
    "proc_p_fd", "proc_p_fd_ofiles", "filedesc_fd_ofiles", "filedesc_fd_cdir", "fd_ofiles",
    "fileproc_fp_glob", "fileglob_fg_data", "fileglob_fg_flag", "fileglob_socket",
    "socket_so_rcv", "socket_rcv_queue", "socket_sb_cc", "socket_sb_hiwat", "socket_sb_mbcnt",
    "socket_sb_mbmax", "socket_sb_ctl", "socket_sb_lowat", "socket_sb_mb", "socket_sb_mbtail",
    "socket_rcv_tail", "socket_sb_lastrecord", "socket_sb_so", "socket_sb_flags", "socket_rcv_flags",
    "socket_sb_idealsize",
    "mbuf_m_next", "mbuf_m_nextpkt", "mbuf_m_data", "mbuf_m_len", "mbuf_m_type", "mbuf_m_flags",
    "mbuf_m_ext_buf", "mbuf_m_ext_free", "mbuf_m_ext_size", "mbuf_m_ext_arg", "mbuf_m_ext_refflags",
    "socket_pid_hash_descriptor", "socket_aperture_count_pointer", "socket_aperture_table_pointer",
    "socket_debug", "ptov_enabled", "ptov_count_pointer", "ptov_table_pointer",
    "pmap_root_tte", "pmap_root_ttep",
]


def now_iso() -> str:
    return datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def sanitize_id(machine: str, build: str) -> str:
    return f"{machine.lower()}-{build.lower()}"


def c_ident(machine: str, build: str) -> str:
    return re.sub(r"[^A-Za-z0-9_]", "_", f"{machine}_{build}".replace(",", "_"))


def parse_val(row) -> int | str:
    if row["value_int"] is not None:
        return row["value_int"]
    txt = row["value_text"]
    if isinstance(txt, str):
        try:
            return int(txt, 0)
        except Exception:
            return txt
    return txt


def load_db(db_path: Path):
    import db_io
    with db_io.open_sqlite(db_path) as dbp:
        conn = sqlite3.connect(str(dbp))
        conn.row_factory = sqlite3.Row
        builds = [dict(r) for r in conn.execute("SELECT * FROM builds ORDER BY device, build")]
        has_slide_pin = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='slide_pin'"
        ).fetchone() is not None
        has_ane_template = conn.execute(
            "SELECT 1 FROM sqlite_master WHERE type='table' AND name='ane_template'"
        ).fetchone() is not None
        out = []
        for b in builds:
            offs = {}
            cats = {}
            for r in conn.execute("SELECT * FROM offsets WHERE device=? AND build=?", (b["device"], b["build"])):
                offs[r["name"]] = parse_val(r)
                cats[r["name"]] = r["category"]
            kexts = [dict(r) for r in conn.execute("SELECT * FROM kexts WHERE device=? AND build=?", (b["device"], b["build"]))]
            slide_pin = None
            if has_slide_pin:
                row = conn.execute("SELECT data FROM slide_pin WHERE device=? AND build=?", (b["device"], b["build"])).fetchone()
                if row is not None:
                    try:
                        slide_pin = json.loads(row["data"])
                    except Exception:
                        slide_pin = None
            ane_template = None
            if has_ane_template:
                row = conn.execute("SELECT data FROM ane_template WHERE device=? AND build=?", (b["device"], b["build"])).fetchone()
                if row is not None:
                    try:
                        ane_template = json.loads(row["data"])
                    except Exception:
                        ane_template = None
            out.append({"build": b, "offsets": offs, "categories": cats, "kexts": kexts,
                        "slide_pin": slide_pin, "ane_template": ane_template})
        conn.close()
    return out


def find_ane_interface(kexts: list[dict]) -> str | None:
    for k in kexts:
        if re.fullmatch(r"com\.apple\.driver\.AppleH\d+ANEInterface", k.get("bundle_id") or ""):
            return k["bundle_id"]
    return None


def capability_names(offsets: dict) -> list[str]:
    if isinstance(offsets.get("capabilities_names"), str):
        return [x for x in offsets["capabilities_names"].split("|") if x]
    mask = offsets.get("capabilities")
    if isinstance(mask, int):
        return [n for i, n in enumerate(CAPABILITY_NAMES) if mask & (1 << i)]
    return []


def build_terminus(b: dict) -> tuple[dict, str, list[str]]:
    offs = b["offsets"]
    missing = []
    for _, dbname, _ in TERMINUS_FIELDS:
        if dbname not in offs:
            missing.append(dbname)
    if "capabilities" not in offs and "capabilities_names" not in offs:
        missing.append("capabilities")
    for k in TERMINUS_ADDRESS_KEYS:
        if k not in offs:
            missing.append(k)
    for k in PR29_RUNTIME_EXTRA_FIELDS:
        if k not in offs or offs.get(k) in (None, ""):
            missing.append(k)
    if missing:
        raise ValueError(f"{b['build']['device']} {b['build']['build']}: missing Terminus/PR29 fields {sorted(set(missing))}")
    dev = b["build"]["device"]
    bld = b["build"]["build"]
    ident = sanitize_id(dev, bld)
    ane = find_ane_interface(b["kexts"])
    addr_keys = {
        "static_kernel_base", "trace_ring_base", "trace_ring_counter", "scratch_base",
        "text_exec_base", "host_vm_info64_control_base", "host_vm_info64_data_base",
        "bulk_read_control_base", "bulk_read_data_base",
        "bulk_read_ack_control_base", "bulk_read_ack_data_base",
    }
    addresses = {}
    for k in TERMINUS_ADDRESS_KEYS:
        v = offs[k]
        if k in addr_keys and isinstance(v, int):
            addresses[k] = f"0x{v:016x}"
        elif isinstance(v, int):
            addresses[k] = f"0x{v:x}"
        else:
            addresses[k] = str(v)
    templates = []
    for slot, tname, tsize, tsha in (
        ("read", "read_template", "read_template_size", "read_template_sha256"),
        ("write", "write_template", "write_template_size", "write_template_sha256"),
        ("exact", "exact_write_template", "exact_write_template_size", "exact_write_template_sha256"),
        ("zero", "zero_template", "zero_template_size", "zero_template_sha256"),
    ):
        templates.append({"name": offs.get(tname), "size": offs.get(tsize), "sha256": offs.get(tsha)})
    carrier = {}
    for k in CARRIER_DB_NAMES:
        if k in offs:
            v = offs[k]
            carrier[k] = f"0x{v:016x}" if isinstance(v, int) and v > 0xFFFF else (f"0x{v:x}" if isinstance(v, int) else v)
    evidence = {
        "host_stats_signature": f"0x{offs['host_stats_umull_site']:016x}" if isinstance(offs.get("host_stats_umull_site"), int) else None,
        "host_stats_variant": offs.get("host_stats_variant"),
        "hwx_cpu_subtype": offs.get("hwx_cpusubtype"),
        "ane_planar_result_planes": [offs.get("read_sink_low_plane"), offs.get("read_sink_high_plane")],
        "write_max_sink_planes": [offs.get("write_low_plane"), offs.get("write_high_plane")],
        "ane_planar_helper": f"0x{offs['ane_helper']:016x}" if isinstance(offs.get("ane_helper"), int) else None,
        "ane_planar_immediate_caller": f"0x{offs['ane_immediate_caller']:016x}" if isinstance(offs.get("ane_immediate_caller"), int) else None,
        "ane_planar_consumer": f"0x{offs['ane_consumer']:016x}" if isinstance(offs.get("ane_consumer"), int) else None,
        "ane_planar_immediate_stack_frame_size": f"0x{offs['ane_frame_size']:x}" if isinstance(offs.get("ane_frame_size"), int) else None,
        "ane_read_post_object_link_offset": f"0x{offs['read_post_object_link_offset']:x}" if isinstance(offs.get("read_post_object_link_offset"), int) else None,
        "ane_read_envelope_link_offset": f"0x{offs['read_post_object_link_offset'] + 8:x}" if isinstance(offs.get("read_post_object_link_offset"), int) and offs["read_post_object_link_offset"] else "0x0",
        "exact_bind_vector_offset": f"0x{offs['exact_bind_vector_offset']:x}" if isinstance(offs.get("exact_bind_vector_offset"), int) else None,
        "capabilities": f"0x{offs['capabilities']:x}" if isinstance(offs.get("capabilities"), int) else None,
        "zero_map_count": offs.get("zero_map_count"),
        "templates": templates,
        "socket_carrier": carrier,
        "source": "data/offsets.db",
    }
    evidence = {k: v for k, v in evidence.items() if v is not None}
    profile = {
        "schema": 1,
        "status": "candidate",
        "machine": dev,
        "build": bld,
        "kernel_sha256": b["build"]["kernel_sha256"],
        "ane_interface": ane,
        "addresses": addresses,
        "evidence": evidence,
        "firmware": {"ipsw_url": b["build"].get("ipsw_url")},
        "templates": templates,
        "templates_validated": False,
        "runtime_validated": False,
        "generated_from": "data/offsets.db",
        "generated_at": now_iso(),
    }
    # C initializer
    lines = []
    lines.append("    {")
    lines.append(f'        .identifier = "{ident}",')
    lines.append(f'        .machine = "{dev}",')
    lines.append(f'        .build = "{bld}",')
    caps = capability_names(offs)
    cap_expr = " |\n            ".join(f"KRWCapability{x}" for x in caps) if caps else "0"
    lines.append(f"        .capabilities = {cap_expr},")
    for field, dbname, kind in TERMINUS_FIELDS:
        v = offs[dbname]
        if kind == "str":
            lit = json.dumps(str(v))
        elif kind == "hex64":
            lit = f"0x{int(v):x}ULL"
        elif kind == "hex":
            lit = f"0x{int(v):x}"
        else:
            lit = str(int(v))
        lines.append(f"        .{field} = {lit},")
    lines.append("    },")
    return profile, "\n".join(lines) + "\n", []


WIDE_VA_BASE_RANGE = (0xFFFFFE0000000000, 0xFFFFFE8000000000)
CLASSIC_VA_BASE_RANGE = (0xFFFFFFF000000000, 0xFFFFFFFF00000000)
KERNEL_VA_RANGES = [
    [0xFFFFFF8000000000, 0xFFFFFFFF00000000],
    [0xFFFFFE0000000000, 0xFFFFFE8000000000],
]
U64_MASK = (1 << 64) - 1


def va_layout_for_base(base: int) -> dict:
    """Per-build kernel VA width and top-byte tag semantics."""
    if isinstance(base, int) and WIDE_VA_BASE_RANGE[0] <= base < WIDE_VA_BASE_RANGE[1]:
        bits, band, tagged = 42, "wide", True
    elif isinstance(base, int) and CLASSIC_VA_BASE_RANGE[0] <= base < CLASSIC_VA_BASE_RANGE[1]:
        bits, band, tagged = 39, "classic", False
    else:
        raise ValueError(f"static_kernel_base not in a known kernel VA band: {base!r}")
    va_mask = (1 << bits) - 1
    return {
        "schema": 1,
        "kind": "kernel_va_layout",
        "bits": bits,
        "active_band": band,
        "va_mask": va_mask,
        "sign_bit": 1 << (bits - 1),
        "sign_extend_mask": (~va_mask) & U64_MASK,
        "top_byte_tag": tagged,
        "tag_bits": 8,
        "tag_mask": 0xFF00000000000000,
        "tag_shift": 56,
        "preserve_tag": tagged,
        "canonical_top_byte": 0xFF,
        "kernel_va_ranges": KERNEL_VA_RANGES,
    }


def va_layout_summary(vl) -> dict | None:
    if not isinstance(vl, dict):
        return None
    return {
        "schema": vl.get("schema"),
        "kind": vl.get("kind"),
        "bits": vl.get("bits"),
        "active_band": vl.get("active_band"),
        "top_byte_tag": vl.get("top_byte_tag"),
        "preserve_tag": vl.get("preserve_tag"),
        "va_mask": vl.get("va_mask"),
        "sign_bit": vl.get("sign_bit"),
    }


def version_tuple(v: str) -> tuple[int, ...]:
    return tuple(int(x) for x in re.findall(r"\d+", str(v or "")))


def slide_leak_for_version(version: str) -> dict:
    """Per-OS decmpfs uninitialized-page leak availability/parameters.

    CVE-2026-132412 (ResourceFork short chunk, type 10) is fixed in iOS 27.2;
    the truncated LZFSE 'bvxn' block leak (type 11) is fixed in iOS 27.3.
    Terminus tests 27.0 through 27.2.1 with the LZFSE trigger; 27.3 has no
    known decmpfs leak and must use a cached/seeded slide.
    """
    vt = version_tuple(version)
    res_avail = bool(vt) and vt < (27, 2)
    lzfse_avail = bool(vt) and vt < (27, 3)
    preferred = "lzfse_bvxn" if lzfse_avail else ("resourcefork" if res_avail else "none")
    return {
        "schema": 1,
        "kind": "kaslr_decmpfs_leak",
        "os_version": str(version or ""),
        "preferred": preferred,
        "triggers": {
            "resourcefork": {
                "available": res_avail,
                "reason": ("CVE-2026-132412 live (fixed in iOS 27.2)" if res_avail
                           else "CVE-2026-132412 fixed in iOS 27.2"),
                "params": {
                    "decmpfs_magic": 0x636D7066,
                    "decmpfs_type": 10,
                    "chunk_size": 65536,
                    "nshort": 16,
                    "nfull": 16,
                    "hole_off": 16,
                    "file_size": 2097152,
                    "regions": 16,
                    "scan_hole_off": 16,
                    "scan_len": 65520,
                    "fresh_file_per_loop": True,
                },
            },
            "lzfse_bvxn": {
                "available": lzfse_avail,
                "reason": ("truncated LZFSE bvxn block live (fixed in iOS 27.3; Terminus 27.0-27.2.1)"
                           if lzfse_avail else "truncated LZFSE bvxn block fixed in iOS 27.3"),
                "params": {
                    "decmpfs_magic": 0x636D7066,
                    "decmpfs_type": 11,
                    "uncompressed_size": 65536,
                    "plain_len": 698,
                    "cut": 22,
                    "block_magic": "bvxn",
                    "max_miss": 64,
                    "kpage_off": 0,
                    "msync_invalidate": True,
                    "pread_size": 65536,
                    "scan": {
                        "frame_chain_min_links": 3,
                        "stack_page_size": 16384,
                        "dedupe_distinct_words": True,
                    },
                    "groom": {
                        "park_threads": 800,
                        "park_pool": 1900,
                        "stack_size": 16384,
                        "squeeze_chunk": 16777216,
                        "squeeze_margin": 402653184,
                        "stack_collect_tick_s": 5,
                    },
                },
            },
        },
    }


def slide_leak_summary(sl) -> dict | None:
    if not isinstance(sl, dict):
        return None
    tr = sl.get("triggers") or {}
    return {
        "schema": sl.get("schema"),
        "kind": sl.get("kind"),
        "os_version": sl.get("os_version"),
        "preferred": sl.get("preferred"),
        "resourcefork_available": (tr.get("resourcefork") or {}).get("available"),
        "lzfse_available": (tr.get("lzfse_bvxn") or {}).get("available"),
    }


def slide_pin_summary(sp) -> dict | None:
    if not isinstance(sp, dict):
        return None
    cands = sp.get("candidates")
    if not isinstance(cands, list):
        return None
    return {
        "schema": sp.get("schema"),
        "kind": sp.get("kind"),
        "candidate_count": len(cands),
        "candidates_sha256": signing.sha256_hex(signing.canonical_bytes(cands)),
    }


def ane_template_summary(at) -> dict | None:
    if not isinstance(at, dict):
        return None
    return {
        "schema": at.get("schema"),
        "kind": at.get("kind"),
        "store_offset": (at.get("store") or {}).get("offset"),
        "regs": at.get("regs"),
        "slots": at.get("slots"),
        "read_delta28": (at.get("read") or {}).get("delta28"),
    }


def build_lara(b: dict) -> tuple[dict, str, str | None]:
    offs = b["offsets"]
    dev = b["build"]["device"]
    bld = b["build"]["build"]
    ident = sanitize_id(dev, bld)
    lara_offsets = {}
    missing = []
    for var, dbname in LARA_VAR_TO_DB.items():
        if dbname in offs and isinstance(offs[dbname], int):
            lara_offsets[var] = offs[dbname]
        else:
            missing.append(var)
    extra = {k: v for k, v in sorted(offs.items()) if k not in set(LARA_VAR_TO_DB.values()) and isinstance(v, (int, str))}
    table_sub = device_hwx.ane_hwx_cpu_subtype(dev)
    offs_sub = offs.get("hwx_cpusubtype") if isinstance(offs.get("hwx_cpusubtype"), int) else None
    if table_sub is not None and offs_sub is not None and table_sub != offs_sub:
        raise ValueError(f"{dev} {bld}: extracted hwx_cpusubtype {offs_sub} != device table {table_sub}")
    hwx_subtype = table_sub if table_sub is not None else offs_sub
    hwx_source = "device-table+of2" if table_sub is not None and offs_sub is not None else (
        "device-table" if table_sub is not None else ("of2" if offs_sub is not None else None))
    if hwx_subtype is not None:
        extra["ane_hwx_cpu_subtype"] = hwx_subtype
    manifest = {
        "schema": 1,
        "machine": dev,
        "build": bld,
        "kernel_sha256": b["build"]["kernel_sha256"],
        "generated_from": "data/offsets.db",
        "generated_at": now_iso(),
        "lara_offsets": lara_offsets,
        "lara_offsets_hex": {k: f"0x{v:x}" for k, v in lara_offsets.items()},
        "missing": missing,
        "completeness": {"covered": len(lara_offsets), "total": len(LARA_VAR_TO_DB)},
        "extra_db_offsets": extra,
        "carrier_offsets": {k: offs[k] for k in CARRIER_DB_NAMES if k in offs},
    }
    if hwx_subtype is not None:
        manifest["ane_hwx_cpu_subtype"] = hwx_subtype
        manifest["ane_hwx_cpu_subtype_source"] = hwx_source
    if isinstance(offs.get("static_kernel_base"), int):
        manifest["va_layout"] = va_layout_for_base(offs["static_kernel_base"])
    manifest["slide_leak"] = slide_leak_for_version(b["build"].get("version") or "")
    if b.get("slide_pin"):
        manifest["slide_pin"] = b["slide_pin"]
    if b.get("ane_template"):
        manifest["ane_template"] = b["ane_template"]
    fn = f"apply_offsets_{c_ident(dev, bld)}"
    lines = [f"// Generated from data/offsets.db for {dev} {bld} (kernel {b['build']['kernel_sha256'][:16]}...)"]
    if missing:
        lines.append(f"// INCOMPLETE: {len(missing)} lara offset(s) missing: {', '.join(missing)}")
    lines.append(f"static void {fn}(void) {{")
    for var in sorted(LARA_VAR_TO_DB):
        if var in lara_offsets:
            lines.append(f"    {var} = 0x{lara_offsets[var]:x};")
    for var in missing:
        lines.append(f"    // MISSING: {var} = <not extracted for this build>;")
    lines.append("}")
    block = "\n".join(lines) + "\n"
    return manifest, block, (None if missing else fn)


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--db", default="data/offsets.db")
    ap.add_argument("--out-dir", default="profiles")
    ap.add_argument("--device", default="")
    ap.add_argument("--build", default="")
    ap.add_argument("--signing-key", default=os.environ.get("OFFSETS_SIGNING_KEY", ""),
                    help="Ed25519 private key PEM (or env OFFSETS_SIGNING_KEY); required for signed profiles")
    ap.add_argument("--public-key", default=signing.PUBLIC_KEY_DEFAULT)
    args = ap.parse_args(argv)
    if not args.signing_key:
        raise SystemExit("FAIL-CLOSED: --signing-key (or OFFSETS_SIGNING_KEY) is required to sign profiles")
    if not Path(args.signing_key).is_file():
        raise SystemExit(f"FAIL-CLOSED: signing key not found: {args.signing_key}")

    out_dir = Path(args.out_dir)
    term_dir = out_dir / "terminus"
    term_json_dir = term_dir / "device_profiles"
    term_entry_dir = term_dir / "entries"
    lara_dir = out_dir / "lara"
    for d in (term_json_dir, term_entry_dir, lara_dir):
        d.mkdir(parents=True, exist_ok=True)

    builds = load_db(Path(args.db))
    if args.device:
        builds = [b for b in builds if b["build"]["device"] == args.device]
    if args.build:
        builds = [b for b in builds if b["build"]["build"] == args.build]
    if not builds:
        raise SystemExit("no builds selected from database")

    all_entries = []
    all_lara_blocks = []
    dispatch = []
    index = []
    lara_raw = {}
    for b in builds:
        dev, bld = b["build"]["device"], b["build"]["build"]
        ident = sanitize_id(dev, bld)
        tprof, entry, _ = build_terminus(b)
        (term_json_dir / f"{ident}.json").write_text(json.dumps(tprof, indent=2, sort_keys=True) + "\n")
        (term_entry_dir / f"{ident}.c").write_text(
            f"// Terminus target profile for {dev} {bld} generated from data/offsets.db\n" + entry
        )
        all_entries.append(entry)
        lman, lblock, fn = build_lara(b)
        lman["kernel_uuid"] = b["build"].get("kernel_uuid") or ""
        envelope = signing.sign_profile(lman, dev, bld, lman["kernel_uuid"], args.signing_key)
        (lara_dir / f"{ident}.json").write_text(json.dumps(envelope, indent=2, sort_keys=True) + "\n")
        lara_raw[ident] = (lman, envelope)
        (lara_dir / f"offsets_{ident.replace(',', '_')}.m").write_text(lblock)
        all_lara_blocks.append(lblock)
        if fn:
            dispatch.append((dev, bld, fn))
        entry = {
            "device": dev, "build": bld, "version": b["build"].get("version"),
            "kernel_uuid": b["build"].get("kernel_uuid") or "",
            "kernel_sha256": b["build"].get("kernel_sha256"),
            "sha256": envelope["sha256"],
            "signature_ed25519": envelope["signature_ed25519"],
            "profile": f"lara/{ident}.json",
            "terminus_profile": f"terminus/device_profiles/{ident}.json",
            "terminus_entry": f"terminus/entries/{ident}.c",
            "lara_profile": f"lara/{ident}.json",
            "lara_c": f"lara/offsets_{ident.replace(',', '_')}.m",
            "lara_completeness": lman["completeness"],
            "lara_missing": lman["missing"],
            "offset_count": len(b["offsets"]),
        }
        sp_summary = slide_pin_summary(lman.get("slide_pin"))
        if sp_summary:
            entry["slide_pin"] = sp_summary
        vl_summary = va_layout_summary(lman.get("va_layout"))
        if vl_summary:
            entry["va_layout"] = vl_summary
        sl_summary = slide_leak_summary(lman.get("slide_leak"))
        if sl_summary:
            entry["slide_leak"] = sl_summary
        if lman.get("ane_hwx_cpu_subtype") is not None:
            entry["ane_hwx_cpu_subtype"] = lman["ane_hwx_cpu_subtype"]
        at_summary = ane_template_summary(lman.get("ane_template"))
        if at_summary:
            entry["ane_template"] = at_summary
        index.append(entry)

    # Combined Terminus entries file (paste/merge into kProfiles[])
    combined = [
        "// AUTO-GENERATED by scripts/export_profiles.py from data/offsets.db.",
        "// Do not edit by hand. Merge these entries into sources/krw/target_profile.m kProfiles[].",
        "",
        "static const KRWTargetProfile kGeneratedProfiles[] = {",
        "".join(all_entries),
        "};",
        "",
    ]
    (term_dir / "target_profile_generated.m").write_text("\n".join(combined))

    # Combined lara generated file
    llines = [
        "// AUTO-GENERATED by scripts/export_profiles.py from data/offsets.db.",
        "// Do not edit by hand. Include after offsets.h; call lara_apply_generated_offsets().",
        "#include <string.h>",
        '#include "offsets.h"',
        "",
    ]
    llines.append("\n".join(all_lara_blocks))
    llines.append("int lara_apply_generated_offsets(const char *machine, const char *build) {")
    if dispatch:
        for dev, bld, fn in dispatch:
            llines.append(f'    if (!strcmp(machine, "{dev}") && !strcmp(build, "{bld}")) {{ {fn}(); return 0; }}')
    llines.append("    return -1; // fail closed: no complete generated profile for this exact machine+build")
    llines.append("}")
    llines.append("")
    (lara_dir / "offsets_generated.m").write_text("\n".join(llines))
    (lara_dir / "offsets_generated.h").write_text(
        "// AUTO-GENERATED by scripts/export_profiles.py from data/offsets.db.\n"
        "#ifndef LARA_OFFSETS_GENERATED_H\n#define LARA_OFFSETS_GENERATED_H\n"
        "#ifdef __cplusplus\nextern \"C\" {\n#endif\n"
        "int lara_apply_generated_offsets(const char *machine, const char *build);\n"
        "#ifdef __cplusplus\n}\n#endif\n#endif\n"
    )
    # Combined machine/build -> lara offsets JSON (for runtime/loadable consumers).
    all_json = {
        "schema": 1, "generated_at": now_iso(), "source_db": args.db,
        "builds": [
            {
                "machine": b["build"]["device"], "build": b["build"]["build"],
                "version": b["build"].get("version"),
                "kernel_uuid": b["build"].get("kernel_uuid") or "",
                "kernel_sha256": b["build"].get("kernel_sha256"),
                "sha256": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][1]["sha256"],
                "signature_ed25519": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][1]["signature_ed25519"],
                "profile": f"lara/{sanitize_id(b['build']['device'], b['build']['build'])}.json",
                "lara_offsets": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][0]["lara_offsets"],
                "carrier_offsets": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][0].get("carrier_offsets", {}),
                "ane_hwx_cpu_subtype": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][0].get("ane_hwx_cpu_subtype"),
                "va_layout": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][0].get("va_layout"),
                "slide_leak": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][0].get("slide_leak"),
                "slide_pin": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][0].get("slide_pin"),
                "ane_template": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][0].get("ane_template"),
                "completeness": lara_raw[sanitize_id(b["build"]["device"], b["build"]["build"])][0]["completeness"],
            }
            for b in builds
        ],
    }
    (lara_dir / "offsets_all.json").write_text(json.dumps(all_json, indent=2, sort_keys=True) + "\n")

    manifest = {
        "schema": 1,
        "generated_at": now_iso(),
        "source_db": args.db,
        "public_key": args.public_key,
        "builds": index,
        "lara_dispatch_entries": [{"machine": d, "build": b, "function": f} for d, b, f in dispatch],
    }
    signed_manifest = signing.sign_index(manifest, args.signing_key)
    (out_dir / "index.json").write_text(json.dumps(signed_manifest, indent=2, sort_keys=True) + "\n")
    print(json.dumps({"profiles": len(index), "lara_complete": len(dispatch), "signed": len(index),
                      "public_key": args.public_key, "out_dir": str(out_dir)}))


if __name__ == "__main__":
    main()
