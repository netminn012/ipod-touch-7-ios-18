# prebuilt kernelcache の直接利用の評価

作成: 2026-12-28。対象: iPhone 7 iOS 18 プロジェクト（amy-and-nicole/iphone-7-7p-ios-18）の prebuilt kernelcache を、kctool で自作する代わりに N112 の起動用 kernelcache としてそのまま使う案。
評価のみ。kernelcache の改変・ブートイメージの生成は行っていない。デバイス作業なし。

## 結論

**ステージ 1（ヘッドレス SSH 起動の試行）には使用可。ただし不足あり。**

さらに言えば、現時点でブート可能な kernelcache はこれしかない。kctool は未解決 fixup が A で 105 件、B で 30 件残り（2026-12-29 修正後）、クリーンモードは出力拒否のため、ブート可能な kernelcache を作れていない。prebuilt は iPhone 7（同じ T8010/A10）で実際に起動している実績のあるファイルで、ドナーの iPad 7 18.7.12 カーネルそのものに 13 件の kext を注入したものだ。ただし 5 件の SEP/biometric kext は 17.7（21H2）ビルドに置き換わり extra 0 に再配置されている（§1.4）ため、「ドナーカーネル＋13 注入」という枠組みだけでは説明できない。

不足は次の 2 点で、kctool 経由でも同じ不足が残る（prebuilt を使うことで増える不足はない）:

1. **不足 3 kext が無い**（AppleCS42L81Audio、AppleCS35L19Amp、AppleMultitouchSPIN102）— 音声入出力なし、タッチなし。別途調査中（`docs/missing-3-kexts-investigation.md` 参照）。
2. **カーネルテキストの 79 バイトのパッチが iPhone 7 でしか検証されていない** — 内容は SoC 共通のコード路径だが、N112 での検証はブート時のみ（§2 参照）。

（旧版の不足 2 点目だった `AppleTopCaseActuatorHIDDriver` は一覧から外した。N112 に Taptic Engine は無く（`docs/15-files-report.md` Haptics N/A）、同 kext の N112 15.8.8 での personality は Magic Trackpad 2（USB／BT）用のみのため、stage-1 に限らず完全に non-issue で、後段の graft 対象でもない。§3.2 参照。）

## 1. prebuilt の確認

### 1.1 出所と基本情報

| 項目 | 値 |
|---|---|
| 配布物 | `refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p`（23,563,877 B、SHA-256 `fe1e40896f1d7ed2de730927a4b8b26dddc3838aa2fecca5b68fe9f897745fc7`） |
| 展開後 | `build/scratch/prebuilt.im4p.decompressed`、51,085,312 B、SHA-256 `dd4a97d811324d9ac65122cb52e310d58d85ec08474d05590d2275e876b16f07` |
| カーネル | Darwin Kernel Version 24.6.0: Tue Jul 21 20:48:55 PDT 2026; root:xnu-11417.140.69.706.66~1/RELEASE_ARM64_T8010 |
| kext 数 | **241 件**（ドナー 228 件＋注入 13 件、削除 0 件）。ただし 5 件の SEP/biometric kext は 17.7（21H2）ビルドに置き換わり extra 0 に再配置されている（§1.4）。`extra 0` 内は 18 件（注入 13 件＋SEP/biometric 5 件） |

ドナー（`build/kernelcache/kernelcache.decompressed`、48,562,204 B）のカーネルバージョン文字列と**完全一致**。bundle ID 集合も `stock + targets-13.txt == prebuilt` を独立検証済み（`build/scratch/verify_ids.py`、検証 A）。

### 1.4 extra 0 は 18 件：注入 13 件＋17.7 SEP/biometric 5 件

prebuilt の `extra 0`（`0xfffffff007ce0000..0xfffffff007f24000`）に `_PrelinkExecutableLoadAddr` が入る kext は **18 件**で、注入 13 件に加え、下記 5 件の SEP/biometric kext がドナーの stock 領域から extra 0 へ再配置され、17.7（21H2）ビルドに置き換わっている（`build/scratch/prebuilt-review-verification.md` §4、ElementTree パース）。

| Bundle ID | ドナー LoadAddr / ExecSize | prebuilt LoadAddr / ExecSize | prebuilt DTPlatformVersion / DTPlatformBuild |
|---|---|---|---|
| `com.apple.driver.AppleBiometricSensor` | `0xfffffff00531ed80` / `0xb45c` (46,172) | `0xfffffff007e4ed00` / `0xad05` (44,293) | 17.7 / 21H2 |
| `com.apple.driver.AppleBiometricServices` | `0xfffffff0058c9780` / `0xd26` (3,366) | `0xfffffff007ebe440` / `0xd26` (3,366) | 17.7 / 21H2 |
| `com.apple.driver.AppleMesaSEPDriver` | `0xfffffff0055a8040` / `0x76b4` (30,388) | `0xfffffff007e88700` / `0x70eb` (28,907) | 17.7 / 21H2 |
| `com.apple.iokit.AppleSEPGenericTransfer` | `0xfffffff0055a39c0` / `0x1214` (4,628) | `0xfffffff007e14040` / `0x1268` (4,712) | 17.7 / 21H2 |
| `com.apple.iokit.IOBiometricFamily` | `0xfffffff0055a4c00` / `0x3440` (13,376) | `0xfffffff007e2d2c0` / `0x3418` (13,336) | 17.7 / 21H2 |

注意：ドナー側の当該 5 件の `DTPlatformVersion`／`DTPlatformBuild` はパース結果ではキーは存在するが空文字列だった。ドナーの stock `__PRELINK_INFO` にはプラットフォームバージョンが記録されていないため、「ドナー側が 18.7.12 ビルドである」ことは DTPlatform フィールドでは確認できず、カーネルバージョン文字列（Darwin 24.6.0、xnu-11417.140.69.706.66）と stock 領域の LoadAddr からの推定にとどまる。「17.7 ビルドに置き換えられた」という主張自体は、prebuilt 側の 17.7/21H2 と LoadAddr の extra 0 への移動・サイズ変化で裏付けられる。

また、レビューの「241 dict エントリ＝240 unique（`AppleUSBHostMergeProperties` が重複）」という主張は **REFUTED**：ElementTree パースでは prebuilt は 241 エントリ／241 unique、ドナーは 228 エントリ／228 unique で重複なし。`AppleUSBHostMergeProperties` のトップレベルエントリはドナー・prebuilt ともに 1 件ずつ。したがって §1.1 の「241 件」および `docs/kc-tool-investigation.md` の「241 件が一意（240 件は誤り）」が正しい。

この 17.7 biometric/SEP スタックは `run.tool` L10–12 の「Touch ID (iPad 7 17.7 stack)」とも整合する。sepOS の選択への影響は §7（ユーザー判断待ち）を参照。L148 の旧記述「SEP は kernelcache の選択と無関係」は成り立たない。

### 1.2 ICE 版と QC 版

`run.tool` L13–14、L227–233 によれば、プロジェクトは kernelcache を 2 ビルド配布している:

- `artifacts/kernelcache.im4p` — Intel d101/d111 用（18 ネイティブの ICE ベースバンドスタック）
- `artifacts/kernelcache_qc.im4p` — Qualcomm d10/d11 用（iPad Pro 2 17.7.11 の MAV ベースバンドスタック）

評価対象は前者（ICE 版）。N112 にはモデムが無く、DT に baseband ノードは存在しないため、QC 版のベースバンドスタックは不要で、ICE 版が正しい選択だ。

### 1.3 署名状態

`img4tool`（`tools/legacy-kit/bin/linux/x86_64/img4tool`）で確認：

- タイプ `krnl`、サイズ `0x01678e4b`、**KBAG なし**、埋め込み IM4M マニフェストなし（素の IM4P）。
- インストール時にデバイス自身の IM4M で再ラップする（`run.tool` L1602：`img4 -i "$kc_src" -M im4m -o preboot/.../kernelcachd`、L2045–2060 の KC_ONLY 経路も同じ）。起動は checkm8＋PongoOS＋パッチ済み LLB によるバイパスで、署名は検証されない。
- したがって署名はブートの障害にならない。kctool 製の無署名 im4p と同じ扱いだ。必要なのは実機由来の IM4M（G-5）だけで、それは現行計画と同じ前提である。

注：`img4tool -e` による配布物からの再展開はこの VM では失敗した（exit 1、出力ファイルなし。ツールの癖と思われる）。出所の確認は、カーネルバージョン文字列の一致・bundle ID 集合の一致・後述のセグメント比較で行った。

## 2. ドナーとのセグメント比較（実測）

ドナーと prebuilt の全セグメントを SHA-256 で比較した結果:

| セグメント | 結果 | 備考 |
|---|---|---|
| `__BOOTDATA`、`__DATA`、`__DATA_CONST`、`__KLD`、`__KLDDATA`、`__LAST`、`__LASTDATA_CONST`、`__LINKEDIT`、`__LINKINFO`、`__PLK_DATA_CONST`、`__PLK_LINKEDIT`、`__PLK_LLVM_COV`、`__PRELINK_DATA`、`__PRELINK_TEXT` | **一致**（14 件） | カーネル本体のデータと全 prelink kext のコード・データはドナーと同一 |
| `__TEXT` | 差分 60 バイト | すべて Mach-O ヘッダ／ロードコマンド領域（オフセット 0x0–0x14b4）。0x1500 以降はバイト完全一致。`ncmds` 25→27、`sizeofcmds` +144 バイト（新規ロードコマンド 2 件＝72 バイト×2）、セグメント名 `extra 0`／`scratch` の書き込み |
| `__TEXT_EXEC` | 差分 51 バイト／9 箇所 | 下記 §2.1 |
| `__PLK_TEXT_EXEC` | 差分 28 バイト／3 箇所 | 下記 §2.2 |
| `__PRELINK_INFO` | 差分あり（想定内） | 注入 13 件分のエントリ追加＋5 件の 17.7 置き換え（extra 0 への再配置）＋後方への移動 |
| `extra 0`（2,375,680 B）、`scratch`（16,384 B） | prebuilt のみ | 注入 13 件＋17.7 SEP/biometric 5 件のコード・データの配置先（計 18 件、§1.4） |

### 2.1 カーネル `__TEXT_EXEC` の 9 箇所のパッチ（計 51 バイト）

ドナーと prebuilt の `__TEXT_EXEC` 全体（7,897,088 B）をバイト比較した差分ランは **51 バイト／9 ラン**で、旧版の数量と一致する（`build/scratch/prebuilt-review-verification.md` §6）。各箇所の逆アセンブル（`llvm-mc-23`＋PC 相対ターゲットの Python 補正）は次の通り。旧版のラベル（`_pmap_lookup_in_static_trust_cache` 付近、`_ml_get_wake_timebase` 付近、`OSIterator::operator delete` 付近）は、最近傍シンボルまでの距離がそれぞれ +0x2a6c、+0x2a20、+0x1cce0／+0x1cd1c と大きいため、関数特定としては **REFUTED**（距離アーティファクト）。以下では距離ラベルを使わず、命令列そのもので記述する。

| VA | 内容（ドナー → prebuilt） |
|---|---|
| `0xfffffff0071e0468`（3 B） | `msr S3_4_C15_C2_2, x17` → `nop`。直前に `msr S3_4_C15_C2_3, x17`、`msr S3_4_C15_C2_4, x19`、`mov x17, #1` の書き込み列、直後に `mrs x15, MPIDR_EL1` |
| `0xfffffff0073559e0`（3 B） | `msr S3_4_C15_C2_2, x8` → `nop`。直前に `msr S3_4_C15_C2_3, x8`、`msr S3_4_C15_C2_4, x9`、`mov w8, #1` の書き込み列、直後に `isb`、`tlbi vmalle1is`、`dsb ish`、`isb`、その後テーブル走査ループ（`ldr w8, [x19]`、`cbz`、配列要素に対する `bl 0xfffffff007363fac` の繰り返し） |
| `0xfffffff00735b1f4`–`0xfffffff00735b212`（4＋16＋1＋2＋14 B＝37 B） | ドナーは条件付きのマッピング呼び出し（`adrp x8, ...`、`ldr x1, [x8, #2016]`、`cbz x1, #36` → `0xfffffff00735b220`、`adrp x8, ...`、`ldr x0, [x8, #2008]`、`mov x2, #0`、`mov w3, #1`、`mov w4, #0`、`mov w5, #1`、`mov w6, #3`、`bl 0xfffffff00735b348`）。prebuilt は 37 バイト置換：`adrp x0, 0xfffffff007f24000`（scratch）、`mov x1, #0x4000`、`mov x2..x6, #0`、`bl 0xfffffff00735b348`、`b 0xfffffff007f24000`（scratch+0x0）、`nop`、`nop`。その後 `0xfffffff00735b220` でドナーと合流 |
| `0xfffffff0077faf8c`（4 B）、`0xfffffff0077fafc8`（4 B） | いずれも `tbnz w0, #31, 0xfffffff0077faf64` → `nop`。直前はいずれも `bl 0xfffffff0077fb634`（戻り値 w0 の bit 31 がエラー条件）で、ループは `x26`（index）と `x25`（count）で回るカウントループ。`tbnz` はエラー時にループ先頭へ戻る分岐 |

`scratch` セグメント（vmaddr `0xfffffff007f24000`、vmsize `0x4000`）の先頭 35 バイト（16 KiB 全体での非ゼロバイトは 35 バイト、最後の非ゼロはオフセット `0x27`）は次のトランポリンである：`adrp x0, 0xfffffff007ce0000`（extra 0）、`mov x1, #0x244`、`lsl x1, x1, #12`（＝`0x244000`、extra 0 のサイズと一致）、`mov x2..x6, #0`、`bl 0xfffffff00735b348`（0x35b1f4 領域のドナー／prebuilt 双方の呼び出し先と同じヘルパー）、`b 0xfffffff00735b220`（0x35b1f4 パッチの直後へ戻る）。

**UNVERIFIED（命名・関数名レベルの留保）：** `S3_4_C15_C2_2` が CTRR_LOCK／KTRR_LOCK_EL1 であるというレジスタ名の裏付けは、レビュー自身が一次ソース URL を取得しておらず、今回の検証でも一次ソースを確認していないため UNVERIFIED（反証はしていない）。関数名の文脈（`bsd_arm64.c`／`arm_vm_init.c`／`OSPrelinkKextCount`）も、シンボルテーブルに該当する関数シンボルが無く厳密な特定はできていないため UNVERIFIED。ただし支持材料として、`__TEXT_EXEC` 全体での `adrp` 参照スキャンでは、文字列ページ `0xfffffff00704e000`（`bsd_arm64.c`、`EXTRADATA is in an unexpected place`、`TrustCache region`、`auxkc_base` を含む）への参照が 202 件あり、`0xfffffff0073559e0`・`0xfffffff00735b1f4` の ±0x4000 以内にも多数ある。また文字列ページ `0xfffffff007093000`（`OSPrelinkKextCount`、`%u prelinked kexts` を含む）への参照が 154 件あり、`0xfffffff0077faf8c` の ±0x4000 以内にも多数ある。したがってレビューの文脈ラベルは「同じ関数領域が当該文字列ページを参照している」という意味で整合的だが、関数名そのものの証明ではない。

いずれも SoC 共通のカーネルコード路径で、iPhone 7 固有のハードウェア（ボード ID、デバイス固有アドレス等）への言及はない。T8010 は N112 と同じ SoC だ。ただし N112 での検証実績はなく、真の確認はブート時のみ。

### 2.2 `__PLK_TEXT_EXEC` の 3 箇所のパッチ（計 28 バイト）

`__PLK_TEXT_EXEC` 全体の差分ランは **28 バイト／3 ラン**で、旧版の数量と一致する。属する kext は、`_PrelinkExecutableLoadAddr` の範囲では特定できない（LoadAddr は kext の `__TEXT` 先頭を指し、`__TEXT_EXEC` は別 VA 帯にあるため。旧版のこの記述は正しい）が、各 kext の LoadAddr 位置にある inner Mach-O ヘッダをパースし、その `__TEXT_EXEC` セグメント vmaddr 範囲で特定できた（`build/scratch/prebuilt-review-verification.md` §5）。

| VA | 所有 kext（inner `__TEXT_EXEC`） | 内容（ドナー → prebuilt） |
|---|---|---|
| `0xfffffff005a60888`（8 B） | `com.apple.security.AppleImage4`（base `0xfffffff005a4d000`、+0x13888） | ドナー：`sub sp, sp, #64`、`stp x22, x21, [sp, #16]`（関数のプロローグ、関数先頭）。prebuilt：`mov x0, #0`、`ret`。関数を `return 0` にスタブ化 |
| `0xfffffff005e586f4`（12 B） | `com.apple.driver.AppleARMPMU`（base `0xfffffff005e52000`、+0x66f4） | ドナー：`ldr x8, [x0]`、`ldr x8, [x8, #32]`、`blr x8`（仮想関数呼び出し）。prebuilt：`cbz x0, #36`（ターゲット `0xfffffff005e58718`）、`bl 0xfffffff0077d6158`、`nop` |
| `0xfffffff0066f189c`（8 B） | `com.apple.filesystems.apfs`（base `0xfffffff00665f000`、+0x9289c） | ドナー：`stp x28, x27, [sp, #-64]!`、`stp x22, x21, [sp, #16]`（関数のプロローグ。直前は `ret` のため関数先頭）。prebuilt：`mov x0, #0`、`ret`。関数を `return 0` にスタブ化 |

効果ラベル（レビューの推論と整合するが、関数名レベルの証明には限界あり — 下記参照）：

- **AppleImage4（`0xfffffff005a60888`）— 信頼評価のバイパス。** 支持材料：文字列 `Img4DecodePerformTrustEvaluationWithCallbacks` が AppleImage4 の `__TEXT` 内（VA `0xfffffff00519078f`、AppleImage4 `__TEXT` `0xfffffff005183d40`＋`0xe482` の範囲内）に存在する（ドナー・prebuilt ともに 1 件）。
- **AppleARMPMU（`0xfffffff005e586f4`）— NULL ガード付きの devirtualized `retain()`。** `bl` のターゲット `0xfffffff0077d6158` はシンボルテーブルで完全一致：`__ZNK8OSObject6retainEv`（`OSObject::retain()`）。N112 の D2333 PMU への実行時影響は **UNVERIFIED**（実機でのみ確認可能）。
- **APFS（`0xfffffff0066f189c`）— ARV／ルートハッシュ認証の無効化。** 支持材料：呼び出し元 3 箇所の BL ターゲットを実測（ドナー・prebuilt ともに同一）— `0xfffffff0066a782c`（graft 付近）、`0xfffffff0066f117c`（handle_mount 付近）、`0xfffffff0066f1abc`（authenticate_root_hash 付近）— および文字列 `is_arv_enabled`（VA `0xfffffff00555717a`、1 件）、`is_root_hash_authentication_required`（VA `0xfffffff00556bf17`、2 件）、`Graft of an unsealed image`（VA `0xfffffff00555cc09`、1 件）。いずれも APFS の `__TEXT`（`0xfffffff0055487c0`＋`0x4b0a5`）の範囲内。

**限界：** カーネルのシンボルテーブル（LC_SYMTAB、nsyms=6212）には prelink kext 領域のシンボルが無く、3 箇所の VA に対する `nearest_below` は None だった。したがって「スタブ化された関数が trust-eval／ARV 判定そのものである」ことの関数名レベルの証明はできていない。確認できたのは所有 kext、関数先頭でのスタブ化、ARMPMU の retain 呼び出し先（シンボル一致）、APFS の呼び出し元 3 箇所（BL ターゲット一致）、各 kext の `__TEXT` 内の関連文字列である。これらを総合するとレビューの効果ラベルは整合的だが、厳密には「レビューの推論と整合する」までの留保を付ける。

### 2.3 KPF graft アンカーは同一

`docs/predevice-loose-ends.md` の静的照合で確認した 2 箇所は、prebuilt でも 16 バイト単位で完全一致した:

- `apfs_graft_new`: VA `0xfffffff0066a78ac`（`__PLK_TEXT_EXEC` 内）
- `handle_fsioc_graft_new`: VA `0xfffffff006709244`（同）

`__PRELINK_TEXT`（APFS kext のコードを含む）はセグメント全体がバイト一致しているため、KPF graft パターンの静的照合結果は prebuilt にそのまま移行する。真の確認はブート時のみ、という留保も同じだ。

## 3. kext 集合の比較（N112 の要否）

### 3.1 注入 13 件の在否とバージョン（prebuilt の `__PRELINK_INFO` から実測）

| Bundle ID | バージョン（prebuilt 実測） | DTPlatformVersion / DTPlatformBuild（prebuilt） | N112 の 10 件に含まれるか |
|---|---|---|---|
| `com.apple.audio.IOBorealisOwl` | 200.5 | 17.7 / 21H442 | ○ |
| `com.apple.driver.AppleAD81006` | **640.8**（旧版の 19 は誤り） | 16.6 / 20G69 | ○ |
| `com.apple.driver.AppleC26Charger` | 1.0.1 | 16.6 / 20G67 | ○ |
| `com.apple.driver.AppleCS35L26Amp` | 640.8 | 16.6 / 20G69 | ×（iPhone 7 用） |
| `com.apple.driver.AppleCS42L71Audio` | **550.3**（旧版の 200.5 は誤り） | 15.8 / 19H402 | ×（iPhone 7 用） |
| `com.apple.driver.AppleChestnutDisplayPMU` | **1**（旧版の 1.0.0 は誤り） | 16.6 / 20G64 | ○ |
| `com.apple.driver.AppleD2333PMU` | 1.0.1 | 15.8 / 19H402 | ○ |
| `com.apple.driver.AppleHIDTransportUART` | **5100.32**（旧版の 1 は誤り） | 15.8 / 19H402 | ×（iPhone 7 用） |
| `com.apple.driver.AppleMaggieARCAudio` | **550.3**（旧版の 1 は誤り） | 15.8 / 19H402 | ×（iPhone 7 用） |
| `com.apple.driver.ApplePinotLCD` | **1.0.0**（旧版の 640.8 は誤り） | 16.6 / 20G64 | ○ |
| `com.apple.driver.AppleProxDriver` | **19**（旧版の 1.0.1 は誤り） | 16.6 / 20G67 | ○ |
| `com.apple.driver.AppleSN2400Charger` | **1.0.1**（旧版の 5100.32 は誤り） | 15.8 / 19H402 | ○ |
| `com.apple.driver.AppleVirtualMCA` | **1**（旧版の 550.3 は誤り） | 15.8 / 19H402 | ○ |

バージョンは `build/scratch/prebuilt-review-verification.md` §7 の ElementTree パースによる実測。シフトした 9 件（AD81006、CS42L71Audio、ChestnutDisplayPMU、HIDTransportUART、MaggieARCAudio、PinotLCD、ProxDriver、SN2400Charger、VirtualMCA）はすべて iPhone 7 ポートが 17.7 以前の世代から持ってきた kext で、DTPlatformVersion が 15.8／16.6 とドナーの 18.7.12 より古い。

### 3.2 N112 の 10 件のうち prebuilt にあるもの：9/10

不足は `com.apple.driver.AppleTopCaseActuatorHIDDriver` のみ。ただしこれはハプティクス（Taptic Engine）のドライバではない。N112 15.8.8 での同 kext の IOKitPersonalities は 2 件のみで、いずれも `Magic Trackpad 2 (USB) - AppleActuatorHIDEventDriver`／`Magic Trackpad 2 (BT) - AppleActuatorHIDEventDriver`（IOClass `AppleActuatorHIDEventDriver`、CFBundleVersion 5000.13、15.8/19H402）— 外部アクセサリ（Magic Trackpad 2）用である。N112 に Taptic Engine は無く（`docs/15-files-report.md` Haptics N/A：`Tunings/N112/` に Haptics は無い）、DT に `topcase` の記述もない。したがってこの不足は stage-1 に限らず完全に non-issue で、後段の graft 対象でもない。

### 3.3 不足 3 kext：prebuilt にも無い（想定通り）

`AppleCS42L81Audio`、`AppleCS35L19Amp`、`AppleMultitouchSPIN102` は prebuilt に存在しない。供給源の調査は別タスク（`docs/missing-3-kexts-investigation.md`）。なお、ドナーの stock 228 件には `AppleCS42L83Audio`（1.0.0）と `AppleCS46L10Audio`（5.0.0）が含まれているが、N112 の CS42L81/CS35L19 とは別チップで代用にはならない。

### 3.4 iPhone 7 専用の 4 件は N112 では起動しない（実測）

各 kext の `IOKitPersonalities`（`__PRELINK_INFO` から抽出）と N112 DT v4（`data/DeviceTree.n112-ios18-draft-v4.json`）を突き合わせた:

| kext | マッチ条件（IONameMatch / provider） | N112 DT の対応ノード | 結果 |
|---|---|---|---|
| `AppleCS42L71Audio` | `audio-control,cs42l71`、provider `AppleARMSPIDevice` | `spi1/audio-codec` は `audio-control,cs42l81`。`cs42l71` は DT 全体に 0 件 | **マッチせず、起動しない** |
| `AppleCS35L26Amp` | `audio-control,cs35l26`、provider `AppleARMIICDevice` | `i2c2/audio-speaker` は `audio-control,cs35l19`。`cs35l26` は DT 全体に 0 件 | **マッチせず、起動しない** |
| `AppleMaggieARCAudio` | `audio-control,maggie-arc`、provider `AppleARMSPIDevice` | `maggie` は DT 全体に 0 件 | **マッチせず、起動しない** |
| `AppleHIDTransportUART` | `IOProviderClass IOSerialStreamSync`、`IOMatchCategory AppleHIDTransportDeviceUART`。`IONameMatch`／`IOPropertyMatch` は無い | UART ノードは uart0（debug-console）、uart1（bluetooth）、uart4（wlan）、uart5（gas-gauge）、uart6（iap）のみ。HID over UART の nub を出すノードはない | **DT にマッチするノード無し。ただし `probe()` での実行時フィルタは未確認のため、「起動しない」ことの厳密な証明にはならない** |

`IONameMatch` は完全一致の名前マッチのため、`cs42l71` が `cs42l81` のノードに誤って attach することはない。`mca0`/`mca2` の `audio-data,cs42l81`／`audio-data,cs35l19`（データ路径ノード）も、名前が違うため対象外だ。

補足：`uart4/wlan` ノードのプロパティ `audio-protection-driver = AppleCS42L81Audio` は文字列プロパティで、ドライバのマッチ条件ではない。不足 3 kext が無くてもブートを妨げない。

補足 2：`AppleProxDriver` は N112 15.8.8 の kernelcache（212 件）に存在しない（prebuilt からの新規追加扱い）。DT v4 には `ad81006`／`c26`／`borealis`／`virtual-mca`／`cs42l71`／`cs35l26`／`maggie` および `audio-control,cs42l71`／`audio-control,cs35l26`／`audio-control,maggie-arc`、`baseband`、`topcase` は 0 件（`wlan-pcie,bcm4345` は 1 件、`4355` は 2 件ヒットするが、いずれも WiFi とは無関係な hex 部分文字列）。3 件のオーディオ kext の personality は `AppleCS42L71Audio`：`IONameMatch ["audio-control,cs42l71"]`／provider `AppleARMSPIDevice`、`AppleCS35L26Amp`：`IONameMatch ["audio-control,cs35l26"]`／provider `AppleARMIICDevice`、`AppleMaggieARCAudio`：`IONameMatch ["audio-control,maggie-arc"]`／provider `AppleARMSPIDevice`。

### 3.5 ベースバンド系 kext について

stock 228 件には `AppleBasebandD101`、`AppleBasebandPCI`、`AppleBasebandPCIICEControl`、`AppleBasebandPCIICEPDP` が含まれている（iPad 7 の kernelcache にもともと入っている）。N112 DT には `baseband`／`commcenter` の記述が一切ないため、これらも起動しない。ドナーと同じ挙動で、prebuilt 固有の問題ではない。

## 4. ブートチェーンとの適合性

- **KPF**: 自前ビルドの KPF は `iPod9,1` 対応パッチ済みで、ゲートは Darwin メジャー 24 とモデル名を判定する（`docs/kc-tool-investigation.md` L94）。prebuilt は Darwin 24.6.0 で、モデル名は DT 由来で N112 DT は `iPod9,1`／`N112AP` を維持しているため、ゲートは通る。KPF のパッチ対象パターンは §2.3 の通り prebuilt と同一だ。
- **LLB**: iBoot64Patcher／iBootPatch2 の適用対象は N112 の LLB で、kernelcache の選択と無関係。
- **PongoOS／jbinit**: ビルド済みで、kernelcache の中身に依存しない。
- **ステージング**: 現行の runbook／`scripts/stage_xystem.sh` は、入力として**純正ドナー**の `kernelcache.release.ipad7c` を自機 IM4M で包んで `kernelcachd` にする前提になっている（`docs/fakefs-xystem-design.md` L52、`docs/xystem-build-runbook.md` L190、stage_xystem.sh の MANIFEST）。つまり現行計画のステージングは、注入 kext の無い stock カーネルを置く設計で、prebuilt への差し替えは「入力ファイルを prebuilt の圧縮 IM4P（`kernelcache.im4p`、23,563,877 B）に変えるだけ」で済む。`run.tool` L1602 は `img4 -i "$kc_src" -M im4m` で圧縮 IM4P を包んでおり、`default_kc`（L227–233）が返すのは `artifacts/kernelcache.im4p`（または QC 版の `artifacts/kernelcache_qc.im4p`）で、展開物（decompressed Mach-O）が `$kc_src` に入る経路はない。サイズやシンボルを前提とした処理はチェーン内にない。prebuilt の展開物（51,085,312 B）は iPhone 7 プロジェクトが同じブート経路で実際に配布・起動しているサイズだ。
- **SEP**: prebuilt の kernel 側 biometric/SEP スタックは 17.7（21H2）である（§1.4）ため、sepOS の選択は kernelcache の選択と無関係ではない。stock j171 sepOS-first 計画（`docs/custom-sepos-prep.md`）との矛盾と、両案の整理は §7 を参照。**選択はユーザー判断待ちで、このドキュメントでは決めない。**

## 5. WiFi：prebuilt を使っても変わらない

- WiFi ドライバは DriverKit dext（`com.apple.DriverKit-AppleBCMWLAN.dext`）で rootfs 側にあり、kernelcache の選択と無関係。カーネル側の WLAN 関連は `__PRELINK_TEXT` 内で、ドナーと prebuilt でバイト一致している。
- dext バイナリのシンボルを確認した結果、**BCM4345 用のチップマネージャが 18 の dext に入っている**：`AppleBCMWLANChipManagerPCIe43452` と `AppleBCMWLANChipManagerPCIe4355` の両方が存在し、`kBCOM43452ChipOTP`／`kBCOM43452ChipCores`／`kBCOM43452ChipUserOTP`、`isValid5GHzRx4345Calibration` もある。Super VL レビューで未確認とされた「18 の dext が BCM4345 を認識するか」は、コード面では肯定できる。
- ただし dext の `Firmware/` に入っているのは `C-4355__s-C1`（ドナーの BCM4355 用）のみで、BCM4345 用ファームウェアは別途供給が必要だ。15-files 抽出で `baccus-2.trx`／`.clmb`／`.txcb` と `.txt` 2 件は取得済み。`baccus-2-PlatformConfig.plist` の dext 内配置は未決定のまま（`docs/15-files-report.md`）。
- 追加の注意：dext には `fileValidation43452ImagesSHA_array` が無い（存在するのは 4350／4355／4357／4377／4378／4387／4388／4399 の 8 件）。dext は `wlan.factory` をチェックする文字列（`[dk] %s@%d: internal:%d, sip:%d, embedded:%d, wlan.factory[0x%08x], allow:%d, skipVerification:%d`）を持つため、BCM4345 ファームウェアの SHA 検証を迂回するには `wlan.factory=1` が load-bearing になる見込み。**実行時の WiFi bring-up は未確認のまま**（レビューも未確認としている）。`AppleBCMWLANChipManagerPCIe43452` は dext 内に 14 件（4355 側は 15 件）存在する。
- 結論：WiFi は prebuilt 採用の賛否どちらの理由にもならない。kctool 経由でも同じ dext・同じファームウェア問題が残る。

## 6. まだ必要なもの（prebuilt を使う場合）

- **実機由来の IM4M（G-5）**：prebuilt の圧縮 IM4P（`kernelcache.im4p`）を包んで `kernelcachd` にするため。現行計画と同じ。
- **sep_racer**（ユーザーの PC 経由）、**G-2**（署名の直前再確認）、**G-4**（バックアップ）、**G-6**（空き 20GB 以上）、**RD17 分割の実機実行**（`bk_files` 事前カウントを含む）。いずれも kernelcache の選択と無関係。
- **Xystem の再ステージング**：DT を v4 にする件（既知）とあわせて、kernelcache の入力を stock ドナーから prebuilt の圧縮 IM4P（`kernelcache.im4p`）に変える。`scripts/stage_xystem.sh` の該当箇所を更新すること。
- **不足 3 kext の後段対応**：ステージ 1 では不要。後段では prebuilt をベースに kctool で残り 3 件だけ graft するのが、10 件を一から graft するより fixup 負荷が小さい見込み。ただし kctool の fixup 問題そのものは残る。（TopCase は完全な non-issue のため graft 対象ではない。§3.2 参照。）
- **thermal UPO 値の決定**、**Wi-Fi PlatformConfig の配置決定**、**sep-firmware の抽出**（VM 側の小作業、既知）。
- **79 バイトのパッチの N112 での検証**：ブート時のみ確認可能。起動しない場合の切り分け項目として記録しておくこと。

## 7. sepOS の選択（ユーザー判断待ち — このドキュメントでは決めない）

prebuilt を使う場合、kernel 側が 17.7 biometric/SEP スタックである以上、sepOS の選択は「kernel と同世代に揃えるか（17.7 案）、`custom-sepos-prep.md` の第1候補に従うか（18.7.12 j171 案）」という、世代不一致をどちら側に寄せるかの問題になる。**どちらを選ぶかの判断はユーザーに委ねる。** 以下は `build/scratch/prebuilt-review-verification.md` §11 の整理。

### 7.1 案 A：17.7 sepOS 案（iPhone 7 ポートの既定に合わせる）

根拠：
- prebuilt の kernel 側 biometric/SEP スタックが 17.7（21H2）であるため、sepOS も 17.7 に揃える整合性がある。iPhone 7 ポートの既定構成（カスタム sepOS＝j121 17.7 ベース、または `SEP=stock`＝stock j171 17.7）と同世代になる（`run.tool` L66：`SEP=stock` は「stock iPad 7 17.7 sepOS（home button／Touch ID なし）」、既定は 17.7 ベースのカスタム sepOS `deps/custom_sep.im4p`）。
- ただし `docs/custom-sepos-prep.md` L12 では 17.7 案は第2候補扱いである（「N112 の第1候補は 18.7.12 の stock j171 sepOS であり、17.7 カスタムはそれが駄目だった場合の代替案」）。

影響・コスト：
- 17 sepOS を 18 userland 下で使う場合、`docs/custom-sepos-prep.md` §4（L80–81 の表）によれば、ModuleACM／lockdownd の追加パッチに加え、`MessageProtection.plist` の Kyber 鍵 2 項目の削除が必要（17 sepOS が SEP 内 Kyber を作れず `identityservicesd` がトラップするため）。この追加修正一式はカスタム sepOS（j121 17.7 ベース）を使う場合にも同様に必要。
- カスタム sepOS（j121 17.7 ベース）を選ぶ場合、ビルドには `img4`・Linux 版 `lzvn`・17.7 sep-firmware 2 本・スクリプトの `stat` 修正が必要で、VM 内では今すぐ実行できない（同 §0・§3・§6 B1–B4）。鍵は IPSW から得られず公開鍵情報への依存がある（同 §6 B6）。オフセットの「検証済み」主張には裏付けログが無い（同 §6 B5）。
- stock j171 17.7 sepOS を選ぶ場合、カスタム sepOS のビルドは不要だが、上記の ModuleACM／lockdownd／MessageProtection.plist の追加修正は依然として必要。

未確認点：
- 17.7 の biometric/SEP カーネルスタックと 17.7 sepOS の組み合わせが、mesa センサの無い N112 で SEP 初期化を完走するかは実機でのみ確認可能（同 §4・§6 B8 と同趣旨の留保）。
- SEP 永続データの前方移行（15 世代 N112 の SEP 永続データを 17／18 世代 sepOS が読み継ぐか）は直接の先例がゼロで、実機でのみ決着する（同 §4・§6 B9）。

### 7.2 案 B：18.7.12 stock j171 sepOS 案（`custom-sepos-prep.md` の第1候補に合わせる）

根拠：
- `docs/custom-sepos-prep.md` L12 および §4（L80–81 の表）：「N112 の第1候補は 18.7.12 の stock j171 sepOS」。理由は、N112 には Touch ID が無くホームボタンも SEP 非依存のため、iPhone 7 がカスタム sepOS を使う動機（ホームボタン／Touch ID の SEP 機能）が N112 には無いこと。j171 は N112 と同じ T8010 のため chip-id パッチ自体が不要。
- ipad6 手順の実績は 18.x の j171／j172 sepOS を stock で使うものである（同 §0・§4）。

影響・コスト：
- カスタム sepOS のビルドが不要（stock をそのまま使う）。ModuleACM／lockdownd／MessageProtection.plist の 17 sepOS 用追加修正も不要。
- ただし prebuilt の kernel 側 biometric/SEP スタックは 17.7 であるため、**18.7.12 sepOS と 17.7 カーネルスタックの組み合わせ**になる。この組み合わせの成否は未確認。

未確認点：
- `sep-flag-investigation.md` §8.2 R3 が区別するとおり、sep_racer v1.0.4 と 18.7.12 の j171 sepOS の組み合わせ自体が未検証（`docs/custom-sepos-prep.md` L80–81 の表に明記）。
- ipad6 の両機は Touch ID 搭載機であり、「センサ不在」の先例にはならない。j171 sepOS が初期化時に mesa センサの存在確認をして失敗するかどうかは未確認で、実機でしか決着しない（同 L80–81）。
- 17.7 カーネルスタック（AppleSEPGenericTransfer／biometric 5 件）と 18.7.12 sepOS の世代不一致が SEP 初期化・Touch ID 非搭載環境での `biometrickitd`／`coreauthd`／Setup Assistant の挙動に与える影響は未確認。`docs/custom-sepos-prep.md` §4 は「stock sepOS がブートしても userland 側で躓く可能性は残る」と留保している。
- SEP 永続データの前方移行リスクは案 A と共通（同 §4・§6 B9）。
- いずれの案でも、実機での SEP ブート検証には sep_racer（v1.0.4 に固定）の入手が前提で、VM 内では決着しない（同 §6 B7・B8）。

### 7.3 整理の結論（選択はしない）

- 17.7 案は kernel との世代整合が取れる代わりに、18 userland 下での追加修正（ModuleACM／lockdownd／MessageProtection.plist）と、カスタム sepOS を選ぶ場合のビルドブロッカー（img4・lzvn・17.7 sep-firmware・鍵・オフセット裏付けなし）が付く。
- 18.7.12 j171 案は追加修正とカスタムビルドが不要な代わりに、17.7 カーネルスタックとの世代不一致と、sep_racer v1.0.4 との組み合わせ未検証・mesa 不在の先例なしという未確認点が残る。
- **どちらを選ぶかの判断はユーザーに委ねる。**

## 検証に使ったもの

- `build/scratch/prebuilt.im4p.decompressed`（51,085,312 B、SHA-256 `dd4a97d8…`）
- `build/kernelcache/kernelcache.decompressed`（48,562,204 B、ドナー）
- `build/scratch/verify_ids.py`（bundle ID 集合の検証）、自作のセグメント比較・`__PRELINK_INFO` パース・DT 突き合わせスクリプト（検証用、コミット対象外）
- `tools/legacy-kit/bin/linux/x86_64/img4tool`（im4p の構造確認）
- `llvm-objdump-23`（パッチ箇所の逆アセンブル）
- `refs/iphone-7-7p-ios-18/run.tool`（L13–14、L227–233、L1602、L2045–2060）、`refs/iphone-7-7p-ios-18/README.md`
- `data/DeviceTree.n112-ios18-draft-v4.json`（DT 突き合わせ）
- `build/rootfs/extracted/com.apple.DriverKit-AppleBCMWLAN.dext`（WiFi dext）
- `docs/kc-tool-equivalent.md`、`docs/kc-tool-investigation.md`、`docs/predevice-loose-ends.md`、`docs/fakefs-xystem-design.md`、`docs/15-files-report.md`
- `build/scratch/prebuilt-review-verification.md`（2026-12-29、Antigravity レビューの実ファイル検証結果。§1–§11）

---

## Antigravity review (2026-12-29)

Review run with `agy --dangerously-skip-permissions --mode plan --print` (full-access prompt: web search / GitHub precedent repos / Apple docs / ipsw.me allowed; anti-hallucination rules: evidence with file path + line or URL, unconfirmed items marked as such). Full raw output: `logs/agy-review-prebuilt-kernelcache.log` (16,802 B).

**Verdict: NEEDS FIXES.**

Findings verified by the operator against the actual files (confirmed):
- `kernelcache.im4p` is actually 23,563,877 B, SHA-256 `fe1e40896f1d7ed2de730927a4b8b26dddc3838aa2fecca5b68fe9f897745fc7` — the doc's L24 figure 23,561,877 B is wrong.
- Citation typos confirmed in the doc: L144 `docs/kc-tool-investigation.md` `§94` should be `L94`; L147 `docs/fakefs-xystem-design.md` `§52` should be `L52`.
- `run.tool` L1599–1602 wraps the **compressed** IM4P (`img4 -i "$kc_src" -M im4m -o preboot/.../kernelcachd`), not the decompressed Mach-O — the doc's staging instruction is wrong.
- `AppleSEPGenericTransfer` and `IOBiometricFamily` in the prebuilt's `__PRELINK_INFO` are `DTPlatformVersion 17.7` / `DTPlatformBuild 21H2` — i.e. 17.7 builds, contradicting the doc's "donor kernel + 13 injected kexts" framing and its L148 claim that SEP is unrelated to kernelcache choice. This interacts with the plan to try stock 18.7.12 `j171` sepOS first (`docs/custom-sepos-prep.md`).
- WiFi: the dext contains `AppleBCMWLANChipManagerPCIe43452` (confirmed) but there is **no** `fileValidation43452ImagesSHA_array` (confirmed: only 4350/4355/4357/4377/4378/4387/4388/4399), and the `wlan.factory` check string is present — `wlan.factory=1` is load-bearing.
- The doc's "ハプティクス（Taptic Engine）" label for `AppleTopCaseActuatorHIDDriver` is wrong: the project's own `docs/15-files-report.md` states N112 has no Taptic Engine (Haptics N/A).

Findings verified after the review (2026-12-29, `build/scratch/prebuilt-review-verification.md`):
- The exact 5-kext 17.7 replacement list — **VERIFIED** (all 5 are 17.7/21H2 in prebuilt; LoadAddrs in extra 0; §1.4). The review's "241 entries / 240 unique" claim is **REFUTED** (measured 241/241 prebuilt, 228/228 donor; `AppleUSBHostMergeProperties` appears once each).
- "extra 0 holds 18 kexts, not 13" — **VERIFIED** (13 injected + 5 SEP/biometric).
- The 9 shifted `CFBundleVersion` entries in §3.1 — **VERIFIED** with `DTPlatformVersion`/`DTPlatformBuild` (AD81006 640.8 16.6/20G69, CS42L71Audio 550.3 15.8/19H402, ChestnutDisplayPMU 1 16.6/20G64, HIDTransportUART 5100.32 15.8/19H402, MaggieARCAudio 550.3 15.8/19H402, PinotLCD 1.0.0 16.6/20G64, ProxDriver 19 16.6/20G67, SN2400Charger 1.0.1 15.8/19H402, VirtualMCA 1 15.8/19H402; 4 unchanged: IOBorealisOwl 200.5 17.7/21H442, C26Charger 1.0.1 16.6/20G67, CS35L26Amp 640.8 16.6/20G69, D2333PMU 1.0.1 15.8/19H402).
- The 3 `__PLK_TEXT_EXEC` patch identifications — **VERIFIED** (owners via inner Mach-O `__TEXT_EXEC`: AppleImage4 base `0x5a4d000` +0x13888, AppleARMPMU base `0x5e52000` +0x66f4, APFS base `0x665f000` +0x9289c; `mov x0, #0; ret` stubs; ARMPMU `bl` target is `__ZNK8OSObject6retainEv` by symbol-table exact match; APFS callers `0x66a782c`/`0x66f117c`/`0x66f1abc` all BL to the stubbed function; strings `is_arv_enabled`, `is_root_hash_authentication_required`, `Graft of an unsealed image` in APFS `__TEXT`). Caveat: no kext function symbols exist, so function-name-level proof is not possible — effect labels rest on owner + stub + strings + callers.
- The 35-byte `scratch+0x0` trampoline — **VERIFIED** (exactly 35 nonzero bytes, trampoline as reviewed: `adrp x0, 0x7ce0000; mov x1, #0x244; lsl #12; mov x2..x6, #0; bl 0x35b348; b 0x35b220`).
- The `__TEXT_EXEC` patch relabeling — **VERIFIED** in binary fact (51 B/9 runs; both `msr S3_4_C15_C2_2` NOPs preceded by C2_3/C2_4 writes; `0x35b1f4` 37 B replacement + `b scratch`; both `tbnz w0, #31` NOPs). The doc's old labels (nearest-symbol distances +0x2a6c / +0x2a20 / +0x1cce0) are **REFUTED** as distance artifacts.
- `AppleHIDTransportUART` personality — **VERIFIED** (no `IONameMatch`/`IOPropertyMatch`; `IOProviderClass IOSerialStreamSync` only). `AppleProxDriver` absent from N112 15.8.8 (212 entries) — **VERIFIED**. DT v4 0-hits for ad81006/c26/borealis/virtual-mca/cs42l71/cs35l26/maggie and their `audio-control,*` strings, plus baseband/topcase — **VERIFIED**.
- WiFi — **VERIFIED** (no `fileValidation43452ImagesSHA_array`; 8 others exist: 4350/4355/4357/4377/4378/4387/4388/4399; `wlan.factory` check string present; `ChipManagerPCIe43452` present, 14 hits).

Still UNVERIFIED (recorded as such, not as fact):
- CTRR/KTRR register names (the review itself had no primary source) and strict function-name identification (`bsd_arm64.c` / `arm_vm_init.c` / `OSPrelinkKextCount` — adrp-reference density is consistent but not proof).
- LZSS re-expansion of the im4p (not re-run; the decompressed file's hash matches the doc).
- `wlan.factory=1` being load-bearing at runtime (string presence confirmed, runtime bring-up not tested).
- The ARMPMU patch's runtime effect on D2333 PMU, and `probe()` runtime filtering for `AppleHIDTransportUART`.

Required fixes per the review: document the 17.7 biometric/SEP kexts and decide the sepOS pairing (17.7 vs 18.7.12 `j171`); replace §2.2 with the identified patch owners/effects; fix §2.1 patch labels and document the `scratch` trampoline; fix the §3.1 versions; correct §3.4 (`AppleHIDTransportUART`, `AppleProxDriver` absent from N112 15.8.8); update §5 (WiFi) with the `wlan.factory=1` note; fix the im4p size, staging input (compressed IM4P), and the `§94`/`§52` typos.

### Fixes applied (2026-12-29)

- im4p size L24 fixed to 23,563,877 B (SHA-256 `fe1e4089…` verified against the real file; `img4tool` reports payload size `0x01678e4b` = 23,563,851 B, i.e. file size minus the 26 B header — the hex figure in §1.3 was already correct as the payload size).
- Staging input fixed in §4/§6: the compressed IM4P (`kernelcache.im4p`) is wrapped, not the decompressed file (`run.tool` L1602, `default_kc` L227–233).
- Typos fixed: `§94` → `L94`, `§52` → `L52`.
- §1.4 added: the 5 SEP/biometric 17.7 kexts documented with LoadAddrs/ExecSizes; extra 0 = 18 kexts; the "241/240 unique" claim refuted (241/241, 228/228); donor DTPlatformVersion fields are empty strings.
- §2.2 replaced with the verified patch owners/effects (with the function-name caveat); §2.1 relabeled with verified disassembly (old nearest-symbol labels refuted); the 35-byte scratch trampoline documented.
- §3.1 versions fixed (9 shifts) with DTPlatformVersion/DTPlatformBuild added.
- §3.4 fixed: UART personality has no name/property match (probe() filtering unconfirmed); ProxDriver absent from N112 15.8.8; DT v4 0-hits documented.
- §5 WiFi: `fileValidation43452ImagesSHA_array` absent, `wlan.factory=1` load-bearing note added (runtime bring-up unconfirmed).
- TopCase: N112 has no Taptic Engine; the kext's N112 personality is Magic Trackpad 2 only — a complete non-issue, removed from the conclusion's deficiency list and from the later-graft list.
- sepOS: **NOT decided.** Both options are organized in §7 (17.7: kernel-generation match, costs ModuleACM/lockdownd/MessageProtection.plist fixes + custom-sepOS build blockers if j121-based; 18.7.12 stock j171: `custom-sepos-prep.md` first choice, no extra fixes or custom build, costs 17.7-kernel-stack generation mismatch + sep_racer v1.0.4 + 18.7.12 j171 combination unverified + no mesa-absent precedent). Both share the SEP persistent-data forward-migration risk (unverified, device-only). **The choice is the user's.**
- NOT done: LZSS re-expansion re-run; CTRR/KTRR primary-source check; direct function-name proof for the patched functions; runtime checks (WiFi bring-up, ARMPMU effect, UART probe()) — all device-only or pending primary sources.
