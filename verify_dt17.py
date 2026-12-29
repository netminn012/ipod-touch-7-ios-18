#!/usr/bin/env python3
# verify_dt17.py — DT v3-17 の独立検証（dt_add17_n112.py の自己検証とは別）。
# v3 検証 (logs/dt_draft_verify_v3.log) と同じ観点で、17 のみ＋e-apfs を確認する。
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent / "scripts"))
from dt_tool import all_phandles, parse, serialize

V2 = Path("build/devicetree/DeviceTree.n112-ios18-draft.bin")
V3 = Path("build/devicetree/DeviceTree.n112-ios17-draft-v3.bin")
D17 = Path("data/dt_j171_17.7.fdt")

passes, fails = [], []
def check(name, ok, info=""):
    (passes if ok else fails).append(name)
    print(f"{'PASS' if ok else 'FAIL'} {name} {info}")

def path_map(node, prefix=""):
    here = prefix + "/" + node.name()
    out = {here: node}
    for c in node.children:
        out.update(path_map(c, here))
    return out

def rt(p):
    raw = p.read_bytes()
    n, end = parse(raw)
    return raw, n, end

raw3, n3, e3 = rt(V3)
raw2, n2, e2 = rt(V2)
rawd, nd, ed = rt(D17)
check("roundtrip-v3-17", serialize(n3) == raw3, f"size={len(raw3)}")
check("roundtrip-v2", serialize(n2) == raw2, f"size={len(raw2)}")
check("roundtrip-donor17", serialize(nd) == rawd, f"size={len(rawd)}")
check("v3-17-parse-end", e3 == len(raw3), f"end={e3}/{len(raw3)}")
m3, m2, md = path_map(n3), path_map(n2), path_map(nd)
phs = list(all_phandles(n3))
check("phandle-no-dup", len(phs) == len(set(phs)), f"nodes-with-phandle={len(phs)} max={max(phs)}")
check("node-count", len(m3) == 206, f"nodes={len(m3)} (v2={len(m2)})")

PROPS = [
    ("/device-tree", "device-tree-tag"),
    ("/device-tree/filesystems", "e-apfs"),
    ("/device-tree/product", "app-macho-architecture"),
    ("/device-tree/product", "partition-style"),
    ("/device-tree/defaults", "trm-enabled"),
    ("/device-tree/defaults", "trm-profile"),
    ("/device-tree/chosen", "cl4-entropy"),
    ("/device-tree/chosen", "host-os-information"),
    ("/device-tree/arm-io/ave", "reg"),
]
matched = 0
for path, name in PROPS:
    want = next((p for p in md[path].properties if p[0] == name), None)
    got = next((p for p in m3[path].properties if p[0] == name), None)
    ok = got == want and want is not None
    matched += ok
    check(f"prop17 {path}:{name}", ok)
check("dtadd-17-props-total", matched == len(PROPS), f"matched={matched}/{len(PROPS)}")
# ave reg は 5 本（各 16 B = LE u64 addr + LE u64 size）。5 本目は 0x7c00000/0xc000
import struct as _st
ave = next(p for p in m3["/device-tree/arm-io/ave"].properties if p[0] == "reg")
_ents = [(_st.unpack_from("<Q", ave[2], i * 16)[0], _st.unpack_from("<Q", ave[2], i * 16 + 8)[0]) for i in range(len(ave[2]) // 16)]
check("ave-reg-5th", len(_ents) == 5 and _ents[4] == (0x7C00000, 0xC000),
      f"entries={len(_ents)} 5th=0x{_ents[4][0]:x}/0x{_ents[4][1]:x} all={['0x%x/0x%x' % e for e in _ents]}")
# e-apfs 値がドナーと一致
eap = next(p for p in m3["/device-tree/filesystems"].properties if p[0] == "e-apfs")
eapd = next(p for p in md["/device-tree/filesystems"].properties if p[0] == "e-apfs")
check("eapfs-value-matches-donor17", eap == eapd, f"v3-17={eap[2]!r} donor17={eapd[2]!r}")
# v2 の全ノードが残っているか
missing = [p for p in m2 if p not in m3]
check("v2-nodes-all-present", not missing, f"missing={missing}")
added = [p for p in m3 if p not in m2]
check("added-nodes-expected", added == [], f"added={added}")
# v2 との差分は PROPS の 9 件のみか
unexpected, changed = [], []
for p in m3:
    if p not in m2:
        continue
    p2 = {n: (f, d) for n, f, d in m2[p].properties}
    p3 = {n: (f, d) for n, f, d in m3[p].properties}
    for n in p3:
        if n not in p2:
            if (p, n) not in [(a, b) for a, b in PROPS]:
                unexpected.append(f"{p}:{n}")
        elif p3[n] != p2[n]:
            if (p, n) not in [(a, b) for a, b in PROPS]:
                unexpected.append(f"{p}:{n} (changed)")
            else:
                changed.append(f"{p}:{n}")
check("no-unexpected-prop-changes", not unexpected, f"unexpected={unexpected}")
print(f"INFO changed-existing-props={len(changed)} {changed}")
# model / compatible 不変
check("model-compatible-unchanged",
      (m3["/device-tree"].get("model") or b"").split(b"\x00")[0] == b"iPod9,1"
      and (m3["/device-tree"].get("compatible") or b"").split(b"\x00")[0] == b"N112AP")
# serial-device は dt_add17 では追加されない（dt_add18 の管轄）— 情報のみ
print(f"INFO serial-device present in v3-17: {'serial-device' in dict((n, d) for n, f, d in m3['/device-tree/defaults'].properties)}")
print(f"INFO size v2={len(raw2)} v3-17={len(raw3)} delta={len(raw3)-len(raw2)} bytes")
print(f"\n{len(passes)} PASS / {len(fails)} FAIL")
sys.exit(1 if fails else 0)
