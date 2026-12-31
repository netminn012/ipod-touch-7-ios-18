# レビュー依頼（iPod touch 7 iOS 17 ポート、17 トラック成果物）

あなたは技術レビュアーである。対象は iPod touch 7（N112AP、A10、2GB RAM、iOS 15.8.8）へ iPad 7（J171AP、A10、3GB RAM）の iPadOS 17.7 を移植するプロジェクトの成果物である。手法は公開プロジェクト amy-and-nicole/iphone-7-7p-ios-18、amy-and-nicole/iphone-7-7p-ios-16、asdfugil/ipad6-ipados18 を ground truth とする。Web 検索を含むフルアクセスで、主張をこれらのリポジトリ・Apple 公開ドキュメント・ipsw.me と照合してよい。

## 出力形式（厳守・簡潔に）
- 最初の行に判定：`判定: OK` または `判定: NEEDS FIXES`。
- 指摘は最大 5 件、重要な順。各指摘は：重要度（critical / major / minor）、何が誤りか（2〜3 文）、根拠・出典（ローカルファイルはパス＋行番号、Web は URL）、修正提案（1〜2 文）。
- 正しいと確認できた点は最大 5 件、各 1 行。
- 前置きなし。文書の全文を繰り返すな。
- パス・行番号・数値をでっち上げないこと。確認できなかったものは「未検証」と明記すること。

## レビュー対象文書（以下にインラインで含める）
対象：docs/15-files-report.md §3.6（thermalmonitord ad hoc 再署名の試行記録）および §4 項番 1〜2（thermal UPO、Wi-Fi PlatformConfig）。
レビュー観点：(1) thermal UPO：fallback -1（UPO 10000）のまま値を書き込まない決定は正しいか。run.tool の該当処理の記述は正しいか。(2) Wi-Fi PlatformConfig：15 の baccus-2-PlatformConfig.plist を dext の PlatformConfig/iOS/ へ同名で入れる決定は正しいか。dext の driverKitProcessPlatformConfig の逆アセンブル結果の記述、ボード名 baccus-2 の確定根拠、wlan.factory=1 による SHA 検証迂回の記述は正しいか。(3) §3.6 の PC 側手順（ldid -S で ad hoc 署名、署名済みを thermalmonitord.18-n112-patched-signed として VM に戻す）の正しさ。ldid の使い方、entitlements 不要という主張、検証手順（LC_CODE_SIGNATURE の確認、5 ワード intact の確認）は正しいか。
```
### 3.6 ad hoc 再署名の試行（2026-12-31）— VM 内では実行不能

署名済みバイナリは生成できていない。`thermalmonitord.18-n112-patched`
は未署名のまま（SHA-256 `cf1b896f02d0460d9a08688791563a211d90ed4cc7be7ee244ad549eee56ab0e`、
試行開始時に再確認し変更なし）。VM 内で署名手段が無いことが判明したため、
署名はユーザーの PC 側（Ubuntu USB 環境）で行う（§4 item 5 の手順）。

- リポジトリ内には `ldid` がある（`tools/legacy-kit/bin/linux/x86_64/ldid`、
  Link Identity Editor v2.1.5-procursus7、静的リンク ELF。ソースも
  `tools/ldid/` にある）。しかし VM の実行時リスクチェックにより、この
  バイナリの実行・ビルドはブロックされ、VM 内では使えない。
- Ubuntu 24.04（noble）の apt リポジトリには `ldid` / `zsign` /
  `codesign` / `apple-codesign` が存在しない（2026-12-31 に
  `apt-cache search` で確認。apt リストは取得済み）。
- `ipsw` はこの VM には未インストール（`which ipsw` で不在を確認）。
  リポジトリ内の `tools/legacy-kit/bin/linux/x86_64/ipsw` も上記と
  同じ理由で VM 内では実行できない。
- `tools/cctools-port/` には `codesign_allocate` しか無く、署名は作れない
  （`tools/cctools-port/TOOLS.md`）。
- 上流の Linux 代替手段の指定：`docs/iphone7-ios18-adaptation.md` L172
  は run.tool（macOS 専用：hdiutil／PlistBuddy／codesign）の Linux 移植に
  あたり代替ツールとして「ldid 等」を挙げている。ldid が正規の手段である
  ことに変わりはない。問題は VM 内での実行可否のみ。

## 4. 未解決事項（open items）

1. **thermal の UPO 値が無い（最重要）。** N112 の 15.8.8
   `N112AP-Info.plist` 全体を走査しても `UPOMitigationsThresholdWRa` /
   `batteryParams` / ChemID は 0 件（`battery` という文字列自体が 2 件のみ）。
   iPhone 7 手法は 15 の UPO 値（iPhone 7 は 333）を Nicole テーブルの
   `batteryParams` fallback（`-1`）に書き込むが、N112 には読み取り元が無い。
   さらに 18.7.12 の J171AP-Info.plist にも `contextualClampParams` は
   空（`{}`）で UPO 文字列は存在しないため、18 側からの流用もできない。
   決めること：fallback `-1`（＝ UPO 10000、実質 never）のままにするか、
   別経路（実機のバッテリ ChemID 読み取り等）で値を得るか。Battery Health
   表示に影響するがブートの生死には関わらない見込み。
   **決定（2026-12-30）：fallback `-1`（UPO 10000）のままにし、値を書き込まない。**
   根拠：(a) 17 ドナーの `J171AP-Info.plist`（`build/17/root17.dmg` から
   2026-12-30 に抽出して走査）も UPO 0 件・`batteryParams` 0 件・ChemID 0 件
   で、18 側と同様に流用元が無い。(b) 上流の `run.tool` L1127–1132 が
   15 の UPO 値が無い場合の処理を既に持つ（「no iOS 15 UPO threshold …
   battery health keeps the D20 table (fallback 10000)」）。何もしないことが
   上流の想定する経路である。(c) 実機での ChemID 読み取りは UPO 値を生まない
   見込み：ChemID→UPO 閾値の対応表は Nicole（iPhone 8）のテーブル内にあり
   iPhone 8 の chemistry しか知らないため（`run.tool` L1116）、N112 の
   ChemID が得られても対応する閾値は得られない可能性が高い。よって
   `N112AP-Info.plist` は抽出時のまま（`batteryParams` キー無し）とし、
   Battery Health 表示は fallback 動作とする。ブートへの影響は無い見込み
   （§3.5 の thermalmonitord パッチで N112AP は CommonProduct へ行く）。
2. **Wi-Fi PlatformConfig の配置先。** 15 側の
   `baccus-2-PlatformConfig.plist` は `usr/share/firmware/wifi/` 直下に
   あるが、18 dext の PlatformConfig は
   `PlatformConfig/iOS/<board>-PlatformConfig.plist` という配置。
   オーバーレイ構築時に `C-43452__s-A3` とは別にこの plist を
   dext の `PlatformConfig/iOS/` へ入れるか（入れるなら同名か
   `baccus-2-PlatformConfig.plist` のままか）を決めること。
   `wlan.factory=1` はブート引数に既定で入る前提（`run.tool` と同じ）。
   **決定（2026-12-30）：15 の `baccus-2-PlatformConfig.plist` を同名のまま
   dext の `PlatformConfig/iOS/` へ入れる（`PlatformConfig/iOS/baccus-2-PlatformConfig.plist`）。**
   根拠：17 dext バイナリ
   （`build/17/rootfs17-extracted/com.apple.DriverKit-AppleBCMWLAN.dext/com.apple.DriverKit-AppleBCMWLAN`）
   の `driverKitProcessPlatformConfig`（0x1000e5e0c）を逆アセンブルした結果、
   パスは `"PlatformConfig/iOS/"` ＋ ボード文字列で構築され、ボード文字列は
   `setPropertyHelper(this, "PlatformConfigFileName", <board>-PlatformConfig.plist)`
   としてハードウェア由来のボード名から作られる（同バイナリ 0x1000e0e0c–0x1000e0e44）。
   バイナリ内に `ruddera` / `baccus` のハードコードは無く（`-PlatformConfig.plist`
   という接尾辞文字列のみ）、15 の kext も同一の仕組み（`processPlatformConfig`・
   `PlatformConfigFileName`・`-PlatformConfig.plist`・`/usr/share/firmware/wifi/`）
   を持つ。N112 のハードウェアでのボード名は `baccus-2` であることが
   15 のファームウェア（`C-43452__s-A3/P-baccus-2_M-COR2_V-u__m-1.5.txt` 等の
   per-board NVRAM ファイル）から確定する。よって 17 dext は N112 上で
   `PlatformConfig/iOS/baccus-2-PlatformConfig.plist` を探す。
   ファイルが無いと同関数は `Failed to load PlatformConfig.plist` を出して
   false を返す（0x1000e6148–0x1000e618c）ため、この配置は Wi-Fi 動作に必須。
   SHA 検証（`fileValidationPlatformConfigSHA_array`）は `canSkipVerification()`
   が真のとき迂回され、同関数はブート引数 `wlan.factory` を読む
   （`IOParseBootArgNumber("wlan.factory")`、同バイナリ 0x1000e588c）。
   `wlan.factory=1` は既定のブート引数のためハッシュ配列への追加は不要。
   なお本決定はオーバーレイ構築時の配置指示であり、参照用の 17 rootfs
   （`build/17/root17.dmg`）や dext 自体への書き込みは行っていない。
   実機での Wi-Fi bring-up は未検証。
```
