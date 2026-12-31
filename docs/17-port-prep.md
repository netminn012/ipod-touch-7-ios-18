# iOS 17 ポート準備 (iPod touch 7, N112AP)

作成: 2026-12-29。決定: 2026-12-29 14:15 JST、ユーザー決定でターゲットを iOS 18 から iOS 17 に下げる。18 の作業は残し、17 用の準備を新規に進める。作業ディレクトリは `~/workspace/ipod-touch7-ios18-port`、VM-only、実機作業なし。17 用成果物は `build/17/` 以下など 18 と分離したパスに置く。18 の成果物は削除・上書きしない。

事実のみを記録する。事実の主張はすべて実ファイル（パス＋行番号）または URL の根拠付き。未確認は「未検証」と明記。

## 0. ドナーの 17 バージョン確定

- ドナーは iPad 7 (J171AP, iPad7,11/12)。iPad 7 の 17.7.x は **iPadOS 17.7 (21H16)** が最終・唯一の 17.7.x。iPadOS 17.7.11 (21H461) は iPad 7 には存在しない（17.7.x の継続は iPad 6 / iPad Pro 10.5 / iPad Pro 12.9 2nd gen のみ）。
  - 根拠: https://ipsw.me/install/iPad7,11/21H16/ （iPad_10.2_17.7_21H16_Restore.ipsw、SHA-256 `16381681602fb60e9b664a9b03c91050c1e9033eaf066323ac0edac2393ee983`、SHA-1 `e175441b34952a24219d1df5d7cda7aa4fd86f17`、サイズ 6.86 GB / 6,859,455,047 B）。同ページの iPad 7 ファームウェア一覧に 17.7.11 は無い。
  - 参考: https://en.wikipedia.org/wiki/IOS_17 （17.7.11 は iPad 6 系向けの継続リリース）。

## 1. ドナー IPSW 取得

- 対象: iPadOS 17.7 (21H16)、iPad 7 (iPad7,11)。
- URL: https://updates.cdn-apple.com/2024FallFCS/fullrestores/062-78914/A081E8C4-D00A-4FC5-A650-A42EA1726236/iPad_10.2_17.7_21H16_Restore.ipsw（`refs/iphone-7-7p-ios-18/run.tool` の `ipsw_17` と同一。`docs/dt-add-port.md` L57 も同 URL を挙げている）。
- 保存先: `build/17/iPad_10.2_17.7_21H16_Restore.ipsw`（18 と分離）。
- 取得方法: `curl -sS --retry 3 --retry-all-errors -C -`（レジューム可）。`scripts/ipsw_partial.py` による HTTP Range での中央ディレクトリ取得で 57 エントリを確認済み（`build/17/ipsw17-entries.log`）。rootfs dmg は `044-17597-018.dmg`（method 0 = stored、5,148,839,764 B）、`sep-firmware.j171.RELEASE.im4p`（1,360,797 B、圧縮）も IPSW 内に存在（同ログ）。
- ipsw.me 公表 SHA-256: `16381681602fb60e9b664a9b03c91050c1e9033eaf066323ac0edac2393ee983`（§0 の URL）。
- **照合結果: 一致。** ダウンロード完了 2026-12-29 06:12 UTC（15:12 JST）。実測サイズ 6,859,455,047 B、SHA-256 `16381681602fb60e9b664a9b03c91050c1e9033eaf066323ac0edac2393ee983`（`build/17/ipsw17-sha256.txt`）。ipsw.me 公表値と完全一致。

## 2. 17 ドナー kernelcache 調査

- 抽出: IPSW 内の `kernelcache.release.ipad7c`（15,893,152 B IM4P、SHA-256 `2c395d03d21129d79f4ad9648fe30b1dd8fc62b17f180b79976604102a4678ba`）を `build/17/kernelcache.release.ipad7c` に保存。`tools/ipsw-tool/ipsw kernel dec` で展開し `build/17/kernelcache.decompressed.bin`（thin Mach-O、45,301,760 B、SHA-256 `f7d1952c7a21633d212eccf288e77444fff0cc86976db5de292f6819c2ffa1b2`）を得た（`build/17/extract17.log`、`build/17/fetch17.log`）。
  - 注意: 既存の ipad7-177 抽出（`build/scratch/kext3-candidates/ipad7-177/kernelcache.decompressed`、45,301,788 B、SHA `025f8b73…`）は 28 バイトの FAT ヘッダ付きで、ヘッダ除去後は本ファイルとバイト一致する。
- カーネルバージョン文字列（両ファイルから直接確認）: `Darwin Kernel Version 23.6.0: Thu Aug  1 00:13:36 PDT 2024; root:xnu-10063.142.1.700.5~1/RELEASE_ARM64_T8010`。
- **kext 件数: 227 件**（`build/17/logs/kernelcache17-kexts.log`、227 行）。kc17 の 243 件は別計量（17 ドナー 227 + 注入 16。§3.1 参照）。
- display ドライバ文字列（17 kernelcache 内）: `pinot` 0 件、`chestnut` 0 件、`AppleSynopsysMIPIDSI` 52 件、`AppleLMBacklight` 9 件。18 ドナーと同一傾向（`build/17/logs/kernelcache17-kexts.log` ほか、調査スクリプト `compare17.py`）。**結論: 17 でも display は headless SSH のみが現実的。**
- WiFi chip manager 文字列（17 kernelcache 内）: `AppleBCMWLANChipManagerPCIe43452` / `BCM4345` ともに 0 件。18 ドナー kernelcache でも 0 件。BCM4345 の確認は kernelcache ではなく rootfs 側の dext で行う（§2.1）。
- N112 に必要な 10 件の kext（`docs/prebuilt-kernelcache-evaluation.md` §3 の一覧）が 17 ドナーにあるか: **1/10**（`AppleTopCaseActuatorHIDDriver` のみ。`build/17/logs/kext-compare.log`「N112 必要 10 件」節）。

### 2.1 17 rootfs WiFi dext（BCM4345）

- 展開方法: IPSW から `044-17597-018.dmg`（5,148,839,764 B、method 0 = stored）を `build/17/044-17597-018.dmg` に展開。`tools/dmg-extract/dmg-extract <dmg> Apple_APFS <out>` で Apple_APFS パーティション（3,858 チャンク）を `build/17/root17.dmg`（5,999,951,872 B、SHA-256 `68a60552dfcf889aed23c6d89177f9f2f8a2530004d25d25c85ecf5b33fbfc47`、NXSB はオフセット 32、`file` 判定 APFS blocksize 4096）に展開（ログ `build/17/logs/dmg-extract17.log`）。`tools/apfs-extract/apfs-extract` で `/System/Library/DriverExtensions/com.apple.DriverKit-AppleBCMWLAN.dext` を `build/17/rootfs17-extracted/` に抽出。
- dext バイナリ（`build/17/rootfs17-extracted/com.apple.DriverKit-AppleBCMWLAN.dext/com.apple.DriverKit-AppleBCMWLAN`、4,324,736 B）の `strings` 検査結果:
  - `AppleBCMWLANChipManagerPCIe43452`: **14 件**（18 dext と同数。BCM4345 chip manager はコードレベルで存在する。18 側 14 件／17 側 14 件の実測は `build/17/logs/dext18-vs-17-bcmwlan-strings.log`）。
  - `fileValidation43452ImagesSHA_array`: **0 件**（18 dext と同じく無し。`wlan.factory=1` が load-bearing とみられる。`docs/prebuilt-kernelcache-evaluation.md` §5 と同じ結論。18 側 0 件／17 側 0 件の実測は同ログ）。
  - `wlan.factory`: **2 件**（18 dext と同数。18 側 2 件／17 側 2 件の実測は同ログ）。
  - `BCM4345`（素の文字列）: 0 件。chip manager クラス名は `AppleBCMWLANChipManagerPCIe43452`（8 件がクラス名そのもの、残りはメソッド名等の接頭辞）。
- `Firmware/` 配下は `C-4355__s-C1`（ruddera、iPad 7 の BCM4355）のみ。18 dext と同じ。**BCM4345 ファームウェアは 17 dext には無く、15-files（baccus-2、C-43452__s-A3）からの供給が必要。**18 と同じ。
- `PlatformConfig/iOS/` には `ruddera-PlatformConfig.plist` と `rudderb-PlatformConfig.plist` がある。baccus-2 用 PlatformConfig の配置は**決定済み（2026-12-30）**：15 の `baccus-2-PlatformConfig.plist` を同名のまま dext の `PlatformConfig/iOS/` へ入れる（`docs/15-files-report.md` §4 項番 2。17 dext バイナリの逆アセンブルで裏付け済み）。
- **結論: 17 の WiFi dext は 18 と同じ状態。** BCM4345 の認識はコードレベルで肯定、ファームウェア供給と `wlan.factory=1` が引き続き前提。WiFi 経由 SSH の可否はデバイスのみで確認可能。

### 2.2 17 ドナー vs 18 ドナー差分

| 項目 | 17 ドナー (21H16) | 18 ドナー (18.7.12) |
|---|---|---|
| Darwin / xnu | 23.6.0 / xnu-10063.142.1.700.5 | 24.6.0 |
| kext 件数 | 227 | 228 |
| 17 のみ | `AppleTopCaseActuatorHIDDriver` | — |
| 18 のみ | — | `ApplePIODMA`、`IOGameControllerFamily` |
| バージョンが異なる kext | 22 件（`com.apple.kpi.bsd` 23.6.0 vs 24.6.0、`com.apple.filesystems.apfs` 2236.140.6 vs 2332.140.13 ほか） | 同左 |
| display 文字列 | pinot 0 / chestnut 0 / MIPI DSI 52 / LMBacklight 9 | 同傾向（pinot 0 / chestnut 0） |
| N112 10 件の有無 | 1/10（TopCase のみ） | 0/10 |

根拠: `build/17/logs/kext-compare.log`（17 donor 227、18 donor 228、kc17 243、17 only / 18 only の一覧、バージョン違い 22 件の一覧）、`build/17/logs/kernelcache17-kexts.log`、`build/17/logs/kernelcache18-kexts.log`。

## 3. kc17 評価（17 の「prebuilt」候補）

対象: `build/scratch/kc17.im4p.decompressed`（47,792,128 B）。iPhone 7 17 ポートの kernelcache。評価基準は 18 の prebuilt 評価（`docs/prebuilt-kernelcache-evaluation.md`）と同じ。評価スクリプト `eval_kc17.py`、出力 `build/17/logs/kc17-eval.txt`（5,093 B）。

### 3.1 結論

**USABLE — 17 トラックの stage-1 SSH ブート用 kernelcache として使える。ただし 18 prebuilt と同じく、ブートチェーンの外部前提（実機 IM4M、sep_racer、RD17 分割、WiFi dext/ファームウェア）が揃うことが条件。ハンドセットとして使える状態ではない。**

根拠の要点:
- カーネルバージョン文字列が 17 ドナーと完全一致（Darwin 23.6.0、xnu-10063.142.1.700.5。両ファイルから直接確認）。
- **243 kexts = 17 ドナー 227 + 注入 16、削除 0**（`build/17/logs/kc17-eval.txt`、「bundle IDs: donor=227 kc17=243」）。
- 注入 16 件（`build/17/logs/kc17-eval.txt`）: `IOBorealisOwl`、`AD81006`、`C26Charger`、`ChestnutDisplayPMU`、`D2333PMU`、`PinotLCD`、`SN2400Charger`、`VirtualMCA`、`ProxDriver`（N112 用 9 件）＋ `CS42L71Audio`、`CS35L26Amp`、`MaggieARCAudio`、`HIDTransportUART`（iPhone 7 専用 4 件）＋ `AppleBasebandN71`、`AppleBasebandPCIMAVControl`、`AppleBasebandPCIMAVPDP`（ベースバンド 3 件）。
- セグメント差分（ドナー vs kc17、`build/17/logs/kc17-eval.txt`）: 14 セグメントがバイト一致。差分は `__TEXT` 60 バイト/27 ラン、`__TEXT_EXEC` 51 バイト/9 ラン、`__PLK_TEXT_EXEC` 28 バイト/3 ラン、`__PRELINK_INFO` サイズ差（3,096,576 → 3,407,872 B）、および kc17 のみに `extra 0`（2,162,688 B、vm 0xfffffff007c2c000）と `scratch`（16,384 B）。18 prebuilt と同じパッチ形状（`__TEXT_EXEC` 51 バイト/9 ラン、`__PLK_TEXT_EXEC` 28 バイト/3 ランは 18 prebuilt と同一数量。`docs/prebuilt-kernelcache-evaluation.md` §2.1/§2.2）。
  - 注: `eval_kc17.py` L134 はラン一覧を `runs[:12]` で切り捨てて表示する。`__TEXT` の「60 バイト/27 ラン」は表示上 12 ラン（25 バイト分）しか出ないが、実ファイルの再計算で 27 ラン/60 バイトを確認済み（表示の切り捨てでありデータの誤りではない）。
- サイズ差の検算: 47,792,128 − 45,301,760 = 2,490,368 = (`extra 0` 2,162,688 + `scratch` 16,384) + `__PRELINK_INFO` 差分 311,296。一致。

### 3.2 SEP / biometric スタック

7 件すべてが **17.7 ネイティブで、ドナーと kc17 で CFBundleVersion・DTPlatformVersion・DTPlatformBuild・LoadAddr・ExecSize が完全一致**（`build/17/logs/kc17-eval.txt`「SEP / biometric kext versions」節）:

| kext | CFBundleVersion | DTPlatformVersion / Build | LoadAddr | ExecSize |
|---|---|---|---|---|
| AppleBiometricSensor | 2 | 17.7 / 21H2 | 0xfffffff0054fad00 | 44293 |
| AppleBiometricServices | 1 | 17.7 / 21H2 | 0xfffffff0059d6440 | 3366 |
| AppleMesaSEPDriver | 100.99 | 17.7 / 21H2 | 0xfffffff00572c700 | 28907 |
| AppleSEPGenericTransfer | 1 | 17.7 / 21H2 | 0xfffffff005728040 | 4712 |
| IOBiometricFamily | 1 | 17.7 / 21H2 | 0xfffffff0057292c0 | 13336 |
| AppleSEPManager | 1.0.1 | 17.7 / 21H2 | 0xfffffff005605cc0 | 88992 |
| AppleSEPKeyStore | 2 | 17.7 / 21H2 | 0xfffffff0056b6a40 | 18788 |

18 prebuilt では 5 件の SEP/biometric kext が 17.7（21H2）置き換えで 18.7.12 カーネル内に混ざっていた（`docs/prebuilt-kernelcache-evaluation.md` §1.4、Antigravity review 2026-12-29）。**17 トラックではこのカーネル/sepOS 世代ミスマッチが存在しない。** ただし実機側の SEP 互換性（sepOS ファームウェア版、IM4M、sep_racer の要否）は未検証（デバイスのみで確認可能）。

### 3.3 N112 10 件の kext（kc17 内）

**10/10 存在。** 9 件が注入、1 件（TopCase）はドナー由来の plist-only エントリ（`build/17/logs/kc17-eval.txt`「N112 10 kext versions in kc17」節）:

| kext | CFBundleVersion | DTPlatformVersion / Build | LoadAddr |
|---|---|---|---|
| IOBorealisOwl (`com.apple.audio.IOBorealisOwl`) | 200.5 | 17.7 / 21H2 | 0xfffffff007d5fac0 |
| AD81006 | 640.8 | 16.6 / 20G69 | 0xfffffff007d059c0 |
| C26Charger | 1.0.1 | 16.6 / 20G67 | 0xfffffff007d36a00 |
| ChestnutDisplayPMU | 1 | 16.6 / 20G64 | 0xfffffff007cc6a00 |
| D2333PMU | 1.0.1 | 15.8 / 19H402 | 0xfffffff007c2fa80 |
| PinotLCD | 1.0.0 | 16.6 / 20G64 | 0xfffffff007cd7e40 |
| SN2400Charger | 1.0.1 | 15.8 / 19H402 | 0xfffffff007c49c80 |
| VirtualMCA | 1 | 15.8 / 19H402 | 0xfffffff007c61b00 |
| ProxDriver | 19 | 16.6 / 20G67 | 0xfffffff007d17b00 |
| TopCaseActuatorHIDDriver | 7150.1 | 17.7 / 21H2 | なし（plist-only） |

- 注: `build/17/logs/kext-compare.log` の「N112 必要 10 件」節は `IOBorealisOwl` を kc17=ABSENT と表示するが、これは `compare17.py` の短名照合の誤り。`build/17/logs/kc17-kexts.log` に `0xfffffff007d5fac0: com.apple.audio.IOBorealisOwl (200.5)` があり、注入リストにも `com.apple.audio.IOBorealisOwl` が含まれる（`build/17/logs/kc17-eval.txt`）。10/10 が正しい。
- N112 10 件のプラットフォームビルドは混合（15.8/19H402、16.6/20Gxx、17.7/21H2）。18 prebuilt と同じパターン。

### 3.4 iPhone 7 専用 4 件とベースバンド 3 件

- iPhone 7 専用 4 件（`CS42L71Audio` 550.3、`CS35L26Amp` 640.8、`MaggieARCAudio` 550.3、`HIDTransportUART` 5100.32）が kc17 に存在する（`build/17/logs/kc17-eval.txt`）。18 評価と同じ論理で N112 では起動しない見込み（IONameMatch が要求する DT ノードが N112 DT に無い。`docs/prebuilt-kernelcache-evaluation.md` §3.3）。17 トラックでの直接の起動確認は未検証（デバイスのみ）。
- ベースバンド 3 件（`AppleBasebandN71`、`AppleBasebandPCIMAVControl`、`AppleBasebandPCIMAVPDP`）は kc17 に存在し、18 prebuilt には存在しない（`build/scratch/prebuilt.im4p.decompressed` での `strings` 検索で `AppleBasebandN71` 0 件、`AppleBasebandPCIMAV` 0 件。kc17 では `AppleBasebandN71` 7 件）。N112 にはモデムが無くベースバンド用 DT ノードも無いため、IOKit のマッチ/スタート経路が呼ばれず不活性とみられる（18 評価の stock ベースバンド kext と同じ論理）。N112 のブート評価は変わらない。ベースバンド DT ノードを移植する計画は無い。

### 3.5 不足しているもの（kc17 を使う場合）

- 3 件の不足 kext（`AppleCS42L81Audio`、`AppleCS35L19Amp`、`AppleMultitouchSPIN102`）は kc17 にも無い（`strings` 検索で各 0 件、`build/17/logs/kc17-kexts.log` にも無し。`docs/missing-3-kexts-investigation.md` 参照）。stage-1（headless SSH）には不要。ハンドセット化には必要。
- display: pinot/chestnut が 17 ドナー・kc17 ともに無い（§2）。headless のみ。
- KPF graft 静的マッチ: 17 ドナーで `apfs_graft_new` が VA 0xfffffff0066c49ec に 1 件、`handle_fsioc_graft_new` が VA 0xfffffff006721bdc に 1 件（コールバック通過）。両アンカー領域は kc17 でバイト一致し、3 か所の `__PLK_TEXT_EXEC` 差分ランの外にある（`build/17/kpf_graft_check17.py`）。静的確認のみ。真の確認はブート時のみ。
  - 注: 同スクリプトは「kernel version string: NOT FOUND」と表示するが、これはスクリプトが "Darwin Kernel Version 24" をハードコード検索するためで、17 カーネル（23.6.0）では想定内の表示。問題ではない。
- その他、ブート試行までに必要なもの（kc17 自体の問題ではない）: 実機 IM4M（G-5、ダミー apticket との交換が必須）、sep_racer（ユーザーの PC 経由）、RD17 分割の実行、WiFi dext/ファームウェア（§2.1、未検証）、Xystem の 17 用再ステージ（§4.1 参照）、ゲート G-2/G-4/G-6。

### 3.6 DeepSeek による独立評価

- 実施: 2026-12-29、モデル `deepseek/deepseek-v4.1-flash-1214`（OpenRouter 経由、直接ランナー `~/workspace/run-openrouter-review.py`、max_tokens 16000）。費用 **$0.00168**（prompt 3,528 トークン、completion 9,597 トークン、うち reasoning 5,836）。レビュー全文: `~/workspace/ipod18-review-deepseek-kc17.md`（JSON 原本 `~/workspace/ipod18-review-deepseek-kc17.json`）。プロンプト: `logs/ds-review-prompt-kc17.md`。
- DeepSeek の結論: **USABLE**（stage-1 SSH ブート用、18 prebuilt と同じ根拠。ブートチェーンの外部前提のみが条件）。算術の検算（243 = 227 + 16、サイズ差 2,490,368 の内訳、`__PLK_TEXT_EXEC` 28 バイト/3 ラン、`__TEXT_EXEC` 51 バイト/9 ラン）はすべて一致。
- DeepSeek の指摘と Muse による検証結果:
  1. `__TEXT` の「60 バイト/27 ラン」に対し表示ラン一覧が 12 ラン/25 バイト分で不一致に見える → **表示の切り捨てと確認**。`eval_kc17.py` L134 が `runs[:12]` で表示を切っている。実ファイルの再計算で 27 ラン/60 バイトを確認済み。データの誤りではない。
  2. カーネルバージョン文字列の同一性 → **Muse が両ファイルから直接確認**（§3.1）。
  3. 3 件の不足 kext が kc17 に無いこと → **Muse が `strings` と `kc17-kexts.log` で確認**（各 0 件）。
  4. ベースバンド 3 件が 18 prebuilt に無いこと → **Muse が `build/scratch/prebuilt.im4p.decompressed` の `strings` で確認**（0 件）。
  5. 17 vs 18 ドナーの差分（TopCase のみ / PIODMA・IOGameControllerFamily / 22 件のバージョン違い）→ **Muse が `build/17/logs/kext-compare.log` で確認**。
  6. DeepSeek は Web/GitHub をフェッチできない環境でレビューしたため、GitHub 前例リポジトリの lineage 主張や Apple ドキュメント引用は「未検証」と自己申告している。レビュー内の未検証マークはそのまま扱うこと。

## 4. DT v3-17 作成

- ベース: DT v2（`build/devicetree/DeviceTree.n112-ios18-draft.bin`、137,032 B、SHA-256 `5cdc9d6c0e79da92823de47b9f1bbc4d2fa2c12e43e5c2acab912400f9aeef7a`。v2 の内容はこの無バージョン名ファイルにあり、`DeviceTree.n112-ios18-draft-v2.bin` という名前のファイルは存在しない）。
- 適用: `scripts/dt_add17_n112.py` に `--eapfs` を付けて実行。**dt_add18 は適用しない。**
- 出力: `build/devicetree/DeviceTree.n112-ios17-draft-v3.bin`、**137,648 バイト、206 ノード、SHA-256 `7a591703f656462f5828cfbf69b30583195a9b91d4f5bc223cea3746198767b5`**。
- スクリプト自己チェック: VERIFY OK。
- 独立検証（`verify_dt17.py`、ログ `build/17/logs/dt_draft_verify_v3-17.log`）: **22 PASS / 0 FAIL**。
  - dt_tool round-trip バイト一致（v3-17、v2、ドナー17 の 3 ファイル）。
  - phandle 重複 0。
  - dt_add17 プロパティ 9/9 がドナー17 とバイト一致（device-tree-tag、e-apfs、app-macho-architecture、partition-style、trm-enabled、trm-profile、cl4-entropy、host-os-information、ave:reg）。
  - e-apfs の値はドナー17 と一致（`b'\x01\x00\x00\x00'`）。
  - ave:reg は 5 エントリで、5 番目は 0x7c00000/0xc000。各エントリは 16 バイト（LE u64 アドレス + LE u64 サイズ）。8 バイト/エントリと仮定した初期チェックは誤りで修正済み。
  - v2 の全ノードが存在し、追加ノードなし（dynamic-object-map と machine-timeouts は v2 に既存）。
  - 既存プロパティの予期せぬ変更なし（変更されたのは ave:reg のみ）。
  - model iPod9,1 / compatible N112AP 不変。
  - v2 → v3-17 の差分は +616 バイト。
  - serial-device は v3-17 に存在しない（dt_add17 が追加しない。dt_add18 の役割）。情報として記録し、失敗ではない。
- 18 トラックの v3（138,212 B、207 ノード）/ v4（138,252 B、207 ノード）とは別物。v3-17 は 17 専用（dt_add17 + e-apfs）。

### 4.1 Xystem 再ステージ（完了 2026-12-30）

- 18 用の `scripts/stage_xystem.sh` L44 は DT v2 をハードコードしている。17 用のステージングでは DT 入力を v3-17 に、kernelcache 入力を kc17 展開ファイル（`build/scratch/kc17.im4p.decompressed`）に変更する必要がある。**完了（2026-12-30〜31、commit 5b469bb）。**

## 5. SE 2 オーバーレイ 17 用のスコープ確認（作り直し完了 2026-12-31）

- SE 2（iPhone12,8、D79AP）の 17.x について:
  - **17.x の最新フル IPSW は iOS 17.7 (21H16)**（2024-09-16）。根拠: https://applesn.info/device/ios/iphone/iphone-se-2nd-generation/ の IPSW 一覧（17.7 `21H16` の次は 17.6.1 で、17.7.1/17.7.2 の IPSW 行は無い）。
  - iOS 17.7.2 (21H221、2024-11-19) は存在するが、iPhone 向けは **OTA のみ**で IPSW は無い（ipsw.io / ipswfile.com の各機種ページは「Download OTA」/ .zip のみ。iPadOS 17.7.2 は iPad 6 系など 3 機種のみ IPSW あり）。オーバーレイ抽出は OTA の `post.bom` を使う方法（下記）のため、OTA としては 17.7.2 も入手可能だが、ドナー（17.7）と世代を合わせる意味でも **SE 2 17.7 (21H16) が自然な選択**。
- 18 用リストの実績（`docs/se2-overlay-list.md`、作成 2026-12-20）: 対象は `refs/iphone-7-7p-ios-18/artifacts/se2_files_18.txt`（1,010 エントリ、SE 2 の iOS 18.7.8 OTA から `get_se2_18_files` が抽出する `~iphone` リソース群）。**採用 997 件 / 除外 13 件**。採用はすべて非 Mach-O リソース。除外は Watch スタック本体・セルラー・Phone.app・Wallet・Touch ID 関連・SE 2 専用規制表示に限定。
- 17 用の作り直し範囲（概算）:
  1. SE 2 17.7 (21H16) OTA を取得し、`get_se2_18_files` 相当の抽出を 17 用に実行して `se2_files_17.txt` を作る（18 用と同じ手順。OTA の `post.bom` から `~iphone` リソースを抽出）。
  2. 18 用リスト（1,010 エントリ）との差分を取り、採用/除外の分類を 17 用に再適用する。分類基準（997/13 の考え方）は流用できるが、17 世代で追加・削除・変更されたリソースは個別確認が必要。
  3. バージョン依存の注意点を 17 用に再確認する。特に `docs/se2-overlay-list.md` §3 の ControlCenterUI `DefaultModuleSettings~iphone.plist`（17 世代のファイルは `size` の幅・高さ dict 形式で、18 の `gridSize` 文字列と異なり SpringBoard が abort する問題）は 17 用リストで再評価が必要。
  4. 壁紙の論理サイズ問題（SE 2 は 375w-667h@2x、N112 は 320w-568h@2x）は 17 でも同じ（`docs/se2-overlay-list.md` §1 カテゴリ 1、§4(d)）。
- 工数目安: 18 用リストの作成（2026-12-20、1 セッション）と同程度。**リスト本体の作り直しは完了（2026-12-30〜31、commit 926b084）。** `docs/se2-overlay-list-17.md`（`data/se2_files_17.txt`、906 エントリ、採用 887 件／除外 19 件）。上記の手順 1〜3 は実施済みの記録として残す。
- 注: 18 用リストのソースは SE 2 18.7.8 OTA で、ドナー（18.7.12）とはパッチバージョンが異なる。17 用も SE 2 17.7 とドナー 17.7 が一致するため、バージョン差の問題は 18 用より小さい。

## 6. SEP（17 トラック）

- stock j171 17.7 sepOS がカーネルと同世代になる（`docs/custom-sepos-prep.md` に 17.7 sepOS の選択肢は文書化済み）。18 トラックの §7 決定（17.7 vs 18.7.12 sepOS）は 17 トラックでは不要。17.7 一貫で進める。
- N112 には Touch ID ハードウェアが無く、DT に mesa ノードも無い（`docs/custom-sepos-prep.md` L72）。biometric スタックは attach 先が無く「故障状態」が自然な状態。SEP コア（keybag/passcode）の起動可否と、mesa 不在での sepOS init 完了可否はデバイスのみで確認可能（未検証）。
- 今回の sepOS 新規作業はなし（確認のみ）。

## 7. 流用できる 18 トラックの成果物

- 15-files（`docs/15-files-report.md`、108 ファイル/10 グループ）: 機種固有データ（ファームウェア、plist、オーディオチューニング等）はターゲット OS バージョンに依存しないため流用。**ただし thermalmonitord のパッチ済みバイナリは OS 依存の成果物であり、流用の対象外。** §3 の解析・パッチ・シミュレータはすべて 18.7.12 用で、17.7 用は別途解析が必要（`docs/15-files-report.md` §3.7。17.7 stock の解析済み。N112AP → DEFAULT。18 パッチはそのまま使えない。パッチ候補は `b.ne` 0x100013880 の J171 case への向け直し 1 ワード。パッチは 2026-12-31 に実行済み（`docs/15-files-report.md` §3.8））。thermalmonitord の UPO 問題（N112 15.8.8 の plist に UPO 値なし）は**決定済み（2026-12-30、2026-12-31 に根拠を訂正）**：N112 自身の plist には値を書き込まない。ただし fallback 10000 はコピーした D20 テーブルの -1 エントリ由来であり、D20 テーブルを `N112AP-Info.plist` としてコピーするか、キー欠落時の挙動は未検証かの二択は 2026-12-31 に (i) D20 テーブルコピーで決着（同書 §4 項番 1）。
- RD17 調査（`docs/rd17-investigation.md`）: 17 でも e-apfs + 分割が必要（`refs/iphone-7-7p-ios-18/run.tool` L57「17 and 18 run Enhanced APFS」）。そのまま流用。
- dt_add17（`scripts/dt_add17_n112.py`）と e-apfs 決定（分割 + e-apfs ON が唯一のサポート組み合わせ）: §4 の通り v3-17 に適用済み。
- kctool 修正（STR x 対応ほか、commit 7038696）: kc17 ルートでは stage-1 のブートには不要だが、kctool 製 kernelcache を作る場合は引き続き最大のブロッカー（残り A 105 / B 30）。

## 8. 訂正：プロジェクト文書の「17.7.11」は誤りではない

- 準備作業の過程で「`docs/N112_COMPATIBILITY.md` と `docs/FULL_ANALYSIS_FOR_AI.md` が iPad 7 の 17 バージョンを 17.7.11 としているのは誤り」という指摘があったが、**実ファイルを確認した結果、誤りではなかった**。両文書の該当行（`docs/N112_COMPATIBILITY.md` L19、`docs/FULL_ANALYSIS_FOR_AI.md` L391）は表の **iPad 6 列**にあり、表頭は `| 項目 | iPod touch 7 (対象) | iPad 6 (移植元) | iPad 7 (ドナー) |`（`docs/N112_COMPATIBILITY.md` L9）。iPad 6 の最終 OS が iPadOS 17.7.11 (21H461) は正しい。iPad 7 列は iPadOS 18.7.12 (22H390) で正しい。**したがって両文書の修正は不要。** 本タスクの指示にあった「17.7.11 の行の修正」は行わない。
- ドナー iPad 7 の 17 バージョンは §0 の通り 17.7 (21H16)。

## 9. 残課題（17 トラック）

1. ~~§1 の IPSW SHA-256 照合~~ — **完了**（一致、2026-12-29 06:12 UTC＝15:12 JST）。
2. ~~§2.1 の 17 rootfs WiFi dext 確認~~ — **完了**（18 と同じ状態、BCM4345 認識はコードレベルで肯定）。
3. ~~SE 2 オーバーレイ 17 用リストの作り直し（§5、次タスク）。~~ — **完了**（2026-12-30〜31、commit 926b084。`docs/se2-overlay-list-17.md`、`data/se2_files_17.txt` 906 行、採用 887／除外 19）。
4. ~~Xystem の 17 用再ステージ（DT v3-17 + kc17）（§4.1）。~~ — **完了**（2026-12-30〜31、commit 5b469bb。`docs/xystem-build-runbook.md` §3.5、検証ログ `logs/stage_xystem17-verify.log`）。
5. ~~sep-firmware の抽出~~ — **完了**。`build/17/Firmware/all_flash/sep-firmware.j171.RELEASE.im4p`（1,360,382 B、SHA-256 `7ee0fbc8542a74731e3c41c9594e31030656777c7f4846ef9105a10cbc73f5b5`、先頭は DER の SEQUENCE `0x30`）。stock j171 17.7 sepOS として使用する前提。なお SEP コアの起動可否は §6 の通りデバイスのみで確認可能（未検証）。
6. ~~thermal UPO の決定、Wi-Fi PlatformConfig の配置決定（18 トラックからの持ち越し）。~~ — **完了**（2026-12-30。UPO：`docs/15-files-report.md` §4 項番 1。Wi-Fi PlatformConfig：同書 §4 項番 2。UPO の fallback 10000 の根拠は 2026-12-31 に訂正され、二択は同日に (i) D20 テーブルコピーで決着。同項番 1 参照）。
7. デバイスフェーズ（VM 準備完了後）: palen1x での再脱獄（脱獄は切れている見込み）、G-2（署名再確認、直前に実施）、G-4（バックアップ）、G-5（オンボード blob ダンプ、実機 IM4M の取得）、G-6（20GB 以上の空き）、sep_racer（ユーザーの PC 経由）、bk_files 事前カウント、RD17 分割の実行。wipe / restore / erase は禁止。

## 10. 変更履歴（本タスク）

- 2026-12-29: 本書を新規作成。ドナー IPSW 取得（SHA 照合は未了）、17 kernelcache 調査、kc17 評価（DeepSeek 独立評価 $0.00168 を含む）、DT v3-17 作成・検証（22 PASS / 0 FAIL）、SE 2 オーバーレイ 17 用スコープ確認。18 トラックの成果物は変更なし。
- 2026-12-29 06:12 UTC（15:12 JST）: IPSW SHA-256 照合が一致（§1）。17 rootfs 展開と WiFi dext 確認を完了（§2.1、18 と同じ状態）。sep-firmware を抽出（§9 項目 5）。

## DeepSeek review (2026-12-31, direct OpenRouter, paid)

- 実施: 2026-12-31、モデル `deepseek/deepseek-v4.1-flash-1214`（OpenRouter 経由、直接ランナー `~/workspace/run-openrouter-review.py`、max_tokens 16000）。費用 **$0.00183**（prompt 3,420 トークン、completion 16,000 トークン、うち reasoning 14,694、text 2,326 文字）。レビュー全文: `~/workspace/ipod18-review-deepseek-17-17prep-a.md`（JSON 原本 `~/workspace/ipod18-review-deepseek-17-17prep-a.json`）。プロンプト: `logs/ds17-review-prompt-17prep-a.md`。
- 対象: 本書 §0〜§2 のみ（§3 kc17 評価は別途レビュー済みのため対象外）。判定: **NEEDS FIXES**（ただし出力は 16,000 トークン上限で途中で途切れており、5 件目の指摘は未完）。
- DeepSeek の指摘と Muse による検証結果:
  1. [major] 「227 件」と「kc17 243」の矛盾が未説明 → **誤りではない（§3.1 で定義済み）**。`build/17/logs/kext-compare.log` L1 は「17 donor: 227  18 donor: 228  kc17: 243」と 3 数値を並記し、本書 §3.1 は「243 kexts = 17 ドナー 227 + 注入 16、削除 0」と定義している。ただし §2 だけを読むと区別できないため、§2 に「kc17 の 243 件は別計量（§3.1 参照）」の相互参照を 1 行追加した（文言の補足のみ）。
  2. [minor] 17.7.x 継続先の根拠が Wikipedia のみ → **反証された**。§0 の主根拠は ipsw.me（`https://ipsw.me/install/iPad7,11/21H16/`、「同ページの iPad 7 ファームウェア一覧に 17.7.11 は無い」）で、Wikipedia は「参考」として明記されている。変更なし。
  3. [minor] ダウンロード完了「06:12 JST」と決定「14:15 JST」の時系列 → **確認された誤り**。IPSW ファイルの mtime は 2026-12-29 06:12（UTC。VM のファイル時刻は UTC、コミット日付も +0000）。準備タスクは 14:15 JST（05:15 UTC）開始で、06:12 UTC＝15:12 JST が正しい。§1・§9 項番 1・§10 の 3 箇所を「06:12 UTC（15:12 JST）」に訂正した。
  4. [minor] 「18 dext と同数・同じ」の比較に参照ログが無い → **数値は正しいが、引用ログが無かった**。Muse が 18/17 両 dext の `strings` 件数を実測し、18=14/0/2、17=14/0/2 と一致することを確認。結果を `build/17/logs/dext18-vs-17-bcmwlan-strings.log` に保存し、§2.1 の 3 箇所に引用を追加した。
  5. [minor] 「1/10 対 0/10」の非対象性が未説明 → **出力が途中で途切れており全文を確認できず、未検証**。§2.2 の表には「17 のみ `AppleTopCaseActuatorHIDDriver`」の行があり、18 が 0/10 である理由は表から復元できる。文書の変更は行わない。
- 注: 本レビューは §0〜§2 のみ。§4〜§10 のレビューは別途実施予定（in-flight budget の 402 エラーにより遅延中）。

- 17prep-b2（§4〜§10 のうち §7〜§10 部分、2026-12-31、max_tokens 16000、費用 **$0.00115**、prompt 1,739 トークン、completion 10,871 トークン、うち reasoning 10,044）。レビュー全文: `~/workspace/ipod18-review-deepseek-17-17prep-b2.md`（JSON 原本同名 .json）。プロンプト: `logs/ds17-review-prompt-17prep-b2.md`。判定: **NEEDS FIXES**。
  - DeepSeek の指摘と Muse による検証結果:
    1. [major] §9-5 の「先頭は DER の SEQUENCE `0x30`」は不自然 → **反証された**。実ファイルの先頭 32 バイトは `30 83 14 c1 f9 16 04 49 4d 34 50 ...` で、0x30（DER SEQUENCE）が先頭、`IM4P` はその内側の FourCC。IM4P/IMG4 は DER エンコードのため 0x30 始まりが正しい。レビューの「IM4P が先頭」は誤り。サイズ 1,360,382 B、SHA-256 `7ee0fbc8…` も実ファイルと一致。変更なし。
    2. [major] §7 の「15-files はバージョン非依存で流用」と残課題（UPO、Wi-Fi）が矛盾 → **major としては反証**。「流用」は抽出済みファイルの再利用で、UPO 問題は同一箇条書き内で「17 トラックでも未決のまま」と明記済み。文言の緊張はあるが矛盾ではない。変更なし。
    3. [minor] §9-5 の sepOS 使用前提に SEP ロード可否の記録が無い → **§6 に既に記録あり**。§6 は「SEP コア（keybag/passcode）の起動可否と、mesa 不在での sepOS init 完了可否はデバイスのみで確認可能（未検証）」としている。§9-5 から §6 への相互参照を 1 行追加した。
    4. [minor] §7 の数値（108 ファイル/10 グループ、run.tool L57、commit 7038696、A 105/B 30、§9-5 の SHA）がレビューで未検証 → **レビュー側の制約**。SHA-256 `7ee0fbc8…` とサイズ 1,360,382 B は Muse が実ファイルで再確認し一致。その他の数値も既存の検証済み記録（15-files レポート、rd17 調査、コミット 7038696）と一致。変更なし。
  - 正しいと確認された点（レビューによる）: §8 の表頭解釈、§10 の 06:12 記述、RD17 の run.tool 引用意図、§9-7 の禁止事項、ドナー 17.7 (21H16)。

## Codex overall review (2026-12-31, ChatGPT Business trial, gpt-6.1-terra)

- 実施: 2026-12-31、モデル `gpt-6.1-terra`（Codex CLI 0.180.0、`/usr/bin/codex`、
  sandbox danger-full-access、Web 検証あり）。費用 $0（トライアル枠）。全文：
  `~/workspace/ipod18-review-codex-17-overall.md`。プロンプト：
  `logs/ds17-review-prompt-overall.md`。ランナー：
  `scripts/cx17-review-run-overall.py`。
- 結論：**NEEDS FIXES**。4 問への回答：(1) 17-first は妥当。(2) stage-1 準備は
  不足。(3) 最弱リンクは 15 からの Data・Preboot 移行と復旧設計。(4) 書き込みを
  伴う実機フェーズには現状で進むべきではない。詳細は
  `docs/xystem-build-runbook.md` の同名 note を参照。
- 検証済みの指摘（本書に関係するもの。Muse が実ファイルと突き合わせて確認）:
  1. [major] **15-files の OS 非依存という判断が誤り。** §7 の「15-files
     はバージョン非依存で流用」は、thermalmonitord のパッチ済みバイナリには
     当てはまらない。§3 の解析・パッチ・シミュレータはすべて 18.7.12 用
     （`docs/15-files-report.md` の Codex review note 参照）で、17.7 用の
     解析は存在しない。15-files を機種固有データと OS 依存成果物に再分類し、
     17 用 thermalmonitord の適合性と権限要件（entitlements 29 件の保持）を
     別途評価する必要がある。
  2. [major] **手順と進捗の同期ずれ。** §4.1「Xystem 再ステージ（未実施）」
     と §5「作り直しは次タスク」は、両方とも完了済みだった（再ステージ
     commit 5b469bb、2026-12-30〜31。SE 2 リスト
     `docs/se2-overlay-list-17.md`、`data/se2_files_17.txt` 906 行、commit
     926b084）。本ノートに伴い両見出しを完了表記に修正した。
- 正しいと確認された点（レビューによる。Muse が再確認）:
  - ドナー 227 件と kc17 243 件は別の測定対象
    （`build/17/logs/kernelcache17-kexts.log` L1：227、
    `build/17/logs/kc17-kexts.log` L1：243）。
  - kc17 ステージ済み実体の SHA-256 は台帳記載値と再計算で一致
    （`affbcdd7…`、`build/staging/xystem17/MANIFEST.json` notes 欄）。
  - SE 2 用リストは実ファイルで 906 行を確認（`data/se2_files_17.txt`）。
  - iPad 7 の iPadOS 17.7 は 21H16（IPSW SHA-256 は §1 で照合済み）。
  - 15.8.8 ベースの方針には iPhone 7 iOS 16／iOS 18 の先行例がある
    （`refs/iphone-7-7p-ios-16`、`refs/iphone-7-7p-ios-18`）。N112 での
    成立は未検証。
- 修正記録（2026-12-31、本タスク）：指摘 1 について §7 を修正した
  （15-files を機種固有データと OS 依存成果物に再分類。thermalmonitord
  バイナリは流用対象外。17.7 stock の解析は `docs/15-files-report.md`
  §3.7 にあり、N112AP → DEFAULT、18 パッチはそのまま使えない。17 用の
  entitlements は 28 件）。指摘 2 について §5 の「次タスク」記述と §9
  項番 3・4・6 を完了表記に修正した（SE 2 リスト commit 926b084、再
  ステージ commit 5b469bb、UPO／Wi-Fi 配置決定 2026-12-30）。§2.1 の
  PlatformConfig「未決」記述も決定済みに修正した（同書 §4 項番 2）。
  17 側の SSH 到達計画は `docs/xystem-build-runbook.md` §3.7 に明文化した
  （§11 参照）。

## 11. 17 トラック stage-1 SSH 到達計画

- 全文は `docs/xystem-build-runbook.md` §3.7 にある（本タスクで追加）。
  要点：上流の Wi-Fi SSH（binpack dropbear ポート 2222・鍵認証・
  `zz_sshd.sh`・`portssh_key`）を用いる。N112 の 17 ステージングへの
  SSH 部品の追加は 2026-12-31 に実施済み（`scripts/stage_xystem_17.sh`
  §5b。鍵生成・`sshd.sh`・`authorized_keys`・`/bin/sh` シンボリックリンク。
  `MANIFEST.json` と突き合わせ確認済み）。成功判定は SSH root ログイン、
  `uname -a` Darwin 23.6.0、`sysctl hw.model` → N112AP、
  `/portdiag/ssh/dropbear.log`・`started` の確認。すべて実機未検証。
