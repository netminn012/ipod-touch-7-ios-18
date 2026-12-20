#!/usr/bin/env python3
"""Generate the N112 (iPod touch 7, 2GB RAM) jetsam properties plist.

Base: com.apple.jetsamproperties.J171.plist from iPadOS 18.7.12 (22H390) rootfs
      (iPad 7, J171AP, 3GB RAM), extracted to
      build/rootfs/extracted/com.apple.jetsamproperties.J171.plist/.

Method: MB-valued per-process memory limits are scaled by 2/3 (the RAM ratio
2GB / 3GB), rounded to the nearest integer, minimum 1. Everything else is
kept byte-for-byte identical in parsed content:
  - scaled: ActiveHardMemoryLimit, ActiveSoftMemoryLimit,
    InactiveHardMemoryLimit, InactiveSoftMemoryLimit,
    DarkBootSystemUIHardLimit,
    ExternalExtension_NonUIHardMemoryLimit, ExternalExtension_UIHardMemoryLimit,
    PosterProvider_*SoftMemoryLimit (6 keys)
  - NOT scaled: -1 (unlimited) values, 0, AddressLimit (virtual address space,
    not RAM), LogicalWritesLimit (flash-write budget, not RAM),
    HardPortLimit / SoftPortLimit (Mach port counts),
    MallocMaxMagazines (malloc config), ThreadLimit, JetsamPriority,
    UserReclaimableLimit / KernelHighWaterMark (percentages of total RAM),
    all booleans and strings.
  - No entries are added or removed (J171 has no explicit SpringBoard entry;
    none is invented).

Output: build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist
        (binary plist, same format as the source).

Status of the output: implemented, statically verified (re-parse + structure
diff + spot checks, see docs/jetsam-n112-report.md). Whether the system picks
up the N112 file at boot (board-id lookup mechanism) is
needs-device-verification.
"""
import plistlib
import sys
from pathlib import Path

WORKSPACE = Path(__file__).resolve().parent.parent
SRC = (WORKSPACE / "build/rootfs/extracted/com.apple.jetsamproperties.J171.plist"
       / "com.apple.jetsamproperties.J171.plist")
DST_DIR = WORKSPACE / "build/rootfs/n112-jetsam"
DST = DST_DIR / "com.apple.jetsamproperties.N112.plist"

SCALE_NUM, SCALE_DEN = 2, 3

# MB-valued memory-limit keys to scale (only when int > 0; -1 means unlimited).
SCALE_KEYS = {
    "ActiveHardMemoryLimit",
    "ActiveSoftMemoryLimit",
    "InactiveHardMemoryLimit",
    "InactiveSoftMemoryLimit",
    "DarkBootSystemUIHardLimit",
    "ExternalExtension_NonUIHardMemoryLimit",
    "ExternalExtension_UIHardMemoryLimit",
    "PosterProvider_EditingSoftMemoryLimit",
    "PosterProvider_Rendering_EntitledSoftMemoryLimit",
    "PosterProvider_Rendering_NominalSoftMemoryLimit",
    "PosterProvider_Rendering_PhotosSoftMemoryLimit",
    "PosterProvider_Updating_EntitledSoftMemoryLimit",
    "PosterProvider_Updating_PhotosSoftMemoryLimit",
}


def scale_value(v: int) -> int:
    """Scale a positive MB limit by 2/3, rounded, minimum 1."""
    return max(1, round(v * SCALE_NUM / SCALE_DEN))


def walk(node, path, scaled):
    if isinstance(node, dict):
        return {k: walk(v, f"{path}/{k}", scaled) for k, v in node.items()}
    if isinstance(node, list):
        return [walk(v, f"{path}[{i}]", scaled) for i, v in enumerate(node)]
    if isinstance(node, int) and not isinstance(node, bool):
        # The dict key of this leaf is the last path component.
        key = path.rsplit("/", 1)[-1]
        if key in SCALE_KEYS and node > 0:
            new = scale_value(node)
            scaled.append((path, node, new))
            return new
    return node


def main() -> int:
    with open(SRC, "rb") as f:
        src = plistlib.load(f)
    scaled = []
    out = walk(src, "", scaled)
    DST_DIR.mkdir(parents=True, exist_ok=True)
    with open(DST, "wb") as f:
        plistlib.dump(out, f, fmt=plistlib.FMT_BINARY)

    # --- verification: re-parse and compare structure ---
    with open(DST, "rb") as f:
        check = plistlib.load(f)

    def structure(node):
        if isinstance(node, dict):
            return {k: structure(v) for k, v in node.items()}
        if isinstance(node, list):
            return [structure(v) for v in node]
        return type(node).__name__

    assert structure(check) == structure(src), "structure mismatch"
    assert check != src, "output identical to source (nothing scaled?)"

    # Spot checks: (category path, process, key) -> expected scaled value.
    def get(d, *keys):
        for k in keys:
            d = d[k]
        return d

    v4 = check["Version4"]
    checks = [
        (("Daemon", "Override", "com.apple.wifid", "ActiveSoftMemoryLimit"), 11),
        (("Daemon", "Override", "com.apple.wifid", "InactiveHardMemoryLimit"), 7),
        (("XPCService", "Override", "com.apple.WebKit.GPU", "ActiveSoftMemoryLimit"), 200),
        (("System", "Override", "Global", "DarkBootSystemUIHardLimit"), 100),
        (("System", "Override", "Global", "UserReclaimableLimit"), 65),
        (("System", "Override", "Global", "KernelHighWaterMark"), 82),
    ]
    for keys, expected in checks:
        got = get(v4, *keys)
        assert got == expected, f"{keys}: got {got}, expected {expected}"

    # No -1 (unlimited) may have changed: count them in source vs output.
    def count_neg(node):
        if isinstance(node, dict):
            return sum(count_neg(v) for v in node.values())
        if isinstance(node, list):
            return sum(count_neg(v) for v in node)
        return 1 if isinstance(node, int) and not isinstance(node, bool) and node == -1 else 0

    assert count_neg(check) == count_neg(src), "-1 count changed"

    print(f"scaled entries: {len(scaled)}")
    print(f"wrote {DST} ({DST.stat().st_size} bytes)")
    print("structure identical to J171; spot checks passed; -1 count unchanged")
    return 0


if __name__ == "__main__":
    sys.exit(main())
