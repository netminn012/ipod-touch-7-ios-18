#!/usr/bin/env python3
# manifest_diff.py — 2つの IPSW の BuildManifest.plist を Range 取得して比較する。
# 比較するのは BuildIdentity (BoardID/ChipID/DeviceClass/RestoreBehavior) と
# 各コンポーネント (KernelCache/DeviceTree/SEP/iBSS/iBEC/RestoreRamDisk 等) のパス。
# これにより「どの部品がボード固有で、どの部品が共通か」を推測なしで言える。
import sys, json
sys.path.insert(0, "scripts")
from ipsw_partial import head_size, parse_cd, extract
import plistlib

def load_manifest(url):
    # IPSW URL から BuildManifest.plist だけを取得して dict 化する
    total = head_size(url)
    entries = parse_cd(url, total)
    return plistlib.loads(extract(url, entries, "BuildManifest.plist")), entries

def summarize(url):
    # 1つの IPSW の要約を作る: バージョン、対応機種、Identity ごとの部品表
    mf, entries = load_manifest(url)
    print(f"== {url.rsplit('/',1)[-1]}")
    print(f"   ProductVersion={mf.get('ProductVersion')} Build={mf.get('ProductBuildVersion')}")
    print(f"   SupportedProductTypes={mf.get('SupportedProductTypes')}")
    print(f"   top-level entries={len(entries)}")
    for ident in mf.get("BuildIdentities", []):
        info = ident.get("Info", {})
        print(f"   Identity: DeviceClass={info.get('DeviceClass')} BoardID={info.get('BoardID')} ChipID={info.get('ChipID')} RestoreBehavior={info.get('RestoreBehavior')} Variant={info.get('Variant')}")
        man = ident.get("Manifest", {})
        for key in ("KernelCache", "DeviceTree", "SEP", "iBSS", "iBEC", "LLB", "RestoreRamDisk", "OS", "Ap,SystemVolumeCanonicalMetadata"):
            if key in man:
                print(f"      {key}: {man[key].get('Info', {}).get('Path')}")
    return mf

if __name__ == "__main__":
    # 引数に IPSW URL を2つ渡す想定 (片方だけでも動く)
    for u in sys.argv[1:]:
        summarize(u)
