#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Reproducible OFFLINE build of the A7R3A menu-migration add-on (task T3).

Zero camera contact: this script only reads local sources / local donor firmware
libraries and writes a local .so. It never touches /dev/mem, USB, or the camera.

Two safety properties are enforced *before* the link step:

  1. WHITELIST_ONLY -- the compile set is an explicit hard-coded list (no glob).
     It is asserted to contain no modules/af_*.c and nothing under legacy/,
     because those files open /dev/mem for writing (0x101002 / 0x101000) and
     must never be silently pulled into this artifact (T2 leftover U2).

  2. PREPROCESSED_READONLY -- every whitelisted source is run through the real
     C preprocessor with -DA7R3_FB_READONLY=1 (freestanding R3A branch) and the
     *preprocessed* text is scanned for PROT_WRITE | O_RDWR | 0x101002.
     A plain text grep is not enough: core/a7r3_fb.c keeps its writable branch in
     an #else that only the preprocessor removes. Any hit is a hard failure.

Usage:
    python tools/build_addon_r3a.py                # build default output
    python tools/build_addon_r3a.py --out X.so     # build elsewhere (repro check)
    python tools/build_addon_r3a.py --skip-backup
    python tools/build_addon_r3a.py --check-only   # safety assertions, no build
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

# ---------------------------------------------------------------- layout -----
TOOLS_DIR = Path(__file__).resolve().parent          # .../opensource/a7r3a-addon-port/tools
RESEARCH = TOOLS_DIR.parents[2]                      # .../a7r3a-research
AGENT_ROOT = TOOLS_DIR.parents[3]                    # .../Agent

SRC = RESEARCH / "addon-src-r3a" / "src"
ZIG = RESEARCH / "tools" / "zig-windows-x86_64-0.13.0" / "zig.exe"
FW_LIB = (
    RESEARCH
    / "donors" / "unpacked" / "ILCE-9M2" / "firmware.tar_unpacked"
    / "0700_part_image" / "dev" / "nflasha7_unpacked" / "lib"
)
OUT_DEFAULT = RESEARCH / "addon-port" / "addon_r3a.so"
BACKUP_SUFFIX = ".bak-20261207"

# ------------------------------------------------------------- whitelist -----
# Hard-coded on purpose. Do NOT turn this into a glob.
WHITELIST = [
    "core/a7r3_sys.c",
    "core/a7r3_fb.c",
    "core/a7r3_draw.c",
    "core/a7r3_input.c",
    "modules/a7r3_dual_hud.c",
    "modules/a7r3_menu_touch.c",
    "modules/a7r3_native_tab7.c",
    "modules/a7r3_pb_focus.c",
    "modules/a7r3_shutter_sfx.c",
    "entries/demo_native_tab7.c",
]

# R3A donor libs (ILCE-9M2 / ILCE-7RM3A |/lib). Sizes cross-checked by lead
# against the on-camera /lib; the A7R3 (ILCE-7RM3) and A7R4 copies are DIFFERENT
# sizes and must not be used.
FW_LIBS = {
    "libc-2.11.2.so": 984292,
    "libdl-2.11.2.so": 13976,
    "libpthread-2.11.2.so": 67996,
}
FW_SONAMES = {
    "libc-2.11.2.so": "libc.so.6",
    "libdl-2.11.2.so": "libdl.so.2",
    "libpthread-2.11.2.so": "libpthread.so.0",
}

# Preprocessed-output tokens that mean "this translation unit can write fb/mem".
FORBIDDEN_TOKENS = re.compile(r"PROT_WRITE|O_RDWR|0x101002")
# Deploy ceiling for the artifact.
MAX_BYTES = 4 * 1024 * 1024

# ARM codegen profiles in preference order. Spec says -march=armv7-a
# -mfloat-abi=soft; zig 0.13.0's cc driver maps -march=armv7-a to CPU "armv7"
# and rejects it ("error: unknown CPU: 'armv7'"), so the documented fallback
# -mcpu=cortex_a5 -mthumb (same profile T2 self-checked with) is used and the
# reason is recorded in the build log/report.
ARM_PROFILES = [
    ("-march=armv7-a -mfloat-abi=soft", ["-march=armv7-a", "-mfloat-abi=soft"]),
    ("-mcpu=cortex_a5 -mthumb", ["-mcpu=cortex_a5", "-mthumb"]),
]


class BuildError(RuntimeError):
    pass


def banner(msg: str) -> None:
    print(f"\n=== {msg} ===", flush=True)


def info(msg: str) -> None:
    print(f"    {msg}", flush=True)


# ------------------------------------------------------------ assertions -----
def assert_whitelist() -> list[Path]:
    """WHITELIST must be explicit, complete, af_-free and legacy-free."""
    banner("SAFETY 1/4: source whitelist")
    seen: set[str] = set()
    paths: list[Path] = []
    for rel in WHITELIST:
        p = Path(rel)
        name = p.name
        parts = p.parts
        if name.startswith("af_"):
            raise BuildError(f"whitelist contains an AF module (writable /dev/mem): {rel}")
        if any(part == "legacy" for part in parts):
            raise BuildError(f"whitelist contains a legacy/ source: {rel}")
        if not rel.endswith(".c"):
            raise BuildError(f"whitelist entry is not a .c file: {rel}")
        if rel in seen:
            raise BuildError(f"duplicate whitelist entry: {rel}")
        seen.add(rel)
        full = SRC / rel
        if not full.is_file():
            raise BuildError(f"whitelisted source missing: {full}")
        paths.append(full)
        info(f"OK  {rel:<32} {full.stat().st_size:>7} B")

    # Nothing AF-ish may have slipped in under another directory name.
    bad = [rel for rel in WHITELIST if re.search(r"(^|[/\\])af_", rel)]
    if bad:
        raise BuildError(f"af_* sources in whitelist: {bad}")
    info(f"whitelist clean: {len(paths)} sources, 0 af_*, 0 legacy/")
    return paths


def assert_toolchain() -> None:
    banner("SAFETY 2/4: toolchain + R3A donor libraries")
    if not ZIG.is_file():
        raise BuildError(f"zig not found: {ZIG}")
    ver = subprocess.run([str(ZIG), "version"], capture_output=True, text=True)
    info(f"zig {ver.stdout.strip()}  ({ZIG})")
    if ver.returncode != 0:
        raise BuildError(f"zig version failed: {ver.stderr}")

    for lib, expect in FW_LIBS.items():
        p = FW_LIB / lib
        if not p.is_file():
            raise BuildError(f"donor lib missing: {p}")
        got = p.stat().st_size
        if got != expect:
            raise BuildError(
                f"donor lib size mismatch {lib}: {got} B != expected {expect} B "
                f"(wrong donor? A7R3/ILCE-7RM3 and A7R4 copies differ)"
            )
        info(f"OK  {lib:<24} {got:>7} B  (expects SONAME {FW_SONAMES[lib]})")


def select_arm_profile() -> tuple[str, list[str], str]:
    """Pick the first ARM codegen profile the toolchain accepts; return reason.

    The probe must use a real source *file*: zig 0.13.0's cc driver only applies
    its -march->CPU mapping for file inputs, so a stdin probe false-accepts
    -march=armv7-a while the real compile fails.
    """
    banner("SAFETY 3/4: ARM codegen profile probe")
    notes: list[str] = []
    import tempfile

    with tempfile.TemporaryDirectory() as td:
        probe_c = Path(td) / "a7r3_probe.c"
        probe_c.write_text("int a7r3_probe;\n", encoding="ascii")
        probe_i = Path(td) / "a7r3_probe.i"
        for name, flags in ARM_PROFILES:
            probe = subprocess.run(
                [str(ZIG), "cc", "-target", "arm-linux-gnueabi", *flags,
                 "-ffreestanding", "-nostdlib", "-E", "-o", str(probe_i), str(probe_c)],
                capture_output=True, text=True,
            )
            if probe.returncode == 0:
                info(f"ACCEPTED {name}")
                return name, flags, "; ".join(notes)
            err_lines = [l for l in (probe.stderr or "").splitlines() if l.startswith("error:")]
            reason = err_lines[0] if err_lines else (probe.stderr or "").strip().splitlines()[0]
            notes.append(f"REJECTED {name}: {reason[:160]}")
            info(f"REJECTED {name}: {reason[:160]}")
    raise BuildError("no usable ARM codegen profile; zig rejected all of " + str([p[0] for p in ARM_PROFILES]))


def cpp_command(src_file: Path, arm_flags: list[str], out_i: Path) -> list[str]:
    return [
        str(ZIG), "cc",
        "-target", "arm-linux-gnueabi",
        *arm_flags,
        "-ffreestanding", "-nostdlib", "-fno-builtin",
        "-fPIC", "-O2",
        f"-I{SRC}", f"-I{SRC / 'core'}", f"-I{SRC / 'modules'}",
        "-DA7R3_FB_READONLY=1",
        "-E",
        "-o", str(out_i),
        str(src_file),
    ]


def preprocess(src_file: Path, arm_flags: list[str], out_i: Path) -> str:
    """Run the real preprocessor; return the preprocessed text."""
    res = subprocess.run(cpp_command(src_file, arm_flags, out_i), capture_output=True)
    if res.returncode != 0:
        err = res.stderr.decode("utf-8", "replace").strip()
        raise BuildError(f"preprocess failed for {src_file.name} (EXIT={res.returncode}):\n{err}")
    if not out_i.is_file():
        raise BuildError(f"preprocessor produced no output file for {src_file.name}")
    return out_i.read_text(encoding="utf-8", errors="replace")


def assert_readonly_preprocessed(arm_flags: list[str]) -> None:
    """Preprocess each whitelisted TU as the R3A build sees it; grep the result."""
    banner("SAFETY 4/4: preprocessed R3A branch has no writable fb / /dev/mem path")
    import tempfile

    failures: list[str] = []
    with tempfile.TemporaryDirectory() as td:
        for idx, rel in enumerate(WHITELIST):
            src_file = SRC / rel
            text = preprocess(src_file, arm_flags, Path(td) / f"tu{idx}.i")
            lines = text.splitlines()
            # Guard against a vacuous pass (empty/degenerate preprocessor output).
            if len(lines) < 50:
                raise BuildError(
                    f"preprocessor output for {rel} is only {len(lines)} lines -- "
                    "assertion would be vacuous, refusing to continue"
                )
            hits = [
                (lineno, line.strip())
                for lineno, line in enumerate(lines, 1)
                if FORBIDDEN_TOKENS.search(line)
            ]
            if hits:
                failures.append(rel)
                for lineno, line in hits[:10]:
                    info(f"FORBIDDEN {rel}:{lineno}: {line[:160]}")
            else:
                info(f"clean  {rel:<32} {len(lines):>6} preprocessed lines, 0 hits")

        if failures:
            raise BuildError(
                "writable-framebuffer tokens survived preprocessing in: "
                + ", ".join(failures)
                + " -- refusing to link (T2 leftover U2 guard)"
            )

        # Positive evidence that the readonly branch really is the one being built.
        fb = SRC / "core" / "a7r3_fb.c"
        text = preprocess(fb, arm_flags, Path(td) / "evidence.i")
        evidence = [
            (n, l.strip()) for n, l in enumerate(text.splitlines(), 1)
            if "a7r3_open(\"/dev/mem\"" in l or "a7r3_mmap2(" in l or "static const int prot" in l
        ]
        info("evidence from preprocessed core/a7r3_fb.c (R3A branch):")
        for n, l in evidence[:8]:
            info(f"  {n}: {l[:150]}")


# ---------------------------------------------------------------- build ------
def build_flags(arm_flags: list[str], out: Path, sources: list[Path],
                drop: set[str] | None = None) -> list[str]:
    drop = drop or set()
    link_z = ["-Wl,-z,now", "-Wl,-Bsymbolic", "-Wl,-z,nocombreloc"]
    link_z = [f for f in link_z if f not in drop]
    return [
        str(ZIG), "cc",
        "-target", "arm-linux-gnueabi",
        *arm_flags,
        "-shared", "-fPIC", "-O2",
        "-nostdlib", "-ffreestanding", "-fno-builtin",
        "-fno-exceptions",
        "-fno-unwind-tables", "-fno-asynchronous-unwind-tables",
        "-fvisibility=hidden",
        f"-I{SRC}", f"-I{SRC / 'core'}", f"-I{SRC / 'modules'}",
        "-Wall", "-Wextra", "-Werror", "-Wno-unused-parameter",
        *link_z,
        f"-L{FW_LIB}", "-Wl,--no-as-needed",
        "-l:libc-2.11.2.so", "-l:libdl-2.11.2.so", "-l:libpthread-2.11.2.so",
        "-o", str(out),
        *[str(s) for s in sources],
    ]


def quote_ps(cmd: list[str]) -> str:
    """PowerShell-pasteable one-liner (backtick-free, quoted)."""
    out = []
    for c in cmd:
        c = c.replace('"', '`"')
        out.append(f'"{c}"' if (" " in c or not c) else c)
    return " ".join(out)


# ------------------------------------------------- DT_RELCOUNT post-fix ------
DT_NEEDED, DT_DEBUG = 0x1, 0x15
DT_TEXTREL, DT_RELCOUNT, DT_RELACOUNT = 0x16, 0x6FFFFFFA, 0x6FFFFFF9


def elf32_sections(data: bytes) -> dict[str, dict]:
    """Tiny ELF32 LE section-header reader (no external deps)."""
    (e_shoff, _e_flags, _e_ehsize, _e_phentsize, _e_phnum,
     e_shentsize, e_shnum, e_shstrndx) = struct.unpack_from("<IIHHHHHH", data, 32)
    secs: list[dict] = []
    for i in range(e_shnum):
        o = e_shoff + i * e_shentsize
        name, typ, flags, addr, off, size, link, inf, align, ent = struct.unpack_from(
            "<IIIIIIIIII", data, o)
        secs.append(dict(name_off=name, typ=typ, off=off, size=size, link=link, ent=ent))
    shstr = secs[e_shstrndx]
    strtab = data[shstr["off"]:shstr["off"] + shstr["size"]]
    out = {}
    for s in secs:
        n = s["name_off"]
        e = strtab.find(b"\0", n)
        s["name"] = strtab[n:e].decode("latin-1")
        out[s["name"]] = s
    return out


def dynamic_entries(data: bytes) -> list[tuple[int, int, int]]:
    """Return [(file_offset, tag, val)] for .dynamic."""
    dyn = elf32_sections(data).get(".dynamic")
    if not dyn:
        return []
    return [
        (dyn["off"] + i * 8, *struct.unpack_from("<II", data, dyn["off"] + i * 8))
        for i in range(dyn["size"] // 8)
    ]


def relcount_fix(path: Path) -> list[tuple[int, int, int]]:
    """Rewrite DT_RELCOUNT -> DT_DEBUG, exactly like the on-device-proven vendor
    pipeline (v1.32 tools/so_doctor.py `fix`, build.ps1 step [3/4]).

    Why here: lld emits DT_RELCOUNT because -z combreloc is the default, and the
    only way to suppress it is -Wl,-z,nocombreloc -- which zig 0.13.0's own ld
    rejects ("unsupported linker extension flag"). A DT_RELCOUNT-bearing DSO
    makes the camera's glibc 2.11.2 ld.so crash through its BIND_NOW path
    (docs/LESSONS_LEARNED.md §2.1), so the entry is retagged instead.

    A DSO never uses DT_DEBUG, so retagging is inert for the loader; the file
    size and every other byte stay identical.
    """
    data = bytearray(path.read_bytes())
    hits = [(off, tag, val) for off, tag, val in dynamic_entries(bytes(data))
            if tag in (DT_RELCOUNT, DT_RELACOUNT)]
    if not hits:
        return []
    for off, tag, val in hits:
        if tag == DT_RELACOUNT:
            raise BuildError(
                "DT_RELACOUNT present -- vendor precedent only covers DT_RELCOUNT; "
                "needs a lead decision"
            )
        struct.pack_into("<II", data, off, DT_DEBUG, val)
    path.write_bytes(bytes(data))
    return hits


def backup_existing(out: Path) -> Path | None:
    if not out.is_file():
        return None
    bak = out.with_name(out.name + BACKUP_SUFFIX)
    if bak.exists():
        info(f"backup already present, kept: {bak.name} ({bak.stat().st_size} B)")
        return bak
    shutil.copy2(out, bak)
    info(f"backed up {out.name} -> {bak.name} ({bak.stat().st_size} B)")
    return bak


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, default=OUT_DEFAULT)
    ap.add_argument("--skip-backup", action="store_true")
    ap.add_argument("--check-only", action="store_true", help="run the safety assertions only")
    ap.add_argument("--no-relcount-fix", action="store_true",
                    help="do not retag DT_RELCOUNT->DT_DEBUG after the link")
    args = ap.parse_args()

    out: Path = args.out if args.out.is_absolute() else (Path.cwd() / args.out)
    print(f"[*] SRC    = {SRC}")
    print(f"[*] FW_LIB = {FW_LIB}")
    print(f"[*] OUT    = {out}")

    sources = assert_whitelist()
    assert_toolchain()

    profile_name, arm_flags, profile_note = select_arm_profile()
    assert_readonly_preprocessed(arm_flags)

    if args.check_only:
        print("\n[+] Safety assertions passed (check-only).")
        return 0

    out.parent.mkdir(parents=True, exist_ok=True)
    if not args.skip_backup:
        backup_existing(out)

    # Link. The spec flag list contains -Wl,-z,nocombreloc, which zig 0.13.0's
    # bundled ld rejects at argument-parse time. If (and only if) that exact
    # error shows up, drop just that flag, relink, and remove the resulting
    # DT_RELCOUNT with the vendor-proven retag below. Nothing else is relaxed.
    dropped: set[str] = set()
    link_notes: list[str] = []
    for attempt in (1, 2):
        cmd = build_flags(arm_flags, out, sources, drop=dropped)
        print(f"\n[*] Full command line, attempt {attempt} (PowerShell form):")
        print(quote_ps(cmd))
        print("\n[*] Compiling ...", flush=True)
        t0 = time.perf_counter()
        res = subprocess.run(cmd, capture_output=True, text=True)
        elapsed = time.perf_counter() - t0
        stdout, stderr = res.stdout, res.stderr
        joined = stdout + stderr
        if res.returncode == 0:
            break
        if (
            attempt == 1
            and "unsupported linker extension flag" in joined
            and "-Wl,-z,nocombreloc" not in dropped
        ):
            note = (
                "zig 0.13.0 ld: \"error: unsupported linker extension flag: -z nocombreloc\" "
                "-> -Wl,-z,nocombreloc dropped; DT_RELCOUNT neutralised post-link by "
                "retagging DT_RELCOUNT->DT_DEBUG (same fix as vendor v1.32 tools/so_doctor.py)"
            )
            link_notes.append(note)
            print(f"[!] {note}")
            dropped.add("-Wl,-z,nocombreloc")
            continue
        break

    print(f"[*] EXIT={res.returncode}  ELAPSED={elapsed:.2f}s  ARM_PROFILE={profile_name}")
    print("[*] ---- compiler stdout ----")
    print(stdout.rstrip() or "(empty)")
    print("[*] ---- compiler stderr ----")
    print(stderr.rstrip() or "(empty)")
    print("[*] ---- end ----")

    if res.returncode != 0:
        print(f"\n[!] BUILD FAILED (EXIT={res.returncode}); no artifact written.", file=sys.stderr)
        return res.returncode or 1

    warnings = [ln for ln in (stdout + stderr).splitlines() if "warning:" in ln or "note:" in ln]
    if warnings:
        print(f"[!] {len(warnings)} warning/note line(s) despite -Werror:", file=sys.stderr)
        for ln in warnings:
            print("    " + ln, file=sys.stderr)

    # Post-link: DT_RELCOUNT must not survive into the artifact.
    banner("POST-LINK: DT_RELCOUNT gate (7 = 0x6ffffffa)")
    data = out.read_bytes()
    before = [(o, t, v) for o, t, v in dynamic_entries(data) if t in (DT_RELCOUNT, DT_RELACOUNT)]
    if before:
        for o, t, v in before:
            info(f"found tag {t:#010x} value={v} at file offset {o:#08x}")
        if args.no_relcount_fix:
            print("[!] --no-relcount-fix given; leaving DT_RELCOUNT in place", file=sys.stderr)
        else:
            fixed = relcount_fix(out)
            for o, t, v in fixed:
                info(f"patched {o:#08x}: tag {t:#010x} -> {DT_DEBUG:#04x} (DT_DEBUG), value {v} kept")
            after = [t for o, t, v in dynamic_entries(out.read_bytes())
                     if t in (DT_RELCOUNT, DT_RELACOUNT)]
            if after:
                print(f"[!] DT_RELCOUNT still present after patch: {after}", file=sys.stderr)
                return 5
            info("post-check: no DT_RELCOUNT / DT_RELACOUNT left in .dynamic")
            if out.stat().st_size != len(data):
                print("[!] patch changed the file size -- unexpected", file=sys.stderr)
                return 5
    else:
        info("no DT_RELCOUNT emitted by this link (nothing to patch)")

    size = out.stat().st_size
    print(f"\n[+] ARTIFACT : {out}")
    print(f"[+] SIZE     : {size:,} bytes ({size / 1024:.1f} KiB)")
    print(f"[+] ELAPSED  : {elapsed:.2f}s")
    print(f"[+] ARMFLAGS : {profile_name}")
    if profile_note:
        print(f"[+] PROFILE NOTE: {profile_note}")
    for n in link_notes:
        print(f"[+] LINK NOTE: {n}")
    if size >= MAX_BYTES:
        print(f"[!] artifact exceeds deploy ceiling {MAX_BYTES:,} B", file=sys.stderr)
        return 4
    print("[+] Build OK. Run tools/verify_addon_r3a.py for the ELF gate.")
    return 0


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except BuildError as exc:
        print(f"\n[!] SAFETY/BUILD ABORT: {exc}", file=sys.stderr)
        raise SystemExit(2)
