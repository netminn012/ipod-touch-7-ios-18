#!/usr/bin/env python3
# dt_tool.py — Apple DeviceTree バイナリの読み書きツール (無損失)
#
# dt_parse.py は表示用に値を解釈してしまい元に戻せないため、こちらは
# プロパティ値を生バイトのまま保持し、バイナリへの再シリアライズ (repack) を可能にする。
# フォーマット (devicetree-parse.c で確認した実物仕様):
#   ノード     = u32 n_properties, u32 n_children, プロパティ群, 子ノード群
#   プロパティ = char name[32], u16 size, u16 flags, data[size] (4バイト境界パディング)
#
# サブコマンド:
#   roundtrip <in.bin> <out.bin>       : パース→再シリアライズし、バイト一致を検証する
#   transplant <base.bin> <donor.bin> <out.bin> : donor から不足ノードを base へ移植する

import struct
import sys
from pathlib import Path


class Node:
    """DT ノード。properties は (名前, flags, 生バイト) のリスト (順序を保持)"""

    def __init__(self):
        self.properties = []  # [(name:str, flags:int, data:bytes)]
        self.children = []    # [Node]

    def get(self, name):
        for n, f, d in self.properties:
            if n == name:
                return d
        return None

    def name(self):
        raw = self.get("name")
        return raw.split(b"\x00")[0].decode("ascii", "replace") if raw else "?"


def parse(data: bytes, off: int = 0):
    """バイナリを Node ツリーに変換する。(ノード, 次オフセット) を返す"""
    n_props, n_children = struct.unpack_from("<II", data, off)
    off += 8
    node = Node()
    for _ in range(n_props):
        # プロパティヘッダ: 名前32 + サイズ u16 + フラグ u16
        pname = data[off:off + 32].split(b"\x00")[0].decode("ascii", "replace")
        size, flags = struct.unpack_from("<HH", data, off + 32)
        raw = data[off + 36: off + 36 + size]
        node.properties.append((pname, flags, raw))
        off += 36 + ((size + 3) & ~3)  # 4バイト境界パディング
    for _ in range(n_children):
        child, off = parse(data, off)
        node.children.append(child)
    return node, off


def serialize(node: Node) -> bytes:
    """Node ツリーをバイナリに戻す"""
    out = struct.pack("<II", len(node.properties), len(node.children))
    for pname, flags, raw in node.properties:
        # 名前は32バイトに NUL パディング、データは4バイト境界にゼロパディング
        out += pname.encode("ascii").ljust(32, b"\x00")
        out += struct.pack("<HH", len(raw), flags)
        out += raw.ljust((len(raw) + 3) & ~3, b"\x00")
    for child in node.children:
        out += serialize(child)
    return out


def find_child(node: Node, name: str):
    """名前で直接の子を探す"""
    for c in node.children:
        if c.name() == name:
            return c
    return None


def all_phandles(node: Node, acc=None):
    """ツリー内の全 AAPL,phandle 値を集める"""
    if acc is None:
        acc = set()
    raw = node.get("AAPL,phandle")
    if raw and len(raw) == 4:
        acc.add(struct.unpack("<I", raw)[0])
    for c in node.children:
        all_phandles(c, acc)
    return acc


def renumber_phandles(node: Node, start: int, mapping: dict):
    """移植サブツリー内の AAPL,phandle を start から振り直し、旧→新の対応を記録する"""
    raw = node.get("AAPL,phandle")
    if raw and len(raw) == 4:
        old = struct.unpack("<I", raw)[0]
        mapping[old] = start
        # プロパティリスト内の該当エントリを差し替える
        node.properties = [
            (n, f, struct.pack("<I", start) if n == "AAPL,phandle" else d)
            for n, f, d in node.properties
        ]
        start += 1
    for c in node.children:
        start = renumber_phandles(c, start, mapping)
    return start


# phandle 参照を持つことが確認されているプロパティ名のみ書き換え対象とする。
# "value" (環境設定フラグ等) や "interrupt-masked-debug-mode" のようなスカラー値は
# 旧 phandle と偶然一致しても書き換えてはならない。実測 (2026-12-20):
# donor の移植対象サブツリー内に真の phandle 参照は 0 件で、4バイト値が donor phandle
# と一致した候補は全てスカラーだった (value=1/4/5/6、interrupt-masked-debug-mode=2)。
# v1 では mapping のキーが 191/215-225 と大きく偶然一致しなかったため誤変換は 0 件
# だったが、旧 phandle が小さい移植 (dynamic-object-map=7、amcc-ctrr=13/14/15 等)
# では誤変換が起きる。現時点で確認済みの単一 phandle 参照プロパティは
# "interrupt-parent" のみ。追加は実測で該当プロパティの存在を確認してから行うこと。
PHANDLE_REF_PROPS = frozenset({"interrupt-parent"})


def fix_phandle_refs(node: Node, mapping: dict):
    """移植サブツリー内で、旧 phandle を指している参照プロパティを新 phandle に書き換える"""
    fixed = []
    for n, f, d in node.properties:
        if n in PHANDLE_REF_PROPS and len(d) == 4:
            v = struct.unpack("<I", d)[0]
            if v in mapping:
                d = struct.pack("<I", mapping[v])
        fixed.append((n, f, d))
    node.properties = fixed
    for c in node.children:
        fix_phandle_refs(c, mapping)


def cmd_roundtrip(src, dst):
    """パース→再シリアライズの往復でバイトが一致するか検証する"""
    data = Path(src).read_bytes()
    tree, end = parse(data)
    out = serialize(tree)
    Path(dst).write_bytes(out)
    print(f"input {len(data)} bytes (parsed {end}), output {len(out)} bytes")
    print("ROUNDTRIP:", "OK - identical" if out == data else "MISMATCH")


# 移植対象: donor にあって base に無い場合に追加するノードのパス
TRANSPLANT_PATHS = [
    ("osenvironments",),          # darwinos 環境ノード群 (18 世代で必須)
    ("machine-timeouts",),         # 18 世代のタイムアウト定義
]


def cmd_transplant(base_path, donor_path, out_path):
    """base (N112) に donor (J171) の不足ノードを移植した DT を作る"""
    base, _ = parse(Path(base_path).read_bytes())
    donor, _ = parse(Path(donor_path).read_bytes())
    next_ph = max(all_phandles(base)) + 1
    report = []

    # ルート直下ノードの移植 (osenvironments / machine-timeouts)
    import copy
    for path in TRANSPLANT_PATHS:
        name = path[0]
        base_node = find_child(base, name)
        src_node = find_child(donor, name)
        if src_node is None:
            report.append(f"SKIP {name}: donor にも無い")
            continue
        if base_node is None:
            # ノードごと無い場合は丸ごと移植する
            new_node = copy.deepcopy(src_node)
            mapping = {}
            next_ph = renumber_phandles(new_node, next_ph, mapping)
            fix_phandle_refs(new_node, mapping)
            base.children.append(new_node)
            report.append(f"ADDED /{name} (phandle renumber: {len(mapping)} nodes)")
        else:
            # ノードはあるが子が欠けている場合は、欠けた子だけを移植する
            for src_child in src_node.children:
                if find_child(base_node, src_child.name()) is None:
                    new_node = copy.deepcopy(src_child)
                    mapping = {}
                    next_ph = renumber_phandles(new_node, next_ph, mapping)
                    fix_phandle_refs(new_node, mapping)
                    base_node.children.append(new_node)
                    report.append(
                        f"ADDED /{name}/{src_child.name()} (phandle renumber: {len(mapping)} nodes)")

    # chosen/dynamic-object-map の移植
    base_chosen = find_child(base, "chosen")
    donor_chosen = find_child(donor, "chosen")
    if base_chosen is not None and donor_chosen is not None:
        if find_child(base_chosen, "dynamic-object-map") is None:
            src_node = find_child(donor_chosen, "dynamic-object-map")
            if src_node is not None:
                import copy
                new_node = copy.deepcopy(src_node)
                mapping = {}
                next_ph = renumber_phandles(new_node, next_ph, mapping)
                fix_phandle_refs(new_node, mapping)
                base_chosen.children.append(new_node)
                report.append(f"ADDED /chosen/dynamic-object-map (phandle renumber: {len(mapping)} nodes)")
        # chosen への世代プロパティ追加 (iPad 6 の diff と同種)
        existing = {n for n, _, _ in base_chosen.properties}
        for prop in ("repair-environment", "darwinos-security-environment"):
            if prop not in existing:
                base_chosen.properties.append((prop, 0, struct.pack("<I", 0)))
                report.append(f"ADDED chosen property {prop}=0")
        # lock-regs/amcc 配下の ctrr-b/c/d の移植
        base_amcc = None
        for c in base_chosen.children:
            if c.name() == "lock-regs":
                base_amcc = find_child(c, "amcc")
        donor_amcc = None
        for c in donor_chosen.children:
            if c.name() == "lock-regs":
                donor_amcc = find_child(c, "amcc")
        if base_amcc is not None and donor_amcc is not None:
            for cname in ("amcc-ctrr-b", "amcc-ctrr-c", "amcc-ctrr-d"):
                if find_child(base_amcc, cname) is None:
                    src_node = find_child(donor_amcc, cname)
                    if src_node is not None:
                        import copy
                        new_node = copy.deepcopy(src_node)
                        mapping = {}
                        next_ph = renumber_phandles(new_node, next_ph, mapping)
                        fix_phandle_refs(new_node, mapping)
                        base_amcc.children.append(new_node)
                        report.append(f"ADDED /chosen/lock-regs/amcc/{cname} (phandle renumber: {len(mapping)} nodes)")

    out = serialize(base)
    Path(out_path).write_bytes(out)
    print("\n".join(report))
    print(f"output: {out_path} ({len(out)} bytes)")


if __name__ == "__main__":
    cmd = sys.argv[1]
    if cmd == "roundtrip":
        cmd_roundtrip(sys.argv[2], sys.argv[3])
    elif cmd == "transplant":
        cmd_transplant(sys.argv[2], sys.argv[3], sys.argv[4])
    else:
        print(__doc__)
        sys.exit(1)
