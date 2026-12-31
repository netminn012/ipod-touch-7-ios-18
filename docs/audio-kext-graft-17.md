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

## Final status (2027-01-01 ~04:10 JST)

**BLOCKED — 46 unique values / 72 slots.** Three attempts, monotonic
improvement (49 → 46 unique), but the graft is not clean and every output
so far is diagnostic-only (unresolved slots substituted with 0), not
bootable.

What would unblock it: the stage-3 `unordered` wall in AppleEmbeddedAudio
(37/46) remains the main item — the d8e160c change resolved 3 of 7
`conflict` values and nothing in `unordered`, so the gate/anchor-order
problem identified in attempt 2 is still the blocker, along with the 4
remaining IOHIDFamily `conflict` values, 4 `norun` values, and 1
`fewanchors` value.

No further polling: per the parent's 04:05 JST instruction the poll loop
was stopped and not restarted. Any future retry is a fresh manual run
against whatever kctool commit is newest at the time.
