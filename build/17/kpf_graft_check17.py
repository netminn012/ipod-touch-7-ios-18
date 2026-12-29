#!/usr/bin/env python3
"""KPF graft pattern static check against the real iPad 7 iPadOS 18.7.12 kernelcache.

Replicates, statically, what PongoOS KPF does at runtime for the two
ipad6_ipados18-gated graft patches in checkra1n/kpf/main.c
(kpf_apfs_patches(), tools/kpf-build/PongoOS-iOS15/checkra1n/kpf/main.c):

  1. "apfs_graft_new"      (required=true)  - single-insn ubfx match,
     callback kpf_apfs_root_hash_new()      (main.c L1096-1116)
  2. "handle_fsioc_graft_new" (required=true) - 7-insn mov sequence,
     callback kpf_apfs_handle_fsioc_graft_new() (main.c L1119-1135)

Runtime scope: both patches are registered on the APFS patchset and applied
with xnu_pf_apply(apfs_text_exec_range) where
apfs_text_exec_range = xnu_pf_section(apfs_header, "__TEXT_EXEC", "__text")
(main.c L2513-2516, L2776-2777). So the runtime-relevant search scope is the
__TEXT_EXEC.__text section of com.apple.filesystems.apfs in the prelinked
kernelcache build/17/kernelcache.decompressed.bin.

Secondary checks (same boot path, not graft):
  * "apfs_patch_mount" 5-insn pattern + callback string resolution
    ("%s:%d: not allowed to mount as root\n" via adrp+add)
  * anchor strings in APFS __TEXT.__cstring:
    root_hash_string, graft_image4_string, apfs_vfsop_mount_string,
    livefs_string, "rootvp not authenticated after mounting"
  * Darwin/xnu version string of the kernelcache

This is STATIC only: it cannot prove the runtime behaviour (KASLR slide,
Pongo's JIT patch application, kext load order). A PASS here means the
patterns the KPF looks for exist at the right place with the right
surrounding instructions; a FAIL means the patch would panic / not fire
at boot.

Usage: python3 scripts/kpf_graft_check.py
Exit 0 if both graft patterns have exactly one callback-passing candidate
inside APFS __TEXT_EXEC.__text, else 1.
"""

import struct
import sys
from pathlib import Path

WS = Path(__file__).resolve().parent.parent
KC = Path("/home/hatch/workspace/ipod-touch7-ios18-port/build/17/kernelcache.decompressed.bin")
KPF = WS / "build/tools/kpf/checkra1n-kpf-pongo"

# ---------------------------------------------------------------- Mach-O parsing

def parse_fat(data):
    magic = struct.unpack(">I", data[:4])[0]
    if magic == 0xCAFEBABE:
        nfat = struct.unpack(">I", data[4:8])[0]
        for i in range(nfat):
            cputype, _, off, size, _align = struct.unpack(">IIIII", data[8 + i * 20: 28 + i * 20])
            if cputype == 0x0100000C:  # CPU_TYPE_ARM64
                return off, size
        raise SystemExit("no arm64 slice in fat binary")
    return 0, len(data)


class MachO:
    """Minimal Mach-O 64 parser over a bytes object at a given base offset."""

    def __init__(self, data, base=0):
        self.data = data
        self.base = base
        (self.magic, self.cputype, self.cpusubtype, self.filetype,
         self.ncmds, self.sizeofcmds, self.flags, self.reserved) = struct.unpack_from(
            "<IIIIIIII", data, base)
        assert self.magic == 0xFEEDFACF, f"bad magic {self.magic:#x} at {base:#x}"
        self.segments = []   # (segname, vmaddr, vmsize, fileoff, filesize, sections)
        self.sections = {}   # (segname, sectname) -> (addr, size, offset, seg_fileoff)
        off = base + 32
        for _ in range(self.ncmds):
            cmd, cmdsize = struct.unpack_from("<II", data, off)
            if cmd == 0x19:  # LC_SEGMENT_64
                (segname, vmaddr, vmsize, fileoff, filesize, maxprot, initprot,
                 nsects, segflags) = struct.unpack_from("<16sQQQQIIII", data, off + 8)
                segname = segname.rstrip(b"\0").decode()
                sects = []
                soff = off + 72
                for _ in range(nsects):
                    (sname, sseg, saddr, ssize, soffset, salign, sreloff, snreloc,
                     sflags, _r1, _r2, _r3) = struct.unpack_from(
                        "<16s16sQQIIIIIIII", data, soff)
                    sname = sname.rstrip(b"\0").decode()
                    sseg = sseg.rstrip(b"\0").decode()
                    self.sections[(sseg, sname)] = (saddr, ssize, soffset, fileoff)
                    sects.append((sname, saddr, ssize, soffset))
                    soff += 80
                self.segments.append((segname, vmaddr, vmsize, fileoff, filesize, sects))
            off += cmdsize

    def section_fileoff(self, seg, sect):
        """Effective file offset of a section's data.

        In a prelinked kernelcache a kext's __TEXT segment has fileoff == 0
        and its section offsets are relative to the kext header's file
        position (self.base); every other segment's offsets are absolute.
        """
        addr, size, off, seg_fileoff = self.sections[(seg, sect)]
        if seg_fileoff == 0:
            return self.base + off
        return off

    def va_to_off(self, va):
        """Map a (possibly slide-less) kernel VA to a file offset."""
        va &= 0x0000FFFFFFFFFFFF  # strip 0xffff000000000000 tag if present
        for _seg, vmaddr, vmsize, fileoff, _fsize, _sects in self.segments:
            vmaddr &= 0x0000FFFFFFFFFFFF
            if vmaddr <= va < vmaddr + vmsize:
                return fileoff + (va - vmaddr)
        return None

    def read_at_va(self, va, size):
        off = self.va_to_off(va)
        if off is None:
            return None
        return self.data[off:off + size]

    def section(self, seg, sect):
        return self.sections.get((seg, sect))


def sxt(value, bits):
    value &= (1 << bits) - 1
    if value & (1 << (bits - 1)):
        value -= 1 << bits
    return value


def adrp_off(insn):
    return sxt(((((insn >> 5) & 0x7FFFF) << 2) | ((insn >> 29) & 0x3)) << 12, 33)


# ---------------------------------------------------------------- find_*_insn (main.c L78-104)

def find_next_insn(words, start, count, insn, mask):
    """Replicates find_next_insn: checks words[start .. start+count-1]."""
    for i in range(start, min(start + count, len(words))):
        if (words[i] & mask) == (insn & mask):
            return i
    return None


def find_prev_insn(words, start, count, insn, mask):
    """Replicates find_prev_insn: checks words[start .. start-count+1]."""
    for i in range(start, max(start - count, -1), -1):
        if i < 0:
            return None
        if (words[i] & mask) == (insn & mask):
            return i
    return None


# ---------------------------------------------------------------- graft patterns (main.c L1410-1448)

GRAFT_A_MATCH = 0xD3430C02   # ubfx x2, xN, #3, #1
GRAFT_A_MASK = 0xFFFFFC1F

GRAFT_B_MATCHES = [
    0xAA1003E0,  # mov x0, x{16-31}
    0xAA1003E1,  # mov x1, x{16-31}
    0xAA1003E3,  # mov x3, x{16-31}
    0xD2800004,  # mov x4, #0
    0xD2800005,  # mov x5, #0
    0xAA1003E6,  # mov x6, x{16-31}
    0x14000000,  # b
]
GRAFT_B_MASKS = [
    0xFFF0FFFF,
    0xFFF0FFFF,
    0xFFF0FFFF,
    0xFFFFFFFF,
    0xFFFFFFFF,
    0xFFF0FFFF,
    0xFC000000,
]

MOUNT_MATCHES = [0x90000000, 0x91000000, 0x94000000, 0x12000020, 0x14000000]
MOUNT_MASKS = [0x9F00001F, 0xFFC003FF, 0xFC000000, 0x9F7FFC20, 0xFC000000]
MOUNT_STRING = b"%s:%d: not allowed to mount as root\n"

ANCHOR_STRINGS = {
    "root_hash_string": b"%s:%d: %s Failed to authenticate root hash (volume type %d): %d\n",
    "graft_image4_string": b"%s:%d: %s Failed to validate image4 payload and manifest for grafting: %d\n",
    "apfs_vfsop_mount_string": b"Updating mount to read/write mode is not allowed\n",
    "livefs_string": b"Rooting from the live fs of a sealed volume is not allowed on a RELEASE build",
    "rootvp_string": b"rootvp not authenticated after mounting",
}


def main():
    data = KC.read_bytes()
    print(f"kernelcache: {KC} ({len(data)} bytes)")
    print(f"sha256: {__import__('hashlib').sha256(data).hexdigest()}")
    fat_off, fat_size = parse_fat(data)
    print(f"fat arm64 slice offset: {fat_off:#x} size: {fat_size:#x}")
    # All Mach-O offsets inside the slice are slice-relative: work on the slice.
    data = data[fat_off:fat_off + fat_size]
    kc = MachO(data, 0)

    # --- kernel version string
    idx = data.find(b"Darwin Kernel Version 24")
    ver = data[idx:idx + 200].split(b"\x00")[0].decode(errors="replace") if idx >= 0 else "NOT FOUND"
    print(f"kernel version string: {ver}")
    xnu_idx = data.find(b"xnu-10063")
    print(f"xnu-10063 marker present: {xnu_idx >= 0}")

    # --- locate APFS kext via __PRELINK_INFO.__info
    # This kernelcache has no __kmod_info/__kmod_start sections; the prelink
    # info is a single XML plist fragment (__info) with a
    # _PrelinkInfoDictionary array of per-kext dicts (ID/IDREF attributes,
    # hex integers, occasional empty <integer/> -- plistlib cannot parse it,
    # so split top-level dicts by balanced <dict> tags and regex within each).
    import re
    info_sec = kc.section("__PRELINK_INFO", "__info")
    if not info_sec:
        print("FATAL: __PRELINK_INFO.__info not found")
        return 1
    info = data[info_sec[2]:info_sec[2] + info_sec[1]].rstrip(b"\0")
    arr_start = info.find(b"<key>_PrelinkInfoDictionary</key>")
    arr_start = info.find(b"<array>", arr_start)
    if arr_start < 0:
        print("FATAL: _PrelinkInfoDictionary array not found in __info")
        return 1
    # split top-level <dict> elements of the array by tag depth
    dicts = []
    i = arr_start + len(b"<array>")
    depth = 0
    cur = None
    tag_re = re.compile(rb"</?dict>")
    while True:
        m = tag_re.search(info, i)
        if not m:
            break
        tag = m.group(0)
        if tag == b"<dict>":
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
    print(f"prelink info dicts: {len(dicts)}")
    apfs_va = None
    apfs_ver = None
    for d in dicts:
        m_id = re.search(rb"<key>CFBundleIdentifier</key>\s*<string>([^<]+)</string>", d)
        if not m_id or m_id.group(1) != b"com.apple.filesystems.apfs":
            continue
        m_addr = re.search(rb"<key>_PrelinkExecutableLoadAddr</key>\s*<integer[^>]*>([^<]+)</integer>", d)
        m_ver = re.search(rb"<key>CFBundleVersion</key>\s*<string>([^<]+)</string>", d)
        if m_addr:
            apfs_va = int(m_addr.group(1), 0)
        if m_ver:
            apfs_ver = m_ver.group(1).decode(errors="replace")
        break
    if apfs_va is None:
        print("FATAL: com.apple.filesystems.apfs not found in __info")
        return 1
    print(f"APFS kext: load VA={apfs_va:#x} version={apfs_ver}")

    apfs_off = kc.va_to_off(apfs_va)
    apfs = MachO(data, apfs_off)
    text = apfs.section("__TEXT_EXEC", "__text")
    cstr = apfs.section("__TEXT", "__cstring")
    if not text:
        print("FATAL: APFS __TEXT_EXEC.__text not found")
        return 1
    t_addr, t_size, _t_off, _t_seg = text
    # NOTE: the kext header's own section fileoff values are NOT absolute
    # kernelcache offsets (they are the pre-prelink layout). The reliable
    # mapping is the KERNEL's segment map (what xnu_va_to_ptr uses at
    # runtime): APFS __text VA 0xfffffff00665f000 lives in __PLK_TEXT_EXEC.
    t_off = kc.va_to_off(t_addr)
    assert t_off is not None, "APFS __text VA not covered by kernel segments"
    print(f"APFS __TEXT_EXEC.__text: VA={t_addr:#x} size={t_size} ({t_size // 4} insns) fileoff={t_off:#x} (kernel segment map; kext header claims {apfs.section_fileoff('__TEXT_EXEC', '__text'):#x})")
    words = struct.unpack_from(f"<{t_size // 4}I", data, t_off)
    if cstr:
        c_off = kc.va_to_off(cstr[0])
        assert c_off is not None
        print(f"APFS __TEXT.__cstring: VA={cstr[0]:#x} size={cstr[1]} fileoff={c_off:#x}")
        cstr_bytes = data[c_off:c_off + cstr[1]]
    else:
        cstr_bytes = b""
        print("APFS __TEXT.__cstring: NOT FOUND")

    def va_of(idx):
        return t_addr + idx * 4

    # --- graft pattern A: apfs_graft_new (ubfx), callback kpf_apfs_root_hash_new
    print("\n== graft A: apfs_graft_new (ubfx x2, xN, #3, #1) ==")
    a_raw = [i for i, w in enumerate(words) if (w & GRAFT_A_MASK) == GRAFT_A_MATCH]
    print(f"raw masked matches in APFS __text: {len(a_raw)}")
    a_pass = []
    for i in a_raw:
        b = find_prev_insn(words, i, 3, 0x14000000, 0xFC000000)  # b within [i-2..i]
        cbz = find_next_insn(words, i, 10, 0x34000000, 0xFF00001F)  # cbz w0 within [i..i+9]
        ok = b is not None and cbz is not None and (words[cbz - 1] & 0xFC000000) == 0x94000000
        print(f"  +{i * 4:#x} VA={va_of(i):#x} insn={words[i]:#08x} "
              f"prev_b={'+' + hex((b - i) * 4) if b is not None else None} "
              f"cbz_w0={'+' + hex((cbz - i) * 4) if cbz is not None else None} "
              f"cbz[-1]=bl={cbz is not None and (words[cbz - 1] & 0xFC000000) == 0x94000000} "
              f"=> callback {'PASS' if ok else 'reject'}")
        if ok:
            a_pass.append(i)
    print(f"callback-passing candidates: {len(a_pass)} (runtime needs exactly 1; "
          f"callback panics if a 2nd one fires)")

    # --- graft pattern B: handle_fsioc_graft_new, callback kpf_apfs_handle_fsioc_graft_new
    print("\n== graft B: handle_fsioc_graft_new (7-insn mov sequence) ==")
    b_raw = []
    for i in range(len(words) - 6):
        if all((words[i + j] & GRAFT_B_MASKS[j]) == GRAFT_B_MATCHES[j] for j in range(7)):
            b_raw.append(i)
    print(f"raw masked matches in APFS __text: {len(b_raw)}")
    b_pass = []
    for i in b_raw:
        cbz = find_prev_insn(words, i, 20, 0x34000000, 0xFF00001F)  # cbz w0 within [i-19..i]
        ok = cbz is not None and (words[cbz - 1] & 0xFC000000) == 0x94000000
        print(f"  +{i * 4:#x} VA={va_of(i):#x} seq={['%08x' % words[i + j] for j in range(7)]} "
              f"prev_cbz_w0={'-' + hex((i - cbz) * 4) if cbz is not None else None} "
              f"cbz[-1]=bl={cbz is not None and (words[cbz - 1] & 0xFC000000) == 0x94000000} "
              f"=> callback {'PASS' if ok else 'reject'}")
        if ok:
            b_pass.append(i)
    print(f"callback-passing candidates: {len(b_pass)} (runtime needs exactly 1; "
          f"callback panics if a 2nd one fires with a different cbz)")

    # --- context: raw pattern occurrences in the whole kernelcache file
    print("\n== context: whole-file raw occurrences (outside APFS __text is runtime-irrelevant) ==")
    n_a = sum(1 for off in range(0, len(data) - 4, 4)
              if (struct.unpack_from("<I", data, off)[0] & GRAFT_A_MASK) == GRAFT_A_MATCH)
    print(f"  graft A ubfx pattern in whole file (4-byte aligned scan): {n_a}")
    n_b = 0
    for off in range(0, len(data) - 28, 4):
        w = struct.unpack_from("<7I", data, off)
        if all((w[j] & GRAFT_B_MASKS[j]) == GRAFT_B_MATCHES[j] for j in range(7)):
            n_b += 1
    print(f"  graft B 7-insn pattern in whole file (4-byte aligned scan): {n_b}")

    # --- secondary: apfs_patch_mount pattern + string resolution
    print("\n== secondary: apfs_patch_mount (5-insn) + string resolution ==")
    m_raw = [i for i in range(len(words) - 4)
             if all((words[i + j] & MOUNT_MASKS[j]) == MOUNT_MATCHES[j] for j in range(5))]
    print(f"raw masked matches in APFS __text: {len(m_raw)}")
    for i in m_raw:
        adrp, add = words[i], words[i + 1]
        page = (va_of(i) & ~0xFFF) + adrp_off(adrp)
        off12 = (add >> 10) & 0xFFF
        s_off = kc.va_to_off(page + off12)
        s = data[s_off:s_off + 80].split(b"\0")[0] if s_off is not None else b"<unmapped>"
        print(f"  +{i * 4:#x} VA={va_of(i):#x} adrp/add -> string: {s!r} "
              f"=> {'PASS (anchor string matches)' if s == MOUNT_STRING else 'reject'}")

    # --- anchor strings in APFS __cstring
    print("\n== anchor strings in APFS __TEXT.__cstring ==")
    for name, s in ANCHOR_STRINGS.items():
        hit = cstr_bytes.find(s)
        print(f"  {name}: {'FOUND at cstring+%#x' % hit if hit >= 0 else 'NOT FOUND'}")

    # --- built KPF binary: iPod9,1 + graft constants
    print("\n== built KPF binary ==")
    kpf = KPF.read_bytes()
    print(f"  {KPF} ({len(kpf)} bytes)")
    print(f"  'iPod9,1' string present: {b'iPod9,1' in kpf}")
    for label, val in [("graft A ubfx 0xd3430c02", 0xD3430C02),
                       ("graft B mov x0 0xaa1003e0", 0xAA1003E0),
                       ("graft B mov x4,#0 0xd2800004", 0xD2800004)]:
        needle = struct.pack("<Q", val)
        print(f"  {label} as u64 LE in binary: {kpf.find(needle) >= 0}")

    ok = len(a_pass) == 1 and len(b_pass) == 1
    print(f"\nVERDICT: graft A passing={len(a_pass)}, graft B passing={len(b_pass)} -> "
          f"{'STATIC PASS (exactly one candidate each)' if ok else 'STATIC FAIL / NEEDS REVIEW'}")
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
