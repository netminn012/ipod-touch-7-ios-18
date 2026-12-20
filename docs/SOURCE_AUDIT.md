# SOURCE_AUDIT — 全ソース解析

解析日: 2026-11-30。方法: 各 repo の実ファイルを読み取り専用で精読 (実行・ビルドはしていない)。
凡例: = ソースに直接書かれている事実 (ファイル名・行番号つき)。= 解釈。= 読んだ範囲で不明。
先行解析 (手法全体像・DT diff・Cryptex/SSV) は `docs/ipad6-ipados18-analysis.md` にあり、本書はその詳細版・続編。

---

## 1. asdfugil/ipad6-ipados18 本体 (Phase 1)

構成ファイルは全て精読済み: `README.md`、`.gitmodules`、`.gitignore`、`dt-j71bap.diff`、`dt-j72bap.diff` の5件のみ (残りはサブモジュール参照)。
本体に実行コードは無い。実体は「手順書 + DT 差分 + 依存の版指定」であり、コードは全て依存側にある。

### ハードコード値の抽出
- 前提ビルド: iPad 6 側 17.7.2 (README の LLB 復号キー例が 17.7.2 用)。ただし「other 17.7.x can work too」と併記。
- ドナー: iPad 7 の 18.x IPSW (版は固定されていない)。
- LLB 復号キー例 (17.7.2 J71b/J72b 共通表記): README 内に平文で記載 (TheAppleWiki Firmware Keys 17.x 由来)。
- 新ボリューム名: `Xystem`。ボリュームデバイス: Wi-Fi 機 disk1s8 / Cellular 機 disk1s9。
- Cryptex 配置先: `/mnt6/cryptex1/currend` (綴りは原文ママ。dyld 内文字列も `cryptex1/current` → `cryptex1/currend` に書き換える)。
- SEP 起動パラメータ: `sep sep_flag 0x12` (意味は §2.1 の通り未確認)。
- 起動引数: pongoterm 投入列の末尾 `xargs serial=3`。
- sep_racer の取得元: `https://sep.lol/files/releases/v1.0.4/<sha256>/sep_racer` (turdus merula 1.0.4 同梱モジュールと同一と明記)。

### 失敗時の挙動
- 手順書ベースのため自動リカバリは無い。明記された破壊的失敗: 「すべてのコンテンツと設定を消去」でブートループ、Cellular の事前セットアップ未完了だとアクティベーション不可。
- ボリューム番号 (disk1s8/9) の取り違えは README が「DOUBLE CHECK」と警告する手作業依存。

---

## 2. 依存プロジェクト (Phase 2)

### 2.1 turdus-m3rula/PongoOS — SEP 実装 (sep.c 全2,347行 / sep_racer.S 全354行 / sep.h を通読)

- turdus fork の `master` の sep.c は checkra1n/PongoOS の sep.c と行数一致・冒頭683行バイト同一。turdus のデフォルトブランチ `dev/sephaxx` には sep ドライバ自体が無い。
- PongoOS 標準の sep コマンドは17種 (help/auto/ping/tz0/tz0a/fwload/artload/resume/panic/rand/pwn/peek/poke/jump/boot/encrypt/decrypt)。ディスパッチは `sep_cmd()` (sep.c L2189)、コマンド表 L2129–2169。
- **`sep payload` と `sep sep_flag` は標準コマンドに存在しない。** ipad6 手順で使うこの2つは、modload される sep_racer モジュール (turdus 1.0.4 同梱、ソース非公開) が追加登録するコマンドとみられる。`0x12` に対応する SEPROM opcode も sep.c 内に無い (opcode は 1/5/6/8/10/16/17 のみ、L341 経由)。
- SEP 制圧の本体 `seprom_fwload_race()` (L1238–1666): IM4R に 0x41 を 0x30 バイト埋めた細工 IMG4 を作り、TZ0 末尾ブロックを「検証後・実行前」に差し替える TOCTOU レース (sep_racer.S L97–271 が block0 の2回変化と通知 opcode 0x6a を監視)。陥落後は共有スロット経由の blackbird プリミティブ (read sts=1 / write sts=2 / jump sts=3,5 / block copy sts=4) で SEP メモリを任意操作できる。
- 本命 SEPOS の投入 `reload_sepi()` (L1003–1234): 陥落した SEP 自身の AES エンジン (GID 鍵) で目標 SEPOS の KBAG を復号し、平文を SEP メモリへ直接書き込む (読み戻し照合あり)。IMG4 の個人化検証は経由しない。
- BPR パッチ `sepfw_kpf()` (L173–195): 平文 SEPOS 内の命令ワード `0xe1810200` の最初の一致を `0xe3a00000` (mov r0,#0) に書き換える。起動後 `sep_pwned_boot_auto()` (L859–891) が A10 の BPR 物理アドレス `0x2102d0030` を確認し、bit0 が立っていれば明示的に panic する (黙って進まない設計)。
- `sep_auto()` (L2038–2126) の分岐は `socnum` (CPID) のみ: **0x8010/0x8011/0x8012 は Case 2 = レース実行**と明記。BDID・ボード名・機種名の分岐は sep.c / sep_racer.S の全体に存在しない。アドレス定数 (AOP SRAM 0x210E00000、BPR 0x2102d0030、AES 0xcd300000) も SoC 世代レベル。
- `sep_setup()` (L2226–2328) の DT 前提: `/device-tree/arm-io/sep` ノード、`reg`、`interrupts` (4要素)、`/chosen/memory-map` の `SEPFW` (長さ16) が無いと panic。
- turdusra1n (本体はクローズドソース) の A10 起動形式: `turdusra1n -t [iBoot.img4] -i [signed-SEP.img4] -p [target-SEP.im4p] -x`。署名済み SEP と目標 SEP を分けて渡す設計 (ios.cfw.guide)。

### 2.2 palera1n/PongoOS (iOS15 ブランチ) — KPF

- 「cryptex パッチ」の実体は `checkra1n/kpf/main.c` (6,116行) の **`ipad6_ipados18` 専用分岐**。有効化条件 (L5110–5123): カーネルの Darwin メジャーが 24 (= iOS 18) かつ DT の `model` が **iPad7,1〜7,6** のいずれか。
- パッチ1 `kpf_apfs_root_hash_new()` (L2133–2165): APFS の graft 時 root hash 検証の呼び出し `bl` を `mov w0,#0` (0x52800000) に置換し、検証を常時成功化。アンカーは `ubfx x2, xN, #3, #1` 命令パターン。
- パッチ2 `kpf_apfs_handle_fsioc_graft_new()` (L2170–2196): FSIOC_GRAFT の payload+manifest の Image4 検証も同方式で無効化。
- 付随処理 (L5126–5185): 同条件で boot_args を iOS13 形式レイアウトから **iOS18 形式 (Revision=3/Version=2) へ組み替え**、DT `/chosen/memory-map` に `FunnyBootArgs` として登録する。17 の LLB が渡す旧形式のままでは 18 カーネルが読めないための措置。
- バージョン差の吸収は全面パターンマッチ (`xnu_pf_maskmatch`) + 文字列アンカー + 実行時バージョン解析 (`kpf_kernel_version_init()` L256–405)。オフセットテーブルは使わない。DEV_BUILD では想定外世代を panic で弾く。
- trustcache パッチ (`checkra1n/kpf/trustcache.c`): AMFI に「全て trustcache 入り」と信じさせる (旧型 L69–128 / 新型 L131–176)。cryptex 由来コードの実行許可側は ipad6 専用ではなく常時適用。
- 最終起動で効く封印回避: `palera1n_flags 0x1` (rootful のみ、ssv なし) の場合、main.c L5877–5924 がカーネル内文字列 `com.apple.os.update-` の先頭を `x` に書き換えて封印スナップショット参照を殺し、DT の `root-snapshot-name` も書き換える。
- fakefs の心臓 `kpf_ramdisk_bootprep()` (checkra1n/kpf/ramdisk.c L283–417): rootful+ssv フラグ時に、NVRAM の `p1-fakefs-rootdev=` を読み、DT `/chosen/root-matching` を書き換えてカーネルに fakefs ボリュームを root として選ばせる。値が無いと panic。

### 2.3 palera1n 本体 / jbinit

- 公式サポート (docs/palera1n.1): 対象 iOS/iPadOS 15–26、fakefs-rootful は 15.0 以降、**サポート機種に iPod touch (第7世代) と iPad (第6世代) を明記**。
- jbinit の `setup_fakefs()` (src/payload/loader/setup_fakefs.c L312–562): ロール Recovery・名前 "Xystem" のボリュームを作成し、`p1-fakefs-rootdev` を NVRAM に書き、`fs_snapshot_create(..., "orig-fs",...)` でスナップショットを作る。ipad6 手順はこれを使わず SSH ramdisk 上で手作業再現している。
- ramdisk.dmg = 起動の頭脳 (ploosh + fakedyld。KPF がカーネル内文字列 `/sbin/launchd` を `/cores/ploosh` に置換して最初に動かす)。binpack.dmg = 道具箱 (KPF の `overlay` コマンド経由で /cores/binpack にマウントされる Procursus ユーザーランド一式)。
- ipad6 手順の palera1n 使い分け: `-l` = 土台 17 の通常 rootless 起動 (SSH ポート44で /var 調整・nvram・snaputil を手作業)。`-D` = DFU ヘルパーのみ (本体には boot させず openra1n に主導権を渡す)。`-fp -k <Turdus Pongo.bin>` = Pongo を turdus 版に差し替えてシェルで止め、SEP ロード→KPF→ramdisk/overlay→bootx を pongoterm から手動実行する。

### 2.4 asdfugil/ibootpatch2 (ipad6 ブランチ、patch.c 全371行を通読)

- 役割は署名チェックではない。パッチは4点のみ:
1. `check_bootmode` 関数を `mov x0,#0; ret` にし **LOCAL_BOOT を強制** (patch.c L267–289)。
2. 文字列 `kernelcache` の先頭を `d` にし **`kernelcachd`** を読ませる (L295–301)。
3. `AVE.img4` → **`EVA.img4`** に文字列置換 (L306–315)。
4. `devicetree.img4` → **`devicetred.img4`** (オフセット34の文字を `d` に、L319–325)。
→ ipad6 手順の Preboot 配置ファイル名 (kernelcachd / devicetred.img4 / EVA.img4) はこのパッチと対になっている。
- 探索は `offsetfinder.c` の `find_kc / find_check_bootmode / find_dtre / find_avef` による文字列・パターン探索で、固定オフセット依存ではない。iBoot ベースアドレスは入力の `0x300` から読む (L199)。
- バグ: `find_avef` の直後のチェックが `if(!dtre)` になっており (L251、本来は `!avef`)、AVE 文字列が見つからない場合に avef=0 のまま `idata+0` を書き換えてファイルを壊しうる。失敗が握り潰される経路がある点に注意。

### 2.5 Cryptiiiic/iBoot64Patcher (main.cpp 427行 + libpatchfinder)

- 世代判定はオフセット `0x280` の `"iBoot-XXXX"` 文字列の数値ベース (libpatchfinder `make_ibootpatchfinder64` L131–298)。閾値: >=7400 iOS15 / >=8400 iOS16 / >=10000 iOS17 / >=11800 iOS18 クラス。iOS15 用サブクラス (761行) が存在する。
- sigcheck パッチ (iOS15 実装 `get_sigcheck_img4_patch` L90–196): IMG4 種別ディスパッチの命令パターンを探索し、検証関数の戻りを `movz x0,#0` に書き換えて常時成功化する。全て命令パターン/文字列 xref 探索で固定オフセットではない。
- その他: debug-enabled 強制 (条件: `__PAGEZERO` 文字列の存在 = カーネルロードルーチン有無)、boot-args 置換 (`-b`)、nvram アンロック+freshnonce (`-n`)、cmd-handler 差し替え (`-c`)。
- 標準実行では BPR パッチ (`get_skip_set_bpr_patch`、t8010 の BPR アドレス 0x2102d0030 を内蔵 L656) は**呼ばれない**。
- 失敗時: 各パッチは try/catch で囲まれ、例外時はエラーを出して return -1、出力ファイルは書かない (main.cpp L188–302)。ただし iOS15 の sigcheck 探索は無限ループ型で、パターン不在時の打ち切りが見当たらない。

### 2.6 verygenericname/sshrd_script (sshrd.sh 819行)

- 流れ: OS 判定 → gaster 自動 DL → DFU 待機 → `irecovery -q` で CPID/MODEL/PRODUCT 取得 → ipsw.me API で**バージョン完全一致**の IPSW を特定 → `gaster pwn` → 同梱汎用 shsh (CPID 別、`0x8010.shsh` 実在) から IM4M 生成 → pzb で部分 DL → iBSS/iBEC 復号 → iBoot64Patcher → 再梱包 → 起動。
- **ファームウェアキーは使わない。** iBSS/iBEC の復号は iOS 18 系 (darwin_major>=24) を除き `gaster decrypt` = pwn 済み実機の SEP kbag 復号に依存する。
- Linux 制約: darwin_major > 22 (iOS 16.1+) の ramdisk 作成は Linux では "doesn't work on Linux" で exit。**iOS 15.8.8 は darwin_major=21 のため Linux でも成立する**設計。
- 起動時の `irecovery -c go` は CPID 0x8010/0x8011/0x8012/0x8015 のみ対象 (N112 は含まれる)。
- 失敗時: `set -e` + ERR_HANDLER で停止し work/ を削除する。ただし sshramdisk/ 側の途中生成物は掃除されず、古い生成物で boot しうる構造。

### 2.7 LukeZGD/Legacy-iOS-Kit

- `bin/linux/x86_64/` に iBootpatch2 / iBoot64Patcher / Kernel64Patcher / KPlooshFinder / kerneldiff / img4 / img4tool / gaster 等の Linux バイナリが実在 (本 VM のローカル展開でも確認済み)。
- restore.sh 本体 (14,000行超) の文字列検索では `Kernel64Patcher` と `ibootpatch2` は **0件**。現行 main のカーネルパッチ実務は `device_ramdisk64()` (L13918–14425) 内の KPlooshFinder + kerneldiff が担う。同梱 ibootpatch2 は別フロー/手動用とみられる。
- Legacy Kit の ramdisk はファームウェアキー依存 (TheAppleWiki 系 JSON から iv/key を取得 L14075)。SSHRD (キー不要) と成立条件が異なる。
- iOS 18 の ramdisk は明示的に拒否される: build が `22*` なら `error "iOS 18 is not supported..."` (L13959)。

### 2.8 asdfugil/openra1n (ipad6 ブランチ、openra1n.c 全3,004行)

- gaster 由来の単一ファイル checkm8 実装 (`gaster_checkm8()` L2756–2880)。機種判定は DFU の USB シリアル内の **SRTG (SecureROM バージョン) 文字列**で行い、`iBoot-2696.0.0.1.33` → CPID 0x8010 (L1400–1404)。**BDID・ボード名による分岐は存在しない。**
- T8010 用定数は全て SecureROM/SRAM の SoC レベル値 (insecure_memory_base 0x1800B0000、func_gadget 0x10000cc44 等、L1406–1436)。stage2 ペイロードは CPID 単位の switch (L2418–2505)。
- ipad6 ブランチの本質 (main との compare): ペイロードに **sigcheck パッチ**を入れたこと (payloadssrc/t8010.S 先頭 `loc_34` の `first patch sigchecks`、SecureROM 0x1004474AC へ mov w0,#0) と、Pongo バイナリを実行時引数に外出ししたこと。iPad 6 という機種専用ではなく「署名なし iBoot を DFU から通す」用途一般の変更。
- Pongo は引数ファイルから読み LZ4 圧縮して送信する (`checkm8_boot_pongo()` L2621–2753)。細かい不具合: `main()` は成功時も EXIT_FAILURE を返す (L2984/L3000)。

### 2.9 dhinakg/aeota (get_key.py 全190行)

- 依存は requests + pyhpke のみ。AEA1 の auth data blob から `com.apple.wkms.fcs-response` / `fcs-key-url` を読み、**Apple のサーバ (wkms-public.apple.com) から秘密鍵 PEM を HTTP GET** し、HPKE (P256/HKDF-SHA256/AES256-GCM) で鍵を開封する (L44–147)。オフラインでは動かない。
- 復号自体は aeota の範囲外で、手順書は macOS の `aea` コマンドか aastuff (macOS 12+) を使う。
- Linux 代替: blacktop の `ipsw` (Go 製、Linux 版あり) は AEA 秘密鍵を内蔵し `ipsw fw aea --pem/--key-val` で復号まで完結する (公式ガイド)。鍵の解決順は 内蔵鍵 → pem-db → Apple サーバ。
- ipsw の内蔵鍵が 18.7.12 (22H390) の FCS 鍵を含むかは未検証 (実行確認はしていない)。

### 2.10 khanhduytran0/devicetree-parse

- フォーマット仕様 (devicetree-parse.c): ノード = u32 n_properties + u32 n_children。プロパティ = char name[32] + u16 size + u16 flags + data (4バイト整列)。flags は iBoot による syscfg 値差し替えの印。
- 本プロジェクトでこの仕様どおりに自作した `scripts/dt_parse.py` が、N112/J171 両 DT を全バイト (134,328 / 160,616 バイト) パース完了した。仕様は 15 世代・18 世代の両 DT で同一だった。
- repack 側 (`repack.m`、Objective-C) の Linux 動作。
