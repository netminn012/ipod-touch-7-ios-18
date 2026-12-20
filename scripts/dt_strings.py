#!/usr/bin/env python3
# dt_strings.py — DeviceTree (.im4p) を Range 取得し、中の可読文字列を抽出して比べる。
# IM4P は ASN.1 ラッパだが、FDT (Flattened Device Tree) 本体は平文文字列を含むため、
# 完全なデコードをしなくても compatible / model / ノード名の差分はここで確認できる。
# 完全な FDT パースは次のステップ (要: IM4P の payload 切り出し + dtc / fdtdump)。
import sys, re
sys.path.insert(0, "scripts")
from ipsw_partial import head_size, parse_cd, extract

def strings_of(url, path, minlen=4):
    # im4p バイト列から ASCII 文字列だけを抜く (strings コマンド相当)
    total = head_size(url)
    entries = parse_cd(url, total)
    data = extract(url, entries, path)
    print(f"== {path} ({len(data)} bytes) from {url.rsplit('/',1)[-1]}")
    seen = []
    for m in re.finditer(rb"[\x20-\x7e]{%d,}" % minlen, data):
        s = m.group().decode()
        seen.append(s)
    # ハードウェア同定に効くものだけ優先表示する
    keys = ("compatible", "model", "t8010", "n112", "j171", "j172", "ipad", "ipod", "display", "multitouch", "battery", "aapl", "arm-io", "sep", "wlan", "bluetooth", "camera", "audio")
    hit = [s for s in seen if any(k in s.lower() for k in keys)]
    for s in hit[:120]:
        print(f"   {s}")
    print(f"   (total strings: {len(seen)})")
    return seen

if __name__ == "__main__":
    # 引数: <IPSW_URL> <DeviceTreeのパス>
    strings_of(sys.argv[1], sys.argv[2])
