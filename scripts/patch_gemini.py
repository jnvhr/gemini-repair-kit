#!/usr/bin/env python3
"""
Unified patch script for /Applications/Gemini.app on macOS (Apple Silicon / ARM64).

Fixes included:
1. Patch 1 (P1): Startup AB-BA deadlock between main thread and SpellCheckerWarmUpTask
   calling +[NSSpellChecker sharedSpellChecker] off the main thread.
2. Patch 2 (P2): Missing icons & profile avatar caused by
   CALayerFlippedContentsWorkaround.install() wiping SwiftUI.ImageLayer contents (< macOS 26.2).
3. Patch 3 (P3a-P3d): Top navigation bar pill clipping & alignment
   (font scale, icon size, height = 36pt, top padding = 6pt).
4. Patch 4 (P4): Account switch / add-account hang caused by a 3-way lock inversion
   in ClearcutServiceImpl.shouldSendCrashesAndUsageData.
5. Patch 5 (P5a-P5c): Disable connected-folder APFS backups, remove the 100,000-file
   backup limit & "continue without backup" prompt, disable XPC on-demand backup params,
   and hide the "Files in your connected folders are backed up" chat-footer banner.

Supports exact offsets for tested builds (1.147.5.1526, 1.147.6.1557, 1.150.3.1601,
1.153.4.1690, 1.156.8.1774, 1.159.4.1815) AND version-independent masked ARM64
signature matching for future updates.

On Gemini.app >= 1.153, deadlock fixes (P1, and P4 on < 1.159 where P4 was not yet
fixed upstream) and backup removal (P5a-P5c) are applied by default; pass --all to
include legacy UI patches (P2/P3a-P3d), --keep-backups to leave backups intact, or
--deadlocks-only for deadlock fixes only.
"""

import argparse
import plistlib
import shutil
import struct
import subprocess
import sys
import time
from pathlib import Path

APP_PATH = Path("/Applications/Gemini.app")
INFO_PLIST_PATH = APP_PATH / "Contents/Info.plist"
BIN_PATH = APP_PATH / "Contents/MacOS/Gemini"
ENTITLEMENTS_PATH = Path(__file__).parent / "gemini_entitlements.plist"

# Patch metadata: (id, category, name, default_replacement_hex)
PATCH_SPECS = [
    ("P1", "deadlock", "Patch 1 (SpellCheckerWarmUpTask Deadlock)", "07000014"),
    ("P2", "ui", "Patch 2 (CALayerFlippedContentsWorkaround Image Wiping)", "c0035fd6"),
    ("P3a", "ui", "Patch 3a (Toolbar Pill Font Scale Clamp <= 1.0)", "01106e1e0020611e20cc601ec0035fd6"),
    ("P3b", "ui", "Patch 3b (Toolbar Pill Icon Size Clamp <= 1.0)", "01106e1e1f2003d51f2003d51f2003d5"),
    ("P3c", "ui", "Patch 3c (Toolbar Pill Height = 36.0)", "4808e8d20001679ec0035fd6"),
    ("P3d", "ui", "Patch 3d (Toolbar Pill Top Padding = 6.0)", "0010631ec0035fd6"),
    ("P4", "deadlock", "Patch 4 (Account Switch 3-Way Deadlock in shouldSendCrashesAndUsageData)", "18000014"),
    ("P5a", "backup", "Patch 5a (Skip Connected-Folder APFS Backup & 100k File Limit)", "1c000014"),
    ("P5b", "backup", "Patch 5b (Disable XPC On-Demand Backup Params)", "14000014"),
    ("P5c", "backup", "Patch 5c (Hide Chat Footer Connected-Folder Backup Banner)", "80008052c0035fd6"),
]

# Known exact (offset, original_hex) tables keyed by CFBundleShortVersionString
OFFSETS_BY_VERSION = {
    "1.147.5.1526": {
        "P1": (0x034F68E0, "08b406d0"),
        "P2": (0x034CEBF4, "fd7bbfa9"),
        "P3a": (0x0568B88C, "e8e702b2a89999f288fee7f20101679e"),
        "P3b": (0x0568B8A8, "e8e702b2a89999f288fee7f20101679e"),
        "P3c": (0x0568B8C8, "e8e702b2a89999f288fee7f2"),
        "P3d": (0x0568B900, "e8e702b2a89999f2"),
        "P4": (0x027B652C, "1a73eb94"),
    },
    "1.147.6.1557": {
        "P1": (0x0354D5A0, "e8b406b0"),
        "P2": (0x035258B4, "fd7bbfa9"),
        "P3a": (0x056E2760, "e8e702b2a89999f288fee7f20101679e"),
        "P3b": (0x056E277C, "e8e702b2a89999f288fee7f20101679e"),
        "P3c": (0x056E279C, "e8e702b2a89999f288fee7f2"),
        "P3d": (0x056E27D4, "e8e702b2a89999f2"),
        "P4": (0x0280D7EC, "b971eb94"),
    },
    "1.150.3.1601": {
        "P1": (0x03961930, "880407b0"),
        "P2": (0x039320FC, "fd7bbfa9"),
        "P3a": (0x06224BAC, "e8e702b2a89999f288fee7f20101679e"),
        "P3b": (0x06224BC8, "e8e702b2a89999f288fee7f20101679e"),
        "P3c": (0x06224BE8, "e8e702b2a89999f288fee7f2"),
        "P3d": (0x06224C20, "e8e702b2a89999f2"),
        "P4": (0x02B8B058, "4576eb94"),
    },
    "1.153.4.1690": {
        "P1": (0x038AD9B4, "480f07d0"),
        "P2": (0x0387C5F0, "fd7bbfa9"),
        "P3a": (0x061990CC, "e8e702b2a89999f288fee7f20101679e"),
        "P3b": (0x061990E8, "e8e702b2a89999f288fee7f20101679e"),
        "P3c": (0x06199108, "e8e702b2a89999f288fee7f2"),
        "P3d": (0x06199140, "e8e702b2a89999f2"),
        "P4": (0x02292AE4, "fe6f0e95"),
        "P5a": (0x0220EA20, "880300b4"),
        "P5b": (0x04ECB668, "81020054"),
        "P5c": (0x01A55638, "fc6fbaa9fa6701a9"),
    },
    "1.156.8.1774": {
        "P1": (0x047D5368, "48c50790"),
        "P2": (0x047A0140, "fd7bbfa9"),
        "P3a": (0x07B001B4, "e8e702b2a89999f288fee7f20101679e"),
        "P3b": (0x07B001D0, "e8e702b2a89999f288fee7f20101679e"),
        "P3c": (0x07B001F0, "e8e702b2a89999f288fee7f2"),
        "P3d": (0x07B00228, "e8e702b2a89999f2"),
        "P4": (0x027E3064, "6ad18195"),
        "P5a": (0x02751BDC, "880300b4"),
        "P5b": (0x05C547DC, "81020054"),
        "P5c": (0x01162B08, "fc6fbaa9fa6701a9"),
    },
    "1.159.4.1815": {
        "P1": (0x04B7BE38, "08f407b0"),
        "P2": (0x04B3CE84, "fd7bbfa9"),
        "P3a": (0x0810FBE0, "e8e702b2a89999f288fee7f20101679e"),
        "P3b": (0x0810FBFC, "e8e702b2a89999f288fee7f20101679e"),
        "P3c": (0x0810FC1C, "e8e702b2a89999f288fee7f2"),
        "P3d": (0x0810FC54, "e8e702b2a89999f2"),
        # P4 fixed upstream in 1.159.4.1815 (getter no longer writes NSUserDefaults lazily)
        "P5a": (0x0297AFD8, "880300b4"),
        "P5b": (0x0609A6E4, "e1020054"),
        "P5c": (0x012A33F0, "fc6fbaa9fa6701a9"),
    },
}

# Post-patch-safe masked ARM64 signatures.
# Every anchor and check reads ONLY instructions untouched by patching, so each
# signature locates the exact site uniquely in BOTH unpatched and patched binaries.
# Format: (anchor_hex, anchor_rel_to_base, [(rel_off, expected_u32, mask_u32), ...])
SIGNATURES = {
    "P1": (
        "f60700f9fd430091",
        -8,
        [
            (4, 0xF9400100, 0xFFC003FF),   # ldr x0, [x8, #imm]
            (8, 0x94000000, 0xFC000000),   # bl
            (12, 0x94000000, 0xFC000000),  # bl
            (16, 0xAA1D03FD, 0xFFFFFFFF),  # mov x29, x29
            (20, 0x94000000, 0xFC000000),  # bl
            (24, 0x94000000, 0xFC000000),  # bl
            (28, 0xF94006C0, 0xFFFFFFFF),  # ldr x0, [x22, #8]
            (32, 0xA9417BFD, 0xFFFFFFFF),  # ldp x29, x30, [sp, #0x10]
        ],
    ),
    "P2": (
        "fd0300914003805241008052020080d2",
        4,
        [
            (20, 0x94000000, 0xFC000000),  # bl (macOS 26.2.0 version check)
        ],
    ),
    "P3": (
        "01106e1e0020611e810000548808e8d20001679ec0035fd6",
        84,
        [
            (16, 0x1E612000, 0xFFFFFFFF),
            (20, 0x1E60CC20, 0xFFFFFFFF),
            (24, 0xD65F03C0, 0xFFFFFFFF),
            (140, 0x1E641001, 0xFFFFFFFF),
            (144, 0x1E6E1002, 0xFFFFFFFF),
            (148, 0x1E622000, 0xFFFFFFFF),
            (152, 0x54000180, 0xFFFFFFFF),
        ],
    ),
    "P4": (
        "a80640f9e10315aa00013fd6f50300aaf60301aae00314aa",
        16,
        [
            (-4, 0x52800033, 0xFFFFFFFF),  # mov w19, #1
            (4, 0xAA0003F4, 0xFFFFFFFF),
            (8, 0xAA0103F5, 0xFFFFFFFF),
            (52, 0xAA0003E3, 0xFFFFFFFF),
            (56, 0xF9402AC8, 0xFFFFFFFF),
            (60, 0xB24102E2, 0xFFFFFFFF),
            (64, 0xAA1303E0, 0xFFFFFFFF),
            (96, 0xAA1303E0, 0xFFFFFFFF),  # mov x0, x19 (branch target +0x60)
            (100, 0xA9467BFD, 0xFFFFFFFF),
            (104, 0xA9454FF4, 0xFFFFFFFF),
        ],
    ),
    "P5c": (
        # ChatFooterView.backupBannerKind: mov w8, #1; bic w0, w8, w0 at +0xb4
        "280080520001200a",
        0xB4,
        [
            (0x18, 0x910143FD, 0xFFFFFFFF),   # add x29, sp, #0x50
            (0x1C, 0xAA0103F3, 0xFFFFFFFF),   # mov x19, x1
            (0x20, 0xAA0003F9, 0xFFFFFFFF),   # mov x25, x0
            (0x154, 0x52800080, 0xFFFFFFFF),  # mov w0, #4 (nil BackupBannerKind?)
        ],
    ),
}

# Relative offsets inside the P3 block + expected original bytes
P3_SUB_OFFSETS = {
    "P3a": (0, "e8e702b2a89999f288fee7f20101679e"),
    "P3b": (28, "e8e702b2a89999f288fee7f20101679e"),
    "P3c": (60, "e8e702b2a89999f288fee7f2"),
    "P3d": (116, "e8e702b2a89999f2"),
}


def parse_version(version: str) -> tuple[int, ...]:
    """Parse dotted numeric version string into a comparable tuple."""
    parts = []
    for p in version.split("."):
        try:
            parts.append(int(p))
        except ValueError:
            parts.append(0)
    return tuple(parts)


def get_app_version() -> str:
    """Return CFBundleShortVersionString for /Applications/Gemini.app."""
    if not INFO_PLIST_PATH.exists():
        return "unknown"
    with INFO_PLIST_PATH.open("rb") as f:
        info = plistlib.load(f)
    return info.get("CFBundleShortVersionString", "unknown")


def find_p5a_signature(data: bytes | bytearray) -> int | None:
    """Locate ConnectedFolderServiceImpl APFS backup cbz-x8 branch across builds."""
    anchor = bytes.fromhex("f40300aaf5031caabf8e04f8e00313aae20314aa23008052040080d2e50315aa")
    matches = []
    pos = 0
    while True:
        idx = data.find(anchor, pos)
        if idx == -1:
            break
        for back in range(28, 52, 4):
            cand = idx - back
            if cand >= 8:
                w_prev2 = struct.unpack_from("<I", data, cand - 8)[0]
                w_cur = struct.unpack_from("<I", data, cand)[0]
                if (w_prev2 & 0xFFFFFC1F) == 0xF9400808 and (
                    (w_cur & 0xFF00001F) == 0xB4000008 or (w_cur & 0xFC000000) == 0x14000000
                ):
                    matches.append(cand)
        pos = idx + 4
    return matches[0] if len(matches) == 1 else None


def find_p5b_signature(data: bytes | bytearray) -> int | None:
    """Locate DesktopToolContext.makeBackupParams b.ne-return_nil branch across builds."""
    anchor = bytes.fromhex("1f050071")       # cmp w8, #1
    mov_w1_1 = bytes.fromhex("21008052")     # mov w1, #1
    cmp_w0_1 = bytes.fromhex("1f040071")     # cmp w0, #1
    str_tag = bytes.fromhex("200480d20000faf2")  # "backup_warning_suppressed_for_all" len=0x21
    matches = []
    pos = 0
    total = len(data)
    while True:
        idx = data.find(anchor, pos)
        if idx == -1:
            break
        if idx >= 8 and idx + 0x280 <= total:
            w_prev = struct.unpack_from("<I", data, idx - 4)[0]
            w_next = struct.unpack_from("<I", data, idx + 4)[0]
            if (w_prev & 0xFFC003FF) == 0x39400288 and (
                (w_next & 0xFF00001F) == 0x54000001 or (w_next & 0xFC000000) == 0x14000000
            ):
                tail = data[idx + 8 : idx + 56]
                i1 = tail.find(mov_w1_1)
                i2 = tail.find(cmp_w0_1)
                if i1 != -1 and i2 != -1 and 0 < i2 - i1 <= 20 and str_tag in data[idx : idx + 0x280]:
                    matches.append(idx + 4)
        pos = idx + 4
    return matches[0] if len(matches) == 1 else None


def find_unique_signature(data: bytes | bytearray, sig_key: str) -> int | None:
    """Scan binary for a unique masked ARM64 signature match; return base offset or None."""
    if sig_key == "P5a":
        return find_p5a_signature(data)
    if sig_key == "P5b":
        return find_p5b_signature(data)
    anchor_hex, anchor_rel, checks = SIGNATURES[sig_key]
    anchor = bytes.fromhex(anchor_hex)
    matches = []
    pos = 0
    total = len(data)
    while True:
        idx = data.find(anchor, pos)
        if idx == -1:
            break
        base = idx - anchor_rel
        if base >= 32 and base + 0x200 <= total:
            if all((struct.unpack_from("<I", data, base + rel)[0] & mask) == exp for rel, exp, mask in checks):
                matches.append(base)
        pos = idx + 4
    return matches[0] if len(matches) == 1 else None


def cond_branch_to_uncond(insn: int) -> bytes:
    """Convert an ARM64 CBZ/B.cond (imm19) instruction into an unconditional B with the same target."""
    imm19 = (insn >> 5) & 0x7FFFF
    if imm19 & (1 << 18):
        imm19 -= 1 << 19
    return struct.pack("<I", 0x14000000 | (imm19 & 0x3FFFFFF))


def compute_replacement(pid: str, current: bytes, default_rep: bytes) -> bytes:
    """Return exact replacement bytes, dynamically preserving branch targets for P5a/P5b."""
    if pid == "P5a" and len(current) == 4:
        w = struct.unpack("<I", current)[0]
        if (w & 0xFF00001F) == 0xB4000008:  # cbz x8, target
            return cond_branch_to_uncond(w)
    if pid == "P5b" and len(current) == 4:
        w = struct.unpack("<I", current)[0]
        if (w & 0xFF00001F) == 0x54000001:  # b.ne target
            return cond_branch_to_uncond(w)
    return default_rep


def is_already_patched(pid: str, current: bytes, rep: bytes) -> bool:
    """Check whether current bytes already contain the applied patch."""
    if current == rep:
        return True
    if pid in ("P5a", "P5b") and len(current) == 4:
        w = struct.unpack("<I", current)[0]
        # Accept unconditional forward B (imm26 in reasonable 4..64 instruction range)
        if (w & 0xFC000000) == 0x14000000:
            imm26 = w & 0x3FFFFFF
            if 4 <= imm26 <= 64:
                return True
    return False


def is_valid_original(pid: str, current: bytes, exact_orig: bytes | None) -> bool:
    """Validate that unpatched bytes match either the exact known build or ARM64 opcode mask."""
    if exact_orig is not None and current == exact_orig:
        return True
    if pid == "P1" and len(current) == 4:
        w = struct.unpack("<I", current)[0]
        return (w & 0x9F00001F) == 0x90000008  # adrp x8, ...
    if pid == "P2" and len(current) == 4:
        return current == bytes.fromhex("fd7bbfa9")
    if pid in P3_SUB_OFFSETS:
        return current == bytes.fromhex(P3_SUB_OFFSETS[pid][1])
    if pid == "P4" and len(current) == 4:
        w = struct.unpack("<I", current)[0]
        return (w & 0xFC000000) == 0x94000000  # bl ...
    if pid == "P5a" and len(current) == 4:
        w = struct.unpack("<I", current)[0]
        return (w & 0xFF00001F) == 0xB4000008  # cbz x8, target
    if pid == "P5b" and len(current) == 4:
        w = struct.unpack("<I", current)[0]
        return (w & 0xFF00001F) == 0x54000001  # b.ne target
    if pid == "P5c" and len(current) == 8:
        w0, w1 = struct.unpack("<II", current)
        return (w0 & 0xFFC003FF) == 0xA98003FC and (w1 & 0xFFC003FF) == 0xA90003FA
    return False


def resolve_patches(
    data: bytes | bytearray,
    version: str,
    include_ui: bool,
    include_backup: bool,
    include_p4: bool = True,
) -> list[dict]:
    """Resolve offset, validation state, and replacement bytes for every selected patch."""
    known = OFFSETS_BY_VERSION.get(version, {})
    p3_base_cache: dict[str, int | None] = {}
    resolved = []

    for pid, category, name, default_rep_hex in PATCH_SPECS:
        if category == "ui" and not include_ui:
            continue
        if category == "backup" and not include_backup:
            continue
        if pid == "P4" and not include_p4:
            continue
        default_rep = bytes.fromhex(default_rep_hex)
        length = len(default_rep)
        exact_orig = None
        source = "exact"
        off = None

        if pid in known:
            exact_off, orig_hex = known[pid]
            exact_orig = bytes.fromhex(orig_hex)
            cur = bytes(data[exact_off : exact_off + length])
            if is_already_patched(pid, cur, default_rep) or cur == exact_orig:
                off = exact_off

        if off is None:
            source = "signature"
            if pid in P3_SUB_OFFSETS:
                if "P3" not in p3_base_cache:
                    p3_base_cache["P3"] = find_unique_signature(data, "P3")
                p3_base = p3_base_cache["P3"]
                off = p3_base + P3_SUB_OFFSETS[pid][0] if p3_base is not None else None
            else:
                off = find_unique_signature(data, pid)

        rep = default_rep
        if off is not None:
            cur = bytes(data[off : off + length])
            rep = compute_replacement(pid, cur, default_rep)

        resolved.append(
            {
                "id": pid,
                "category": category,
                "name": name,
                "offset": off,
                "exact_orig": exact_orig,
                "replacement": rep,
                "source": source,
            }
        )
    return resolved


def quit_gemini() -> None:
    """Quit Gemini if it is currently running and wait briefly for exit."""
    res = subprocess.run(["pgrep", "-x", "Gemini"], capture_output=True, text=True)
    if res.returncode == 0:
        print("[!] Gemini is currently running. Quitting it before patching...")
        subprocess.run(["killall", "Gemini"], capture_output=True)
        for _ in range(30):
            if subprocess.run(["pgrep", "-x", "Gemini"], capture_output=True).returncode != 0:
                break
            time.sleep(0.1)


def verify_codesign() -> bool:
    """Verify code signature of /Applications/Gemini.app."""
    verify_cmd = ["codesign", "--verify", "--verbose=2", str(APP_PATH)]
    verify_res = subprocess.run(verify_cmd, capture_output=True, text=True)
    if verify_res.returncode == 0:
        print("[✓] Codesign verified successfully: satisfies Designated Requirement.")
        return True
    print(f"[!] Codesign verification failed:\n{verify_res.stderr.strip()}")
    return False


def main() -> None:
    parser = argparse.ArgumentParser(description="Patch /Applications/Gemini.app on Apple Silicon macOS")
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--all", "--include-ui", dest="include_ui", action="store_true",
                      help="Apply all patches (deadlocks + backup removal + legacy UI fixes)")
    mode.add_argument("--deadlocks-only", dest="deadlocks_only", action="store_true",
                      help="Apply only deadlock fixes (P1 + P4), leaving UI and backups untouched")
    parser.add_argument("--keep-backups", action="store_true",
                        help="Skip P5a-P5c backup removal patches")
    action = parser.add_mutually_exclusive_group()
    action.add_argument("--check", action="store_true",
                        help="Verify installed app patch state and code signature without modifying files")
    action.add_argument("--dry-run", action="store_true",
                        help="Locate patch offsets and print plan without modifying files")
    args = parser.parse_args()

    if not BIN_PATH.exists():
        print(f"[-] Gemini executable not found at {BIN_PATH}")
        sys.exit(1)

    version = get_app_version()
    ver_tuple = parse_version(version)
    p4_fixed_upstream = ver_tuple >= (1, 159)
    if args.include_ui:
        include_ui = True
        include_backup = not args.keep_backups and ver_tuple >= (1, 153)
    elif args.deadlocks_only:
        include_ui = False
        include_backup = False
    else:
        include_ui = ver_tuple < (1, 153)
        include_backup = (not args.keep_backups) and ver_tuple >= (1, 153)

    deadlock_label = "deadlock (P1; P4 fixed upstream)" if p4_fixed_upstream else "deadlocks (P1, P4)"
    enabled_groups = [deadlock_label]
    if include_backup:
        enabled_groups.append("backup removal (P5a-P5c)")
    if include_ui:
        enabled_groups.append("UI fixes (P2, P3a-P3d)")
    print(f"[*] Detected Gemini.app version: {version} | mode: {' + '.join(enabled_groups)}")

    data = bytearray(BIN_PATH.read_bytes())
    patches = resolve_patches(
        data,
        version,
        include_ui=include_ui,
        include_backup=include_backup,
        include_p4=not p4_fixed_upstream,
    )

    if args.check or args.dry_run:
        all_applied = True
        for p in patches:
            off = p["offset"]
            rep = p["replacement"]
            if off is None:
                print(f"[!] {p['name']}: NOT FOUND in binary")
                all_applied = False
                continue
            cur = bytes(data[off : off + len(rep)])
            if is_already_patched(p["id"], cur, rep):
                print(f"[=] {p['name']}: ACTIVE at {hex(off)} ({p['source']})")
            elif is_valid_original(p["id"], cur, p["exact_orig"]):
                print(f"[-] {p['name']}: UNPATCHED at {hex(off)} ({p['source']}, current={cur.hex()} -> {rep.hex()})")
                all_applied = False
            else:
                print(f"[?] {p['name']}: UNEXPECTED BYTES at {hex(off)} ({cur.hex()})")
                all_applied = False
        sig_ok = verify_codesign()
        if args.check:
            sys.exit(0 if (all_applied and sig_ok) else 1)
        sys.exit(0)

    quit_gemini()

    backup_file = Path(__file__).parent / f"Gemini.{version}.backup"
    if not backup_file.exists():
        print(f"[*] Creating backup at {backup_file} ...")
        shutil.copy2(BIN_PATH, backup_file)

    applied_count = 0
    already_applied_count = 0
    failed_count = 0

    for p in patches:
        name = p["name"]
        off = p["offset"]
        rep = p["replacement"]
        if off is None:
            print(f"[!] {name}: could not locate a unique safe signature match. Skipping.")
            failed_count += 1
            continue

        cur = bytes(data[off : off + len(rep)])
        if is_already_patched(p["id"], cur, rep):
            print(f"[=] {name}: already applied at {hex(off)} ({p['source']})")
            already_applied_count += 1
        elif is_valid_original(p["id"], cur, p["exact_orig"]):
            data[off : off + len(rep)] = rep
            print(f"[+] {name}: applied at {hex(off)} ({p['source']}, {cur.hex()} -> {rep.hex()})")
            applied_count += 1
        else:
            print(f"[!] {name}: unexpected bytes at {hex(off)} ({cur.hex()}). Skipping.")
            failed_count += 1

    print(
        f"\n[*] Summary: applied={applied_count}, already_active={already_applied_count}, skipped={failed_count}"
    )
    if applied_count > 0:
        BIN_PATH.write_bytes(data)
        print("[*] Saved patched binary.")

    print("[*] Re-signing Gemini.app ad-hoc...")
    sign_cmd = [
        "codesign",
        "--force",
        "--sign",
        "-",
        "-i",
        "com.google.GeminiMacOS",
        "--entitlements",
        str(ENTITLEMENTS_PATH),
        str(APP_PATH),
    ]
    sign_res = subprocess.run(sign_cmd, capture_output=True, text=True)
    if sign_res.returncode != 0:
        print(f"[-] Codesign failed:\n{sign_res.stderr}")
        sys.exit(1)

    if not verify_codesign() or failed_count > 0:
        sys.exit(1)


if __name__ == "__main__":
    main()
