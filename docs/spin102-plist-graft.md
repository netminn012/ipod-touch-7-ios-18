# SPIN102 plist graft onto kc17 (2027-01-01)

VM-only work. No device involved. Device behaviour is **unverified**.

## Verdict

**Graft VALID as a static artifact.** The N102 IOKit personality from
N112 15.8.8 was added to kc17's `AppleMultitouchSPI`
`IOKitPersonalities` (which was empty) in a copy of kc17. The modified
copy parses cleanly, the personality is present with all 19 parsed
values matching the N112 source (key order identical), all other 242
kext dicts are unchanged, and the expected class and provider strings
and DT compatible value are present in the 17-track artefacts. (Parsed
values match; the serialised XML is not byte-identical — the graft
re-serialisation drops explicit integer widths, e.g. N112's
`<integer size="64">0x17d3</integer>` for `fll-mval` becomes
`<integer>6099</integer>`.) Whether touch actually works on the device
is untested and cannot be tested in the VM.

## Inputs

| File | Size | SHA-256 |
|---|---|---|
| `build/scratch/kc17.im4p.decompressed` (kc17, source) | 47,792,128 B | `affbcdd79d59507c4b1baffed2c0946d7e649db81920b935e4860d668a7bd84b` |
| `build/scratch/n112-1588/kernelcache.decompressed` (N112 15.8.8, personality source) | 42,418,204 B | `bfa76ca108d47537d6b2a2d5402f4830330e4ac61de9c15850111a93ac7a5c82` |
| `build/17/kc17-spin102.im4p.decompressed` (**grafted copy**) | 47,792,128 B | `1c56104507c2f0ba97f2f52e1f5bbece5d00af3d5af1f0e99340b27d5833cc9f` |

The grafted copy is under `build/` and therefore gitignored — it is NOT
committed. This document records its path and SHA-256. The original
kc17 still hashes to `affbcdd7…` (re-checked 2027-01-01) and the
staging trees match their manifests (34 + 30 entries, checked in the
overnight review); that is the current state, not a proof of historical
non-modification.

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
| `clk32-clock-enable-addr` | 268449048 | `0x10003518` |
| `fw-execute-addr` | 268448768 | `0x10003400` |
| `cal-dl-addr` | 268472320 | `0x10009000` |
| `IONameMatch` | `["multi-touch,n102"]` | — |
| `fll-mval-addr` | 268447840 | `0x10003060` |
| `mt-merge-personality` | `C1F58,1` | — |
| `reset-deassert-delay` | 15 | — |
| `touch-size-id` | 2 | — |
| `AutomaticallySetOperatingMode` | true | — |
| `parser-type` | 1 | — |
| `prox-cal-addr` | 268473856 | `0x10009600` |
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
   verbatim copy would reuse unrelated IDs and introduce a duplicate ID
   in kc17's blob: N112's ID 9 = `1` and ID 34 = `2`, while kc17's ID 9
   = `"Root"` and ID 34 = `0xff`, and both blobs define ID 491. The
   personality was resolved to literal values and re-serialised as
   minified inline XML (no IDREFs), preserving N112 key order exactly:
   **1,159 B**.
3. Inserted the serialised personality into the empty
   `<dict></dict>` of kc17's SPI `IOKitPersonalities` (blob offset
   402303; SPI row span 400833–403029), shifting the blob tail right
   **inside** the `__PRELINK_INFO` segment. The segment had 15,867 B
   of trailing NUL slack; the tail shift consumed 1,159 B of it.
   Segment size (3,407,872 B), file size (47,792,128 B), segment
   file offsets, and all load commands are unchanged.
4. **No re-compression.** The 17-track staging script
   (`scripts/stage_xystem_17.sh` L61/L193 at HEAD `f93cb6f`; L58/L182
   at `db87057`, when this doc was written) consumes the kc17
   *decompressed* file directly; the IM4M wrapping (`kernelcachd`)
   is a device-phase step. The grafted copy is in exactly the form
   the pipeline takes — swap the `KC17` input to
   `build/17/kc17-spin102.im4p.decompressed` when it is time to stage
   it (not done here; the staged kernelcache is untouched).

## Verification (all on the grafted copy; a second parse with the shared parser, plus printed diagnostics)

1. **Round-trip parse:** the modified blob parses cleanly with the
   ID/IDREF resolver; kext dict count 243 → 243.
2. **Personality present, values exact:** SPI `IOKitPersonalities`
   now has exactly one key, `AppleMultitouchSPI - C1,N102`; all 19
   values are identical to the N112 source (compared key by key),
   key order identical.
3. **Nothing else changed:** the other 242 kext dicts are identical
   (full parsed-JSON comparison); only the `AppleMultitouchSPI`
   dict differs, and only in `IOKitPersonalities` (confirmed by a
   field-by-field comparison of the SPI dict; the verify script itself
   compares whole dicts without isolating changed fields).
4. **Byte-level diff:** file size unchanged; bytes before the
   insertion point identical; bytes after it identical when shifted
   by exactly 1,159 B; blob used 3,392,005 → 3,393,164 B; trailing
   NULs 15,867 → 14,708 B. No other segment differs (the SPI
   executable in `__PRELINK_TEXT` is untouched).
5. **N1SPI class string present:** `AppleMultitouchN1SPI` occurs
   2× in kc17's `AppleMultitouchSPI` executable `__cstring` (exec
   offsets 0x4331 / 0x434b); whole-file count is now 4 (was 3 — the
   +1 is the personality's `IOClass` string, as expected). String
   presence does not establish class registration.
6. **Provider class string present:** `AppleARMSPIDevice` occurs 11×
   in the grafted file (was 10 — the +1 is the personality's
   `IOProviderClass`). String presence does not establish provider
   attachment.
7. **DT compatible value present:** `multi-touch,n102` occurs 1× in
   `DeviceTree.n112-ios17-draft-v3.bin` (the same value as the
   personality's `IONameMatch`) and 1× in the grafted file (the
   personality itself). String presence does not establish matching.

## Open / unverified

- **Device behaviour:** whether the N102 personality actually
  attaches and touch works on the device. No device test exists.
- **Mixed IDREF/inline XML:** the grafted blob mixes the original
  IDREF strings with the new inline strings. Inline strings are
  standard plist; the kernel's `OSUnserializeXML` parses both forms,
  but acceptance of this exact mixture is unproven until boot.
- **Register addresses vs 17.7 driver:** the five hardware addresses
  are the values from N112's personality, read from the personality by
  the driver. They are N112's values; whether the 17.7 driver's code
  paths use them the same way is unverified.
- **`MultitouchHID.plugin` — present in the 17 donor image, loading
  unverified:** the personality's `IOCFPlugInTypes` points at
  `AppleMultitouchSPI.kext/PlugIns/MultitouchHID.plugin`. Checked
  against `build/17/root17.dmg` in the overnight review (2027-01-01,
  `tools/apfs-extract/apfs-extract -list`): the plugin directory
  exists at
  `System/Library/Extensions/AppleMultitouchSPI.kext/PlugIns/MultitouchHID.plugin`
  and lists only `_CodeSignature` and `Info.plist` — no standalone
  executable visible. (The extracted 17 rootfs in this workspace is
  partial — WLAN dext + dyld only — and the staging tree has no
  multitouch files, which is why the image had to be checked
  directly.) Whether the plugin loads at runtime remains unverified
  (device-only).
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
- `spin102_verify.py` — second-parse verification with the shared
  parser (byte diff, re-parse, value comparison, reference counts).
  It prints diagnostics rather than asserting: the "inserted bytes
  ==" line shows an 80-character preview, the SPI-executable message
  is an unconditional print, and whole SPI dicts are compared without
  isolating changed fields (field-level isolation was confirmed
  separately — see Verification item 3).

Script SHA-256 (2027-01-01; the scripts are gitignored, only this doc
is committed): `spin102_extract.py`
`8e50fb03cc8c45133c6972158e330c8fca11d7cbdeaaf13a24a96fc1aa183582`,
`spin102_graft.py`
`aa353c40260a09adfc0cb6a8855d33917ee5f25346d495853bdf22419ae9bd72`,
`spin102_probe.py`
`d199fd59c6eed6821063aea732dcd3ebc9957c00ff3bf000b00c0a0e1973cc9d`,
`spin102_probe2.py`
`b38683f18bbb60bf0a1135e26ba9ef61841ff0cba666700144881ba875a5317e`,
`spin102_verify.py`
`0d268274c196e240e232a022739324b06d47bdb9143e20a58fa05824eb5b32df`.

## Overnight review (2027-01-01)

Codex review: `~/workspace/ipod18-review-codex-overnight-spin102.md`
(42,541 tokens). Verdict: NEEDS FIXES. All five corrections applied in
the fix commit for this review:

- The five hex addresses in the personality table were wrong (hand
  conversion); corrected to the values from the decimal integers
  (verified with `hex()` against the N112 source). The grafted file
  was never affected — it carries the parsed integers.
- "Byte-identical" softened to parsed-value match (the re-serialisation
  drops integer widths, e.g. `fll-mval`); "would dangle" corrected to
  "would reuse unrelated IDs and introduce a duplicate ID" (N112 ID 9
  = 1, ID 34 = 2; kc17 ID 9 = "Root", ID 34 = 0xff; both define ID 491).
- N112 SHA-256 recorded; "never touched" replaced with the current-state
  result; staging-script line numbers labelled by commit.
- `MultitouchHID.plugin` checked in `root17.dmg`: present, only
  `_CodeSignature` + `Info.plist`, no standalone executable; loading
  still unverified.
- Verifier described accurately (second parse, shared parser, printed
  diagnostics); field-level SPI isolation confirmed separately.
- `docs/missing-3-kexts-investigation.md` §1: kc17 kext count corrected
  244 → 243 (parsed prelink array; three independent parses agree).

Still unverified (device-only): boot acceptance of mixed IDREF/inline
XML, class registration, provider attachment, register semantics,
plugin loading, HID event path. The graft remains a static artifact.
