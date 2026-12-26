#!/usr/bin/env python3
"""Static offset extraction from an Apple iOS fileset kernelcache.

Pure-Python (stdlib + capstone) extractor used by the CI batch pipeline.
It never executes kernel code; every value is derived from the Mach-O fileset,
the optional symbolicator symbol map (from `ipsw kernel symbolicate`), and
pattern probes over com.apple.kernel __TEXT_EXEC.

Output is a JSON-serialisable dict consumed by extract_build.py.
"""
from __future__ import annotations

import hashlib
import re
import struct
import sys
from dataclasses import dataclass, field
from typing import Any

try:
    from capstone import Cs, CS_ARCH_ARM64, CS_MODE_ARM
except Exception as exc:  # pragma: no cover
    raise SystemExit(f"capstone is required (pip install capstone): {exc}")

MH_MAGIC_64 = 0xFEEDFACF
LC_SEGMENT_64 = 0x19
LC_FILESET_ENTRY = 0x80000035
LC_UUID = 0x1B

# AArch64 encodings used by raw word scans
def is_adrp(w: int) -> bool:
    return (w & 0x9F000000) == 0x90000000

def is_addi64(w: int) -> bool:
    return (w & 0xFF800000) == 0x91000000

def is_ldr64(w: int) -> bool:
    return (w & 0xFFC00000) == 0xF9400000

def is_ldr32(w: int) -> bool:
    return (w & 0xFFC00000) == 0xB9400000

def is_str64(w: int) -> bool:
    return (w & 0xFFC00000) == 0xF9000000

def is_str32(w: int) -> bool:
    return (w & 0xFFC00000) == 0xB9000000

def is_ldrh(w: int) -> bool:
    return (w & 0xFFC00000) == 0x79400000

def is_strh(w: int) -> bool:
    return (w & 0xFFC00000) == 0x79000000

def is_ldrb(w: int) -> bool:
    return (w & 0xFFC00000) == 0x39400000

def is_movz32(w: int) -> bool:
    return (w & 0xFF800000) == 0x52800000

def reg(w: int) -> int:
    return w & 31

def rn(w: int) -> int:
    return (w >> 5) & 31

def imm12(w: int) -> int:
    return (w >> 10) & 0xFFF

def sign_extend(v: int, bits: int) -> int:
    sign = 1 << (bits - 1)
    return (v ^ sign) - sign

def adrp_target(pc: int, w: int) -> int:
    immlo = (w >> 29) & 3
    immhi = (w >> 5) & 0x7FFFF
    imm = sign_extend((immhi << 2) | immlo, 21) << 12
    return ((pc & ~0xFFF) + imm) & 0xFFFFFFFFFFFFFFFF

def add_imm(w: int) -> int:
    v = imm12(w)
    if (w >> 22) & 1:
        v <<= 12
    return v


@dataclass
class Segment:
    name: str
    vmaddr: int
    vmsize: int
    fileoff: int
    filesize: int


@dataclass
class Image:
    name: str
    fileoff: int
    vmaddr: int
    segments: list[Segment] = field(default_factory=list)

    def segment(self, name: str) -> Segment:
        for s in self.segments:
            if s.name == name:
                return s
        raise KeyError(f"{self.name}: missing segment {name}")


def _load_commands(blob: bytes, fileoff: int):
    if fileoff < 0 or fileoff + 32 > len(blob):
        raise ValueError(f"Mach-O header out of range at 0x{fileoff:x}")
    magic, _, _, _, ncmds, sizeofcmds, _, _ = struct.unpack_from("<IiiIIIII", blob, fileoff)
    if magic != MH_MAGIC_64:
        raise ValueError(f"not a 64-bit little-endian Mach-O at 0x{fileoff:x}")
    cur = fileoff + 32
    end = cur + sizeofcmds
    if end > len(blob):
        raise ValueError("truncated Mach-O load commands")
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", blob, cur)
        if cmdsize < 8 or cur + cmdsize > end:
            raise ValueError("invalid Mach-O load command")
        yield cur, cmd, cmdsize
        cur += cmdsize


def _segments(blob: bytes, fileoff: int) -> list[Segment]:
    out = []
    for cur, cmd, _ in _load_commands(blob, fileoff):
        if cmd != LC_SEGMENT_64:
            continue
        name_raw, vmaddr, vmsize, foff, fsize = struct.unpack_from("<16sQQQQ", blob, cur + 8)
        name = name_raw.split(b"\0", 1)[0].decode("ascii", "replace")
        out.append(Segment(name, vmaddr, vmsize, foff, fsize))
    return out


def parse_fileset(blob: bytes) -> tuple[list[Segment], dict[str, Image]]:
    outer = _segments(blob, 0)
    images: dict[str, Image] = {}
    for cur, cmd, cmdsize in _load_commands(blob, 0):
        if cmd != LC_FILESET_ENTRY:
            continue
        vmaddr, fileoff, name_off, _ = struct.unpack_from("<QQII", blob, cur + 8)
        name = blob[cur + name_off:cur + cmdsize].split(b"\0", 1)[0].decode("utf-8", "replace")
        images[name] = Image(name, fileoff, vmaddr, _segments(blob, fileoff))
    if "com.apple.kernel" not in images:
        raise ValueError("fileset has no com.apple.kernel entry")
    return outer, images


def uuid_of(blob: bytes, fileoff: int) -> str | None:
    for cur, cmd, cmdsize in _load_commands(blob, fileoff):
        if cmd == LC_UUID and cmdsize >= 24:
            raw = blob[cur + 8:cur + 24]
            h = raw.hex().upper()
            return f"{h[0:8]}-{h[8:12]}-{h[12:16]}-{h[16:20]}-{h[20:32]}"
    return None


class Kernel:
    def __init__(self, blob: bytes):
        self.blob = blob
        self.outer, self.images = parse_fileset(blob)
        self.kernel = self.images["com.apple.kernel"]
        self.text_exec = self.kernel.segment("__TEXT_EXEC")
        self.code = blob[self.text_exec.fileoff:self.text_exec.fileoff + self.text_exec.filesize]
        self.code_base = self.text_exec.vmaddr
        self.words = memoryview(self.code).cast("I")
        self.md = Cs(CS_ARCH_ARM64, CS_MODE_ARM)
        self.md.skipdata = True

    def read(self, va: int, n: int) -> bytes:
        for s in self.kernel.segments:
            if s.vmaddr <= va and va + n <= s.vmaddr + s.filesize:
                o = s.fileoff + va - s.vmaddr
                return self.blob[o:o + n]
        return b""

    def disasm(self, va: int, n: int) -> list[Any]:
        return list(self.md.disasm(self.read(va, n), va))

    def in_data(self, va: int) -> bool:
        for s in self.kernel.segments:
            if s.vmaddr <= va < s.vmaddr + s.vmsize:
                return s.name not in ("__TEXT_EXEC", "__TEXT_BOOT_EXEC", "__TEXT", "__PRELINK_TEXT")
        return False

    def in_image(self, va: int) -> bool:
        for s in self.kernel.segments:
            if s.vmaddr <= va < s.vmaddr + s.vmsize:
                return True
        return False


def parse_hexish(s: str) -> int | None:
    s = s.strip()
    m = re.search(r"0x([0-9a-fA-F]+)", s)
    if m:
        return int(m.group(1), 16)
    if re.fullmatch(r"-?\d+", s):
        return int(s, 10)
    return None


# ---------------------------------------------------------------------------
# Symbol / pointer probes
# ---------------------------------------------------------------------------

def probe_pinsertchild(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    """Derive allproc and kernproc from the pinsertchild function.

    allproc: ADRP+ADD page+imm followed by ADRP same page + LDR [reg,#imm]
    kernproc: ADRP+LDR page+imm compared against the parent proc (cmp x20,reg)
    """
    notes: list[str] = []
    out: dict[str, Any] = {}
    start = syms.get("pinsertchild")
    if start is None:
        notes.append("symbol pinsertchild missing; allproc/kernproc not derived")
        return out, notes
    insns = k.disasm(start, 0x500)
    adrp_page: dict[int, int] = {}
    allproc = None
    for idx, ins in enumerate(insns):
        m = re.fullmatch(r"adrp (x\d+), #0x([0-9a-f]+)", f"{ins.mnemonic} {ins.op_str}")
        if m:
            adrp_page[int(m.group(1)[1:])] = int(m.group(2), 16)
            continue
        m = re.fullmatch(r"add (x\d+), (x\d+), #0x([0-9a-f]+)", f"{ins.mnemonic} {ins.op_str}")
        if m and m.group(1) == m.group(2):
            r = int(m.group(1)[1:])
            imm = int(m.group(3), 16)
            if r in adrp_page and 0 < imm < 0x1000:
                page = adrp_page[r]
                for j in range(idx + 1, min(idx + 8, len(insns))):
                    nxt = insns[j]
                    m2 = re.fullmatch(r"adrp (x\d+), #0x([0-9a-f]+)", f"{nxt.mnemonic} {nxt.op_str}")
                    if not m2 or int(m2.group(2), 16) != page:
                        continue
                    for l in insns[j + 1:j + 4]:
                        m3 = re.fullmatch(r"ldr (x\d+), \[(x\d+), #0x([0-9a-f]+)\]", f"{l.mnemonic} {l.op_str}")
                        if m3 and m3.group(2) == m2.group(1) and int(m3.group(3), 16) == imm:
                            target = page + imm
                            if k.in_data(target):
                                allproc = target
                                break
                    if allproc:
                        break
            if allproc:
                break
    if allproc is None:
        notes.append("allproc pattern not found in pinsertchild")
    else:
        out["allproc"] = allproc

    # kernproc: look for adrp xR,page; ldr xR,[xR,#imm]; cmp x20,xR; b.eq
    kernproc = None
    for idx in range(len(insns) - 3):
        a, b, c, d = insns[idx:idx + 4]
        m = re.fullmatch(r"adrp (x\d+), #0x([0-9a-f]+)", f"{a.mnemonic} {a.op_str}")
        if not m:
            continue
        r = m.group(1)
        page = int(m.group(2), 16)
        m2 = re.fullmatch(rf"ldr {r}, \[{r}, #0x([0-9a-f]+)\]", f"{b.mnemonic} {b.op_str}")
        if not m2:
            continue
        target = page + int(m2.group(1), 16)
        if not k.in_data(target):
            continue
        if c.mnemonic == "cmp" and c.op_str.startswith("x20, ") and c.op_str.endswith(r):
            if d.mnemonic == "b.eq":
                kernproc = target
                break
    if kernproc is None:
        # looser fallback: first adrp+ldr into data followed by cmp/b.eq
        for idx in range(len(insns) - 4):
            a, b, c, d = insns[idx:idx + 4]
            m = re.fullmatch(r"adrp (x\d+), #0x([0-9a-f]+)", f"{a.mnemonic} {a.op_str}")
            if not m:
                continue
            r = m.group(1)
            m2 = re.fullmatch(rf"ldr {r}, \[{r}, #0x([0-9a-f]+)\]", f"{b.mnemonic} {b.op_str}")
            if not m2:
                continue
            target = int(m.group(2), 16) + int(m2.group(1), 16)
            if k.in_data(target) and c.mnemonic == "cmp" and d.mnemonic == "b.eq":
                kernproc = target
                break
    if kernproc is None:
        notes.append("kernproc pattern not found in pinsertchild")
    else:
        out["kernproc"] = kernproc

    # proc fields visible in pinsertchild
    def add(name, val, addr, probe):
        out[name] = {"value": val, "evidence": hex(addr), "probe": probe}

    # p_pid: ldr wR, [x20, #imm]; str wR, [x21, #0x20]
    for idx in range(len(insns) - 1):
        a, b = insns[idx:idx + 2]
        m = re.fullmatch(r"ldr (w\d+), \[x20, #(0x[0-9a-f]+|\d+)\]", f"{a.mnemonic} {a.op_str}")
        if not m:
            continue
        r = m.group(1)
        m2 = re.fullmatch(rf"str {r}, \[x21, #(0x[0-9a-f]+|\d+)\]", f"{b.mnemonic} {b.op_str}")
        if m2 and int(m2.group(1), 0) == 0x20:
            add("proc_p_pid", int(m.group(2), 0), a.address, "pinsertchild_parent_pid_copy")
            break
    # p_proc_ro: ldr x1, [x20, #imm] followed by a proc_ro range/compare using x1
    for idx, ins in enumerate(insns):
        m = re.fullmatch(r"ldr (x\d+), \[x20, #(0x[0-9a-f]+|\d+)\]", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        r = m.group(1)
        imm = int(m.group(2), 0)
        if not (0x10 <= imm <= 0x40):
            continue
        if any(x.mnemonic == "cmp" and x.op_str.endswith(f", {r}") for x in insns[idx + 1:idx + 8]):
            add("proc_p_proc_ro", imm, ins.address, "pinsertchild_proc_ro_compare")
            break
    # p_flag: add xD, x21, #imm ; ... ldclr w?, xD, [xD]
    for idx, ins in enumerate(insns):
        m = re.fullmatch(r"add (x\d+), x21, #(0x[0-9a-f]+|\d+)", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        rd = m.group(1)
        imm = int(m.group(2), 0)
        if any(x.mnemonic.startswith("ldclr") and f"[{rd}]" in x.op_str for x in insns[idx + 1:idx + 5]):
            add("proc_p_flag", imm, ins.address, "pinsertchild_flag_ldclr")
            break
    # proc_task_alloc: adds xD, x21, #imm (>0x800)
    for idx, ins in enumerate(insns):
        m = re.fullmatch(r"adds? (x\d+), x21, #(0x[0-9a-f]+|\d+)", f"{ins.mnemonic} {ins.op_str}")
        if m:
            imm = int(m.group(2), 0)
            if imm >= 0x800:
                add("proc_task_alloc", imm, ins.address, "pinsertchild_proc_task_alloc")
                break
    # p_list layout: str x21,[x8]; str x8,[x21,#8] around allproc insertion
    for idx in range(len(insns) - 1):
        a, b = insns[idx:idx + 2]
        if a.mnemonic == "str" and a.op_str.startswith("x21, [x") and b.mnemonic == "str" and re.fullmatch(r"x\d+, \[x21, #8\]", b.op_str):
            add("proc_p_list_le_next", 0, a.address, "pinsertchild_allproc_list_insert")
            add("proc_p_list_le_prev", 8, b.address, "pinsertchild_allproc_list_insert")
            break
    return out, notes


def probe_thread_ro(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    """Derive thread->thread_ro, thread_ro->proc/task from panic_get_thread_proc_task."""
    notes = []
    out: dict[str, Any] = {}
    start = syms.get("panic_get_thread_proc_task")
    if start is None:
        notes.append("symbol panic_get_thread_proc_task missing; thread_ro offsets skipped")
        return out, notes
    insns = k.disasm(start, 0x200)
    t_tro = None
    t_tro_reg = None
    for idx, ins in enumerate(insns):
        m = re.fullmatch(r"ldr (x\d+), \[(x\d+), #(0x[0-9a-f]+|\d+)\]", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        imm = int(m.group(3), 0)
        if not (0x300 <= imm <= 0x800):
            continue
        rd = m.group(1)
        children = []
        for x in insns[idx + 1:idx + 40]:
            m2 = re.fullmatch(rf"ldr (x\d+), \[{rd}, #(0x[0-9a-f]+|\d+)\]", f"{x.mnemonic} {x.op_str}")
            if m2:
                children.append((int(m2.group(2), 0), x.address))
        if len(children) >= 2:
            t_tro, t_tro_reg = imm, rd
            out["thread_t_tro"] = {"value": imm, "evidence": hex(ins.address), "probe": "panic_get_thread_proc_task_tro_load"}
            for child_imm, addr in children:
                if child_imm == 0x28:
                    out["thread_ro_tro_task"] = {"value": child_imm, "evidence": hex(addr), "probe": "panic_get_thread_proc_task_tro_task"}
                elif child_imm == 0x18:
                    out["thread_ro_tro_proc"] = {"value": child_imm, "evidence": hex(addr), "probe": "panic_get_thread_proc_task_tro_proc"}
            break
    if t_tro is None:
        notes.append("thread_t_tro pattern not found in panic_get_thread_proc_task")
    for name in ("thread_t_tro", "thread_ro_tro_proc", "thread_ro_tro_task"):
        if name not in out:
            notes.append(f"{name} probe not found")
    return out, notes


def probe_proc_fields(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    notes = []
    out: dict[str, Any] = {}
    # p_textvp from proc_pidpathinfo_internal: ldr x16,[x0,#imm]; add x17,x0,#imm
    start = syms.get("proc_pidpathinfo_internal")
    if start is not None:
        insns = k.disasm(start, 0x200)
        for idx, a in enumerate(insns):
            m = re.fullmatch(r"ldr x16, \[x0, #(0x[0-9a-f]+|\d+)\]", f"{a.mnemonic} {a.op_str}")
            if not m:
                continue
            imm = int(m.group(1), 0)
            if any(b.mnemonic == "add" and b.op_str == f"x17, x0, #{hex(imm)}" for b in insns[idx + 1:idx + 4]):
                out["proc_p_textvp"] = {"value": imm, "evidence": hex(a.address), "probe": "proc_pidpathinfo_textvp_autda"}
                break
        if "proc_p_textvp" not in out:
            notes.append("proc_p_textvp probe not found")
    else:
        notes.append("symbol proc_pidpathinfo_internal missing; p_textvp skipped")
    # proc_ro->task from proc_ro_ref_task: ldr x8,[x0,#imm]
    start = syms.get("proc_ro_ref_task")
    if start is not None:
        insns = k.disasm(start, 0x80)
        for ins in insns:
            m = re.fullmatch(r"ldr x\d+, \[x0, #(0x[0-9a-f]+|\d+)\]", f"{ins.mnemonic} {ins.op_str}")
            if m and int(m.group(1), 0) < 0x40:
                out["proc_ro_pr_task"] = {"value": int(m.group(1), 0), "evidence": hex(ins.address), "probe": "proc_ro_ref_task_task_load"}
                break
        if "proc_ro_pr_task" not in out:
            notes.append("proc_ro_pr_task probe not found")
    else:
        notes.append("symbol proc_ro_ref_task missing; pr_task skipped")
    return out, notes


def probe_task_fields(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    notes = []
    out: dict[str, Any] = {}
    start = syms.get("task_create_internal")
    if start is not None:
        insns = k.disasm(start, 0xa00)
        base_reg = None
        size = None
        for idx, ins in enumerate(insns):
            m = re.fullmatch(r"adds (x\d+), (x\d+), #(0x[0-9a-f]+|\d+)", f"{ins.mnemonic} {ins.op_str}")
            if m and 0x400 <= int(m.group(3), 0) <= 0x1000:
                base_reg = m.group(2)
                size = int(m.group(3), 0)
                out["task_size"] = {"value": size, "evidence": hex(ins.address), "probe": "task_create_internal_size_add"}
                break
        if base_reg:
            for idx, ins in enumerate(insns):
                m = re.fullmatch(rf"stp (x\d+), (x\d+), \[{base_reg}, #(0x[0-9a-f]+|\d+)\]", f"{ins.mnemonic} {ins.op_str}")
                if m and 0x40 <= int(m.group(3), 0) <= 0x80 and m.group(1) == m.group(2):
                    out["task_threads_next"] = {"value": int(m.group(3), 0), "evidence": hex(ins.address), "probe": "task_create_internal_threads_list_init"}
                    break
            store_imms = set()
            for ins in insns:
                m = re.fullmatch(rf"str (x\d+), \[{base_reg}, #(0x[0-9a-f]+|\d+)\]", f"{ins.mnemonic} {ins.op_str}")
                if not m:
                    continue
                imm = int(m.group(2), 0)
                if 0x20 <= imm <= 0x40:
                    out.setdefault("task_map", {"value": imm, "evidence": hex(ins.address), "probe": "task_create_internal_map_store"})
                elif 0x300 <= imm <= 0x500:
                    store_imms.add(imm)
            # task->proc_ro: store immediately after the proc_ro_ref_task call in
            # task_create_internal (bl proc_ro_ref_task ... str xR,[task,#imm]).
            prt = syms.get("proc_ro_ref_task")
            found_ro = False
            if prt is not None:
                for idx, ins in enumerate(insns):
                    if ins.mnemonic == "bl" and ins.op_str == f"#{hex(prt)}":
                        for x in insns[idx + 1:idx + 40]:
                            m = re.fullmatch(rf"str x\d+, \[{base_reg}, #(0x[0-9a-f]+|\d+)\]", f"{x.mnemonic} {x.op_str}")
                            if m and 0x300 <= int(m.group(1), 0) <= 0x500:
                                out["task_proc_ro"] = {"value": int(m.group(1), 0), "evidence": hex(x.address), "probe": "task_create_internal_proc_ro_after_ref_task"}
                                found_ro = True
                                break
                        if found_ro:
                            break
            if not found_ro and store_imms:
                # fallback: the highest-offset pointer store in the task struct
                imm = max(store_imms)
                out["task_proc_ro"] = {"value": imm, "evidence": hex(insns[0].address), "probe": "task_create_internal_proc_ro_store"}
        for name in ("task_map", "task_threads_next", "task_proc_ro"):
            if name not in out:
                notes.append(f"{name} probe not found")
    else:
        notes.append("symbol task_create_internal missing; task fields skipped")
    start = syms.get("task_init")
    if start is not None:
        insns = k.disasm(start, 0x400)
        for idx in range(len(insns) - 2):
            a, b = insns[idx:idx + 2]
            m = re.fullmatch(r"ldr x16, \[x0, #(0x[0-9a-f]+|\d+)\]", f"{a.mnemonic} {a.op_str}")
            if not m:
                continue
            imm = int(m.group(1), 0)
            if b.mnemonic == "cbz" and b.op_str.startswith("x16"):
                # look for add x17,x0,#imm and movk/autda nearby
                win = insns[idx + 2:idx + 6]
                if any(x.mnemonic == "add" and x.op_str == f"x17, x0, #{hex(imm)}" for x in win):
                    out["task_itk_space"] = {"value": imm, "evidence": hex(a.address), "probe": "task_init_itk_space_autda"}
                    break
        if "task_itk_space" not in out:
            notes.append("task_itk_space probe not found")
    else:
        notes.append("symbol task_init missing; itk_space skipped")
    return out, notes


def probe_ipc_port(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    notes = []
    out: dict[str, Any] = {}
    start = syms.get("mach_port_kobject_description_from_user")
    if start is None:
        notes.append("symbol mach_port_kobject_description_from_user missing; ipc_port skipped")
        return out, notes
    insns = k.disasm(start, 0x400)
    cands = []
    for idx, ins in enumerate(insns):
        m = re.fullmatch(r"ldr x16, \[x17, #(0x[0-9a-f]+|\d+)\]!", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        imm = int(m.group(1), 0)
        win = insns[idx + 1:idx + 6]
        if any(x.mnemonic == "autda" for x in win):
            cands.append((imm, ins.address))
    uniq = sorted(set(x[0] for x in cands))
    if len(uniq) == 1:
        out["ipc_port_ip_kobject"] = {"value": uniq[0], "evidence": hex(cands[0][1]), "probe": "mach_port_kobject_ipc_port_autda"}
    else:
        notes.append(f"ipc_port_ip_kobject candidates={[hex(x) for x in uniq]}")
    return out, notes


def probe_vnode_fields(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    notes = []
    out: dict[str, Any] = {}
    start = syms.get("vnode_getname_printable")
    if start is not None:
        for ins in k.disasm(start, 0x80):
            m = re.fullmatch(r"ldr x\d+, \[x19, #(0x[0-9a-f]+|\d+)\]", f"{ins.mnemonic} {ins.op_str}")
            if m:
                imm = int(m.group(1), 0)
                if 0x80 <= imm <= 0x100:
                    out["vnode_v_name"] = {"value": imm, "evidence": hex(ins.address), "probe": "vnode_getname_printable_name_load"}
                    break
        if "vnode_v_name" not in out:
            notes.append("vnode_v_name probe not found")
    else:
        notes.append("symbol vnode_getname_printable missing; v_name skipped")
    start = syms.get("vnode_rele_internal")
    if start is not None:
        for ins in k.disasm(start, 0x300):
            m = re.fullmatch(r"ldr x16, \[x17, #(0x[0-9a-f]+|\d+)\]!", f"{ins.mnemonic} {ins.op_str}")
            if m and int(m.group(1), 0) >= 0xb0:
                out["vnode_v_mount"] = {"value": int(m.group(1), 0), "evidence": hex(ins.address), "probe": "vnode_rele_internal_mount_autda"}
                break
        if "vnode_v_mount" not in out:
            notes.append("vnode_v_mount probe not found")
    else:
        notes.append("symbol vnode_rele_internal missing; v_mount skipped")
    start = syms.get("vnode_ref_ext")
    if start is not None:
        insns = k.disasm(start, 0x1b0)
        # v_iocount: ldr wR,[x19,#imm]; cmp wR,#0 ; then v_usecount next
        count_offs = []
        for idx in range(len(insns) - 1):
            a, b = insns[idx:idx + 2]
            m = re.fullmatch(r"ldr (w\d+), \[x19, #(0x[0-9a-f]+|\d+)\]", f"{a.mnemonic} {a.op_str}")
            if m and b.mnemonic == "cmp" and b.op_str == f"{m.group(1)}, #0":
                count_offs.append((int(m.group(2), 0), a.address))
        if len(count_offs) >= 2:
            out["vnode_v_iocount"] = {"value": count_offs[0][0], "evidence": hex(count_offs[0][1]), "probe": "vnode_ref_ext_iocount_check"}
            out["vnode_v_usecount"] = {"value": count_offs[1][0], "evidence": hex(count_offs[1][1]), "probe": "vnode_ref_ext_usecount_check"}
        for idx in range(len(insns) - 2):
            a, b, c = insns[idx:idx + 3]
            m = re.fullmatch(r"ldr (w\d+), \[x19, #(0x[0-9a-f]+|\d+)\]", f"{a.mnemonic} {a.op_str}")
            if not m:
                continue
            r = m.group(1)
            imm = int(m.group(2), 0)
            parts = b.op_str.split(", ")
            if b.mnemonic == "add" and len(parts) == 3 and parts[1] == r and parts[2] == "#1" and c.mnemonic == "str" and c.op_str.startswith("w") and f"[x19, #{hex(imm)}]" in c.op_str:
                out.setdefault("vnode_v_writecount", {"value": imm, "evidence": hex(a.address), "probe": "vnode_ref_ext_writecount_inc"})
        rmw_cands = []
        for idx, a in enumerate(insns):
            m = re.fullmatch(r"ldr (w\d+), \[x19, #(0x[0-9a-f]+|\d+)\]", f"{a.mnemonic} {a.op_str}")
            if not m:
                continue
            imm = int(m.group(2), 0)
            win = insns[idx + 1:idx + 30]
            if not any(b.mnemonic == "str" and b.op_str.endswith(f"[x19, #{hex(imm)}]") for b in win):
                continue
            # exclude the writecount/kusecount increment pattern (add w?,w?,#1; str)
            has_inc = any(
                b.mnemonic == "add" and b.op_str.endswith(", #1") and
                any(c.mnemonic == "str" and c.op_str.endswith(f"[x19, #{hex(imm)}]") for c in win[win.index(b) + 1:win.index(b) + 3])
                for b in win
            )
            rmw_cands.append((imm, a.address, has_inc))
        non_inc = [(imm, addr2) for imm, addr2, inc in rmw_cands if not inc and imm != out.get("vnode_v_writecount", {}).get("value")]
        if non_inc:
            imm, addr2 = non_inc[0]
            out["vnode_v_flag"] = {"value": imm, "evidence": hex(addr2), "probe": "vnode_ref_ext_flag_rmw"}
        for name in ("vnode_v_iocount", "vnode_v_usecount", "vnode_v_writecount", "vnode_v_flag"):
            if name not in out:
                notes.append(f"{name} probe not found")
    else:
        notes.append("symbol vnode_ref_ext missing; vnode counters skipped")
    return out, notes


def probe_namecache(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    notes = []
    out: dict[str, Any] = {}
    start = syms.get("cache_enter_locked")
    if start is None:
        notes.append("symbol cache_enter_locked missing; namecache skipped")
        return out, notes
    insns = k.disasm(start, 0x600)
    # stp xA,xB,[xN,#imm] ; str w?,[xN,#imm+0x10] ; str x3,[xN,#imm+0x18]
    for idx in range(len(insns) - 1):
        a, b = insns[idx:idx + 2]
        m = re.fullmatch(r"stp (x\d+), (x\d+), \[(x\d+), #(0x[0-9a-f]+|\d+)\]", f"{a.mnemonic} {a.op_str}")
        if not m:
            continue
        base = m.group(3)
        imm = int(m.group(4), 0)
        if not (0x40 <= imm <= 0x60):
            continue
        win = insns[idx + 1:idx + 12]
        has_hash = any(x.mnemonic == "str" and re.fullmatch(rf"w\d+, \[{base}, #{hex(imm + 0x10)}\]", x.op_str) for x in win)
        has_name = any(x.mnemonic == "str" and re.fullmatch(rf"x\d+, \[{base}, #{hex(imm + 0x18)}\]", x.op_str) for x in win)
        if has_hash and has_name:
            out["namecache_nc_dvp"] = {"value": imm, "evidence": hex(a.address), "probe": "cache_enter_locked_dvp_vp_pair"}
            out["namecache_nc_vp"] = {"value": imm + 8, "evidence": hex(a.address), "probe": "cache_enter_locked_dvp_vp_pair"}
            out["namecache_nc_name"] = {"value": imm + 0x18, "evidence": hex(a.address), "probe": "cache_enter_locked_name_store"}
            break
    if "namecache_nc_vp" not in out:
        notes.append("namecache nc_vp/dvp/name probe not found")
    # vnode ncchildren head / nclinks head: pre-index list-head loads in cache_enter_locked
    for ins in insns:
        m = re.fullmatch(r"ldr x\d+, \[x\d+, #(0x[0-9a-f]+|\d+)\]!", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        imm = int(m.group(1), 0)
        if imm == 0x30:
            out.setdefault("vnode_v_ncchildren_tqh_first", {"value": imm, "evidence": hex(ins.address), "probe": "cache_enter_locked_vnode_ncchildren"})
        elif imm == 0x40:
            out.setdefault("vnode_v_nclinks_lh_first", {"value": imm, "evidence": hex(ins.address), "probe": "cache_enter_locked_vnode_nclinks"})
    for name in ("vnode_v_ncchildren_tqh_first", "vnode_v_nclinks_lh_first"):
        if name not in out:
            notes.append(f"{name} probe not found")
    # namecache child next/prev: str x9,[x10,#0x10]! ; str x10,[x9,#0x18]  OR  str x21,[x8,#0x10]!/str x8,[x21,#0x18]
    found = False
    for idx, ins in enumerate(insns):
        m = re.fullmatch(r"str (x\d+), \[(x\d+), #0x10\]!", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        ra, rb = m.group(1), m.group(2)
        if any(x.mnemonic == "str" and x.op_str == f"{rb}, [{ra}, #0x18]" for x in insns[idx + 1:idx + 5]):
            out["namecache_nc_child_tqe_next"] = {"value": 0x10, "evidence": hex(ins.address), "probe": "cache_enter_locked_child_tailq_insert"}
            out["namecache_nc_child_tqe_prev"] = {"value": 0x18, "evidence": hex(ins.address), "probe": "cache_enter_locked_child_tailq_insert"}
            found = True
            break
    if not found:
        notes.append("namecache nc_child next/prev probe not found")
    return out, notes


def probe_thread_task_threads(k: Kernel) -> tuple[dict[str, Any], list[str]]:
    """Raw scan for the thread->task_threads {next,prev} pair."""
    w = k.words
    n = len(w)
    hits = []
    for i in range(n - 1):
        a, b = w[i], w[i + 1]
        if is_ldr64(a) and is_ldr64(b) and rn(a) == rn(b) and rn(a) != 31:
            ia = imm12(a) * 8
            ib = imm12(b) * 8
            if 0x300 <= ia <= 0x800 and ib == ia + 8:
                # list-head anchor check: nearby add x?,x?,#ia and #ib (the list
                # unlink path computes &thread->task_threads + offset)
                near = w[i + 2:i + 24]
                has_ia = any(is_addi64(x) and add_imm(x) == ia for x in near)
                has_ib = any(is_addi64(x) and add_imm(x) == ib for x in near)
                if has_ia and has_ib:
                    # prefer the pair in the task/thread list-head unlink function
                    # (nearby add #0x50 = task->threads head)
                    has_head = any(is_addi64(x) and add_imm(x) == 0x50 for x in w[max(0, i - 24):i])
                    hits.append((0 if has_head else 1, k.code_base + i * 4, ia, ib))
    if not hits:
        return {}, ["thread_task_threads probe not found"]
    hits.sort()
    _, addr, ia, ib = hits[0]
    return {
        "thread_task_threads_next": {"value": ia, "evidence": hex(addr), "probe": "thread_task_threads_ldr_pair"},
        "thread_task_threads_prev": {"value": ib, "evidence": hex(addr + 4), "probe": "thread_task_threads_ldr_pair"},
    }, []


def probe_rootvnode(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    notes: list[str] = []
    out: dict[str, Any] = {}
    start = syms.get("imageboot_mount_image")
    if start is None:
        notes.append("symbol imageboot_mount_image missing; rootvnode not derived")
        return out, notes
    insns = k.disasm(start, 0x300)
    adrp_page: dict[int, int] = {}
    candidates: list[int] = []
    for idx, ins in enumerate(insns):
        m = re.fullmatch(r"adrp (x\d+), #0x([0-9a-f]+)", f"{ins.mnemonic} {ins.op_str}")
        if m:
            adrp_page[int(m.group(1)[1:])] = int(m.group(2), 16)
            continue
        m = re.fullmatch(r"ldr (x\d+), \[(x\d+), #0x([0-9a-f]+)\]", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        rn_s = m.group(2)
        rn_i = int(rn_s[1:])
        imm = int(m.group(3), 16)
        if rn_i not in adrp_page or imm == 0:
            continue
        target = adrp_page[rn_i] + imm
        if not k.in_data(target):
            continue
        # require a store to the same global later in this function
        stored = any(
            re.fullmatch(rf"str (x\d+|w\d+), \[{rn_s}, #0x([0-9a-f]+)\]", f"{x.mnemonic} {x.op_str}")
            and int(re.fullmatch(rf"str (?:x\d+|w\d+), \[{rn_s}, #0x([0-9a-f]+)\]", f"{x.mnemonic} {x.op_str}").group(1), 16) == imm
            for x in insns[idx + 1:]
        )
        if stored:
            candidates.append(target)
    uniq = sorted(set(candidates))
    if len(uniq) == 1:
        out["rootvnode"] = uniq[0]
    elif uniq:
        # first candidate is normally rootvnode in imageboot_mount_image
        out["rootvnode"] = uniq[0]
        notes.append(f"rootvnode candidates={[hex(x) for x in uniq]}; picked first")
    else:
        notes.append("rootvnode pattern not found in imageboot_mount_image")
    return out, notes


# ---------------------------------------------------------------------------
# Raw word-scan probes
# ---------------------------------------------------------------------------

def scan_thread_options(k: Kernel) -> tuple[dict[str, Any], list[str]]:
    w = k.words
    n = len(w)
    hits = []
    for i in range(n - 3):
        orr_imm = (w[i + 1] & 0x7F800000) == 0x32000000
        if is_ldrh(w[i]) and rn(w[i]) == 0 and orr_imm and is_strh(w[i + 2]) and rn(w[i + 2]) == 0 and w[i + 3] == 0xD65F03C0:
            a = imm12(w[i]) * 2
            b = imm12(w[i + 2]) * 2
            if a == b and reg(w[i]) == reg(w[i + 2]):
                hits.append((k.code_base + i * 4, a))
    notes = []
    if len(hits) != 1:
        notes.append(f"thread_options probe hits={len(hits)} (expected 1)")
        if not hits:
            return {}, notes
    addr, off = hits[0]
    return {"thread_options": {"value": off, "evidence": hex(addr), "probe": "thread_options_setter"}}, notes


def scan_mach_exc_info(k: Kernel) -> tuple[dict[str, Any], list[str]]:
    w = k.words
    n = len(w)
    hits = []
    for i in range(n - 3):
        a, b, c, d = w[i], w[i + 1], w[i + 2], w[i + 3]
        if is_str32(a) and is_str32(b) and is_str64(c) and is_str64(d):
            if rn(a) == rn(b) == rn(c) == rn(d) != 31:
                ba = imm12(a) * 4
                bb = imm12(b) * 4
                bc = imm12(c) * 8
                bd = imm12(d) * 8
                if bb == ba + 4 and bc == ba + 8 and bd == ba + 16:
                    hits.append((k.code_base + i * 4, ba, rn(a)))
    notes = []
    if len(hits) != 1:
        notes.append(f"mach_exc_info probe hits={len(hits)} (expected 1)")
        if not hits:
            return {}, notes
    addr, base, base_reg = hits[0]
    out = {
        "thread_mach_exc_info_os_reason": {"value": base, "evidence": hex(addr), "probe": "mach_exc_info_store_quad"},
        "thread_mach_exc_info_exception_type": {"value": base + 4, "evidence": hex(addr + 4), "probe": "mach_exc_info_store_quad"},
        "thread_mach_exc_info_code": {"value": base + 8, "evidence": hex(addr + 8), "probe": "mach_exc_info_store_quad"},
        "thread_mach_exc_info_subcode": {"value": base + 16, "evidence": hex(addr + 16), "probe": "mach_exc_info_store_quad"},
    }
    # ast: nearby add xD, xBase, #imm ; mov w?, #0x1000 ; ldset [xD]
    insns = k.disasm(addr, 0x120)
    for j, ins in enumerate(insns):
        m = re.fullmatch(r"add (x\d+), (x\d+), #0x([0-9a-f]+)", f"{ins.mnemonic} {ins.op_str}")
        if not m or int(m.group(2)[1:]) != base_reg:
            continue
        rd = m.group(1)
        imm = int(m.group(3), 16)
        if imm > 0x1000:
            continue
        window = insns[j + 1:j + 4]
        has_mov = any(x.mnemonic == "mov" and x.op_str.endswith("#0x1000") for x in window)
        has_ldset = any(x.mnemonic.startswith("ldset") and f"[{rd}]" in x.op_str for x in window)
        if has_mov and has_ldset:
            out["thread_ast"] = {"value": imm, "evidence": hex(ins.address), "probe": "mach_exc_ast_ldset"}
            break
    if "thread_ast" not in out:
        notes.append("thread_ast probe not found near mach_exc_info stores")
    return out, notes


def scan_thread_mutex(k: Kernel) -> tuple[dict[str, Any], list[str]]:
    w = k.words
    n = len(w)
    casa_mask = 0xFFE0FC00
    casa_val = 0xC8E87D49 & casa_mask
    notes = []
    hits = []
    for i in range(2, n - 6):
        if (w[i] & casa_mask) != casa_val:
            continue
        insns = k.disasm(k.code_base + (i - 2) * 4, 0x30)
        if len(insns) < 6:
            continue
        a, b, c = insns[0], insns[1], insns[2]
        m0 = re.fullmatch(r"ldr (w\d+), \[(x\d+), #0x([0-9a-f]+)\]", f"{a.mnemonic} {a.op_str}")
        m1 = re.fullmatch(r"add (x\d+), (x\d+), #0x([0-9a-f]+)", f"{b.mnemonic} {b.op_str}")
        m2 = re.fullmatch(r"casa (x\d+), (w\d+|x\d+), \[(x\d+)\]", f"{c.mnemonic} {c.op_str}")
        if not (m0 and m1 and m2):
            continue
        if int(m2.group(2)[1:]) != int(m0.group(1)[1:]) or m2.group(3) != m1.group(1):
            continue
        ctid = int(m0.group(3), 16)
        mutex = int(m1.group(3), 16)
        base_reg = m1.group(2)
        # confirm the active-byte access at mutex-0xd nearby
        ok = any(
            re.fullmatch(rf"ldrb w\d+, \[{base_reg}, #0x([0-9a-f]+)\]", f"{x.mnemonic} {x.op_str}")
            and int(re.fullmatch(rf"ldrb w\d+, \[{base_reg}, #0x([0-9a-f]+)\]", f"{x.mnemonic} {x.op_str}").group(1), 16) == mutex - 0xD
            for x in insns[3:10]
        )
        if ok:
            hits.append((a.address, ctid, mutex))
    if not hits:
        notes.append("thread_mutex probe hits=0")
        return {}, notes
    if len({(x[1], x[2]) for x in hits}) != 1:
        notes.append(f"thread_mutex probe disagrees: {hits[:5]}")
        return {}, notes
    if len(hits) > 1:
        notes.append(f"thread_mutex probe matched {len(hits)} inlined sites with identical offsets; using first")
    addr, ctid, mutex = hits[0]
    out = {
        "thread_ctid": {"value": ctid, "evidence": hex(addr), "probe": "thread_set_exception_ports_casa"},
        "thread_mutex_lock_word": {"value": mutex, "evidence": hex(addr), "probe": "thread_set_exception_ports_casa"},
        "thread_mutex_lck_mtx_s": {"value": mutex - 8, "evidence": hex(addr), "probe": "derived: lock_word-8"},
    }
    # thread_ro->tro_exc_actions: ldr x?, [x27, #imm] near a mutex block (x27 = thread_ro)
    for hit_addr, _, _ in hits:
        for ins in k.disasm(max(k.code_base, hit_addr - 0x80), 0x180):
            m = re.fullmatch(r"ldr x\d+, \[x27, #(0x[0-9a-f]+|\d+)\]", f"{ins.mnemonic} {ins.op_str}")
            if m:
                imm = int(m.group(1), 0)
                if 0x10 <= imm <= 0x80:
                    out["thread_ro_tro_exc_actions"] = {"value": imm, "evidence": hex(ins.address), "probe": "thread_set_exception_ports_tro_exc_actions"}
                    break
        if "thread_ro_tro_exc_actions" in out:
            break
    if "thread_ro_tro_exc_actions" not in out:
        notes.append("thread_ro_tro_exc_actions probe not found")
    return out, notes


def scan_machine_load_context(k: Kernel) -> tuple[dict[str, Any], list[str]]:
    w = k.words
    n = len(w)
    notes = []
    hits = []
    for i in range(n - 3):
        a, b, c = w[i], w[i + 1], w[i + 2]
        if is_ldr64(a) and reg(a) == 1 and rn(a) == 0 and is_str64(b) and reg(b) == 0 and rn(b) == 1 and imm12(b) * 8 == 0x30 and is_ldr64(c) and reg(c) == 2 and rn(c) == 1:
            hits.append((k.code_base + i * 4, imm12(a) * 8))
    if not hits:
        notes.append("machine_load_context probe hits=0")
        return {}, notes
    if len({x[1] for x in hits}) != 1:
        notes.append(f"machine_load_context probe disagrees: {hits}")
        return {}, notes
    if len(hits) > 1:
        notes.append(f"machine_load_context probe matched {len(hits)} equivalent sites; using first")
    addr, cpu_datap = hits[0]
    out: dict[str, Any] = {
        "thread_machine_CpuDatap": {"value": cpu_datap, "evidence": hex(addr), "probe": "machine_load_context_cpudatap"},
    }
    insns = k.disasm(addr - 0x20, 0x220)
    # thread_id / cthread_self via msr
    for j, ins in enumerate(insns[:-1]):
        m = re.fullmatch(r"ldr (x\d+), \[x0, #0x([0-9a-f]+)\]", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        nxt = insns[j + 1]
        if nxt.mnemonic == "msr" and nxt.op_str.startswith("contextidr_el1"):
            out["thread_id"] = {"value": int(m.group(2), 16), "evidence": hex(ins.address), "probe": "machine_load_context_msr_contextidr"}
        if nxt.mnemonic == "msr" and nxt.op_str.startswith("tpidrro_el0"):
            out["thread_cthread_self"] = {"value": int(m.group(2), 16), "evidence": hex(ins.address), "probe": "machine_load_context_msr_tpidrro"}
    # kstackptr: add xD,x0,#imm; ldr xN,[xD]; ... autda xN,...
    for j, ins in enumerate(insns):
        m = re.fullmatch(r"add (x\d+), x0, #0x([0-9a-f]+)", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        rd = m.group(1)
        window = insns[j + 1:j + 6]
        if any(x.mnemonic == "ldr" and x.op_str.startswith("x") and f"[{rd}]" in x.op_str for x in window) and any(x.mnemonic == "autda" for x in window):
            out["thread_machine_kstackptr"] = {"value": int(m.group(2), 16), "evidence": hex(ins.address), "probe": "machine_load_context_kstackptr"}
            break
    # arm_kernel_saved_state_sp: ldr xN,[x1,#imm]; mov sp,xN
    for j, ins in enumerate(insns[:-1]):
        m = re.fullmatch(r"ldr (x\d+), \[x1, #0x([0-9a-f]+)\]", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        nxt = insns[j + 1]
        if nxt.mnemonic == "mov" and nxt.op_str == f"sp, {m.group(1)}":
            out["arm_kernel_saved_state_sp"] = {"value": int(m.group(2), 16), "evidence": hex(ins.address), "probe": "machine_load_context_saved_sp"}
            break
    # rop_pid / jop_pid: ldr xN,[x0,#imm] followed by ldr xM,[x3,#0x200/0x208]
    for j, ins in enumerate(insns):
        m = re.fullmatch(r"ldr (x\d+), \[x0, #0x([0-9a-f]+)\]", f"{ins.mnemonic} {ins.op_str}")
        if not m:
            continue
        window = insns[j + 1:j + 4]
        for x in window:
            if x.mnemonic == "ldr" and x.op_str.startswith("x") and "[x3, #0x200]" in x.op_str:
                out["thread_machine_rop_pid"] = {"value": int(m.group(2), 16), "evidence": hex(ins.address), "probe": "machine_load_context_rop_pid"}
            if x.mnemonic == "ldr" and x.op_str.startswith("x") and "[x3, #0x208]" in x.op_str:
                out["thread_machine_jop_pid"] = {"value": int(m.group(2), 16), "evidence": hex(ins.address), "probe": "machine_load_context_jop_pid"}
    for name in ("thread_id", "thread_cthread_self", "thread_machine_kstackptr", "arm_kernel_saved_state_sp", "thread_machine_rop_pid", "thread_machine_jop_pid"):
        if name not in out:
            notes.append(f"{name} probe not found in machine_load_context window")
    return out, notes


def scan_task_exc_guard(k: Kernel) -> tuple[dict[str, Any], list[str]]:
    w = k.words
    n = len(w)
    notes = []
    hits = []
    for i in range(n - 12):
        if not (is_ldrh(w[i]) and rn(w[i]) == 0 and is_adrp(w[i + 1])):
            continue
        adr_reg = reg(w[i + 1])
        if not (is_ldr32(w[i + 2]) and rn(w[i + 2]) == adr_reg):
            continue
        for j in range(i + 3, min(i + 10, n)):
            if is_str32(w[j]) and rn(w[j]) == 0:
                sec = imm12(w[i]) * 2
                guard = imm12(w[j]) * 4
                hits.append((k.code_base + i * 4, sec, guard, k.code_base + j * 4))
                break
    if len(hits) != 1:
        notes.append(f"task_exc_guard probe hits={len(hits)} (expected 1)")
        if not hits:
            return {}, notes
    addr, sec, guard, saddr = hits[0]
    return {
        "task_security_config": {"value": sec, "evidence": hex(addr), "probe": "task_exc_guard_setter_ldrh"},
        "task_exc_guard": {"value": guard, "evidence": hex(saddr), "probe": "task_exc_guard_setter_str"},
    }, notes


def scan_ipc(k: Kernel) -> tuple[dict[str, Any], list[str]]:
    w = k.words
    n = len(w)
    notes = []
    hits = []
    for i in range(n - 5):
        if not (is_movz32(w[i]) and reg(w[i]) == 11 and ((w[i] >> 21) & 3) == 0):
            continue
        if not ((w[i + 1] & 0xFFE00000) == 0x9BA00000 and reg(w[i + 1]) == 11 and rn(w[i + 1]) == 10):
            continue
        if not (is_addi64(w[i + 2]) and reg(w[i + 2]) == 11 and rn(w[i + 2]) == 11):
            continue
        entry_size = (w[i] >> 5) & 0xFFFF
        if add_imm(w[i + 2]) != entry_size:
            continue
        hits.append((k.code_base + i * 4, entry_size))
    if len(hits) != 1:
        notes.append(f"ipc_entry_lookup probe hits={len(hits)} (expected 1)")
        if not hits:
            return {}, notes
    addr, entry_size = hits[0]
    insns = k.disasm(addr - 0x60, 0xC0)
    out: dict[str, Any] = {
        "sizeof_ipc_entry": {"value": entry_size, "evidence": hex(addr), "probe": "ipc_entry_lookup_stride"},
    }
    is_table = None
    for ins in insns:
        m = re.fullmatch(r"ldr (x\d+), \[x0, #0x([0-9a-f]+)\]!", f"{ins.mnemonic} {ins.op_str}")
        if m:
            is_table = int(m.group(2), 16)
            out["ipc_space_is_table"] = {"value": is_table, "evidence": hex(ins.address), "probe": "ipc_entry_lookup_smr_ptr"}
            break
    if is_table is None:
        notes.append("ipc_space.is_table probe not found near ipc_entry_lookup")
    # ie_bits is loaded at entry+8 right after the stride computation; ie_object is +0
    ie_bits = None
    seen_stride = False
    for ins in insns:
        if "lsl #3" in ins.op_str and ins.mnemonic == "add":
            seen_stride = True
            continue
        if seen_stride:
            m = re.fullmatch(r"ldr (w\d+), \[x0, #(0x[0-9a-f]+|\d+)\]", f"{ins.mnemonic} {ins.op_str}")
            if m:
                ie_bits = int(m.group(2), 0)
                out["ipc_entry_ie_bits"] = {"value": ie_bits, "evidence": hex(ins.address), "probe": "ipc_entry_lookup_ie_bits"}
                break
    if ie_bits == 8:
        out["ipc_entry_ie_object"] = {"value": 0, "evidence": hex(addr), "probe": "ipc_entry_layout:ie_bits@8_implies_object@0"}
    else:
        notes.append(f"ipc_entry ie_bits probe unexpected: {ie_bits}")
    return out, notes


def scan_vm_map_protect(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    notes = []
    out: dict[str, Any] = {}
    start = syms.get("vm_map_protect")
    if start is None:
        notes.append("symbol vm_map_protect missing; vm_map probes skipped")
        return out, notes
    insns = k.disasm(start, 0x1100)
    def ins_text(x):
        return f"{x.mnemonic} {x.op_str}"
    # page_shift: ldrb w8,[x0,#imm] ... lsl w8,w9,w8 / mvn
    for idx, ins in enumerate(insns[:0x60 // 4 + 8]):
        m = re.fullmatch(r"ldrb (w\d+), \[x0, #0x([0-9a-f]+)\]", ins_text(ins))
        if not m:
            continue
        win = insns[idx + 1:idx + 5]
        if any(x.mnemonic == "lsl" and m.group(1) in x.op_str for x in win) and any(x.mnemonic == "mvn" for x in win):
            out["vm_map_page_shift"] = {"value": int(m.group(2), 16), "evidence": hex(ins.address), "probe": "vm_map_protect_page_shift"}
            break
    if "vm_map_page_shift" not in out:
        notes.append("vm_map_page_shift probe not found")
    # lock: mov xD,x0 ; add x0,x0,#imm ; bl
    lock_cands = []
    for idx in range(len(insns) - 2):
        a, b, c = insns[idx:idx + 3]
        if a.mnemonic == "mov" and a.op_str.endswith(", x0") and b.mnemonic == "add" and b.op_str.startswith("x0, x0, #") and c.mnemonic == "bl":
            imm = parse_hexish(b.op_str.split("#", 1)[1])
            if imm is not None and 0 < imm < 0x200:
                lock_cands.append((imm, b.address))
    if len(set(x[0] for x in lock_cands)) == 1:
        imm, addr = lock_cands[0]
        out["vm_map_lock"] = {"value": imm, "evidence": hex(addr), "probe": "vm_map_protect_lock_call"}
    else:
        notes.append(f"vm_map_lock candidates={[(hex(a), hex(b)) for a, b in lock_cands]}")
    # pmap: ldr xN,[xM,#imm]! ; movk xM,#...,lsl #48 ; ... autda
    pmap_cands = []
    for idx in range(len(insns) - 3):
        a = insns[idx]
        m = re.fullmatch(r"ldr (x\d+), \[(x\d+), #(0x[0-9a-f]+|\d+)\]!", ins_text(a))
        if not m:
            continue
        reg_m = m.group(2)
        win = insns[idx + 1:idx + 10]
        has_movk = any(x.mnemonic == "movk" and x.op_str.startswith(f"{reg_m}, ") and "lsl #48" in x.op_str for x in win)
        has_aut = any(x.mnemonic in ("autda", "autia", "autib") for x in win)
        if has_movk and has_aut:
            pmap_cands.append((int(m.group(3), 0), a.address))
    if len(set(x[0] for x in pmap_cands)) == 1:
        imm, addr = pmap_cands[0]
        out["vm_map_pmap"] = {"value": imm, "evidence": hex(addr), "probe": "vm_map_protect_pmap_autda"}
    else:
        notes.append(f"vm_map_pmap candidates={[(hex(a), hex(b)) for a, b in pmap_cands]}")
    # entry start/end/wired: ldp xA,xB,[xE,#0x10] ... ldrh w,[xE,#imm]
    entry_cands = []
    for idx, ins in enumerate(insns):
        m = re.fullmatch(r"ldp (x\d+), (x\d+), \[(x\d+), #0x([0-9a-f]+)\]", ins_text(ins))
        if not m or int(m.group(4), 16) != 0x10:
            continue
        ereg = m.group(3)
        for x in insns[idx + 1:idx + 40]:
            m2 = re.fullmatch(rf"ldrh (w\d+), \[{ereg}, #0x([0-9a-f]+)\]", ins_text(x))
            if m2:
                entry_cands.append((ereg, int(m2.group(2), 16), ins.address))
                break
    if len(entry_cands) >= 1:
        # choose the first with wired offset != 0
        ereg, wired, addr = entry_cands[0]
        out["vm_map_entry_start"] = {"value": 0x10, "evidence": hex(addr), "probe": "vm_map_protect_entry_ldp"}
        out["vm_map_entry_end"] = {"value": 0x18, "evidence": hex(addr), "probe": "vm_map_protect_entry_ldp"}
        out["vm_map_entry_wired_count"] = {"value": wired, "evidence": hex(addr), "probe": "vm_map_protect_entry_ldrh"}
        # find flags: ldr wR,[ereg,#imm] ; ubfx w?,wR,#4,#3
        flags = None
        obj = None
        alias = None
        for idx, ins in enumerate(insns):
            m = re.fullmatch(rf"ldr (w\d+), \[{ereg}, #0x([0-9a-f]+)\]", ins_text(ins))
            if m:
                r = m.group(1)
                for x in insns[idx + 1:idx + 4]:
                    if x.mnemonic == "ubfx" and x.op_str.startswith(f"{x.op_str.split(',')[0]}") and f", {r}, #4, #3" in x.op_str:
                        flags = int(m.group(2), 16)
                        out["vm_map_entry_flags"] = {"value": flags, "evidence": hex(ins.address), "probe": "vm_map_protect_entry_flags_ubfx"}
                        break
            m = re.fullmatch(rf"ldr (x\d+), \[{ereg}, #0x([0-9a-f]+)\]", ins_text(ins))
            if m:
                r = m.group(1)
                for x in insns[idx + 1:idx + 4]:
                    if x.mnemonic == "and" and f", {r}, #3" in x.op_str:
                        obj = int(m.group(2), 16)
                        out["vm_map_entry_object_or_delta"] = {"value": obj, "evidence": hex(ins.address), "probe": "vm_map_protect_entry_obj_tag"}
                        break
        if flags is None:
            notes.append("vm_map_entry_flags probe not found")
        if obj is None:
            notes.append("vm_map_entry_object_or_delta probe not found")
        if flags is not None and obj is not None:
            alias_cands = []
            for ins in insns:
                m = re.fullmatch(rf"ldr (x\d+), \[{ereg}, #0x([0-9a-f]+)\]", ins_text(ins))
                if not m:
                    continue
                off = int(m.group(2), 16)
                if obj < off < flags:
                    alias_cands.append((off, ins.address))
            if len(set(x[0] for x in alias_cands)) == 1:
                off, addr = alias_cands[0]
                out["vm_map_entry_alias"] = {"value": off, "evidence": hex(addr), "probe": "vm_map_protect_entry_alias_load"}
            else:
                notes.append(f"vm_map_entry_alias candidates={[(hex(a), hex(b)) for a, b in alias_cands]}")
    else:
        notes.append("vm_map_entry start/end/wired probe not found")
    return out, notes


def scan_vm_object(k: Kernel, syms: dict[str, int]) -> tuple[dict[str, Any], list[str]]:
    notes = []
    out: dict[str, Any] = {}
    dealloc = syms.get("vm_object_deallocate")
    if dealloc is not None:
        insns = k.disasm(dealloc, 0x200)
        for idx in range(len(insns) - 1):
            a = insns[idx]
            m = re.fullmatch(r"add (x\d+), (x\d+), #(0x[0-9a-f]+|\d+)", f"{a.mnemonic} {a.op_str}")
            if not m:
                continue
            hit = None
            for b in insns[idx + 1:idx + 4]:
                if b.mnemonic.startswith("ldadd") and f"[{m.group(1)}]" in b.op_str:
                    hit = b
                    break
            if hit is not None:
                out["vm_object_ref_count"] = {"value": int(m.group(3), 0), "evidence": hex(a.address), "probe": "vm_object_deallocate_ldadd_refcount"}
                break
        if "vm_object_ref_count" not in out:
            notes.append("vm_object_ref_count probe not found")
    else:
        notes.append("symbol vm_object_deallocate missing; ref_count skipped")
    comp = syms.get("vm_object_compressor_pager_create")
    if comp is not None:
        insns = k.disasm(comp, 0x120)
        for idx in range(len(insns) - 2):
            a, b, c = insns[idx:idx + 3]
            m = re.fullmatch(r"ldr (x\d+), \[(x\d+), #0x([0-9a-f]+)\]", f"{a.mnemonic} {a.op_str}")
            if not m:
                continue
            if b.mnemonic == "lsr" and b.op_str.startswith(f"{m.group(1)}, {m.group(1)}, #0x2e") and c.mnemonic == "cbnz":
                out["vm_object_vo_un1_vou_size"] = {"value": int(m.group(3), 16), "evidence": hex(a.address), "probe": "vm_object_compressor_pager_create_size"}
                break
        if "vm_object_vo_un1_vou_size" not in out:
            notes.append("vm_object_vo_un1_vou_size probe not found")
    else:
        notes.append("symbol vm_object_compressor_pager_create missing; vo_size skipped")
    return out, notes


def extract(blob: bytes, symbols: dict[str, int] | None = None, kext_meta: list[dict] | None = None) -> dict[str, Any]:
    k = Kernel(blob)
    symbols = symbols or {}
    notes: list[str] = []
    offsets: dict[str, dict[str, Any]] = {}

    def add_many(d: dict[str, Any]):
        for name, info in d.items():
            if isinstance(info, dict) and "value" in info:
                offsets[name] = info
            elif isinstance(info, int):
                offsets[name] = {"value": info, "probe": "probe"}

    # metadata
    sha = hashlib.sha256(blob).hexdigest()
    text = blob
    m = re.search(rb"Darwin Kernel Version ([0-9.]+): ([^;]+); root:xnu-([^/ ]+)", text)
    darwin_version = m.group(1).decode() if m else None
    xnu_version = m.group(3).decode() if m else None
    outer_text = next((s for s in k.outer if s.name == "__TEXT"), k.outer[0] if k.outer else None)
    k_text = k.kernel.segment("__TEXT")
    linkinfo = next((s for s in k.kernel.segments if s.name == "__LINKINFO"), None)
    image_size = (linkinfo.vmaddr - k_text.vmaddr) if linkinfo else None

    # symbols
    sym_out: dict[str, Any] = {}
    for name in ("pinsertchild", "imageboot_mount_image", "vm_map_protect", "vm_object_deallocate",
                 "vm_object_compressor_pager_create", "panic_get_thread_proc_task", "proc_pidpathinfo_internal",
                 "proc_ro_ref_task", "task_create_internal", "task_init", "mach_port_kobject_description_from_user",
                 "vnode_getname_printable", "vnode_rele_internal", "vnode_ref_ext", "cache_enter_locked"):
        if name in symbols:
            sym_out[name] = symbols[name]

    add_many(probe_pinsertchild(k, symbols)[0])
    add_many(probe_rootvnode(k, symbols)[0])
    for fn, args in (
        (scan_thread_options, (k,)),
        (scan_mach_exc_info, (k,)),
        (scan_thread_mutex, (k,)),
        (scan_machine_load_context, (k,)),
        (scan_task_exc_guard, (k,)),
        (scan_ipc, (k,)),
        (scan_vm_map_protect, (k, symbols)),
        (scan_vm_object, (k, symbols)),
        (probe_thread_ro, (k, symbols)),
        (probe_proc_fields, (k, symbols)),
        (probe_task_fields, (k, symbols)),
        (probe_ipc_port, (k, symbols)),
        (probe_vnode_fields, (k, symbols)),
        (probe_namecache, (k, symbols)),
        (probe_thread_task_threads, (k,)),
    ):
        try:
            d, nts = fn(*args)
            add_many(d)
            notes.extend(nts)
        except Exception as exc:  # fail-closed per probe, keep going
            notes.append(f"{fn.__name__} failed: {exc}")

    # kext inventory from fileset entries
    kexts = []
    meta_by_id = {x.get("id"): x for x in (kext_meta or []) if isinstance(x, dict)}
    # Kext fileset __LINKEDIT segments point at the shared kernel __LINKEDIT at
    # the end of the cache; hash only the kext-owned segments (exclude __LINKEDIT).
    outer_linkedit_off = None
    for s in k.outer:
        if s.name == "__LINKEDIT":
            outer_linkedit_off = s.fileoff
    for name, img in k.images.items():
        if name == "com.apple.kernel":
            continue
        segs = [s for s in img.segments if s.filesize > 0 and s.name != "__LINKEDIT"]
        if outer_linkedit_off is not None:
            segs = [s for s in segs if s.fileoff < outer_linkedit_off]
        if not segs:
            continue
        segs.sort(key=lambda s: s.vmaddr)
        h = hashlib.sha256()
        total = 0
        for s in segs:
            data = blob[s.fileoff:s.fileoff + s.filesize]
            h.update(s.name.encode() + b"\0")
            h.update(struct.pack("<Q", s.vmaddr))
            h.update(data)
            total += len(data)
        lo = min(s.fileoff for s in segs)
        md = meta_by_id.get(name, {})
        kexts.append({
            "bundle_id": name,
            "version": md.get("version"),
            "short_version": md.get("short_version_string"),
            "vmaddr": img.vmaddr,
            "fileoff": lo,
            "size": total,
            "sha256": h.hexdigest(),
            "hash_method": "sha256(concat(name\\0 + vmaddr + segment bytes); excludes __LINKEDIT)",
            "is_ane": bool(re.search(r"ANE", name)),
        })
    kexts.sort(key=lambda x: x["bundle_id"])

    return {
        "schema_version": 1,
        "kernel": {
            "sha256": sha,
            "size": len(blob),
            "uuid": uuid_of(blob, k.kernel.fileoff),
            "darwin_version": darwin_version,
            "xnu_version": xnu_version,
            "fileset_text_base": hex(outer_text.vmaddr) if outer_text else None,
            "kernel_text_base": hex(k_text.vmaddr),
            "image_size": hex(image_size) if image_size else None,
            "segments": [
                {"name": s.name, "vmaddr": hex(s.vmaddr), "vmsize": hex(s.vmsize), "fileoff": hex(s.fileoff), "filesize": hex(s.filesize)}
                for s in k.kernel.segments if s.filesize > 0
            ],
            "kext_count": len(kexts),
        },
        "anchor_symbols": {k2: hex(v) for k2, v in sym_out.items()},
        "offsets": offsets,
        "kexts": kexts,
        "notes": notes,
    }


if __name__ == "__main__":
    import argparse, json
    ap = argparse.ArgumentParser()
    ap.add_argument("kernelcache")
    ap.add_argument("--symbols-json")
    ap.add_argument("--kexts-json")
    ap.add_argument("--out")
    args = ap.parse_args()
    blob = open(args.kernelcache, "rb").read()
    symbols = {}
    if args.symbols_json:
        raw = json.load(open(args.symbols_json))
        symbols = {name: int(addr) for addr, name in raw.items() if isinstance(addr, str) and addr.isdigit()}
        # keep first address for duplicate names
        dedup = {}
        for name, addr in symbols.items():
            dedup.setdefault(name, addr)
        symbols = dedup
    kmeta = json.load(open(args.kexts_json)) if args.kexts_json else []
    res = extract(blob, symbols, kmeta)
    out = json.dumps(res, indent=2)
    if args.out:
        open(args.out, "w").write(out + "\n")
    else:
        print(out)
