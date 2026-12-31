# Xystem 構築手順書 — N112 版（Stage F 実施編）

作成: 2026-12-18。対象: iPod touch 7 (N112AP / iPod9,1 / T8010、128GB) への iPadOS 18.7.12 (22H390) 移植。
状態の定義: analysed / implemented / built / statically verified / needs-device-verification。
設計の根拠は `docs/fakefs-xystem-design.md`。本書はその設計を**実施可能な手順**に落としたもの。
**VM 内の準備と実機コマンド列のみを記す。実機への接続・書き込みは本書の範囲外であり、実施にはユーザーの別途許可が必要。**

## 0. 方針（F-1 解決済み）

- ベース 15 は **rootless のまま**。`palera1n -fp` で iPadOS 18 の fakefs 起動ができる。
- **ワイプは不要であり、禁止。** Activation Lock（前所有者の Apple ID なし）のため、ワイプすれば文鎮化する。
- 詳細は `docs/f1-resolution-report.md`、`docs/fakefs-xystem-design.md` §3。

## 1. 部品の在庫表（2026-12-18 時点）

| 部品 | 状態 | 場所 / 備考 |
|---|---|---|
| 復号済み rootfs dmg（094-32804-046.dmg、6,845,104,128 B） | statically verified | `build/rootfs/rootfs_dec/`。実機へ転送して `apfs_invert` で Xystem に流し込む |
| 復号済み System Cryptex os.dmg（3,963,617,280 B） | statically verified | `build/rootfs/cryptex_dec/094-33089-046.dmg`。Cryptex 器の `os.dmg` として使う |
| App Cryptex dmg（16,777,216 B） | statically verified | `data/cryptex/ipsw_18.7.12/094-32850-046.dmg` |
| sidecar 4点（trustcache / root_hash × System・App） | statically verified | `data/cryptex/ipsw_18.7.12/`。DER IM4P として完全パース可。イメージ内には trustcache / root_hash ファイルは存在しないため IPSW 抽出分が唯一のセット（`docs/stageA-rootfs-report.md` 追記5）。SHA-256 はステージング台帳に記録 |
| Cryptex 器（cryptex1/currend） | implemented（apticket のみダミー） | `scripts/build_cryptex_container.py` で生成。`scripts/stage_xystem.sh` が実物 os.dmg + 実物 sidecar で器を組む。apticket は実機の onboard blob ダンプで差し替える |
| N112 用 jetsam plist（49,166 B） | implemented / statically verified | `build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist`（J171 版を 2/3 スケール。生成スクリプト `scripts/make_n112_jetsam.py`） |
| KPF（iPod9,1 パッチ済み、136,344 B） | built（実機未検証） | `build/tools/kpf/checkra1n-kpf-pongo` |
| openra1n（ipad6 ブランチ fc33c77、126,240 B + payloads 7個） | built（実機未検証） | `build/tools/openra1n/` |
| iBootPatch2（ipad6 ブランチ 043bb71 + avef 修正、22,424 B） | built（LLB コピーで機能検証済み） | `build/tools/ibootpatch2/iBootpatch2` |
| DeviceTree v4（138,252 B、e-apfs 付き、split-Data 前提） | implemented / statically verified | `build/devicetree/DeviceTree.n112-ios18-draft-v4.bin`（SHA-256 `76359708…764df`）。v3 との差分は e-apfs 追加のみ（`docs/dt-add-port.md`）。ステージング先 `build/staging/xystem/rootfs/DeviceTree.n112-ios18-draft-v4.bin`。unsplit Data では使ってはならない。v2 の旧ファイル `DeviceTree.n112-ios18-draft.bin`（137,032 B）はディスクに残る |
| prebuilt kernelcache（圧縮 IM4P、23,563,877 B） | statically verified | `refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p`（SHA-256 `fe1e4089…45fc7`）。iPad 7 18.7.12 ドナー＋13 注入、削除 0、241 kexts。stage-1 SSH ブート用として USABLE（`docs/prebuilt-kernelcache-evaluation.md`）。ステージング先 `build/staging/xystem/rootfs/kernelcache.im4p`。展開物は 51,085,312 B（SHA-256 `dd4a97d8…16f07`、ステージしない）。`run.tool` L1602 は圧縮 IM4P を IM4M で包むため展開物は入力にならない |
| 復号済み LLB（530,624 B、iBoot-7459.140.15） | statically verified | `build/llb/LLB.n112.dec.bin`。パッチ適用・署名は未実施（IM4M が前提） |
| 抽出済み dyld（968KB、cryptex1/current 文字列あり） | statically verified | `build/rootfs/extracted/dyld/dyld`。書き換えは実機側で行う（§4 手順6。VM には ldid が無いため VM 内での再署名は不可） |
| Pongo.bin（Turdus） | **built（実機未検証）** | `build/tools/pongo/Pongo.bin`（237,792 B、SHA-256 `25e89a9d…952fe`）。2026-12-19 に turdus-m3rula/PongoOS `dev/sephaxx` からソースビルド完了（ユーザー承認 2026-12-19 00:56 JST により実行リスク検査の保留を解除。`docs/pongo-evaluation-report.md` §6）。checkra1n 版 PongoOS は sep コマンドを持たず代替にならない |
| jbinit ramdisk.dmg / binpack.dmg | **built（実機未検証）** | `build/tools/jbinit/ramdisk.dmg`（2,097,152 B、SHA-256 `63334320…5bc18`）・`build/tools/jbinit/binpack.dmg`（3,394,876 B、SHA-256 `b9679b9f…2bed`）。2026-12-19 に `tools/jbinit-src` から `gmake -j10 DEV_BUILD=1` でソースビルド完了（`docs/jbinit-build-report.md` §8）。前提条件の欠落は同報告の手順で全て解決済み |
| sep_racer（v1.0.4 バイナリ） | **missing** | sep.lol は VM から到達不可。ユーザーの PC 等の別ネットワーク経由で入手し `data/sep/sep_racer` に保管、SHA-256 を記録する |
| apticket.n112ap.im4m（実物） | **placeholder** | SSHRD で onboard blob を dump し `img4 -i disk2.bin -m IM4M` で抽出する。実機工程 G-5 が前提 |
| LLB.img4 / devicetred.img4 / kernelcachd / EVA.img4 | **missing** | いずれも実機由来の IM4M による署名が前提。LLB は iBoot64Patcher → iBootPatch2 の順でパッチする。kernelcachd の入力はステージング内の prebuilt 圧縮 IM4P（`rootfs/kernelcache.im4p`）で、stock ドナー `kernelcache.release.ipad7c` は使わない（§3.6 参照）。devicetred は DT v4 を repack する |
| sep-firmware.j171.RELEASE.im4p | **missing（VM 内で抽出可）** | iPad 7 IPSW の `Firmware/` から抽出する。N112 は Wi-Fi のみのため j171 |

## 2. 容量予算（128GB 機）

`docs/fakefs-xystem-design.md` §5.1 より：

| 項目 | サイズ（概算） |
|---|---|
| 既存 15 System（封印、残す） | 約 5GB |
| 既存 Data（/var、ユーザデータ） | 可変（触らない。バックアップ対象） |
| Xystem（18 rootfs） | 約 7GB（復号済み root.dmg 6.8GB＋成長分） |
| Preboot 追加分（os.dmg 3.9GB＋app.dmg 等） | 約 4GB |
| 作業用余裕（root.dmg 転送・スナップショット等） | 約 2GB |
| **新規に必要な空き容量の合計** | **約 13〜15GB** |

**ゲート G-6：作業開始前にコンテナ空き容量 20GB 以上を推奨（最低 15GB）。**
（2026-12-20 訂正：旧合計 約16〜18GB には F-1 解決で不要になった rootfull
コピーの約 5GB が含まれていた。除去して再計算した。G-6 の 20GB／15GB は
再計算後の合計に対する余裕として維持する。）
足りない場合は写真・アプリ等の退避で空ける。APFS ボリュームはコンテナの空きを
共有するため、ボリューム単位のサイズ指定は不要。

## 3. フェーズ A — VM 側ステージング（実施可）

スクリプト: `scripts/stage_xystem.sh`（再実行可。入力ファイルは変更しない）。

```sh
bash scripts/stage_xystem.sh
```

行うこと：
1. 空き容量 8GB 以上の確認（Cryptex 器のコピー分＋余裕）。
2. 入力ファイルの存在・最小サイズ確認（欠けていたらここで止まる）。
3. `build/staging/xystem/` を作り直す。
4. Cryptex 器を生成する（`scripts/build_cryptex_container.py`、os.dmg は実物、
   apticket のみ明示的なダミー。`--allow-dummy` の警告は `BUILD_INFO.json` に記録）。
5. 小さい部品（KPF / openra1n / iBootPatch2 / Pongo.bin / jbinit ramdisk.dmg・binpack.dmg /
   DT ドラフト / 復号済み LLB / N112 jetsam plist / 抽出済み dyld / openra1n payloads）をコピーする。
6. rootfs dmg（6.8GB）はコピーせず SHA-256 を計算して台帳に記録する。
7. `build/staging/xystem/MANIFEST.json` を生成する
   （staged ファイルの size/sha256、参照ファイル、missing 一覧）。

生成物（2026-12-18 実行済み）：
- `build/staging/xystem/preboot/cryptex1/currend/` — Cryptex 器（apticket はダミー）
- `build/staging/xystem/tools/` — KPF / openra1n / iBootPatch2 / payloads
- `build/staging/xystem/rootfs/` — DT ドラフト / 復号済み LLB / N112 jetsam plist / 抽出済み dyld
- `build/staging/xystem/MANIFEST.json` — 台帳（missing 一覧を含む）
- `build/staging/xystem/notes/PLACEHOLDER-apticket.im4m.txt` — ダミーである旨の明示

**注意：ステージング内の Cryptex 器は apticket がダミーのため、そのまま実機に置いてはならない。**
実機工程で onboard blob ダンプ由来の実物 IM4M に差し替えてから使うこと。

2026-12-31 に DT v4＋prebuilt kernelcache で再ステージした（§3.6 参照）。
以後、18 トラックのステージングは §3.6 の状態が現行である。

## 3.5 フェーズ A-17 — 17 用 VM 側ステージング（実施済み、2026-12-30）

18 用 §3 と同じ構成で、17 トラック (iPadOS 17.7 / 21H16 ドナー) の部品を
`build/staging/xystem17/` に集めた。18 のスクリプト・ステージングは変更していない。

スクリプト: `scripts/stage_xystem_17.sh`（再実行可。入力ファイルは変更しない）。

```sh
bash scripts/stage_xystem_17.sh
```

18 との違い：
- DT は v3-17 (`build/devicetree/DeviceTree.n112-ios17-draft-v3.bin`、137,648 B、
  SHA-256 `7a591703f656462f5828cfbf69b30583195a9b91d4f5bc223cea3746198767b5`)。
  dt_add17 + e-apfs 適用済み。`docs/17-port-prep.md` §4 参照。
- kernelcache は kc17 の decompressed ファイル
  (`build/scratch/kc17.im4p.decompressed`、47,792,128 B、
  SHA-256 `affbcdd79d59507c4b1baffed2c0946d7e649db81920b935e4860d668a7bd84b`) を
  `rootfs/kc17.im4p.decompressed` としてコピー。kernelcachd (IM4M 包み) は
  実機フェーズで作る (MANIFEST の missing 欄に記録)。
- Cryptex 器の入力は 17 IPSW (21H16) 由来。17.7 では Cryptex dmg は `.aea` ではなく
  平文の zip メンバ (BuildManifest.plist の Cryptex1,SystemOS = `044-18090-018.dmg`
  (3,303,014,400 B)、Cryptex1,AppOS = `044-18038-018.dmg` (10,485,760 B)) のため、
  `ipsw fw aea` による復号は不要。抽出先は `build/17/cryptex/` (18 と分離)。
  sidecar 4 点も同 IPSW の `Firmware/` から展開
  (System trustcache 1,871 B / root_hash 229 B、App trustcache 767 B / root_hash 229 B。
  FourCC は System `trcs` / `cssy`、App `trca` / `casy` で 18 と同一)。
- sep-firmware.j171.RELEASE.im4p は 17 では抽出済みのためステージに含めた
  (18 では missing だった)。1,360,382 B、
  SHA-256 `7ee0fbc8542a74731e3c41c9594e31030656777c7f4846ef9105a10cbc73f5b5`。
- dyld は 17 rootfs から抽出したもの (`build/17/rootfs17-extracted/dyld/dyld`、
  937,056 B、Mach-O arm64、`"cryptex1/current"` 文字列あり)。18 の dyld は使わない。
- 17 rootfs dmg (`build/17/root17.dmg`、5,999,951,872 B、
  SHA-256 `68a60552dfcf889aed23c6d89177f9f2f8a2530004d25d25c85ecf5b33fbfc47`) は
  コピーせず台帳参照のみ。
- apticket は 18 と同じくダミー (`--allow-dummy`、警告は `BUILD_INFO.json` に記録)。
  実機の onboard blob ダンプで差し替える。ダミーのまま実機に置いてはならない。

生成物（2026-12-30 実行済み、検証ログ `logs/stage_xystem17-verify.log`）：
- `build/staging/xystem17/preboot/cryptex1/currend/` — Cryptex 器（apticket はダミー）
- `build/staging/xystem17/tools/` — KPF / openra1n / iBootPatch2 / payloads
- `build/staging/xystem17/rootfs/` — DT v3-17 / kc17 decompressed / sep-firmware /
  復号済み LLB / N112 jetsam plist / 17 dyld
- `build/staging/xystem17/MANIFEST.json` — 台帳（staged 30 件、referenced 1 件、
  missing 6 件：sep_racer、apticket 実物、LLB.img4、devicetred.img4、kernelcachd、EVA.img4）
- `build/staging/xystem17/notes/PLACEHOLDER-apticket.im4m.txt` — ダミーである旨の明示

検証結果：staged 30/30 件を size+SHA-256 で再照合し一致。DT・kc17・sep-firmware・
rootfs のハッシュは `docs/17-port-prep.md` 記載値と一致
（kc17 の SHA-256 は同書に未記載のため MANIFEST の notes 欄に記録）。
Cryptex 器のレイアウトは `docs/cryptex-design.md` §4.1 通り
(Preboot 直下 `cryptex1/currend/`、部品 7 点 + `BUILD_INFO.json`)。
os.dmg / app.dmg ともにオフセット +32 に `NXSB` (APFS コンテナ) を確認。

## 3.6 フェーズ A-18v4 — 18 用 VM 側ステージングの v4 再実行（実施済み、2026-12-31）

§3 のステージングを DT v4＋prebuilt kernelcache で再実行した。17 トラック
（§3.5、`build/staging/xystem17/`）は変更していない。

スクリプト: `scripts/stage_xystem.sh`（2026-12-31 更新。再実行可。入力ファイルは変更しない）。

```sh
bash scripts/stage_xystem.sh
```

§3（2026-12-18 実行分）との違い：
- DT は v4 (`build/devicetree/DeviceTree.n112-ios18-draft-v4.bin`、138,252 B、
  SHA-256 `76359708b9bee75807acd6a18895d32816d4e6727b8f8dbdbb66810334e764df`)。
  e-apfs 付き、split-Data 前提。v3 との差分は e-apfs 追加のみ
  (`docs/dt-add-port.md`)。unsplit Data では使ってはならない。
  旧ファイル `DeviceTree.n112-ios18-draft.bin`（v2 内容、137,032 B）は
  `build/devicetree/` に残るが、ステージングには含まれない。
- kernelcache は prebuilt の圧縮 IM4P
  (`refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p`、23,563,877 B、
  SHA-256 `fe1e40896f1d7ed2de730927a4b8b26dddc3838aa2fecca5b68fe9f897745fc7`) を
  `rootfs/kernelcache.im4p` としてコピー。`run.tool` L1602 は圧縮 IM4P を
  IM4M で包んで kernelcachd にするため (`default_kc` L227–233)、展開物
  (`build/scratch/prebuilt.im4p.decompressed`、51,085,312 B、
  SHA-256 `dd4a97d811324d9ac65122cb52e310d58d85ec08474d05590d2275e876b16f07`) は
  `$kc_src` に入らず、ステージしない。ハッシュは MANIFEST の notes 欄に記録。
  17 トラックが kc17 の展開物をステージするのとは異なる
  （18 では元の圧縮 IM4P が `refs/` に残っているため直接使える）。
  `img4tool` での確認：IM4P type `krnl`、payload `0x01678e4b`
  （23,563,851 B＝ファイルサイズ−26 B ヘッダ）、KBAG なし（未署名）。
  なお同ビルドの `img4tool -e` による圧縮ペイロードの抽出は失敗する
  （exit 2、main.cpp:314）が、ツールの制限でありファイルの問題ではない。
  展開物の同一性は `docs/prebuilt-kernelcache-evaluation.md` で確立済み。
- kernelcachd の missing 欄は「ステージング内の `rootfs/kernelcache.im4p` を
  自機 IM4M で包む」に更新。stock ドナー `kernelcache.release.ipad7c` は使わない。
- devicetred の missing 欄は「DT v4 を IM4P 化し IM4M で包む」に更新。
- apticket は §3 と同じくダミー (`--allow-dummy`、警告は `BUILD_INFO.json` に記録)。
  実機の onboard blob ダンプで差し替える。ダミーのまま実機に置いてはならない。
- sep-firmware.j171.RELEASE.im4p は 18 では未抽出のため引き続き missing。

生成物（2026-12-31 実行済み、検証ログ `logs/stage_xystem18-verify.log`、
実行ログ `logs/stage_xystem18-run.log`）：
- `build/staging/xystem/preboot/cryptex1/currend/` — Cryptex 器（apticket はダミー）
- `build/staging/xystem/tools/` — KPF / openra1n / iBootPatch2 / payloads
- `build/staging/xystem/rootfs/` — DT v4 / prebuilt kernelcache (圧縮 IM4P) /
  復号済み LLB / N112 jetsam plist / 抽出済み dyld
- `build/staging/xystem/MANIFEST.json` — 台帳（staged 29 件、referenced 1 件、
  missing 7 件：sep_racer、apticket 実物、LLB.img4、devicetred.img4、kernelcachd、EVA.img4、
  sep-firmware.j171.RELEASE.im4p）
- `build/staging/xystem/notes/PLACEHOLDER-apticket.im4m.txt` — ダミーである旨の明示

検証結果：staged 29/29 件を size+SHA-256 で再照合し一致。DT v4・prebuilt kernelcache
（圧縮 IM4P）・rootfs（6,845,104,128 B、SHA-256
`8b8ec97e80acdfb3693c44e871a40c86f10e183817ea1bb1feb99ec72d04e163`、再計算で照合）の
ハッシュは文書記載値と一致。Cryptex 器のレイアウトは `docs/cryptex-design.md` §4.1 通り
(Preboot 直下 `cryptex1/currend/`、部品 7 点 + `BUILD_INFO.json`)。
os.dmg / app.dmg ともにオフセット +32 に `NXSB` (APFS コンテナ) を確認。
sidecar 4 点の FourCC は System `trcs` / `cssy`、App `trca` / `casy` で 18 と同一。
17 トラックのステージング（`build/staging/xystem17/`、MANIFEST の SHA-256 および
ファイル一覧）は再ステージ前後で不変であることを確認済み。

## 4. フェーズ B — 実機工程（SSHRD 上。コマンド列のみ。実行は別途許可が必要）

前提ゲート：G-2（15.8.8 署名の実施直前再確認）、G-4（バックアップ完了）、
G-5（onboard blob ダンプ）、G-6（空き 20GB 以上推奨）。
**slice 番号はすべて実機で `ls /dev/disk1s*` して検出する。決め打ち禁止。**
以下で `<Preboot slice>` / `<System slice>` と書く箇所は、検出値で置き換えること。
- Preboot slice の特定：候補 slice を仮マウントし、`active` ファイル（boot-manifest-hash
  が書かれている）を含むものを Preboot とする。iPad 6 では disk1s5 だったが、N112 では
  検出値を使う。
- System slice（15 System）の特定：APFS ロールが System のもの。`/System/Library` を
  含むことで確認する。iPad 6 では disk1s1 だったが、N112 では検出値を使う。
- 新規 slice（Xystem）の番号は N112 の既存ボリューム数次第で決まり、**disk1s10 以上
  （2桁）になる可能性がある**。iPad 6 Wi-Fi の disk1s8／セルラーの disk1s9 はあくまで
  iPad 6 の値であり、N112 の期待値ではない。検出値を2桁のまま使うこと。
以下は `docs/fakefs-xystem-design.md` §5.2〜§5.6 の N112 読み替え。

### B-1. SSHRD 起動と onboard blob ダンプ（G-5）

```sh
# DFU 投入後、ホスト (Linux) から SSHRD ramdisk を起動する
./sshrd.sh 15.8          # 引数の正確な形式は SSHRD_Script の README で実施時に確認
./sshrd.sh boot
# SSH で ramdisk に接続後、まず tmpfs をマウントする（これが無いと /mnt5 が存在しない）
mount_tmpfs /mnt5
dd if=/dev/disk2 of=/mnt5/disk2.bin
# ホストへ持ち帰り、IM4M を抽出して保管する
img4 -i disk2.bin -m IM4M
```

### B-2. Preboot の確認

```sh
mount_apfs /dev/disk1s<Preboot slice> /mnt6
cat /mnt6/active           # boot-manifest-hash を確認する
ls /dev/disk1s*            # 既存 slice 一覧を記録する
```

### B-3. Xystem ボリューム作成と rootfs 投入

```sh
/sbin/newfs_apfs -A -D -o role=r -v Xystem /dev/disk0s1
ls /dev/disk1s*            # 新規 slice 番号を検出する（iPad 6 では disk1s8 だったが、N112 では disk1s10 以上の可能性あり。検出値をそのまま使う）
mount_apfs /dev/disk1s<新規番号> /mnt8
# ホストから復号済み root.dmg (build/rootfs/rootfs_dec/094-32804-046.dmg) を
# /mnt8/root.dmg へ転送する
umount /mnt8
umount /mnt6
/System/Library/Filesystems/apfs.fs/apfs_invert -d /dev/disk0s1 -s <新規 slice 番号> -n root.dmg
mount_apfs /dev/disk1s<Preboot slice> /mnt6
mount_apfs /dev/disk1s<新規番号> /mnt8
```

`apfs_invert` の 15 世代 SSHRD ramdisk での実在は実施時に確認する。
`newfs_apfs` のフラグの意味も実施時に実機の help で確認する
（`-A`＝既存コンテナへ追加、`-D`、`-o role=r`＝System ロール、`-v Xystem`＝名前）。

### B-4. Preboot 側の配置（Cryptex 器）

```sh
# ステージングの器 (build/staging/xystem/preboot/cryptex1/currend/) を
# /mnt6/cryptex1/currend/ へ転送する。ただし apticket は B-1 で得た実物に
# 差し替えてから転送すること（ダミーのまま置かない）。
# 転送後、ファイル名と SHA-256 を MANIFEST.json / BUILD_INFO.json と照合する。
```

### B-5. Xystem 内の仕上げ（/mnt8 マウント後）

```sh
# 1. 15 rootfs を read-only でマウントする
mount_apfs -o ro /dev/disk1s<System slice> /mnt1   # §4 冒頭の方法で特定した 15 System の slice。iPad 6 では disk1s1 だったが決め打ちしない

# 2. N112 ファイルコピー（15 rootfs → Xystem、no-clobber）
find /mnt1 -iregex '.*n112.*' -type f   # 対象をまず一覧で確認する
# 相対パスを維持して /mnt8 へ no-clobber コピーする

# 3. EventTimingProfiles の symlink
#    18 rootfs 内の J171 プロファイルを N112.*.plist として symlink する。
#    対象プロファイル（Default / Touch / Pencil）のうち何が必要かは
#    抽出結果で確定する。iPod に Pencil は無い点に注意。

# 4. ダウングレード部品（Wallpaper / Audio Plug-Ins / BlueTool）
#    15 版を置く。BlueTool は危険：18 版を .bak に退避してから 15 版を置き、
#    BT が壊れたら戻す。

# 5. dyld パッチ（VM には ldid が無いため実機側で行う）
#    注意：ramdisk の sed は BSD 系のため -i には空の引数 '' が必須。
#    GNU 式の `sed -i -e ...` は「-i の引数に -e を取る」形で失敗する。
sed -i '' -e 's|cryptex1/current|cryptex1/currend|' /mnt8/usr/lib/dyld
ldid -Icom.apple.dyld -S /mnt8/usr/lib/dyld

# 6. N112 用 jetsam plist を配置する
#    ステージングの com.apple.jetsamproperties.N112.plist を
#    /mnt8/System/Library/LaunchDaemons/ へ置く。
```

### B-6. Preboot 内のブート部品配置

`/mnt6/<boot-manifest-hash>/` 以下の各サブディレクトリに配置する（hash フォルダ
直下ではない。各ファイルの宛先サブディレクトリは iPad 6 README の指定どおり）。
`<IM4M>` は B-1 で得た実機由来の IM4M。

| ファイル | 作成コマンド（ホスト側） | 宛先 |
|---|---|---|
| kernelcachd | `img4 -i kernelcache.im4p -M <IM4M> -o kernelcachd` | `/mnt6/<boot-manifest-hash>/System/Library/Caches/com.apple.kernelcaches/kernelcachd` |
| devicetred.img4 | `img4 -i devicetred -M <IM4M> -A -T dtre -o devicetred.img4` | `/mnt6/<boot-manifest-hash>/usr/standalone/firmware/devicetred.img4` |
| EVA.img4 | `img4 -i AppleAVE2FW_H9.im4p -M <IM4M> -o EVA.img4` | `/mnt6/<boot-manifest-hash>/usr/standalone/firmware/FUD/EVA.img4` |

- `kernelcache.im4p` はステージング内の prebuilt 圧縮 IM4P
  (`build/staging/xystem/rootfs/kernelcache.im4p`)。stock ドナー
  `kernelcache.release.ipad7c` は使わない（§3.6 参照）。
- `devicetred` は N112-18 DT v4（ステージング内）を repack したもの。
  `AppleAVE2FW_H9.im4p` は iPad 7 IPSW の `Firmware/ave/` から（T8010 共通の見込み。要実物確認）。
- `-A -T dtre` は IMG4 の type を device tree（dtre）とすること。LLB 用の
  `-A -T ibss`（§5 の LLB.img4 参照）と混同しないこと。

LLB.img4 は別途用意する（§5 参照）。`kernelcache`（15 のもの）は
B-7 まで触らない。

### B-7. /var 調整と fakefs 契約の成立（ベース 15 を起動して行う）

```sh
palera1n -l                              # ベース 15 を rootless で起動（F-1 解決により -l で確定）
# palera1n 内蔵 SSH で接続
mount_apfs /dev/disk1s<新規番号> /cores/fs/fake
rm -rf /private/var/staged_system_apps
mv /cores/fs/fake/private/var/staged_system_apps /private/var
nvram p1-fakefs-rootdev=disk1s<新規番号>
snaputil -c orig-fs /cores/fs/fake
```

`orig-fs` スナップショット名は契約上 load-bearing（`docs/fakefs-xystem-design.md` §1）。
`nvram`・`snaputil -c orig-fs` の N112 / 15.8.8 での実挙動は実機確認が必要。

### B-8. ベース 15 の無効化（可逆）

```sh
cd /private/preboot/<boot-manifest-hash>/System/Library/Caches/com.apple.kernelcaches
mv kernelcache kernelcache.bak
```

以後、通常起動はできなくなり、テザード起動のみになる。
復旧は SSHRD から `kernelcache.bak` を戻すことで可能。

## 5. フェーズ C — 起動シーケンス（毎回・テザード）

`docs/fakefs-xystem-design.md` §6 の N112 版。部品の準備状況は §1 の在庫表を参照。
**sep_racer が揃うまでは実行できない。**（Pongo.bin・ramdisk.dmg・binpack.dmg は
2026-12-19 にビルド完了し、ステージングに含まれる。）

```sh
palera1n -D
openra1n <Turdus Pongo.bin>              # asdfugil/openra1n ipad6 ブランチ（ビルド済み）
sleep 2
irecovery -f LLB.img4                    # N112 用パッチ済み LLB（B-6 とは別に用意）
sleep 1
palera1n -fp -k <Turdus Pongo.bin>
sleep 1
printf 'fuse lock\n/send %s\nmodload\n/send %s\nsep payload\nsep sep_flag 0x12\nsep pwn\n/send %s\nmodload\npalera1n_flags 0x1\n/send %s\nramdisk\n/send %s\noverlay\nxargs %s\nbootx\n' \
  "<sep_racer>" \
  "<sep-firmware.j171.RELEASE.im4p>" \
  "<checkra1n-kpf-pongo（iPod9,1 パッチ適用済みビルド）>" \
  "<ramdisk.dmg>" \
  "<binpack.dmg>" \
  'serial=3' | pongoterm
```

- `sep sep_flag 0x12`：iPad 6 と同じ値を使う（`docs/sep-flag-investigation.md`）。
- `palera1n_flags 0x1`：rootful ビットのみ。
- 初回起動：iPad 6 では Wi-Fi モデルは 17 のセットアップ未完了なら 18 を scratch から
  セットアップ可能。N112 は Wi-Fi のみのため同条件の見込み。ただし 15 のセットアップ
  状態と Activation Lock の影響は実施時の確認項目。

### LLB.img4 の用意（フェーズ C の前段）

```sh
# 復号済み LLB (build/llb/LLB.n112.dec.bin) にパッチを適用する
# iBoot64Patcher → iBootPatch2 (修正パッチ適用済みビルド) の順。
# 適用後、B-1 で得た実機由来の IM4M で署名して LLB.img4 とする。
# -A -T ibss は IMG4 の type を iBSS（ibss）とすること（dtre とは別）。
#   コマンド形は iPad 6 README の指定どおり。
img4 -i LLB3.bin -A -T ibss -M IM4M -o LLB.img4
# LLB.img4 は Preboot には置かず、フェーズ C でホストから irecovery -f で送る。
```

## 6. ロールバック計画

| 状態 | 復旧方法 |
|---|---|
| Xystem 構築前 | 何も壊れていない。SSHRD で dump した blob 等の成果物はホストに残る |
| Xystem 構築後、17/18 起動前 | SSHRD から Xystem ボリュームを削除し、Preboot の cryptex1/currend を除去、kernelcache.bak を戻すことで 15 に復帰 |
| 17/18 起動に失敗した場合 | SSHRD に戻り、Preboot・Xystem の状態を確認。kernelcache.bak を戻せば 15 が起動する（テザード不要に戻る） |

**絶対に実行しないこと：** 18 構築後に「すべてのコンテンツと設定を消去」を実行しない
（iPad 6 の既知の制限が N112 でも同様に発生する見込み。ブートループになる）。
**ワイプ・復元・消去は今後も禁止**（Activation Lock のため）。

## 7. 未検証項目チェックリスト（本書の範囲）

- [x] F-1：ベース rootfull 化の要否 — 解決済み（2026-12-18、rootfull 不要）
- [x] VM 側ステージングの実施（`scripts/stage_xystem.sh`、2026-12-18）
- [x] VM 側ステージングの v4 再実行（DT v4＋prebuilt kernelcache、`scripts/stage_xystem.sh` 更新、2026-12-31。検証ログ `logs/stage_xystem18-verify.log`、29/29 件照合一致）
- [x] Pongo.bin（Turdus）のビルド — 完了（2026-12-19、`build/tools/pongo/Pongo.bin`）
- [x] jbinit ramdisk.dmg / binpack.dmg のビルド — 完了（2026-12-19、`build/tools/jbinit/`）
- [ ] sep_racer バイナリの入手（別ネットワーク経由）
- [ ] sep-firmware.j171.RELEASE.im4p の抽出（VM 内で可）
- [ ] SSHRD `./sshrd.sh 15.8` の引数形式
- [ ] newfs_apfs フラグの 15 世代 ramdisk での挙動
- [ ] apfs_invert の 15 世代 SSHRD ramdisk での実在と挙動
- [ ] N112 のコンテナ内 slice 構成（System／Preboot slice の検出値の確認。iPad 6 では disk1s1／disk1s5）
- [ ] snaputil の 15 世代での挙動（`orig-fs` 命名の受理）
- [ ] `palera1n -fp` のフラグ意味（`palera1n --help` で確認）
- [ ] EventTimingProfiles の N112 向け symlink セット
- [ ] BlueTool 15 版の 18 での動作（実機検証）
- [ ] EVA.img4（AppleAVE2FW_H9.im4p）の T8010 での適合性
- [ ] 初回起動時のセットアップ可否（15 のセットアップ状態＋Activation Lock の影響）
- [ ] IPSW 生 IM4P sidecar の受理可否（個人化済み IMG4 の代わりに通るか）
- [ ] N112 用 jetsam plist の受理とチューニング（初回起動後のキル頻度で調整）

## 出典

- `docs/fakefs-xystem-design.md`（設計書。容量予算・ゲート G-1〜G-8・リスク一覧）
- `docs/f1-resolution-report.md`（F-1 解決の証拠チェーン）
- `docs/cryptex-design.md`（Cryptex 器の設計。sidecar の調達元と形式）
- `docs/stageA-rootfs-report.md` 追記3・追記5（APFS 抽出結果、trustcache / root_hash の台帳）
- `docs/toolchain-build-report.md`（KPF / openra1n / iBootPatch2 のビルド報告）
- `docs/jbinit-build-report.md`（jbinit ビルドのブロッカー）
- `docs/pongo-evaluation-report.md`（Pongo.bin の評価とブロッカー）
- `docs/jetsam-n112-report.md`（N112 用 jetsam plist）
- asdfugil/ipad6-ipados18 README（ローカル clone を精読）：全工程の一次ソース

## Codex overall review (2026-12-31, ChatGPT Business trial, gpt-6.1-terra)

- 実施: 2026-12-31、モデル `gpt-6.1-terra`（Codex CLI 0.180.0、`/usr/bin/codex`、
  sandbox danger-full-access、Web 検証あり）。費用 $0（トライアル枠）。全文：
  `~/workspace/ipod18-review-codex-17-overall.md`。プロンプト：
  `logs/ds17-review-prompt-overall.md`。ランナー：
  `scripts/cx17-review-run-overall.py`。
- 結論：**NEEDS FIXES**。4 問への回答：(1) 17-first は妥当（ドナー kernel・SEP・
  SE 2 リソースを 21H16 に統一でき、18 直行よりバージョン間の不確定要素を
  減らせる）。(2) stage-1 SSH ブートの準備は不足（kc17・DT・Cryptex の静的
  準備は進んでいるが、実機用成果物 6 件が未完成。SSH 到達経路と成功判定が
  未確立）。(3) 最弱リンクは iOS 15 ベースからの Data・Preboot 移行と復旧設計。
  (4) 現状のまま書き込みを伴う実機フェーズには進むべきではない（バックアップ・
  現状確認などの非破壊調査に限定）。
- 検証済みの指摘（Muse が実ファイルと突き合わせて確認）:
  1. [critical] **ロールバック計画が B-7 の変更範囲を網羅していない。**
     B-7 は `/private/var/staged_system_apps` の削除・移動、`nvram
     p1-fakefs-rootdev` の設定、`orig-fs` スナップショットの作成を行うが、
     §6 のロールバック表は Xystem ボリューム削除・Preboot の
     cryptex1/currend 除去・kernelcache.bak 復帰のみで、B-7 の復旧と Data
     分割後の行が無い。iPhone 7 README の RD17 分割は one-time であることも
     確認（`refs/iphone-7-7p-ios-18/README.md` L44）。
  2. [critical] **stage-1 の SSH 到達性が未確立。** 本書の SSH は SSHRD
     ramdisk（フェーズ B）またはベース 15（B-7 の palera1n 内蔵 SSH）への
     接続であり、移植先 17 への SSH サービス・接続経路・認証・失敗時のログ
     取得方法が文書化されていない。Wi-Fi についても chip manager の存在
     までしか確認できていない（`docs/17-port-prep.md` §2.1「WiFi 経由 SSH
     の可否はデバイスのみで確認可能」）。
  3. [major] **--allow-dummy の適用範囲。**
     `scripts/build_cryptex_container.py` L94–110 は trustcache／root-hash／
     im4m の形式警告をすべて `--allow-dummy` で警告に降格する（apticket
     限定ではない）。MANIFEST の missing 6 件（sep_racer、apticket 実物、
     LLB.img4、devicetred.img4、kernelcachd、EVA.img4）は実ファイルで確認。
     kc17 は decompressed ファイルのままステージされており、kernelcachd
     （IM4M 包み）は missing。
  4. [major] **手順と進捗の同期ずれ。** §6 ロールバック表と L374–376 は
     17 トラックでも「18 起動」「18 を scratch からセットアップ可能」のまま
     （本ノートに伴い表の「18 起動」を「17/18 起動」に修正済み）。
     `docs/17-port-prep.md` §4.1／§5 の「未実施」「次タスク」は完了済みの
     記述のままだった（同書の note に伴い修正済み）。
- Fixes to apply: (1) ロールバック表に B-7 の復旧手順
  （staged_system_apps の復旧、nvram 変数の除去、orig-fs スナップショット
  の扱い）と Data 分割後の行を追加する。(2) 17 側の SSH 到達計画
  （サービス、接続経路、認証、失敗時のログ取得、Wi-Fi 不成立時の起動段階
  識別）を本書または NEXT_STEPS に明文化する。(3) `--allow-dummy` を
  apticket に限定するか、実機投入前に全成果物の形式・由来・ハッシュを
  独立検証するゲートを設ける。
