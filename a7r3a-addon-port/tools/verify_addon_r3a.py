#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""ELF32 gate for the R3A menu-migration add-on (task T3, section 2).

Offline only: reads local files, never touches the camera. Parses ELF32 itself
(installer-analysis/elf32.py, written for T1) plus .dynamic / .gnu.version_r,
and checks the seven deployment gates:

  1. ELF32 / LE / ET_DYN / EM_ARM(40) / ARM EABI version 5
  2. DT_NEEDED contains libc.so.6 and libpthread.so.0 (libdl.so.2 optional)
  3. no DT_RELCOUNT (0x6ffffffa) -- glibc 2.11.2 ld.so BIND_NOW crash
  4. every UND symbol belongs to the export set of the R3A donor libs
  5. size < 4 MiB (deploy ceiling) + magnitude cross-check vs T2 self-check
  6. no DT_TEXTREL
  7. .text / .data / .bss sizes reported

Usage:
    python tools/verify_addon_r3a.py                       # verify shipped .so
    python tools/verify_addon_r3a.py --so X.so
    python tools/verify_addon_r3a.py --repro               # also rebuild twice and
                                                           # compare bytes (section 3)
"""

from __future__ import annotations

import argparse
import hashlib
import os
import struct
import subprocess
import sys
import tempfile
from pathlib import Path

TOOLS_DIR = Path(__file__).resolve().parent
RESEARCH = TOOLS_DIR.parents[2]
AGENT_ROOT = TOOLS_DIR.parents[3]

SO_DEFAULT = RESEARCH / "addon-port" / "addon_r3a.so"
FW_LIB = (
    RESEARCH
    / "donors" / "unpacked" / "ILCE-9M2" / "firmware.tar_unpacked"
    / "0700_part_image" / "dev" / "nflasha7_unpacked" / "lib"
)
FW_LIBS = ["libc-2.11.2.so", "libdl-2.11.2.so", "libpthread-2.11.2.so"]
FW_SONAMES = {
    "libc-2.11.2.so": "libc.so.6",
    "libdl-2.11.2.so": "libdl.so.2",
    "libpthread-2.11.2.so": "libpthread.so.0",
}
BUILD_SCRIPT = TOOLS_DIR / "build_addon_r3a.py"

MAX_BYTES = 4 * 1024 * 1024
T2_REFERENCE_BYTES = 1077004          # T2 self-check artifact (no -fno-unwind-tables)
T2_TOLERANCE = 0.10

DT = {
    0: "NULL", 1: "NEEDED", 2: "PLTRELSZ", 3: "PLTGOT", 4: "HASH", 5: "STRTAB",
    6: "SYMTAB", 7: "RELA", 8: "RELASZ", 9: "RELAENT", 10: "STRSZ", 11: "SYMENT",
    12: "INIT", 13: "FINI", 14: "SONAME", 15: "RPATH", 16: "SYMBOLIC", 17: "REL",
    18: "RELSZ", 19: "RELENT", 20: "PLTREL", 21: "DEBUG", 22: "TEXTREL",
    23: "JMPREL", 24: "BIND_NOW", 25: "INIT_ARRAY", 26: "FINI_ARRAY",
    0x6FFFFEF5: "GNU_HASH", 0x6FFFFFF9: "RELACOUNT", 0x6FFFFFFA: "RELCOUNT",
    0x6FFFFFFB: "FLAGS_1", 0x6FFFFFFE: "VERNEED", 0x6FFFFFFF: "VERNEEDNUM",
}
DT_RELCOUNT, DT_RELACOUNT = 0x6FFFFFFA, 0x6FFFFFF9
DT_TEXTREL, DT_NEEDED, DT_SONAME = 0x16, 0x1, 0xE
ET_DYN, EM_ARM = 3, 40
EF_ARM_EABIMASK, EF_ARM_EABI_VER5 = 0xFF000000, 0x05000000

sys.path.insert(0, str(AGENT_ROOT / "installer-analysis"))
from elf32 import ELF  # noqa: E402


class Result:
    def __init__(self) -> None:
        self.rows: list[tuple[str, str, str]] = []

    def add(self, gate: str, ok: bool | None, detail: str) -> bool | None:
        state = "SKIP" if ok is None else ("PASS" if ok else "FAIL")
        self.rows.append((gate, state, detail))
        print(f"[{state}] {gate}: {detail}")
        return ok

    def failed(self) -> list[str]:
        return [f"{g} ({d})" for g, s, d in self.rows if s == "FAIL"]


# ------------------------------------------------------------------ ELF ------
def dyn_table(elf: ELF) -> list[tuple[int, int]]:
    sec = elf.sec(".dynamic")
    if not sec:
        return []
    return [struct.unpack_from("<II", elf.data, sec["off"] + i * 8)
            for i in range(sec["size"] // 8)]


def dynstr(elf: ELF) -> bytes:
    sec = elf.sec(".dynstr")
    if not sec:
        return b""
    return elf.data[sec["off"]:sec["off"] + sec["size"]]


def cstr(buf: bytes, off: int) -> str:
    end = buf.find(b"\0", off)
    return buf[off:end if end >= 0 else len(buf)].decode("latin-1")


def verneed(elf: ELF) -> list[tuple[str, str]]:
    """[(needed_file, version_name)] from .gnu.version_r."""
    sec = elf.sec(".gnu.version_r")
    if not sec:
        return []
    st = dynstr(elf)
    out = []
    off = sec["off"]
    while True:
        _ver, cnt, file_off, aux_off, nxt = struct.unpack_from("<HHIII", elf.data, off)
        fname = cstr(st, file_off)
        aoff = off + aux_off
        for _ in range(cnt):
            _hash, _flags, _other, name_off, anext = struct.unpack_from("<IHHII", elf.data, aoff)
            out.append((fname, cstr(st, name_off)))
            if not anext:
                break
            aoff += anext
        if not nxt:
            break
        off += nxt
    return out


def exports(path: Path) -> set[str]:
    elf = ELF(str(path))
    return {s["name"] for s in elf.dynsym_table() if s["name"] and s["shndx"] != 0}


def dynsym_full(elf: ELF) -> list[dict]:
    """[(name, value, size, bind, type, shndx)] from .dynsym (elf32.py omits bind)."""
    sec = elf.sec(".dynsym")
    if not sec:
        return []
    st = elf.data[elf.secs[sec["link"]]["off"]:]
    out = []
    for i in range(sec["size"] // 16):
        nmoff, val, size, info, _other, shndx = struct.unpack_from(
            "<IIIBBH", elf.data, sec["off"] + i * 16)
        end = st.find(b"\0", nmoff)
        out.append(dict(name=st[nmoff:end].decode("latin-1"), value=val, size=size,
                        bind=info >> 4, type=info & 0xF, shndx=shndx))
    return out


# ---------------------------------------------------------------- checks -----
def check_header(res: Result, elf: ELF) -> None:
    d = elf.data
    cls, data_enc = d[4], d[5]
    eabi = elf.e_flags & EF_ARM_EABIMASK
    ok = (
        cls == 1 and data_enc == 1 and elf.e_type == ET_DYN
        and elf.e_machine == EM_ARM and eabi == EF_ARM_EABI_VER5
    )
    res.add(
        "1 ELF32/LE/ET_DYN/EM_ARM/EABI5", ok,
        f"class={cls} data={data_enc} e_type={elf.e_type} e_machine={elf.e_machine} "
        f"e_flags={elf.e_flags:#010x} (EABI {eabi >> 24})",
    )


def check_needed(res: Result, elf: ELF) -> list[str]:
    st = dynstr(elf)
    needed = [cstr(st, v) for t, v in dyn_table(elf) if t == DT_NEEDED]
    have_c = "libc.so.6" in needed
    have_p = "libpthread.so.0" in needed
    have_d = "libdl.so.2" in needed
    res.add(
        "2 DT_NEEDED libc.so.6 + libpthread.so.0", have_c and have_p,
        f"{needed} (libdl.so.2 {'present' if have_d else 'absent, optional'})",
    )
    return needed


def check_relcount(res: Result, elf: ELF) -> None:
    tags = [t for t, _ in dyn_table(elf)]
    ok = DT_RELCOUNT not in tags
    note = ""
    if DT_RELACOUNT in tags:
        note = " (DT_RELACOUNT also present -- needs review)"
        ok = False
    dbg = [v for t, v in dyn_table(elf) if t == 0x15]
    res.add(
        "3 no DT_RELCOUNT(0x6ffffffa)", ok,
        ("absent" if ok else "PRESENT -> glibc 2.11.2 BIND_NOW crash")
        + (f"; DT_DEBUG retag value={dbg[0]}" if dbg else "") + note,
    )


def check_und(res: Result, elf: ELF, per_lib: dict[str, set[str]]) -> None:
    und = [s for s in dynsym_full(elf) if s["name"] and s["shndx"] == 0]
    bindname = {0: "LOCAL", 1: "GLOBAL", 2: "WEAK"}
    typname = {1: "OBJECT", 2: "FUNC", 10: "IFUNC", 11: "NOTYPE"}
    print(f"    {'symbol':<28}{'bind':<8}{'type':<7}verdict")
    bad = []
    for s in und:
        provider = next((lib for lib, syms in per_lib.items() if s["name"] in syms), None)
        verdict = f"OK <- {provider}" if provider else "NOT EXPORTED by R3A libs"
        if not provider:
            bad.append(s["name"])
        print(f"    {s['name']:<28}{bindname.get(s['bind'], s['bind']):<8}"
              f"{typname.get(s['type'], s['type']):<7}{verdict}")
    ok = not bad
    res.add("4 all UND in R3A lib exports", ok,
            f"{len(und)} UND symbol(s); unresolved: {bad if bad else 'none'}")


def check_size(res: Result, path: Path) -> None:
    size = path.stat().st_size
    under = size < MAX_BYTES
    res.add("5a size < 4 MiB deploy ceiling", under,
            f"{size:,} B ({size / 1048576:.2f} MiB)")
    lo = T2_REFERENCE_BYTES * (1 - T2_TOLERANCE)
    hi = T2_REFERENCE_BYTES * (1 + T2_TOLERANCE)
    within = lo <= size <= hi
    res.add(
        "5b size within +-10% of T2 self-check", within,
        f"{size:,} B vs T2 {T2_REFERENCE_BYTES:,} B "
        f"(band {int(lo):,}..{int(hi):,}); ratio {size / T2_REFERENCE_BYTES:.3f}"
        + ("" if within else " -> different flag set, see report"),
    )


def check_textrel(res: Result, elf: ELF) -> None:
    tags = [t for t, _ in dyn_table(elf)]
    res.add("6 no DT_TEXTREL", DT_TEXTREL not in tags,
            "absent" if DT_TEXTREL not in tags else "PRESENT")


def report_sections(res: Result, elf: ELF) -> None:
    parts = []
    for name in (".text", ".rodata", ".data", ".bss", ".ARM.exidx", ".rel.dyn", ".rel.plt"):
        sec = elf.sec(name)
        parts.append(f"{name}={(sec['size'] if sec else 0):,}")
    res.add("7 section sizes", True, "  ".join(parts))


def sanity(res: Result, elf: ELF) -> None:
    """Extra evidence: binding of imports, version requirements, symbol counts."""
    dyn = dyn_table(elf)
    print("\n[*] .dynamic tags:")
    st = dynstr(elf)
    for t, v in dyn:
        nm = DT.get(t, f"{t:#010x}")
        extra = f' "{cstr(st, v)}"' if t in (DT_NEEDED, DT_SONAME) else f" {v:#x}"
        print(f"    {nm:<12}{extra}")
    ds = elf.dynsym_table()
    exp = [s for s in ds if s["name"] and s["shndx"] != 0]
    print(f"\n[*] dynsym entries: {len(ds)}, exported: {len(exp)}, imported(UND): "
          f"{sum(1 for s in ds if s['name'] and s['shndx'] == 0)}")
    vr = verneed(elf)
    if vr:
        print("[*] .gnu.version_r requirements:")
        for f, v in vr:
            print(f"    {f}: {v}")
    else:
        print("[*] .gnu.version_r: none")


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--so", type=Path, default=SO_DEFAULT)
    ap.add_argument("--repro", action="store_true", help="rebuild twice and compare bytes")
    args = ap.parse_args()

    so: Path = args.so if args.so.is_absolute() else (Path.cwd() / args.so)
    if not so.is_file():
        print(f"[!] missing artifact: {so}", file=sys.stderr)
        return 2

    data = so.read_bytes()
    print(f"[*] artifact : {so}")
    print(f"[*] size     : {len(data):,} B")
    print(f"[*] sha256   : {hashlib.sha256(data).hexdigest()}")

    elf = ELF(str(so))
    res = Result()
    print("\n=== ELF gates ===")
    check_header(res, elf)
    check_needed(res, elf)
    check_relcount(res, elf)
    per_lib = {lib: exports(FW_LIB / lib) for lib in FW_LIBS}
    print("\n    donor export counts: " + ", ".join(f"{k}={len(v)}" for k, v in per_lib.items()))
    check_und(res, elf, per_lib)
    check_size(res, so)
    check_textrel(res, elf)
    report_sections(res, elf)
    sanity(res, elf)

    rc = 0
    if args.repro:
        rc |= repro_check(so, data)

    fails = res.failed()
    print("\n=== summary ===")
    for g, s, d in res.rows:
        print(f"  [{s}] {g}")
    if fails:
        print(f"\n[!] {len(fails)} gate(s) not satisfied: {fails}", file=sys.stderr)
        return 1
    print("\n[+] all seven gates satisfied")
    return rc


def repro_check(so: Path, shipped: bytes) -> int:
    """Section 3: rebuild the same sources twice and compare bytes."""
    print("\n=== reproducibility (section 3) ===")
    env = dict(os.environ)
    outs = []
    with tempfile.TemporaryDirectory() as td:
        for i in (1, 2):
            out = Path(td) / f"repro{i}.so"
            cmd = [sys.executable, str(BUILD_SCRIPT), "--out", str(out), "--skip-backup"]
            run = subprocess.run(cmd, capture_output=True, text=True, env=env)
            if run.returncode != 0 or not out.is_file():
                print(f"[!] rebuild {i} failed (EXIT={run.returncode})")
                print(run.stdout[-2000:])
                print(run.stderr[-2000:])
                return 1
            outs.append(out.read_bytes())
            print(f"    rebuild {i}: {len(outs[-1]):,} B  sha256={hashlib.sha256(outs[-1]).hexdigest()}")

    same_builds = outs[0] == outs[1]
    print(f"    build1 == build2 : {'IDENTICAL' if same_builds else 'DIFFERENT'}")
    same_shipped = outs[0] == shipped
    print(f"    build   == shipped: {'IDENTICAL' if same_shipped else 'DIFFERENT'}")
    if not same_builds:
        n = sum(1 for a, b in zip(outs[0], outs[1]) if a != b)
        print(f"    differing bytes between rebuilds: {n}")
        return 1
    if not same_shipped:
        n = sum(1 for a, b in zip(outs[0], shipped) if a != b)
        print(f"    differing bytes vs shipped: {n} (first at "
              f"{next(i for i, (a, b) in enumerate(zip(outs[0], shipped)) if a != b):#x})"
              if len(outs[0]) == len(shipped) else "    length differs")
        return 1
    print("[+] byte-for-byte reproducible")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
