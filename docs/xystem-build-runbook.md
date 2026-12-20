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
| DeviceTree ドラフト（137,032 B） | implemented / statically verified | `build/devicetree/DeviceTree.n112-ios18-draft.bin` |
| 復号済み LLB（530,624 B、iBoot-7459.140.15） | statically verified | `build/llb/LLB.n112.dec.bin`。パッチ適用・署名は未実施（IM4M が前提） |
| 抽出済み dyld（968KB、cryptex1/current 文字列あり） | statically verified | `build/rootfs/extracted/dyld/dyld`。書き換えは実機側で行う（§4 手順6。VM には ldid が無いため VM 内での再署名は不可） |
| Pongo.bin（Turdus） | **missing（ブロック中）** | turdus-m3rula/PongoOS `dev/sephaxx` の clone+ビルドが必要。実行リスク検査で保留中のためユーザー承認待ち（`docs/pongo-evaluation-report.md`）。checkra1n 版 PongoOS は sep コマンドを持たず代替にならない |
| jbinit ramdisk.dmg / binpack.dmg | **missing（ブロック中）** | `tools/jbinit-src` から `gmake -j10 DEV_BUILD=1` でビルド。実行リスク検査で保留中のためユーザー承認待ち。加えて前提条件の欠落多数（サブモジュール4件が空、palera1nLoader.ipa・binpack.tar 不在、Apple SDK 不在、ld64・cctools-vtool/strip/ar・ldid・fakeroot・mkfs.hfsplus 不在）（`docs/jbinit-build-report.md`） |
| sep_racer（v1.0.4 バイナリ） | **missing** | sep.lol は VM から到達不可。ユーザーの PC 等の別ネットワーク経由で入手し `data/sep/sep_racer` に保管、SHA-256 を記録する |
| apticket.n112ap.im4m（実物） | **placeholder** | SSHRD で onboard blob を dump し `img4 -i disk2.bin -m IM4M` で抽出する。実機工程 G-5 が前提 |
| LLB.img4 / devicetred.img4 / kernelcachd / EVA.img4 | **missing** | いずれも実機由来の IM4M による署名が前提。LLB は iBoot64Patcher → iBootPatch2 の順でパッチする |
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
| **新規に必要な空き容量の合計** | **約 16〜18GB** |

**ゲート G-6：作業開始前にコンテナ空き容量 20GB 以上を推奨（最低 15GB）。**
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
5. 小さい部品（KPF / openra1n / iBootPatch2 / DT ドラフト / 復号済み LLB /
   N112 jetsam plist / 抽出済み dyld / openra1n payloads）をコピーする。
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

## 4. フェーズ B — 実機工程（SSHRD 上。コマンド列のみ。実行は別途許可が必要）

前提ゲート：G-2（15.8.8 署名の実施直前再確認）、G-4（バックアップ完了）、
G-5（onboard blob ダンプ）、G-6（空き 20GB 以上推奨）。
**slice 番号はすべて実機で `ls /dev/disk1s*` して検出する。決め打ち禁止。**
以下は `docs/fakefs-xystem-design.md` §5.2〜§5.6 の N112 読み替え。

### B-1. SSHRD 起動と onboard blob ダンプ（G-5）

```sh
# DFU 投入後、ホスト (Linux) から SSHRD ramdisk を起動する
./sshrd.sh 15.8          # 引数の正確な形式は SSHRD_Script の README で実施時に確認
./sshrd.sh boot
# SSH で ramdisk に接続後
dd if=/dev/disk2 of=/mnt5/disk2.bin
# ホストへ持ち帰り、IM4M を抽出して保管する
img4 -i disk2.bin -m IM4M
```

### B-2. Preboot の確認

```sh
mount_apfs /dev/disk1s5 /mnt6
cat /mnt6/active           # boot-manifest-hash を確認する
ls /dev/disk1s*            # 既存 slice 一覧を記録する
```

### B-3. Xystem ボリューム作成と rootfs 投入

```sh
/sbin/newfs_apfs -A -D -o role=r -v Xystem /dev/disk0s1
ls /dev/disk1s*            # 新規 slice 番号を検出する（例：disk1s8）
mount_apfs /dev/disk1s<新規番号> /mnt8
# ホストから復号済み root.dmg (build/rootfs/rootfs_dec/094-32804-046.dmg) を
# /mnt8/root.dmg へ転送する
umount /mnt8
umount /mnt6
/System/Library/Filesystems/apfs.fs/apfs_invert -d /dev/disk0s1 -s <新規 slice 番号> -n root.dmg
mount_apfs /dev/disk1s5 /mnt6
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
mount_apfs -o ro /dev/disk1s1 /mnt1   # disk1s1 は 15 System の slice。実機で確認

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
sed -i -e 's|cryptex1/current|cryptex1/currend|' /mnt8/usr/lib/dyld
ldid -Icom.apple.dyld -S /mnt8/usr/lib/dyld

# 6. N112 用 jetsam plist を配置する
#    ステージングの com.apple.jetsamproperties.N112.plist を
#    /mnt8/System/Library/LaunchDaemons/ へ置く。
```

### B-6. Preboot 内のブート部品配置

`/mnt6/<boot-manifest-hash>/` 直下（hash フォルダ内）に配置する：

| ファイル | 調達元 |
|---|---|
| kernelcachd | iPad 7 kernelcache.release.ipad7c を自機 IM4M で包む |
| devicetred.img4 | N112-18 DT ドラフト（ステージング内）を IM4M で包む |
| EVA.img4 | iPad 7 IPSW の `Firmware/ave/AppleAVE2FW_H9.im4p` を IM4M で包む（T8010 共通の見込み。要実物確認） |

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
**Pongo.bin・ramdisk.dmg・binpack.dmg・sep_racer が揃うまでは実行できない。**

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
```

## 6. ロールバック計画

| 状態 | 復旧方法 |
|---|---|
| Xystem 構築前 | 何も壊れていない。SSHRD で dump した blob 等の成果物はホストに残る |
| Xystem 構築後、18 起動前 | SSHRD から Xystem ボリュームを削除し、Preboot の cryptex1/currend を除去、kernelcache.bak を戻すことで 15 に復帰 |
| 18 起動に失敗した場合 | SSHRD に戻り、Preboot・Xystem の状態を確認。kernelcache.bak を戻せば 15 が起動する（テザード不要に戻る） |

**絶対に実行しないこと：** 18 構築後に「すべてのコンテンツと設定を消去」を実行しない
（iPad 6 の既知の制限が N112 でも同様に発生する見込み。ブートループになる）。
**ワイプ・復元・消去は今後も禁止**（Activation Lock のため）。

## 7. 未検証項目チェックリスト（本書の範囲）

- [x] F-1：ベース rootfull 化の要否 — 解決済み（2026-12-18、rootfull 不要）
- [x] VM 側ステージングの実施（`scripts/stage_xystem.sh`、2026-12-18）
- [ ] Pongo.bin（Turdus）の入手 — ユーザー承認待ち（実行リスク検査）
- [ ] jbinit ramdisk.dmg / binpack.dmg のビルド — ユーザー承認待ち（実行リスク検査＋前提条件の欠落）
- [ ] sep_racer バイナリの入手（別ネットワーク経由）
- [ ] sep-firmware.j171.RELEASE.im4p の抽出（VM 内で可）
- [ ] SSHRD `./sshrd.sh 15.8` の引数形式
- [ ] newfs_apfs フラグの 15 世代 ramdisk での挙動
- [ ] apfs_invert の 15 世代 SSHRD ramdisk での実在と挙動
- [ ] N112 のコンテナ内 slice 構成（disk1s1＝System、disk1s5＝Preboot の確認）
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
