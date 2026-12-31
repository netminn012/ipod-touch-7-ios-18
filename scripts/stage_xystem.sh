#!/usr/bin/env bash
# stage_xystem.sh — N112 向け Xystem 構築の 18 用 VM 側ステージング。
#
# 目的: 実機工程の前に、VM 内で用意できる部品を build/staging/xystem/ に集め、
# 検証し、台帳 (MANIFEST.json) を作る。実機への接続・書き込みは一切行わない。
#
# 2026-12-31 再ステージ: DT は v4 (e-apfs 付き、split-Data 前提)、kernelcache は
# prebuilt の圧縮 IM4P (refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p)。
# 旧ステージング (DT v2、kernelcache 未ステージ) は git 履歴に残る。
# 17 トラック (scripts/stage_xystem_17.sh、build/staging/xystem17/) は変更しない。
#
# 集めるもの (VM 内で揃っている部品):
#   - 復号済み rootfs dmg (参照のみ。6.8GB のためコピーせず台帳に記録)
#   - Cryptex 器 (scripts/build_cryptex_container.py で生成。os.dmg は実物、
#     apticket のみダミー。実機の onboard blob ダンプで差し替える)
#   - KPF / openra1n / iBootPatch2 (ビルド済み)
#   - Turdus Pongo.bin、jbinit ramdisk.dmg / binpack.dmg (2026-12-19 ビルド済み)
#   - DeviceTree v4、prebuilt kernelcache (圧縮 IM4P)、復号済み LLB、
#     N112 用 jetsam plist、抽出済み dyld (参照用)
#   - 署名済み thermalmonitord (18 用。`build/15-files/thermalmonitord/thermalmonitord.18-n112-patched-signed`。
#     未署名の patched バイナリは stock 署名が 5 ワードのパッチで無効化されて
#     いるため、ステージングするのは署名済みのもののみ)
#
# 揃っていないもの (台帳の missing 欄に記録。実機工程の前に別途用意が必要):
#   - sep_racer バイナリ
#   - LLB.img4 / devicetred.img4 / kernelcachd / EVA.img4 (IM4M 署名が必要)
#     kernelcachd の入力はステージング内の prebuilt 圧縮 IM4P
#     (rootfs/kernelcache.im4p)。実機由来の IM4M で包む。
#   - apticket.n112ap.im4m の実物 (onboard blob ダンプ由来)
#   - sep-firmware.j171.RELEASE.im4p (iPad 7 IPSW から未抽出)
#
# 使い方: bash scripts/stage_xystem.sh
# 再実行可 (ステージング領域は作り直す。入力ファイルは変更しない)。
set -euo pipefail

# プロジェクトルート (このスクリプトの親ディレクトリ)
PROJ="$(cd "$(dirname "$0")/.." && pwd)"
STAGE="$PROJ/build/staging/xystem"
cd "$PROJ"

# --- 入力ファイルのパス ---
ROOTFS_DMG="$PROJ/build/rootfs/rootfs_dec/094-32804-046.dmg"
CRYPTEX_DMG="$PROJ/build/rootfs/cryptex_dec/094-33089-046.dmg"
APP_DMG="$PROJ/data/cryptex/ipsw_18.7.12/094-32850-046.dmg"
SYS_TC="$PROJ/data/cryptex/ipsw_18.7.12/094-33089-046.dmg.aea.trustcache"
SYS_RH="$PROJ/data/cryptex/ipsw_18.7.12/094-33089-046.dmg.aea.root_hash"
APP_TC="$PROJ/data/cryptex/ipsw_18.7.12/094-32850-046.dmg.trustcache"
APP_RH="$PROJ/data/cryptex/ipsw_18.7.12/094-32850-046.dmg.root_hash"
KPF="$PROJ/build/tools/kpf/checkra1n-kpf-pongo"
OPENRA1N="$PROJ/build/tools/openra1n/openra1n"
IBOOTPATCH2="$PROJ/build/tools/ibootpatch2/iBootpatch2"
PONGO_BIN="$PROJ/build/tools/pongo/Pongo.bin"
JBINIT_RAMDISK="$PROJ/build/tools/jbinit/ramdisk.dmg"
JBINIT_BINPACK="$PROJ/build/tools/jbinit/binpack.dmg"
DT_V4="$PROJ/build/devicetree/DeviceTree.n112-ios18-draft-v4.bin"
# prebuilt kernelcache (圧縮 IM4P)。run.tool L1602 は圧縮 IM4P を IM4M で包むため、
# 展開物 (build/scratch/prebuilt.im4p.decompressed) ではなくこちらをステージする。
# 17 トラックが kc17 の展開物をステージするのと異なるが、18 では元の圧縮 IM4P が
# refs/ に残っているため直接使える。docs/prebuilt-kernelcache-evaluation.md L25/L182/L197。
KC_PREBUILT="$PROJ/refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p"
LLB_DEC="$PROJ/build/llb/LLB.n112.dec.bin"
JETSAM="$PROJ/build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist"
DYLD_EXTRACTED="$PROJ/build/rootfs/extracted/dyld/dyld"
# 署名済み thermalmonitord (18 用。N112AP -> CASE パッチ済み、18 stock の
# 29 entitlements 付き ad hoc 署名済み。docs/15-files-report.md §4 項番 5 参照)
TM_SIGNED="$PROJ/build/15-files/thermalmonitord/thermalmonitord.18-n112-patched-signed"

# 期待ハッシュ (DT v4 は docs/dt-add-port.md 記載値。prebuilt は
# docs/prebuilt-kernelcache-evaluation.md L25 記載値)
DT_V4_SHA="76359708b9bee75807acd6a18895d32816d4e6727b8f8dbdbb66810334e764df"
KC_PREBUILT_SHA="fe1e40896f1d7ed2de730927a4b8b26dddc3838aa2fecca5b68fe9f897745fc7"
# prebuilt 展開物の SHA-256 (docs/prebuilt-kernelcache-evaluation.md L26)。
# 台帳の notes 欄に記録する (展開物自体はステージしない)。
KC_PREBUILT_DEC_SHA="dd4a97d811324d9ac65122cb52e310d58d85ec08474d05590d2275e876b16f07"
# 署名済み thermalmonitord (18 用。docs/15-files-report.md §4 項番 5 / §5 記載値。
# 未署名の patched (cf1b896f…) ではなく署名済み (84b943f2…) を照合する)
TM_SIGNED_SHA="84b943f202b8b20eef054f217977785e7e10b0e1efe98e625a3c026b24a7f234"

echo "== ステージング先: $STAGE"

# --- 1. 空き容量の確認 (Cryptex 器のコピーに約 4GB + 余裕が必要) ---
# df の avail を GB 単位で読む。8GB 未満なら中止する。
FREE_GB="$(df --output=avail -BG "$PROJ" | tail -1 | tr -dc '0-9')"
if [ "$FREE_GB" -lt 8 ]; then
  echo "ERROR: 空き容量が不足しています (${FREE_GB}GB)。8GB 以上が必要です。" >&2
  exit 1
fi
echo "空き容量: ${FREE_GB}GB (OK)"

# --- 2. 入力ファイルの存在確認 (欠けていたらここで止まる) ---
# check_file: ファイルが存在し、最小サイズ以上であることを確認する。
check_file() {
  local path="$1" min_bytes="$2" label="$3"
  if [ ! -f "$path" ]; then
    echo "ERROR: ${label} が見つかりません: $path" >&2
    exit 1
  fi
  local size
  size="$(stat -c %s "$path")"
  if [ "$size" -lt "$min_bytes" ]; then
    echo "ERROR: ${label} が小さすぎます (${size}B): $path" >&2
    exit 1
  fi
  echo "OK: ${label} (${size}B)"
}
check_file "$ROOTFS_DMG"    6000000000 "復号済み rootfs dmg"
check_file "$CRYPTEX_DMG"   3000000000 "復号済み System Cryptex dmg"
check_file "$APP_DMG"       16000000   "App Cryptex dmg"
check_file "$SYS_TC"        2000       "System trustcache"
check_file "$SYS_RH"        200        "System root_hash"
check_file "$APP_TC"        700        "App trustcache"
check_file "$APP_RH"        200        "App root_hash"
check_file "$KPF"           100000     "KPF (iPod9,1 パッチ済み)"
check_file "$OPENRA1N"      100000     "openra1n"
check_file "$IBOOTPATCH2"   20000      "iBootPatch2"
check_file "$PONGO_BIN"     200000     "Pongo.bin (Turdus)"
check_file "$JBINIT_RAMDISK" 2000000   "jbinit ramdisk.dmg"
check_file "$JBINIT_BINPACK" 3000000   "jbinit binpack.dmg"
check_file "$DT_V4"        100000     "DeviceTree v4 (e-apfs 付き)"
check_file "$KC_PREBUILT"  20000000   "prebuilt kernelcache (圧縮 IM4P)"
check_file "$LLB_DEC"       500000     "復号済み LLB"
check_file "$JETSAM"        40000      "N112 用 jetsam plist"
check_file "$DYLD_EXTRACTED" 900000    "抽出済み dyld (参照用)"
check_file "$TM_SIGNED"     700000     "署名済み thermalmonitord (18 用)"

# --- 2b. 既知ハッシュの照合 (DT v4・prebuilt kernelcache) ---
# check_sha: ファイルの SHA-256 が期待値と一致することを確認する。
check_sha() {
  local path="$1" expected="$2" label="$3"
  local actual
  actual="$(sha256sum "$path" | cut -d' ' -f1)"
  if [ "$actual" != "$expected" ]; then
    echo "ERROR: ${label} の SHA-256 が不一致です: 期待 ${expected}、実際 ${actual}" >&2
    exit 1
  fi
  echo "OK: ${label} sha256=${actual} (期待値と一致)"
}
# check_sha_staged: ステージ済みコピーの SHA-256 を照合する。検証とコピーの
# 間の差し替えを防ぐため、コピー直後にステージ済みのパス自体を照合する。
# 不一致ならコピーを削除して中止する (台帳はコピーされた物を記録するため、
# 照合は台帳生成の前に行うこと)。入力ファイルには使わないこと
# (入力の照合は check_sha が行い、失敗時は入力を削除しない)。
check_sha_staged() {
  local path="$1" expected="$2" label="$3"
  local actual
  actual="$(sha256sum "$path" | cut -d' ' -f1)"
  if [ "$actual" != "$expected" ]; then
    echo "ERROR: ${label} の SHA-256 が不一致です: 期待 ${expected}、実際 ${actual}。コピーを削除して中止します" >&2
    rm -f "$path"
    exit 1
  fi
  echo "OK: ${label} sha256=${actual} (期待値と一致)"
}
check_sha "$DT_V4" "$DT_V4_SHA" "DeviceTree v4"
check_sha "$KC_PREBUILT" "$KC_PREBUILT_SHA" "prebuilt kernelcache (圧縮 IM4P)"
check_sha "$TM_SIGNED" "$TM_SIGNED_SHA" "署名済み thermalmonitord (18 用)"

# --- 3. ステージング領域の作り直し (生成物のみ。入力は触らない) ---
rm -rf "$STAGE"
mkdir -p "$STAGE/tools" "$STAGE/preboot" "$STAGE/rootfs" "$STAGE/notes"

# --- 4. Cryptex 器の生成 (os.dmg は実物。apticket のみダミー) ---
# IM4M は実機の onboard blob ダンプからしか得られないため、ここでは
# 明示的なダミーを使い、--allow-dummy で警告を BUILD_INFO.json に記録する。
# 生成された器は apticket 差し替え前であり、そのまま実機に置いてはならない。
DUMMY_IM4M="$STAGE/notes/PLACEHOLDER-apticket.im4m.txt"
printf 'PLACEHOLDER — not a real IM4M.\nReplace with onboard blob dump (img4 -i disk2.bin -m IM4M) before deployment.\n' > "$DUMMY_IM4M"
python3 "$PROJ/scripts/build_cryptex_container.py" \
  --os-dmg "$CRYPTEX_DMG" \
  --app-dmg "$APP_DMG" \
  --im4m "$DUMMY_IM4M" \
  --system-trustcache "$SYS_TC" \
  --system-root-hash "$SYS_RH" \
  --app-trustcache "$APP_TC" \
  --app-root-hash "$APP_RH" \
  --board n112ap --name currend \
  --out "$STAGE/preboot" --allow-dummy
echo "OK: Cryptex 器を生成 (apticket はダミー。BUILD_INFO.json に警告を記録)"

# --- 5. 小さい部品のコピー (大きな dmg は台帳参照のみ) ---
cp "$KPF" "$STAGE/tools/checkra1n-kpf-pongo"
cp "$OPENRA1N" "$STAGE/tools/openra1n"
cp "$IBOOTPATCH2" "$STAGE/tools/iBootpatch2"
# Pongo.bin・jbinit ramdisk/binpack は 2026-12-19 ビルド完了分を同梱する
cp "$PONGO_BIN" "$STAGE/tools/Pongo.bin"
cp "$JBINIT_RAMDISK" "$STAGE/tools/ramdisk.dmg"
cp "$JBINIT_BINPACK" "$STAGE/tools/binpack.dmg"
cp "$DT_V4" "$STAGE/rootfs/DeviceTree.n112-ios18-draft-v4.bin"
# prebuilt kernelcache は圧縮 IM4P のままステージする。run.tool L1602 が
# 圧縮 IM4P を IM4M で包んで kernelcachd にするため (展開物は $kc_src に入らない)。
cp "$KC_PREBUILT" "$STAGE/rootfs/kernelcache.im4p"
cp "$LLB_DEC" "$STAGE/rootfs/LLB.n112.dec.bin"
cp "$JETSAM" "$STAGE/rootfs/com.apple.jetsamproperties.N112.plist"
cp "$DYLD_EXTRACTED" "$STAGE/rootfs/dyld-extracted"
# 署名済み thermalmonitord。B-5 で /mnt8/usr/libexec/thermalmonitord へ置く
# (ドナーの stock を上書きする。未署名の patched は使わない)。
cp "$TM_SIGNED" "$STAGE/rootfs/thermalmonitord.18-n112-patched-signed"
chmod 755 "$STAGE/rootfs/thermalmonitord.18-n112-patched-signed"
# コピー直後にステージ済みのコピーを再照合する (検証とコピーの間の差し替え防止)。
check_sha_staged "$STAGE/rootfs/thermalmonitord.18-n112-patched-signed" "$TM_SIGNED_SHA" "ステージ済み thermalmonitord (18 用)"
# openra1n のペイロード一式も同梱する (DFU からの Pongo 起動に必要)
cp -r "$PROJ/build/tools/openra1n/payloads" "$STAGE/tools/payloads"
echo "OK: 小さい部品をコピー"

# --- 6. rootfs dmg の SHA-256 (6.8GB のため時間がかかる) ---
echo "rootfs dmg のハッシュを計算中..."
ROOTFS_SHA="$(sha256sum "$ROOTFS_DMG" | cut -d' ' -f1)"
echo "OK: rootfs dmg sha256=${ROOTFS_SHA}"

# --- 7. 台帳 MANIFEST.json の生成 ---
# ステージング内の全ファイルを走査して size/sha256 を記録し、参照のみの
# 大きなファイルと未入手の部品 (missing) を併記する。
ROOTFS_SHA="$ROOTFS_SHA" ROOTFS_DMG="$ROOTFS_DMG" STAGE="$STAGE" \
KC_PREBUILT_SHA="$KC_PREBUILT_SHA" KC_PREBUILT_DEC_SHA="$KC_PREBUILT_DEC_SHA" python3 - <<'PYEOF'
import hashlib, json, os

stage = os.environ["STAGE"]
manifest = {"generated_by": "scripts/stage_xystem.sh",
            "target": "iOS 18 (iPadOS 18.7.12 donor, prebuilt kernelcache, DT v4)",
            "staged_files": [], "referenced_files": [], "missing": []}

# ステージング内の全ファイルを記録する (台帳自体は除外)。
for root, _dirs, files in os.walk(stage):
    for name in sorted(files):
        path = os.path.join(root, name)
        if os.path.basename(path) == "MANIFEST.json":
            continue
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        manifest["staged_files"].append({
            "path": os.path.relpath(path, stage),
            "size": os.path.getsize(path),
            "sha256": h.hexdigest()})

# rootfs dmg はコピーせず参照のみ (6.8GB)。
manifest["referenced_files"].append({
    "path": os.environ["ROOTFS_DMG"],
    "size": os.path.getsize(os.environ["ROOTFS_DMG"]),
    "sha256": os.environ["ROOTFS_SHA"],
    "note": "復号済み rootfs dmg。実機工程で /mnt8/root.dmg へ転送する"})

# prebuilt kernelcache のハッシュ (圧縮 IM4P は staged_files 欄にも記録される。
# 展開物はステージしないため、こちらに記録して照合できるようにする)。
# 展開物の同一性は docs/prebuilt-kernelcache-evaluation.md で確立済み
# (圧縮 IM4P を展開し 51,085,312 B、241 kexts、stock + 13 注入を確認)。
manifest["notes"] = {
    "kernelcache_im4p_sha256": os.environ["KC_PREBUILT_SHA"],
    "kernelcache_decompressed_sha256": os.environ["KC_PREBUILT_DEC_SHA"],
    "kernelcache_note": "ステージング内の rootfs/kernelcache.im4p は prebuilt の圧縮 IM4P そのもの (refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p)。run.tool L1602 が圧縮 IM4P を IM4M で包んで kernelcachd にする (default_kc L227-233)。展開物を $kc_src に入れる経路はないため、展開物はステージしない。17 トラックが kc17 の展開物をステージするのとは異なる",
    "dt_note": "DT は v4 (e-apfs 付き、split-Data 前提)。v3 との差分は e-apfs 追加のみ (docs/dt-add-port.md)。unsplit Data では使ってはならない (keybagd が再起動する)。v3 は unsplit テスト用として build/devicetree/ に残る",
}

# 未入手の部品。いずれも実機工程の前に別途用意が必要。
# (Pongo.bin・ramdisk.dmg・binpack.dmg は 2026-12-19 ビルド完了のため
#  ステージングに含め、missing からは外した。)
manifest["missing"] = [
    {"name": "sep_racer (v1.0.4 バイナリ)",
     "status": "missing",
     "note": "sep.lol は VM から到達不可。ユーザーの PC 等の別ネットワーク経由で入手し data/sep/sep_racer に保管、SHA-256 を記録する"},
    {"name": "apticket.n112ap.im4m (実物)",
     "status": "placeholder",
     "note": "ステージング内の apticket はダミー。SSHRD で onboard blob を dump し img4 -i disk2.bin -m IM4M で抽出した実物に差し替える"},
    {"name": "LLB.img4",
     "status": "missing",
     "note": "復号済み LLB に iBoot64Patcher + iBootPatch2 を適用し、実機由来の IM4M で署名する。実機工程 (G-5 の blob ダンプ) が前提"},
    {"name": "devicetred.img4",
     "status": "missing",
     "note": "DeviceTree v4 を IM4P 化し IM4M で包む。LLB.img4 と同じく実機由来の IM4M が前提"},
    {"name": "kernelcachd",
     "status": "missing",
     "note": "ステージング内の rootfs/kernelcache.im4p (prebuilt 圧縮 IM4P) を自機 IM4M で包む。実機由来の IM4M が前提。stock ドナー kernelcache.release.ipad7c は使わない (docs/prebuilt-kernelcache-evaluation.md §7)"},
    {"name": "EVA.img4",
     "status": "missing",
     "note": "iPad 7 IPSW の Firmware/ave/AppleAVE2FW_H9.im4p を IM4M で包む。T8010 共通の見込み。要実物確認"},
    {"name": "sep-firmware.j171.RELEASE.im4p",
     "status": "missing",
     "note": "iPad 7 IPSW の Firmware/ から未抽出。VM 内で抽出可能。N112 は Wi-Fi のみのため j171"},
]

with open(os.path.join(stage, "MANIFEST.json"), "w") as f:
    json.dump(manifest, f, indent=2, ensure_ascii=False)
print(f"OK: MANIFEST.json を生成 "
      f"(staged={len(manifest['staged_files'])}, "
      f"referenced={len(manifest['referenced_files'])}, "
      f"missing={len(manifest['missing'])})")
PYEOF

# --- 8. サマリ ---
echo
echo "== ステージング完了: $STAGE"
echo "   台帳: $STAGE/MANIFEST.json"
echo "   未入手の部品 (missing/placeholder):"
python3 -c "
import json
m = json.load(open('$STAGE/MANIFEST.json'))
for x in m['missing']:
    print(f\"   - [{x['status']}] {x['name']}\")"
echo "   次の手順は docs/xystem-build-runbook.md を参照。"
