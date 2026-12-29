#!/usr/bin/env python3
# fetch17.py — iPad 7 17.7 (21H16) IPSW から kernelcache + BuildManifest を
# HTTP Range 部分取得で抜き、build/17/ に保存する。IPSW 全量は落とさない。
# URL は refs/iphone-7-7p-ios-18/run.tool の ipsw_17 (L124 相当) と同一。
import os, subprocess, sys
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "scripts"))
import ipsw_partial

def curl_range(url, start, end):
    # urllib の IncompleteRead を避けるため curl（リトライ付き）で Range 取得する
    for attempt in range(1, 6):
        p = subprocess.run(
            ["curl", "-sS", "--retry", "3", "--retry-all-errors",
             "-H", "User-Agent: ipsw-partial/1.0",
             "-r", f"{start}-{end}", url],
            capture_output=True)
        if p.returncode == 0 and len(p.stdout) == end - start + 1:
            return p.stdout
        print(f"  range {start}-{end} attempt {attempt} failed "
              f"(rc={p.returncode}, got {len(p.stdout)} bytes), retrying...",
              file=sys.stderr)
    raise RuntimeError(f"curl range {start}-{end} failed after 5 attempts")

# ipsw_partial の range_get を curl 版で差し替える
ipsw_partial.range_get = curl_range

URL = "https://updates.cdn-apple.com/2024FallFCS/fullrestores/062-78914/A081E8C4-D00A-4FC5-A650-A42EA1726236/iPad_10.2_17.7_21H16_Restore.ipsw"
OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "build", "17")
os.makedirs(OUT, exist_ok=True)

total = ipsw_partial.head_size(URL)
print(f"total={total} bytes ({total/1e9:.2f} GB)")
entries = ipsw_partial.parse_cd(URL, total)
print(f"entries={len(entries)}")
for n in sorted(entries):
    if any(k in n.lower() for k in ("kernelcache", "devicetree", "ibss", "ibec", "sep-firmware", "trustcache")):
        print(f"  {n}  method={entries[n]['method']} csize={entries[n]['csize']} usize={entries[n]['usize']}")

for name, outname in [
    ("kernelcache.release.ipad7c", "kernelcache.release.ipad7c"),
    ("BuildManifest.plist", "BuildManifest.plist"),
]:
    if name not in entries:
        print(f"MISSING: {name}")
        continue
    data = ipsw_partial.extract(URL, entries, name)
    p = os.path.join(OUT, outname)
    with open(p, "wb") as f:
        f.write(data)
    print(f"wrote {p} ({len(data)} bytes)")
