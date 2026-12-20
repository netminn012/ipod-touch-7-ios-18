# iPod touch 7 — iPadOS 18 / iOS 18 Port (N112AP, A10)

Boot iPadOS 18.7.12 (from the iPad 7) on the iPod touch 7, and adapt the
iPhone 7 iOS 18 method so it behaves like iOS instead of iPadOS.

**Status: work in progress. Nothing boots yet.** All work so far is static
analysis, builds, and verification inside a Linux VM. No device has been
flashed, wiped, or restored by this project, and no boot attempt has been
made. See [Current state](#current-state) for exactly where things stand.

---

## Goal

The iPod touch 7 (iPod9,1, board N112AP, A10 Fusion, 2 GB RAM) officially
ends at iOS 15.8.8. The iPad 7 (J171AP, same A10 Fusion) officially runs
iPadOS 18.7.12 — the only A10 device that does. This project ports the
iPad 7's iPadOS 18.7.12 userland and kernel to the iPod touch 7, using the
same checkm8 / palera1n fakefs approach as the iPad 6 iPadOS 18 port, and
adapts the iPhone 7 iOS 18 method so the result behaves like iOS (small
screen, iPhone apps) instead of iPadOS.

Two stages:

1. **Boot demo** — reach SpringBoard (or the activation screen) and SSH.
   This is the realistic near-term goal.
2. **Practical use** — a usable home screen. This is blocked on the
   Activation Lock / Setup Assistant problem (see below) and is tracked
   as a separate stage.

## Why this might work

- The donor exists: iPad 7 is the only A10 device officially on iPadOS 18,
  so a T8010 iOS 18 kernel, SEP firmware, and iBoot really exist in
  Apple's IPSW. The job is adapting real binaries to another board, not
  inventing them.
- Precedent: asdfugil's iPad 6 iPadOS 18 port (A10, 2 GB) boots with
  Wi-Fi/Bluetooth working. "A10 + 2 GB runs 18" is proven.
- Precedent for the iOS variant: amy-and-nicole's iPhone 7 iOS 18 port
  (published 2026-12-18) runs iOS 18.7.12 on iPhone 7/7 Plus using the
  iPad 7's userland and kernel plus the iPhone's own drivers, DeviceTree,
  and iPhone SE 2 files. The same recipe applies to the iPod, minus the
  cellular/modem parts.
- Same silicon: N112, J171, and iPhone 7 (d10ap/d11ap) are all CPID 0x8010
  (T8010). The SEP flow branches on SoC number, so the iPhone 7 / iPad 6
  SEP tooling (`sep_racer`, `sep_flag 0x12`) applies here too.

## Current state (2026-12-20)

### Done (statically verified in the VM)

- Rootfs + Cryptex decryption: AEA `.dmg.aea` decryption and APFS
  extraction work (`tools/apfs-extract/`). Rootfs 384,466 paths, Cryptex
  2,899 paths extracted.
- KPF: palera1n KPF patched for `iPod9,1`, built
  (`build/tools/kpf/checkra1n-kpf-pongo`).
- Pongo.bin (Turdus) + jbinit `ramdisk.dmg` / `binpack.dmg`: built.
  Hashes in `logs/pongo-artifacts.sha256` and `logs/jbinit-artifacts.sha256`.
- Trustcache v2 format resolved: 24-byte header, 24-byte entries,
  `cdhash` = first 20 bytes of SHA-256(CodeDirectory). All 119 entries
  matched against real binaries.
- dyld / apticket: dyld does not verify the apticket before graft; the
  only verification is the kernel-side graft syscall (549). (One open
  question: dyld also passes the apticket buffer to AMFI, so AMFI-side
  manifest checks are still unconfirmed.)
- iBoot64Patcher: sigcheck pattern and `find_check_bootmode` reproduced
  in Python against the decrypted LLB. The patcher itself has not been
  built or applied yet.
- DeviceTree draft v2: N112 (15.8.8) base + J171 (18.7.12) nodes
  transplanted, phandle collisions fixed, 221 checks pass, 0 fail
  (`build/devicetree/DeviceTree.n112-ios18-draft.bin`).
- Display investigation: the DT carries no panel timing, so resolution
  cannot block boot. Display life/death hinges on four drivers in the
  iPad 7 18.7.12 kernelcache (`mipi-dsim-1`, `lcd,pinot`,
  `display-pmu,chestnut`, `backlight,lm3534`) — still unchecked.
- F-1 resolved: the iOS 15 base stays rootless; `palera1n -fp` boots the
  iPadOS 18 fakefs. No wipe is needed, so the Activation Lock brick risk
  for this route is gone. **Wiping remains forbidden.**
- iPhone 7 iOS 18 adaptation plan: `docs/iphone7-ios18-adaptation.md`,
  reviewed by an independent agent pass (see §8 of that doc for the
  correction history).

### Blocked / remaining (in priority order)

1. Extract the stock iPad 7 18.7.12 `kernelcache.release.ipad7c` and check
   the four display drivers (decides whether the screen can light up).
2. `kc_tool` (or an equivalent): the iPhone 7 repo ships prebuilt
   kernelcaches but no tool to build one. Without it, the N112
   kernelcache cannot be assembled.
3. `sep_racer` v1.0.4: not obtained (`sep.lol` is unreachable from this
   VM; it must come via a PC).
4. Pre-device gates: backup (G-4), on-device blob dump for a real
   apticket (G-5; the staged Xystem currently holds a dummy), 20 GB+
   free space (G-6). 15.8.8 signing rechecked 2026-12-20: still signed,
   the only signed 15.x version.
5. Fetch the N112 iOS 15.8.8 IPSW (not in this repo) for the N112
   15-files (camera, audio, Wi-Fi BCM4345, thermal, AOP).
6. Port `dt_add17.py` / `dt_add18.py` to N112 and unify the approach
   (`cryptex1/current` vs `currend`, `orig-fs`, `kernelcache.bak`).
7. Activation Lock (stage 2): the target iPod is Activation Locked with
   no Apple ID available. Boot demo is expected to work; practical use
   needs a Setup Assistant bypass, which is unresearched for 18.

## How it works

Donor iPad 7 (J171) iPadOS 18.7.12 provides the kernel, userland, and
Cryptex. The iPod's own iOS 15.8.8 provides the DeviceTree base and the
board-specific drivers and files. checkm8 + PongoOS + a patched LLB boot
a palera1n fakefs (Xystem volume) holding the 18 system; a custom sepOS
(iPad Pro 2 17.7, patched for T8010) is sent with `sep_racer`. iPhone
files (from iPhone SE 2) are overlaid to make the result behave like iOS;
the iPod skips the cellular/modem parts entirely.

Details live in `docs/`: `NEXT_STEPS.md` (stages and gates),
`fakefs-xystem-design.md`, `xystem-build-runbook.md`,
`cryptex-design.md`, `stageA-rootfs-report.md`,
`ibootpatcher-static-repro.md`, `display-investigation.md`, and
`iphone7-ios18-adaptation.md`.

## Repository layout

```
README.md
docs/                  # design docs, reports, readiness ledger
scripts/               # analysis tools (DT parse/transplant, trustcache,
                       #   LLB, IPSW partial download, Xystem staging)
patches/               # kpf-ipod9_1.patch, ibootpatch2 avef fix
build/devicetree/      # N112 iOS 18 DeviceTree draft v2 (+ v1, roundtrips)
build/tools/           # self-built Pongo.bin, jbinit, KPF, openra1n, iBootPatch2
build/rootfs/n112-jetsam/  # N112 jetsam properties (2 GB, J171-based)
logs/*.sha256          # artifact hashes
```

## What is NOT in this repo

- No Apple firmware: no IPSWs, no kernelcaches, no rootfs images, no
  Cryptex images, no sepOS binaries. Fetch them from Apple yourself.
  The 30 GB extracted rootfs and the 3.8 GB staging area are excluded
  by `.gitignore` on purpose.
- No `sep_racer` binary (fetch from sep.lol yourself).
- No per-device files (no ECIDs, no aptickets, no blobs).
- No upstream sources: `tools/` in the working tree holds clones of
  PongoOS, jbinit, openra1n, etc. for reference; they are not committed
  here. See `docs/SOURCE_AUDIT.md` for where each piece came from.

## Warnings

- **Experimental.** Nothing here has booted on a device. Expect failure
  modes, and expect to restore.
- **Tethered boot.** Every boot needs a PC and a pwned DFU. There is no
  untethered path for N112.
- **Activation Lock.** This project cannot remove Activation Lock and
  does not try. If your iPod is locked and you have no Apple ID for it,
  the port can at most demonstrate a boot; it will stop at Setup
  Assistant. Do not use this on a device you need.
- **Do not wipe, restore, or erase the device.** The whole design keeps
  iOS 15 on its own volume so you can roll back. Deleting the 15
  kernelcache or the 15 system volume destroys the rollback path.
- **No support.** Issues and PRs are welcome if they are about the
  research, but nobody here owes you a working phone.

## Credits

- asdfugil (Nick Chan) — iPad 6 iPadOS 18 port, `openra1n`, iBootPatch2.
- amy-and-nicole — iPhone 7 iOS 18 (and iOS 16) ports.
- pwnerblu — iPhone SE iOS 16 port, the method donor.
- palera1n team, checkra1n team — palera1n, PongoOS, KPF.
- turdus merula team (sep.lol) — `sep_racer`.
- khanhduytran0 — `devicetree-parse`.
- verygenericname — `SSHRD_Script`.
- blacktop — `ipsw` (AEA decryption).
- LukeZGD — Legacy-iOS-Kit.

## References

- iPad 6 iPadOS 18: https://github.com/asdfugil/ipad6-ipados18
- iPhone 7 iOS 18: https://github.com/amy-and-nicole/iphone-7-7p-ios-18
- iPhone SE iOS 16: https://github.com/pwnerblu/iphonese-ios16
- palera1n: https://palera.in
- ipsw.me (signing status): https://ipsw.me
