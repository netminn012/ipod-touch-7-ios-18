#!/usr/bin/env python3
"""Compute cdhash candidates for Mach-O binaries and compare with trustcache entries.

cdhash definition (Apple code signing):
  cdhash = hash(CodeDirectory blob), using the CodeDirectory's hashType,
  truncated to 20 bytes if longer. hashType: 1 = SHA-1 (20B native),
  2 = SHA-256 (32B -> first 20B), 3 = SHA-256 truncated slots.
  We compute BOTH SHA-1(CD) and SHA-256(CD)[:20] and report which matches.

Usage:
  python3 cdhash_check.py <trustcache.im4p> <dir-with-mach-o-files>
"""
import hashlib
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from parse_trustcache import parse_im4p, parse_trustcache  # noqa: E402

LC_CODE_SIGNATURE = 0x1D
CSMAGIC_SUPERBLOB = 0xFADE0CC0  # CSMAGIC_EMBEDDED_SIGNATURE (was mistyped 0xFADF1CC0)
CSMAGIC_CODEDIRECTORY = 0xFADE0C02
CSSLOT_CODEDIRECTORY = 0
CSSLOT_ALTERNATE = 0x1000


def is_macho(data: bytes) -> bool:
    if len(data) < 4:
        return False
    magic = struct.unpack_from('<I', data, 0)[0]
    return magic in (0xFEEDFACE, 0xFEEDFACF, 0xCEFAEDFE, 0xCFFAEDFE,
                     0xCAFEBABE, 0xBEBAFECA, 0xCAFEBABF)


def thin_slices(data: bytes):
    """Yield (cpu, offset, size) for each thin Mach-O slice in data."""
    magic = struct.unpack_from('<I', data, 0)[0]
    if magic in (0xFEEDFACE, 0xFEEDFACF):
        yield (0, 0, len(data))
    elif magic in (0xCEFAEDFE, 0xCFFAEDFE):
        yield (0, 0, len(data))
    elif magic in (0xCAFEBABE, 0xBEBAFECA, 0xCAFEBABF):
        # fat: big-endian header
        nfat = struct.unpack_from('>I', data, 4)[0]
        for i in range(nfat):
            cpu, _, off, size, _ = struct.unpack_from('>IIIII', data, 8 + 20 * i)
            yield (cpu, off, size)


def code_directories(data: bytes, off: int, size: int):
    """Yield (slot_type, cd_bytes, hash_type) for CodeDirectories in one slice."""
    if size < 32:
        return
    magic, cputype, _, _, ncmds, _, _, _ = struct.unpack_from('<IIIIIIII', data, off)
    is64 = magic == 0xFEEDFACF
    p = off + 32 if is64 else off + 28
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from('<II', data, p)
        if cmd == LC_CODE_SIGNATURE:
            doff, dsize = struct.unpack_from('<II', data, p + 8)
            blob = data[off + doff: off + doff + dsize]
            if len(blob) >= 12:
                smagic, slen, scount = struct.unpack_from('>III', blob, 0)
                if smagic == CSMAGIC_SUPERBLOB:
                    for k in range(scount):
                        typ, boff = struct.unpack_from('>II', blob, 12 + 8 * k)
                        if boff + 8 > len(blob):
                            continue
                        bmagic, blen = struct.unpack_from('>II', blob, boff)
                        if bmagic == CSMAGIC_CODEDIRECTORY and boff + blen <= len(blob):
                            cd = blob[boff:boff + blen]
                            htype = cd[37] if len(cd) > 37 else None
                            yield (typ, cd, htype)
            return
        p += cmdsize


def cdhash_candidates(cd: bytes):
    """Return dict of candidate cdhashes for one CodeDirectory blob."""
    out = {}
    out['sha1'] = hashlib.sha1(cd).digest()
    out['sha256[:20]'] = hashlib.sha256(cd).digest()[:20]
    out['sha256[-20:]'] = hashlib.sha256(cd).digest()[-20:]
    return out


def main():
    tc_path, root = sys.argv[1], sys.argv[2]
    data = open(tc_path, 'rb').read()
    typ, ver, payload = parse_im4p(data)
    # re-parse trustcache with fixed layout
    version = struct.unpack_from('<I', payload, 0)[0]
    count = struct.unpack_from('<I', payload, 20)[0]
    entries = []
    for k in range(count):
        e = payload[24 + 24 * k: 24 + 24 * (k + 1)]
        entries.append((e[:20], e[20], e[21], e[22], e[23]))
    tc_sha1 = {e[0] for e in entries}
    print(f"trustcache {tc_path}: type={typ} version={version} count={count}")

    machos = []
    for dirpath, _, files in os.walk(root):
        for f in files:
            path = os.path.join(dirpath, f)
            try:
                with open(path, 'rb') as fh:
                    head = fh.read(4)
                if is_macho(head):
                    machos.append(path)
            except OSError:
                pass
    print(f"Mach-O files found: {len(machos)}")

    matched = {}   # cdhash -> (path, method, slot, hashType)
    unmatched = []
    no_sig = []
    for path in sorted(machos):
        data = open(path, 'rb').read()
        found_any = False
        for cpu, off, size in thin_slices(data):
            for slot, cd, htype in code_directories(data, off, size):
                found_any = True
                for method, cand in cdhash_candidates(cd).items():
                    if cand in tc_sha1:
                        matched[cand] = (path, method, slot, htype)
        if not found_any:
            no_sig.append(path)
        # note: a file matches if ANY of its CDs matches; track per-file below
    # per-file match summary
    matched_files = set()
    for cand, (path, method, slot, htype) in matched.items():
        matched_files.add(path)
    print(f"trustcache entries matched by >=1 binary: {len(matched)} / {count}")
    print(f"binaries with >=1 matching cdhash: {len(matched_files)} / {len(machos)}")
    print(f"binaries with no CodeDirectory found: {len(no_sig)}")
    from collections import Counter
    print(f"match method distribution: {Counter(m[1] for m in matched.values())}")
    print(f"match slot distribution: {Counter(m[2] for m in matched.values())}")
    print(f"match CodeDirectory hashType: {Counter(m[3] for m in matched.values())}")
    for cand, (path, method, slot, htype) in sorted(matched.items(),
                                                    key=lambda kv: kv[1][0]):
        print(f"  MATCH {cand.hex()} via {method} slot={slot:#x} "
              f"cdHashType={htype} <- {os.path.relpath(path, root)}")
    # which trustcache entries are still unmatched?
    unmatched_entries = [e for e in entries if e[0] not in matched]
    print(f"unmatched trustcache entries: {len(unmatched_entries)}")
    for e in unmatched_entries[:10]:
        print(f"  UNMATCHED {e[0].hex()} hash_type={e[1]} flags={e[2]} "
              f"constraint_category={e[3]} reserved0={e[4]}")


if __name__ == '__main__':
    main()
