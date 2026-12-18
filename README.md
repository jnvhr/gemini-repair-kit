<h1 align="center">Gemini.app Repair Kit (macOS)</h1>

<p align="center">
  <strong>Startup deadlock fix · account-switch hang fix · connected-folder backup &amp; 100k limit removal · legacy UI fixes</strong>
</p>

<p align="center">
  Community ARM64 binary patches for <code>/Applications/Gemini.app</code> (<code>com.google.GeminiMacOS</code>, tested on <code>1.147.5.1526</code> through <code>1.159.4.1815</code> on macOS 15.8.3, with version-independent ARM64 signature matching for future updates) that eliminate launch deadlocks, account-switching freezes, connected-folder backup / 100,000-file limit prompts &amp; banners, and legacy macOS 15 UI regressions.
</p>

<p align="center">
  <a href="#what-is-geminiapp-repair-kit">Introduction</a> ·
  <a href="#why-this-kit">Why This Kit</a> ·
  <a href="#included-patches">Included Patches</a> ·
  <a href="#quick-start">Quick Start</a> ·
  <a href="#patch-architecture">Architecture</a> ·
  <a href="#signing-and-keychain">Signing &amp; Keychain</a> ·
  <a href="#verification">Verification</a> ·
  <a href="#license">License</a>
</p>

<p align="center">
  <a href="https://github.com/jnvhr/gemini-repair-kit"><img alt="GitHub Repository" src="https://img.shields.io/badge/GitHub-Repository-181717?style=flat&logo=github" /></a>
  <img alt="Platform: macOS ARM64" src="https://img.shields.io/badge/platform-macOS_ARM64-111827?style=flat&logo=apple&logoColor=white" />
  <img alt="Tested macOS 15.8.3" src="https://img.shields.io/badge/macOS-15.8.3-0B84F3?style=flat" />
  <img alt="Gemini.app 1.147.5 – 1.159.4+" src="https://img.shields.io/badge/Gemini.app-1.147.5_%E2%80%93_1.159.4%2B-4285F4?style=flat" />
  <img alt="Patches: 10 ARM64" src="https://img.shields.io/badge/patches-10_ARM64-16A34A?style=flat" />
  <img alt="Python 3.11+" src="https://img.shields.io/badge/Python-3.11%2B-3776AB?style=flat&logo=python&logoColor=white" />
  <a href="LICENSE"><img alt="License: MIT" src="https://img.shields.io/badge/License-MIT-0B84F3?style=flat" /></a>
</p>

---

## What is Gemini.app Repair Kit?

Gemini.app Repair Kit is an **unofficial community patch kit for `/Applications/Gemini.app`** on Apple Silicon Macs running macOS `< 26.2` (verified on macOS 15.8.3 across `1.147.5.1526`, `1.147.6.1557`, `1.150.3.1601`, `1.153.4.1690`, `1.156.8.1774`, and `1.159.4.1815`). It uses exact offsets for tested builds plus **version-independent masked ARM64 signature matching** for future updates, then re-signs the app bundle ad-hoc with its original non-sandboxed entitlements.

**Gemini.app Repair Kit = surgical ARM64 patches + masked signature scanner + ad-hoc `codesign` + versioned backups.**

> **Disclaimer:** This is an unofficial community patch kit. It modifies your local `/Applications/Gemini.app` binary and re-signs it ad-hoc. No proprietary Google binaries are included in this repository.

- 🔒 **Startup Deadlock Fix (`P1`)**: skips `SpellCheckerWarmUpTask` so background initialization does not AB-BA deadlock against main-thread `OmnichatWindow` startup.
- 🎨 **UI Icon & Avatar Restoration (`P2`)**: disables `CALayerFlippedContentsWorkaround.install()`, preventing erroneous `[layer setNeedsDisplay]` calls on `SwiftUI.ImageLayer` instances on macOS `< 26.2`.
- 📐 **Top Navbar Pill Geometry (`P3a`–`P3d`)**: clamps toolbar font and icon scales to `1.0`, forces pill height to `36.0pt`, and sets top padding to `6.0pt` so titlebar pills render without vertical clipping.
- 🔄 **Account-Switch Deadlock Fix (`P4`)**: eliminates a 3-way lock inversion in `ClearcutServiceImpl.shouldSendCrashesAndUsageData` triggered by a lazy `NSUserDefaults.setBool(true, ...)` write.
- 🚫 **Connected-Folder Backup & 100k-File Limit Removal (`P5a`–`P5c`)**: skips connected-folder APFS backup enumeration/cloning (eliminating the `100,000`-file limit and "continue without backup" confirmation card), disables XPC on-demand backup params (`backup_manager.xpc`), and hides the `"Files in your connected folders are backed up..."` chat-footer banner.
- 🔍 **Safe & Reversible Workflow**: `scripts/patch_gemini.py` backs up your installed executable before patching and uses masked ARM64 signature matching across updates; `restore_gemini.py` validates against `ORIG_SHA256` before restoring and patching.
- 📜 **Open Source**: MIT-licensed Python scripts with zero third-party dependencies.

---

## Why This Kit?

Running `Gemini.app` `1.147.5.1526` on macOS Sequoia (`15.8.3`) triggers multiple thread-lock inversions and macOS-version-gated UI layout bugs. This kit resolves all four locally without disabling System Integrity Protection (SIP):

| Behavior | Stock `Gemini.app` (`1.147.5.1526` on macOS 15.8.3) | **Patched `Gemini.app` (Repair Kit)** |
|---|---|---|
| Launch / startup reliability | ❌ AB-BA deadlock in `SpellCheckerWarmUpTask` | **✅ Clean startup (`P1`)** |
| Toolbar icons & profile avatar | ❌ Wiped by `CALayerFlippedContentsWorkaround` | **✅ Rendered normally (`P2`)** |
| Top navbar pill alignment | ❌ Vertically clipped / misaligned | **✅ `1.0` scale, `36.0pt` height, `6.0pt` top pad (`P3a`–`P3d`)** |
| Switching or adding accounts | ❌ 3-way deadlock in Clearcut `NSUserDefaults` write | **✅ Instant account switch (`P4`)** |
| Connected-folder backups (>100k files) | ❌ Scans/clones folders, fails at 100k files, prompts to continue, shows footer banner | **✅ Backups skipped cleanly, zero 100k limit, no prompt or banner (`P5a`–`P5c`)** |
| Code signature & entitlements | Apple-signed (`com.google.GeminiMacOS`) | **✅ Ad-hoc signed with matching entitlements** |
| Backup & rollback | Manual reinstall required | **✅ `Gemini.backup` + `restore_gemini.py`** |

The repair flow:

```mermaid
flowchart LR
    A["Quit Gemini.app"] --> B["Back up original binary"]
    B --> C["Apply 7 ARM64 byte patches"]
    C --> D["Ad-hoc codesign with entitlements"]
    D --> E["Verify signature and patched bytes"]
```

_Text fallback: quit `Gemini.app` → back up the original Mach-O binary → apply all 7 ARM64 byte patches (exact offset or unique pattern match) → ad-hoc re-sign with `gemini_entitlements.plist` → verify the code signature and patched bytes._

---

## Included Patches

> On `Gemini.app >= 1.153` (where UI regressions are resolved for most users), `scripts/patch_gemini.py` applies **deadlock fixes (`P1`, plus `P4` on `< 1.159`) + backup removal (`P5a`–`P5c`)** by default. Google fixed `P4` upstream in `1.159.4.1815`, so `1.159+` skips `P4` automatically. Pass `--all` to include legacy UI patches (`P2`, `P3a`–`P3d`), `--keep-backups` to keep backups enabled, or `--deadlocks-only` for deadlock fixes only.

| Patch | `1.147.5` | `1.150.3` | `1.153.4` | `1.156.8` | `1.159.4` | Default (`1.159+`) | Root Cause & Fix |
|---|---|---|---|---|---|---|---|
| **P1** | `0x034F68E0` | `0x03961930` | `0x038AD9B4` | `0x047D5368` | `0x04B7BE38` | ✅ Applied | Startup AB-BA deadlock: branches past `SpellCheckerWarmUpTask` calling `+[NSSpellChecker sharedSpellChecker]` off the main thread during `OmnichatWindow` layout (`b +0x1c`) |
| **P2** | `0x034CEBF4` | `0x039320FC` | `0x0387C5F0` | `0x047A0140` | `0x04B3CE84` | Optional (`--all`) | Missing icons & avatar: early `ret` from `CALayerFlippedContentsWorkaround.install()` so `SwiftUI.ImageLayer` contents are preserved on macOS `< 26.2` |
| **P3a** | `0x0568B88C` | `0x06224BAC` | `0x061990CC` | `0x07B001B4` | `0x0810FBE0` | Optional (`--all`) | Navbar text clipping: clamps `clampedToolbarFontScale` to `<= 1.0` |
| **P3b** | `0x0568B8A8` | `0x06224BC8` | `0x061990E8` | `0x07B001D0` | `0x0810FBFC` | Optional (`--all`) | Navbar icon clipping: clamps `iconButtonSize` scale to `<= 1.0` |
| **P3c** | `0x0568B8C8` | `0x06224BE8` | `0x06199108` | `0x07B001F0` | `0x0810FC1C` | Optional (`--all`) | Navbar pill height: sets `toolbarPillHeight` to `36.0pt` |
| **P3d** | `0x0568B900` | `0x06224C20` | `0x06199140` | `0x07B00228` | `0x0810FC54` | Optional (`--all`) | Navbar pill vertical alignment: sets `toolbarPillTopPadding` to `6.0pt` |
| **P4** | `0x027B652C` | `0x02B8B058` | `0x02292AE4` | `0x027E3064` | *(fixed upstream)* | Skipped (`1.159+`) | Account switch / add-account freeze: skips lazy `NSUserDefaults.setBool(true, ...)` inside `ClearcutServiceImpl.shouldSendCrashesAndUsageData` (fixed by Google in `1.159.4.1815`) |
| **P5a** | — | — | `0x0220EA20` | `0x02751BDC` | `0x0297AFD8` | ✅ Applied | Connected-folder APFS backup & 100k file limit: turns `cbz x8, empty_return` into `b empty_return` inside `ConnectedFolderServiceImpl`, returning `[]` immediately with zero file scan, zero cloning, and no "continue without backup" prompt |
| **P5b** | — | — | `0x04ECB668` | `0x05C547DC` | `0x0609A6E4` | ✅ Applied | On-demand XPC backups: turns `b.ne return_nil` into `b return_nil` inside `DesktopToolContext.makeBackupParams`, preventing `backup_manager.xpc` tracking and backup failure errors |
| **P5c** | — | — | `0x01A55638` | `0x01162B08` | `0x012A33F0` | ✅ Applied | Chat-footer backup banner: patches `ChatFooterView.backupBannerKind` to `mov w0, #4; ret` (`nil`), removing the `"Files in your connected folders are backed up..."` banner on both new and existing chats |

---

## Quick Start

### Prerequisites

- **macOS on Apple Silicon (ARM64)** (tested on macOS `15.8.3`)
- **`/Applications/Gemini.app`** installed (exact offsets for `1.147.5.1526` through `1.159.4.1815`, plus version-independent ARM64 signature matching for newer builds)
- **Python** `>= 3.10` for [`scripts/patch_gemini.py`](scripts/patch_gemini.py), or `>= 3.11` for [`restore_gemini.py`](restore_gemini.py) (uses `hashlib.file_digest`)
- **Xcode Command Line Tools** (`codesign` binary)

### Patch the installed app

```bash
git clone https://github.com/jnvhr/gemini-repair-kit.git
cd gemini-repair-kit
python3 scripts/patch_gemini.py                  # P1, P4 + P5a-P5c on >= 1.153; P1-P4 on < 1.153
python3 scripts/patch_gemini.py --check          # verify active patches & codesign (read-only)
python3 scripts/patch_gemini.py --keep-backups   # keep connected-folder backups enabled
python3 scripts/patch_gemini.py --deadlocks-only # apply P1 + P4 only
python3 scripts/patch_gemini.py --all            # include legacy UI patches (P2, P3a-P3d)
```

[`scripts/patch_gemini.py`](scripts/patch_gemini.py) automatically:
1. Detects the installed `CFBundleShortVersionString` from `Info.plist` and quits `Gemini` if running (`killall Gemini`).
2. Copies `/Applications/Gemini.app/Contents/MacOS/Gemini` to `scripts/Gemini.<version>.backup` (ignored by git) if no backup exists yet.
3. Resolves each patch site via the exact build table or **masked ARM64 signature matching** (works across future updates even when `adrp`/`bl` offsets shift).
4. Re-signs `/Applications/Gemini.app` ad-hoc using [`scripts/gemini_entitlements.plist`](scripts/gemini_entitlements.plist) and verifies with `codesign --verify --verbose=2`.

### Restore & patch from pristine backup (`1.147.5.1526`)

If you keep a pristine `1.147.5.1526` executable at `original-backup/Gemini` (SHA-256 `1015c0c3c063f982f8ec5b178b20605dc0c58d5ccab9b730a30748f6fc39ec05`):

```bash
# Verify installed app has all 7 patches + valid signature
python3 restore_gemini.py --check

# Validate backup hash and print patch readiness without modifying disk
python3 restore_gemini.py --dry-run

# Quit Gemini first, then restore original binary + apply all 7 patches + re-sign
python3 restore_gemini.py
```

---

## Patch Architecture

```mermaid
flowchart TD
    subgraph Inputs["Local inputs"]
        App["/Applications/Gemini.app/Contents/MacOS/Gemini"]
        Orig["original-backup/Gemini (optional)"]
        Ent["scripts/gemini_entitlements.plist"]
    end
    subgraph Patchers["Repair scripts"]
        PatchPy["scripts/patch_gemini.py<br/>in-place + unique-pattern fallback"]
        RestorePy["restore_gemini.py<br/>SHA-256 verified clean restore"]
    end
    subgraph Signing["macOS code signing"]
        Codesign["codesign --force --sign - -i com.google.GeminiMacOS"]
        Verify["codesign --verify --verbose=2"]
    end
    App --> PatchPy
    Orig --> RestorePy
    PatchPy --> Codesign
    RestorePy --> Codesign
    Ent --> Codesign
    Codesign --> Verify
```

_Text fallback: `scripts/patch_gemini.py` patches the installed binary in place (with unique-pattern fallback) after saving `scripts/Gemini.backup`, while `restore_gemini.py` restores from a SHA-256-verified `original-backup/Gemini` before patching; both re-sign `/Applications/Gemini.app` ad-hoc with `scripts/gemini_entitlements.plist` and verify the signature._

### Patch Specification

| ID | Target Symbol / Area | `1.150.3.1601` | `1.153.4.1690` | `1.156.8.1774` | `1.159.4.1815` | Patched Hex |
|---|---|---|---|---|---|---|
| `P1` | `SpellCheckerWarmUpTask` branch | `0x03961930` | `0x038AD9B4` | `0x047D5368` | `0x04B7BE38` | `07000014` |
| `P2` | `CALayerFlippedContentsWorkaround.install` | `0x039320FC` | `0x0387C5F0` | `0x047A0140` | `0x04B3CE84` | `c0035fd6` |
| `P3a` | `clampedToolbarFontScale` | `0x06224BAC` | `0x061990CC` | `0x07B001B4` | `0x0810FBE0` | `01106e1e0020611e20cc601ec0035fd6` |
| `P3b` | `iconButtonSize` | `0x06224BC8` | `0x061990E8` | `0x07B001D0` | `0x0810FBFC` | `01106e1e1f2003d51f2003d51f2003d5` |
| `P3c` | `toolbarPillHeight` | `0x06224BE8` | `0x06199108` | `0x07B001F0` | `0x0810FC1C` | `4808e8d20001679ec0035fd6` |
| `P3d` | `toolbarPillTopPadding` | `0x06224C20` | `0x06199140` | `0x07B00228` | `0x0810FC54` | `0010631ec0035fd6` |
| `P4` | `ClearcutServiceImpl.shouldSendCrashesAndUsageData` | `0x02B8B058` | `0x02292AE4` | `0x027E3064` | *(fixed)* | `18000014` |
| `P5a` | `ConnectedFolderServiceImpl` APFS backup (`cbz -> b`) | — | `0x0220EA20` | `0x02751BDC` | `0x0297AFD8` | `1c000014` |
| `P5b` | `DesktopToolContext.makeBackupParams` (`b.ne -> b`) | — | `0x04ECB668` | `0x05C547DC` | `0x0609A6E4` | `14000014` / `17000014` |
| `P5c` | `ChatFooterView.backupBannerKind` (`mov w0,#4; ret`) | — | `0x01A55638` | `0x01162B08` | `0x012A33F0` | `80008052c0035fd6` |

*(Older `1.147.5.1526` and `1.147.6.1557` exact offsets remain built into [`scripts/patch_gemini.py`](scripts/patch_gemini.py).)*

### Repository Contents

| Path | Responsibility |
|---|---|
| [`scripts/patch_gemini.py`](scripts/patch_gemini.py) | Unified in-place patcher with automatic backup, unique-pattern fallback, and ad-hoc `codesign` |
| [`scripts/gemini_entitlements.plist`](scripts/gemini_entitlements.plist) | Entitlements used during re-signing (`com.apple.security.app-sandbox` disabled to match stock app) |
| [`scripts/apply_ui_patches.py`](scripts/apply_ui_patches.py) | Standalone reference script for applying `P2` and `P3a`–`P3d` UI patches |
| [`scripts/update_patch3d.py`](scripts/update_patch3d.py) | Reference incremental script for updating `P3d` (`toolbarPillTopPadding`) |
| [`restore_gemini.py`](restore_gemini.py) | Exact-version (`1.147.5.1526`) restore, `--check`, and `--dry-run` tool using `original-backup/Gemini` |
| [`SHA256SUMS`](SHA256SUMS) | SHA-256 integrity manifest for tracked files and reference backup hashes |
| [`LICENSE`](LICENSE) | MIT license text |

---

## Signing and Keychain

- **Ad-hoc code signing**: patching invalidates Google's original signature, so both scripts re-sign `/Applications/Gemini.app` ad-hoc with `-i com.google.GeminiMacOS` and [`scripts/gemini_entitlements.plist`](scripts/gemini_entitlements.plist).
- **macOS Keychain prompts**: because ad-hoc re-signing changes the executable's `cdhash`, macOS will prompt for your login Keychain password the first time you launch or switch into each Google account (`DeviceAccountUUIDStore`, `DeviceAccountKeyStore`, `OnboardingCohort.PROD`). Click **Always Allow** once per account and macOS will remember the patched binary's `cdhash` on subsequent switches.
- **Why "Not Responding" can return after an idle period**: two causes work together — (1) `SpellCheckerWarmUpTask` is a launch-time timing race that often succeeds on a warm reinstall/launch but deadlocks on a cold launch after the app has been closed or evicted from cache (`P1` eliminates this permanently for the installed binary), and (2) `GeminiAppLauncher.app` runs an Omaha background updater (`OmahaBackgroundInstaller`) that silently swaps `/Applications/Gemini.app` when Google ships a new build. Whenever an update lands, re-run `python3 scripts/patch_gemini.py` (its ARM64 signature scanner works even on future builds).
- **No binary redistribution**: [`original-backup/`](.gitignore) and `*.backup` files are excluded via `.gitignore` so proprietary Google binaries are never committed.

---

## Verification

```bash
# Check active patches and codesign on any installed Gemini.app version
python3 scripts/patch_gemini.py --check

# Verify bundle signature directly
codesign --verify --verbose=2 /Applications/Gemini.app

# Verify tracked repository file checksums
shasum -a 256 -c SHA256SUMS --ignore-missing
```

---

## License

Gemini.app Repair Kit is licensed under the [MIT License](LICENSE).
