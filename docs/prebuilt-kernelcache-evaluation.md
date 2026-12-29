# prebuilt kernelcache の直接利用の評価

作成: 2026-12-28。対象: iPhone 7 iOS 18 プロジェクト（amy-and-nicole/iphone-7-7p-ios-18）の prebuilt kernelcache を、kctool で自作する代わりに N112 の起動用 kernelcache としてそのまま使う案。
評価のみ。kernelcache の改変・ブートイメージの生成は行っていない。デバイス作業なし。

## 結論

**ステージ 1（ヘッドレス SSH 起動の試行）には使用可。ただし不足あり。**

さらに言えば、現時点でブート可能な kernelcache はこれしかない。kctool は未解決 fixup が A で 102 件、B で 42 件残り、クリーンモードは出力拒否のため、ブート可能な kernelcache を作れていない。prebuilt は iPhone 7（同じ T8010/A10）で実際に起動している実績のあるファイルで、ドナーの iPad 7 18.7.12 カーネルそのものに 13 件の kext を注入したものだ。

不足は次の 3 点で、kctool 経由でも同じ不足が残る（prebuilt を使うことで増える不足はない）:

1. **不足 3 kext が無い**（AppleCS42L81Audio、AppleCS35L19Amp、AppleMultitouchSPIN102）— 音声入出力なし、タッチなし。別途調査中（`docs/missing-3-kexts-investigation.md` 参照）。
2. **AppleTopCaseActuatorHIDDriver が無い** — ハプティクス（Taptic Engine）なし。ステージ 1 では不要。
3. **カーネルテキストの 79 バイトのパッチが iPhone 7 でしか検証されていない** — 内容は SoC 共通のコード路径だが、N112 での検証はブート時のみ（§2 参照）。

## 1. prebuilt の確認

### 1.1 出所と基本情報

| 項目 | 値 |
|---|---|
| 配布物 | `refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p`（23,561,877 B） |
| 展開後 | `build/scratch/prebuilt.im4p.decompressed`、51,085,312 B、SHA-256 `dd4a97d811324d9ac65122cb52e310d58d85ec08474d05590d2275e876b16f07` |
| カーネル | Darwin Kernel Version 24.6.0: Tue Jul 21 20:48:55 PDT 2026; root:xnu-11417.140.69.706.66~1/RELEASE_ARM64_T8010 |
| kext 数 | **241 件**（ドナー 228 件＋注入 13 件、削除 0 件） |

ドナー（`build/kernelcache/kernelcache.decompressed`、48,562,204 B）のカーネルバージョン文字列と**完全一致**。bundle ID 集合も `stock + targets-13.txt == prebuilt` を独立検証済み（`build/scratch/verify_ids.py`、検証 A）。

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
| `__PRELINK_INFO` | 差分あり（想定内） | 注入 13 件分のエントリ追加＋後方への移動 |
| `extra 0`（2,375,680 B）、`scratch`（16,384 B） | prebuilt のみ | 注入 13 件のコード・データの配置先（`docs/kc-tool-equivalent.md` の設計通り） |

### 2.1 カーネル `__TEXT_EXEC` の 9 箇所のパッチ（計 51 バイト）

`llvm-objdump-23` でドナー（thin 抽出）と prebuilt を突き合わせた:

| VA | 内容（ドナー → prebuilt） |
|---|---|
| `0xfffffff0071e0468`（3 B） | `msr S3_4_C15_C2_2, x17` → `nop`。初期ブート時の CPU 初期化コード（直後に `MPIDR_EL1` 読み取り）。システムレジスタ書き込みの無効化 |
| `0xfffffff0073559e0`（3 B） | `_pmap_lookup_in_static_trust_cache` 付近。TLB 無効化＋トラストキャッシュ参照の領域 |
| `0xfffffff00735b1f4`–`0xfffffff00735b212`（4＋16＋1＋2＋14 B） | `_ml_get_wake_timebase` 付近。ドナーは console-ops 経由の呼び出し列、prebuilt は直接呼び出し（`adrp x0, 0xfffffff007f24000; mov x1, #0x4000; ...; bl`）に置換 |
| `0xfffffff0077faf8c`（4 B）、`0xfffffff0077fafc8`（4 B） | `OSIterator::operator delete` 付近の C++ コード |

いずれも SoC 共通のカーネルコード路径で、iPhone 7 固有のハードウェア（ボード ID、デバイス固有アドレス等）への言及はない。T8010 は N112 と同じ SoC だ。ただし N112 での検証実績はなく、真の確認はブート時のみ。

### 2.2 `__PLK_TEXT_EXEC` の 3 箇所のパッチ（計 28 バイト）

| VA | 内容（ドナー → prebuilt） |
|---|---|
| `0xfffffff005a60888`（8 B） | `sub sp, sp, #...; stp ...` → `mov x0, #0; ret`。関数を `return 0` にスタブ化 |
| `0xfffffff005e586f4`（12 B） | `ldr x8, ...; ldr ...` → 別命令列に置換 |
| `0xfffffff0066f189c`（8 B） | `...; stp ...` → `mov x0, #0; ret`。関数を `return 0` にスタブ化 |

属する kext の特定はできなかった。`__PRELINK_INFO` の `_PrelinkExecutableLoadAddr` は `__PLK_TEXT_EXEC` の VA とは別アドレス空間（241 件のパースで確認。APFS の LoadAddr は `0xfffffff0055487c0` だが graft アンカーは `0xfffffff0066a78ac` にある）のため、VA→kext の対応付けが取れない。残る未確認事項として記録する。

### 2.3 KPF graft アンカーは同一

`docs/predevice-loose-ends.md` の静的照合で確認した 2 箇所は、prebuilt でも 16 バイト単位で完全一致した:

- `apfs_graft_new`: VA `0xfffffff0066a78ac`（`__PLK_TEXT_EXEC` 内）
- `handle_fsioc_graft_new`: VA `0xfffffff006709244`（同）

`__PRELINK_TEXT`（APFS kext のコードを含む）はセグメント全体がバイト一致しているため、KPF graft パターンの静的照合結果は prebuilt にそのまま移行する。真の確認はブート時のみ、という留保も同じだ。

## 3. kext 集合の比較（N112 の要否）

### 3.1 注入 13 件の在否とバージョン（prebuilt の `__PRELINK_INFO` から実測）

| Bundle ID | バージョン | N112 の 10 件に含まれるか |
|---|---|---|
| `com.apple.audio.IOBorealisOwl` | 200.5 | ○ |
| `com.apple.driver.AppleAD81006` | 19 | ○ |
| `com.apple.driver.AppleC26Charger` | 1.0.1 | ○ |
| `com.apple.driver.AppleCS35L26Amp` | 640.8 | ×（iPhone 7 用） |
| `com.apple.driver.AppleCS42L71Audio` | 200.5 | ×（iPhone 7 用） |
| `com.apple.driver.AppleChestnutDisplayPMU` | 1.0.0 | ○ |
| `com.apple.driver.AppleD2333PMU` | 1.0.1 | ○ |
| `com.apple.driver.AppleHIDTransportUART` | 1 | ×（iPhone 7 用） |
| `com.apple.driver.AppleMaggieARCAudio` | 1 | ×（iPhone 7 用） |
| `com.apple.driver.ApplePinotLCD` | 640.8 | ○ |
| `com.apple.driver.AppleProxDriver` | 1.0.1 | ○ |
| `com.apple.driver.AppleSN2400Charger` | 5100.32 | ○ |
| `com.apple.driver.AppleVirtualMCA` | 550.3 | ○ |

### 3.2 N112 の 10 件のうち prebuilt にあるもの：9/10

不足は `com.apple.driver.AppleTopCaseActuatorHIDDriver`（ハプティクス）のみ。DT に `topcase` の記述はなく、ステージ 1（SSH 起動）では不要。後段でハプティクスが必要になれば、prebuilt をベースに kctool で 1 件だけ graft する方が、10 件を一から graft するより fixup 負荷は小さい。

### 3.3 不足 3 kext：prebuilt にも無い（想定通り）

`AppleCS42L81Audio`、`AppleCS35L19Amp`、`AppleMultitouchSPIN102` は prebuilt に存在しない。供給源の調査は別タスク（`docs/missing-3-kexts-investigation.md`）。なお、ドナーの stock 228 件には `AppleCS42L83Audio`（1.0.0）と `AppleCS46L10Audio`（5.0.0）が含まれているが、N112 の CS42L81/CS35L19 とは別チップで代用にはならない。

### 3.4 iPhone 7 専用の 4 件は N112 では起動しない（実測）

各 kext の `IOKitPersonalities`（`__PRELINK_INFO` から抽出）と N112 DT v4（`data/DeviceTree.n112-ios18-draft-v4.json`）を突き合わせた:

| kext | マッチ条件（IONameMatch / provider） | N112 DT の対応ノード | 結果 |
|---|---|---|---|
| `AppleCS42L71Audio` | `audio-control,cs42l71`、provider `AppleARMSPIDevice` | `spi1/audio-codec` は `audio-control,cs42l81`。`cs42l71` は DT 全体に 0 件 | **マッチせず、起動しない** |
| `AppleCS35L26Amp` | `audio-control,cs35l26`、provider `AppleARMIICDevice` | `i2c2/audio-speaker` は `audio-control,cs35l19`。`cs35l26` は DT 全体に 0 件 | **マッチせず、起動しない** |
| `AppleMaggieARCAudio` | `audio-control,maggie-arc`、provider `AppleARMSPIDevice` | `maggie` は DT 全体に 0 件 | **マッチせず、起動しない** |
| `AppleHIDTransportUART` | provider `IOSerialStreamSync`（UART 上の HID トランスポート） | UART ノードは uart0（debug-console）、uart1（bluetooth）、uart4（wlan）、uart5（gas-gauge）、uart6（iap）のみ。HID over UART の nub を出すノードはない | **マッチせず、起動しない** |

`IONameMatch` は完全一致の名前マッチのため、`cs42l71` が `cs42l81` のノードに誤って attach することはない。`mca0`/`mca2` の `audio-data,cs42l81`／`audio-data,cs35l19`（データ路径ノード）も、名前が違うため対象外だ。

補足：`uart4/wlan` ノードのプロパティ `audio-protection-driver = AppleCS42L81Audio` は文字列プロパティで、ドライバのマッチ条件ではない。不足 3 kext が無くてもブートを妨げない。

### 3.5 ベースバンド系 kext について

stock 228 件には `AppleBasebandD101`、`AppleBasebandPCI`、`AppleBasebandPCIICEControl`、`AppleBasebandPCIICEPDP` が含まれている（iPad 7 の kernelcache にもともと入っている）。N112 DT には `baseband`／`commcenter` の記述が一切ないため、これらも起動しない。ドナーと同じ挙動で、prebuilt 固有の問題ではない。

## 4. ブートチェーンとの適合性

- **KPF**: 自前ビルドの KPF は `iPod9,1` 対応パッチ済みで、ゲートは Darwin メジャー 24 とモデル名を判定する（`docs/kc-tool-investigation.md` §94）。prebuilt は Darwin 24.6.0 で、モデル名は DT 由来で N112 DT は `iPod9,1`／`N112AP` を維持しているため、ゲートは通る。KPF のパッチ対象パターンは §2.3 の通り prebuilt と同一だ。
- **LLB**: iBoot64Patcher／iBootPatch2 の適用対象は N112 の LLB で、kernelcache の選択と無関係。
- **PongoOS／jbinit**: ビルド済みで、kernelcache の中身に依存しない。
- **ステージング**: 現行の runbook／`scripts/stage_xystem.sh` は、入力として**純正ドナー**の `kernelcache.release.ipad7c` を自機 IM4M で包んで `kernelcachd` にする前提になっている（`docs/fakefs-xystem-design.md` §52、`docs/xystem-build-runbook.md` L190、stage_xystem.sh の MANIFEST）。つまり現行計画のステージングは、注入 kext の無い stock カーネルを置く設計で、prebuilt への差し替えは「入力ファイルを prebuilt の展開物に変えるだけ」で済む。サイズやシンボルを前提とした処理はチェーン内にない。prebuilt 展開物（51,085,312 B）は iPhone 7 プロジェクトが同じブート経路で実際に配布・起動しているサイズだ。
- **SEP**: stock 228 件に SEP 系 kext は含まれており、sepOS は別途 stock j171 を試す方針（`docs/custom-sepos-prep.md`）で、kernelcache の選択と無関係。

## 5. WiFi：prebuilt を使っても変わらない

- WiFi ドライバは DriverKit dext（`com.apple.DriverKit-AppleBCMWLAN.dext`）で rootfs 側にあり、kernelcache の選択と無関係。カーネル側の WLAN 関連は `__PRELINK_TEXT` 内で、ドナーと prebuilt でバイト一致している。
- dext バイナリのシンボルを確認した結果、**BCM4345 用のチップマネージャが 18 の dext に入っている**：`AppleBCMWLANChipManagerPCIe43452` と `AppleBCMWLANChipManagerPCIe4355` の両方が存在し、`kBCOM43452ChipOTP`／`kBCOM43452ChipCores`／`kBCOM43452ChipUserOTP`、`isValid5GHzRx4345Calibration` もある。Super VL レビューで未確認とされた「18 の dext が BCM4345 を認識するか」は、コード面では肯定できる。
- ただし dext の `Firmware/` に入っているのは `C-4355__s-C1`（ドナーの BCM4355 用）のみで、BCM4345 用ファームウェアは別途供給が必要だ。15-files 抽出で `baccus-2.trx`／`.clmb`／`.txcb` と `.txt` 2 件は取得済み。`baccus-2-PlatformConfig.plist` の dext 内配置は未決定のまま（`docs/15-files-report.md`）。
- 結論：WiFi は prebuilt 採用の賛否どちらの理由にもならない。kctool 経由でも同じ dext・同じファームウェア問題が残る。

## 6. まだ必要なもの（prebuilt を使う場合）

- **実機由来の IM4M（G-5）**：prebuilt 展開物を包んで `kernelcachd` にするため。現行計画と同じ。
- **sep_racer**（ユーザーの PC 経由）、**G-2**（署名の直前再確認）、**G-4**（バックアップ）、**G-6**（空き 20GB 以上）、**RD17 分割の実機実行**（`bk_files` 事前カウントを含む）。いずれも kernelcache の選択と無関係。
- **Xystem の再ステージング**：DT を v4 にする件（既知）とあわせて、kernelcache の入力を stock ドナーから prebuilt 展開物に変える。`scripts/stage_xystem.sh` の該当箇所を更新すること。
- **不足 3 kext と TopCase の後段対応**：ステージ 1 では不要。後段では prebuilt をベースに kctool で残り 4 件だけ graft するのが、10 件を一から graft するより fixup 負荷が小さい見込み。ただし kctool の fixup 問題そのものは残る。
- **thermal UPO 値の決定**、**Wi-Fi PlatformConfig の配置決定**、**sep-firmware の抽出**（VM 側の小作業、既知）。
- **79 バイトのパッチの N112 での検証**：ブート時のみ確認可能。起動しない場合の切り分け項目として記録しておくこと。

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

Findings NOT independently re-verified by the operator (recorded as unconfirmed, not as fact):
- The exact 5-kext 17.7 replacement list (only 2 of the 5 platform versions confirmed by the operator's extraction; `AppleBiometricSensor`/`AppleBiometricServices`/`AppleMesaSEPDriver` platform versions not extracted).
- "extra 0 holds 18 kexts, not 13".
- The 9 shifted `CFBundleVersion` entries in §3.1: the operator's regex extraction over the raw `__PRELINK_INFO` segment agreed with the doc's versions for 10 entries, but that extraction is unreliable (871 hits including duplicates and trailing data), so the review's claim is neither confirmed nor refuted by the operator's check.
- The 3 `__PLK_TEXT_EXEC` patch identifications (`AppleImage4` trust-eval bypass, `AppleARMPMU` NULL-guarded `retain()`, `APFS` ARV/root-hash disable), the 35-byte `scratch+0x0` trampoline, and the `__TEXT_EXEC` patch relabeling (CTRR/KTRR lock disable, `arm_vm_init.c`, `OSPrelinkKextCount`) — not re-disassembled by the operator.
- `AppleHIDTransportUART` personality details (no `IONameMatch`/`IOPropertyMatch`).

Required fixes per the review: document the 17.7 biometric/SEP kexts and decide the sepOS pairing (17.7 vs 18.7.12 `j171`); replace §2.2 with the identified patch owners/effects; fix §2.1 patch labels and document the `scratch` trampoline; fix the §3.1 versions; correct §3.4 (`AppleHIDTransportUART`, `AppleProxDriver` absent from N112 15.8.8); update §5 (WiFi) with the `wlan.factory=1` note; fix the im4p size, staging input (compressed IM4P), and the `§94`/`§52` typos.
