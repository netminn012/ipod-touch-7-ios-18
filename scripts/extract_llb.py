#!/usr/bin/env python3
# extract_llb.py — iPod touch 7 (N112AP) の iOS 15.8.8 IPSW から LLB だけを
# HTTP Range で取得して build/llb/ に保存する。
# 本体ロジック (Central Directory 解析と展開) は ipsw_partial.py を再利用し、
# ここでは「対象ファイルの特定と保存」だけを行う。
import sys
from pathlib import Path

# プロジェクトの scripts/ を import パスに加える
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ipsw_partial

# 対象 IPSW (iPod9,1 / iOS 15.8.8 / 19H422、ipsw.me API で確認した公式 URL)
IPSW_URL = "https://updates.cdn-apple.com/2025FallFCS/fullrestores/122-76865/68174A8B-44B2-4689-B8D4-C8F42F4FFBEE/iPodtouch_7_15.8.8_19H422_Restore.ipsw"
# LLB の IPSW 内パス (all_flash 配下、ボード名 n112 が入る)
LLB_NAME = "Firmware/all_flash/LLB.n112.RELEASE.im4p"


def main():
    # 出力先を用意する
    outdir = Path(__file__).resolve().parent.parent / "build" / "llb"
    outdir.mkdir(parents=True, exist_ok=True)

    # IPSW の目次を取得し、LLB の実在を確認する
    total = ipsw_partial.head_size(IPSW_URL)
    entries = ipsw_partial.parse_cd(IPSW_URL, total)
    print(f"entries={len(entries)}")
    for n in sorted(entries):
        if "all_flash" in n and ("LLB" in n or "iBoot" in n):
            print(f"  {n}  usize={entries[n]['usize']}")
    if LLB_NAME not in entries:
        raise RuntimeError(f"{LLB_NAME} not found in IPSW")

    # LLB 本体を Range 抽出して保存する
    data = ipsw_partial.extract(IPSW_URL, entries, LLB_NAME)
    out = outdir / "LLB.n112.RELEASE.im4p"
    out.write_bytes(data)
    print(f"saved {out}: {len(data)} bytes")


if __name__ == "__main__":
    main()
