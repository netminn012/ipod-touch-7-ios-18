#!/usr/bin/env python3
"""Verify an ad-hoc code signature the way codesign --verify would for
an ad-hoc-signed binary (no Apple trust chain involved):

- parse LC_CODE_SIGNATURE, the superblob and its CodeDirectory
- recompute every code-slot page hash and compare with the stored hash
- recompute the entitlements special-slot hash and compare
- report the ident, hash type and slot counts

Usage: verify_adhoc_signature.py <macho-file> [more files...]
Exit 0 only if every file verifies.
"""
import hashlib
import struct
import sys

LC_CODE_SIGNATURE = 0x1D
CSMAGIC_EMBEDDED_SIGNATURE = 0xFADE0CC0
CSMAGIC_CODEDIRECTORY = 0xFADE0C02
CSSLOT_CODEDIRECTORY = 0
CSSLOT_ENTITLEMENTS = 7
CS_HASHTYPE_SHA1 = 1
CS_HASHTYPE_SHA256 = 2


def parse_macho(data):
    magic = struct.unpack_from("<I", data, 0)[0]
    if magic == 0xFEEDFACF:  # MH_MAGIC_64
        ncmds = struct.unpack_from("<I", data, 16)[0]
        off = 32
    elif magic == 0xFEEDFACE:  # MH_MAGIC
        ncmds = struct.unpack_from("<I", data, 16)[0]
        off = 28
    else:
        raise ValueError(f"not a Mach-O file (magic {magic:#x})")
    for _ in range(ncmds):
        cmd, cmdsize = struct.unpack_from("<II", data, off)
        if cmd == LC_CODE_SIGNATURE:
            dataoff, datasize = struct.unpack_from("<II", data, off + 8)
            return dataoff, datasize
        off += cmdsize
    raise ValueError("no LC_CODE_SIGNATURE load command")


def verify(path):
    data = open(path, "rb").read()
    sigoff, sigsize = parse_macho(data)
    magic, length, count = struct.unpack_from(">III", data, sigoff)
    assert magic == CSMAGIC_EMBEDDED_SIGNATURE, f"bad superblob magic {magic:#x}"
    index = {}
    for i in range(count):
        typ, ioff = struct.unpack_from(">II", data, sigoff + 12 + i * 8)
        index[typ] = ioff
    cd_off = sigoff + index[CSSLOT_CODEDIRECTORY]
    cd_magic = struct.unpack_from(">I", data, cd_off)[0]
    assert cd_magic == CSMAGIC_CODEDIRECTORY, f"bad CD magic {cd_magic:#x}"
    (cd_len, version, flags, hash_off, ident_off, n_special, n_code,
     code_limit) = struct.unpack_from(">IIIIIIII", data, cd_off + 4)
    hash_size, hash_type, platform, page_log2 = struct.unpack_from(
        ">BBBB", data, cd_off + 36)
    ident_end = data.index(b"\x00", cd_off + ident_off)
    ident = data[cd_off + ident_off:ident_end].decode("utf-8", "replace")
    page_size = 1 << page_log2
    hash_fn = {CS_HASHTYPE_SHA1: hashlib.sha1,
               CS_HASHTYPE_SHA256: hashlib.sha256}[hash_type]
    print(f"{path}")
    print(f"  ident={ident!r} hash={'SHA-256' if hash_type == 2 else 'SHA-1'}"
          f" pagesize={page_size} code_slots={n_code}"
          f" special_slots={n_special} code_limit={code_limit}"
          f" sig_off={sigoff} sig_size={sigsize}")
    bad = 0
    for i in range(n_code):
        start = i * page_size
        end = min(start + page_size, code_limit)
        want = data[cd_off + hash_off + i * hash_size:
                    cd_off + hash_off + (i + 1) * hash_size]
        got = hash_fn(data[start:end]).digest()
        if got != want:
            print(f"  FAIL code slot {i} (file {start}..{end})")
            bad += 1
    print(f"  code slots: {n_code - bad}/{n_code} match")
    # entitlements special slot: hash lives at hash_off - 7*hash_size
    if CSSLOT_ENTITLEMENTS in index and n_special >= CSSLOT_ENTITLEMENTS:
        ent_off = sigoff + index[CSSLOT_ENTITLEMENTS]
        ent_len = struct.unpack_from(">I", data, ent_off + 4)[0]
        ent_blob = data[ent_off:ent_off + ent_len]
        want = data[cd_off + hash_off - CSSLOT_ENTITLEMENTS * hash_size:
                    cd_off + hash_off - (CSSLOT_ENTITLEMENTS - 1) * hash_size]
        got = hash_fn(ent_blob).digest()
        print(f"  entitlements slot hash: {'match' if got == want else 'MISMATCH'}"
              f" (blob {ent_len} B)")
        if got != want:
            bad += 1
    return bad == 0


def main():
    ok = True
    for path in sys.argv[1:]:
        try:
            if not verify(path):
                ok = False
        except Exception as e:  # noqa: BLE001 - report and keep going
            print(f"{path}: ERROR {e}")
            ok = False
    return 0 if ok else 1


if __name__ == "__main__":
    sys.exit(main())
