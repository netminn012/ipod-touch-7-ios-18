#!/usr/bin/env python3
"""Follow-up to kpf_graft_check.py: explain WHY the graft patterns miss.

1. Locates the whole-file raw occurrences of both graft patterns and names
   the segment/kext that contains each.
2. Finds adrp+add xrefs to the two graft anchor strings
   (root_hash_string, graft_image4_string) inside APFS __TEXT_EXEC.__text
   and prints the instruction indices of the referencing code, so the
   surrounding functions can be disassembled and compared with what the
   KPF callbacks expect (ubfx x2,xN,#3,#1 + cbz w0 + bl / 7-insn mov seq).

Usage: python3 scripts/kpf_graft_why.py
"""
import re
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from kpf_graft_check import MachO, parse_fat, adrp_off, GRAFT_A_MATCH, GRAFT_A_MASK
from kpf_graft_check import GRAFT_B_MATCHES, GRAFT_B_MASKS

WS = Path(__file__).resolve().parent.parent
KC = WS / "build/kernelcache/kernelcache.decompressed"

ROOT_HASH_STR = b"%s:%d: %s Failed to authenticate root hash (volume type %d): %d\n"
GRAFT_IMG4_STR = b"%s:%d: %s Failed to validate image4 payload and manifest for grafting: %d\n"


def main():
    raw = KC.read_bytes()
    fat_off, fat_size = parse_fat(raw)
    data = raw[fat_off:fat_off + fat_size]
    kc = MachO(data, 0)

    # --- whole-file raw hits: which segment contains each
    print("== whole-file raw hits: location ==")
    # graft A
    hits_a = []
    for off in range(0, len(data) - 4, 4):
        if (struct.unpack_from("<I", data, off)[0] & GRAFT_A_MASK) == GRAFT_A_MATCH:
            hits_a.append(off)
    hits_b = []
    for off in range(0, len(data) - 28, 4):
        w = struct.unpack_from("<7I", data, off)
        if all((w[j] & GRAFT_B_MASKS[j]) == GRAFT_B_MATCHES[j] for j in range(7)):
            hits_b.append(off)

    def describe(off):
        for seg, vmaddr, vmsize, fileoff, _fs, _sects in kc.segments:
            vm = vmaddr & 0x0000FFFFFFFFFFFF
            if fileoff <= off < fileoff + vmsize:
                va = vm + (off - fileoff)
                return f"{seg} fileoff+{off - fileoff:#x} VA={va:#x}"
        return "outside any segment"

    for off in hits_a:
        print(f"  graft A hit at slice fileoff {off:#x}: {describe(off)}")
    for off in hits_b:
        print(f"  graft B hit at slice fileoff {off:#x}: {describe(off)}")

    # --- APFS kext location (same method as kpf_graft_check.py)
    info_sec = kc.section("__PRELINK_INFO", "__info")
    info = data[info_sec[2]:info_sec[2] + info_sec[1]].rstrip(b"\0")
    arr_start = info.find(b"<array>", info.find(b"<key>_PrelinkInfoDictionary</key>"))
    dicts, i, depth, cur = [], arr_start + 7, 0, None
    tag_re = re.compile(rb"</?dict>")
    while True:
        m = tag_re.search(info, i)
        if not m:
            break
        if m.group(0) == b"<dict>":
            if depth == 0:
                cur = m.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0 and cur is not None:
                dicts.append(info[cur:m.end()])
                cur = None
            if depth < 0:
                break
        i = m.end()
        if len(dicts) > 400:
            break
    apfs_va = None
    for d in dicts:
        m_id = re.search(rb"<key>CFBundleIdentifier</key>\s*<string>([^<]+)</string>", d)
        if m_id and m_id.group(1) == b"com.apple.filesystems.apfs":
            apfs_va = int(re.search(
                rb"<key>_PrelinkExecutableLoadAddr</key>\s*<integer[^>]*>([^<]+)</integer>",
                d).group(1), 0)
            break
    apfs_off = kc.va_to_off(apfs_va)
    apfs = MachO(data, apfs_off)
    t_addr, t_size, _o, _s = apfs.section("__TEXT_EXEC", "__text")
    t_off = kc.va_to_off(t_addr)  # kernel segment map, not kext header fileoff
    words = struct.unpack_from(f"<{t_size // 4}I", data, t_off)
    c_off = kc.va_to_off(apfs.section("__TEXT", "__cstring")[0])
    c_addr, c_size, _co, _cs = apfs.section("__TEXT", "__cstring")
    cstr = data[c_off:c_off + c_size]

    def va_of(idx):
        return t_addr + idx * 4

    # --- adrp+add xrefs to the two anchor strings
    print("\n== adrp+add xrefs inside APFS __text ==")
    for name, s in [("root_hash_string", ROOT_HASH_STR), ("graft_image4_string", GRAFT_IMG4_STR)]:
        target = c_addr + cstr.find(s)
        print(f"{name}: VA={target:#x} (cstring+{cstr.find(s):#x})")
        refs = []
        for i, w in enumerate(words):
            if (w & 0x9F00001F) == 0x90000000:  # adrp
                page = (va_of(i) & ~0xFFF) + adrp_off(w)
                if page == (target & ~0xFFF):
                    rd = w & 0x1F
                    # next 2 insns: add xRd, xRd, #imm12
                    for j in (1, 2):
                        if i + j >= len(words):
                            break
                        a = words[i + j]
                        if (a & 0xFF800000) == 0x91000000 and (a & 0x1F) == rd \
                                and ((a >> 5) & 0x1F) == rd and ((a >> 10) & 0xFFF) == (target & 0xFFF):
                            refs.append((i, j, rd))
                            break
        if not refs:
            print("  no adrp+add xref found")
        for (i, j, rd) in refs:
            print(f"  xref at text+{i * 4:#x} VA={va_of(i):#x} "
                  f"(adrp x{rd}; add at +{j * 4:#x})")
        # dump raw words around each xref for manual/LLVM disassembly
        for (i, j, rd) in refs:
            lo, hi = max(0, i - 48), min(len(words), i + 48)
            print(f"  -- raw insns text+{lo * 4:#x}..text+{hi * 4:#x} "
                  f"(xref at index {i}, VA base {va_of(lo):#x}) --")
            for k in range(lo, hi):
                mark = " <= xref adrp" if k == i else (" <= xref add" if k == i + j else "")
                print(f"     {va_of(k):#x} (+{k * 4:#x}): {words[k]:08x}{mark}")

    # --- extract APFS __text for external disassembly
    out = WS / "build/kernelcache/apfs_text.bin"
    out.write_bytes(data[t_off:t_off + t_size])
    print(f"\nextracted APFS __text to {out} ({t_size} bytes, VA base {t_addr:#x})")
    print("disassemble e.g.: objdump -D -b binary -m aarch64 --adjust-vma="
          f"{t_addr:#x} {out}")


if __name__ == "__main__":
    main()
