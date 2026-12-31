#!/usr/bin/env python3
# Patch iPadOS 17.7 (21H16) thermalmonitord so the iPod touch 7 (N112AP)
# reaches the J171 case block (whose class tm1999e1...'s superclass is
# already CommonProduct), instead of DEFAULT (no product).
#
# 17.7 stock: build/17/thermalmonitord.17-stock (704,944 B, SHA-256
# 8e94d7e0c48e8a9a1b9b0e3dbd3a8ed2b08b827b05134fed258c515cf9c96cec).
# Switch tree: createNewProduct: at 0x100013330, DEFAULT 0x100013f70.
# N112AP hash 0xec58b0 reaches the leaf at 0x100013880 (b.ne DEFAULT;
# preceding comparison is against 0xe93c70 at 0x100013874-0x10001387c).
# J171AP (0xdc41a0) reaches its own case block 0x100013b74
# (adr x8, #0x100084738; nop; b 0x100013f5c). That case's class is
# tm1999e121298b648399d013196e64b976 (md5("J171")), superclass CommonProduct
# (docs/15-files-report.md §3.7, ObjC metadata, verified 2026-12-31).
# Unlike 18, the 17 case block needs no retarget: it already loads the
# J171 classref directly, so the patch is a single-word branch retarget.
#
# Hash loop (verified 2026-12-31, two independent methods):
#   - capstone disassembly of stock: loop at 0x1000301b0-0x1000301ec in the
#     function containing the sysctlbyname("hw.model") call at 0x10002fdf0
#     (adr x0, #0x10006fe6e at 0x10002fdd8): length from bl 0x100056e64,
#     h=w22=0, toggle=w27=1, per char bl 0x100056e4c (GetCharacterAtIndex),
#     sxtb, add w9=w22+c / mul w8=c*w22, csel on toggle, eor toggle.
#     Identical algorithm to the 18 loop (docs/15-files-report.md §3.1).
#   - scripts/thermalmonitord_hash.py recomputes all 10 known hashes from
#     that algorithm, including N112AP 0xec58b0.
#   - The hash w22 is passed as x2 to bl 0x100057b00 at 0x10003027c
#     (createNewProduct: entry), so the switch tree sees the same hash.
#
# usage: patch_thermalmonitord17_n112.py <in> <out>
# The stock input file is never modified; output is a separate file.
# The patched binary is UNSIGNED (patching invalidates the stock signature);
# re-sign on the PC side with entitlements extracted from the 17 stock
# (28 entries), ldid -S<ents>, per docs/15-files-report.md §4 item 5
# (17 stock's 28 entries, not the 18 stock's 29).
import struct, sys
b = bytearray(open(sys.argv[1], 'rb').read())
BASE = 0x100000000
def get(va): return struct.unpack_from('<I', b, va - BASE)[0]
def put(va, old, new):
    assert get(va) == old, f'{va:#x}: {get(va):#010x} != {old:#010x} (not stock 21H16 thermalmonitord?)'
    struct.pack_into('<I', b, va - BASE, new)
def bcond(pc, cond, tgt):
    off = (tgt - pc) >> 2
    assert -(1 << 18) <= off < (1 << 18), f'branch out of range: {pc:#x} -> {tgt:#x}'
    return 0x54000000 | ((off & 0x7ffff) << 5) | cond
LEAF = 0x100013880          # N112AP leaf: b.ne DEFAULT (compares 0xe93c70)
CASE = 0x100013b74          # J171 case block (class tm1999e1..., superclass CommonProduct)
DEFAULT = 0x100013f70
# Stock asserts: leaf is b.ne DEFAULT; J171 case starts with
# adr x8, #0x100084738 (encoding 0x10385e28).
assert get(LEAF) == bcond(LEAF, 1, DEFAULT), f'leaf stock word mismatch: {get(LEAF):#010x}'
assert get(CASE) == 0x10385e28, f'J171 case word mismatch: {get(CASE):#010x}'
# The J171 classref slot (0x100084738) must point at the tm1999e1 class
# object; its name string lives in __objc_classname (checked by name below
# via the classref -> class -> name chain is out of scope here; the class
# identity was verified from ObjC metadata in docs/15-files-report.md §3.7).
put(LEAF, bcond(LEAF, 1, DEFAULT), bcond(LEAF, 1, CASE))
open(sys.argv[2], 'wb').write(b)
print('patched', sys.argv[2])
