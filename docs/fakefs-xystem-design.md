# N112 版 fakefs / Xystem ボリューム設計書

作成: 2026-12-18。対象: iPod touch 7 (N112AP / iPod9,1 / T8010、128GB) への iPadOS 18.7.12 (22H390) 移植。
状態の定義: analysed / implemented / built / statically verified / needs-device-verification。
本書は VM 内の設計のみ。実機への書き込みは含まない（実施は別途許可が必要）。

## 0. 方針決定（2026-12-18、2026-12-18 に F-1 解決で訂正）

- ユーザーは実機での実施を決定。方針は **18 システムを rootful（palera1n fakefs）で起動する。ベース 15 は rootless のまま**（F-1 解決、詳細は `docs/f1-resolution-report.md`）。
- 訂正：旧版の「方針は rootfull（palera1n fakefs）」と、その根拠「rootless では SSV が封印されたままで、新しい System を書き込めない」は、稼働中のベース OS 経由で書く場合の話であり、iPad 6 方式（SSHRD ramdisk で Xystem を作る）には当てはまらない。ベースの rootfull 化は不要であり、ワイプも不要である。
- ただし本書の設計段階では実機に触らない。まず VM 側で手順を固め、ゲート条件を明記する。

## 1. fakefs の仕組み（静的確認済みの範囲）

palera1n jbinit の `setup_fakefs`（`src/payload/loader/setup_fakefs.c`）と KPF の
`kpf_ramdisk_bootprep`（`checkra1n/kpf/ramdisk.c`）の公開ソース／二次資料から確認した契約：

1. **fakefs ボリューム**：APFS コンテナ内に新規ボリュームを作成する。palera1n 自身の
   `setup_fakefs` は Recovery ロール（`APFS_VOL_ROLE_RECOVERY`）で作り、`/cores/fs/fake`
   にマウントして元の rootfs の内容をコピーする。
2. **スナップショット**：コピー後のクリーン状態に `orig-fs` という名前のスナップショットを作る。
3. **NVRAM ポインタ**：`p1-fakefs-rootdev=<BSD 名>`（例：`disk1s8`）を設定する。
4. **KPF の root リダイレクト**：起動時、KPF が DeviceTree の `chosen` ノード内の
   `nvram-proxy-data` から `p1-fakefs-rootdev=` を読み、`/chosen/root-matching` を
   その BSD 名を指すよう書き換える。カーネルはそのボリュームを `/` としてマウントする。

iPad 6 方式の要点は、この契約を **palera1n の setup_fakefs に作らせるのではなく、
手作業で満たす**ことである。Xystem ボリュームは palera1n が作る fakefs ボリュームの
代用品であり、以下を満たせば同じ契約になる：

- APFS コンテナ内の新規ボリュームであること（ロールは iPad 6 にならい `r`＝System）
- `orig-fs` スナップショットを持つこと
- `nvram p1-fakefs-rootdev=<BSD 名>` が指すこと

## 2. iPad 6 工程 → N112 読み替え表

| iPad 6 の工程（README 実物） | N112 版 | 状態 |
|---|---|---|
| 前提：17.7.x インストール済み | 前提：**15.8.8（19H422）インストール済み**。2026-12-18 時点で **15.8.8 は署名中**（api.ipsw.me で確認。15.8.7 以前は全て unsigned）。署名停止時は復元経路が消滅するため、実施直前に再確認が必須 | analysed（署名は 2026-12-18 に実測） |
| SSHRD `./sshrd.sh 17.7` → `./sshrd.sh boot` | SSHRD `./sshrd.sh 15.8`（引数の正確な形式は SSHRD_Script の README で実施時に確認）→ `./sshrd.sh boot`。Darwin 21 のため Linux ホスト可（PRE_DEVICE_READINESS §1 と整合） | needs-device-verification |
| onboard blob dump：`dd if=/dev/disk2 of=/mnt5/disk2.bin` → ホストで `img4 -i disk2.bin -m IM4M` | 同じ。**ワイプ前に必ず実施**（IM4M の調達元。ワイプ後は再ダンプも可能だが、念のため事前に取得して保管する）。dd の前に `mount_tmpfs /mnt5` が必要（runbook B-1。README「Mount tmpfs」節） | analysed |
| LLB：17.7 IPSW の LLB を Firmware Keys で復号 → iBoot64Patcher → iBootPatch2 → IM4M で再署名 → LLB.img4 | 15.8.8 IPSW の LLB を使用。復号は完了済み（`build/llb/LLB.n112.dec.bin`、iBoot-7459.140.15＝iOS15 クラス）。パッチは iBootPatch2 修正版でビルド後に適用 | statically verified（復号まで） |
| Preboot マウント：`mount_apfs /dev/disk1s5 /mnt6`、`cat /mnt6/active` で boot-manifest-hash を確認 | 同じ。15 の Preboot も hash フォルダ＋`active` の骨格は同一系統（cryptex-design.md §3）。**slice 番号は実機で `ls /dev/disk1s*` で確認し、決め打ちしない** | needs-device-verification |
| cryptex1/currend 作成：17 の current から apticket/root_hash/trustcache を複製 | 15 には cryptex1 が存在しないため**器から新規作成**。設計は cryptex-design.md §4（`scripts/build_cryptex_container.py`＋ドライラン済み）。apticket は自機 IM4M を `apticket.n112ap.im4m` として流用。os.dmg は AEA 復号済み（`build/rootfs/cryptex_dec/`）。sidecar 4点と app.dmg は実物抽出済み（`data/cryptex/ipsw_18.7.12/`） | implemented（ドライラン検証済み） |
| Xystem 作成：`/sbin/newfs_apfs -A -D -o role=r -v Xystem /dev/disk0s1` | 同じコマンド。フラグの意味は実施時に実機の newfs_apfs の help で確認（`-A`＝既存コンテナへ追加、`-D`、`-o role=r`＝System ロール、`-v Xystem`＝名前）。**新規 slice 番号は `ls /dev/disk1s*` で検出する（iPad 6 Wi-Fi では disk1s8 だったが、N112 の既存ボリューム数次第で変わる。disk1s10 以上（2桁）になる可能性あり。決め打ち禁止）** | needs-device-verification |
| rootfs 投入：root.dmg を /mnt8 にアップロード → アンマウント → `apfs_invert -d /dev/disk0s1 -s <slice番号> -n root.dmg` | 同じ。root.dmg は復号済み（`build/rootfs/rootfs_dec/094-32804-046.dmg`、6,845,104,128 バイト）。apfs_invert は SSHRD ramdisk 内の `/System/Library/Filesystems/apfs.fs/apfs_invert` を使用（15 世代 ramdisk での実在は実施時に確認） | needs-device-verification |
| 自機ファイルコピー：`find /mnt1 -iregex '.*j7[1-2]b.*'` を 18 側へコピー | パターンを `.*n112.*` に読み替え、15 rootfs（`/mnt1` に read-only マウント）から Xystem（`/mnt8`）へ。no-clobber（`-n`）で上書きしない。15 世代ファイルで 18 の穴が埋まるかは個別確認（BLOCKERS §4 と整合） | analysed |
| EventTimingProfiles の symlink：J171→J71b、J172→J72b | 18 rootfs 内の J171 プロファイルへ `N112.*.plist` として symlink を張る設計。対象プロファイル（Default / Touch / Pencil）のうち何が必要かは APFS 抽出結果（分野1）で確定する。iPod に Pencil は無い点に注意 | needs-device-verification（抽出待ち） |
| ダウングレード部品：Wallpaper / Audio Plug-Ins / BlueTool を 17 版に差し戻し | 15 版に差し戻し。Wallpaper は安全（見た目のみ）。Audio Plug-Ins は要検証。**BlueTool は危険**：15 版が 18 の Bluetooth スタックで動く保証なし。方針は「18 版を .bak に退避してから 15 版を置き、BT が壊れたら戻す」。実施時の確認項目とする | analysed |
| dyld パッチ：`sed 's|cryptex1/current|cryptex1/currend|'` ＋ `ldid -Icom.apple.dyld -S` | 同じ。文字列の実在確認は APFS 抽出待ち（分野1） | needs-device-verification（抽出待ち） |
| jetsam：—（iPad 6 では不要） | **N112 用 jetsam plist の新規作成が必須**（J171/J172 の2点のみ在存と実証済み）。J171 版を土台に 2GB 前提へ調整。APFS 抽出後に作成 | analysed（抽出待ち） |
| Preboot 配置：kernelcachd / devicetred.img4 / EVA.img4 を hash フォルダへ | 同じ。宛先サブディレクトリは runbook B-6 参照：kernelcachd は `<hash>/System/Library/Caches/com.apple.kernelcaches/`、devicetred.img4 は `<hash>/usr/standalone/firmware/`、EVA.img4 は `<hash>/usr/standalone/firmware/FUD/`（hash フォルダ直下ではない）。作成コマンド：kernelcachd は `img4 -i kernelcache.im4p -M <IM4M> -o kernelcachd`（入力はステージング内の prebuilt 圧縮 IM4P。stock ドナー `kernelcache.release.ipad7c` は使わない。runbook §3.6 参照）、devicetred.img4 は `img4 -i devicetred -M <IM4M> -A -T dtre -o devicetred.img4`（DT v4 を repack）、EVA.img4 は `img4 -i AppleAVE2FW_H9.im4p -M <IM4M> -o EVA.img4`。LLB.img4 は `img4 -i LLB3.bin -A -T ibss -M IM4M -o LLB.img4`（Preboot には置かず irecovery で送る） | statically verified（DT まで） |
| SEP ファーム：`sep-firmware.j171.RELEASE.im4p`（Wi-Fi） | 同じ。N112 は Wi-Fi のみのため j171。Cellular（j172）は不要 | analysed |
| 17 を rootless で起動：`palera1n -l` → /var 調整 | **15 を rootless で起動：`palera1n -l`**。対象機は 2026-12-16 に rootless 脱獄済みのため、この状態は既に到達済み。/var 調整は §5 参照。F-1 解決により `-l` で確定（§3 参照） | analysed |
| /var 調整：Xystem を `/cores/fs/fake` にマウント → `staged_system_apps` を /private/var へ移動 → `nvram p1-fakefs-rootdev=disk1s8` → `snaputil -c orig-fs /cores/fs/fake` | 同じ（slice 番号は検出値を使う）。`/var` は Data ボリューム共有のため、18 System 側の staged_system_apps を共有 /var へ移す。`orig-fs` スナップショット名は契約上 load-bearing（§1） | needs-device-verification |
| 17 を殺す：Preboot 内の kernelcache を `kernelcache.bak` に改名 | 15 の kernelcache を同パスで改名（`/private/preboot/<hash>/System/Library/Caches/com.apple.kernelcaches/kernelcache`）。**可逆**（SSHRD から戻せる）。以後はテザード起動のみになる | analysed |
| 18 起動（毎回・テザード）：`palera1n -D` → openra1n＋Turdus Pongo → `irecovery -f LLB.img4` → `palera1n -fp -k <Turdus Pongo>` → pongoterm 経由で sep_racer / sep_flag 0x12 / sep pwn / KPF / ramdisk / overlay / bootx | 同じ。`palera1n -fp` の `-f`＝fakefs、`-p`＝Pongo シェル保持（実施時に `palera1n --help` で確認）。sep_flag 0x12 は別途調査中（分野5）。KPF は iPod9,1 パッチ適用済みビルドを使用 | analysed（Pongo.bin・ramdisk/binpack はビルド済み。sep_racer が未入手） |

## 3. 分岐点 F-1（解決済み、2026-12-18）：ベース 15 を rootfull 化する必要はあるか

**結論：rootfull 不要。ベース 15 は rootless のまま `palera1n -fp` で 18 の fakefs 起動ができる。**

根拠（詳細は `docs/f1-resolution-report.md`）：`palera1n -f` は「その起動を rootful モードで行う」起動時フラグであり、ベースの jailbreak モードの変換ではない。fakefs の作成は別フラグ `-c` の専用操作であり、`-fp` には含まれない（jbinit は `setup_fakefs` を `palerain_option_setup_rootful` 時のみ呼ぶ）。KPF の root リダイレクトの入力は起動時フラグ＋SSV＋NVRAM 変数 `p1-fakefs-rootdev=` のみ。iPad 6 手順はベース 17 を rootless のまま（`palera1n -l`）で /var 調整と NVRAM 設定を行い、18 起動時に `palera1n -fp` を使う（README 全文に "rootful" は 0 回）。`-fp` 起動の時点でベースはそもそも起動していない。

**したがってワイプは不要であり、Activation Lock リスクはこの経路では発生しない。ワイプ禁止の条件は維持する。**

旧版の記述（以下は解決前の仮説として残す）：

iPad 6 の実績では、**ベース 17 は rootless のまま**（`palera1n -l` で /var 調整を行い、18 起動時に `palera1n -fp` で fakefs を使う）。ベース自体を rootfull に変換する工程は iPad 6 の手順に存在しない。

**結論が出たため、以下の旧版の未検証記述は解決済みとして扱う。ワイプは行わない。**

- KPF の root リダイレクトは、起動時にロードされる KPF が NVRAM プロキシ経由で `p1-fakefs-rootdev` を読んで行うもので、ベースが rootless か rootfull かには依存しない（はず）。
- `palera1n -fp` の `-f` は「fakefs モードで起動する」指示であり、ベースの jailbreak モードの変換ではない（はず）。

**重要（2026-12-18 判明）：ユーザーは前所有者の Apple ID を持っていない。**
F-1 の結論は「ベースの rootfull 化は不要」だったため、ワイプを伴う切替はそもそも発生しない。ワイプすればアクティベーション画面で永久に止まる（＝文鎮化）ため、**ワイプは今後も禁止**。F-1 は本プロジェクト全体の可否を決める分岐点だったが、解決によりプロジェクトは継続可能になった。

## 4. rootfull 切替（ベース 15 を rootfull 化する場合）の設計 — F-1 解決により不要になったフォールバック（参考として残置、実施しない）

F-1 の結論は「ベースの rootfull 化は不要」だったため、本節の手順は実施しない。参考として残す。**ワイプを伴うため、いかなる場合も §7 のゲートを全て満たすまでは実施しない。Activation Lock のためワイプは禁止。**

### 4.1 palera1n の rootfull 作成の仕組み

- `palera1n -f`（または `--fakefs`）で rootful jailbreak を行うと、jbinit の
  `setup_fakefs` が走る：Recovery ロールの新規 APFS ボリュームを作成し、元の rootfs を
  コピーし、`orig-fs` スナップショットを作り、NVRAM を設定する。
- palen1x には「Switch」で Rootful へ切り替える機能がある（公式 palen1x ガイド）。
- 切り替え時にワイプが必要かは、公開資料の精読では確定できなかった。
  本設計では**親タスクの前提（切り替えは端末をワイプする）**を採用し、ワイプを伴う
  計画として扱う。実施時に公式 palera1n ドキュメント（palera.in）で再確認する。
  もしワイプ不要の切り替え経路が公式に確認できれば、本節のゲートは緩和される。

### 4.2 切り替え手順（ワイプ前提）

1. **バックアップ**（§7 ゲート参照）：暗号化 Finder バックアップ＋写真・ファイルの退避。
   jailbreak 状態自体はバックアップされない（Sileo 等は再インストール）。
2. **onboard blob の事前ダンプ**：SSHRD で `dd if=/dev/disk2` を取得しホストに保管
   （IM4M の調達元。ワイプ後も再ダンプ可能だが、保険として事前に取る）。
3. **復元**：署名中の 15.8.8（19H422）IPSW で Finder 経由で復元する。
   **復元直後にアクティベーション画面が出る。ここで Activation Lock の Apple ID と
   パスワードが要求される。認証情報を知らない場合はここで詰み（§7 参照）。**
4. **rootfull jailbreak**：復元後の素の 15.8.8 に対し `palera1n -f`（fakefs 作成）を実行。
   fakefs 作成には元 rootfs のコピー分の空き容量が必要（「significant amount of storage」）。
   空き容量のゲートは §7 参照。
5. **再セットアップ**：Wi-Fi 接続、アクティベーション通過、SSH の疎通確認。
6. 以後、§5 の Xystem 構築手順に進む（ベースは rootfull 状態）。

### 4.3 A10 についての注意

- A11 のパスコード制限（iOS 16 でパスコード設定歴があると消去必須）は **A10 には適用されない**。
  iPod touch 7 は A10 のため、この制約は本件と無関係。

## 5. Xystem ボリューム設計（詳細）

### 5.1 容量予算（128GB 機）

| 項目 | サイズ（概算） | 備考 |
|---|---|---|
| 既存 15 System（封印、残す） | 約 5GB | 触らない |
| 既存 Data（/var、ユーザデータ） | 可変 | 触らない。バックアップ対象 |
| rootfull fakefs コピー（§4 を行う場合） | —（不要） | F-1 解決（2026-12-18）により不要になったため容量予算から除く（2026-12-20 訂正）。§4 は参考として残置 |
| Xystem（18 rootfs） | 約 7GB | 復号済み root.dmg 6.8GB＋成長分 |
| Preboot 追加分（os.dmg 3.9GB＋app.dmg 等） | 約 4GB | Cryptex 器 |
| 作業用余裕（root.dmg 転送・スナップショット等） | 約 2GB | |
| **新規に必要な空き容量の合計** | **約 13〜15GB** | |

**ゲート：作業開始前にコンテナ空き容量 20GB 以上を推奨（最低 15GB）。**
（2026-12-20 訂正：旧合計 約16〜18GB には不要になった rootfull コピーの約 5GB が
含まれていた。除去して再計算した。G-6 の 20GB／15GB は再計算後の合計に対する
余裕として維持する。）
足りない場合は写真・アプリ等の退避で空ける。APFS ボリュームはコンテナの空きを
共有するため、ボリューム単位のサイズ指定は不要（newfs_apfs にサイズ指定なし）。

### 5.2 作成コマンド（SSHRD 上、実機）

```
ls /dev/disk1s*                          # 既存 slice 一覧を記録する
/sbin/newfs_apfs -A -D -o role=r -v Xystem /dev/disk0s1
ls /dev/disk1s*                          # 新規 slice 番号を検出する（iPad 6 では disk1s8 だったが、N112 では disk1s10 以上の可能性あり。検出値をそのまま使う）
mount_apfs /dev/disk1s<新規番号> /mnt8   # 番号は検出値を使う。決め打ち禁止
```

### 5.3 rootfs 投入

```
# ホストから root.dmg（復号済み 094-32804-046.dmg）を /mnt8/root.dmg へ転送
umount /mnt8
umount /mnt6
/System/Library/Filesystems/apfs.fs/apfs_invert -d /dev/disk0s1 -s <新規 slice 番号> -n root.dmg
mount_apfs /dev/disk1s<Preboot slice> /mnt6   # Preboot slice は検出値（iPad 6 では disk1s5）。`active` ファイルを含む slice で特定する。決め打ちしない
mount_apfs /dev/disk1s<新規番号> /mnt8
```

### 5.4 Xystem 内の仕上げ（マウント後）

1. Cryptex 配置（Preboot 側）：`/mnt6/cryptex1/currend/os.dmg` と `app.dmg` を転送
   （cryptex-design.md §4.1 のレイアウト）。
2. 15 rootfs を read-only でマウント：`mount_apfs -o ro /dev/disk1s<System slice> /mnt1`
   （System slice は検出値。APFS ロール System・`/System/Library` を含むことで特定する。
   iPad 6 では disk1s1 だったが決め打ちしない）。
3. N112 ファイルコピー：`find /mnt1 -iregex '.*n112.*' -type f` を相対パス維持で
   `/mnt8` へ no-clobber コピー。
4. EventTimingProfiles の symlink（§2 参照、抽出結果で確定）。
5. ダウングレード部品：Wallpaper / Audio Plug-Ins / BlueTool（18 版を .bak 退避してから
   15 版を置く。BlueTool は要検証）。
6. dyld パッチ：`sed -i '' -e 's|cryptex1/current|cryptex1/currend|' /mnt8/usr/lib/dyld`
   → `ldid -Icom.apple.dyld -S /mnt8/usr/lib/dyld`。
   （ramdisk の sed は BSD 系のため `-i` には空の引数 `''` が必須。GNU 式の `sed -i -e` は失敗する）
7. N112 用 jetsam plist を配置（作成は VM 側で事前に行う。分野1 の抽出結果が前提）。

### 5.5 /var 調整と fakefs 契約の成立（ベース 15 を起動して行う）

```
palera1n -l                              # ベース 15 を rootless で起動（F-1 解決により -l で確定）
# palera1n 内蔵 SSH で接続
mount_apfs /dev/disk1s<新規番号> /cores/fs/fake
rm -rf /private/var/staged_system_apps
mv /cores/fs/fake/private/var/staged_system_apps /private/var
nvram p1-fakefs-rootdev=disk1s<新規番号>
snaputil -c orig-fs /cores/fs/fake
```

### 5.6 ベース 15 の無効化（可逆）

```
cd /private/preboot/<boot-manifest-hash>/System/Library/Caches/com.apple.kernelcaches
mv kernelcache kernelcache.bak
```

以後、通常起動はできなくなり、テザード起動のみになる。復旧は SSHRD から
`kernelcache.bak` を戻すことで可能。

## 6. 起動シーケンス（毎回・テザード、N112 版）

iPad 6 の手順を N112 に読み替えたもの。部品の準備状況は PRE_DEVICE_READINESS.md 参照。

```
palera1n -D
openra1n <Turdus Pongo.bin>              # asdfugil/openra1n ipad6 ブランチ（ビルドは分野別途）
sleep 2
irecovery -f LLB.img4                    # N112 用パッチ済み LLB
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

- `sep sep_flag 0x12`：意味は調査中（分野5）。暫定で iPad 6 と同じ値を使う。
- `palera1n_flags 0x1`：rootful ビットのみ（SSV 封印スナップショット参照を殺す経路）。
- 初回起動：iPad 6 では Wi-Fi モデルは 17 のセットアップ未完了なら 18 を scratch から
  セットアップ可能。N112 は Wi-Fi のみのため同条件の見込み。ただし 15 のセットアップ
  状態と Activation Lock の影響は実施時の確認項目。

## 7. 実機手順前のゲート条件（全て満たすまではワイプ・書き込みを行わない）

| # | ゲート | 確認方法 | 状態 |
|---|---|---|---|
| G-1 | **Activation Lock の認証情報**。対象機はジャンク購入で Activation Lock あり。**ユーザーは前所有者の Apple ID を持っていないことが 2026-12-18 に判明**。したがってワイプ後のアクティベーション通過は不可能。F-1 解決によりワイプは不要になったが、**ワイプ・復元・消去は今後も禁止**（制約条件として維持） | ユーザーに直接確認する（VM 側では確認不可）。2026-12-18 の記録により「認証情報なし」と判明済み | **制約として維持（ワイプ禁止）** |
| G-2 | 15.8.8 の署名状態 | api.ipsw.me で実施直前に再確認（2026-12-18 時点では signed: True） | 2026-12-18 に確認済み |
| G-3 | 分岐点 F-1 の結論（ベース rootfull 化が本当に必要か） | §3 の手順で解決済み（2026-12-18）。結論は rootfull 不要 | **解決済み** |
| G-4 | バックアップ完了（暗号化 Finder バックアップ＋写真・ファイル退避） | 実施時に行い、バックアップの存在を確認する | 未実施 |
| G-5 | onboard blob の事前ダンプ完了 | SSHRD で disk2 を取得しホストに保管 | 未実施 |
| G-6 | コンテナ空き容量 20GB 以上（最低 15GB） | 実機で `df` / APFS コンテナ空きを確認 | 未実施 |
| G-7 | VM 側の部品完成：KPF ビルド、openra1n ビルド、iBootPatch2 ビルド、ramdisk/binpack、DT ドラフト最終化、jetsam plist 作成、sep_flag 調査 | 各分野の報告で確認 | **ビルド完了（2026-12-19、Pongo.bin・ramdisk/binpack を含む。残るのは実機検証のみ）** |
| G-8 | APFS 抽出完了（jetsam 土台、dyld 文字列、MobileGestalt 定義、EventTimingProfiles 一覧） | 分野1 の報告で確認 | 進行中 |

## 8. リスク一覧

1. **Activation Lock による文鎮化（最大のリスク）**：対象機はジャンク購入で Activation Lock 状態。
   ワイプ（復元）後にアクティベーション画面で Apple ID＋パスワードが要求される。
   認証情報をユーザーが把握していない場合、その時点で端末は使用不能になる。
   **バイパスは本プロジェクトの範囲外であり、行わない。** G-1 の確認なしにワイプは絶対に行わない。
2. **署名停止**：15.8.8 が唯一の署名バージョン。Apple が署名を停止すれば復元経路は消滅する。
   実施直前の再確認が必須（G-2）。
3. **ワイプによるデータ・ jailbreak 環境の喪失**：写真・アプリデータ・Sileo 環境は失われる。
   バックアップ（G-4）でしか回復できない。jailbreak 自体は再実行で復旧可能。
4. **「すべてのコンテンツと設定を消去」でのブートループ**：iPad 6 の既知の制限が N112 でも
   同様に発生する見込み。18 構築後は絶対に実行しない。
5. **テザード専用**：再起動のたびにホスト＋ DFU からの起動シーケンスが必要。
   ホスト（Linux PC）が無い場所での再起動は、15 ベースにも戻れない状態になる
   （kernelcache 改名後は通常起動不可のため）。
6. **BlueTool ダウングレードの不確実性**：15 版 BlueTool が 18 の BT スタックで動かない場合、
   Bluetooth が壊れる。18 版への復帰手順（.bak 退避）を必ず用意する。
7. **SEP 永続データの 3 世代引き継ぎ**：15 世代 sepOS が作った SEP データを 18 世代 sepOS
   （j171）が引き継げるかは前例なし（BLOCKERS §2）。Touch ID 非搭載機での j171 sepOS の
   振る舞いも前例なし。
8. **ストレージ不足**：空き容量が足りないと fakefs 作成や Xystem 作成が失敗する。
   G-6 のゲートで防ぐ。
9. **sep_flag 0x12 の不確実性**：値の意味が未確認。N112 で異なる値が必要な可能性がある
   （分野5 の調査結果を待つ）。

## 9. ロールバック計画

本節は `docs/xystem-build-runbook.md` §6 と内容を一致させる。runbook §6
を正とする（2026-12-31 同期）。旧版の「ワイプ・復元後、rootfull 化前」
の行は削除した。ワイプ・復元・消去は Activation Lock のため今後も禁止
であり、復旧経路として記載しない。

| 状態 | 復旧方法 |
|---|---|
| Xystem 構築前 | 何も壊れていない。SSHRD で dump した blob 等の成果物はホストに残る |
| Xystem 構築後、17/18 起動前 | SSHRD から Xystem ボリュームを削除し、Preboot の cryptex1/currend を除去、kernelcache.bak を戻すことで 15 に復帰 |
| B-7 実行後、17/18 起動前（staged_system_apps 移動・nvram 設定・orig-fs 作成済み） | (1) Xystem 内の staged_system_apps を戻す：ベース 15（palera1n 内蔵 SSH）から Xystem を `/cores/fs/fake` にマウントし、`mv /private/var/staged_system_apps /cores/fs/fake/private/var/staged_system_apps` で Xystem 側へ戻す。(2) ベース 15 の staged_system_apps を B-7 前の退避から `/private/var` へ戻す。**退避していない場合はベース 15 の staged_system_apps は復旧できない**（B-7 の `rm -rf` で削除済みのため）。(3) `nvram -d p1-fakefs-rootdev` で NVRAM 変数を除去する（`nvram -d` の形は `refs/iphone-7-7p-ios-18/run.tool` L1984 の使用例による。NVRAM_RESET では `p1-fakefs-rootdev` は残る。同 run.tool L1982 の注記）。(4) `orig-fs` スナップショットの削除手順は未検証（残置した場合の影響も未検証）。(5) その後「Xystem 構築後、17/18 起動前」行と同じ手順（Xystem ボリューム削除・Preboot の cryptex1/currend 除去・kernelcache.bak 復帰） |
| Data 分割後（RD17 分割を実行済み） | 分割は one-time である（`refs/iphone-7-7p-ios-18/README.md` L44）。分割を元に戻す手順は refs に無く未検証。分割済み Data でベース 15 が起動するかも未検証。復旧手順は B-7 後行と同じ（staged_system_apps 復旧・nvram 除去・Xystem 削除・cryptex 除去・kernelcache.bak 復帰）うえで、Data は分割済みのまま残ることを前提とする。分割の実行前には `bk_files` の事前カウントを行い、0 件なら分割しないこと（`docs/rd17-investigation.md`、runbook §4 前提ゲート参照） |
| 17/18 起動に失敗した場合 | SSHRD に戻り、Preboot・Xystem の状態を確認。kernelcache.bak を戻せば 15 が起動する（テザード不要に戻る） |

**絶対に実行しないこと：** 18 構築後に「すべてのコンテンツと設定を消去」を実行しない
（iPad 6 の既知の制限が N112 でも同様に発生する見込み。ブートループになる）。
**ワイプ・復元・消去は今後も禁止**（Activation Lock のため）。

## 10. 未検証項目チェックリスト（本書の範囲）

- [x] F-1：ベース rootfull 化の要否（§3）— 解決済み（2026-12-18、rootfull 不要）
- [ ] palera1n 公式ドキュメントでの rootless→rootfull 切り替え条件の確認
- [ ] SSHRD `./sshrd.sh 15.8` の引数形式
- [ ] newfs_apfs フラグの 15 世代 ramdisk での挙動
- [ ] apfs_invert の 15 世代 SSHRD ramdisk での実在と挙動
- [ ] N112 のコンテナ内 slice 構成（System／Preboot slice の検出値の確認。iPad 6 では disk1s1／disk1s5）
- [ ] snaputil の 15 世代での挙動（`orig-fs` 命名の受理）
- [ ] `palera1n -fp` のフラグ意味（`palera1n --help` で確認）
- [ ] EventTimingProfiles の N112 向け symlink セット（抽出待ち）
- [ ] BlueTool 15 版の 18 での動作（実機検証）
- [ ] EVA.img4（AppleAVE2FW_H9.im4p）の T8010 での適合性
- [ ] 初回起動時のセットアップ可否（15 のセットアップ状態＋Activation Lock の影響）

## 出典

- asdfugil/ipad6-ipados18 README（ローカル clone を精読）：全工程の一次ソース
- palera1n/jbinit `src/payload/loader/setup_fakefs.c`、`src/payload_dylib/main.c`
  （DeepWiki 二次資料経由で確認。実施時に一次ソースで再確認すること）
- palera1n/PongoOS `checkra1n/kpf/ramdisk.c`（`p1-fakefs-rootdev` の NVRAM プロキシ読み取り、
  DeepWiki 二次資料経由）
- palen1x 公式ガイド（docs.website-msw.pages.dev）：Rootful への Switch 機能、fakeFS（`-c`）の説明
- api.ipsw.me/v4/device/iPod9,1（2026-12-18 実測）：15.8.8 signed: True、15.8.7 以前は全て False
- docs/ipad6-ipados18-analysis.md、docs/cryptex-design.md、docs/BLOCKERS.md、
  docs/PRE_DEVICE_READINESS.md（本プロジェクト内の先行文書）
