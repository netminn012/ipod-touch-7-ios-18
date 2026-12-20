#!/usr/bin/env python3
# build_cryptex_container.py — N112 向け Cryptex「器」(cryptex1/currend) を組み立てる。
#
# 背景 (docs/cryptex-design.md に詳述):
#   iOS 17 世代の Preboot には cryptex1/current があり、中に
#     os.dmg / os.dmg.root_hash / os.dmg.trustcache
#     app.dmg / app.dmg.root_hash / app.dmg.trustcache
#     apticket.<board>.im4m
#   が入っている。iPad 6 移植はこれを cryptex1/currend へ複製し dmg だけ 18 の物に
#   差し替えた。iOS 15 の N112 には器自が無いので、このスクリプトで器を新規生成する。
#
# 方針:
#   - 部品はコピーで配置する (入力ファイルを移動・変更しない)。
#   - 部品が1つでも欠けたらエラーで止まる (中途半端な器を「完成」と誤認させない)。
#   - trustcache / root_hash / IM4M は形式の簡易チェックを行い、ダミーデータでの
#     ドライラン時は --allow-dummy で警告に格下げして BUILD_INFO.json に記録する。
#   - 出力先に既存ファイルがある場合は上書きしない (破壊防止)。
#
# 使い方:
#   python3 build_cryptex_container.py \
#     --os-dmg os.dmg --app-dmg app.dmg --im4m IM4M \
#     --system-trustcache 094-33089-046.dmg.aea.trustcache \
#     --system-root-hash  094-33089-046.dmg.aea.root_hash \
#     --app-trustcache    094-32850-046.dmg.trustcache \
#     --app-root-hash     094-32850-046.dmg.root_hash \
#     --out out_preboot [--name currend] [--board n112ap] [--allow-dummy]
import argparse, hashlib, json, os, shutil, sys

# 出力ファイル名 → 入力の対応表 (on-device の命名規則に合わせる)
# os.dmg 系が System Cryptex、app.dmg 系が App Cryptex。
LAYOUT = [
    ("os-dmg",            "os.dmg"),
    ("system-root-hash",  "os.dmg.root_hash"),
    ("system-trustcache", "os.dmg.trustcache"),
    ("app-dmg",           "app.dmg"),
    ("app-root-hash",     "app.dmg.root_hash"),
    ("app-trustcache",    "app.dmg.trustcache"),
    # apticket は board 名を含むので別扱い (apticket.<board>.im4m)
]


def sha256_of(path):
    # ファイルの SHA-256 を返す (配置後の照合用)
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            h.update(chunk)
    return h.hexdigest()


def check_im4p(path):
    # trustcache / root_hash は DER 形式の IM4P (先頭が ASN.1 SEQUENCE=0x30 で、
    # 直後に 'IM4P' の OCTET STRING が来る) であるはず。実測 (18.7.12 IPSW) に基づく。
    with open(path, "rb") as f:
        head = f.read(16)
    return head[:1] == b"\x30" and b"IM4P" in head


def check_im4m(path):
    # IM4M は DER 形式の IMG4 マニフェスト (先頭が ASN.1 SEQUENCE=0x30 で、
    # 冒頭に 'IM4M' の OCTET STRING が来る)。文字列を全体から探すだけだと
    # ダミーのテキストファイルに紛れた "IM4M" の文字でも通ってしまうので、
    # 先頭バイトと位置まで見る。
    with open(path, "rb") as f:
        head = f.read(64)
    return head[:1] == b"\x30" and b"IM4M" in head


def main():
    ap = argparse.ArgumentParser(description="Build cryptex1 container for N112 port")
    ap.add_argument("--os-dmg", required=True, help="復号済み System Cryptex dmg")
    ap.add_argument("--app-dmg", required=True, help="App Cryptex dmg")
    ap.add_argument("--im4m", required=True, help="onboard IM4M (apticket の元)")
    ap.add_argument("--system-trustcache", required=True)
    ap.add_argument("--system-root-hash", required=True)
    ap.add_argument("--app-trustcache", required=True)
    ap.add_argument("--app-root-hash", required=True)
    ap.add_argument("--board", default="n112ap", help="apticket のファイル名に使う board 名")
    ap.add_argument("--name", default="currend",
                    help="cryptex1 直下のフォルダ名 (ipad6 方式に合わせ既定は currend)")
    ap.add_argument("--out", required=True, help="出力先 (Preboot ルート相当のディレクトリ)")
    ap.add_argument("--allow-dummy", action="store_true",
                    help="形式チェック失敗をエラーでなく警告にする (ドライラン用)")
    args = ap.parse_args()

    inputs = {
        "os-dmg": args.os_dmg, "app-dmg": args.app_dmg, "im4m": args.im4m,
        "system-trustcache": args.system_trustcache,
        "system-root-hash": args.system_root_hash,
        "app-trustcache": args.app_trustcache,
        "app-root-hash": args.app_root_hash,
    }

    # --- 部品の存在チェック: 欠けたらここで止まる ---
    missing = [k for k, p in inputs.items() if not (os.path.isfile(p) and os.path.getsize(p) > 0)]
    if missing:
        print(f"ERROR: 部品が不足しています: {missing}", file=sys.stderr)
        return 2

    # --- 形式の簡易チェック (実データの取り違え検出用) ---
    warnings = []
    for key in ("system-trustcache", "system-root-hash", "app-trustcache", "app-root-hash"):
        if not check_im4p(inputs[key]):
            warnings.append(f"{key}: IM4P 形式に見えません ({inputs[key]})")
    if not check_im4m(inputs["im4m"]):
        warnings.append(f"im4m: IM4M 形式に見えません ({inputs['im4m']})")
    if warnings and not args.allow_dummy:
        for w in warnings:
            print(f"ERROR: {w}", file=sys.stderr)
        print("ダミーデータでの検証なら --allow-dummy を付けてください", file=sys.stderr)
        return 3
    for w in warnings:
        print(f"WARNING: {w}")

    # --- 出力先の安全確認: 既存の器は上書きしない ---
    dest = os.path.join(args.out, "cryptex1", args.name)
    if os.path.exists(dest) and os.listdir(dest):
        print(f"ERROR: 出力先が既に存在し空ではありません: {dest}", file=sys.stderr)
        return 4
    os.makedirs(dest, exist_ok=True)

    # --- 配置 (コピー) と台帳 (BUILD_INFO.json) の作成 ---
    info = {"board": args.board, "folder": args.name, "warnings": warnings, "files": {}}
    jobs = [(inputs[k], os.path.join(dest, out_name)) for k, out_name in LAYOUT]
    jobs.append((inputs["im4m"], os.path.join(dest, f"apticket.{args.board}.im4m")))
    for src, dst in jobs:
        shutil.copyfile(src, dst)
        # コピー元とコピー先のハッシュが一致することを確認する
        h_src, h_dst = sha256_of(src), sha256_of(dst)
        assert h_src == h_dst, f"hash mismatch: {src}"
        info["files"][os.path.basename(dst)] = {
            "source": os.path.abspath(src), "size": os.path.getsize(dst), "sha256": h_dst,
        }
        print(f"  placed {os.path.basename(dst)} ({os.path.getsize(dst)} bytes)")

    # 台帳は Apple のファイルと誤認されない名前で置く
    with open(os.path.join(dest, "BUILD_INFO.json"), "w") as f:
        json.dump(info, f, ensure_ascii=False, indent=1)
    print(f"OK: {dest} に器を生成しました (部品 {len(jobs)} 点)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
