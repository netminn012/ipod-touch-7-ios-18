# Missing 3 kexts — investigation (2026-12-28)

Scope: `com.apple.driver.AppleCS42L81Audio`,
`com.apple.driver.AppleCS35L19Amp`,
`com.apple.driver.AppleMultitouchSPIN102`. VM-only work, no device work,
no change to `tools/kc-tool/kctool.c`, no change to any build output.

Background: the "do not supply" decision in `docs/kc-tool-equivalent.md`
and `docs/kctool-fixup-report.md` §4 was retracted by the user on
2026-12-28 17:29 JST. This document replaces it. The retracted decision's
line in `kc-tool-equivalent.md` now reads "deferred pending investigation,
see docs/missing-3-kexts-investigation.md".

## 1. Other sources — verdict: none. Only Darwin 21.

Checked 8 kernelcaches in total: 6 other candidates, plus kc17 and the donor (already known negative). The N112 baseline is the only source. **All 3 bundle IDs are absent from
every one.** The 3 kexts exist only in N112 15.8.8.

| Candidate | iOS | Darwin | xnu | Kexts | Result |
|---|---|---|---|---|---|
| iPhone 8, iPhone10,1 (D20AP) | 16.7.16 (20H392) | 22.6.0 | 8796.142.1 | 240 | all 3 ABSENT. Has CS42L75Audio v640.8 (exec 105,016 B), CS35L26Amp v640.8 (exec 8,208 B), AppleMultitouchSPI |
| iPhone X, iPhone10,3 (D22) | 16.7.16 (20H392) | 22.6.0 | 8796.142.1 | 239 | all 3 ABSENT. Has CS42L75Audio v640.8, CS35L26Amp v640.8, AppleMultitouchSPI |
| iPad 7, iPad7,11 (J171) | 16.6.1 (20G81) | 22.6.0 | 8796.142.1 | 228 | all 3 ABSENT. Has CS42L83Audio v640.8 (exec 3,761 B), CS46L10Audio v640.8, AppleMultitouchSPI v6140.3 |
| iPad 6, iPad7,5 (J72) | 17.7.12 (21H472) | 23.6.0 | 10063.142.1 | 226 | all 3 ABSENT. Has CS42L83Audio v740.41, CS46L10Audio v740.41, AppleMultitouchSPI |
| iPad 7, iPad7,11 (J171) | 17.7 (21H16) | 23.6.0 | 10063.142.1 | 227 | all 3 ABSENT. Has CS42L83Audio v740.41, CS46L10Audio v740.41, AppleMultitouchSPI |
| iPhone SE 2, iPhone12,8 (D79) | 18.6.2 (22G100) | 24.6.0 | 11417.140.69 | 250 | all 3 ABSENT. Has CS42L75Audio, CS35L26Amp (same as iPhone 8/X) |
| kc17 (iPhone 7 17-port) | 17.x | 23.6.0 | 10063.142.1 | 243 | all 3 ABSENT (known). Has CS42L71Audio, CS35L26Amp, AppleMultitouchSPI |
| Donor iPad 7, iPad7,11 (J171) | 18.7.12 | 24.6.0 | 11417.140.69 | 228 | all 3 ABSENT (known). Has CS42L83Audio v840.26, CS46L10Audio v840.26, AppleMultitouchSPI |

Baseline (only source): N112 15.8.8 (19H422), Darwin 21.6.0,
xnu-8020.241.44, 212 kexts, `build/scratch/n112-1588/kernelcache.decompressed`
(42,418,204 B).

Hashes (IPSW SHA-256 / kernelcache IMG4 SHA-256 / decompressed KC SHA-256):

| Candidate | IPSW SHA-256 | KC IMG4 SHA-256 | KC decompressed SHA-256 |
|---|---|---|---|
| iPhone 8 16.7.16 | 601cb23e740dacf8b61271fe02ffd5b3c146b518abb5a6e6b286e5f0475fe43b | a2088b9dd36436c930eb9a6bcbcb48535e6de7a43a54f7f61ac75c53f678c676 | d41bdecb25fe2cf95fd59df26dfcff7987504ec51fc0624946bebb4354512659 |
| iPhone X 16.7.16 | ece1194f7e233e9109c5790a8d23a4564a10a254e15ec5b09978a343265568fb | 2d6a13d040aaf87cec09bb6906d43e9bd8cea951e43d1aa1cd62707dfdc5aaec | 1c1e2d36a0c0daef07e4c6d2ac544eed08ab8e17a045ce8f95195a099bdadcc4 |
| iPad 7 16.6.1 | 47c895be79441c0f1e64c4635a367a992950697ce3b878b5681a29d49e99e09f | 155d2e32d4a0b708604e076d590853ffdedfb8524e2e79f468e97d52f312b6a6 | 4f06557f4bad1547735c419d98ad235be44090c2045814850371887e32d29dca |
| iPad 6 17.7.12 | 9fe2adcca605cebca352a469e6a29027329caa8a77f3c47064df5f6f6e333534 | 8d825d82113cad19eff3ecadd85665229a137e43f67a76745ccbd420b5932396 | 37e60d6843b4c6e33b948d510f3ad5e68a96bfc3e593d30b387c2d4dc111ec81 |
| iPad 7 17.7 | 16381681602fb60e9b664a9b03c91050c1e9033eaf066323ac0edac2393ee983 | 2c395d03d21129d79f4ad9648fe30b1dd8fc62b17f180b79976604102a4678ba | 025f8b732e59cf0558bfc0387a658622b7152554dda6e32839e1d317dabbb4de |
| iPhone SE 2 18.6.2 | 7099d2eb51736aa8a6c5798af8987041dc92879a9af228f7aa9d08428e18f73a | b3bd0eb2b674eff5336a9d0c8c1285488d1dd55cb8b074be1026ab3106001f8d | 98009a22c35600545374709266d400dcdebefd1f20eac508f104b8bb26cc3f01 |
| kc17 (iPhone 7 17-port) | — | — | affbcdd79d59507c4b1baffed2c0946d7e649db81920b935e4860d668a7bd84b |
| Donor iPad 7 18.7.12 | — | — | d55b653df0cea1858e565abef805174f77a0b44010b14d874fc853335cb5bf3e |

kc17 / donor の IPSW・IMG4 ハッシュは本表では未記録（decompressed SHA-256 のみ実測）。

Pattern: CS42L81 / CS35L19 are N112-specific. Other devices use
CS42L75 (iPhone 8/X/SE 2), CS42L71 (iPhone 7), CS42L83 (iPads),
CS35L26 (iPhone 7/8/X/SE 2), CS46L10 (iPads). Even at Darwin 24, on
iPhone-8-lineage hardware (SE 2 18.6.2), Apple uses CS42L75/CS35L26 —
not CS42L81/CS35L19. There is no Darwin 22/23/24 source for any of the 3 in the kernelcaches checked.

String-count corroboration (occurrences of each bundle-ID string across
the whole kernelcache binary):

| KC | CS42L81 | CS35L19 | SPIN102 | N1SPI | N1SPI-mangled |
|---|---|---|---|---|---|
| N112 15.8.8 | 12 | 10 | 4 | 4 | 1 |
| every other KC checked | 0 | 0 | 0 | 3 | 1 |

The 3 N1SPI occurrences and the 1 mangled fragment exist in the donor
too (see §3.3) — only the 4th N1SPI occurrence and the 4 SPIN102
occurrences are N112-only, and all 5 of those sit in `__PRELINK_INFO`
(plist data), not in code.

Note: the task brief listed "iPhone 7 iOS 16.6.1 (D10/D11, Darwin 22)"
as a candidate. iPhone 7 never received iOS 16 (max 15.8.8). The
candidate actually checked at Darwin 22 was iPad 7 16.6.1 (J171) — the
donor used by the iphone-7-7p-ios-16 project.

Method: HTTP Range-fetch of only the `kernelcache.release.*` entry from
each IPSW ZIP (ZIP64-aware script; ~12 s per fetch instead of a full
~6 GB download); payload sliced at the `bvx2` magic and decompressed
with the project lzfse CLI (`tools/lzfse-src/build/bin/lzfse` —
`img4tool` is built without bvx2 support); inventory via
`build/scratch/kext3-candidates/kc_inventory.py` (parses
`__PRELINK_INFO`; bare `<dict>` fragment on all KCs except SE 2 18.6.2,
whose blob is a proper XML plist). `/tmp` is a 512 MB tmpfs and filled
during the downloads; work moved to
`build/scratch/kext3-candidates/`. Scripts kept there:
`range_fetch_kc.py`, `kc_inventory.py`, `check_one.sh`,
`kext_imports.py`, `unmapped_breakdown.py`.

## 2. Port feasibility — the two audio kexts

### 2.1 Segment layout — passes kctool's checks, no code change needed

Both audio kexts have exactly 5 segments:

- CS42L81Audio v550.3: `__TEXT` 5,190 B, `__TEXT_EXEC` 37,404 B
  (`__text` 36,684 + `__stubs` 720), `__DATA` 504 B, `__DATA_CONST`
  19,800 B (`__got` 608 + `__mod_init_func` + `__mod_term_func` +
  `__const` 18,712 + `__kalloc_type` 448), `__LINKEDIT` empty.
- CS35L19Amp v550.3: `__TEXT` 2,368 B, `__TEXT_EXEC` 16,900 B
  (`__text` 16,300 + `__stubs` 600), `__DATA` 272 B, `__DATA_CONST`
  3,592 B, `__LINKEDIT` empty.

kctool (`tools/kc-tool/kctool.c`) requires exactly 5 segments for a
donor kext (line 1853: `if (ki->nseg != 5) ... "Unsupported donor
segment layout"`). Both have 5 — pass. A `scratch` 5th segment is
optional: `rewrite_kext_header` handles `__LINKEDIT` explicitly
(lines 473–479 — nonempty `__LINKEDIT` is rejected, empty is zeroed
and dropped, "No donor linkedit storage survives in the receiver").
The fixup report's claim that the kexts "have 4–5 segments and no
`scratch`, while kctool requires exactly 5 segments, so grafting them
would need code changes on top of the version risk" is imprecise: the count is exactly 5 (which "4–5" already includes), and empty `__LINKEDIT` is the same
layout Darwin 24's own kexts use (donor CS42L83Audio: 5 segments,
`__LINKEDIT` empty, vmsize 0). Only the Darwin 23 kc17 kexts have a
`scratch` 5th segment (e.g. kc17 CS42L71Audio: `scratch` vmsize
0x4000, filesize 16,384).

### 2.2 Dependencies — all present in the donor, versions satisfied

CS42L81Audio `OSBundleLibraries` (12): AppleARMPlatform 1.0,
AppleCSEmbeddedAudio 1.1, AppleEmbeddedAudio 1.1.0, AppleIISController
1.0, AppleARMIISAudio 1.0, IOAudio2Family 1.0, IOHIDFamily 1.5,
IOMikeyBusFamily 1.0, kpi.bsd 8.0, kpi.iokit 8.0, kpi.libkern 8.0,
kpi.mach 8.0.

CS35L19Amp `OSBundleLibraries` (10): AppleARMPlatform 1.0,
AppleEmbeddedAudio 1.1.0, AppleIISController 1.0, AppleARMIISAudio 1.0,
IOAudio2Family 1.0, IOHIDFamily 1.5, kpi.bsd 8.0, kpi.iokit 8.0,
kpi.libkern 8.0, kpi.mach 8.0.

Donor (Darwin 24) versions vs N112 (Darwin 21) vs kc17 (Darwin 23):

| Dependency | N112 15.8.8 | Donor 18.7.12 | kc17 |
|---|---|---|---|
| AppleARMPlatform | 1.0.2 | 1.0.2 | 1.0.2 |
| AppleCSEmbeddedAudio | 550.3 | 840.26 | 740.41 |
| AppleEmbeddedAudio | 550.3 | 840.26 | 740.41 |
| AppleIISController | 140.1 | 440.2 | 340.1 |
| AppleARMIISAudio | 140.2 | 440.17 | 346.4 |
| IOAudio2Family | 1.0 | 1.0 | 1.0 |
| IOHIDFamily | 2.0.0 | 2.0.0 | 2.0.0 |
| IOMikeyBusFamily | 1.0.0 | 1.0.0 | 1.0.0 |
| kpi.bsd / iokit / libkern / mach | 21.6.0 | 24.6.0 | 23.6.0 |

Every dependency kext exists in the donor, and every donor version is
>= the version the Darwin 21 kext requires (the kernel's
`OSBundleLibraries` check is a minimum-version check). No
version-block at load time. Note AppleARMPlatform, IOAudio2Family,
IOHIDFamily and IOMikeyBusFamily have identical versions across
Darwin 21/23/24.

Discrepancy: the fixup report §4 lists IOAccessoryManager among
CS42L81Audio's dependencies. The prelink `OSBundleLibraries` for that
kext contains no IOAccessoryManager (12 entries, listed above). The
IOAccessoryManager claim is wrong (or from a different source) — flag
for correction in the fixup report.

### 2.3 External symbols — all resolve by name in Darwin 24

Method: `kext_imports.py` extracts each target kext from the N112 KC
(inner Mach-O at `_PrelinkExecutableLoadAddr`, as kctool does) and
collects external symbols via (a) 8-byte pointers in `__DATA` /
`__DATA_CONST` resolved through the N112 KC `LC_SYMTAB` addr→name map,
and (b) BL targets in `__TEXT_EXEC`. Symtab parse: N112 5,647 /
donor 6,116 / kc17 6,056 defined symbols (note: an earlier
`N_SECT` filter of 0x02 `N_ABS` instead of 0x0e `N_SECT` parsed 0
symbols; fixed).

| Kext | Distinct external symbols | Missing from donor symtab | Missing from kc17 symtab | BL imports |
|---|---|---|---|---|
| CS42L81Audio | 205 | 0 | 0 | 0 (all external calls go through `__stubs`/`__got`) |
| CS35L19Amp | 190 | 0 | 0 | 0 |

No KPI/IOKit symbol the two kexts need has vanished or been renamed in
Darwin 24 — at name level, the port is clean.

### 2.4 Unmapped pointers — the actual blocker

Not every external pointer resolves to a symbol name. Pointers in the
kexts' `__DATA` / `__DATA_CONST` that point outside the kext itself:

| Kext | External ptrs | Resolved pointers by name | Unmapped |
|---|---|---|---|
| CS42L81Audio | 2,112 | 1,221 | 891 |
| CS35L19Amp | 388 | 191 | 197 |

Unmapped pointers by target KC segment:

| Target | CS42L81Audio | CS35L19Amp |
|---|---|---|
| `__PLK_TEXT_EXEC` (other kexts' code, symbol-less address) | 848 | 186 |
| not a kernel address (non-pointer constants, e.g. `0x100000cfeedfacf`, `0xb00000000`) | 29 | 8 |
| `__PRELINK_DATA` | 8 | 2 |
| `__PLK_DATA_CONST` | 6 | 1 |

Unmapped pointers by source section:

| Source section | CS42L81Audio | CS35L19Amp |
|---|---|---|
| `__DATA_CONST __const` (vtable entries / const tables) | 819 | 165 |
| `__DATA_CONST __got` (stub targets) | 43 | 24 |
| `__DATA __common` | 22 | 7 |
| `__DATA_CONST __kalloc_type` | 7 | 1 |

The 848 / 186 pointers into `__PLK_TEXT_EXEC` at addresses with no
symbol are pointers into dependency kexts' code at mid-function or
stripped-local-function addresses. They cannot be resolved by name —
in either the source or the receiver — so they need content-based
resolution: vtable alignment (align the table, translate slot-by-slot)
or function matching (find the same function in the Darwin 24
dependency kext by its bytes).

That is exactly the machinery the fixup report measured as incomplete:
two-phase vtable alignment resolved 90 values in verification A but
left 102 unresolved (28 "code, never in dep data", 44 "code, no
consistent alignment", 18 data `__DATA_CONST`, 12 data `__DATA` zero
region); bigram+size+prologue function matching measured 24/138
correct — not usable as-is. The audio kexts would ADD ~1,088 more unmapped pointers (of which 1,034 are `__PLK_TEXT_EXEC` code pointers) on top of the existing 102 (A) / 42 (B).

Counting correction from the fixup work: the old "310 lines, 19 are
fixup_instructions (ADRP)" was wrong — all 310 were KASLR slot
failures; ADRP/ADR/branch failures were 0 in A and B.

### 2.5 Verdicts — audio kexts

- **CS42L81Audio: feasible in principle, NOT feasible with kctool
  as-is.** Segment layout passes (5 segs, empty `__LINKEDIT`);
  all 12 dependencies exist in the donor at satisfying versions;
  all 205 external symbols exist in Darwin 24 by name. Blocker:
  891 unmapped pointers, of which ~848 need content-based
  (vtable-alignment / function-matching) resolution, and that
  machinery is the same one that left 102 pointers unresolved in
  verification A. Porting this kext adds ~900 pointers of fixup load
  — about 8.7× A's remaining 102 unresolved pointers — with no new method in hand.
- **CS35L19Amp: same verdict, smaller load.** Same clean
  name-level picture (190 symbols, 0 missing), 197 unmapped
  pointers (~186 code pointers). If the fixup machinery is ever
  finished for the 102, this kext rides on the same fix; it is not
  independently blockable.

Neither kext has a Darwin 22/23/24 source in the checked kernelcaches, so the Darwin 21 binary is
the only supply. That is a version risk (Darwin 21 → 24, three major
releases), but the evidence above shows the risk is concentrated in
pointer fixup, not in missing symbols, missing dependencies, or segment
layout.

## 3. SPIN102 — verdict: no kext port needed at all

### 3.1 It is a plugin, not a standalone kext

`AppleMultitouchSPIN102`'s prelink dict (3,115 B) has NO
`_PrelinkExecutableLoadAddr`, NO `_PrelinkExecutableSize`, NO
`_PrelinkKmodInfo`. Its path in the prelink blob is
`Extensions/AppleMultitouchSPI.kext/PlugIns/AppleMultitouchSPIN102.kext`
— a plugin inside AppleMultitouchSPI.kext. A scan of N112
`__PRELINK_TEXT` finds 199 plausible inner Mach-O headers vs ~212
prelinked kexts, consistent with plugins (and a few others) sharing
their parent's executable. There is no separate SPIN102 executable to
port.

Discrepancy: the fixup report §4 lists SPIN102 `__TEXT_EXEC`
23,864 B. That figure could not be reproduced from the prelink info
(no load address, no size anywhere for this bundle ID); its
provenance is unverified — treat as wrong until shown otherwise.

### 3.2 The N1SPI class code already exists in the donor

SPIN102's IOClass is `AppleMultitouchN1SPI`, implemented in
AppleMultitouchSPI's executable. The string `AppleMultitouchN1SPI`
appears in AppleMultitouchSPI's `__cstring` in N112 (at vmaddr
0xfffffff0056337d9, inside AppleMultitouchSPI's `__TEXT`, load
0xfffffff00562f540) AND in the donor: two occurrences in the donor's
AppleMultitouchSPI `__TEXT` (vmaddr 0xfffffff00531e2d1 and
0xfffffff00531e2eb; donor AppleMultitouchSPI load
0xfffffff005319f40, `__TEXT` vmsize 0x4e0c), plus the mangled-name
fragment `SAppleMultitouchN1SPI` at 0xfffffff00582f45b. String counts outside `__PRELINK_INFO`
are identical in every kernelcache checked (N1SPI=3, mangled=1) —
including the donor. The N1SPI implementation is already in the
donor's AppleMultitouchSPI.

### 3.3 What is actually missing: the N102 personality only

The only N112-only occurrences are the 4th `AppleMultitouchN1SPI`
string and the 4 `AppleMultitouchSPIN102` strings, all in
`__PRELINK_INFO` (plist data), i.e. SPIN102's IOKit personality:
`AppleMultitouchSPI - C1,N102`, IOClass `AppleMultitouchN1SPI`,
provider `AppleARMSPIDevice`, with hardware-specific addresses
(`fll-mval`, `clk32-clock-enable-addr`, `fw-execute-addr`,
`cal-dl-addr`, etc.).

**Verdict: no Darwin 21 binary is involved at all.** Touch support is
a plist/personalities addition to the donor's AppleMultitouchSPI —
add the N102 personality (with its N112 hardware addresses) to the
donor kext's `IOKitPersonalities`. That is the highest-feasibility
item of the three. Caveat (unverified): whether the N102
personality's register addresses work as-is against the donor driver's
code paths — the addresses are N112 hardware registers, and the
driver reads them from the personality, so in principle yes, but no
device test exists.

## 4. Summary table

| Kext | Best known source | Port feasibility |
|---|---|---|
| AppleCS42L81Audio | **Only Darwin 21** (N112 15.8.8, v550.3). No Darwin 22/23/24 source in any of 8 kernelcaches checked (6 candidates + kc17 + donor). | Feasible in principle, **not with kctool as-is**. Layout OK, deps OK, all 205 symbols exist in Darwin 24 — but 891 unmapped pointers (~848 code pointers) need the unfinished vtable-alignment / function-matching machinery. Adds ~900 fixup load on top of verification A's remaining 102. |
| AppleCS35L19Amp | **Only Darwin 21** (N112 15.8.8, v550.3). No Darwin 22/23/24 source. | Same verdict, smaller load: 197 unmapped pointers (~186 code pointers). Rides on the same fixup-machinery completion as the 102. |
| AppleMultitouchSPIN102 | **No binary source needed.** Plugin of AppleMultitouchSPI; N1SPI class code already in the donor's AppleMultitouchSPI. | **No kext port.** Only the N102 IOKit personality (hardware addresses) is missing — a plist addition to the donor's AppleMultitouchSPI. Highest feasibility of the three; device-unverified. |

## 5. What this changes

- The retracted "supplyしない" decision is replaced by: audio = port
  the Darwin 21 kexts once kctool's fixup machinery can handle the
  symbol-less code pointers (or accept the ~1,088-pointer load as the
  next fixup work item); touch = add the N102 personality, no binary
  port.
- The fixup report §4 needs two corrections (not made here — out of
  scope of this task, which edited only `kc-tool-equivalent.md`):
  the IOAccessoryManager dependency claim for CS42L81Audio, and the
  "4–5 segments / no scratch / needs code changes" claim, plus the
  SPIN102 23,864 B `__TEXT_EXEC` figure. The decision text in
  `kctool-fixup-report.md` §4 ("do NOT supply") is superseded by
  this document.
- kctool's remaining fixups (A 102 / B 42) stay the biggest blocker;
  the audio kexts add ~1,088 unmapped pointers, about 7.6× the combined A/B remaining count (102+42=144), if both are ported.
  If the fixup machinery proves fatal, the blaykoo-style old-kernel +
  shim fallback (user-approved as fallback only, 2026-12-28) is the
  alternative — it would also sidestep the audio-kext port, since the
  iOS 15 kernel already has all N112 drivers.

## 6. Scripts and artefacts

- `build/scratch/kext3-candidates/` — `range_fetch_kc.py`,
  `kc_inventory.py`, `check_one.sh`, `kext_imports.py`,
  `unmapped_breakdown.py`, `kext_imports_out.txt`, and per-candidate
  dirs (`ip8`, `ipx-16716`, `ipad7-1661`, `ipad6-17712`, `ipad7-177`,
  `se2-1862`), each with the `kernelcache.release.*` IMG4 and
  `kernelcache.decompressed`. `.gitignore` targets, not committed.
- Downloaded IPSWs were parsed as data only, never executed; no
  git/package-manager commands were run inside downloaded content.
  The tools used are the project's own pre-existing ones
  (`tools/lzfse-src`, `tools/kc-tool`).

## DeepSeek review (2026-12-29, direct OpenRouter, paid; part B only)

- Reviewer: `deepseek/deepseek-v4.1-flash-1214` via direct OpenRouter call
  (runner `~/workspace/run-openrouter-review.py`, max_tokens 16000, cost
  $0.00360). The model could NOT access the repo or files: it reviewed from
  the document text pasted into the prompt (part B = §2.4–§6 only).
  Full text: `~/workspace/ipod18-review-deepseek-kexts-b.md`.
  Part A (§1–§2.3) is still unreviewed by DeepSeek (see below).
- Verdict: **NEEDS FIXES**.
- Verified findings (checked against the real doc by Muse after the review):
  1. 891 / 197 counts are arithmetically consistent: 1,221+891=2,112;
     191+197=388; target breakdown 848+29+8+6=891 and 186+8+2+1=197;
     source breakdown 819+43+22+7=891 and 165+24+7+1=197. OK.
  2. §5 "roughly double" is WRONG (L320): audio kexts add 891+197=1,088
     unmapped pointers; 1,088/(102+42)=~7.6×, 1,088/102=~10.7×. That is
     roughly an order of magnitude, not a doubling. Fix the sentence.
  3. "1,088 of the same class" (L212-213) is ambiguous: 1,088 is ALL
     unmapped pointers; the `__PLK_TEXT_EXEC` code-pointer subset is
     848+186=1,034. Say "1,088 unmapped pointers (of which 1,034 are code
     pointers)" instead of "of the same class".
  4. SPIN102 string-count contradiction (L61, L273, L279): "counts are
     identical in every kernelcache checked (N1SPI=3, mangled=1)" cannot
     coexist with "the only N112-only occurrences are the 4th
     `AppleMultitouchN1SPI` string". Fix: counts OUTSIDE `__PRELINK_INFO`
     are identical; N112 has an additional 4th occurrence inside
     `__PRELINK_INFO` (if that is the true accounting — needs local check).
  5. "8 kernelcaches" (L301) vs §6 listing 6 per-candidate dirs (L331-332):
     the doc does not identify the eight in one place. Likely accounting
     (Muse inference, not doc-verified): 6 candidates + donor + kc17 = 8.
     Clarify by listing all eight explicitly.
  6. "Resolved by name" column heading (L176) is ambiguous: 1,221 is a
     pointer count, while §2.5 says 205 external symbols. Rename to
     "Resolved pointers by name".
  7. §2.5 "roughly the same order" wording: 891 vs 102 is ~8.7×; say
     "about 8.7× A's remaining 102" instead.
  8. SPIN102 plist-only claim is logically coherent as a hypothesis (a
     codeless plugin can carry personalities implemented by another kext),
     but the underlying prelink/string facts are UNVERIFIED here.
- Unverified (separate): all file/binary counts, segment/dependency/symbol
  claims, the "no Darwin 22/23/24 source" claim, SPIN102 prelink-dict
  fields and addresses, N102 personality contents, §6 artefact claims.
- Fixes to apply: items 2, 3, 4, 5, 6, 7 above.

## DeepSeek review (2026-12-29, direct OpenRouter, paid; part A)

- Reviewer: `deepseek/deepseek-v4.1-flash-1214` via direct OpenRouter call
  (runner `~/workspace/run-openrouter-review.py`, max_tokens 16000, cost
  $0.00194; succeeded on the 3rd attempt — two earlier attempts produced
  empty text despite ~12,000 reasoning tokens). The model could NOT access
  the repo or files: it reviewed from the document text pasted into the
  prompt (part A = §1–§2.3 only). Full text:
  `~/workspace/ipod18-review-deepseek-kexts-a.md`.
- Verdict: **NEEDS FIXES**.
- Verified findings (checked against the real doc by Muse after the review):
  1. Candidate-count wording is inconsistent (L16 + table): "Checked 8
     other kernelcaches (plus the N112 baseline, kc17 and the donor)"
     but the table has 8 rows TOTAL including kc17 and Donor — i.e. 6
     other + kc17 + donor = 8. Fix to "Checked 6 other kernelcaches
     (plus kc17 and the donor, already known negative)" or list 8 others.
     This also resolves the "8 vs 6 dirs" question from the part-B review:
     8 = 6 candidates + kc17 + donor.
  2. Hash table cell is not a SHA-256 (L24-26): the "KC decompressed
     SHA-256" column for iPhone 8 contains "(decompressed 51,019,804 B)",
     a byte count. The table also has only 6 rows — kc17 and donor hashes
     are absent; say so if intentional, or add them.
  3. "all 8 of those" is arithmetically wrong (L60-62): N112-only
     occurrences are 1 N1SPI (the 4th) + 4 SPIN102 = 5, not 8. "All 8"
     would be 4 N1SPI + 4 SPIN102, which includes the 3 shared N1SPI
     occurrences. Fix to "all 5 of those" (or clarify the count).
  4. "No Darwin 22/23/24 source" is overbroad as stated in §1: the pasted
     table only supports "absent from the checked kernelcaches". The
     summary-row version (L301, "in any of 8 kernelcaches checked") is
     properly scoped; add the same qualifier to the §1 statement.
  5. "wrong on both counts" is imprecise (L103): "4–5 segments" includes
     5, so it is not strictly false; the real error is the inference that
     code changes are required. Rephrase the rebuttal accordingly.
  6. IOAccessoryManager discrepancy verified from the doc's own text
     (L146-149): the fixup report lists it among CS42L81Audio's
     dependencies, but the kext's 12-entry `OSBundleLibraries` contains
     no IOAccessoryManager.
  7. Segment/dependency arithmetic holds: 36,684+720=37,404;
     16,300+600=16,900; 608+18,712+448=19,768, leaving 32 B for
     `__mod_init_func`+`__mod_term_func` within the stated 19,800 B.
     Dependency counts match (12 and 10 names). OK.
  8. iPhone 7 never received iOS 16 — well-established. The exact maximum
     "15.8.8" is unverified from the paste (recorded as such).
- Unverified (separate): all segment layouts, sizes, `__LINKEDIT`
  emptiness, `scratch` presence, dependency versions, symbol counts
  (205/190, 0 missing), string-count table values and `__PRELINK_INFO`
  locations, hashes, kext counts, xnu versions, build numbers.
- Fixes to apply: items 1, 2, 3, 4, 5 above.
