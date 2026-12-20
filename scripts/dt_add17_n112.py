#!/usr/bin/env python3
# dt_add17_n112.py — N112 (iPod touch 7) の 15.8.8 DeviceTree に
# J171 (iPad 7) 17.7 DT 由来の 17 世代追加分を移植する。
#
# 対象は refs/iphone-7-7p-ios-18/tools/dt_add17.py と同じ一覧だが、実装は
# 本プロジェクトのバイナリ DT 形式 (scripts/dt_tool.py の Node ツリー) 向けに
# 一から書き直したもの。JSON 経由ではないのでプロパティ値は生バイトのまま
# コピーされ、phandle 等の数値が文字列化で壊れることはない。
# (参考: dt_parse.py の JSON は AAPL,phandle の低位バイトが ASCII 印字可能だと
#  "7" のような文字列にしてしまい、数値として読めない。phandle の真値は
#  バイナリ側を見ること。)
#
# 使い方:
#   python3 dt_add17_n112.py <base.fdt> <donor17.fdt> <out.fdt> [--eapfs]
#   base    : N112 15.8.8 の DT (例: data/dt_n112.fdt のコピー)
#   donor17 : J171 17.7 の DT (例: data/dt_j171_17.7.fdt)
#   --eapfs : /filesystems e-apfs も入れる。既定では入れない。
#             e-apfs は Enhanced APFS (Data→Data+User の分割レイアウト) を
#             有効化するため、RD17 分割の判断とセットで決めること。
#             分割していない Data で e-apfs 付きで起動すると keybagd が
#             再起動する (adaptation.md §1(b) 参照)。
#
# N112 固有の差分 (iPhone 7 向けの元スクリプトとの違い):
#   - /product watch-companion / gps-capable、/arm-io/uart2/gps は N112 の
#     DT に元々存在しないため、改名の対象自体が無い。存在すれば改名し、
#     無ければ「not present」と記録して素通りする。
#   - chrome-identifier / framebuffer-identifier は入れない
#     (入れると userspace が端末を iPad 扱いする)。
#   - 新規ノードには base の最大 phandle+1 から振り直す。
#   - ベースの model / compatible が iPod9,1 / N112AP であること、
#     ドナーが J171AP / iPad7,11 であることを検査し、違えば中断する。
#   - 出力先が入力ファイルと同じパスなら中断する (元 DT の上書き防止)。

import copy
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dt_tool import (  # noqa: E402
    all_phandles,
    find_child,
    fix_phandle_refs,
    parse,
    renumber_phandles,
    serialize,
)

# (ノードパス, プロパティ名)。ドナーからベースへ値を丸ごとコピーする。
PROPS = [
    ("/device-tree", "device-tree-tag"),
    ("/device-tree/filesystems", "e-apfs"),  # --eapfs 指定時のみ
    ("/device-tree/product", "app-macho-architecture"),
    ("/device-tree/product", "partition-style"),
    ("/device-tree/defaults", "trm-enabled"),
    ("/device-tree/defaults", "trm-profile"),
    ("/device-tree/chosen", "cl4-entropy"),
    ("/device-tree/chosen", "host-os-information"),
    # 17 世代の AppleAVE2 は reg の範囲を 1 本ずつマップする。J171 17.7 には
    # 5 本目 0x07c00000/0xc000 があり、N112 15.8.8 には無い (4 本のみ)。
    # 無いまま 17/18 カーネルで動かすと AVE panic になる (元スクリプトの注記)。
    ("/device-tree/arm-io/ave", "reg"),
]

# (ノードパス, 旧プロパティ名, 新プロパティ名)。N112 には対象が無い見込み。
RENAMES = [
    ("/device-tree/product", "watch-companion", "watch-companion-off"),
    ("/device-tree/product", "gps-capable", "gps-capable-off"),
    ("/device-tree/arm-io/uart2/gps", "compatible", "compatible-off"),
    ("/device-tree/arm-io/uart2/gps", "device_type", "device_type-off"),
]

# 丸ごと移植するノード (無ければ追加、あればそのまま残す)。
NODES = [
    "/device-tree/chosen/dynamic-object-map",
    "/device-tree/machine-timeouts",
]

TAG = "dt_add17_n112"


def path_map(node, prefix=""):
    """ノードツリーを「/device-tree/...」パス -> ノードの辞書にする。"""
    here = prefix + "/" + node.name()
    out = {here: node}
    for child in node.children:
        out.update(path_map(child, here))
    return out


def set_prop(node, prop):
    """プロパティを差し替える。無ければプロパティ末尾に追加する。
    (name, flags, raw) のタプルをそのまま使うので値も flags も生のまま。"""
    name = prop[0]
    for i, (n, _f, _d) in enumerate(node.properties):
        if n == name:
            node.properties[i] = prop
            return "replaced"
    node.properties.append(prop)
    return "added"


def main(argv):
    if len(argv) < 4:
        print(f"usage: {argv[0]} <base.fdt> <donor17.fdt> <out.fdt> [--eapfs]")
        return 2
    base_path, donor_path, out_path = Path(argv[1]), Path(argv[2]), Path(argv[3])
    want_eapfs = "--eapfs" in argv[4:]
    # 入力ファイルの上書き防止 (out と base/donor が同じファイルなら中断)。
    if out_path.resolve() in (base_path.resolve(), donor_path.resolve()):
        print(f"{TAG}: refusing to overwrite input file: {out_path}")
        return 2

    base, end_base = parse(base_path.read_bytes())
    donor, end_donor = parse(donor_path.read_bytes())
    assert end_base == len(base_path.read_bytes()), "base DT の末尾まで読めなかった"
    assert end_donor == len(donor_path.read_bytes()), "donor DT の末尾まで読めなかった"
    base_map = path_map(base)
    donor_map = path_map(donor)

    # 取り違え防止: ベースは N112、ドナーは J171 であることを確認する。
    base_root, donor_root = base_map["/device-tree"], donor_map["/device-tree"]
    base_model = (base_root.get("model") or b"").split(b"\x00")[0]
    base_compat = (base_root.get("compatible") or b"").split(b"\x00")[0]
    donor_model = (donor_root.get("model") or b"").split(b"\x00")[0]
    donor_compat = (donor_root.get("compatible") or b"").split(b"\x00")[0]
    if (base_model, base_compat) != (b"iPod9,1", b"N112AP"):
        print(f"{TAG}: base is not N112 (model={base_model!r} compatible={base_compat!r})")
        return 2
    if (donor_model, donor_compat) != (b"iPad7,11", b"J171AP"):
        print(f"{TAG}: donor is not J171 (model={donor_model!r} compatible={donor_compat!r})")
        return 2

    next_ph = max(all_phandles(base)) + 1
    log = []

    # --- プロパティのコピー ---
    for path, prop_name in PROPS:
        if prop_name == "e-apfs" and not want_eapfs:
            print(f"{TAG}: skipping /filesystems:e-apfs (no --eapfs / split user volume)")
            continue
        if path not in donor_map or path not in base_map:
            print(f"{TAG}: missing {path} in donor or base")
            return 1
        src = next(
            (p for p in donor_map[path].properties if p[0] == prop_name), None
        )
        if src is None:
            print(f"{TAG}: missing {path}:{prop_name} in donor")
            return 1
        action = set_prop(base_map[path], tuple(src))
        log.append(f"{action} {path}:{prop_name}")

    # --- 改名 (N112 には対象が無い見込み。あれば改名、無ければ記録のみ) ---
    for path, old_name, new_name in RENAMES:
        node = base_map.get(path)
        if node is None:
            print(f"{TAG}: {path}:{old_name} not present (no such node), nothing to rename")
            continue
        hit = next((i for i, (n, _f, _d) in enumerate(node.properties) if n == old_name), None)
        if hit is None:
            print(f"{TAG}: {path}:{old_name} not present, nothing to rename")
            continue
        n, f, d = node.properties[hit]
        node.properties[hit] = (new_name, f, d)
        log.append(f"renamed {path}:{old_name} -> {new_name}")

    # --- ノードの移植 (無ければドナーから丸ごとコピー、phandle を振り直す) ---
    for path in NODES:
        if path in base_map:
            print(f"{TAG}: {path} already present, kept")
            continue
        parent_path, _leaf = path.rsplit("/", 1)
        if parent_path not in base_map or path not in donor_map:
            print(f"{TAG}: missing {path} in donor or parent {parent_path} in base")
            return 1
        new_node = copy.deepcopy(donor_map[path])
        mapping = {}
        next_ph = renumber_phandles(new_node, next_ph, mapping)
        fix_phandle_refs(new_node, mapping)
        base_map[parent_path].children.append(new_node)
        base_map[path] = new_node
        log.append(f"added node {path} (phandle renumber: {len(mapping)} nodes)")

    out = serialize(base)
    out_path.write_bytes(out)

    # --- 自己検証: 出力を読み直し、コピーした値がドナーとバイト一致するか ---
    check, end_out = parse(out)
    assert end_out == len(out), "出力 DT の末尾まで読めなかった"
    check_map = path_map(check)
    errors = []
    for path, prop_name in PROPS:
        if prop_name == "e-apfs" and not want_eapfs:
            continue
        want = next((p for p in donor_map[path].properties if p[0] == prop_name), None)
        got = next((p for p in check_map[path].properties if p[0] == prop_name), None)
        if got != want:
            errors.append(f"{path}:{prop_name} mismatch")
    for path in NODES:
        if path not in check_map:
            errors.append(f"{path} missing in output")
    phs = list(all_phandles(check))
    if len(phs) != len(set(phs)):
        errors.append("duplicate AAPL,phandle in output")
    if (check_map["/device-tree"].get("model") or b"").split(b"\x00")[0] != b"iPod9,1":
        errors.append("model changed (must stay iPod9,1)")
    if (check_map["/device-tree"].get("compatible") or b"").split(b"\x00")[0] != b"N112AP":
        errors.append("compatible changed (must stay N112AP)")

    for line in log:
        print(f"{TAG}: {line}")
    print(f"{TAG}: output {out_path} ({len(out)} bytes, nodes={len(check_map)})")
    if errors:
        print(f"{TAG}: VERIFY FAILED: {errors}")
        return 1
    print(f"{TAG}: VERIFY OK")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv))
