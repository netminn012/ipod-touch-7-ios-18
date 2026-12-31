#!/usr/bin/env bash
# stage_xystem_17.sh — N112 向け Xystem 構築の 17 用 VM 側ステージング。
#
# 目的: 18 用 scripts/stage_xystem.sh と同じ構成で、17 トラック (iPadOS 17.7 /
# 21H16 ドナー、kc17、DT v3-17) の部品を build/staging/xystem17/ に集め、
# 検証し、台帳 (MANIFEST.json) を作る。実機への接続・書き込みは一切行わない。
# 18 のスクリプト・18 のステージング (build/staging/xystem/) は変更しない。
#
# 18 との違い:
#   - DT は v3-17 (build/devicetree/DeviceTree.n112-ios17-draft-v3.bin)。
#     dt_add17 + e-apfs 適用済み。docs/17-port-prep.md §4 参照。
#   - kernelcache は kc17 の decompressed ファイル
#     (build/scratch/kc17.im4p.decompressed、47,792,128 B)。
#     kernelcachd (IM4M 包み) は実機フェーズで作る (台帳の missing 欄に記録)。
#   - Cryptex 器の入力は 17 IPSW (21H16) 由来。17.7 では Cryptex dmg は
#     .aea ではなく平文の zip メンバ (BuildManifest.plist の Cryptex1,SystemOS
#     = 044-18090-018.dmg、Cryptex1,AppOS = 044-18038-018.dmg) のため、
#     `ipsw fw aea` による復号は不要で、IPSW からの zip 展開のみで得られる。
#     抽出先は build/17/cryptex/ (18 と分離)。
#   - sep-firmware.j171.RELEASE.im4p は 17 では抽出済みのためステージに含める
#     (18 では missing だった)。台帳では present。
#   - dyld は 17 rootfs から抽出したものを使う
#     (build/17/rootfs17-extracted/dyld/dyld、Mach-O arm64、
#     "cryptex1/current" 文字列あり)。18 の dyld は使わない。
#
# 集めるもの (VM 内で揃っている部品):
#   - 復号済み 17 rootfs dmg (参照のみ。約 6.0GB のためコピーせず台帳に記録)
#   - Cryptex 器 (scripts/build_cryptex_container.py で生成。os.dmg は実物、
#     apticket のみダミー。実機の onboard blob ダンプで差し替える)
#   - KPF / openra1n / iBootPatch2 (ビルド済み。バージョン非依存で流用)
#   - Turdus Pongo.bin、jbinit ramdisk.dmg / binpack.dmg (2026-12-19 ビルド済み)
#   - DeviceTree v3-17、kc17 decompressed、sep-firmware、復号済み LLB、
#     N112 用 jetsam plist、17 rootfs から抽出した dyld (参照用)
#   - 署名済み thermalmonitord (17 用。`build/17/thermalmonitord.17-n112-patched-signed`。
#     未署名の patched バイナリは stock 署名が 1 ワードのパッチで無効化されて
#     いるため、ステージングするのは署名済みのもののみ)
#
# 揃っていないもの (台帳の missing 欄に記録。実機工程の前に別途用意が必要):
#   - sep_racer バイナリ
#   - LLB.img4 / devicetred.img4 / kernelcachd / EVA.img4 (IM4M 署名が必要)
#   - apticket.n112ap.im4m の実物 (onboard blob ダンプ由来)
#
# 使い方: bash scripts/stage_xystem_17.sh
# 再実行可 (ステージング領域は作り直す。入力ファイルは変更しない)。
set -euo pipefail

# プロジェクトルート (このスクリプトの親ディレクトリ)
PROJ="$(cd "$(dirname "$0")/.." && pwd)"
STAGE="$PROJ/build/staging/xystem17"
cd "$PROJ"

# --- 入力ファイルのパス (17 用。18 のパスとは分離) ---
ROOTFS_DMG="$PROJ/build/17/root17.dmg"
CRYPTEX_DMG="$PROJ/build/17/cryptex/044-18090-018.dmg"
APP_DMG="$PROJ/build/17/cryptex/044-18038-018.dmg"
SYS_TC="$PROJ/build/17/cryptex/044-18090-018.dmg.trustcache"
SYS_RH="$PROJ/build/17/cryptex/044-18090-018.dmg.root_hash"
APP_TC="$PROJ/build/17/cryptex/044-18038-018.dmg.trustcache"
APP_RH="$PROJ/build/17/cryptex/044-18038-018.dmg.root_hash"
DT_V3_17="$PROJ/build/devicetree/DeviceTree.n112-ios17-draft-v3.bin"
KC17="$PROJ/build/scratch/kc17.im4p.decompressed"
SEP_FW="$PROJ/build/17/Firmware/all_flash/sep-firmware.j171.RELEASE.im4p"
KPF="$PROJ/build/tools/kpf/checkra1n-kpf-pongo"
OPENRA1N="$PROJ/build/tools/openra1n/openra1n"
IBOOTPATCH2="$PROJ/build/tools/ibootpatch2/iBootpatch2"
PONGO_BIN="$PROJ/build/tools/pongo/Pongo.bin"
JBINIT_RAMDISK="$PROJ/build/tools/jbinit/ramdisk.dmg"
JBINIT_BINPACK="$PROJ/build/tools/jbinit/binpack.dmg"
LLB_DEC="$PROJ/build/llb/LLB.n112.dec.bin"
JETSAM="$PROJ/build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist"
DYLD_17="$PROJ/build/17/rootfs17-extracted/dyld/dyld"
# 署名済み thermalmonitord (17 用。N112AP -> J171 case パッチ済み、17 stock の
# 28 entitlements 付き ad hoc 署名済み。docs/15-files-report.md §3.8 参照)
TM_SIGNED="$PROJ/build/17/thermalmonitord.17-n112-patched-signed"
# SSH (上流の Wi-Fi SSH。docs/xystem-build-runbook.md §3.7):
#   - 鍵は初回実行時に生成し artifacts/ に保管する (上流 run.tool L401-404
#     と同じ。秘密鍵はホスト側のみで、デバイスへは送らないしコミットしない。
#     .gitignore で artifacts/portssh_key* を除外してある)。
#   - sshd.sh は上流 artifacts の物をそのまま使う (初回ブート時に
#     /portdiag/ssh/hostkey を dropbearkey で生成する。VM 側でホスト鍵を
#     事前生成しない — dropbear 形式であり、デバイス初回ブート時の生成が
#     上流の設計である)。
SSHD_SRC="$PROJ/refs/iphone-7-7p-ios-18/artifacts/sshd.sh"
KEY_PRIV="$PROJ/artifacts/portssh_key"

# 期待ハッシュ (docs/17-port-prep.md 記載値。DT・rootfs・sep-firmware は照合する。
# kc17 の SHA-256 は 17-port-prep.md に未記載のため、ここではサイズのみ照合し、
# ハッシュは実行時に台帳へ記録する)
DT_V3_17_SHA="7a591703f656462f5828cfbf69b30583195a9b91d4f5bc223cea3746198767b5"
ROOTFS_SHA_EXPECTED="68a60552dfcf889aed23c6d89177f9f2f8a2530004d25d25c85ecf5b33fbfc47"
SEP_FW_SHA="7ee0fbc8542a74731e3c41c9594e31030656777c7f4846ef9105a10cbc73f5b5"
# 署名済み thermalmonitord (17 用。docs/15-files-report.md §3.8 / §5 記載値。
# 未署名の patched (8c49b1ce…) ではなく署名済み (0bad83ef…) を照合する)
TM_SIGNED_SHA="0bad83ef616f59cc0c6a500ee0ddc36307762cb99110be42644be4daea337007"

echo "== 17 用ステージング先: $STAGE"

# --- 1. 空き容量の確認 (Cryptex 器のコピーに約 3.3GB + 余裕が必要) ---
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
check_file "$ROOTFS_DMG"    5000000000 "復号済み 17 rootfs dmg"
check_file "$CRYPTEX_DMG"   3000000000 "17 System Cryptex dmg (044-18090-018.dmg)"
check_file "$APP_DMG"       10000000   "17 App Cryptex dmg (044-18038-018.dmg)"
check_file "$SYS_TC"        1000       "17 System trustcache"
check_file "$SYS_RH"        200        "17 System root_hash"
check_file "$APP_TC"        700        "17 App trustcache"
check_file "$APP_RH"        200        "17 App root_hash"
check_file "$DT_V3_17"      100000     "DeviceTree v3-17"
check_file "$KC17"          40000000   "kc17 decompressed"
check_file "$SEP_FW"        1000000    "sep-firmware.j171.RELEASE.im4p"
check_file "$KPF"           100000     "KPF (iPod9,1 パッチ済み)"
check_file "$OPENRA1N"      100000     "openra1n"
check_file "$IBOOTPATCH2"   20000      "iBootPatch2"
check_file "$PONGO_BIN"     200000     "Pongo.bin (Turdus)"
check_file "$JBINIT_RAMDISK" 2000000   "jbinit ramdisk.dmg"
check_file "$JBINIT_BINPACK" 3000000   "jbinit binpack.dmg"
check_file "$LLB_DEC"       500000     "復号済み LLB"
check_file "$JETSAM"        40000      "N112 用 jetsam plist"
check_file "$DYLD_17"       900000     "17 rootfs から抽出した dyld (参照用)"
check_file "$TM_SIGNED"     600000     "署名済み thermalmonitord (17 用)"

# --- 2b. 既知ハッシュの照合 (DT・rootfs・sep-firmware) ---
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
check_sha "$DT_V3_17" "$DT_V3_17_SHA" "DeviceTree v3-17"
check_sha "$SEP_FW" "$SEP_FW_SHA" "sep-firmware.j171.RELEASE.im4p"
check_sha "$TM_SIGNED" "$TM_SIGNED_SHA" "署名済み thermalmonitord (17 用)"
# rootfs は 6GB のためハッシュ計算に時間がかかる。後段 (§6) で一度だけ計算し、
# そこで期待値と照合する (ここでは重複計算を避ける)。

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
cp "$DT_V3_17" "$STAGE/rootfs/DeviceTree.n112-ios17-draft-v3.bin"
cp "$KC17" "$STAGE/rootfs/kc17.im4p.decompressed"
cp "$SEP_FW" "$STAGE/rootfs/sep-firmware.j171.RELEASE.im4p"
cp "$LLB_DEC" "$STAGE/rootfs/LLB.n112.dec.bin"
cp "$JETSAM" "$STAGE/rootfs/com.apple.jetsamproperties.N112.plist"
cp "$DYLD_17" "$STAGE/rootfs/dyld-extracted"
# 署名済み thermalmonitord。B-5 で /mnt8/usr/libexec/thermalmonitord へ置く
# (ドナーの stock を上書きする。未署名の patched は使わない)。
cp "$TM_SIGNED" "$STAGE/rootfs/thermalmonitord.17-n112-patched-signed"
chmod 755 "$STAGE/rootfs/thermalmonitord.17-n112-patched-signed"
# コピー直後にステージ済みのコピーを再照合する (検証とコピーの間の差し替え防止)。
check_sha_staged "$STAGE/rootfs/thermalmonitord.17-n112-patched-signed" "$TM_SIGNED_SHA" "ステージ済み thermalmonitord (17 用)"
# openra1n のペイロード一式も同梱する (DFU からの Pongo 起動に必要)
cp -r "$PROJ/build/tools/openra1n/payloads" "$STAGE/tools/payloads"
echo "OK: 小さい部品をコピー"

# --- 5b. SSH 部品 (上流の Wi-Fi SSH。runbook §3.7。実機未検証) ---
# 鍵が無ければ生成する (ed25519、パスフレーズ無し、コメント iphone-port。
# 上流の初回実行時生成と同じ)。既存の鍵があれば再生成しない (鍵の取り違え防止)。
mkdir -p "$PROJ/artifacts"
if [ ! -s "$KEY_PRIV" ]; then
  ssh-keygen -q -t ed25519 -N '' -C iphone-port -f "$KEY_PRIV"
  echo "OK: SSH 鍵を生成 ($KEY_PRIV)"
else
  echo "OK: 既存の SSH 鍵を再利用 ($KEY_PRIV)"
fi
[ -s "$KEY_PRIV.pub" ] || { echo "ERROR: 公開鍵がありません: $KEY_PRIV.pub" >&2; exit 1; }
[ -s "$SSHD_SRC" ] || { echo "ERROR: sshd.sh がありません: $SSHD_SRC" >&2; exit 1; }
mkdir -p "$STAGE/private/etc/rc.d" "$STAGE/portdiag/ssh" "$STAGE/bin"
cp "$SSHD_SRC" "$STAGE/private/etc/rc.d/zz_sshd.sh"
chmod 755 "$STAGE/private/etc/rc.d/zz_sshd.sh"
cp "$KEY_PRIV.pub" "$STAGE/portdiag/ssh/authorized_keys"
chmod 644 "$STAGE/portdiag/ssh/authorized_keys"
# /bin/sh -> /cores/binpack/bin/sh (root のログインシェル。iOS 17 には無い)。
# 17 rootfs の /bin には df・ps しか無いことを 2026-12-31 に walk で確認済み
# (tools/apfs-extract -walk build/17/root17.dmg | grep '^/bin/' は 2 件のみ)。
# 上流 run.tool L1353 と同じ条件 ([[ -e rootmnt/bin/sh ]] || ln -s ...) で作る。
ln -s /cores/binpack/bin/sh "$STAGE/bin/sh"
echo "OK: SSH 部品をステージ (zz_sshd.sh 755、authorized_keys 644、bin/sh シンボリックリンク)"
# 公開鍵のフィンガープリント (台帳に記録する。秘密鍵は台帳・文書・ログに出さない)。
KEY_FPR="$(ssh-keygen -lf "$KEY_PRIV.pub" | awk '{print $2}')"

# --- 6. rootfs dmg の SHA-256 (6.0GB のため時間がかかる) と期待値照合 ---
echo "17 rootfs dmg のハッシュを計算中..."
ROOTFS_SHA="$(sha256sum "$ROOTFS_DMG" | cut -d' ' -f1)"
if [ "$ROOTFS_SHA" != "$ROOTFS_SHA_EXPECTED" ]; then
  echo "ERROR: 17 rootfs dmg の SHA-256 が不一致です: 期待 ${ROOTFS_SHA_EXPECTED}、実際 ${ROOTFS_SHA}" >&2
  exit 1
fi
echo "OK: 17 rootfs dmg sha256=${ROOTFS_SHA} (期待値と一致)"

# --- 7. 台帳 MANIFEST.json の生成 ---
# ステージング内の全ファイルを走査して size/sha256 を記録し、参照のみの
# 大きなファイルと未入手の部品 (missing) を併記する。
# kc17 の SHA-256 は docs/17-port-prep.md に未記載のため、ここで計算した値を
# 台帳に記録する (17-port-prep.md §3 はサイズ 47,792,128 B のみ記載)。
KC17_SHA="$(sha256sum "$KC17" | cut -d' ' -f1)"
ROOTFS_SHA="$ROOTFS_SHA" ROOTFS_DMG="$ROOTFS_DMG" KC17_SHA="$KC17_SHA" KEY_FPR="$KEY_FPR" STAGE="$STAGE" python3 - <<'PYEOF'
import hashlib, json, os

stage = os.environ["STAGE"]
manifest = {"generated_by": "scripts/stage_xystem_17.sh",
            "target": "iOS 17 (iPadOS 17.7 / 21H16 donor, kc17, DT v3-17)",
            "staged_files": [], "referenced_files": [], "missing": []}

# ステージング内の全ファイルを記録する (台帳自体は除外)。
# シンボリックリンク (bin/sh -> /cores/binpack/bin/sh) は実体が VM に無い
# ためハッシュ化せず、リンク先を記録する。
for root, _dirs, files in os.walk(stage):
    for name in sorted(files):
        path = os.path.join(root, name)
        if os.path.basename(path) == "MANIFEST.json":
            continue
        rel = os.path.relpath(path, stage)
        if os.path.islink(path):
            manifest["staged_files"].append({
                "path": rel,
                "symlink_to": os.readlink(path)})
            continue
        h = hashlib.sha256()
        with open(path, "rb") as f:
            for chunk in iter(lambda: f.read(1 << 20), b""):
                h.update(chunk)
        manifest["staged_files"].append({
            "path": rel,
            "size": os.path.getsize(path),
            "sha256": h.hexdigest()})

# 17 rootfs dmg はコピーせず参照のみ (6.0GB)。
manifest["referenced_files"].append({
    "path": os.environ["ROOTFS_DMG"],
    "size": os.path.getsize(os.environ["ROOTFS_DMG"]),
    "sha256": os.environ["ROOTFS_SHA"],
    "note": "復号済み 17 rootfs dmg (iPadOS 17.7 / 21H16、044-17597-018.dmg 由来)。実機工程で /mnt8/root.dmg へ転送する"})

# kc17 の SHA-256 (docs/17-port-prep.md にはサイズのみ記載のため台帳に記録)。
# ステージング内のコピー (rootfs/kc17.im4p.decompressed) と同一ファイルである
# ことは staged_files 欄のハッシュで確認できる。
manifest["notes"] = {
    "kc17_sha256": os.environ["KC17_SHA"],
    "kc17_note": "kc17 は decompressed ファイルをそのままステージ。kernelcachd (IM4M 包み) は実機フェーズで作る (missing 欄参照)",
    "cryptex_source": "17 IPSW (21H16) の Cryptex dmg は .aea ではなく平文 zip メンバのため ipsw fw aea 復号は不要。BuildManifest.plist の Cryptex1,SystemOS = 044-18090-018.dmg、Cryptex1,AppOS = 044-18038-018.dmg を build/17/cryptex/ に展開",
    "dyld_source": "17 rootfs から抽出した dyld (build/17/rootfs17-extracted/dyld/dyld)。18 の dyld は使わない",
    "ssh": "上流の Wi-Fi SSH (binpack dropbear、ポート 2222、鍵認証)。private/etc/rc.d/zz_sshd.sh (755)、portdiag/ssh/authorized_keys (644)、bin/sh -> /cores/binpack/bin/sh をステージ済み。公開鍵フィンガープリント (SHA256): " + os.environ.get("KEY_FPR", "unknown") + "。秘密鍵は artifacts/portssh_key (ホスト側のみ、コミット対象外)。dropbear ホスト鍵はデバイス初回ブート時に zz_sshd.sh が /portdiag/ssh/hostkey として生成する (VM 側で事前生成しない)。接続: ssh -i artifacts/portssh_key -p 2222 -o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null root@<phone ip>。すべて実機未検証",
}

# 未入手の部品。いずれも実機工程の前に別途用意が必要。
# (Pongo.bin・ramdisk.dmg・binpack.dmg は 2026-12-19 ビルド完了のため
#  ステージングに含め、missing からは外した。)
# sep-firmware.j171.RELEASE.im4p は 17 では抽出済みのため missing ではなく
# ステージングに含めた (18 トラックでは missing だった)。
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
     "note": "DeviceTree v3-17 を IM4P 化し IM4M で包む。LLB.img4 と同じく実機由来の IM4M が前提"},
    {"name": "kernelcachd",
     "status": "missing",
     "note": "kc17 decompressed (ステージング内の rootfs/kc17.im4p.decompressed) を自機 IM4M で包む。実機由来の IM4M が前提"},
    {"name": "EVA.img4",
     "status": "missing",
     "note": "iPad 7 17.7 IPSW の Firmware/ave/AppleAVE2FW_H9.im4p を IM4M で包む。T8010 共通の見込み。要実物確認"},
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
echo "== 17 用ステージング完了: $STAGE"
echo "   台帳: $STAGE/MANIFEST.json"
echo "   未入手の部品 (missing/placeholder):"
python3 -c "
import json
m = json.load(open('$STAGE/MANIFEST.json'))
for x in m['missing']:
    print(f\"   - [{x['status']}] {x['name']}\")"
echo "   次の手順は docs/xystem-build-runbook.md を参照。"
