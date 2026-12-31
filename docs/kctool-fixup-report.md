# kctool fixup report — cross-version fixup resolution, missing kexts, LZSS + im4p

Date: 2026-12-28. Workstream 2 of the iPod touch 7 (N112AP / iPod9,1, A10, 2 GB)
iOS 18 port. VM-only work; no device connection, no wipe/restore/erase.
Code: `tools/kc-tool/kctool.c` (2,051 → 2,448 lines in 0c451f0; 2,506 lines after the 2026-12-29 review fixes). Committed (see §7).

## 1. Results — before / after

| Verification | Before (2026-12-28 baseline) | After (this work) | Resolved |
|---|---|---|---|
| A — iPhone 7 repro, 13 targets, 241 kexts | 192 unique unresolved, 310 lines | **105 unique unresolved, 178 lines** | 87 values, 132 slot occurrences (vs baseline) |
| B — N112, stock+10, 238 kexts | 53 unique unresolved, 71 lines | **30 unique unresolved, 46 lines** | 23 values, 25 slot occurrences (vs baseline) |

Kext counts are unchanged (A: 241, B: 238); the in-memory verification still passes for both outputs ("Verification passed"). Clean mode (no `KCTOOL_ALLOW_UNRESOLVED`) still refuses output: exit 1, no file written, `Phase 2 left 178 fixups unresolved; refusing output`.

Update 2026-12-29 (Antigravity review fixes, `tools/kc-tool/kctool.c` 2,448 → 2,506 lines): the STR x fix resolved 11 values in phase 1 in both A and B (the 12 `__DATA` zero-region values, §3). The stricter vtable rules cost A 21 values (20 referenced from CS42L71Audio — an iPhone 7-only kext, not in the N112 target set — plus 1 AppleHIDTransportUART extrapolation) and gained 7, for a net 102 → 105 unique (126 → 178 lines). B lost nothing and improved 42 → 30 unique (58 → 46 lines). The A occurrence count grew because the 20 CS42L71Audio values carry 4 slots each (17 values × 4 slots = 68 of the 178 lines).

### Exact commands (run from `build/scratch/`)

```sh
# build
cc -O2 -Wall -Wextra -Werror tools/kc-tool/kctool.c -o build/scratch/kctool   # clean, -Werror

# verification A (13 targets), post-fix run 2026-12-29
KCTOOL_ALLOW_UNRESOLVED=1 ./kctool ../../build/kernelcache/kernelcache.decompressed \
    kc17.im4p.decompressed verify-a7 ../../tools/kc-tool/targets-13.txt
# -> runA7.log; "Phase 2: 299 deferred fixups retried, 121 resolved, 178 still unresolved"
# -> verify-a7, 49,487,872 B, sha256 8fbc89caf2d875f3583075d845da863c383b81a0a5b3ac02648f37028140a0c0

# verification B (10 targets, targets-n112.txt)
KCTOOL_ALLOW_UNRESOLVED=1 ./kctool ../../build/kernelcache/kernelcache.decompressed \
    kc17.im4p.decompressed verify-b6 ../../tools/kc-tool/targets-n112.txt
# -> runB6.log; "Phase 2: 60 deferred fixups retried, 14 resolved, 46 still unresolved"
# -> verify-b6, 49,049,600 B, sha256 1e34c652878a911cb82bd9b9d4a9eb913e776be73b5d34328e37dbccf45a3dfa

# clean mode (no KCTOOL_ALLOW_UNRESOLVED): exit 1, no output file
./kctool ../../build/kernelcache/kernelcache.decompressed \
    kc17.im4p.decompressed verify-a7-clean ../../tools/kc-tool/targets-13.txt
# -> runA7clean.log; exit 1, no file written
```

### Counting correction (baseline)

The baseline was previously reported as "310 UNRESOLVED lines, 19 during
fixup_instructions (ADRP)". Both parts were wrong, for the same reason:
stdout is block-buffered when redirected to a file while stderr is
unbuffered, so `UNRESOLVED` (stderr) lines land in the log at arbitrary
positions relative to the stdout progress lines, and 12 of them merged onto
other lines. Counting occurrences with `grep -o "UNRESOLVED [0-9a-f]*"`:
runA3.log has **310 occurrences / 192 unique** (not 298 line-starts), and
all 310 are KASLR pointer-slot failures — **zero** ADRP/ADR/branch
instruction failures occurred in A or B. The 'ADRP-phase' attribution was a buffering artifact, not instruction failures. (The specific count '19' has no surviving source in the repo and is unconfirmed; 12 merged UNRESOLVED lines were verified, all merged onto `Private binding` lines, not `Relocated`/`ADRP` lines.) The instruction-deferral code
added in §2 exists and is correct, but was unexercised in A and B
(`Phase 2 kinds: slots 184/310, ADRP 0/0, ADR 0/0, branch 0/0`).

## 2. What was fixed and how — vtable alignment, two-phase

### Why inline alignment failed

The first C port of the vtable-alignment method ran `match_vtable` inline, during the graft loop, with anchors resolved fresh via bindings cache + `named_symbol` + `match_code`. It resolved 8 baseline values (184 unique remained) plus 1 value (`0xfffffff007b26a98`) that was not even in the baseline unresolved set — `match_vtable` running before the exact `in_data` checks hijacked it (fixed 2026-12-29 by moving `match_vtable` after the exact checks). Root cause (partly): fresh resolution produces *dense* anchor sets (e.g. 191/200 slots in one AppleEmbeddedAudio run), mostly generic kernel named symbols that occur in many dst tables. Dense anchors make local interpolation succeed in many repetitive dst runs, whose candidates disagree, so the cross-run agreement check rejects the value. The Python prototype's anchors were *sparse* — only the 803 bindings the tool itself had established during normal processing (named / match_code / match_function resolutions of values it actually needed). Sparsity is the filter. But dense anchors are not the whole story: 6 of the 6 baseline values that inline runA4 resolved and phase-2 runA5 dropped match `ground_truth.json` — the sparse-cache phase 2 threw away 6 valid hits without noting the trade-off. (1 of the 6, `0xfffffff005e06ed8`, is recovered in the post-fix run via vtable alignment.)

### The fix: defer vtable alignment to phase 2

`kctool.c` now runs in two phases:

- **Phase 1 (graft loop):** `match_vtable` is disabled (`g_vtable_enabled`
  is false). `translate()` failures are *deferred*, not aborted on:
  `g_defer_unresolved` is set, the failing slot/instruction is recorded in
  a `struct deferred_fix` list (kind 0 = KASLR pointer slot, 1 = ADRP pair,
  2 = ADR, 3 = B/BL/CBZ/TBZ), a 0 / the original instruction words are
  written as placeholders, and processing continues. `vt_anchor` now
  resolves **only from the bindings cache** — no fresh `named_symbol` /
  `match_code` (those were the source of the dense-anchor failure).
- **Phase 2 (after the graft loop):** `retry_deferred()` enables
  `match_vtable` and retries every deferred fixup through `resolve_private`
  (named → match_code → match_function → match_vtable) with the *complete*
  bindings cache. A retry that succeeds caches a binding, so later retries
  see it as an anchor (cascading). Resolved KASLR slots are patched in the
  output buffer; resolved ADRP/ADR/branch instructions are re-encoded from
  the verbatim original words. Leftovers: clean mode exits 1 refusing
  output; diagnostic mode prints `UNRESOLVED` lines for them and keeps the
  (invalid) output for counting.

### The alignment method (ported from the Python prototype `vtalign5.py`)

For a src value `v` pointing into a dependency kext: find the dep
`__DATA_CONST`/`__DATA` run containing `v` (maximal spans of kernel
pointers, allowing ≤2 consecutive zero words, minimum 8 words). Anchors are
run slots resolvable by identity (the bindings cache). Require ≥3 anchors;
find the dst run holding the anchor dst values in increasing order;
interpolate between the nearest before/after anchors, requiring identical
anchor gaps on both sides; collect candidates across all (src run, dst run)
pairs and require all to agree on one dst value, else unresolved. Two
cases: `v` is a slot in a src run → the answer is the dst slot's *value*
(code pointer); `v` is an *address* inside a src run → the answer is the
dst run's *address* at the interpolated index (data-table entry).

### Verification of the fix — correctness, not just count

- The C implementation reproduced the Python prototype **exactly** at the v5 stage: all 90 prototype values resolved, 0 missed, 0 extra. All **184 resolved slots in `verify-a4` hold exactly the prototype-verified values (0 mismatches)**. After the 2026-12-29 review fixes the C code **deliberately diverges** from the prototype: duplicate dst anchor positions are rejected (`<=`), unbracketed extrapolation is gated to ≤ 8 slots, and `match_vtable` runs after the exact `in_data` checks. The post-fix run resolves 76 values by vtable alignment in A: 62 of the prototype's 90 kept with identical dst, 27 dropped by the stricter rules, 14 new (anchor-rebuild + fixed-point phase 2 + ordering); 6 of the 27 dropped were recovered via exact (non-vtable) paths.
- Against relative-offset ground truth (`build/scratch/ground_truth.json`, prebuilt kernelcache as truth): **`__DATA_CONST` matches are 30/30 unique (81/81 slots), 0 mismatches** — not 92/92: 92 is the total baseline-unresolved count in `__DATA_CONST`, not the resolved count. The other 60 unique values / 103 slots resolved are in `scratch` (11 match, 33 mismatch due to slot shift, 16 ambiguous under relative-offset `ground_truth.json`). `verify_vt5.py`'s '87 correct, 0 wrong, 3 unknown of 90' is circular (it checks anchor interpolation using anchor interpolation with the same `known` bindings and weaker rules), so it is not independent evidence; a direct `prebuilt.im4p.decompressed` verifier has not been built yet.
- B (post-fix): 14 resolved in phase 2 (11 by vtable alignment — 7 of them in the prototype's 90, 4 new from anchor-rebuild/fixed-point/ordering — and 3 via exact paths). B's remaining 30 values are all outside the prototype's 90 (i.e. the hard classes below) — B's smaller gain is because fewer grafted kexts mean fewer bindings and therefore fewer anchors, not a different failure mode.

### Rejected variants (measured in Python, not implemented in C)

- `vtalign6` (global interpolation across dst runs): 109 aligned, **5 wrong**
  (including overriding a correct v5 answer).
- `vtalign7` (best-run by anchor count + dense named anchors): 45 aligned,
  **8 wrong**.
- `vtalign8` (specificity filter: anchor dst value in ≤3 dst runs):
  66 aligned, **3 wrong**.
- Bigram+size+prologue function matching (`multi_proto.py`, the Super VL review suggestion): 138 computed, only **21 correct, 94 wrong, 23 ambiguous** (recomputed against `ground_truth.json` 2026-12-29; ambiguous = multi-valued or missing ground-truth entry) — wrong bindings are worse than unresolved, so this was not implemented in C.
- `min_anchors=2`: same 49 as the 3-anchor version at the v3 stage — the
  bottleneck is not anchor count.

The prototype series (v3: 49/49 correct; v4: 81/81; v5: 90 aligned, 87
correct, 0 wrong, 3 unknown) is in `build/scratch/vtalign*.py` /
`verify_vt*.py` with JSON outputs.

## 3. What remains — the 105 unresolved values in A (post-fix, 2026-12-29)

| Class | Count | What it is | Why vtable alignment cannot fix it |
|---|---|---|---|
| Code, never in dep data | 28 | Point into dep `__TEXT_EXEC` but never appear in any dep `__DATA`/`__DATA_CONST` table | No table to align against |
| Code, no consistent alignment | 61 | In dep tables, but no dst run contains the anchors in order with agreeing candidates | Tables changed shape too much across versions (or the value sits in a divergent run, e.g. the two CS35L26Amp scratch runs that legitimately diverge in dst). Was 44; +20 from the stricter vtable rules (duplicate-anchor rejection, ≤ 8-slot extrapolation gate), −3 recovered via anchor-rebuild / fixed-point / ordering |
| Data, `__DATA_CONST` | 15 | Point into dep `__DATA_CONST` data tables | Same alignment failure as above, on data tables. Was 18; −4 recovered, +1 (IOMikeyBusFamily `__DATA_CONST` offset 1056, referenced from CS42L71Audio) |
| Data, `__DATA` zero region | 1 | 1 × AppleARMPlatform `__DATA` offset 4280 (`0xfffffff007ad65b8`, referenced from AppleD2333PMU) | Content matching is impossible (all zeros); the ADRP-xref path resolved the other 11 (see below) |

By dep owner, the remaining 105 are concentrated in IOMikeyBusFamily (20), AppleEmbeddedAudio (20), AppleHIDTransport (16), IOHIDFamily (10), IOAccessoryManager (10). Resolved vs baseline: 87 values split as 64 code + 12 data-`__DATA_CONST` + 11 data-`__DATA`.

2026-12-29 STR x fix: all 12 zero-region values have an adjacent (+1 insn) ADRP + STR x xref in the dep `__TEXT_EXEC` — the 'no ADRP xref exists in the donor' claim was wrong; `pagepair()`/`pair_target()` had omitted the STR x opcode (`0xf9000000`). 11 of 12 now resolve in phase 1 via the ADRP-xref path (dst values `0xfffffff007b8a4f8` + 8 per slot, +0x50 for the 4272 offset; DialogPMU `0xfffffff007c23cd8` → `0xfffffff007cd6b18`). The 1 remaining value, `0xfffffff007ad65b8` (offset 4280), has its src xref (ADRP at `0xfffffff005a6bad4`) and its dst-side pair (ADRP at `0xfffffff005963b80` → `0xfffffff007b8a590`) both confirmed present — the failure is in `match_code`'s mapping of the src ADRP address (the other two ADRPs in the same function, `0xfffffff005a6b958` and `0xfffffff005a6bac0`, map fine). Exact cause within `match_code` unconfirmed.

Note on scratch ground truth: prebuilt scratch runs shift by 8 bytes per
inserted slot, so relative-offset truth is unreliable for scratch slots;
verification there used anchor-interpolated truth (align runs via known
bindings), not relative offset.

## 4. The 3 missing kexts — decision: do NOT supply

Confirmed present in N112 15.8.8 only (extracted `kernelcache.release.n112`
from `ipsw/iPodtouch_7_15.8.8_19H422_Restore.ipsw`; payload sliced at the
`bvx2` magic, decompressed with the lzfse CLI;
`build/scratch/n112-1588/kernelcache.decompressed`, 42,418,204 B, Darwin
21.6.0, xnu-8020.241.44, 212 kexts). Confirmed **absent** from kc17 (244
kexts), which has the iPhone 7 variants instead (CS42L71Audio, CS35L26Amp,
AppleMultitouchSPI). No 17-port intermediate exists for these three
N112-specific drivers.

| Kext | Version | `__TEXT_EXEC` | Dependencies |
|---|---|---|---|
| `com.apple.driver.AppleCS42L81Audio` | 550.3 | 37,404 B | KPI + IOAccessoryManager, IOHIDFamily, AppleARMPlatform |
| `com.apple.driver.AppleCS35L19Amp` | 550.3 | 16,900 B | KPI + AppleARMPlatform |
| `com.apple.driver.AppleMultitouchSPIN102` | 1 | 23,864 B | KPI-only; IOKit personality `AppleMultitouchSPI - C1,N102`, IOClass `AppleMultitouchN1SPI`, provider `AppleARMSPIDevice` |

**Decision: do not supply them.** There is no defensible source: the only
copies are Darwin 21 binaries, and grafting a Darwin 21 kext into a Darwin
24 kernelcache violates the project's own rule and the task instruction
(never silently fake a kext; never port a Darwin 21 kext into Darwin 24
without stating the risk). The 15.8.8 kexts also have 4–5 segments and no
`scratch`, while kctool requires exactly 5 segments, so grafting them
would need code changes on top of the version risk.

**Consequences if booted without them:**

- No CS42L81Audio / CS35L19Amp → no audio codec or speaker amp → **no
  sound output and no mic path through the codec**. The transport pieces
  (IOBorealisOwl, AD81006, VirtualMCA) are present but have no analog path.
- No AppleMultitouchSPIN102 → **no touchscreen input**.
- Display (PinotLCD / ChestnutDisplayPMU), PMU/charging, haptics and
  proximity are present, so boot to the SpringBoard / activation screen
  with SSH reachability remains plausible — but the device would be
  unusable as a handheld (no touch, no audio).

Future paths (out of scope for this workstream): a careful hand-validated
Darwin 21→24 port of the three drivers, or a clean reimplementation.
AppleIDV status remains undetermined (see prior docs).

## 5. LZSS compression + signed im4p

### LZSS — works

`img4tool --compression complzss` (not `lzss`) creates a valid im4p;
round-trip verified byte-identical. The prior doc claim that LZSS failed
(`unknown compression=lzss`) was just the wrong argument string. The
prebuilt kc18 im4p is also `complzss`, so this matches the real kc_tool
output format.

```sh
IMG=../../tools/img4tool-src/img4tool/img4tool   # version 0.0_230-126199b4e25d93949649f4d9a82c8526b2fa372e-RELEASE, "Features: bvx2: no"
$IMG -c verify-a4.im4p -t krnl --compression complzss verify-a4
# -> verify-a4.im4p, 23,686,580 B, sha256 784c7d548b2cebff4ef8d0f6d67037a2e38888d7505f7b2811c040dfc6695801
$IMG -e -o verify-a4.rt verify-a4.im4p && cmp verify-a4 verify-a4.rt   # ROUNDTRIP-OK
$IMG -c verify-b4.im4p -t krnl --compression complzss verify-b4
# -> verify-b4.im4p, 23,490,399 B, sha256 0eda4a2e62e3f9e311047fb042adc64233e524a7c1032111dff9d9a97a198452
$IMG -e -o verify-b4.rt verify-b4.im4p && cmp verify-b4 verify-b4.rt   # ROUNDTRIP-OK
```

### bvx2 — unavailable in this environment (correction)

The current img4tool binary is built **without** bvx2 support
(`Features: bvx2: no`); compress and decompress both fail with
"img4tool was build without bvx2 support". The existing
`build/scratch/verify-a.im4p` / `verify-b.im4p` (2026-12-20) parse as bvx2,
so they were made with a different (bvx2-capable) build; the doc's bvx2
round-trip claim cannot be re-verified with the current binary.
`docs/kc-tool-equivalent.md` still says LZSS failed and bvx2 succeeded —
that passage is now inverted and should be corrected to: LZSS
(`complzss`) works and is round-trip verified; bvx2 is unavailable with
the current img4tool build. (Not edited here; the correction is recorded
in this report.)

### Signed im4p — not producible on the VM (stated plainly)

The im4p files above are **unsigned** (no im4m, no KBAG — `img4tool -i`
reports "IM4P does not contain KBAG values"). No valid Apple signature can
be produced on the VM: there is no Apple key, and img4tool's `-s/--shsh`
option only *attaches an existing* SHSH blob (it accepted `/dev/null`
without complaint — it signs nothing); `-v/--verify` refuses IM4P files
("Verify does not make sense on IM4P file!"). A self-signed or fabricated
im4m would be rejected by the bootchain. The project's actual boot path is
the one already documented: palera1n/checkm8 + PongoOS signature bypass,
with the im4p wrapped in the own-device IM4M at install time (the iPhone 7
project's `run.tool`); the im4p itself is unencrypted and unsigned, and
installation wraps it. What remains unverified without the device: whether
the bypass accepts this particular unsigned complzss im4p, and the whole
install-time wrapping flow.

## 6. What still blocks a bootable kernelcache

1. **105 unresolved fixup pointers in A (178 slots), 30 in B (46 slots).** The diagnostic-mode outputs contain zeroed pointers and are invalid; clean mode refuses to produce output at all. The remaining classes (§3) need new methods: the 28 never-in-dep-data values need a different resolution source (function-level matching was measured at 21/138 correct — not usable as-is); the 1 remaining zero-region `__DATA` value (`0xfffffff007ad65b8`) needs `match_code` to map its src ADRP address; the 61 + 15 alignment failures need a more tolerant alignment that does not introduce wrong answers (the v6/v7/v8 attempts all did).
2. **3 missing kexts (§4): no audio, no touchscreen.** Boot to
   SpringBoard/SSH is plausible; handheld use is not.
3. **Unsigned im4p (§5):** boot depends on the checkm8/PongoOS bypass and
   install-time IM4M wrapping, both untested without the device.
4. **Out of scope for this workstream:** sep_racer / SEP firmware (not
   attempted, not contacted), DT v4 (separate workstream), AppleIDV status
   undetermined.

## 7. Files

- Modified: `tools/kc-tool/kctool.c` (2,506 lines after the 2026-12-29 review fixes; builds clean with `-Werror`). Debug: the `vt:` success line is kept; `KCTOOL_DEBUG_VT=1` additionally prints the phase-2 kind breakdown.
- Outputs: `build/scratch/verify-a7` (49,487,872 B, sha256 `8fbc89ca…`), `build/scratch/verify-b6` (49,049,600 B, sha256 `1e34c652…`); logs `runA7.log`, `runB6.log`, `runA7clean.log` (clean-mode refusal). Older outputs `verify-a4`/`verify-b4` and logs `runA5.log`/`runB5.log`/`runA6.log`/`runAclean.log` are kept for comparison.
- Prototypes and ground truth (unchanged from the investigation):
  `build/scratch/vtalign*.py`, `verify_vt*.py`, `vtalign5.json`,
  `ground_truth.json`, `slot_info.json`, `unres_classify.json`.
- 15.8.8 donor extraction: `build/scratch/n112-1588/`.
- Committed (see git log); nothing pushed.

---

## Antigravity review (2026-12-29)

Review run with `agy --dangerously-skip-permissions --mode plan --print` (original prompt, before the full-access / anti-hallucination instructions were added). Full raw output: `logs/agy-review-kctool-fixup.log` (14,140 B).

**Verdict: NEEDS FIXES.**

Findings verified by the operator against the actual files (confirmed):
- `pagepair()` / `pair_target()` (`tools/kc-tool/kctool.c` L541–548) handle only `ADD` (`0x91000000`) and `LDR x` (`0xf9400000`) — `STR x` (`0xf9000000`) is omitted. The report's claim that "no ADRP xref exists in the donor" for the 12 `__DATA` zero-region values is therefore wrong as stated; the xrefs were missed by a missing opcode, not absent.
- `vt_build_anchors()` stale cache (`kctool.c` L965–966: `if (r->anchors_built) return; r->anchors_built = true;`) — Phase 2 bindings cached later are never seen as anchors by already-visited runs, breaking the claimed cascading.
- Duplicate dst anchor positions accepted (`kctool.c`: ordering check is `<`, not `<=`).
- Unbracketed extrapolation in `match_vtable()` with no gap/distance check.
- `resolve_private()` calls `match_vtable()` before the exact `in_data` ADRP-xref / metaclass / vtable-header checks (`kctool.c` L1093).
- Report §"92/92 unambiguous `__DATA_CONST` matches" (L115–116) is wrong as stated: 92 is the total baseline-unresolved count in `__DATA_CONST`, not the resolved count.
- Report L5 metadata stale: actual line diff is 2,051 → 2,448 (verified via `git show 0c451f0^`), and `kctool.c` + both docs were already committed in `0c451f0` despite the "Do not commit" note.
- Verification counts themselves are credible: `runA3.log` 310 UNRESOLVED lines, `runA5.log` 126 (verified by grep).

Findings NOT independently re-verified by the operator (recorded as unconfirmed, not as fact):
- The 12 individual ADRP+STR xrefs in the donor (mechanism confirmed, individual xrefs not re-checked). — UPDATE 2026-12-29: confirmed. All 12 src xrefs exist (spot-checked: ADRP at `0xfffffff005a6b958` → `0xfffffff007ad6520`, `0xfffffff005a6bac0` → `0xfffffff007ad65b0`, `0xfffffff005a6bad4` → `0xfffffff007ad65b8`, all ADRP + STR x); 11 of 12 resolve in the post-fix run, which confirms the remaining xrefs functionally.
- `verify_vt5.py` circularity details (documented in §2, verifier not yet replaced), "20 of 90 resolved values from duplicate-anchor runs", "5 of 90 rely on extrapolation", and the `0xfffffff007b26a98` hijack claim. — UPDATE 2026-12-29: `multi_proto.py` 21/94/23 recomputation CONFIRMED (recomputed from `multi_computed.json` vs `ground_truth.json`). The runA4 analysis (8 baseline + 1 shadowed `0xfffffff007b26a98`; 6 dropped values all matching ground truth) CONFIRMED from `runA4.log`/`runA5.log`/`ground_truth.json`. The duplicate-anchor and extrapolation counts are consistent with the post-fix result (20 values lost when `<=` was applied, all referenced from CS42L71Audio; the dist=12 extrapolation `0xfffffff005e402f8` is now unresolved) but were not re-derived value-by-value.

Required fixes per the review: add `STR x` to `pagepair()`/`pair_target()`/`build_dep_images()` and re-test the 12 `__DATA` zero-region pointers; fix `vt_build_anchors()` stale caching; move `match_vtable()` after exact `in_data` checks; reject duplicate dst anchor positions; bound/gate unbracketed extrapolation; fix `retry_deferred()` `kind == 3` handling and diagnostics; correct the report (92/92 → 30/30 unique, remove the "no ADRP xref" claim, fix `runA4` analysis, line count, commit status).

### Fixes applied (2026-12-29)

- `STR x` added to `pagepair()`/`pair_target()` (`kctool.c` L541–553; `build_dep_images()` picks it up via `pagepair()`); 11 of the 12 `__DATA` zero-region values now resolve in phase 1; the 12th (`0xfffffff007ad65b8`) has both xrefs present and fails in `match_code` (cause unconfirmed).
- `vt_build_anchors()` rebuilds when `nbindings` grows; phase 2 runs to a fixed point.
- `match_vtable()` moved after the exact `in_data` checks in `resolve_private()`; duplicate dst anchor positions rejected (`<=`); unbracketed extrapolation gated to ≤ 8 slots (deliberate divergence from the v5 prototype, which had no bound).
- `retry_deferred()` kind == 3 range-checked before `encode_delta` (no more hard `exit(1)`); diagnostic message in `main()` now distinguishes slot substitution from kept instructions.
- New counts: A 105 unique / 178 lines (was 102/126), B 30 unique / 46 lines (was 42/58). The A regression is confined to CS42L71Audio (iPhone 7-only, not an N112 target) + 1 UART extrapolation.
- Report corrections applied: 92/92 → 30/30 unique (81/81 slots); 'no ADRP xref' claim removed; runA4 analysis fixed (8 baseline + 1 shadowed; 6 valid hits dropped by runA5); multi_proto 24/114 → 21/94/23; line count 2,028 → 2,051 → 2,506; commit status updated.
- NOT done (review items left open): replace `verify_vt5.py` with a direct `prebuilt.im4p.decompressed` verifier (circularity documented, not fixed); `build_vt_runs()` backing bounds check; hoist the inner-loop `malloc`/`free` in `match_vtable()`; replace scalar `g_skip_consumer`; flush `stdout` before `stderr`.

---

## Fixup continuation (2027-01-01) — vtable LIS repair

Work done overnight 2026-12-31 → 2027-01-01, VM-only. Baseline re-verified
byte-identically first (`verify-a8` == `verify-a7` SHA-256
`8fbc89ca…`, `verify-b7` == `verify-b6` `1e34c652…`; A 105 unique / 178
lines, B 30 unique / 46 lines; logs `runA8.log`, `runB7.log`).

### A reliable oracle: `truth_v2.py` (KASLR-slot truth)

`build/scratch/truth_v2.py` maps every KASLR slot (382,069 in kc17) to its
(kext, seg, off), reads the prebuilt word AND the kctool word at the same
slot, and aggregates per target set. Results: A 12,474 target slots
(8,695 agree, 178 unresolved, 3,395 disagree, 206 prebuilt-zero); B 7,318
slots (5,795 agree, 46 unresolved, 1,272 disagree, 205 prebuilt-zero).
The disagreements are placement artifacts, not kctool errors: dep kexts sit
at identical addresses in donor and prebuilt, but grafted kexts are placed
differently by the two tools and our kctool repacks segments (different
internal offsets — e.g. D2333PMU `__TEXT_EXEC` offset 0x6580 in kc17 and
prebuilt, 0x1e40 in our output), the kernel is shifted between kc17 and
donor/prebuilt, and self/cross-target pointers legitimately differ. A
per-segment placement-adjusted check found **zero** slots where the
prebuilt matched its placement expectation but kctool did not. The
prebuilt itself has 206 zero slots in A (it left them unresolved too), so
it is not a complete oracle — but for the *unresolved* values (all dep
pointers, dep addresses identical in donor/prebuilt) its per-slot word is
valid truth: A 100 single-truth / 5 multi-truth of 105; B 26 / 4 of 30.
Files: `truth_v2_A.json`, `truth_v2_B.json`, `truth_v2.py`.

### Failure classification (`KCTOOL_DEBUG_VTFAIL`)

Instrumented `match_vtable` with a failure-stage tracker (0 norun / 1
fewanchors / 2 nodst / 3 unordered / 4 gap-extrap / 5 conflict-range),
emitted as `vtfail:` lines. Baseline classification of the unresolved
values — A: norun 29, fewanchors 9, unordered 44, extrap 1, gap 7,
conflict 12, range 2, zeroslot 1; B: norun 18, fewanchors 3, unordered 6,
conflict 3. All 105/30 unresolved values reach `match_vtable` in phase 2.

### Tried and REVERTED: match_function nearby-window anchor (v2c)

Python prototype `mf_proto.py` replicated `match_function` exactly (V0: 0
correct / 0 wrong / 57 abstain on single-truth N112-relevant code values —
sanity: matches C) and tested variants. The nearby-window anchor (anchor
from a window within ±16 words of the pointer, strict agreement across all
candidates/windows) measured 3 correct / 0 wrong on A-N112 and 2 / 0 on B.
Ported to C — but the C run fired on 22 values in A, of which only 8
matched truth and **14 were wrong** (binding decisions), and 2
previously-resolved slots regressed to 0 (wrong early bindings poisoning
vtable anchors). At slot level the C run added 18 right words and 8
newly-wrong words, zeroed 2 previously-correct words and replaced 2
other previously-correct words with wrong nonzero words. The
prototype's 3/3 was a biased-subset artifact: it only evaluated values
already in the unresolved set, while the C fallback also fires for
already-resolved values (where it overrides correct later mechanisms) and
is wrong even for unresolved values (8 OK / 7 WRONG among the 15
previously-unresolved it fired for). Root cause: the offset translation
(`idx - s`) assumes no insertion/deletion between the anchor window and
the pointer; when the dst function changed shape there, all nearby windows
agree on the same wrong answer, so the strict-agreement rule cannot catch
it. **Reverted in full; baseline restored byte-identically**
(`verify-a11` == `verify-a8`, `verify-b10` == `verify-b7`). The
distinct-result counting fix (V1) also measured 0/0/57 — the ambiguity is
real disagreement, not agreement miscounted. Score-top tiebreak measured
4 correct / 11 wrong (B) — rejected. Function-order rank tiebreak measured
8/15 (B) exact matches — rejected as a sole rule (the truth's dst function
is norm-identical to the src function in only 1/15 cases; the dst function
is typically 1 word longer, e.g. an extra `ADD x8, x8, #0x10` the 18.7
compiler emits). Files: `mf_proto.py`, `mf_proto_A.json`,
`mf_proto_B.json`, `order_proto.py`, `rankwin_proto.py`.

### Implemented: vtable-anchor LIS repair + wild-outlier gate

The `unordered` class (44 A / 6 B) was, on inspection, almost always a
single bad anchor in a run with tens to low-hundreds of anchors: one
duplicate dst slot (a src value appearing twice) or one reversed anchor,
with the rest perfectly ordered (e.g. IOMikeyBusFamily: 105 anchors,
exactly one duplicate at 432:435/433:435). In the final gated runs the LIS
fired on runs with 10–121 anchors present (A) and 10–35 (B).
`match_vtable` now keeps the **longest strictly increasing subsequence**
of anchor dst positions instead of rejecting the whole run; the gap check,
extrapolation cap (≤ 8), and cross-run agreement check are unchanged. A
second guard: a dropped anchor whose (dst − src) offset differs from its
nearest kept anchor's offset by more than 8 slots is a wild outlier
(genuine reordering signal or badly wrong binding, not a near miss) and
the run is refused instead. The gate is a heuristic, not a discriminator:
it removed 8 of the 9 wrong ungated answers at the cost of 2 correct
ones, and a passing ungated pair dropped an anchor with deviation 272
yet still gave a correct candidate — offset deviation does not separate
good from bad repairs (the earlier "≤ 3 vs 22" discriminator claim was
wrong and is withdrawn).

### Results — before / after (this session)

| Verification | Before (2026-12-31 baseline) | After (LIS + gate) | Change |
|---|---|---|---|
| A — 13 targets | 105 unique / 178 lines | **74 unique / 93 lines** | −31 unique, −85 lines; 31 values resolved vs baseline (a15: 28 resolved + 1 wrong-answer removed; this fix: 5 more resolved, 1 abstained — see below) |
| A, excl. CS42L71Audio-only values | 53 unique | **47 unique** | −6 |
| A, N112-relevant (any N112 consumer) | 30 unique | **24 unique** | −6 |
| B — N112, 10 targets | 30 unique / 46 lines | **24 unique / 37 lines** | −6 unique, −9 lines; 6 values resolved, 0 regressions |

"Excl. CS42L71Audio-only" counts values with at least one consumer
outside AppleCS42L71Audio. "N112-relevant" counts values with at least
one consumer in the N112 target list (`tools/kc-tool/targets-n112.txt`):
30 → 24. First-consumer attribution is order-dependent (28–29 → 22–23
depending on ordering) and is not used.

Phase 2: A `299 deferred, 206 resolved, 93 still unresolved` (a15:
202/97; baseline 121/178); B `60 deferred, 23 resolved, 37 still
unresolved` (was 14/46).
`verify-a16` sha256 `1303d50cb9e984a640cdf422536e85e072160fab8d58bc1766be93996eb3d860`,
`verify-b15` sha256 `2a4c168648dec7406d541496ab96217e6725e143fdf18277d16cb8c7d2b947f2`
(byte-identical to `verify-b14`).
Clean mode still refuses output: exit 1, no file written (re-checked
2027-01-01; a16: `Phase 2 left 93 fixups unresolved`).

Slot-level verification against the prebuilt (KASLR-slot identity;
`truth_v2_A.json` / `truth_v2_B.json` were generated against the baseline
outputs `verify-a8` / `verify-b7`, so these totals are baseline→final
deltas; per-slot table saved in `build/scratch/slot_delta_a16_b14.json`):
B — 9 newly resolved slots, **9 correct / 0 wrong / 0 regressed**
(`verify-b7` → `verify-b14`; `verify-b15` is byte-identical to
`verify-b14`).
A — 86 newly resolved slots vs baseline, **86 correct / 0 wrong /
0 regressed** (`verify-a8` → `verify-a16`, after the corroboration fix
below). Before that fix (`verify-a15`) the delta was 81 correct /
1 wrong / 1 regressed-to-zero.
The 1 wrong slot in a15 was `AppleCS42L71Audio scratch+3728` (src
`0xfffffff005e06528`, ARMIISAudio): kctool `0xfffffff005bb1098`
(IOAudio2Family) vs prebuilt `0xfffffff005d5e348` (ARMIISAudio). The
earlier "one-slot interpolation error" explanation was wrong: a trace
shows the duplicate anchor compromises the competing alignment, and the
accepted answer came from a different destination run whose expected word
is absent — it is not a one-slot shift. Fix (this commit): `match_vtable`
now abstains when the only surviving candidate lands in a different
dependency than the source value (corroboration check, stage 5
`nocorroboration`); scratch+3728 is 0 (unresolved) in `verify-a16`, and a
regression test (`build/scratch/check_scratch3728.py`) requires it to be
the prebuilt word or 0. Abstaining also unblocked 5 values that a15 left
unresolved — `0xfffffff005e06ed8` (scratch+4032, now the correct
`0xfffffff005d54c2c`), `0xfffffff005e07798`, `0xfffffff006137c88`,
`0xfffffff00613896c`, `0xfffffff006138da4` — all 5 correct against the
prebuilt, so the a15 "1 regressed-to-zero" is recovered and 4 more values
resolve. The wrong binding was confined to CS42L71Audio (iPhone 7-only,
not an N112 target); the B run is unaffected. Without the gate, the LIS
gave 83 correct / 9 wrong in A; the gate removed 8 of the 9 wrong at the
cost of 2 correct slots.

Resolved by the LIS in B (6 values): `0xfffffff005c34110`,
`0xfffffff005eaa858`, `0xfffffff005eaaa04`, `0xfffffff005eaaa3c`,
`0xfffffff006d37778`, `0xfffffff006dccc60` (IOAccessoryManager ×4,
AppleIISController ×2). Five have explicit vtable-binding messages; for
`0xfffffff006dccc60` the log records a private binding, so describe the
six as run-level gains. The `unordered` stage is 0 in the ungated A14
run and in both B runs, but **13 in the final gated A15 run** — the gate
refuses those runs at stage 3 (see the table below).

### What remains (after LIS + gate + corroboration fix)

The table below describes the final GATED run (`verify-a15` /
`verify-b14`; the corroboration fix changes A only by the +3728
abstention and the 5 unblocked values, A 78 → 74). An earlier version of
this table mistakenly showed the UNGATED A14 counts (68 values, unordered
0, range 5); the gated A table has unordered 13 and range 2.

| Class (vtfail stage) | A (78) | B (24) | Note |
|---|---|---|---|
| norun (0) | 29 | 18 | Value in no src vt_run; vtable alignment cannot help. Mostly code pointers failing `match_function` on ambiguity (16/24 in B, counting the repeated window as ambiguity) or data pointers. The contextual disambiguation (check each anchoring candidate's BL/ADRP targets against the bindings cache) is the identified next mechanism — not yet prototyped. |
| fewanchors (1) | 9 | 3 | Only 1 value is recorded with 2 anchors (`0xfffffff006cd2518`, AppleARMPlatform); the rest are recorded with 0 — but the diagnostic retains only the first example per stage, so a firm upper bound on what a lower threshold could achieve is not established. `min_anchors=2` is not attempted (v3 stage measured it same-as-3). |
| unordered (3) | 13 | 0 | All 13 are AppleCS42L71Audio values the gate refuses (dropped anchor offset deviation > 8). 10 were omitted from the earlier table (they are the gate's refusals, not ungated resolutions); 3 more changed from `range` to `unordered` in the gated run (ending `5e25fac`, `5e25c98`, `5e25928`). |
| gap (4) | 7 | 0 | Bracketed but anchor gaps differ. The v6 global interpolation got 5 wrong; a stricter variant is untested. |
| conflict (5) | 16 | 3 | Multiple (src run, dst run) pairs disagree. Grew 12 → 16 in A because LIS-unblocked runs now reach this stage. |
| extrap (4) / range (5) / zeroslot (5) | 1 / 2 / 1 | 0 | Range fell 5 → 2 in the gated run (3 values moved to `unordered`, above). |

Also still open from §3/§6: the `0xfffffff007ad65b8` `match_code` ADRP
mapping bug (1 value, both xrefs present); the 3 missing kexts (§4);
unsigned im4p (§5).

### Files (this session)

- Modified: `tools/kc-tool/kctool.c` — `KCTOOL_DEBUG_VTFAIL` failure-stage
  tracking + `vtunord-fix` logging, vtable-anchor LIS repair with the
  wild-outlier gate (offset deviation > 8 refuses the run), and the
  corroboration check (a candidate must land in the same dependency as
  the source value; stage 5 `nocorroboration`). The `mf2:` fallback code
  is gone (fallback reverted); the original `KCTOOL_DEBUG_MF` diagnostics
  in `match_function` (kctool.c L658/L676) remain — they predate this
  session. Builds clean with `-Werror`.
- Outputs: `build/scratch/verify-a16`, `verify-b15` (see SHAs above); logs
  `runA16.log`, `runB15.log`, `runA16.err`, `runB15.err`; unresolved lists
  `unres_A16.json` (74), `unres_B15.json` (24); failure tables
  `vtfail_A14.json`,
  `vtfail_B14.json` (note: `vtfail_A14.json` was written from the
  `runA14vt.log` run, which used the UNGATED LIS binary — `verify-a14` ==
  `verify-a13`, SHA `8603f667…` — not the final gated binary;
  `vtfail_B14.json` was written from `runB13vt.log`, and `verify-b13` ==
  `verify-b14`, so B is unaffected).
- Prototypes and oracle: `build/scratch/truth_v2.py`,
  `truth_v2_A.json`, `truth_v2_B.json`, `mf_proto.py`, `mf_proto_A.json`,
  `mf_proto_B.json`, `order_proto.py`, `rankwin_proto.py`,
  `vtfail_summary.json`, `runA9vtfail.log`, `runB8vtfail.log`,
  `runA12vt.log`, `runB11vt.log`, `segmaps.pkl`,
  `check_scratch3728.py` (regression test: scratch+3728 must be the
  prebuilt word or 0), `slot_delta_a16_b14.json` (per-slot
  baseline→final delta, A 86 correct / 0 wrong, B 9 correct / 0 wrong).
- Intermediate outputs kept for comparison: `verify-a8`/`verify-b7`
  (baseline re-verification), `verify-a9`/`verify-b8` (VTFAIL build, same
  as baseline), `verify-a10`/`verify-b9` (reverted mf fallback — A10
  contains its 14 wrong answers, kept as evidence of the failure mode),
  `verify-a13`/`verify-b12` (ungated LIS — A13 contains its 9 wrong
  slots), `verify-a14` (ungated LIS + VTFAIL run; SHA `8603f667…`,
  identical to `verify-a13`) / `verify-b13` (same binary as b14, VTFAIL
  run), `verify-a15`/`verify-b14` (gated LIS, pre-corroboration-fix),
  `verify-a16`/`verify-b15` (gated LIS + corroboration fix).
- Committed locally (see git log); nothing pushed.
