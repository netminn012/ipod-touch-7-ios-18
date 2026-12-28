#!/usr/bin/env python3
# Patch iPadOS 18.7.12 (22H390) thermalmonitord so the iPod touch 7 (N112AP)
# gets a product object (CommonProduct), like the iPhone 7 / 7 Plus patch.
#
# Derived from refs/iphone-7-7p-ios-18/tools/thermalfix/patch_thermalmonitord18.py
# (which redirects the D101AP/D111AP and D10AP/D11AP leaves to the J120 case
# block, retargeted at the superclass slot of tm1999e1 (J171) = CommonProduct).
#
# N112AP hash (recomputed, see docs/15-files-report.md):
#   hash loop at 0x10002ee14: h=0; per char, alternating h += (int8)c / h *= (int8)c
#   hash("N112AP") = 0xec58b0
#   hash("D101AP") = 0xca4090, hash("D111AP") = 0xca4fe0,
#   hash("D10AP")  = 0x35a84,  hash("D11AP")  = 0x35ac5  (all four reproduce the
#   values quoted in the iPhone-7 script's comment, validating the loop)
# Switch-tree simulation (createNewProduct:, 0x10001194c) on the stock binary:
#   N112AP (0xec58b0) reaches the leaf at 0x100011c98/0x100011ca8, which compares
#   0xe99850 (b.eq -> case tm369e...) then 0xe9d810 (b.ne -> DEFAULT/no-product).
#   This script redirects that leaf's b.ne to the same CASE block.
#   J171AP (0xdc41a0) still reaches its own tm1999e1 case block (0x1000126a0);
#   J172AP (0xe0bff0) is likewise untouched. J120AP (0xd77850) reaches CASE,
#   which after the retarget yields CommonProduct instead of its own class
#   (same side effect as the iPhone-7 patch).
#
# Verification of the retarget: md5("J171") = 1999e121298b648399d013196e64b976
# (class tm1999e1... at 0x10009d0c0); its superclass slot 0x10009d0c8 points at
# the class named "CommonProduct" (0x10009dc28). md5("J120") =
# 2c2215485370d730a0de95e9234264e9 (the CASE block's original class).
#
# usage: patch_thermalmonitord18_n112.py <in> <out>
import struct, sys
b = bytearray(open(sys.argv[1], 'rb').read())
BASE = 0x100000000
def get(va): return struct.unpack_from('<I', b, va - BASE)[0]
def put(va, old, new):
    assert get(va) == old, f'{va:#x}: {get(va):#010x} != {old:#010x} (not stock 22H390 thermalmonitord?)'
    struct.pack_into('<I', b, va - BASE, new)
def adrp(pc, rd, tgt):
    off = ((tgt & ~0xfff) - (pc & ~0xfff)) >> 12
    return 0x90000000 | ((off & 3) << 29) | (((off >> 2) & 0x7ffff) << 5) | rd
def add_imm(rd, rn, imm): return 0x91000000 | (imm << 10) | (rn << 5) | rd
def bcond(pc, cond, tgt):
    off = (tgt - pc) >> 2; return 0x54000000 | ((off & 0x7ffff) << 5) | cond
CASE = 0x1000127e4          # J120 case: adrp x8, classref@page; add x8, x8, #0x90; b 0x1000127f8 (ldr x0,[x8]; alloc + initProduct:)
SUPER = 0x10009d0c8         # tm1999e121298b648399d013196e64b976 (J171) class 0x10009d0c0 +8 = superclass = CommonProduct
DEFAULT = 0x10001280c
assert b[0x636d2:0x636f4] == b'tm1999e121298b648399d013196e64b976'
# Retarget the J120 case block at CommonProduct (same as the iPhone-7 patch).
put(CASE, adrp(CASE, 8, 0x100080090), adrp(CASE, 8, SUPER))
put(CASE + 4, add_imm(8, 8, 0x090), add_imm(8, 8, SUPER & 0xfff))
# iPhone 7 / 7 Plus leaves (inherited from the iPhone-7 patch).
put(0x100012108, bcond(0x100012108, 1, DEFAULT), bcond(0x100012108, 1, CASE))   # leaf of D101AP/D111AP (compares 0xd0aa61)
put(0x10001205c, bcond(0x10001205c, 1, DEFAULT), bcond(0x10001205c, 1, CASE))   # leaf of D10AP/D11AP (compares 0x36d8f)
# N112AP leaf (compares 0xe9d810; N112AP hash 0xec58b0 reaches it and falls to DEFAULT).
put(0x100011ca8, bcond(0x100011ca8, 1, DEFAULT), bcond(0x100011ca8, 1, CASE))
open(sys.argv[2], 'wb').write(b)
print('patched', sys.argv[2])
