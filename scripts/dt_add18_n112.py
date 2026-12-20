#!/usr/bin/env python3
# dt_add18_n112.py — dt_add17_n112.py の出力 (または N112 15.8.8 DT) に
# J171 (iPad 7) 18.7.12 DT 由来の 18 世代追加分を移植する。
#
# 対象は refs/iphone-7-7p-ios-18/tools/dt_add18.py と同じ一覧だが、実装は
# 本プロジェクトのバイナリ DT 形式 (scripts/dt_tool.py の Node ツリー) 向けに
# 一から書き直したもの。JSON 経由ではないのでプロパティ値は生バイトのまま
# コピーされる。
#
# 使い方:
#   python3 dt_add18_n112.py <base.fdt> <donor18.fdt> <out.fdt>
#   base    : N112 DT (dt_add17_n112.py の出力推奨。素の 15.8.8 DT でも可)
#   donor18 : J171 18.7.12 の DT (例: data/dt_j171.fdt)
#
# N112 固有の差分 (iPhone 7 向けの元スクリプトとの違い):
#   - /defaults serial-device は phandle 値。ドナーの値 (0x3c) はドナー側の
#     /arm-io/uart0 を指すので、ベース側の同じパスのノード (/arm-io/uart0、
#     N112 では phandle 0x37) の値に向け直す。ドナーの値をそのまま使うと
#     XNU がコンソール前に止まる (元スクリプトの注記)。
#   - /device-tree の device-tree-tag を 18 世代の値に置換する
#     (dt_add17 で入れた 17 世代のタグを上書きする)。
#   - 移植ノードの親 /osenvironments は N112 の素の DT にも存在する
#     (子は recovery/diagnostics/darwinos-ramdisk の 3 つ)。
#     親が無い場合に備えて空のシェルノードを作る処理も入れてあるが、
#     N112 では発動しない見込み。
#   - mobiledevice-min-ver / time-stamp は意図的に入れない
#     (元スクリプトと同じ)。
#   - ベースの model / compatible が iPod9,1 / N112AP であること、
#     ドナーが J171AP / iPad7,11 であることを検査し、違えば中断する。
#   - 出力先が入力ファイルと同じパスなら中断する (元 DT の上書き防止)。

import copy
import struct
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from dt_tool import (  # noqa: E402
    Node,
    all_phandles,
    parse,
    renumber_phandles,
    fix_phandle_refs,
    serialize,
)

# (ノードパス, プロパティ名)。ドナーからベースへ値を丸ごとコピーする。
PROPS = [
    ("/device-tree", "device-tree-tag"),
    ("/device-tree/chosen", "darwinos-security-environment"),
    ("/device-tree/chosen", "repair-environment"),
    ("/device-tree/chosen", "repair-history"),
    ("/device-tree/chosen", "sidp-rom-manifest-hash"),
    ("/device-tree/chosen", "unrestricted-subsystem-root"),
    ("/device-tree/product", "has-virtualization"),
    ("/device-tree/product", "exclaves-enabled"),
    ("/device-tree/product", "has-exclaves"),
    ("/device-tree/product/audio", "supports-auto-mic-mode"),
]

# phandle を持つプロパティ。ドナーの値が指すノードをパスで探し、ベース側の
# 同じパスのノードの phandle に向け直す。
PHANDLE_PROPS = [
    ("/device-tree/defaults", "serial-device"),
]

# 丸ごと移植するノード (無ければ追加、あればそのまま残す)。
# 子ノード (osenvironments の set-* 子など) も含めて再帰的に phandle を振り直す。
NODES = [
    "/device-tree/osenvironments/embedded-darwinos-environment",
    "/device-tree/osenvironments/macos-darwinos-environment",
    "/device-tree/osenvironments/trusted-darwinos-environment",
    "/device-tree/osenvironments/repair-environment",
    "/device-tree/osenvironments/recovery-environment/image4-allow-magazine-updates",
]

TAG = "dt_add18_n112"


def path_map(node, prefix=""):
    """ノードツリーを「/device-tree/...」パス -> ノードの辞書にする。"""
    here = prefix + "/" + node.name()
    out = {here: node}
    for child in node.children:
        out.update(path_map(child, here))
    return out


def phandle_of(node):
    """ノードの AAPL,phandle を int で返す。無ければ None。"""
    raw = node.get("AAPL,phandle")
    if raw and len(raw) == 4:
        return struct.unpack("<I", raw)[0]
    return None


def set_prop(node, prop):
    """プロパティを差し替える。無ければプロパティ末尾に追加する。"""
    name = prop[0]
    for i, (n, _f, _d) in enumerate(node.properties):
        if n == name:
            node.properties[i] = prop
            return "replaced"
    node.properties.append(prop)
    return "added"


def main(argv):
    if len(argv) < 4:
        print(f"usage: {argv[0]} <base.fdt> <donor18.fdt> <out.fdt>")
        return 2
    base_path, donor_path, out_path = Path(argv[1]), Path(argv[2]), Path(argv[3])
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
    # phandle プロパティの期待値 (自己検証用)。向け直し後の値を記録する。
    expected_phandle_props = {}

    # --- プロパティのコピー ---
    for path, prop_name in PROPS:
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

    # --- phandle プロパティの向け直し (serial-device -> 自機の uart0) ---
    for path, prop_name in PHANDLE_PROPS:
        if path not in donor_map or path not in base_map:
            print(f"{TAG}: missing {path} in donor or base")
            return 1
        src = next(
            (p for p in donor_map[path].properties if p[0] == prop_name), None
        )
        if src is None or len(src[2]) != 4:
            print(f"{TAG}: missing {path}:{prop_name} in donor (or not a phandle)")
            return 1
        donor_ph = struct.unpack("<I", src[2])[0]
        # ドナー側でその phandle を持つノードをパスで探す。
        target = next(
            (p for p, n in donor_map.items() if phandle_of(n) == donor_ph), None
        )
        if target is None or target not in base_map:
            print(f"{TAG}: {path}:{prop_name} = {donor_ph:#x} -> {target}: no such node in base")
            return 1
        base_ph = phandle_of(base_map[target])
        if base_ph is None:
            print(f"{TAG}: {target} has no AAPL,phandle in base")
            return 1
        new_prop = (src[0], src[1], struct.pack("<I", base_ph))
        action = set_prop(base_map[path], new_prop)
        expected_phandle_props[(path, prop_name)] = new_prop
        log.append(f"{action} {path}:{prop_name} = {base_ph:#x} ({target}; donor {donor_ph:#x})")

    # --- ノードの移植 (無ければドナーから丸ごとコピー、phandle を振り直す) ---
    for path in NODES:
        if path in base_map:
            print(f"{TAG}: {path} already present, kept")
            continue
        parent_path, _leaf = path.rsplit("/", 1)
        if path not in donor_map:
            print(f"{TAG}: missing {path} in donor")
            return 1
        if parent_path not in base_map:
            # 親が無い場合は空のシェルノードを作る (N112 では発動しない見込み)。
            # name + 新しい phandle だけを持たせ、子はこの後の移植で足す。
            shell = Node()
            shell.properties = [
                ("name", 0, parent_path.rsplit("/", 1)[1].encode("ascii") + b"\x00"),
                ("AAPL,phandle", 0, struct.pack("<I", next_ph)),
            ]
            next_ph += 1
            grandparent_path = parent_path.rsplit("/", 1)[0]
            base_map[grandparent_path].children.append(shell)
            base_map[parent_path] = shell
            log.append(f"added shell node {parent_path} (parent was missing)")
        new_node = copy.deepcopy(donor_map[path])
        mapping = {}
        next_ph = renumber_phandles(new_node, next_ph, mapping)
        fix_phandle_refs(new_node, mapping)
        base_map[parent_path].children.append(new_node)
        base_map[path] = new_node
        log.append(f"added node {path} (phandle renumber: {len(mapping)} nodes)")

    out = serialize(base)
    out_path.write_bytes(out)

    # --- 自己検証: 出力を読み直し、コピーした値が期待通りか ---
    check, end_out = parse(out)
    assert end_out == len(out), "出力 DT の末尾まで読めなかった"
    check_map = path_map(check)
    errors = []
    for path, prop_name in PROPS:
        want = next((p for p in donor_map[path].properties if p[0] == prop_name), None)
        got = next((p for p in check_map[path].properties if p[0] == prop_name), None)
        if got != want:
            errors.append(f"{path}:{prop_name} mismatch")
    for path in NODES:
        if path not in check_map:
            errors.append(f"{path} missing in output")
    for path, prop_name in PHANDLE_PROPS:
        got = next((p for p in check_map[path].properties if p[0] == prop_name), None)
        want = expected_phandle_props.get((path, prop_name))
        if got is None or len(got[2]) != 4:
            errors.append(f"{path}:{prop_name} missing in output")
        elif want is not None and got != want:
            # 向け直し先が間違っている (例: ドナーの phandle 値のまま) と失敗する。
            errors.append(f"{path}:{prop_name} not repointed to base node")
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
