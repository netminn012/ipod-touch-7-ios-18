# Pre-device loose ends — VM-only verification (Workstream 3/3)

作成: 2026-12-28。対象: iPod touch 7 (N112AP / iPod9,1 / T8010) への iPadOS 18.7.12 (22H390) 移植。
範囲: **VM 内の静的作業のみ。実機接続・ワイプ・復元・消去・デバイス書き込みは一切なし。**
前提決定（再決定しない）: iOS 18 カーネルポート計画を継続。DT v3 はマージ済み。
e-apfs + RD17 分割は「分割＋e-apfs ON」で決定済み（DT v4 適用済み）。
本書は `docs/NEXT_STEPS.md` / `docs/PROGRESS.md` を更新しない（コーディネータが末尾で更新）。
DT v4 本体・`build/devicetree/`・`docs/devicetree-report.md`・`docs/dt-add-port.md` には触れていない。

## 結論サマリ

| # | 項目 | 結果 |
|---|---|---|
| 1 | KPF graft パターンマッチ（静的） | **STATIC PASS** — graft パッチ 2 本とも、実 18.7.12 kernelcache の APFS `__TEXT_EXEC.__text` 内にコールバック条件を満たす候補がちょうど 1 件ずつ存在 |
| 2 | Cryptex 器の設計最終化 | **FINAL（apticket 差し替えを除く）** — 器の部品は全て実物で揃い、検証済み。**ステージング内の apticket はダミーのまま。実機由来の実物 IM4M への差し替えが必須（G-5、実機工程）。ダミーのまま実機に置いてはならない** |
| 3 | iOS 15.8.8 署名再確認 | **15.8.8 (19H422) signed: True**（2026-12-28 12:23:44 JST 時点、api.ipsw.me）。**情報のみ。実機工程の直前に必ず再確認すること** |

---

## 1. KPF graft パターンマッチ（STATIC チェックのみ）

### 1.1 対象と方法

- KPF: N112 パッチ適用済みビルド `build/tools/kpf/checkra1n-kpf-pongo`
  （136,344 B、SHA-256 `65769afc4dfd27385a29bb278aac47f7d62c37481cd1e4b5cbf9353c4d4102af`、
  `patches/kpf-ipod9_1.patch` 適用済み。ソースは
  `tools/kpf-build/PongoOS-iOS15/checkra1n/kpf/main.c`、3,178 行）。
- 実 kernelcache: `build/kernelcache/kernelcache.decompressed`
  （48,562,204 B、SHA-256 `d55b653df0cea1858e565abef805174f77a0b44010b14d874fc853335cb5bf3e`、
  FAT＋MH_EXECUTE＋`__PRELINK_*` 形式。IM4P 原本は
  `build/kernelcache/kernelcache.release.ipad7c`、17,218,386 B、
  SHA-256 `1cb8e42594018d6e1af3e228506890c0973b9013e6266129f46d1d98bb2de22f`）。
  カーネル文字列: `Darwin Kernel Version 24.6.0: Tue Jul 21 20:48:55 PDT 2026;
  root:xnu-11417.140.69.706.66~1/RELEASE_ARM64_T8010`。kext 228 件。
- 検証スクリプト（新規）: `scripts/kpf_graft_check.py`、
  原因追及スクリプト: `scripts/kpf_graft_why.py`。
  実行ログ: `logs/kpf_graft_check_20261228.log`、`logs/kpf_graft_why_20261228.log`。
- 方法: `xnu_pf_maskmatch` のマスク照合と各コールバックの
  `find_prev_insn` / `find_next_insn` 条件を Python で忠実に再現し、
  実行時の適用範囲（`xnu_pf_apply(apfs_text_exec_range)`、
  `main.c` L2513–2516・L2776–2777）と同一の範囲で走査した。
  適用範囲は APFS kext（`com.apple.filesystems.apfs`、version 2332.140.13、
  load VA `0xfffffff0055487c0`）の `__TEXT_EXEC.__text`
  （VA `0xfffffff00665f000`、1,276,248 B＝319,062 命令）。
  **これは静的検証であり、実行時の確認ではない。** KASLR スライド・Pongo の
  JIT パッチ適用・kext ロード順序は静的には検証できない。
  真の適合確認はブート時のみ。

### 1.2 結果 — graft パッチ 2 本（`ipad6_ipados18` ゲート配下、`main.c` L1410–1448）

| パッチ（required=true） | 生マッチ数（APFS `__text` 内） | コールバック通過 | 判定 |
|---|---|---|---|
| `apfs_graft_new`（ubfx `0xd3430c02` / mask `0xfffffc1f`、コールバック `kpf_apfs_root_hash_new`、L1096–1116） | 3 | **1** | **PASS** |
| `handle_fsioc_graft_new`（7 命令 mov 列、コールバック `kpf_apfs_handle_fsioc_graft_new`、L1119–1135） | 1 | **1** | **PASS** |

通過した候補（実行時にパッチが当たる位置）:

- **`apfs_graft_new`**: `__text` +`0x488ac`、VA `0xfffffff0066a78ac`、
  実命令 `ubfx x2, x8, #3, #1`（`0xd3430d02`、Rn=x8 はマスクで可変）。
  前方 3 命令以内に `b`（-`0x8`）、後方 10 命令以内に `cbz w0`（+`0x18`）、
  その直前が `bl`。コールバックはその `bl` を `mov w0, #0` に書き換える
  （root-hash 検証呼び出しの戻り値を成功に固定）。
  すぐ後方 +`0x488e8` に root-hash アンカー文字列への `adrp x0` / `add` があり、
  この箇所が root-hash 検証関数内であることを裏付ける（§1.4 の逆アセンブル参照）。
  他の 2 件の生マッチはコールバックで棄却（`b` 無し／`cbz` 無し）。
- **`handle_fsioc_graft_new`**: `__text` +`0xaa244`、VA `0xfffffff006709244`、
  実命令列 `mov x0, x19; mov x1, x21; mov x3, x20; mov x4, #0; mov x5, #0;
  mov x6, x23; b #272`（レジスタは x16 ではなく x19/x21/x20/x23 — マスクが許容する範囲）。
  前方 20 命令以内に `cbz w0`（-`0x34`）、その直前が `bl`。
  コールバックはその `bl` を `mov w0, #0` に書き換える
  （graft 用 Image4 payload+manifest 検証呼び出しの戻り値を成功に固定）。
  直前 +`0xaa234` に graft Image4 アンカー文字列への `adrp x0` / `add` があり、
  この箇所が graft 検証関数内であることを裏付ける。
- 両パッチとも `required=true` で登録されるため、通過候補が 0 件なら実行時に
  KPF は `Missing patch: apfs_graft_new` / `handle_fsioc_graft_new` で panic する。
  今回は各 1 件のため panic しない。コールバックは 2 件目の通過で panic するため、
  「ちょうど 1 件」が必須条件であり、それを満たす。
- ファイル全体の生マッチ（3 件／1 件）はすべて APFS `__text` 内であり、
  APFS 外に同パターンは存在しない。

### 1.3 副次確認（同じブート経路）

- **`apfs_patch_mount`**（5 命令、無条件登録）: 生マッチ 83 件のうち、
  アンカー文字列 `%s:%d: not allowed to mount as root\n` に解決するものが
  **ちょうど 1 件**（`__text` +`0x8b80c`、VA `0xfffffff0066ea80c`）。
  コールバックの `strcmp` による識別が成立する。PASS。
- APFS `__TEXT.__cstring` 内のアンカー文字列:
  `root_hash_string`（FOUND、cstring+`0x13368`）、
  `graft_image4_string`（FOUND、+`0x2a200`）、
  `apfs_vfsop_mount_string`（FOUND、+`0x23ac4`）、
  `livefs_string`（FOUND、+`0x2378f`）。
  `rootvp_string` は APFS 側には無いが、これは想定通り（`main.c` L2518–2519 は
  カーネル本体の `__TEXT.__cstring` を探す。そちらには存在することを確認済み、
  オフセット 249036）。
- ゲート条件: カーネルは Darwin 24.6.0（major 24 を満たす）。
  ビルド済み KPF に `iPod9,1` 文字列あり（`patches/kpf-ipod9_1.patch` の
  L2651 への追加がビルド物に入っている）。N112 の DT はモデル名を書き換えないため、
  実行時の `ipad6_ipados18` 判定は真になる見込み。
  KPF バイナリ内にパッチ名文字列 `apfs_graft_new` / `handle_fsioc_graft_new` /
  `apfs_patch_mount` とシンボル `_kpf_apfs_root_hash_new` /
  `_kpf_apfs_handle_fsioc_graft_new` / `_kpf_apfs_patches` / `_module_entry` を確認。
  graft A の定数 `0xd3430c02` は生バイトとしては現れないが、これはコンパイラが
  即値化（`movk w8, #0xd343, lsl #16`、オフセット `0x9a04`）したためであり、
  不在の証拠ではない。
- `boot_args` の iOS 18 形式への組み替え（`main.c` L2655–2689）は
  命令パターンマッチではなく構造体コピーであり、kernelcache に対する
  静的パターンチェックの対象外。ゲート（Darwin 24＋`iPod9,1`）が真になることのみ確認。

### 1.4 逆アセンブルによる裏付け（`llvm-mc-23`、抽出物 `build/kernelcache/apfs_text.bin`）

graft A 通過点（VA `0xfffffff0066a78ac`、前後）:

```
b            #76
ldr          x8, [sp, #88]
ubfx         x2, x8, #3, #1        ; <- パターンマッチ
ldr          x0, [sp, #48]
mov          x1, x24
ldp          x3, x4, [sp, #64]
ldr          w5, [sp, #84]
bl           #303484               ; <- コールバックが mov w0, #0 に書換
cbz          w0, #52
```

graft B 通過点（VA `0xfffffff006709244`、前後）:

```
mov          x0, x23
bl           #-426168              ; <- コールバックが mov w0, #0 に書換
cbz          w0, #324
mov          x23, x0
...（adrp x0 -> graft_image4_string、bl: ログ出力）...
ldr          x2, [x22, #24]
mov          x0, x19               ; <- パターンマッチ開始
mov          x1, x21
mov          x3, x20
mov          x4, #0
mov          x5, #0
mov          x6, x23
b            #272
```

### 1.5 作業中の罠（記録として残す）

- kext ヘッダ内のセクション `fileoff` は **prelink 前のレイアウト値**であり、
  kernelcache ファイル上の絶対オフセットではない。最初にそれを信じて走査した結果は
  0 件の誤判定になった。正しい写像はカーネル本体のセグメント表
  （実行時 `xnu_va_to_ptr` と同じ経路）で、APFS `__text` の正しい fileoff は
  `0x2027000`（kext ヘッダの主張 `0x1116840` ではない）。
  `__TEXT`（fileoff==0 のセグメント）だけは kext ヘッダ位置からの相対値になる。
  この罠は `scripts/kpf_graft_check.py` のコメントにも記録した。
- `__PRELINK_INFO` には `__kmod_info` / `__kmod_start` セクションが無く、
  `__info` 1 セクション（XML plist 断片、ID/IDREF 付き・16 進整数・空 `<integer/>` あり）
  のみ。`plistlib` では parse できないため、`<dict>` の深さでトップレベル dict を
  分割して正規表現で抽出する方式を取った（`_PrelinkInfoDictionary`、228 件）。

### 1.6 残る注意（静的検証の限界）

- `xnuMajor` は `root:xnu-11417.140.69.706.66` から 11417 と parse されるため、
  `apfs_root_snapshot_name` パッチのゲート（`xnuMajor < 10063`、`main.c` L1378–1385）は
  偽になる。ただし同パッチは `force_revert` フラグも要求し、`palera1n -fp` の
  ブート経路ではそもそも登録されないため、本件のブートには影響しない。
  （`orig-fs` スナップショット自体は runbook B-7 の `snaputil -c orig-fs` で作る。）
- KPF の他パッチ（sandbox / AMFI / trustcache 等）は本タスクの対象外。
  graft 2 本＋`apfs_patch_mount` の静的適合のみを確認した。

---

## 2. Cryptex 器の設計最終化

### 2.1 ステージング済みの器（`build/staging/xystem/preboot/cryptex1/currend/`）

| 部品 | サイズ | SHA-256（先頭 16 桁） | 出所・状態 |
|---|---|---|---|
| `os.dmg` | 3,963,617,280 | `36113cba9ca9d169…` | 実物。18.7.12 `094-33089-046.dmg.aea` を AEA 復号。先頭 32 B 後に `NXSB`（APFS コンテナ）を確認 |
| `app.dmg` | 16,777,216 | `32787fed1e9502e2…` | 実物。18.7.12 `094-32850-046.dmg`（平文）。`NXSB`（+32）・`APSB`（+16416）を確認。IPSW 抽出源とバイト一致 |
| `os.dmg.root_hash` | 229 | `b20c9a78f1a61d80…` | 実物。DER IM4P、FourCC `'cssy'`。IPSW 抽出源とバイト一致 |
| `os.dmg.trustcache` | 2,183 | `ad5caadacc557a291…` | 実物。DER IM4P、FourCC `'trcs'`。IPSW 抽出源とバイト一致 |
| `app.dmg.root_hash` | 229 | `4aae947768df1a75…` | 実物。DER IM4P、FourCC `'casy'`。IPSW 抽出源とバイト一致 |
| `app.dmg.trustcache` | 767 | `413712e18fcce810…` | 実物。DER IM4P、FourCC `'trca'`。IPSW 抽出源とバイト一致 |
| `apticket.n112ap.im4m` | 111 | `102a42bf8075c3c0…` | **ダミー（下記 §2.2）** |
| `BUILD_INFO.json` | 1,896 | `3ef2e4978037cd27…` | 台帳。ダミー警告を記録済み |

- FourCC は訂正後の値と一致（`docs/stageA-rootfs-report.md` 追記5:
  System trustcache `'trcs'`、System root_hash `'cssy'`、App `'trca'` / `'casy'`。
  `docs/cryptex-design.md` §2 の旧記載 `'trtc'` / `'csyy'` は誤り — 本書では訂正値を使う）。
- 器のレイアウトは設計通り（`docs/cryptex-design.md` §4.1）:
  Preboot 直下 `cryptex1/currend/`（`current` ではなく `currend`。dyld の
  `cryptex1/current` → `cryptex1/currend` 書き換えと対）。
- 台帳: `build/staging/xystem/MANIFEST.json`
  （`missing` 一覧に apticket 実物・LLB.img4・devicetred.img4・kernelcachd・
  EVA.img4・sep-firmware.j171.RELEASE.im4p・sep_racer を記録済み）。
- 設計書 `docs/fakefs-xystem-design.md` §2・§5 と手順書
  `docs/xystem-build-runbook.md` §3（フェーズ A）は、この器の内容と一致する。
  VM 側で最終化できる範囲はここまで。

### 2.2 apticket はダミーのまま — 差し替え必須（G-5、実機工程）

- **ステージング内の `apticket.n112ap.im4m` はダミーである。**
  内容は 111 バイトの ASCII テキスト
  （`PLACEHOLDER — not a real IM4M.\nReplace with onboard blob dump
  (img4 -i disk2.bin -m IM4M) before deployment.\n`）、
  SHA-256 `102a42bf8075c3c0ca3772c2e1b274ff293ebd4a3e6d04b80c948d39df9a185c`。
  DER でも IM4M でもない。`BUILD_INFO.json` の `warnings` に
  `im4m: IM4M 形式に見えません` と記録されている。
  `notes/PLACEHOLDER-apticket.im4m.txt`（同内容・同ハッシュ）も同梱されている。
- **差し替え手順（実機工程、G-5）**: SSHRD で `dd if=/dev/disk2 of=/mnt5/disk2.bin`
  を取得し、ホストで `img4 -i disk2.bin -m IM4M` で抽出した**実物の自機 IM4M**を
  `apticket.n112ap.im4m` として置き換える（runbook B-1・B-4）。
  **ダミーのまま実機の Preboot に置いてはならない。**
- 差し替え後の照合: ファイル名 `apticket.n112ap.im4m`、DER IM4M 形式、
  SHA-256 を MANIFEST / BUILD_INFO.json に記録し直すこと。
  （本タスクでは実機由来の IM4M を取得できないため、差し替え自体は未実施。）
- なお、N112 の IM4M（15.8.8 世代・Cryptex 前）には Cryptex 系コンポーネントの
  ダイジェスト項目自体が含まれない（`docs/cryptex-design.md` §4.2）。
  iPad 6 の前例（17 世代 IM4M は Cryptex 項目あり・ダイジェスト不一致でも起動）より
  条件は悪い。実機検証での最初の確認点とする。
- 関連して解決済みの点: dyld / cryptexd が graft 前に apticket を検証するかは、
  18 dyld の逆アセンブルにより「dyld は検証しない」と確定済み
  （`docs/PRE_DEVICE_READINESS.md` §4-4 追記、cryptex-design §6 項目 1 の追記）。
  唯一の検証はカーネル側 graft syscall (549) 内であり、それが本書 §1 で
  静的に適合確認した KPF graft パッチ 2 本の無効化対象である。
  残るのは実行時の確認のみ。

### 2.3 残る設計ギャップ（VM 内で閉じないもの・VM 内で閉じられるもの）

| # | ギャップ | 分類 | 対応 |
|---|---|---|---|
| G-2a | apticket 実物への差し替え（§2.2） | 実機工程（G-5） | onboard blob ダンプ後に実施。ダミーのまま置かない |
| G-2b | ステージング内の DT が v2 のまま | VM 内で閉じられる | `build/staging/xystem/rootfs/DeviceTree.n112-ios18-draft.bin` は v2（137,032 B、SHA-256 `5cdc9d6c0e79da92823de47b9f1bbc4d2fa2c12e43e5c2acab912400f9aeef7a`）。現行は v4（138,252 B、SHA-256 `76359708b9bee75807acd6a18895d32816d4e6727b8f8dbdbb66810334e764df`、e-apfs ON）。`scripts/stage_xystem.sh` L44 は v2 ファイル名を決め打ち（`DT_DRAFT=.../DeviceTree.n112-ios18-draft.bin`）している。**実機使用前に v4 への差し替え＋ステージング再実行が必要。** DT は他エージェントの所管のため本タスクでは変更していない（`build/devicetree/`・`docs/devicetree-report.md`・`docs/dt-add-port.md` は untouched） |
| G-2c | IPSW 生 IM4P sidecar の受理可否 | 実機検証のみ | 個人化済み IMG4 の代わりに生 IM4P が通るかは未確認（cryptex-design §6 項目 2）。KPF が graft 検証を無効化するため実務上のリスクは低い見込みだが、ブート時まで確定しない |
| G-2d | 15 Preboot の `active` / hash フォルダ運用 | 実機確認 | 17 世代と同一かの推定（cryptex-design §6 項目 3）。実機で `cat /mnt6/active` を確認するまで推定 |
| G-2e | LLB.img4 / devicetred.img4 / kernelcachd / EVA.img4 が未生成 | 実機由来 IM4M が前提 | いずれも G-5 の実物 IM4M による署名が前提（MANIFEST `missing` 一覧どおり）。VM 内では生成不可 |
| G-2f | sep-firmware.j171.RELEASE.im4p 未抽出 | VM 内で抽出可 | iPad 7 IPSW の `Firmware/` から抽出可能（runbook §1）。本タスクでは未実施。VM のみの残件として残る |
| G-2g | sep_racer v1.0.4 未入手 | 別ネットワーク経由 | sep.lol は VM から到達不可（`docs/BLOCKERS.md` §7）。入手は別経路。ダウンロード・接触は本タスクでは行っていない |

---

## 3. iOS 15.8.8 署名再確認（情報のみ）

- **確認時刻: 2026-12-28 12:23:44 JST**（03:23:44 UTC）。
  確認元: `https://api.ipsw.me/v4/device/iPod9,1`（生応答を
  `logs/ipsw_ipod91_20261228.json` に保存、SHA-256
  `9ee91dbc0bf2196c963f88a2f3d81903bd0f9015862924457b883a9662760473`）。
- **結果: iPod9,1 の 15.8.8 (build 19H422) は `signed: True`。**
  15.8.7 (19H411) を含む他の全バージョンは `signed: False`。
  **15.8.8 は現時点で唯一の署名バージョン**である。
- **これは情報のみである。署名状態は Apple の都合でいつでも変わるため、
  実機工程（復元を伴う操作）の直前に必ず api.ipsw.me で再確認すること
  （ゲート G-2）。** 本確認はその直前確認の代わりにはならない。
- 参考: ローカルに取得済みの N112 15.8.8 IPSW（5,013,514,038 B）は
  2026-12-20 時点で SHA-256 が ipsw.me 公表値と一致することを確認済み
  （`docs/PROGRESS.md`）。今回の API 応答の `filesize` 5,013,514,038 と一致。

---

## 4. 残るオープン項目（本ワークストリーム終了時点）

1. apticket 実物への差し替え（G-5、実機工程）— §2.2。
2. ステージング DT の v4 への更新＋再ステージング（VM 内可）— §2.3 G-2b。
3. sep-firmware.j171.RELEASE.im4p の VM 内抽出 — §2.3 G-2f。
4. sep_racer v1.0.4 の入手（別ネットワーク）— §2.3 G-2g。
5. LLB.img4 / devicetred.img4 / kernelcachd / EVA.img4 の生成（実物 IM4M が前提）— §2.3 G-2e。
6. G-2（署名）の実機直前再確認 — §3。
7. G-4（バックアップ）・G-6（空き 20GB 以上）の実機確認。
8. graft パッチ 2 本の実行時確認（ブート時のみ）— §1.6。
9. IPSW 生 IM4P sidecar の受理可否（ブート時のみ）— §2.3 G-2c。

## 5. 成果物（本タスクで作成・更新）

- 本書: `docs/predevice-loose-ends.md`
- 検証スクリプト: `scripts/kpf_graft_check.py`（新規）、
  `scripts/kpf_graft_why.py`（新規、原因追及・抽出用）
- 抽出物: `build/kernelcache/apfs_text.bin`
  （APFS `__TEXT_EXEC.__text`、1,276,248 B、VA 基準 `0xfffffff00665f000`）
- ログ: `logs/kpf_graft_check_20261228.log`、
  `logs/kpf_graft_why_20261228.log`、`logs/ipsw_ipod91_20261228.json`
- 変更していないもの: `build/devicetree/`、`docs/devicetree-report.md`、
  `docs/dt-add-port.md`、`docs/NEXT_STEPS.md`、`docs/PROGRESS.md`、
  `build/staging/`（読取・検証のみ）。コミット・プッシュなし。
  sep_racer のダウンロード・sep.lol への接触なし。
