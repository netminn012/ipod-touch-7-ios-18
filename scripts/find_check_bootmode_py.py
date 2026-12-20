#!/usr/bin/env python3
# iBootPatch2 find_check_bootmode の Python 静的再現
#
# 移植元 (読取のみ・実行しない):
#   tools/ibootpatch2/offsetfinder.c
#     find_check_bootmode() / find_literal_ref_64() / find_insn_matching_64_with_count()
#     および insn_* ヘルパ群 (C のビット演算をそのまま移植)。
# 対象: build/llb/LLB.n112.dec.bin (復号済み LLB 平文、iBoot-7459.140.15)。
# パッチャ本体 (iBootpatch2 バイナリ) は実行しない。
#
# 処理の流れ (offsetfinder.c と同一):
#   1. 文字列 "debug-uarts" (NUL 込み 12 バイト) を探す。
#   2. ファイル先頭からレジスタを追跡し、その文字列を指す命令 (adr/adrp+add 等)
#      を見つける (find_literal_ref_64)。
#   3. その参照命令の後ろから 3 番目の BL を辿り、飛び先が check_bootmode 関数。
#   4. patch.c はその関数先頭に mov x0,#0 (0xd2800000) + ret (0xd65f03c0) を書く。
#
# 注意点 (C と同一の振る舞い):
#   - アドレス計算はすべてファイルオフセット空間で行う (仮想アドレスではない)。
#     iBoot は 0x1800B0000 にフラットに載るため、VA の差分 = ファイルオフセットの
#     差分であり、adrp/adr/add の計算結果がそのまま文字列のファイルオフセットと
#     一致する。
#   - LDR リテラル経路はプールから u64 をそのまま読む (VA が入っている場合は
#     ファイルオフセットとは一致しない。C と同じ)。
#   - find_literal_ref_64 はファイル先頭から走査し、最初に一致した命令を返す。
#
# 使い方: python3 scripts/find_check_bootmode_py.py [--llb build/llb/LLB.n112.dec.bin]

import argparse
import json
import struct
import sys

# ---------------------------------------------------------------------------
# C のビット演算ヘルパ (offsetfinder.c と同一)
# ---------------------------------------------------------------------------

def bit_range_64(x, start, end):
    """C: x = (x << (31-start)) >> (31-start); x >>= end (u32 演算)。"""
    x &= 0xFFFFFFFF
    return (x >> end) & ((1 << (start - end + 1)) - 1)


def real_signextend_64(imm, bit):
    """C: if ((imm >> bit) & 1) return (-1LL << (bit+1)) + imm; else imm。"""
    if (imm >> bit) & 1:
        return (-1 << (bit + 1)) + imm
    return imm


def signextend_64(imm, bit):
    return real_signextend_64(imm, bit - 1)


def u32(data, off):
    return struct.unpack_from("<I", data, off)[0]


def u64(data, off):
    return struct.unpack_from("<Q", data, off)[0]


# ---------------------------------------------------------------------------
# insn_* ヘルパ (offsetfinder.c と同一のビット条件)
# ---------------------------------------------------------------------------

def insn_is_mov_imm_64(i):
    return (i & 0x7F800000) == 0x52800000


def insn_mov_imm_rd_64(i):
    return i & 0x1F


def insn_mov_imm_imm_64(i):
    return bit_range_64(i, 20, 5)


def insn_is_ldr_literal_64(i):
    if (i & 0xFF000000) == 0x58000000:   # LDR (literal) Xt
        return True
    if (i & 0xFF000000) == 0x18000000:   # LDR (literal) Wt
        return True
    if (i & 0xFF000000) == 0x98000000:   # LDRSW (literal) Xt
        return True
    return False


def insn_ldr_literal_rt_64(i):
    return i & 0x1F


def insn_ldr_literal_imm_64(i):
    imm = (i & 0xFFFFE0) >> 3
    return signextend_64(imm, 21)


def insn_is_adrp_64(i):
    return (i & 0x9F000000) == 0x90000000


def insn_adrp_rd_64(i):
    return i & 0x1F


def insn_adrp_imm_64(i):
    immhi = bit_range_64(i, 23, 5)
    immlo = bit_range_64(i, 30, 29)
    imm = (immhi << 14) + (immlo << 12)
    return signextend_64(imm, 19 + 2 + 12)


def insn_is_add_imm_64(i):
    return (i & 0x7F000000) == 0x11000000


def insn_add_imm_rd_64(i):
    return i & 0x1F


def insn_add_imm_rn_64(i):
    return (i >> 5) & 0x1F


def insn_add_imm_imm_64(i):
    imm = bit_range_64(i, 21, 10)
    if ((i >> 22) & 3) == 1:
        imm <<= 12
    return imm


def insn_add_reg_rd_64(i):
    return i & 0x1F


def insn_add_reg_rn_64(i):
    return (i >> 5) & 0x1F


def insn_add_reg_rm_64(i):
    return (i >> 16) & 0x1F


def insn_is_add_reg_64(i):
    return (i & 0x7FE00C00) == 0x0B200000


def insn_is_adr_64(i):
    return (i & 0x9F000000) == 0x10000000


def insn_adr_imm_64(i):
    immhi = bit_range_64(i, 23, 5)
    immlo = bit_range_64(i, 30, 29)
    imm = (immhi << 2) + immlo
    return signextend_64(imm, 19 + 2)


def insn_is_bl_64(i):
    return (i & 0xFC000000) == 0x94000000


def insn_bl_imm32_64(i):
    imm = (i & 0x3FFFFFF) << 2
    return real_signextend_64(imm, 27)


# ---------------------------------------------------------------------------
# find_literal_ref_64 / find_insn_matching_64_with_count / find_check_bootmode
# ---------------------------------------------------------------------------

def find_literal_ref_64(data, address, verbose=False):
    """C の find_literal_ref_64 と同一。insn はファイル先頭から。
    戻り値は参照命令のファイルオフセット、無ければ None。
    追跡ログ (verbose) は検証用に各レジスタ更新を残す。"""
    registers = [0] * 32
    nwords = len(data) // 4
    log = []
    for idx in range(nwords):
        off = idx * 4
        insn = u32(data, off)
        if insn_is_mov_imm_64(insn):
            reg = insn_mov_imm_rd_64(insn)
            registers[reg] = insn_mov_imm_imm_64(insn)
            if verbose:
                log.append((off, "movz x%d, #0x%x" % (reg, registers[reg])))
        elif insn_is_ldr_literal_64(insn):
            lit_off = off + insn_ldr_literal_imm_64(insn)
            if 0 <= lit_off and lit_off + 4 <= len(data):
                reg = insn_ldr_literal_rt_64(insn)
                registers[reg] = u64(data, lit_off)
                if verbose:
                    log.append((off, "ldr x%d, [pc, #0x%x] -> 0x%x"
                                % (reg, insn_ldr_literal_imm_64(insn), registers[reg])))
        elif insn_is_adrp_64(insn):
            reg = insn_adrp_rd_64(insn)
            registers[reg] = ((off >> 12) << 12) + insn_adrp_imm_64(insn)
            if verbose:
                log.append((off, "adrp x%d, #0x%x -> 0x%x"
                            % (reg, insn_adrp_imm_64(insn), registers[reg])))
        elif insn_is_adr_64(insn):
            value = off + insn_adr_imm_64(insn)
            if value == address:
                return off, log
        elif insn_is_add_reg_64(insn):
            reg = insn_add_reg_rd_64(insn)
            if insn_add_reg_rm_64(insn) == 15 and insn_add_reg_rn_64(insn) == reg:
                registers[reg] += off + 4
                if registers[reg] == address:
                    return off, log
        elif insn_is_add_imm_64(insn):
            reg = insn_add_imm_rd_64(insn)
            if insn_add_imm_rn_64(insn) == reg:
                registers[reg] += insn_add_imm_imm_64(insn)
                if registers[reg] == address:
                    return off, log
    return None, log


def find_insn_matching_64_with_count(data, start_off, match_func, count):
    """C と同一。start_off の次の命令から走査し、count 回目 (0 起点) の
    一致命令のファイルオフセットを返す。無ければ None。"""
    cnt = 0
    nwords = len(data) // 4
    idx = start_off // 4 + 1
    while idx < nwords - 1:
        insn = u32(data, idx * 4)
        if match_func(insn):
            if cnt == count:
                return idx * 4
            cnt += 1
        idx += 1
    return None


def find_check_bootmode(data):
    """C の find_check_bootmode と同一。戻り値は (関数オフセット, 詳細 dict)。"""
    anchor = data.find(b"debug-uarts\x00")  # memmem(..., sizeof("debug-uarts")) と同一
    if anchor < 0:
        raise RuntimeError('"debug-uarts" 文字列が見つからない')
    ref, _ = find_literal_ref_64(data, anchor)
    if ref is None:
        raise RuntimeError('"debug-uarts" への参照命令が見つからない')
    bl_off = find_insn_matching_64_with_count(data, ref, insn_is_bl_64, 2)
    if bl_off is None:
        raise RuntimeError('参照命令の後ろに 3 番目の BL が見つからない')
    target = bl_off + insn_bl_imm32_64(u32(data, bl_off))
    # 途中の 3 個の BL も記録する (検証用)
    bls = []
    idx = ref // 4 + 1
    nwords = len(data) // 4
    while idx < nwords - 1 and len(bls) < 3:
        insn = u32(data, idx * 4)
        if insn_is_bl_64(insn):
            bls.append((idx * 4, idx * 4 + insn_bl_imm32_64(insn)))
        idx += 1
    return target, {
        "anchor": anchor, "ref": ref, "bl_3rd": bl_off, "bls": bls,
    }


# ---------------------------------------------------------------------------
# 検証用の簡易デコード
# ---------------------------------------------------------------------------

def decode(w, off):
    """検証表示用の簡易デコード。対象外は 16 進のみ返す。"""
    if w == 0xD65F03C0:
        return "ret"
    if w == 0xD503201F:
        return "nop"
    if w == 0xD2800000:
        return "mov x0, #0"
    # stp x29, x30, [sp, #-N]! : 0xA9BF7BFD 系
    if (w & 0xFFC003FF) == 0xA9BF03FD:
        imm = ((w >> 15) & 0x7F)
        imm = imm - 128 if imm & 0x40 else imm
        return "stp x29, x30, [sp, #-%d]!" % (imm * 8)
    # stp x29, x30, [sp, #N]
    if (w & 0xFFC00000) == 0xA9000000:
        return "stp ..."
    if (w & 0xFFC00000) == 0xA9400000:
        return "ldp ..."
    if (w & 0x7F000000) == 0x11000000:
        return "add x%d, x%d, #0x%x" % (w & 0x1F, (w >> 5) & 0x1F,
                                       (w >> 10) & 0xFFF)
    if (w & 0x9F000000) == 0x90000000:
        return "adrp x%d, ..." % (w & 0x1F)
    if (w & 0x9F000000) == 0x10000000:
        return "adr x%d, ..." % (w & 0x1F)
    if (w & 0xFC000000) == 0x94000000:
        return "bl 0x%x" % (off + insn_bl_imm32_64(w))
    if (w & 0x7C000000) == 0x14000000:
        return "b 0x%x" % (off + real_signextend_64((w & 0x3FFFFFF) << 2, 27))
    if (w & 0xFF000010) == 0x54000000:
        return "b.cond"
    if insn_is_mov_imm_64(w):
        return "movz x%d, #0x%x" % (insn_mov_imm_rd_64(w), insn_mov_imm_imm_64(w))
    return "0x%08x" % w


def find_ret_within(data, start, limit=0x200):
    """start から limit バイト以内で最初の ret (0xD65F03C0) を探す。
    関数のおおよその長さと、パッチ適用位置の妥当性確認用。"""
    end = min(start + limit, len(data) - 4)
    off = start
    while off < end:
        if u32(data, off) == 0xD65F03C0:
            return off
        off += 4
    return None


# ---------------------------------------------------------------------------
# メイン
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="iBootPatch2 find_check_bootmode の Python 静的再現")
    ap.add_argument("--llb", default="build/llb/LLB.n112.dec.bin")
    ap.add_argument("--json", default=None, help="結果 JSON の出力先 (任意)")
    args = ap.parse_args()

    with open(args.llb, "rb") as f:
        data = f.read()
    base = struct.unpack_from("<Q", data, 0x300)[0]
    print("LLB: %s (%d bytes), base=0x%x" % (args.llb, len(data), base))

    target, info = find_check_bootmode(data)
    anchor, ref, bl_off, bls = info["anchor"], info["ref"], info["bl_3rd"], info["bls"]

    print("\n== find_check_bootmode の追跡 ==")
    print("  debug-uarts アンカー: 0x%x (VA 0x%x)" % (anchor, base + anchor))
    print("  参照命令 (ref):       0x%x (VA 0x%x): 0x%08x  %s" % (
        ref, base + ref, u32(data, ref), decode(u32(data, ref), ref)))
    print("  参照命令の後ろの 3 個の BL:")
    for i, (boff, btgt) in enumerate(bls, 1):
        print("    BL#%d: 0x%x (VA 0x%x) -> 0x%x (VA 0x%x): 0x%08x" % (
            i, boff, base + boff, btgt, base + btgt, u32(data, boff)))
    print("  3 番目の BL:           0x%x (VA 0x%x)" % (bl_off, base + bl_off))
    print("  check_bootmode 関数:  0x%x (VA 0x%x)" % (target, base + target))

    print("\n== 関数先頭 8 命令 (プロローグ確認) ==")
    for k in range(8):
        off = target + k * 4
        w = u32(data, off)
        print("  0x%06x (VA 0x%x): 0x%08x  %s" % (
            off, base + off, w, decode(w, off)))

    ret_off = find_ret_within(data, target)
    print("\n== パッチ適用の幾何 ==")
    print("  関数先頭から最初の ret まで: %s" % (
        "0x%x (関数長 約 %d バイト)" % (ret_off, ret_off - target)
        if ret_off is not None else "0x200 バイト以内に ret なし"))
    print("  patch.c の書き込み: [0x%x]=mov x0,#0 (0xd2800000), [0x%x]=ret (0xd65f03c0)"
          % (target, target + 4))
    print("  関数長が 8 バイト以上なら書き込みは関数内に収まる: %s" % (
        "はい" if ret_off is not None and ret_off - target >= 8 else "要確認"))

    # 検証: ref 命令の直前数命令を表示 (adrp+add の並び確認用)
    print("\n== ref 命令の前後 (参照の作り方の確認) ==")
    for k in range(-4, 3):
        off = ref + k * 4
        if off < 0:
            continue
        w = u32(data, off)
        mark = " <= ref" if k == 0 else ""
        print("  0x%06x (VA 0x%x): 0x%08x  %s%s" % (
            off, base + off, w, decode(w, off), mark))

    out = {
        "llb": args.llb, "base": hex(base),
        "anchor": hex(anchor), "ref": hex(ref),
        "bls": [[hex(b), hex(t)] for b, t in bls],
        "check_bootmode": hex(target), "check_bootmode_va": hex(base + target),
        "first_ret": hex(ret_off) if ret_off is not None else None,
    }
    if args.json:
        with open(args.json, "w") as f:
            json.dump(out, f, indent=2)
        print("\n結果を %s に保存" % args.json)
    print("\n結論: check_bootmode 関数は 0x%x (VA 0x%x) に特定できた" % (target, base + target))


if __name__ == "__main__":
    sys.exit(main())
