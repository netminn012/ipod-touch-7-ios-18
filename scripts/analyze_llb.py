#!/usr/bin/env python3
# analyze_llb.py — LLB (IM4P) を実行せずにバイト列だけで静的解析する。
# 目的: 復号前に分かること (IMG4 構造、暗号化の有無、版数文字列、
#       パッチャが探す文字列の可視性) を切り分ける。
# 注意: ペイロードが KBAG で暗号化されている場合、中身の文字列は
#       復号するまで一切見えない。それ自体が重要な結論になる。
import hashlib
import json
import re
import struct
import sys
from pathlib import Path


def der_read_len(data, off):
    """DER の長さフィールドを読み、(長さ, 次オフセット) を返す"""
    b = data[off]
    if b < 0x80:
        return b, off + 1
    n = b & 0x7F
    return int.from_bytes(data[off + 1: off + 1 + n], "big"), off + 1 + n


def scan_asn1_skeleton(data):
    """先頭から ASN.1 の大枠 (IMG4/IM4P) を読み、要素の位置と種類を列挙する"""
    out = []
    off = 0
    # 外側 SEQUENCE のタグと長さ
    if data[0] != 0x30:
        return out
    total, off = der_read_len(data, 1)
    out.append({"tag": "SEQUENCE(IMG4)", "len": total, "off": 0})
    end = off + total
    while off < end:
        tag = data[off]
        ln, hdr_end = der_read_len(data, off + 1)
        # 文字列系タグは中身を表示する (タイプ名や説明文が入る)
        preview = ""
        if tag in (0x16, 0x13, 0x0C):  # IA5String / PrintableString / UTF8String
            preview = data[hdr_end: hdr_end + ln].decode("ascii", "replace")
        out.append({"tag": hex(tag), "len": ln, "off": off, "preview": preview})
        # OCTET STRING の中身は掘らずに丸ごとスキップする (ペイロード本体)
        off = hdr_end + ln
    return out


def printable_strings(data, minlen=4):
    """印字可能 ASCII の連続を抽出する (暗号化部からは原理的に出てこない)"""
    return [m.group().decode("ascii") for m in re.finditer(rb"[\x20-\x7e]{%d,}" % minlen, data)]


def main():
    path = Path(sys.argv[1] if len(sys.argv) > 1 else
                Path(__file__).resolve().parent.parent / "build" / "llb" / "LLB.n112.RELEASE.im4p")
    data = path.read_bytes()
    res = {"file": str(path), "size": len(data),
           "sha256": hashlib.sha256(data).hexdigest()}

    # 1) IMG4/IM4P 構造の大枠
    res["asn1_skeleton"] = scan_asn1_skeleton(data)
    res["magic"] = data[:4].decode("ascii", "replace")

    # 2) KBAG の有無 = ペイロード暗号化の証拠。KBAG は暗号化 IV/Key の入れ物で、
    #    復号には SEP の GID 鍵 (実機) か公開 Firmware Key が必要になる
    kbag_at = [m.start() for m in re.finditer(rb"KBAG", data)]
    res["kbag_count"] = len(kbag_at)
    res["kbag_offsets"] = kbag_at

    # 3) iBoot バージョン文字列 (平文で見える場所にある場合のみ拾える)
    m = re.search(rb"iBoot-\d+(\.\d+)*", data)
    res["iboot_version"] = m.group().decode() if m else None
    if m:
        # iBoot64Patcher の世代判定は先頭数値で行う (例: 7429.x → iOS15 クラス >=7400)
        res["iboot_major"] = int(re.search(rb"iBoot-(\d+)", m.group()).group(1))

    # 4) パッチャが探す文字列の可視性チェック
    targets = ["__PAGEZERO", "kernelcache", "devicetree", "AVE", "AVE.img4",
               "devicetree.img4", "com.apple.kernelcaches", "check_bootmode",
               "LLB", "n112", "N112"]
    res["string_visibility"] = {t: (t.encode() in data) for t in targets}

    # 5) 平文で見える文字列の全量 (暗号化されていないメタデータの把握用)
    strs = printable_strings(data)
    res["printable_string_count"] = len(strs)
    res["printable_strings_sample"] = strs[:60]

    print(json.dumps(res, ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
