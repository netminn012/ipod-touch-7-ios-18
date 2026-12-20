#!/usr/bin/env python3
# iBoot64Patcher get_sigcheck_img4_patch (iOS15) の Python 静的再現
#
# 移植元 (読取のみ・実行しない):
#   tools/libpatchfinder-src/libpatchfinder/ibootpatchfinder/
#   ibootpatchfinder64_iOS15.cpp  get_sigcheck_img4_patch() (L49-101)
# 呼出経路: main.cpp の get_sigcheck_patch() -> ibootpatchfinder.cpp の
#   get_sigcheck_patch() -> get_sigcheck_img4_patch() (IMG4 のため img4 版)。
# 対象: build/llb/LLB.n112.dec.bin (復号済み LLB 平文、iBoot-7459.140.15)。
#
# 移植の方針:
#   libinsn の命令分類は別ライブラリのため、本スクリプトでは A64 エンコーディング
#   から直接判定する (判定条件は各ヘルパに注記)。見つかった命令列がソースの
#   コメントと一致するか (ldr x8,[x19,#0x10] / cmp #4,2,1 / b.cond) で
#   移植の正しさを検証する。
#   C++ 側の走査は「失敗時に巻き戻さない貪欲な前方走査」なので、それを忠実に
#   再現した上で、別途厳密なスライディングウィンドウ走査でも照合する。
#
# 使い方: python3 scripts/iboot64_sigcheck_py.py [--llb build/llb/LLB.n112.dec.bin]

import argparse
import json
import struct
import sys

# ---------------------------------------------------------------------------
# A64 命令デコード (このスクリプトが必要とする形式のみ)
# ---------------------------------------------------------------------------

def u32(data, off):
    """ファイルオフセット off のリトルエンディアン u32。"""
    return struct.unpack_from("<I", data, off)[0]


def is_ldr_imm_uoff(w):
    """LDR (immediate, unsigned offset)。戻り値は (Rt, Rn, バイトオフセット)。
    エンコーディング: size(31-30) 111010 0 1 imm12 Rn Rt の変形。
    既知値: LDR x 0xF9400000 / LDR w 0xB9400000 / LDRB 0x39400000 /
            LDRH 0x79400000 / LDRSW 0xB9800000 (いずれも mask 0xFFC00000)。
    libinsn の insn::ldr + imm() はバイトオフセットを返す。"""
    size = (w >> 30) & 0x3
    top = w & 0xFFC00000
    if top == 0xF9400000:      # LDR Xt (64bit): imm12 * 8
        scale = 8
    elif top == 0xB9400000:    # LDR Wt (32bit): imm12 * 4
        scale = 4
    elif top == 0x39400000:    # LDRB Wt: imm12 * 1
        scale = 1
    elif top == 0x79400000:    # LDRH Wt: imm12 * 2
        scale = 2
    elif top == 0xB9800000:    # LDRSW Xt: imm12 * 4
        scale = 4
    elif top == 0x39800000:    # LDRSB Xt: imm12 * 1
        scale = 1
    elif top == 0x79800000:    # LDRSH Xt: imm12 * 2
        scale = 2
    else:
        return None
    imm12 = (w >> 10) & 0xFFF
    return ((w & 0x1F), (w >> 5) & 0x1F, imm12 * scale)


def is_cmp_imm(w):
    """CMP (immediate) = SUBS (immediate), Rd=ZR。戻り値は (Rn, 実効imm)。
    エンコーディング: sf op=1 S=1 100010 imm12 Rn 11111。bit22=1 なら imm12<<12。
    32bit 形: 0x71000000 / 64bit 形: 0xF1000000 (mask 0x7F800000 で両対応)。
    例: cmp x8,#4 (64bit) = 0xF100111F、cmp w8,#4 (32bit) = 0x7100111F。
    注意: 0x31000000 は ADDS (CMN) であり CMP ではない。
    libinsn の insn::cmp + imm() は実効イミディエイト。"""
    if (w & 0x7F800000) != 0x71000000:
        return None
    if (w & 0x1F) != 0x1F:     # Rd == ZR
        return None
    imm12 = (w >> 10) & 0xFFF
    if (w >> 22) & 1:
        imm12 <<= 12
    return ((w >> 5) & 0x1F, imm12)


def is_branch_imm(w):
    """即値分岐 (B / BL / B.cond)。libinsn の supertype sut_branch_imm。
    B: 0x14000000 (mask 0x7C000000)、BL: 0x94000000、 B.cond: 0x54000000
    (mask 0xFF000010、bit4=0)。CBZ/CBNZ/TBZ/TBNZ は含まない。"""
    if (w & 0xFC000000) == 0x14000000:
        return "b"
    if (w & 0xFC000000) == 0x94000000:
        return "bl"
    if (w & 0xFF000010) == 0x54000000:
        cond = w & 0xF
        return "b.cond(%d)" % cond
    return None


def is_ldp(w):
    """LDP (signed offset)。64bit 0xA9400000 / 32bit 0x29400000 (mask 0xFFC00000)。
    LDPSW (0x69400000) は libinsn では別型のため含めない。"""
    top = w & 0xFFC00000
    if top == 0xA9400000:
        return "ldp x"
    if top == 0x29400000:
        return "ldp w"
    return None


def is_mov_reg(w):
    """MOV (register) = ORR (shifted register), Rn=ZR, LSL #0。
    戻り値は (Rd, Rm)。コメントの "mov x0, x20" がこの形式。"""
    if (w & 0x7F000000) != 0x2A000000:
        return None
    if ((w >> 22) & 0x3) != 0:      # shift == LSL
        return None
    if ((w >> 10) & 0x3F) != 0:     # imm6 == 0
        return None
    if ((w >> 5) & 0x1F) != 0x1F:   # Rn == ZR
        return None
    return (w & 0x1F, (w >> 16) & 0x1F)


def decode(w, off):
    """検証表示用の簡易デコード。対象外は 16 進のみ返す。"""
    r = is_ldr_imm_uoff(w)
    if r is not None:
        rt, rn, imm = r
        return "ldr x%d, [x%d, #0x%x]" % (rt, rn, imm)
    r = is_cmp_imm(w)
    if r is not None:
        rn, imm = r
        return "cmp x%d, #0x%x" % (rn, imm)
    r = is_branch_imm(w)
    if r is not None:
        if r == "bl":
            tgt = off + sign_extend(((w & 0x3FFFFFF) << 2), 28)
            return "bl 0x%x" % tgt
        if r == "b":
            tgt = off + sign_extend(((w & 0x3FFFFFF) << 2), 28)
            return "b 0x%x" % tgt
        return "%s" % r
    r = is_ldp(w)
    if r is not None:
        return "%s ..." % r
    r = is_mov_reg(w)
    if r is not None:
        rd, rm = r
        return "mov x%d, x%d" % (rd, rm)
    if w == 0xD65F03C0:
        return "ret"
    if w == 0xD503201F:
        return "nop"
    return "0x%08x" % w


def sign_extend(val, bits):
    """bits ビットの符号付き値に拡張する。"""
    if (val >> (bits - 1)) & 1:
        return val - (1 << bits)
    return val


# ---------------------------------------------------------------------------
# get_sigcheck_img4_patch() の忠実な移植
# ---------------------------------------------------------------------------

class SigcheckPort:
    """C++ の vmem イテレータをインデックスで模倣する。
    iter は命令インデックス (ファイルオフセット / 4)。++iter は次へ進む。
    C++ 側と同様、失敗時の巻き戻しはしない (貪欲走査)。"""

    def __init__(self, data):
        self.data = data
        self.n = len(data) // 4
        self.pos = -1          # ++iter で 0 から始まる (C++ の getIter() 直後と同等)

    def next(self):
        """++iter。次の命令へ進み、そのワードを返す。範囲外は None。"""
        self.pos += 1
        if self.pos >= self.n:
            return None
        return u32(self.data, self.pos * 4)

    def prev(self):
        """--iter。前の命令へ戻り、そのワードを返す。"""
        self.pos -= 1
        if self.pos < 0:
            return None
        return u32(self.data, self.pos * 4)

    def word(self):
        return u32(self.data, self.pos * 4)

    def off(self):
        return self.pos * 4


def find_sigcheck_pattern(data):
    """C++ の get_sigcheck_img4_patch() の走査部分を忠実に再現する。
    戻り値は dict (findpos / funcend / overwrite のファイルオフセット等)。"""
    it = SigcheckPort(data)
    findpos = None

    # --- 7 命令のパターン探索 (C++ の while (!findpos) と同一の制御構造) ---
    while findpos is None:
        w = it.next()
        if w is None:
            raise RuntimeError("パターンが見つからない (EOF)")
        r = is_ldr_imm_uoff(w)
        if r is None or r[2] != 0x10:
            continue
        w = it.next()
        r = is_cmp_imm(w)
        if r is None or r[1] != 4:
            continue
        w = it.next()
        if is_branch_imm(w) is None:
            continue
        w = it.next()
        r = is_cmp_imm(w)
        if r is None or r[1] != 2:
            continue
        w = it.next()
        if is_branch_imm(w) is None:
            continue
        w = it.next()
        r = is_cmp_imm(w)
        if r is None or r[1] != 1:
            continue
        w = it.next()
        if is_branch_imm(w) is None:
            continue
        findpos = it.off()

    # --- 4 連続 LDP の探索 (C++ の while (true) と同一) ---
    while True:
        w = it.next()
        while is_ldp(w) is None:
            w = it.next()
            if w is None:
                raise RuntimeError("4 連続 LDP が見つからない (EOF)")
        ok = True
        for _ in range(3):
            w = it.next()
            if is_ldp(w) is None:
                ok = False
                break
        if not ok:
            continue
        it.next()  # 4 個目の LDP の次へ
        break
    funcend = it.off()

    # --- overwrite の探索: funcend から後方へ、最初の mov (rd==0) ---
    while True:
        w = it.prev()
        if w is None:
            raise RuntimeError("後方の mov x0 が見つからない")
        r = is_mov_reg(w)
        if r is not None and r[0] == 0:
            break
    overwrite = it.off()
    return {"findpos": findpos, "funcend": funcend, "overwrite": overwrite}


def sliding_window_check(data):
    """照合用: 厳密なスライディングウィンドウで 7 命令パターンを全数探索する。
    貪欲走査が途中の偽陽性で本物を飛ばしていないかを確認する。"""
    hits = []
    n = len(data) // 4
    for i in range(n - 6):
        seq = [u32(data, (i + k) * 4) for k in range(7)]
        r0 = is_ldr_imm_uoff(seq[0])
        if r0 is None or r0[2] != 0x10:
            continue
        r1 = is_cmp_imm(seq[1])
        if r1 is None or r1[1] != 4:
            continue
        if is_branch_imm(seq[2]) is None:
            continue
        r3 = is_cmp_imm(seq[3])
        if r3 is None or r3[1] != 2:
            continue
        if is_branch_imm(seq[4]) is None:
            continue
        r5 = is_cmp_imm(seq[5])
        if r5 is None or r5[1] != 1:
            continue
        if is_branch_imm(seq[6]) is None:
            continue
        hits.append(i * 4)  # パターン先頭のファイルオフセット
    return hits


# ---------------------------------------------------------------------------
# メイン
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser(description="iBoot64Patcher sigcheck (iOS15) の Python 静的再現")
    ap.add_argument("--llb", default="build/llb/LLB.n112.dec.bin")
    ap.add_argument("--json", default=None, help="結果 JSON の出力先 (任意)")
    args = ap.parse_args()

    with open(args.llb, "rb") as f:
        data = f.read()
    base = struct.unpack_from("<Q", data, 0x300)[0]
    print("LLB: %s (%d bytes), base=0x%x" % (args.llb, len(data), base))

    res = find_sigcheck_pattern(data)
    findpos, funcend, overwrite = res["findpos"], res["funcend"], res["overwrite"]

    print("\n== 7 命令パターン (findpos は最後の分岐命令) ==")
    pat_start = findpos - 6 * 4
    for k in range(7):
        off = pat_start + k * 4
        print("  0x%06x (VA 0x%x): 0x%08x  %s" % (
            off, base + off, u32(data, off), decode(u32(data, off), off)))
    print("  findpos = 0x%x (VA 0x%x)" % (findpos, base + findpos))

    print("\n== 4 連続 LDP (funcend はその次の命令) ==")
    for k in range(4):
        off = funcend - 4 * 4 + k * 4  # 4 個の LDP は funcend-16 .. funcend-4
        print("  0x%06x (VA 0x%x): 0x%08x  %s" % (
            off, base + off, u32(data, off), decode(u32(data, off), off)))
    print("  funcend = 0x%x (VA 0x%x): 0x%08x  %s" % (
        funcend, base + funcend, u32(data, funcend), decode(u32(data, funcend), funcend)))

    print("\n== overwrite (後方探索で見つけた最初の mov x0) ==")
    w = u32(data, overwrite)
    r = is_mov_reg(w)
    print("  0x%06x (VA 0x%x): 0x%08x  %s" % (
        overwrite, base + overwrite, w, decode(w, overwrite)))
    print("  パッチ内容: movz x0, #0 (0xd2800000) をこの位置に書き込む")
    print("  (C++ の new_immediate_movz(overwrite, 0, 0, 0) と同一)")

    # 検証: 見つかったパターンがソースのコメントと一致するか
    words = [u32(data, pat_start + k * 4) for k in range(7)]
    ldr = is_ldr_imm_uoff(words[0])
    checks = {
        "ldr x8,[x19,#0x10]": ldr == (8, 19, 0x10),
        "cmp #4": is_cmp_imm(words[1]) == (8, 4),
        "b.cond": is_branch_imm(words[2]) is not None,
        "cmp #2": is_cmp_imm(words[3]) == (8, 2),
        "b.cond": is_branch_imm(words[4]) is not None,
        "cmp #1": is_cmp_imm(words[5]) == (8, 1),
        "b.cond": is_branch_imm(words[6]) is not None,
        "overwrite が mov x0, xN": r is not None and r[0] == 0,
    }
    print("\n== 検証 (ソースコメントとの一致) ==")
    for k, v in checks.items():
        print("  [%s] %s" % ("OK " if v else "NG ", k))

    # 照合: スライディングウィンドウでも同じ場所が見つかるか
    hits = sliding_window_check(data)
    print("\n== 照合 (スライディングウィンドウ) ==")
    print("  7 命令パターンの全ヒット: %s" % (
        ["0x%x" % h for h in hits] if hits else "なし"))
    print("  貪欲走査のパターン先頭 0x%x は %s" % (
        pat_start, "含まれる" if pat_start in hits else "含まれない (要調査)"))

    out = {
        "llb": args.llb, "base": hex(base),
        "pattern_start": hex(pat_start), "findpos": hex(findpos),
        "funcend": hex(funcend), "overwrite": hex(overwrite),
        "overwrite_va": hex(base + overwrite),
        "overwrite_insn": decode(w, overwrite),
        "pattern_words": [hex(x) for x in words],
        "checks": checks,
        "sliding_window_hits": [hex(h) for h in hits],
    }
    if args.json:
        with open(args.json, "w") as f:
            json.dump(out, f, indent=2)
        print("\n結果を %s に保存" % args.json)
    print("\n結論: sigcheck パターンは %s" % (
        "マッチした (iBoot64Patcher の iOS15 sigcheck パッチはこの LLB に適用可能)"
        if all(checks.values()) and pat_start in hits else
        "部分的にしか一致しないか、照合で不一致あり (docs 参照)"))


if __name__ == "__main__":
    sys.exit(main())
