# kctool fixup baseline — 17 donor (Darwin 23)

Date: 2027-01-01 JST (commit `b4ab232` is dated 2026-12-31 UTC). VM-only
work; no device connection, no wipe/restore/erase.
Purpose: the 18 baseline (`docs/kctool-fixup-report.md` §1) is verification A
105 unique / 178 lines and B 30 unique / 46 lines against the 18.7.12 donor
(Darwin 24). The 17 track's target is Darwin 23, but no 17-target baseline
had ever been measured. This doc records it.

## 0. What was measured against

- kctool built from HEAD `fb5e3cd09d4fc677e8ec6070c58e855838b4836b`.
  `tools/kc-tool/kctool.c` last committed in `7038696` (2026-12-29, Antigravity
  round-2 fixes). The saved binary matches a rebuild from `fb5e3cd`
  (verified in the overnight review). The working tree was clean for
  `kctool.c` at build time, as observed by the author then — it can no
  longer be verified, since the fixup agent has since modified
  `kctool.c` in the working tree. Built with
  `cc -O2 -Wall -Wextra -Werror` into a separate directory,
  `build/scratch/kctool-baseline17/kctool`, so the concurrently running
  fixup agent's build is not clobbered. `kctool.c` was NOT modified here.
- Base (dst) kernelcache: `build/17/kernelcache.decompressed.bin`,
  45,301,760 B, SHA-256
  `f7d1952c7a21633d212eccf288e77444fff0cc86976db5de292f6819c2ffa1b2`,
  Darwin 23.6.0 (xnu-10063.142.1), 227 kexts
  (`docs/17-port-prep.md` §2; kctool: "Untouched kexts checked: 227 dicts,
  830 segments").
- Graft source (src) kernelcache: `build/scratch/kc17.im4p.decompressed`
  (iPhone 7 17-port prebuilt), 47,792,128 B, SHA-256
  `affbcdd79d59507c4b1baffed2c0946d7e649db81920b935e4860d668a7bd84b`,
  243 kexts (`docs/17-port-prep.md` §3.1).
- Target files: `tools/kc-tool/targets-13.txt` (13 iPhone 7 targets, same as
  verification A) and `tools/kc-tool/targets-n112.txt` (10 N112 targets,
  same as verification B).

## 1. Results

| Verification | 18 baseline (Darwin 24) | 17 baseline (Darwin 23) | Change |
|---|---|---|---|
| A — 13 targets | 105 unique / 178 lines | **9 unique / 10 lines** | −96 values (−91%), −168 lines (−94%) |
| B — N112 targets | 30 unique / 46 lines | **3 unique / 3 lines** | −27 values (−90%), −43 lines (−93%) |

### Exact commands

Setup, from the repository root (the build pins the source at
`fb5e3cd`, so later working-tree edits cannot change the result):

```sh
mkdir -p build/scratch/kctool-baseline17
cd build/scratch/kctool-baseline17
git show fb5e3cd:tools/kc-tool/kctool.c > kctool.c
cc -O2 -Wall -Wextra -Werror kctool.c -o kctool
grep -Fxv 'com.apple.driver.AppleTopCaseActuatorHIDDriver' \
  ../../../tools/kc-tool/targets-n112.txt > targets-n112-17.txt
```

Then, from `build/scratch/kctool-baseline17/`:

```sh
# verification A17 (13 targets)
KCTOOL_ALLOW_UNRESOLVED=1 ./kctool /home/hatch/workspace/ipod-touch7-ios18-port/build/17/kernelcache.decompressed.bin /home/hatch/workspace/ipod-touch7-ios18-port/build/scratch/kc17.im4p.decompressed verify-a17 /home/hatch/workspace/ipod-touch7-ios18-port/tools/kc-tool/targets-13.txt >runA17.log 2>&1
# -> runA17.log; "Phase 2: 12 deferred fixups retried, 2 resolved, 10 still unresolved"
# -> verify-a17, 46,227,456 B, sha256 a09f5e115d2d398a978bd4a11c1cca1a5f436be12f43881c9ea868bd1a58dfed

# verification B17 (9 targets — see §2 for why not 10)
KCTOOL_ALLOW_UNRESOLVED=1 ./kctool /home/hatch/workspace/ipod-touch7-ios18-port/build/17/kernelcache.decompressed.bin /home/hatch/workspace/ipod-touch7-ios18-port/build/scratch/kc17.im4p.decompressed verify-b17 targets-n112-17.txt >runB17.log 2>&1
# -> runB17.log; "Phase 2: 4 deferred fixups retried, 1 resolved, 3 still unresolved"
# -> verify-b17, 45,785,088 B, sha256 42965558517089e6f79c03db4e539c0831387c245d1e02adb4d7c982e61ba074
```

Counting method: same as the fixup report §1 counting correction —
`grep -o "UNRESOLVED [0-9a-f]*"`, occurrences and unique values counted
separately. (The stdout/stderr buffering artifact from §1 is present here
too: one A17 `UNRESOLVED` line merged onto a `Private binding` line.
Occurrence counting is immune to it.)

Kext counts of the outputs are arithmetic from kctool's own output, the
same method as the fixup report (donor dicts + grafted targets): A17
227 + 13 = **240 kexts**, B17 227 + 9 = **236 kexts** (placement summaries
list 13 / 9 grafted kexts). A direct prelink
`<key>CFBundleIdentifier</key>` count was tried and rejected: it returns
783 for the known-227 donor, so the key occurs multiple times per dict
and is not a kext count.

Both runs print "Verification passed" (in-memory verification, same as
A/B). The diagnostic-mode outputs contain zeroed pointers and are invalid,
as in A/B.

## 2. B17 uses 9 targets, not 10 — TopCase is already in the 17 donor

The verbatim B run (`targets-n112.txt`, 10 targets) **fails against the
17 donor**: exit 1, no output file.

```
Destination already contains com.apple.driver.AppleTopCaseActuatorHIDDriver
```

Cause: `tools/kc-tool/kctool.c` L1899 (at `fb5e3cd`; the current working
tree has uncommitted edits that shifted the line) returns 1 during
target validation when a target's bundle ID is already present in the
destination's prelink plist. The 17 donor already contains `AppleTopCaseActuatorHIDDriver`
(`docs/17-port-prep.md` §2: N112 10 kexts 1/10 in the 17 donor, TopCase
only; §3.3: plist-only entry, no executable). The 18 donor contains 0/10,
which is why the same 10-target file works there.

B17 therefore uses `targets-n112-17.txt` (in
`build/scratch/kctool-baseline17/`, 9 lines — `targets-n112.txt` minus
TopCase):

```
com.apple.audio.IOBorealisOwl
com.apple.driver.AppleAD81006
com.apple.driver.AppleC26Charger
com.apple.driver.AppleChestnutDisplayPMU
com.apple.driver.AppleD2333PMU
com.apple.driver.ApplePinotLCD
com.apple.driver.AppleSN2400Charger
com.apple.driver.AppleVirtualMCA
com.apple.driver.AppleProxDriver
```

Note: in the failed 10-target run, the 8 kexts before TopCase in file
order were listed before the abort (TopCase is 9th, ProxDriver 10th).
The stderr message lands on log line 1 because of the buffering artifact,
not because it happened first.

Consequence for the 17 kctool path: the N112 target set for the 17 donor
is 9, not 10. Any 17-track kctool runbook / target list must exclude
TopCase (it is already there, plist-only, nothing to graft).

## 3. The remaining unresolved values

### A17 — 9 unique / 10 occurrences

| Value | In kext(s) | Also unresolved in 18 baseline |
|---|---|---|
| `0xfffffff006cd2518` | IOBorealisOwl, MaggieARCAudio (2 slots) | A7: 2 occurrences; B6: 1 |
| `0xfffffff006d97fb8` | IOBorealisOwl | A7: 1; B6: 1 |
| `0xfffffff006de3870` | C26Charger | A7: 1; B6: 1 |
| `0xfffffff006e51ac8` | CS42L71Audio | A7: 1; B6: 0 |
| `0xfffffff006dff160` | HIDTransportUART | A7: 1; B6: 0 |
| `0xfffffff006dff1f8` | HIDTransportUART | A7: 1; B6: 0 |
| `0xfffffff006dffb58` | HIDTransportUART | A7: 1; B6: 0 |
| `0xfffffff006dff150` | HIDTransportUART | A7: 1; B6: 0 |
| `0xfffffff006cddf80` | MaggieARCAudio | A7: 1; B6: 0 |

### B17 — 3 unique / 3 occurrences

`0xfffffff006cd2518` (IOBorealisOwl), `0xfffffff006d97fb8`
(IOBorealisOwl), `0xfffffff006de3870` (C26Charger). All three are
N112-relevant, and all three were also unresolved in B6.

### Overlap with the 18 baseline

**All 9 A17 values were also unresolved in A7, and all 3 B17 values were
also unresolved in B6.** The 17 leftovers are a strict subset of the 18
baseline's hard cases — no new unresolved source values in these two
comparisons. Of the 9 A17
values, 6 are in iPhone 7-only kexts (CS42L71Audio 1, HIDTransportUART 4,
MaggieARCAudio 1) and are N112-irrelevant; the N112-relevant leftover
count for the 17 track is effectively **3**.

## 4. Clean-mode gate still holds

B17 targets in clean mode (`KCTOOL_ALLOW_UNRESOLVED` unset — the code
checks presence with `getenv`, so `env -u KCTOOL_ALLOW_UNRESOLVED` is
the exact reproduction): exit 1, no output file (`runB17clean.log`;
"Phase 2: 4 deferred fixups retried, 1 resolved, 3 still unresolved").
A kctool-built 17 kernelcache is still not producible until the
remaining fixups resolve.

## 5. What this implies for the 17 kctool path

1. **The 17-first premise is confirmed quantitatively.** Grafting the
   same targets (A: 13; B: the same nine executable targets, plus a
   codeless TopCase entry only in B6's graft list) from the same Darwin
   23 source into a Darwin 23 donor instead of a Darwin 24 donor
   collapses the fixup problem by ~90% or more in both verifications
   (A: 105 → 9; B: 30 → 3), as observed with these donors. The
   comparison changes donor contents as well as Darwin generation, so
   it cannot isolate how much of the reduction the version jump alone
   caused. Phase 2 deferred counts tell the same story: A 299 → 12,
   B 60 → 4.
2. **The remaining scale is 3, not 30.** A kctool-built 17 kernelcache
   (N112 target set) is 3 fixups away from clean output. Those 3 are the
   same hard cases as in 18 — they survived the generation change.
   Three pointer slots block this B17 clean run. Their causes and
   remedies remain open (classification not done here — see §6), so no
   new-method requirement is established yet.
3. **The 17 target set is 9.** TopCase must be excluded from 17-track
   target lists (§2); it is already in the donor.
4. **No new failure modes.** Nothing in the 17 runs points to a
   17-specific kctool defect; the tool behaved identically apart from
   the counts (and the TopCase duplicate-target refusal, which is
   pre-existing behavior, not a 17 bug).

## 6. Open items

- Classify the 3 remaining B17 values (code vs data, which §3 class of
  the 18 report they belong to). Not done here.
- The 3 values need new resolution methods; the 18 report §6 item 1
  still applies, at 1/10th the scale.
- Diagnostic-mode outputs (`verify-a17`, `verify-b17`) are invalid
  (zeroed pointers); no bootable kctool-built 17 kernelcache exists yet.
  Neither diagnostic output establishes bootability; device boot remains
  unproven either way.

## 7. Files

- This doc: `docs/kctool-17-baseline.md`.
- Work directory (gitignored, on disk only):
  `build/scratch/kctool-baseline17/` — `kctool` (binary built from HEAD
  `fb5e3cd`), `runA17.log` (1,379 lines), `runB17.log` (544 lines),
  `runB17clean.log` (478 lines), `verify-a17` (46,227,456 B),
  `verify-b17` (45,785,088 B), `targets-n112-17.txt` (9 targets).
- Inputs (unchanged): `build/17/kernelcache.decompressed.bin`,
  `build/scratch/kc17.im4p.decompressed`, `tools/kc-tool/targets-13.txt`,
  `tools/kc-tool/targets-n112.txt`.
- 18 baseline for comparison: `docs/kctool-fixup-report.md` §1,
  `build/scratch/runA7.log` (178 occurrences / 105 unique),
  `build/scratch/runB6.log` (46 occurrences / 30 unique).
- Not archived with this doc: the ten-target failure log and the exit
  statuses (failure observed: exit 1, no output file; see §2). Future
  runs should save the failure log, exit statuses, and fresh-path
  existence checks alongside this inventory.

## Overnight review (2027-01-01)

Codex review: `~/workspace/ipod18-review-codex-overnight-baseline17.md`
(30,927 tokens). Verdict: NEEDS FIXES. All numerical results reproduced
(hashes, fixup counts, overlap, clean-mode refusal). Corrections applied
in the fix commit for this review:

- Command block fixed: the build line failed from the work directory
  (relative source path assumed the repo root); the setup now pins the
  source with `git show fb5e3cd:tools/kc-tool/kctool.c`, and the verify
  commands redirect to their named logs.
- Conclusions narrowed: "same kexts" corrected for B (nine executable
  targets plus a codeless TopCase entry only in B6's list); the
  reduction is reported as observed with these donors (donor contents
  and Darwin generation both change, so the version jump's causal
  share is not isolated); "no new failure modes" replaced with "no new
  unresolved source values in these two comparisons"; the new-method
  requirement replaced with "three pointer slots block this B17 clean
  run, causes and remedies open"; "neither diagnostic output
  establishes bootability" added.
- Provenance: date labelled JST with the commit's UTC date; the saved
  binary matches a rebuild from `fb5e3cd` (kctool.c last changed by
  `7038696`); the historical clean-tree claim kept only as an author
  observation; `kctool.c` L1899 cited at `fb5e3cd`.
- Clean mode now states the exact reproduction (`env -u
  KCTOOL_ALLOW_UNRESOLVED`); the ten-target failure log and exit
  statuses are noted as not archived.

Still unverified: original HEAD/working-tree cleanliness, historical
build directory, device behaviour, and whether any particular new
resolution method is needed.
