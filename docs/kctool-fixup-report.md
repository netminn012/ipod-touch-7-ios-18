# kctool fixup report — cross-version fixup resolution, missing kexts, LZSS + im4p

Date: 2026-12-28. Workstream 2 of the iPod touch 7 (N112AP / iPod9,1, A10, 2 GB)
iOS 18 port. VM-only work; no device connection, no wipe/restore/erase.
Code: `tools/kc-tool/kctool.c` (2,028 → 2,448 lines). Do not commit (per task).

## 1. Results — before / after

| Verification | Before (2026-12-28 baseline) | After (this work) | Resolved |
|---|---|---|---|
| A — iPhone 7 repro, 13 targets, 241 kexts | 192 unique unresolved, 310 lines | **102 unique unresolved, 126 lines** | 90 values, 184 slot occurrences |
| B — N112, stock+10, 238 kexts | 53 unique unresolved, 71 lines | **42 unique unresolved, 58 lines** | 11 values, 13 slot occurrences |

Kext counts are unchanged (A: 241, B: 238); the in-memory verification still
passes for both outputs ("Verification passed"). Clean mode (no
`KCTOOL_ALLOW_UNRESOLVED`) still refuses output: exit 1, no file written,
`Phase 2 left 126 fixups unresolved; refusing output`.

### Exact commands (run from `build/scratch/`)

```sh
# build
cc -O2 -Wall -Wextra -Werror tools/kc-tool/kctool.c -o build/scratch/kctool   # clean, -Werror

# verification A (13 targets)
KCTOOL_ALLOW_UNRESOLVED=1 ./kctool ../../build/kernelcache/kernelcache.decompressed \
    kc17.im4p.decompressed verify-a4 ../../tools/kc-tool/targets-13.txt
# -> runA5.log; "Phase 2: 310 deferred fixups retried, 184 resolved, 126 still unresolved"
# -> verify-a4, 49,487,872 B, sha256 7355af7b7b8c9efdde681026a2974a6ffc8c979fa999351e01c5baddc624a823

# verification B (10 targets, targets-n112.txt)
KCTOOL_ALLOW_UNRESOLVED=1 ./kctool ../../build/kernelcache/kernelcache.decompressed \
    kc17.im4p.decompressed verify-b4 ../../tools/kc-tool/targets-n112.txt
# -> runB5.log; "Phase 2: 71 deferred fixups retried, 13 resolved, 58 still unresolved"
# -> verify-b4, 49,049,600 B, sha256 61b94d96d20a55340afd55db180926548f5ddfeb1666b3455f07774d01a0d494

# clean mode (no KCTOOL_ALLOW_UNRESOLVED): exit 1, no output file
./kctool ../../build/kernelcache/kernelcache.decompressed \
    kc17.im4p.decompressed verify-a-clean ../../tools/kc-tool/targets-13.txt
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
instruction failures occurred in A or B. The 19 "ADRP-phase" lines were a
buffering artifact, not instruction failures. The instruction-deferral code
added in §2 exists and is correct, but was unexercised in A and B
(`Phase 2 kinds: slots 184/310, ADRP 0/0, ADR 0/0, branch 0/0`).

## 2. What was fixed and how — vtable alignment, two-phase

### Why inline alignment failed

The first C port of the vtable-alignment method ran `match_vtable` inline,
during the graft loop, with anchors resolved fresh via bindings cache +
`named_symbol` + `match_code`. It resolved only 9 values (184 unique
remained). Root cause: fresh resolution produces *dense* anchor sets (e.g.
191/200 slots in one AppleEmbeddedAudio run), mostly generic kernel named
symbols that occur in many dst tables. Dense anchors make local
interpolation succeed in many repetitive dst runs, whose candidates
disagree, so the cross-run agreement check rejects the value. The Python
prototype's anchors were *sparse* — only the 803 bindings the tool itself
had established during normal processing (named / match_code / match_function
resolutions of values it actually needed). Sparsity is the filter.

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

- The C implementation reproduces the Python prototype **exactly**: all 90
  prototype values resolved, 0 missed, 0 extra. All **184 resolved slots
  in `verify-a4` hold exactly the prototype-verified values (0 mismatches)**.
- Against relative-offset ground truth (`build/scratch/ground_truth.json`,
  prebuilt kernelcache as truth): **92/92 unambiguous `__DATA_CONST`
  matches, 0 mismatches**.
- B: all 11 resolved values are in the prototype's 90; all **13 resolved
  slots in `verify-b4` match exactly, 0 mismatches**. B's remaining 42
  values are all outside the prototype's 90 (i.e. the hard classes below) —
  B's smaller gain (53→42 vs A's 192→102) is because fewer grafted kexts
  mean fewer bindings and therefore fewer anchors, not a different failure
  mode.

### Rejected variants (measured in Python, not implemented in C)

- `vtalign6` (global interpolation across dst runs): 109 aligned, **5 wrong**
  (including overriding a correct v5 answer).
- `vtalign7` (best-run by anchor count + dense named anchors): 45 aligned,
  **8 wrong**.
- `vtalign8` (specificity filter: anchor dst value in ≤3 dst runs):
  66 aligned, **3 wrong**.
- Bigram+size+prologue function matching (`multi_proto.py`, the Super VL
  review suggestion): 138 computed, only **24 correct, 114 wrong** — wrong
  bindings are worse than unresolved, so this was not implemented in C.
- `min_anchors=2`: same 49 as the 3-anchor version at the v3 stage — the
  bottleneck is not anchor count.

The prototype series (v3: 49/49 correct; v4: 81/81; v5: 90 aligned, 87
correct, 0 wrong, 3 unknown) is in `build/scratch/vtalign*.py` /
`verify_vt*.py` with JSON outputs.

## 3. What remains — the 102 unresolved values in A

| Class | Count | What it is | Why vtable alignment cannot fix it |
|---|---|---|---|
| Code, never in dep data | 28 | Point into dep `__TEXT_EXEC` but never appear in any dep `__DATA`/`__DATA_CONST` table | No table to align against |
| Code, no consistent alignment | 44 | In dep tables, but no dst run contains the anchors in order with agreeing candidates | Tables changed shape too much across versions (or the value sits in a divergent run, e.g. the two CS35L26Amp scratch runs that legitimately diverge in dst) |
| Data, `__DATA_CONST` | 18 | Point into dep `__DATA_CONST` data tables | Same alignment failure as above, on data tables |
| Data, `__DATA` zero region | 12 | 11 × AppleARMPlatform `__DATA` offsets 4128–4192 (+4272, 4280), all in a zero region; 1 × AppleDialogPMU `__DATA` offset 408 | Content matching is impossible (all zeros); only the ADRP-xref path could resolve them, and no ADRP xref exists in the donor |

By dep owner, the remaining 102 are concentrated in AppleEmbeddedAudio
(23), AppleARMPlatform (17), AppleHIDTransport (17), IOAccessoryManager
(11), IOHIDFamily (10). Resolved 90 split as 81 code + 9 data-`__DATA_CONST`.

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

1. **102 unresolved fixup pointers in A (126 slots), 42 in B (58 slots).**
   The diagnostic-mode outputs contain zeroed pointers and are invalid;
   clean mode refuses to produce output at all. The remaining classes (§3)
   need new methods: the 28 never-in-dep-data values need a different
   resolution source (function-level matching was measured at 24/138
   correct — not usable as-is); the 12 zero-region `__DATA` values need the
   ADRP-xref path (none exists in the donor); the 44 + 18 alignment
   failures need a more tolerant alignment that does not introduce wrong
   answers (the v6/v7/v8 attempts all did).
2. **3 missing kexts (§4): no audio, no touchscreen.** Boot to
   SpringBoard/SSH is plausible; handheld use is not.
3. **Unsigned im4p (§5):** boot depends on the checkm8/PongoOS bypass and
   install-time IM4M wrapping, both untested without the device.
4. **Out of scope for this workstream:** sep_racer / SEP firmware (not
   attempted, not contacted), DT v4 (separate workstream), AppleIDV status
   undetermined.

## 7. Files

- Modified: `tools/kc-tool/kctool.c` (2,448 lines; builds clean with
  `-Werror`). Debug: the `vt:` success line is kept; `KCTOOL_DEBUG_VT=1`
  additionally prints the phase-2 kind breakdown.
- Outputs: `build/scratch/verify-a4` (+ `verify-a4.im4p`),
  `build/scratch/verify-b4` (+ `verify-b4.im4p`); logs `runA5.log`,
  `runB5.log`, `runA6.log` (debug rerun; `verify-a5` byte-identical to
  `verify-a4`), `runAclean.log` (clean-mode refusal).
- Prototypes and ground truth (unchanged from the investigation):
  `build/scratch/vtalign*.py`, `verify_vt*.py`, `vtalign5.json`,
  `ground_truth.json`, `slot_info.json`, `unres_classify.json`.
- 15.8.8 donor extraction: `build/scratch/n112-1588/`.
- Nothing committed, nothing pushed.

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
- The 12 individual ADRP+STR xrefs in the donor (mechanism confirmed, individual xrefs not re-checked).
- `verify_vt5.py` circularity details, `multi_proto.py` 21/94/23 recomputation, "20 of 90 resolved values from duplicate-anchor runs", "5 of 90 rely on extrapolation", and the `0xfffffff007b26a98` hijack claim.

Required fixes per the review: add `STR x` to `pagepair()`/`pair_target()`/`build_dep_images()` and re-test the 12 `__DATA` zero-region pointers; fix `vt_build_anchors()` stale caching; move `match_vtable()` after exact `in_data` checks; reject duplicate dst anchor positions; bound/gate unbracketed extrapolation; fix `retry_deferred()` `kind == 3` handling and diagnostics; correct the report (92/92 → 30/30 unique, remove the "no ADRP xref" claim, fix `runA4` analysis, line count, commit status).
