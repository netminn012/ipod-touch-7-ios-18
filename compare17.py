#!/usr/bin/env python3
# compare17.py — 17ドナー / 18ドナー / kc17 の kext 集合を比較し、
# N112 必要 10 件・SEP/biometric・iPhone 7 専用 kext の有無を出す。
import re, json

def parse(path):
    d = {}
    for line in open(path, encoding="utf-8", errors="replace"):
        m = re.match(r"0x[0-9a-f]+: (\S+?)(?: \(([^)]*)\))?\s*$", line.strip())
        if m:
            d[m.group(1)] = m.group(2) or ""
    return d

k17 = parse("build/17/logs/kernelcache17-kexts.log")
k18 = parse("build/17/logs/kernelcache18-kexts.log")
kc17 = parse("build/17/logs/kc17-kexts.log")
print(f"17 donor: {len(k17)}  18 donor: {len(k18)}  kc17: {len(kc17)}")
print(f"17 only (vs 18): {sorted(set(k17) - set(k18))}")
print(f"18 only (vs 17): {sorted(set(k18) - set(k17))}")
print(f"kc17 only (vs 17 donor): {sorted(set(kc17) - set(k17))}")
print(f"17 donor only (vs kc17): {sorted(set(k17) - set(kc17))}")

N112_10 = [
    ("com.apple.driver.IOBorealisOwl", "IOBorealisOwl"),
    ("com.apple.driver.AppleAD81006", "AD81006"),
    ("com.apple.driver.AppleC26Charger", "C26Charger"),
    ("com.apple.driver.AppleChestnutDisplayPMU", "ChestnutDisplayPMU"),
    ("com.apple.driver.AppleD2333PMU", "D2333PMU"),
    ("com.apple.driver.ApplePinotLCD", "PinotLCD"),
    ("com.apple.driver.AppleSN2400Charger", "SN2400Charger"),
    ("com.apple.driver.AppleVirtualMCA", "VirtualMCA"),
    ("com.apple.driver.AppleProxDriver", "ProxDriver"),
    ("com.apple.driver.AppleTopCaseActuatorHIDDriver", "TopCaseActuatorHIDDriver"),
]
print("\n== N112 必要 10 件 ==")
for bid, short in N112_10:
    print(f"  {short:26s} 17donor={k17.get(bid, 'ABSENT'):12s} 18donor={k18.get(bid, 'ABSENT'):12s} kc17={kc17.get(bid, 'ABSENT')}")

print("\n== SEP / biometric ==")
for bid in sorted(set(list(k17) + list(k18) + list(kc17))):
    if any(k in bid for k in ("SEP", "Biometric", "Mesa", "AppleSEP")):
        print(f"  {bid:60s} 17={k17.get(bid, '-'):10s} 18={k18.get(bid, '-'):10s} kc17={kc17.get(bid, '-')}")

print("\n== iPhone 7 専用（prebuilt 評価 §3.3 の 4 件） ==")
for bid in ["com.apple.driver.AppleCS42L71Audio", "com.apple.driver.AppleCS35L26Amp",
            "com.apple.driver.AppleMaggieARCAudio", "com.apple.driver.AppleHIDTransportUART"]:
    print(f"  {bid:55s} 17={k17.get(bid, 'ABSENT'):10s} 18={k18.get(bid, 'ABSENT'):10s} kc17={kc17.get(bid, 'ABSENT')}")

print("\n== バージョンが 17 と 18 で異なるもの（抜粋・件数） ==")
diff = [(b, k17[b], k18[b]) for b in set(k17) & set(k18) if k17[b] != k18[b]]
print(f"  {len(diff)} 件がバージョン違い")
for b, v17, v18 in sorted(diff)[:40]:
    print(f"  {b:60s} 17={v17} 18={v18}")
json.dump({"n17": len(k17), "n18": len(k18), "nkc17": len(kc17),
           "diff_ver": len(diff)}, open("build/17/logs/kext-compare-summary.json", "w"))
