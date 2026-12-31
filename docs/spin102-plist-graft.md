# SPIN102 plist graft onto kc17 (2027-01-01)

VM-only work. No device involved. Device behaviour is **unverified**.

## Verdict

**Graft VALID as a static artifact.** The N102 IOKit personality from
N112 15.8.8 was added to kc17's `AppleMultitouchSPI`
`IOKitPersonalities` (which was empty) in a copy of kc17. The modified
copy parses cleanly, the personality is present with all 19 values
byte-identical to the N112 source, all other 242 kext dicts are
unchanged, and every class/provider/DT reference it needs resolves in
the 17-track artefacts. Whether touch actually works on the device is
untested and cannot be tested in the VM.

## Inputs

| File | Size | SHA-256 |
|---|---|---|
| `build/scratch/kc17.im4p.decompressed` (kc17, source) | 47,792,128 B | `affbcdd79d59507c4b1baffed2c0946d7e649db81920b935e4860d668a7bd84b` |
| `build/scratch/n112-1588/kernelcache.decompressed` (N112 15.8.8, personality source) | 42,418,204 B | (see `docs/missing-3-kexts-investigation.md` §1) |
| `build/17/kc17-spin102.im4p.decompressed` (**grafted copy**) | 47,792,128 B | `1c56104507c2f0ba97f2f52e1f5bbece5d00af3d5af1f0e99340b27d5833cc9f` |

The grafted copy is under `build/` and therefore gitignored — it is NOT
committed. This document records its path and SHA-256. The original
kc17 and everything under `build/staging/` were never touched.

## The N102 personality (source: N112 SPIN102 prelink dict)

`IOKitPersonalities` → `AppleMultitouchSPI - C1,N102`, 19 keys, in
N112 document order:

| Key | Value | Hex |
|---|---|---|
| `IOCFPlugInTypes` | `{"0516B563-B15B-11DA-96EB-0014519758EF": "AppleMultitouchSPI.kext/PlugIns/MultitouchHID.plugin"}` | — |
| `CFBundleIdentifier` | `com.apple.driver.AppleMultitouchSPI` | — |
| `IOClass` | `AppleMultitouchN1SPI` | — |
| `IOProviderClass` | `AppleARMSPIDevice` | — |
| `fll-mval` | 6099 | `0x17D3` |
| `clk32-clock-enable-addr` | 268449048 | `0x10002B58` |
| `fw-execute-addr` | 268448768 | `0x10002A40` |
| `cal-dl-addr` | 268472320 | `0x10006C80` |
| `IONameMatch` | `["multi-touch,n102"]` | — |
| `fll-mval-addr` | 268447840 | `0x100026A0` |
| `mt-merge-personality` | `C1F58,1` | — |
| `reset-deassert-delay` | 15 | — |
| `touch-size-id` | 2 | — |
| `AutomaticallySetOperatingMode` | true | — |
| `parser-type` | 1 | — |
| `prox-cal-addr` | 268473856 | `0x10007280` |
| `HIDServiceSupport` | true | — |
| `ref-clk-div-val` | 2 | — |
| `clk32-clock-enable-val` | 1 | — |

## Target state (kc17 before the graft)

- kc17's `AppleMultitouchSPI` (v7150.1, `_PrelinkExecutableSize`
  19,884 B) has `"IOKitPersonalities": {}` — **empty**. The donor
  18.7.12 `AppleMultitouchSPI` (v8140.8) is empty too, so an empty
  personalities dict is the normal state of this kext in these
  kernelcaches, not a kc17 defect. The grafted N102 personality is
  therefore the sole entry.
- N112's SPIN102 prelink dict is 3,115 B and has no
  `_PrelinkExecutableLoadAddr` / `_PrelinkExecutableSize` /
  `_PrelinkKmodInfo` (plugin, no standalone executable) — consistent
  with `docs/missing-3-kexts-investigation.md` §3.1. No SPIN102 kext
  dict was added to kc17; only the personality was grafted, per that
  document's verdict.

## Method

1. Parsed both `__PRELINK_INFO` blobs with a full ID/IDREF resolver
   (`build/scratch/spin102_extract.py`). The blobs are bare `<dict>`
   fragments (no XML header) with deduplicated strings/integers via
   `ID="n"` / `IDREF="n"`.
2. The N112 personality's raw XML **contains IDREFs** (verified), so a
   verbatim copy would dangle in kc17's blob. The personality was
   resolved to literal values and re-serialised as minified inline XML
   (no IDREFs), preserving N112 key order exactly: **1,159 B**.
3. Inserted the serialised personality into the empty
   `<dict></dict>` of kc17's SPI `IOKitPersonalities` (blob offset
   402303; SPI row span 400833–403029), shifting the blob tail right
   **inside** the `__PRELINK_INFO` segment. The segment had 15,867 B
   of trailing NUL slack; the tail shift consumed 1,159 B of it.
   Segment size (3,407,872 B), file size (47,792,128 B), segment
   file offsets, and all load commands are unchanged.
4. **No re-compression.** The 17-track staging script
   (`scripts/stage_xystem_17.sh` L61/L193) consumes the kc17
   *decompressed* file directly; the IM4M wrapping (`kernelcachd`)
   is a device-phase step. The grafted copy is in exactly the form
   the pipeline takes — swap the `KC17` input to
   `build/17/kc17-spin102.im4p.decompressed` when it is time to stage
   it (not done here; the staged kernelcache is untouched).

## Verification (all on the grafted copy, independent re-parse)

1. **Round-trip parse:** the modified blob parses cleanly with the
   ID/IDREF resolver; kext dict count 243 → 243.
2. **Personality present, values exact:** SPI `IOKitPersonalities`
   now has exactly one key, `AppleMultitouchSPI - C1,N102`; all 19
   values are identical to the N112 source (compared key by key),
   key order identical.
3. **Nothing else changed:** the other 242 kext dicts are identical
   (full parsed-JSON comparison); only the `AppleMultitouchSPI`
   dict differs, and only in `IOKitPersonalities`.
4. **Byte-level diff:** file size unchanged; bytes before the
   insertion point identical; bytes after it identical when shifted
   by exactly 1,159 B; blob used 3,392,005 → 3,393,164 B; trailing
   NULs 15,867 → 14,708 B. No other segment differs (the SPI
   executable in `__PRELINK_TEXT` is untouched).
5. **N1SPI class references resolve:** `AppleMultitouchN1SPI` occurs
   2× in kc17's `AppleMultitouchSPI` executable `__cstring` (exec
   offsets 0x4331 / 0x434b); whole-file count is now 4 (was 3 — the
   +1 is the personality's `IOClass` string, as expected).
6. **Provider class exists:** `AppleARMSPIDevice` occurs 11× in the
   grafted file (was 10 — the +1 is the personality's
   `IOProviderClass`).
7. **DT match:** `multi-touch,n102` occurs 1× in
   `DeviceTree.n112-ios17-draft-v3.bin` (the personality's
   `IONameMatch` has a matching DT node) and 1× in the grafted file
   (the personality itself).

## Open / unverified

- **Device behaviour:** whether the N102 personality actually
  attaches and touch works on the device. No device test exists.
- **Mixed IDREF/inline XML:** the grafted blob mixes the original
  IDREF strings with the new inline strings. Inline strings are
  standard plist; the kernel's `OSUnserializeXML` parses both forms,
  but acceptance of this exact mixture is unproven until boot.
- **Register addresses vs 17.7 driver:** the five hardware addresses
  are N112 registers, read from the personality by the driver. They
  are correct for N112 hardware; whether the 17.7 driver's code paths
  use them the same way is unverified.
- **`MultitouchHID.plugin`:** the personality's `IOCFPlugInTypes`
  points at `AppleMultitouchSPI.kext/PlugIns/MultitouchHID.plugin`.
  Whether the 17 donor rootfs's `AppleMultitouchSPI.kext` contains
  that plugin (or whether the N112 15.8.8 one must be supplied in
  the staged rootfs) was not checked — the extracted 17 rootfs in
  this workspace is partial (WLAN dext + dyld only) and the staging
  tree has no multitouch files. Check against `build/17/root17.dmg`
  before staging the grafted kernelcache.
- **HID service chain:** the personality alone does not prove the
  full touch → HID event path works (HID service, `mt-merge-
  personality C1F58,1` target). Device-only.

## Scripts (all under `build/scratch/`, gitignored)

- `spin102_extract.py` — ID/IDREF-resolving prelink parser; dumps
  kext dicts as JSON.
- `spin102_probe.py` — `__PRELINK_INFO` segment layout + slack
  measurement for both kernelcaches.
- `spin102_probe2.py` — raw `IOKitPersonalities` spans, donor-18
  SPI comparison, N1SPI/DT checks.
- `spin102_graft.py` — performs the graft (copy → insert → write).
- `spin102_verify.py` — independent verification (byte diff, re-parse,
  value comparison, reference counts).
