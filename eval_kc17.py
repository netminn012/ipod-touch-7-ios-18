#!/usr/bin/env python3
# eval_kc17.py — kc17 (iPhone 7 17-port kernelcache) を 17 ドナーと比較し、
# 18 の prebuilt 評価 (docs/prebuilt-kernelcache-evaluation.md) と同じ観点で調べる。
# 出力: build/17/logs/kc17-eval.txt
import plistlib, re, struct, sys

DONOR = "build/17/kernelcache.decompressed.bin"
KC17 = "build/scratch/kc17.im4p.decompressed"
OUT = open("build/17/logs/kc17-eval.txt", "w")

def log(*a):
    s = " ".join(str(x) for x in a)
    print(s)
    OUT.write(s + "\n")

def load(path):
    d = open(path, "rb").read()
    ncmds, sc = struct.unpack_from("<II", d, 16)
    o, segs = 32, {}
    for _ in range(ncmds):
        cmd, sz = struct.unpack_from("<II", d, o)
        if cmd == 0x19:
            nm = d[o+8:o+24].split(b"\x00")[0].decode()
            vm, vs, fo, fs = struct.unpack_from("<QQQQ", d, o+24)
            segs[nm] = (vm, vs, fo, fs)
        o += sz
    return d, segs

def split_prelink_dicts(d, segs):
    # __PRELINK_INFO は ID/IDREF 付き XML 断片で plistlib が読めないため、
    # scripts/kpf_graft_check.py と同じ方法で top-level <dict> を depth 分割する。
    pi = segs["__PRELINK_INFO"]
    info = d[pi[2]:pi[2]+pi[3]].rstrip(b"\0")
    arr = info.find(b"<key>_PrelinkInfoDictionary</key>")
    arr = info.find(b"<array>", arr)
    dicts, i, depth, cur = [], arr + len(b"<array>"), 0, None
    tag_re = re.compile(rb"</?dict>")
    while True:
        m = tag_re.search(info, i)
        if not m:
            break
        if m.group(0) == b"<dict>":
            if depth == 0:
                cur = m.start()
            depth += 1
        else:
            depth -= 1
            if depth == 0 and cur is not None:
                dicts.append(info[cur:m.end()])
                cur = None
            if depth < 0:
                break
        i = m.end()
        if len(dicts) > 400:
            break
    # ID 定義マップ（IDREF 解決用）
    idmap = {}
    for m in re.finditer(rb'<(string|integer|data) ID="(\d+)">([^<]*)</\1>', info):
        idmap[m.group(2).decode()] = m.group(3).decode(errors="replace")
    return dicts, idmap

def field(dd, key, idmap):
    m = re.search(rb"<key>" + re.escape(key.encode()) + rb"</key>\s*"
                  rb"<(string|integer)([^>]*?)>([^<]*)</\1>", dd)
    if m:
        tag, val = m.group(1).decode(), m.group(3).decode(errors="replace")
        if tag == "integer":
            try:
                return int(val, 0)
            except ValueError:
                return val
        return val
    m = re.search(rb"<key>" + re.escape(key.encode()) + rb"</key>\s*"
                  rb"<(string|integer)[^>]*IDREF=\"(\d+)\"[^>]*/>", dd)
    if m:
        return idmap.get(m.group(2).decode())
    return None

def prelink(d, segs):
    dicts, idmap = split_prelink_dicts(d, segs)
    out = {}
    for dd in dicts:
        bid = field(dd, "CFBundleIdentifier", idmap)
        if bid:
            out[bid] = (dd, idmap)
    return out

def info(pl, bid):
    ent = pl.get(bid)
    if not ent:
        return None
    dd, idmap = ent
    la = field(dd, "_PrelinkExecutableLoadAddr", idmap)
    return (field(dd, "CFBundleVersion", idmap),
            field(dd, "DTPlatformVersion", idmap),
            field(dd, "DTPlatformBuild", idmap),
            hex(la) if isinstance(la, int) else la,
            field(dd, "_PrelinkExecutableSize", idmap))

d17, s17 = load(DONOR)
dk, sk = load(KC17)
log("donor size:", len(d17), "kc17 size:", len(dk))
log("donor segs:", sorted(s17))
log("kc17 segs:", sorted(sk))

# --- セグメント別バイト比較 ---
log("\n== segment diff (donor vs kc17) ==")
for nm in sorted(set(s17) | set(sk)):
    if nm not in s17:
        log(f"  {nm}: ONLY in kc17 (vm={sk[nm][0]:#x} filesize={sk[nm][3]})")
        continue
    if nm not in sk:
        log(f"  {nm}: ONLY in donor")
        continue
    vm1, vs1, fo1, fs1 = s17[nm]
    vm2, vs2, fo2, fs2 = sk[nm]
    a, b = d17[fo1:fo1+fs1], dk[fo2:fo2+fs2]
    if len(a) != len(b):
        log(f"  {nm}: SIZE DIFF donor={len(a)} kc17={len(b)}")
        continue
    if a == b:
        log(f"  {nm}: identical ({len(a)} B)")
        continue
    runs, i, n = [], 0, len(a)
    while i < n:
        if a[i] != b[i]:
            j = i
            while j < n and a[j] != b[j]:
                j += 1
            runs.append((i, j - i))
            i = j
        else:
            i += 1
    log(f"  {nm}: {sum(r[1] for r in runs)} bytes differ in {len(runs)} runs: {runs[:12]}")

# --- bundle ID 集合 ---
def bundle_ids(d, segs):
    pi = segs["__PRELINK_INFO"]
    pl = d[pi[2]:pi[2]+pi[3]]
    ids = set()
    for m in re.finditer(rb"<key>CFBundleIdentifier</key><string>([^<]+)</string>", pl):
        i = m.start(); depth = 0
        for mm in re.finditer(rb"<dict>|</dict>", pl[:i]):
            depth += 1 if mm.group() == b"<dict>" else -1
        if depth == 2:
            ids.add(m.group(1).decode())
    return ids

b17, bk = bundle_ids(d17, s17), bundle_ids(dk, sk)
log(f"\nbundle IDs: donor={len(b17)} kc17={len(bk)}")
log("kc17 injected (vs donor):", sorted(bk - b17))
log("kc17 removed (vs donor):", sorted(b17 - bk))

# --- prelink バージョン ---
p17, pk = prelink(d17, s17), prelink(dk, sk)
log("\n== SEP / biometric kext versions (CFBundleVersion, DTPlatformVersion, DTPlatformBuild, LoadAddr, ExecSize) ==")
for bid in ["com.apple.driver.AppleBiometricSensor", "com.apple.driver.AppleBiometricServices",
            "com.apple.driver.AppleMesaSEPDriver", "com.apple.iokit.AppleSEPGenericTransfer",
            "com.apple.iokit.IOBiometricFamily", "com.apple.driver.AppleSEPManager",
            "com.apple.driver.AppleSEPKeyStore"]:
    log(f"  {bid}\n    donor={info(p17, bid)}\n    kc17 ={info(pk, bid)}")
log("\n== N112 10 kext versions in kc17 ==")
for bid in ["com.apple.audio.IOBorealisOwl", "com.apple.driver.AppleAD81006",
            "com.apple.driver.AppleC26Charger", "com.apple.driver.AppleChestnutDisplayPMU",
            "com.apple.driver.AppleD2333PMU", "com.apple.driver.ApplePinotLCD",
            "com.apple.driver.AppleSN2400Charger", "com.apple.driver.AppleVirtualMCA",
            "com.apple.driver.AppleProxDriver", "com.apple.driver.AppleTopCaseActuatorHIDDriver"]:
    log(f"  {bid}: {info(pk, bid)}")
log("\n== iPhone 7-specific 4 kext versions in kc17 ==")
for bid in ["com.apple.driver.AppleCS42L71Audio", "com.apple.driver.AppleCS35L26Amp",
            "com.apple.driver.AppleMaggieARCAudio", "com.apple.driver.AppleHIDTransportUART"]:
    log(f"  {bid}: {info(pk, bid)}")
OUT.close()
print("wrote build/17/logs/kc17-eval.txt")
