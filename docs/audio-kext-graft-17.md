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

## Attempt 2+ — (pending)
