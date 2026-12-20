#!/usr/bin/env python3
# decrypt_llb.py — TheAppleWiki に公開されている Firmware Key で LLB ペイロードを
# 復号し、パッチャが探す文字列の実在を静的に検証する。
# 復号は AES-256-CBC の素計算なので、openssl (OS 標準ツール) に委譲する。
# 対象 repo のバイナリは一切実行しない。
# 鍵の出典: TheAppleWiki "Keys:SkyUpdate 19H422 (iPod9,1)" (2026-11-30 取得)
import json
import re
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parent.parent
IM4P = BASE / "build" / "llb" / "LLB.n112.RELEASE.im4p"
OUT = BASE / "build" / "llb" / "LLB.n112.dec.bin"
KEYS = BASE / "build" / "llb" / "keys.json"


def main():
    # 公開鍵を読み込む (keys.json は Wiki の keys テンプレートから転記したもの)
    keys = json.loads(KEYS.read_text())
    iv, key = keys["LLBIV"], keys["LLBKey"]

    # IM4P からペイロード (先頭の大きな OCTET STRING) を切り出す
    # 構造: 30 len | "IM4P" | "illb" | "iBoot-7459.140.15" | 04 len <payload> | KBAG
    data = IM4P.read_bytes()
    # ペイロードの OCTET STRING はオフセット36から始まる (analyze_llb の解析結果)
    # DER 長さはロングフォーム (0x80|バイト数) なので、その分だけ読み進める
    assert data[36] == 0x04, "payload tag mismatch"
    nlen = data[37] & 0x7F
    ln = int.from_bytes(data[38:38 + nlen], "big")
    start = 38 + nlen
    payload = data[start:start + ln]
    print(f"payload: {len(payload)} bytes")

    # openssl で AES-256-CBC 復号する (パディングなし: ファームウェアは全面暗号化)
    dec = subprocess.run(
        ["openssl", "enc", "-aes-256-cbc", "-d", "-nopad",
         "-K", key, "-iv", iv],
        input=payload, capture_output=True, check=True).stdout
    OUT.write_bytes(dec)
    print(f"decrypted -> {OUT} ({len(dec)} bytes)")

    # 復号の成否は iBoot のベースアドレス (オフセット 0x300 の u64) と
    # 既知文字列の出現で判定する
    base_addr = int.from_bytes(dec[0x300:0x308], "little")
    print(f"iboot_base @0x300: {base_addr:#x}")
    targets = ["__PAGEZERO", "kernelcache", "devicetree", "AVE", "AVE.img4",
               "devicetree.img4", "com.apple.kernelcaches/kernelcache",
               "iBoot-", "illb", "LLB"]
    for t in targets:
        at = dec.find(t.encode())
        print(f"  {t!r}: {'FOUND @%#x' % at if at >= 0 else 'not found'}")
    # check_bootmode は関数名としては現れないことが多いので、関連文字列も見る
    for t in ["bootmode", "BootMode", "local boot", "LOCAL_BOOT"]:
        at = dec.find(t.encode())
        print(f"  {t!r}: {'FOUND @%#x' % at if at >= 0 else 'not found'}")


if __name__ == "__main__":
    main()
