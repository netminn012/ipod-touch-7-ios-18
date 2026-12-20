#!/usr/bin/env python3
"""Parse iOS trustcache IM4P sidecars (v2 entry format, verified 2026-12-20).

Entry format (Apple v2 trustcache, verified against real data):
  IM4P payload = trustcache blob:
    u32 version  (== 2, LE)
    u8  uuid[16]
    u32 count    (number of entries, LE)  -- at offset 20, NOT offset 4
    count * entry[24]:
      u8 cdhash[20]            (SHA-256(CodeDirectory)[:20])
      u8 hash_type             (2 == SHA-256; 1 == SHA-1)
      u8 flags
      u8 constraint_category   (Launch Constraint カテゴリ)
      u8 reserved0
  Total payload = 24 + 24*count.

  NOTE: an older reading split the 4 tail bytes as u16 hash_type + u16
  category (Henze's gist notation). That is numerically identical on the
  present data (flags == 0 and reserved0 == 0 for all 119 entries, so the
  u16 values equal the u8 values), but it mislabels the fields: byte 21 is
  flags and byte 23 is reserved0. The 4x u8 layout above is the correct
  struct; a nonzero flags byte would make the u16 hash_type read wrong
  (e.g. flags=1 -> 0x0102 = 258). Real-data check 2026-12-20: byte 20 == 2
  for all 119 entries, byte 21 == 0 for all 119, byte 23 == 0 for all 119,
  byte 22 distribution == the constraint_category distribution recorded
  in docs/stageA-rootfs-report.md 追記6 (System {0:70, 1:1, 2:6, 4:5, 5:7},
  App {1:16, 2:14}).

  NOTE: hexdump of the real files shows the header is version+uuid+count:
    System: 02 00 00 00 | 22 7c 1d 1d 74 92 4c 24 b3 2d a5 83 75 5d a9 84 | 59 00 00 00
            version=2    uuid (16B)                                    count=89
    App:    02 00 00 00 | 1e d3 28 71 d3 4f 4d 29 8e 85 12 64 cb 99 2f 74 | 1e 00 00 00
            version=2    uuid (16B)                                    count=30
  Also NOTE: IM4P version is encoded as IA5String "1" (tag 0x16), not INTEGER.

Usage: python3 parse_trustcache.py <im4p file> [...]
"""
import struct
import sys
import hashlib


def parse_im4p(data: bytes):
    """Minimal DER parser: returns (type, payload) for a top-level IM4P SEQUENCE.

    IM4P ::= SEQUENCE { magic 'IM4P', type IA5String(4), ver INTEGER, payload OCTET STRING }
    """
    assert data[0] == 0x30, "not a DER SEQUENCE"
    i = 1
    # length (short or long form)
    ln = data[i]; i += 1
    if ln & 0x80:
        n = ln & 0x7F
        ln = int.from_bytes(data[i:i+n], 'big'); i += n
    body = data[i:i+ln]
    assert len(body) == ln, f"truncated: {len(body)} != {ln}"
    # walk TLVs inside body
    j = 0
    items = []
    while j < len(body):
        tag = body[j]; j += 1
        l = body[j]; j += 1
        if l & 0x80:
            n = l & 0x7F
            l = int.from_bytes(body[j:j+n], 'big'); j += n
        items.append((tag, body[j:j+l]))
        j += l
    assert len(items) == 4, f"expected 4 items, got {len(items)}"
    magic, typ, ver, payload = items
    assert magic[1] == b'IM4P', magic
    # NOTE: version is IA5String "1" (0x16), not INTEGER, in these files.
    ver_str = ver[1].decode()
    return typ[1].decode(), ver_str, payload[1]


def parse_trustcache(payload: bytes, name: str):
    print(f"=== {name} ===")
    print(f"payload length: {len(payload)}")
    version = struct.unpack_from('<I', payload, 0)[0]
    uuid = payload[4:20]
    count = struct.unpack_from('<I', payload, 20)[0]
    print(f"version={version} uuid={uuid.hex()} count_field={count}")
    rem = len(payload) - 24
    print(f"header=24B, remaining={rem}B")
    for stride in (20, 22, 24):
        if rem % stride == 0:
            print(f"  stride {stride}: {rem//stride} entries (exact)")
    # test the 24-byte entry hypothesis
    if rem % 24 == 0:
        n = rem // 24
        print(f"  -> 24B stride gives {n} entries; count field says {count}; "
              f"{'MATCH' if n == count else 'MISMATCH'}")
        entries = []
        for k in range(n):
            e = payload[24 + 24*k: 24 + 24*(k+1)]
            cdhash, htype, flags, ccat, res0 = e[:20], e[20], e[21], e[22], e[23]
            entries.append((cdhash, htype, flags, ccat, res0))
        # distribution of the 4 tail bytes
        from collections import Counter
        print(f"  hash_type values: {Counter(e[1] for e in entries)}")
        print(f"  flags values:     {Counter(e[2] for e in entries)}")
        print(f"  constraint_category values: {Counter(e[3] for e in entries)}")
        print(f"  reserved0 values: {Counter(e[4] for e in entries)}")
        # any duplicate cdhashes?
        cds = [e[0] for e in entries]
        print(f"  unique cdhashes: {len(set(cds))} / {len(cds)}")
        print(f"  first entry cdhash: {cds[0].hex()}")
        return entries
    return []


if __name__ == '__main__':
    for path in sys.argv[1:]:
        data = open(path, 'rb').read()
        typ, ver, payload = parse_im4p(data)
        print(f"file: {path}  size={len(data)}  IM4P type={typ} ver={ver} "
              f"payload={len(payload)}B sha256={hashlib.sha256(data).hexdigest()[:12]}...")
        parse_trustcache(payload, path)
        print()
