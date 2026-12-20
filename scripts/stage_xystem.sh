#!/usr/bin/env bash
# stage_xystem.sh — N112 向け Xystem 構築の VM 側ステージング。
#
# 目的: 実機工程の前に、VM 内で用意できる部品を build/staging/xystem/ に集め、
# 検証し、台帳 (MANIFEST.json) を作る。実機への接続・書き込みは一切行わない。
#
# 集めるもの (VM 内で揃っている部品):
#   - 復号済み rootfs dmg (参照のみ。6.8GB のためコピーせず台帳に記録)
#   - Cryptex 器 (scripts/build_cryptex_container.py で生成。os.dmg は実物、
#     apticket のみダミー。実機の onboard blob ダンプで差し替える)
#   - KPF / openra1n / iBootPatch2 (ビルド済み)
#   - Turdus Pongo.bin、jbinit ramdisk.dmg / binpack.dmg (2026-12-19 ビルド済み)
#   - DeviceTree ドラフト、復号済み LLB、N112 用 jetsam plist、抽出済み dyld (参照用)
#
# 揃っていないもの (台帳の missing 欄に記録。実機工程の前に別途用意が必要):
#   - sep_racer バイナリ
#   - LLB.img4 / devicetred.img4 / kernelcachd / EVA.img4 (IM4M 署名が必要)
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
DT_DRAFT="$PROJ/build/devicetree/DeviceTree.n112-ios18-draft.bin"
LLB_DEC="$PROJ/build/llb/LLB.n112.dec.bin"
JETSAM="$PROJ/build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist"
DYLD_EXTRACTED="$PROJ/build/rootfs/extracted/dyld/dyld"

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
check_file "$DT_DRAFT"      100000     "DeviceTree ドラフト"
check_file "$LLB_DEC"       500000     "復号済み LLB"
check_file "$JETSAM"        40000      "N112 用 jetsam plist"
check_file "$DYLD_EXTRACTED" 900000    "抽出済み dyld (参照用)"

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
cp "$DT_DRAFT" "$STAGE/rootfs/DeviceTree.n112-ios18-draft.bin"
cp "$LLB_DEC" "$STAGE/rootfs/LLB.n112.dec.bin"
cp "$JETSAM" "$STAGE/rootfs/com.apple.jetsamproperties.N112.plist"
cp "$DYLD_EXTRACTED" "$STAGE/rootfs/dyld-extracted"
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
ROOTFS_SHA="$ROOTFS_SHA" ROOTFS_DMG="$ROOTFS_DMG" STAGE="$STAGE" python3 - <<'PYEOF'
import hashlib, json, os

stage = os.environ["STAGE"]
manifest = {"generated_by": "scripts/stage_xystem.sh",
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
     "note": "DeviceTree ドラフトを IM4P 化し IM4M で包む。LLB.img4 と同じく実機由来の IM4M が前提"},
    {"name": "kernelcachd",
     "status": "missing",
     "note": "iPad 7 kernelcache.release.ipad7c を自機 IM4M で包む。実機由来の IM4M が前提"},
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
