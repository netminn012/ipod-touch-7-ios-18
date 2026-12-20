#!/usr/bin/env python3
# dt_parse.py — Apple 独自 DeviceTree バイナリを JSON 化し、2つの DT を比較する
#
# フォーマットは khanhduytran0/devicetree-parse の devicetree-parse.c で確認した実物仕様:
#   ノード   = u32 n_properties, u32 n_children, プロパティ群, 子ノード群 (再帰)
#   プロパティ = char name[32], u16 size, u16 flags, data[size] (4バイト境界にパディング)
# flags の bit31 (0x8000 は u16 flags の上位側ではなく、値の置換指示) は iBoot が
# syscfg 等で値を差し替える印。ここでは flags をそのまま記録する。
#
# 使い方:
#   python3 dt_parse.py <dt1.bin> <dt2.bin> <outdir>
# outdir に <名前>.json (全ツリー) と compare サマリ (標準出力) を出す。

import json
import struct
import sys
from pathlib import Path


def parse_node(data: bytes, off: int):
    """off 位置のノードを読み、(ノードdict, 次のオフセット) を返す"""
    # ノードヘッダ: プロパティ数と子ノード数 (各 u32 LE)
    n_props, n_children = struct.unpack_from("<II", data, off)
    off += 8
    node = {"properties": {}, "children": []}
    for _ in range(n_props):
        # プロパティヘッダ: 名前32バイト + サイズ u16 + フラグ u16
        name = data[off:off + 32].split(b"\x00")[0].decode("ascii", "replace")
        size, flags = struct.unpack_from("<HH", data, off + 32)
        raw = data[off + 36: off + 36 + size]
        node["properties"][name] = decode_value(raw, flags)
        # データは4バイト境界までパディングされる
        off += 36 + ((size + 3) & ~3)
    for _ in range(n_children):
        child, off = parse_node(data, off)
        node["children"].append(child)
    return node, off


def decode_value(raw: bytes, flags: int):
    """プロパティ値を JSON 化しやすい形に変換する (表示用ヒューリスティクス)"""
    # 末尾 NUL の文字列はそのまま読む
    if raw and all(0x20 <= b < 0x7F or b == 0 for b in raw) and b"\x00" in raw[-1:]:
        return raw.split(b"\x00")[0].decode("ascii", "replace")
    # 4バイトなら整数として読む (DT の数値プロパティの多くがこれ)
    if len(raw) == 4:
        return struct.unpack("<I", raw)[0]
    # それ以外は16進文字列で保持する (バイナリテーブル類)
    return "hex:" + raw.hex()


def node_name(node):
    """ノードの表示名 (name プロパティ) を返す"""
    return node["properties"].get("name", "?")


def walk(node, path=""):
    """全ノードパスを列挙する (パス -> ノード)"""
    here = f"{path}/{node_name(node)}"
    out = {here: node}
    for c in node["children"]:
        out.update(walk(c, here))
    return out


def main():
    dt1_path, dt2_path, outdir = sys.argv[1], sys.argv[2], Path(sys.argv[3])
    outdir.mkdir(parents=True, exist_ok=True)
    trees = {}
    for p in (dt1_path, dt2_path):
        data = Path(p).read_bytes()
        tree, end = parse_node(data, 0)
        trees[p] = tree
        # パース結果を JSON として保存する
        (outdir / (Path(p).stem + ".json")).write_text(
            json.dumps(tree, ensure_ascii=False, indent=1))
        print(f"{p}: parsed {end}/{len(data)} bytes, root props={len(tree['properties'])}")

    # ノードパスの差分 (どちらにしか無いパス)
    t1, t2 = (walk(trees[dt1_path]), walk(trees[dt2_path]))
    only1 = sorted(set(t1) - set(t2))
    only2 = sorted(set(t2) - set(t1))
    print(f"\n== nodes only in {dt1_path} ({len(only1)}) ==")
    for p in only1:
        print("  -", p)
    print(f"\n== nodes only in {dt2_path} ({len(only2)}) ==")
    for p in only2:
        print("  -", p)

    # ルート直下の主要プロパティ比較 (compatible 等)
    print("\n== root properties diff ==")
    keys = set(trees[dt1_path]["properties"]) | set(trees[dt2_path]["properties"])
    for k in sorted(keys):
        v1 = trees[dt1_path]["properties"].get(k)
        v2 = trees[dt2_path]["properties"].get(k)
        if v1 != v2:
            print(f"  {k}: {str(v1)[:80]} != {str(v2)[:80]}")


if __name__ == "__main__":
    main()
