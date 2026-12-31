# Audio kext graft onto kc17 (17 track) — attempt log

VM-only work, no device involved. Task ordered 2027-01-01 02:17 JST:
graft `AppleCS42L81Audio` + `AppleCS35L19Amp` (Darwin 21, N112 15.8.8)
onto a COPY of kc17 (the 17-track prebuilt, Darwin 23.6.0).

Background: `docs/missing-3-kexts-investigation.md` §2 — both kexts are
N112-only (no Darwin 22/23/24 source in 8 kernelcaches checked), segment
layout passes kctool's 5-segment check, all dependencies exist in the
receiver at satisfying versions, all external symbols resolve by name
(205 / 190, 0 missing). The blocker is unmapped symbol-less code
pointers: 891 (CS42L81Audio) + 197 (CS35L19Amp) measured against the
Darwin 24 donor, needing the unfinished vtable-alignment /
function-matching machinery. Against kc17 (Darwin 23) the counts differ
— see attempt 1 below.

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
  CS35L19Amp; 26 values are shared between the two kexts (same dependency
  function referenced from both).
- Clean mode (no `KCTOOL_ALLOW_UNRESOLVED`): **rc=1, no output written**
  (`graft-audio-cleancheck.log`) — formally BLOCKED.

Reading: against Darwin 23 the unresolved load is far smaller than the
investigation's Darwin-24 prediction (1,088 unmapped pointers) — most
pointers resolved by name / bindings during the normal graft; only the
symbol-less code pointers that vtable alignment could not place remain
(49 unique values). Still, 49 > 0, so the output is diagnostic-only
(unresolved slots substituted with 0) and NOT bootable.

## Poll / retry plan

A second agent is concurrently improving kctool.c. Poll `git log` for new
kctool commits every 20 minutes for up to ~4 hours (until ~06:20 JST),
rebuild from the newest commit, and retry. Results are appended below.

## Attempt 2 — 2027-01-01 ~03:18 JST (kctool commit a70e1bf)

The fixup agent committed `a70e1bf` ("vtable-anchor LIS repair with
wild-outlier gate", 136 lines in kctool.c) while attempt 1's poll loop
was running; the loop itself was killed (SIGTERM, ~03:16 JST, cause
unknown — likely a VM replacement) before its first 20-minute check,
so this retry was run manually from the new commit.

Results (`graft-audio-try2.log`): **identical to attempt 1** — Phase 2
104 deferred, 29 resolved, 75 still unresolved (49 unique), same 49
values, and the try-2 output is byte-identical to try 1 (SHA-256
`a9b7e139…`). The LIS repair improved verification A (105→78 unique /
178→97 lines) and B (30→24 / 46→37) but changed nothing for the audio
graft: the audio values fail in a different class than the anchor-ordering
bug that commit fixed.

### Failure classification (KCTOOL_DEBUG_VTFAIL=1)

A diagnostic run (`graft-audio-vtfail.log`) with the new commit's
failure-stage diagnostics classifies all 49 unresolved values (every
one reaches `match_vtable` and fails there):

| Furthest stage reached | Count | Meaning |
|---|---|---|
| 3 `unordered` | 37 | anchors present in the dst run (≥3) but not in src order — the order/LIS check rejects them |
| 5 `conflict` | 7 | multiple runs give disagreeing candidates |
| 0 `norun` | 4 | value is not in any detected src vt run |
| 1 `fewanchors` | 1 | the src run has < 3 anchors |

By dependency: AppleEmbeddedAudio 41, IOHIDFamily 4,
AppleCSEmbeddedAudio 2, IOMikeyBusFamily 1, AppleARMIISAudio 1
(138 of 153 vtfail attempts are AppleEmbeddedAudio).

What would unblock the graft: a fix for stage-3 `unordered` in
AppleEmbeddedAudio above all (37/49) — order-tolerant interpolation,
per-table run splitting, or `match_function`-based resolution for these
functions — plus conflict tie-breaking (7), run detection covering the
4 `norun` values, and the 1 `fewanchors` case. The Darwin 21→23
AppleEmbeddedAudio vtable layout differs enough that anchor order
breaks; this is a distinct sub-problem from the LIS bug fixed in
a70e1bf, not the same failure.

## Attempt 3+ — polling continues (until ~06:20 JST)

The poll loop was relaunched after attempt 2 with base commit a70e1bf.
Results are appended below.
