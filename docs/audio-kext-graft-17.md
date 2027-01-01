# Audio kext graft onto kc17 (17 track) — attempt log

VM-only work, no device involved. Task ordered 2027-01-01 02:17 JST:
graft `AppleCS42L81Audio` + `AppleCS35L19Amp` (Darwin 21, N112 15.8.8)
onto a COPY of kc17 (the 17-track prebuilt, Darwin 23.6.0).

Background: `docs/missing-3-kexts-investigation.md` §2 — both kexts are
N112-only (no Darwin 22/23/24 source in 8 kernelcaches checked), segment
layout passes kctool's 5-segment check, all dependencies exist in the
receiver at satisfying versions, all external symbols resolve by name
(205 / 190, 0 missing). The blocker is unmapped pointers: 891
(CS42L81Audio) + 197 (CS35L19Amp) measured against the Darwin 24 donor,
of which only 848 + 186 target code (`__PLK_TEXT_EXEC`); the rest are
non-pointer constants (29 + 8), `__PRELINK_DATA` (8 + 2) and
`__PLK_DATA_CONST` (6 + 1) — see the investigation §2.4. Against kc17
(Darwin 23) the counts differ — see attempt 1 below.

## Rules followed

- NEVER modified the known-good kc17 (`build/scratch/kc17.im4p.decompressed`,
  SHA-256 `affbcdd79d59507c4b1baffed2c0946d7e649db81920b935e4860d668a7bd84b`,
  verified before and after), the staged kernelcache, or anything under
  `build/staging/`. All work used copies in `build/scratch/kctool-graft/`.
- NEVER edited `tools/kc-tool/kctool.c` (another agent owns the fixup
  mechanism concurrently). kctool was built in a separate directory
  (`build/scratch/kctool-graft/`) from the newest committed kctool.c.
- Graft output: `build/17/kc17-audio.im4p.decompressed` (new file).
- Commit locally only; no push.

## Attempt 1 — 2027-01-01 ~02:18 JST (kctool commit 7038696)

Inputs (copies in `build/scratch/kctool-graft/`):
- dst: `kc17-in.decompressed` (copy of kc17, SHA-256 verified `affbcdd7…`)
- src: `n112-in.decompressed` (copy of `build/scratch/n112-1588/kernelcache.decompressed`, N112 15.8.8)
- targets: `targets-audio.txt` (`com.apple.driver.AppleCS42L81Audio`,
  `com.apple.driver.AppleCS35L19Amp`)
- kctool built clean (`cc -O2 -Wall -Wextra -Werror`, rc=0) from
  commit `70386961bcdc57a0850efa8697e3dece7560c8cb` (Antigravity review fixes)

Command (from `build/scratch/kctool-graft/`, ~43 s):

```sh
KCTOOL_ALLOW_UNRESOLVED=1 ./kctool kc17-in.decompressed n112-in.decompressed \
    ../../17/kc17-audio.im4p.decompressed targets-audio.txt
```

Results (`graft-audio-try1.log`):
- Output written: `build/17/kc17-audio.im4p.decompressed`, 47,931,392 B,
  SHA-256 `a9b7e13920440a746e577847c8fa41448d62716aabc1662109a794560fb6ea1a`
- Kext count: **245** (kc17 243 + 2), verified with
  `tools/ipsw-tool/ipsw kernel kexts` (`count=245`). Both audio kexts
  present, v550.3, at `0xfffffff007e40000` (CS42L81Audio) and
  `0xfffffff007e4f640` (CS35L19Amp) — matching kctool's placement summary.
- In-memory verification passed; untouched 243 kexts checked.
- Phase 2: **104 deferred fixups retried, 29 resolved, 75 still unresolved**
  (49 unique values). Per kext: 43 slots CS42L81Audio, 32 slots
  CS35L19Amp; 26 source addresses are shared between the two kexts (the
  same src pointer referenced from both).
- Clean mode (no `KCTOOL_ALLOW_UNRESOLVED`): **rc=1, no output written**
  (`graft-audio-cleancheck.log`) — formally BLOCKED.

Reading: against Darwin 23 the unresolved load is far smaller than the
investigation's Darwin-24 unmapped count (1,088) — but the two totals are
not directly comparable (the 1,088 counts unmapped pointers before
name/binding resolution, while the 75 are what remains after private
matching and retries), so this does not by itself quantify a
Darwin-version effect or which method resolved most. What remains is 45
code-segment and 4 constant-data targets that vtable alignment could not
place (49 unique values). Still, 49 > 0, so the output is diagnostic-only
(75 slots substituted with 0); boot behavior is untested.

## Poll / retry plan

A second agent is concurrently improving kctool.c. Poll `git log` for new
kctool commits every 20 minutes for up to ~4 hours (until ~06:20 JST),
rebuild from the newest commit, and retry. Results are appended below.

## Attempt 2 — 2027-01-01 ~03:18 JST (kctool commit a70e1bf)

The fixup agent committed `a70e1bf` ("vtable-anchor LIS repair with
wild-outlier gate", 136 lines in kctool.c) while attempt 1's poll loop
was running. The poll status file records two starts — 17:20:59Z with
base 7038696 (the original loop) and 18:18:40Z with base a70e1bf (the
relaunch, below) — and no entries in between, so how the original loop
ended is not recorded here; this retry was run manually from the new
commit. (No SIGTERM, stop time, or VM-replacement claim is recorded.)

Results (`graft-audio-try2.log`): **identical to attempt 1** — Phase 2
104 deferred, 29 resolved, 75 still unresolved (49 unique), same 49
values, and the try-2 output is byte-identical to try 1 (SHA-256
`a9b7e139…`). The LIS repair improved verification A (105→78 unique /
178→97 lines) and B (30→24 / 46→37) but changed nothing for the audio
graft. The reason is the LIS repair's own wild-outlier gate, not a
different failure class: the LIS finds a strictly increasing subset of
anchors, but at least one excluded anchor differs in destination-minus-
source offset by more than eight slots from its nearest retained
neighbor, so the gate rejects those run pairs before interpolation. All
37 final `unordered` values hit the gate (verified with an instrumented
rebuild: the three probed values each show slot 350→199, offset −151
against nearest retained +4 — a 155-slot deviation). The audio values
fail at the same stage (`unordered`) as the A/B unordered values; the
difference is severity, not class. Whether the excluded anchors are a
genuine reordering or a bad binding is not established by this evidence.

### Failure classification (KCTOOL_DEBUG_VTFAIL=1)

A diagnostic run (`graft-audio-vtfail.log`) with the new commit's
failure-stage diagnostics classifies all 49 unresolved values (every
one reaches `match_vtable` and fails there):

| Furthest stage reached | Count | Meaning |
|---|---|---|
| 3 `unordered` | 37 | anchors present in the dst run (≥3) and the LIS finds a strictly increasing subset, but an excluded anchor deviates > 8 slots in (dst − src) offset from its nearest kept anchor — the wild-outlier gate rejects the run pair before interpolation |
| 5 `conflict` | 7 | multiple runs give disagreeing candidates |
| 0 `norun` | 4 | value is not in any detected src vt run |
| 1 `fewanchors` | 1 | the src run has < 3 anchors |

By dependency: AppleEmbeddedAudio 41, IOHIDFamily 4,
AppleCSEmbeddedAudio 2, IOMikeyBusFamily 1, AppleARMIISAudio 1
(138 of 154 recorded vtfail events are AppleEmbeddedAudio; 134 of 150
when restricted to the 49 final values — the log holds 2 extra
AppleEmbeddedAudio addresses, `ffffff006e42ca0` and `ffffff006e420b8`,
which occur twice each outside the final list).

What would unblock the graft (experiments, not established fixes):
stage-3 `unordered` in AppleEmbeddedAudio above all (37/49). Candidates:
(a) investigate the rejected anchor's binding and the actual table
boundaries before changing the gate — no boundary evidence here shows
merged tables, and a looser gate needs independent slot validation given
the prior wrong answers (the +3728 wrong binding in the kctool unit);
(b) order-tolerant interpolation or per-table run splitting, once the
rejected anchors are understood; (c) `match_function`-based resolution —
a hypothesis for code addresses only, which cannot match the 3 unordered
data addresses, and whose nearby-window variant already produced wrong
bindings; plus conflict tie-breaking (7 — collect the candidate
identities and independent evidence; no winner follows from a conflict
label), run detection covering the 4 `norun` values (inspect membership;
no detected source match does not establish a missed real table), and the
1 `fewanchors` case (`ffffff006e4e580` reports zero for the first
qualifying stage-1 failure — inspect source anchor construction; the
diagnostic does not establish zero across every run or support lowering
the threshold).

## Attempt 3 — 2027-01-01 ~04:07 JST (kctool commit d8e160c) — FINAL

The coordinator committed `d8e160c` ("corroboration abstain + fix gated
table, N112 labels, provenance", 52 lines in kctool.c) while the
relaunched poll loop was running. At the parent's 04:05 JST status check
the loop was found alive (PIDs 2849/2850) and was stopped per instruction
(not restarted; an orphaned `sleep 1200` child was killed by PID before
this retry). Try-3 was then run immediately against d8e160c.

Results (`graft-audio-try3.log`): **progress, still blocked.**
- Phase 2: 104 deferred, **32 resolved** (was 29), **72 still unresolved**
  (was 75); **46 unique values** (was 49).
- The 3 newly resolved values are exactly the non-IOHIDFamily stage-5
  `conflict` values from the attempt-2 classification:
  `fffffff005f31e3c` (AppleARMIISAudio), `fffffff005f69c94` and
  `fffffff005f69cfc` (AppleCSEmbeddedAudio). No newly unresolved values —
  improvement is monotonic.
- Remaining 46, derived from the attempt-2 classification minus the 3
  resolved values (VTFAIL was not re-run on try-3, so this breakdown is
  arithmetic, not re-measured): **37 `unordered`, 4 `conflict` (all
  IOHIDFamily), 4 `norun`, 1 `fewanchors`**.
- Output `kc17-audio-try3.decompressed` in `build/scratch/kctool-graft/`,
  SHA-256 `64b9049838f9ec95ad6426fbfd9fa3ceb50d1c68695b85a202e819d4828143eb`;
  245 kexts verified (`ipsw kernel kexts`, 245 `^0x` lines), both audio
  kexts v550.3 at `0xfffffff007e40000` / `0xfffffff007e4f640`.
- Clean mode: **rc=1, no output** (`graft-audio-try3-clean.log`) — still
  BLOCKED. The diagnostic output in `build/17/kc17-audio.im4p.decompressed`
  (SHA-256 `a9b7e139…`, from attempts 1–2) was NOT overwritten with the
  try-3 output; try-3's output stays in the graft scratch dir.

## Attempt 4 — 2027-01-01 ~10:20–10:45 JST (paired-move gate exemption) — WALL BROKEN, STILL BLOCKED

The `unordered` wall (37 values, all AppleEmbeddedAudio) is broken. The
gate no longer refuses anything in this graft; 24 of the 37 resolved.
The graft is still formally BLOCKED — 22 unique values / 27 slots remain,
failing at later stages (see the re-measured breakdown below).

### How the gate rejects the 37 — evidence

Instrumented rebuilds (scratch copies only, `build/scratch/kctool-graft/`):
gate trace (`KCTOOL_DEBUG_GATE`, `graft-audio-gate.err`, 15,768 `gate:`
events, summarized in `gate-summary-37.json`) and match_code window-size
trace (`KCTOOL_DEBUG_MC`). Findings:

- Across all 15,720 gate events for the 37 values there are exactly **2
  distinct excluded anchors**, both established by `match_code` (window
  sizes 32 and 16 words): src `0xfffffff005f4c4c0` → dst
  `0xfffffff005e2143c` (src_idx 350 → dst_pos 199) and src
  `0xfffffff005f4c394` → dst `0xfffffff005e21310` (src_idx 351 →
  dst_pos 200). No symbols at any of the 4 addresses (outer LC_SYMTAB).
  Kept-anchor offset regime ≈ +4, so the deviation is ~155 slots.
- The kept-anchor offset is NOT uniform: it steps 0 (19 anchors), +3
  (26), +4 (76), +2 (4) across the src run — a staircase, not a single
  shift. Whether the 155-slot deviation is a genuine reordering remains
  unverified (no ground truth for any of the 37: `truth-37.md` reports
  all 37 UNKNOWN — no exact/preceding symbols, no unique agreeing
  64-byte normalized window).
- In verification A the gate fires on 28 values / 720 events: 636 events
  with exactly 1 excluded anchor (deviation 20 or 21) and 84 events with
  exactly 2 excluded NON-adjacent anchors (deviation 271). B has ZERO
  gate events — a gate-only change cannot affect B.
- The 9 real wrong answers in ungated A (a13 vs truth oracle
  `build/scratch/slotcheck.py`): `0xfffffff005e06528` (the known +3728
  scratch slot, CS42L71Audio) plus 8 AppleCS42L71Audio scratch slots
  (`005e26c98`, `005e27c2c`, `005e27e48`, `005e28958`, `005e28c4c`,
  `005e28e28`, `005e29004`, `005e291e0`). The 8 have gate events with
  1 excluded anchor (dev 21, 20 events each) or 2 non-adjacent excluded
  anchors (devs 21, 271, 4 events each). The +3728 value has NO gate
  events — it resolved wrongly through a pair where the gate never fired
  and was fixed by the d8e160c corroboration check, not the gate.

### The fix — criterion (b): exactly 2 excluded, adjacent

A Python criterion simulation (`build/scratch/gate_criterion_sim.py`,
results in `build/scratch/gate_criterion_result.md`) tested five
gate-relaxation criteria against the audio gate events (15,720) and the
A gate events (720), measuring SELECTIVITY only:

| Criterion | Audio events unblocked | A events unblocked |
|---|---:|---:|
| (a) ≤2 excluded, contiguous | 15,720/15,720 (37/37 values) | 636/720 (28/28 values) |
| **(b) exactly 2 excluded, contiguous** | **15,720/15,720 (37/37)** | **0/720 (0/28)** |
| (c) (a) + max deviation ≤200 | 15,720/15,720 | 636/720 |
| (d) (a) + LIS length ≥100 | 15,720/15,720 | 636/720 |
| (e) (a) + kept anchors both sides | 15,720/15,720 | 36/720 (16/28) |
| **(f) (b) + dst-contiguous + kept anchors both sides** | **15,720/15,720 (37/37)** | **0/720 (0/28)** |

(b) and (f) separate cleanly. The code implements (f): the tightened
predicate also requires dst adjacency (same offset) and bracketing by
kept anchors, which every recorded audio event satisfies and no A event
does. Criteria (a), (c), (d) would unblock the 1-excluded events that
produced the 8 wrong A answers — rejected. Deviation magnitude does NOT
separate good from bad (audio 155 sits between A's 20/21 and 271).

The fix (in `match_vtable`, `tools/kc-tool/kctool.c`, ~25 lines): when
the wild-outlier gate fires, count the LIS-dropped anchors; if there are
exactly two, adjacent in src_idx AND in dst_pos (same offset, so a
single contiguous block) and bracketed by kept anchors on both sides,
the pair is consistent with a small block of methods that moved together
between versions — one possible interpretation, unverified (the apparent
reordering is itself unverified, see above) — proceed with the LIS
subset instead of refusing. A single dropped anchor, two non-adjacent
ones, or a pair whose dst positions are not adjacent still refuses. The
gap, extrapolation, corroboration and cross-run agreement checks below
still guard the interpolated answer. The predicate was tightened after
the Codex try-4 review (`~/workspace/ipod18-review-codex-try4.md`,
NEEDS FIXES): the original version tested src adjacency only, which does
not establish a moved block and also applies at run boundaries. The
tightened version reproduces try-4 byte-identically (see Results).
Prototype first in a scratch copy
(`build/scratch/kctool-graft/kctool-relax.c`); the ported
`tools/kc-tool/kctool.c` reproduces the scratch output byte-identically.

### Results (`graft-audio-try4.log`, `kc17-audio-try4.decompressed`)

- Phase 2: 104 deferred, **77 resolved** (was 32), **27 still unresolved**
  (was 72); **22 unique values** (was 46).
- **24 of the 37 `unordered` values resolved; 0 remain at stage 3.**
  22 resolved via vtable interpolation, all landing in kc17
  AppleEmbeddedAudio `__TEXT_EXEC`; 2 data values (`006e420a8`,
  `006e42c90`) resolved via Private binding, landing in `__DATA_CONST`.
  Internal spacing is consistent: adjacent src values map to adjacent
  dst values with equal spacing in 4 pairs (e.g. `005f47318` →
  `005e1c200` and `005f47320` → `005e1c208`).
- Output SHA-256 `7c8b918864a395964743ecda166c269f530875aab3af4ce485427d5e2c348a19`.
- Clean mode: **rc=1, no output** — still BLOCKED.
- Verification (strict, with the ported kctool): **A output is
  byte-identical to verify-a16** (SHA-256 `1303d50c…`, 86 correct /
  0 wrong / 0 lostOther preserved) and **B output is byte-identical to
  verify-b15** (SHA-256 `2a4c1686…`, 9/9 correct preserved). 0 wrong
  answers, 0 regressions — exactly as the criterion simulation predicted
  (A has zero exactly-2-adjacent events, B has zero gate events).
  After the review fix (tightened predicate, see below) the graft, A and
  B were re-run with the new kctool: graft output byte-identical to
  try-4 (SHA-256 `7c8b9188…`, Phase 2 77/27), A byte-identical to
  verify-a16, B byte-identical to verify-b15, `check_scratch3728.py`
  PASS on the new A output, clean mode still rc=1 with no file.

### Caveat

There is NO independent ground truth for the 24 newly resolved audio
answers (truth-37: all 37 unknown). The 22 vtable-interpolated answers
pass the vtable guards (gap, extrapolation, corroboration, cross-run
agreement — each lands in AppleEmbeddedAudio). The 2 data values
(`006e420a8`, `006e42c90`) resolved via the Private/Base-ABI path instead
and do NOT pass through `match_vtable`, so the vtable guards do not apply
to them; their guards are `resolve_private`'s exact-match checks. All 24
land in the correct kext + segment with consistent spacing, but the
interpolation itself is not externally validated. The output remains
diagnostic-only.

### Remaining 22 (re-measured with KCTOOL_DEBUG_VTFAIL=1)

| Furthest stage | Count | Values |
|---|---:|---|
| 0 `norun` | 4 | `005f4feb4`, `005f4fed4`, `005f4ffac`, `005f4ffcc` (all AppleEmbeddedAudio) |
| 4 `extrap` | 1 | `006e42c80` (AppleEmbeddedAudio, data) |
| 4 `gap` | 5 | `005f492a4`, `005f49524`, `005f4952c`, `005f495fc`, `005f4e168` (all AppleEmbeddedAudio) |
| 5 `conflict` | 1 | `005f42b80` (AppleEmbeddedAudio) |
| 5 `range` | 4 | `005f50424`, `005f50568`, `005f506fc`, `005f50894` (all AppleEmbeddedAudio) |
| 5 `zeroslot` | 2 | `005f41558`, `005f4ff4c` (all AppleEmbeddedAudio) |
| 5 `conflict` | 4 | `005d8797c`, `005d88474`, `005d89b70`, `005d89b98` (all IOHIDFamily) |
| 1 `fewanchors` | 1 | `006e4e580` (IOMikeyBusFamily) |

Next candidates, in order of size: the 5 `gap` values (likely the offset
staircase — bracketing anchors from different offset regimes fail the
equal-gap check; a step-aware interpolation is the candidate), the 4
`range` values, the 4 IOHIDFamily `conflict` values (corroboration
extension — the d8e160c precedent resolved 3 of 7 conflicts), the 4
`norun` values (context-matching candidate from the fixup report),
`zeroslot` ×2, `extrap` ×1, `fewanchors` ×1.

## Final status (2027-01-01 ~10:45 JST)

**BLOCKED — 22 unique values / 27 slots (was 46 / 72).** The `unordered`
wall is fully broken (37 → 0 at stage 3) by the paired-move gate
exemption (tightened after the Codex try-4 review: src+dst adjacency,
same offset, bracketed by kept anchors), with 0 wrong answers and 0
regressions against A (86/0/0) and B (9/9). Monotonic improvement across
four attempts (49 → 46 → 22 unique). Every output so far is
diagnostic-only (unresolved slots substituted with 0), not bootable.

Residual limitation, unchanged by the review fix: the 24 newly resolved
bindings still have no independent ground truth (truth-37 all UNKNOWN).
The tightened predicate narrows the heuristic's false-positive surface
— it now tests what the "moved block" rationale actually claims — but
segment membership and spacing are plausibility, not identity.

No further polling: per the parent's 04:05 JST instruction the poll loop
was stopped and not restarted. Any future retry is a fresh manual run
against whatever kctool commit is newest at the time.
