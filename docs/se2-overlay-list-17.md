# SE 2 オーバーレイリスト 17（N112 版）

作成: 2026-12-30〜31。対象: `data/se2_files_17.txt`（906 エントリ、SE 2 の iOS 17.7 (21H16) 由来の `~iphone` リソース群）。
前提ドキュメント: `docs/se2-overlay-list.md`（18 用、採用 997 / 除外 13、合計 1,010 件）および `docs/iphone7-ios18-adaptation.md` §1(d)・§2。
比較対象（ground truth）: iPhone 7 iOS 17 ポート（amy-and-nicole/iphone-7-7p-ios-17）の `refs/iphone-7-7p-ios-17/artifacts/se2_files.txt`（1,028 エントリ、2026-12-30 取得、HTTP 200）。

## 結論

- **採用 887 件 / 除外 19 件**（合計 906 件）。
- 採用はすべて非 Mach-O リソース（`.art` / `.png` / `.strings` / `.html` / `.caml` / `.HEIC` / `.xml` / `.plist` / `.loctable` / `.dat`）。Mach-O バイナリや sealed bundle はこのリストに含まれない（Phone.app / Wallet / fairplayd H2 は別アーティファクトで扱う。18 用ドキュメント §3 参照）。
- `~iphone` を含むエントリは 904 件。含まないのは `TextInputUI.framework/KBLayouts_iPhone.dat` と `System/Library/Carrier Bundles/iPhone`（ディレクトリ指定）の 2 件のみ（18 用と同じ）。
- 18 用との最大の違いは **ControlCenterUI `DefaultModuleSettings~iphone.plist` を採用する**こと（§4 参照）。18 では意図的に含めなかったが、17 ターゲットでは 17 世代の `size` dict 形式そのものであり、iPad 17.7 の `~ipad` 版と形式が一致することを実ファイルで確認した。
- 除外は 18 用と同じ 4 カテゴリだが、BiometricKitUI が 1 件→7 件に増えた（17 には Touch ID 登録チュートリアル画像 6 件が残っているため）。

## 0. 抽出経路の変更（OTA → IPSW root イメージ）

タスクの原案は 18 用と同じ手順（SE 2 17.7 OTA を `ipsw ota extract --pattern` で抽出）だったが、**この VM では OTA 抽出が実行できない**ことが判明したため、抽出源を SE 2 17.7 IPSW の root イメージに切り替えた。同じビルド（21H16）の同じファイル群であり、リスト作成の原則（「iPad 17 root に無い `~iphone` ファイル」）は変わらない。

- OTA は取得・検証済み（§1）。`tools/ipsw-tool/ipsw`（3.1.754）で `ipsw ota extract --confirm --pattern <se2_18_pattern>` を実行したが、`payload.056` 以降の全 payload で `payload-extract: exec: "aa": executable file not found in $PATH` となり失敗した（ログ `build/17/se2_17/ota_extract.log`、7,848 行）。
- 原因: `ipsw` の OTA ペイロード抽出は外部の `aa`（Apple Archive CLI、macOS 付属）にシェルアウトする。ソース確認（blacktop/ipsw commit `2e9061582d73f6916ce587f370fc59020c52719e`）: `pkg/ota/aa.go` L1076（`aaList`）および L1109（`aaExtractPattern`）が `execabs.LookPath("aa")` を呼び、`pkg/ota/payload_reader.go` L68・L83 はネイティブ PayloadReader 未登録時に `aa` へフォールバックする。この VM の Linux には `aa` が無く、Linux 版は存在しない（`go-applearchive` 相当のリポジトリは blacktop 名義に存在せず、Rust の `dpp-tool` もツールチェーン不在のため未採用）。
- 代替経路: iPhone 7 iOS 17 ポートの `get_se2_files`（run.tool L584–598）が 17 では OTA ではなく **SE 2 17.7 IPSW の root イメージ `044-18440-018.dmg` を使う**のと同じ方法を取った。IPSW から当該 dmg だけを HTTP Range 部分取得し（`build/17/se2_17/fetch_se2_root17_stream.py`）、`tools/dmg-extract/dmg-extract` で Apple_APFS パーティションを抜き、`tools/apfs-extract/apfs-extract -walk` で全ファイル一覧（379,745 パス、`logs/se2-root17-walk.txt`）を取った。iPad 17 root の一覧（348,889 パス、`logs/root17-walk.txt`、同じく `root17.dmg` から `-walk`）との差分がリストの母集団である。
- 注意: `ipsw_partial.extract()` は 5.7GB を丸ごとメモリに載せるため VM（約 8GB）で OOM kill された。ストリーム版（64MB チャンクで Range 取得し、deflate は `zlib.decompressobj` で逐次展開）で取得し直した。初版スクリプト `fetch_se2_root17.py` は残してあるが使用しないこと。

## 1. SE 2 17.7 OTA の特定

| 項目 | 値 |
|---|---|
| 機種 | iPhone SE (2nd generation)、iPhone12,8、D79AP |
| バージョン | iOS 17.7、ビルド 21H16、リリース 2024-09-16 |
| OTA URL | `https://updates.cdn-apple.com/2024FallFCS/patches/062-79069/7675F0C5-6539-41E8-86F1-00C2BB86CAF1/com_apple_MobileAsset_SoftwareUpdate/89b83421417103619c05d818d19089983f18d904.zip` |
| OTA サイズ | 5,791,173,238 B（ipsw.me API 公表値と一致） |
| OTA SHA-256 | `65db78ed73d263f78b7d540905edd98662aa096e3b81b9f3b728dd95277f2914`（ダウンロード実測。第三者集計サイト Firmware Hub の公表値と一致。ipsw.me の OTA API は SHA-256 を出さない） |
| OTA SHA-1 | `b323fd09cd5924bb884a7bcdc812cd11de2dcc90`（Firmware Hub 公表値。未照合） |
| 署名状態 | Unsigned（ipsw.me API `signed: false`） |

URL の探し方（試行の記録）:

- `ipsw download ota --platform ios --version 17.7 --device iPhone12,8 --json` は失敗。`gdmf.apple.com/v2/pmv` への TLS 接続が egress プロキシで空応答となり、`tls: failed to verify certificate: x509: certificate signed by unknown authority`（`--insecure` でも同じ）。`curl` でも同ホストは TLS ハンドシェイク後に Empty reply（curl exit 52）。
- `https://api.ipsw.me/v4/device/iPhone12,8/otas` は `An error occurred.` を返す（同 API は壊れている）。
- theiphonewiki の `OTA_Updates/iPhone/17.7` は HTTP 504、theapplewiki の同ページは HTTP 403（いずれも再試行していない）。
- 成功した経路: ipsw.me の OTA 選択ページ `https://ipsw.me/otas/iOS/9.9.17.7/`（OTA 版は `9.9.17.7` と表記される ipsw.me の仕様）から API エンドポイント `https://api.ipsw.me/v4/ota/9.9.17.7` を辿り、212 エントリ中の iPhone12,8（1 件）を特定した（生 JSON `logs/se2-17-ota-api.json`）。`prerequisitebuildid` / `prerequisiteversion` は空（フル OTA）。
- IPSW（抽出源）の URL: `https://updates.cdn-apple.com/2024FallFCS/fullrestores/062-78884/388F9385-8AF0-43A5-9E5E-D5DB4D171296/iPhone12,8_17.7_21H16_Restore.ipsw`（ipsw.me API の 17.7 エントリおよび iPhone 7 17 ポート run.tool L93 と同一）。IPSW 全体の SHA-256 は ipsw.me 公表 `397bccdd3ef174b9b554acd6760809a1cb9129b5ecfc5561a39a5cff03295e16`（全量は取得していないため未照合）。root イメージ `044-18440-018.dmg` のみ部分取得: 5,669,228,752 B、SHA-256 `d0068507a6f41bdf7ba8e643b265be0290eb0b111480130a57776ca1165a2f9d`（ログ `build/17/se2_17/fetch_se2_root17_stream.log`）。APFS 展開物 `se2_root17_apfs.dmg` は 6,572,474,368 B、SHA-256 `2f21321987923c54e5e43e2b0239c0ee5c77ae7f41e19b382338f1ea5edb44f0`。

## 2. リストの作り方

1. `se2_18_pattern`（run.tool L656、18 用と同一文字列。`build/17/se2_17/pattern.txt` に保存）に一致する範囲で、SE 2 root にあって iPad 17 root に無いファイルを抽出（`logs/se2-17-diff.log`）。パターン一致の SE 2-only ファイルは 7,584 件だが、その大半はフレームワーク全体（Mach-O バイナリや `~ipad` 版を含む）であり、リストの原則は `~iphone` リソースに限る。
2. そのうち `~iphone` を含むもの 989 件＋`KBLayouts_iPhone.dat`＋`Carrier Bundles/iPhone`（ディレクトリ指定）＝ 991 件を母集団とした（`logs/se2-17-diff.log`、`/tmp` ではなく `build/17/se2_17/diff17.py` に再現スクリプト）。
3. 母集団から次を除いた（18 用の慣例に合わせるため。理由は §5）:
   - 空の `.lproj` ディレクトリ 82 件（壁紙コレクション Clownfish / iOS_17 の言語マーカーフォルダ。SE 2 root の walk で子を持たないことを確認済み。18 用リストにも含まれず、`ota_dirs.py` 相当のフォルダ再作成で補う。18 用ドキュメント §4(a) 参照）。
   - `Applications/MobilePhone.app` の起動画像 4 件（`Default-375w-667h@2x~iphone.png`、`Default-568h@2x~iphone.png`、`DefaultDialer-375w-667h@2x~iphone.png`、`DefaultDialer-568h@2x~iphone.png`）。Phone.app は sealed bundle として別アーティファクトで扱い、N112 では除外する（18 用ドキュメント §3）。iPhone 7 17 ポートのリストにも含まれない。
4. `ControlCenterUI.framework/DefaultModuleSettings~iphone.plist` 1 件を加えた（§4 の結論により採用）。
5. 結果 906 件を `data/se2_files_17.txt` とした。並びは 18 用リストと同じ慣例: ソート順＋末尾に `KBLayouts_iPhone.dat`、`Carrier Bundles/iPhone` の 2 件（18 用リストも同形式。`sort -c` ではこの 2 件だけが disorder として出る）。
6. 分類は 18 用ドキュメント §1〜2 のルールをそのまま再適用した（§3）。

## 3. 採用カテゴリ（887 件）

| # | カテゴリ | 件数 | 18 用との差 | 内容・採用理由 |
|---|---|---|---|---|
| 1 | 壁紙コレクション（`Library/Wallpaper/`） | 49 | ±0 | Clownfish 24 件、iOS_17 23 件、plist 2 件。18 用と同一の 49 件。**注意：SE 2 は 375w-667h@2x、N112 は 320w-568h@2x。18 用ドキュメント §1 カテゴリ 1 の注意（リネーム・再宣言の要確認）は 17 でも同じ。** |
| 2 | NanoUniverse.framework | 361 | ±0 | `.art` 361 件。18 用と同一。 |
| 3 | NanoTimeKit.framework | 28 | ±0 | 18 用と同一。 |
| 4 | WatchFacesWallpaperSupport.framework | 40 | ±0 | 18 用と同一。 |
| 5 | Settings / DisplayAndBrightnessSettings.framework | 189 | −60 | 18 用は 249 件。17 の `.ca` バンドルは 18 と同じ 16 個（Classic 8＋Modern 8）の名前だが、バンドル内のファイル数が少ない。17-only 25 件はすべて Classic バンドル内の home-indicator 画像と messages プレビュー追加分（18 で削除されたもの）。18-only 85 件は 18 で追加されたプレビュー画像。 |
| 6 | CoreTelephony.framework | 123 | −39 | 3 種の strings × 41 言語。18 用は 54 言語で、18 で追加された 13 言語（bn、es_US、gu、kn、lt、ml、mr、or、pa、sl、ta、te、ur）が 17 には無い。 |
| 7 | StoreKitUI / MobileStoreUI / iTunesStoreUI.framework | 35 | ±0 | 12＋12＋11 件。18 用と同一。 |
| 8 | ProgressUI.framework | 6 | ±0 | 18 用と同一。 |
| 9 | その他フレームワークの `~iphone` リソース | 8 | ±0 | PhotoLibraryServices 2 件、MobileIcons 2 件、Widgets 1 件、TextInputUI 1 件（`KBLayouts_iPhone.dat`）、PromotedContentUI 1 件、PhotoLibrary 1 件。18 用と同一。 |
| 10 | SpringBoard / IconsetResources / AccountSettings | 6 | ±0 | 18 用と同一（`DefaultIconState-568h~iphone.plist` を含む）。`DefaultIconState-375w-667h~iphone.plist` の扱い未決も 18 用と同じ。 |
| 11 | ProductDocuments / Notices | 41 | −12 | `BuiltInApps.bundle/<言語>.lproj/builtinapps~iphone.html` 41 言語。18 用は 53 言語で、18 で追加された 12 言語（bn、gu、kn、lt、ml、mr、or、pa、sl、ta、te、ur）が 17 には無い。 |
| 12 | **ControlCenterUI.framework** | **1** | **＋1（新規）** | `DefaultModuleSettings~iphone.plist`。§4 の通り 17 世代形式のため採用。18 用リストには無い。 |
|  | **採用合計** | **887** | **−110** |  |

## 4. 除外カテゴリ（19 件）

| # | カテゴリ | 件数 | 18 用との差 | 除外理由 |
|---|---|---|---|---|
| 1 | ProductDocuments / RegulatoryImages | 10 | ±0 | 18 用と同一の 10 件（D79AP 8 件＋インド BIS 2 件）。SE 2 専用のため。 |
| 2 | Passbook.app（Wallet）関連 | 1 | ±0 | 18 用と同一。N112 は NFC 無し・Wallet 不要。 |
| 3 | BiometricKitUI.framework | 7 | ＋6 | `Enrollment-rings-alpha~iphone.mov` 1 件（18 用と同じ）に加え、17 には Touch ID 登録チュートリアル画像 6 件（`tutorial_phase1/2-375w-667h[-sshb]@2x~iphone.png`、`tutorial_phase1/2-568h@2x~iphone.png`）が残っている。18 では削除されていた。いずれも Touch ID 関連のため同じ理由で除外。 |
| 4 | Carrier Bundles / iPhone | 1 | ±0 | 18 用と同一。N112 はモデム無し・セルラー不要。 |
|  | **除外合計** | **19** | **＋6** |  |

## 5. ControlCenterUI の再確認（結論：17 ターゲットでは採用）

18 用ドキュメント §3 の問題は「18 の Control Center はモジュールごとに `gridSize` 文字列を読むが、17 世代のファイルは `size` の幅・高さ dict 形式のため、`SBHIconGridSizeClassSet` 初期化で SpringBoard が abort する」ことだった。17 ターゲットでは次の実ファイル確認により、この問題は発生しないと結論する。

- SE 2 17.7 の `System/Library/PrivateFrameworks/ControlCenterUI.framework/DefaultModuleSettings~iphone.plist` は **存在する**（18 の SE 2 には該当ファイル自体が無い、と 18 用ドキュメント §3 にあるのと対照的）。iPad 17.7 root には無く、SE 2 root にのみある（`logs/se2-17-diff.log`）。
- 形式は **17 世代の `size` dict 形式**である。実ファイルを `build/17/se2_17/ccui/` に抽出して `plistlib` で読んだ結果: 9 モジュールすべてが `size: {width, height}` の dict（Home / Display / audio の 3 モジュールは portrait / landscape 別の `size` を持つ）。`gridSize` という文字列はファイル中に **0 件**（バイト列検索でも 0 件）。ファイルサイズ 723 B。
- 対照として iPad 17.7 の `DefaultModuleSettings~ipad.plist`（639 B、同じく 9 モジュール）も同じ `size` dict 形式で、`gridSize` は 0 件。つまり **17.7 の phone idiom 版と iPad 版は同一の形式**であり、17 の SpringBoard / ControlCenterUI が読むのはこの形式であることが、同一ビルドの両ファイルの一致から裏付けられる。`~iphone` 版と `~ipad` 版の差は portrait / landscape の分割の有無だけで、phone idiom に必要な差分である。
- したがって `DefaultModuleSettings~iphone.plist` を **採用**し、§3 カテゴリ 12 としてリストに含めた。18 用との分類の変更はこの 1 件のみ（両リストに共通する 874 件のうち、18 で除外・17 で採用に変わったものは 0 件。18 で除外の 13 件はすべて 17 でも除外）。
- **未検証**: SpringBoard バイナリ自体のパース処理は未確認（バイナリは dyld キャッシュ内にあり、今回抽出していない）。ブート実証での Control Center の動作確認も未実施。形式の一致は実ファイルの証拠だが、実行時の挙動はブートテスト待ちとする。

## 6. 18 用リストとの差分（最終リスト同士の比較）

最終リスト 906 件 vs 18 用リスト 1,010 件。共通 874 件、18-only 136 件、17-only 32 件（874＋136＝1,010、874＋32＝906 で一致）。

| 区分 | 件数 | 内訳 |
|---|---|---|
| 18-only（18 にあって 17 に無い） | 136 | DisplayAndBrightnessSettings 85、CoreTelephony 39（18 で追加の 13 言語×3 種）、Notices 12（18 で追加の 12 言語） |
| 17-only（17 にあって 18 に無い） | 32 | DisplayAndBrightnessSettings 25（Classic バンドル内の 18 で削除された画像）、BiometricKitUI 6（18 で削除されたチュートリアル画像。17 では除外扱い）、ControlCenterUI 1（§4 の採用） |
| 共通 | 874 | うち分類が変わったものは 0 件 |

採用／除外の総数比較: 18 用は採用 997／除外 13／合計 1,010。17 用は採用 887／除外 19／合計 906。差はほぼ言語追加（18 で増えた CoreTelephony 39＋Notices 12）と DisplayAndBrightnessSettings の画像増減（18-only 85 対 17-only 25）によるもので、分類ルール自体の変更は ControlCenterUI 1 件のみ。

## 7. iPhone 7 17 ポートの ground truth（1,028 件）との突き合わせ

`refs/iphone-7-7p-ios-17/artifacts/se2_files.txt`（1,028 件）と本リスト（906 件）の差は 122 件。**本リストは ground truth の部分集合である**（本リストにあって ground truth に無いものは 0 件、共通 906 件）。差分は次の 2 項目のみ。

| ground truth にあって本リストに無いもの | 件数 | 理由 |
|---|---|---|
| 壁紙コレクションの空 `.lproj` ディレクトリ | 82 | §2 の通り、空ディレクトリのためファイルリストからは除外し、`ota_dirs.py` 相当のフォルダ再作成で補う。ground truth は tar のエントリとしてディレクトリを含んでいる。 |
| SoftwareLicenseAgreements（`License~iphone.html` 各言語＋`License_version~iphone`） | 40 | パターン範囲外のため本リストには含めない。18 用パターンにも含まれず、18 用リストにも無い。すべて SE 2-only の `~iphone` ファイルであることは確認済み（`logs/se2-17-diff2.log`）。iPad root には iPadOS 版の SLA があるとみられるが未確認。将来ライセンス表示が必要になればパターン拡張の検討対象。 |

補足:
- ControlCenterUI `DefaultModuleSettings~iphone.plist` は ground truth・本リストの**両方に含まれる**（18 用パターンの範囲外であるにもかかわらず 17 では §4 の結論により採用した、という経緯は §2 ステップ 4・§4 を参照）。
- MobilePhone.app の起動画像 4 件は ground truth・本リストの**両方に含まれない**（Phone.app は両プロジェクトとも別アーティファクト）。
- 中間集計（`logs/se2-17-diff.log`）で `gt-only: 41` と出るのは、母集団（991 件）との比較での数字で、内訳は SLA 40＋CCUI 1 である。CCUI 1 件は最終リストで加えたため、最終リストとの差分では消える。

なお ground truth は iPhone 7 用のため Phone.app 等の N112 除外分を含む点に注意、というタスクの指摘について: 実際の ground truth には MobilePhone.app のエントリは 0 件であり、Phone.app は同プロジェクトでも別扱い（`deps/se2/apps`）だった。N112 で除外する Passbook.app の SharedWebCredentials 1 件は ground truth・本リストの両方に含まれる（18 用と同じく除外分類）。

## 8. リスト外（パターン範囲外）のもの

`se2_18_pattern` の範囲外のため抽出・リスト化していない SE 2-only の `~iphone` ファイルが 251 件ある（`logs/se2-17-diff.log` の `non-pattern with ~iphone: 251`）。主なもの:

- `Applications/Setup.app/LTR-*-default~iphone.ca` 等（Setup Assistant のプレビュー画像群、約 130 件）。N112 の Setup Assistant が phone idiom で何を表示するかは未検証だが、18 用リストも同範囲外のため 17 でも対象外とした。
- `Applications/FieldTest.app`、`FinanceStub.app`、`PassbookUIService.app`、`EventViewService.app` 配下の `SharedWebCredentials/*~iphone.json` 数件。Wallet / テスト用アプリ関連のため対象外。
- その他、Watch スタック（Bridge.app 等）、SensorKitUI、WeatherUI 等のフレームワーク全体（`~iphone` を含まないものも含め SE 2-only ファイルは計 36,053 件）。18 用ドキュメント §3 の通り Watch スタックは除外対象であり、NanoUniverse / NanoTimeKit / WatchFacesWallpaperSupport の壁紙アート 3 フレームワークだけを採用している。

## 9. 集計（検証方法）

`data/se2_files_17.txt` に対する集計（再現スクリプト `build/17/se2_17/build_list17.py`、ログ `logs/se2-17-build.log`）:

- 総エントリ数：906（`wc -l` 実測）
- 拡張子別：`.art` 429 件、`.png` 206 件、`.strings` 123 件、`.html` 41 件、`.caml` 42 件、`.HEIC` 24 件、`.xml` 21 件、`.plist` 14 件、`.loctable` 2 件、`.mov` 1 件、`.json` 1 件、`.dat` 1 件、拡張子なし（ディレクトリ指定）1 件。合計 906 件。
- `~iphone` 含有：904 件。含まないのは `KBLayouts_iPhone.dat` と `Carrier Bundles/iPhone` の 2 件のみ。
- 採用 887 件の内訳：壁紙 49 ＋ NanoUniverse 361 ＋ NanoTimeKit 28 ＋ WatchFacesWallpaperSupport 40 ＋ DisplayAndBrightnessSettings 189 ＋ CoreTelephony 123 ＋ StoreKitUI 12 ＋ MobileStoreUI 12 ＋ iTunesStoreUI 11 ＋ ProgressUI 6 ＋ その他フレームワーク 8 ＋ SpringBoard 等 6 ＋ Notices 41 ＋ ControlCenterUI 1 ＝ 887。
- 除外 19 件の内訳：RegulatoryImages 10 ＋ Passbook 1 ＋ BiometricKitUI 7 ＋ Carrier Bundles 1 ＝ 19。
- 887 ＋ 19 ＝ 906 で一致。
- 内訳の細部（実測）：CoreTelephony は 41 言語（3 種の strings × 41）、Notices は 41 言語。DisplayAndBrightnessSettings は `.ca` バンドル 16 個（Classic 8＋Modern 8）の配下で、`.png`・`.caml`・`.xml` を含む 189 件。

## 10. 未検証事項

- **SpringBoard の実行時挙動**: §5 の通り、ControlCenterUI の plist 形式は実ファイルで確認したが、17 の SpringBoard が phone idiom でこのファイルを読み、abort しないことはブート実証待ち。
- **壁紙の論理サイズ**: 18 用と同じ注意（§3 カテゴリ 1）。375w-667h@2x の壁紙を N112（320w-568h@2x）で使う際のリネーム・再宣言の要否は未確認。
- **`DefaultIconState-375w-667h~iphone.plist` の扱い**: 18 用と同じく未決（N112 は幅 320 のため残すか削るか未判断）。リストには含めた（18 用と同じ）。
- **Setup Assistant / passd / biometrickitd の挙動**: 18 用ドキュメント §4(b)(c) の注意は 17 でもそのまま当てはまる（Wallet・Touch ID 除外に伴うもの）。17 での検証は未実施。
- **SoftwareLicenseAgreements の要否**: §7 の通りパターン範囲外でリスト外としたが、設定アプリの法的表示で `~iphone` 版ライセンス HTML が参照されるかどうかは未確認。
- **空 `.lproj` フォルダの再作成**: 82 件の空ディレクトリは `ota_dirs.py` 相当の処理で再作成する必要がある（18 用ドキュメント §4(a) と同じ）。Linux 移植時に忘れないこと。なお 18 用と異なり、今回は OTA の `post.bom` を使ったフォルダ再作成は実施していない（OTA 抽出が `aa` 不在で失敗したため）。
- **OTA と IPSW root の同一性**: 両方ともビルド 21H16 の SE 2（D79AP）由来であり、ファイル内容が同一であることは、リストの ground truth（iPhone 7 17 ポートの IPSW root 由来リスト、1,028 件）と本リストの突き合わせで間接的に確認した（差分はすべて説明可能な範囲内のもの）。ただし OTA 抽出物と IPSW root のバイト単位の比較は未実施（OTA 抽出ができなかったため）。

## 11. ファイル一覧

| ファイル | 内容 |
|---|---|
| `data/se2_files_17.txt` | 本リスト（906 エントリ）。`.gitignore` の `/data/` によりコミット対象外（18 用リストと同様、ローカル保持）。 |
| `docs/se2-overlay-list-17.md` | 本ドキュメント（コミット対象）。 |
| `logs/root17-walk.txt` | iPad 17 root（`build/17/root17.dmg`）の全ファイル一覧、348,889 パス。 |
| `logs/se2-root17-walk.txt` | SE 2 17 root（`build/17/se2_17/se2_root17_apfs.dmg`）の全ファイル一覧、379,745 パス。 |
| `logs/se2-17-diff.log` / `logs/se2-17-diff2.log` | 差分集計ログ。 |
| `logs/se2-17-build.log` | リスト構築・集計ログ。 |
| `logs/se2-17-ota-api.json` | ipsw.me OTA API（`/v4/ota/9.9.17.7`）の生 JSON（212 エントリ）。 |
| `logs/se2-17-ota-resolve.err` | `ipsw download ota` の失敗ログ（gdmf TLS エラー）。 |
| `build/17/se2_17/ota_extract.log` | `ipsw ota extract` の失敗ログ（`aa` 不在）。 |
| `build/17/se2_17/pattern.txt` | 使用した抽出パターン（`se2_18_pattern` と同一）。 |
| `build/17/se2_17/fetch_se2_root17_stream.py` | root dmg のストリーム部分取得スクリプト（OOM 対策版）。 |
| `build/17/se2_17/fetch_se2_root17_stream.log` | 取得ログ（5,669,228,752 B、SHA-256 記録あり）。 |
| `build/17/se2_17/se2_BuildManifest.plist` | SE 2 17.7 IPSW の BuildManifest（236,123 B）。 |
| `build/17/se2_17/diff17.py` / `diff17b.py` / `build_list17.py` | 差分・集計の再現スクリプト。 |
| `build/17/se2_17/ccui/DefaultModuleSettings~iphone.plist/` | §5 の証拠：SE 2 17.7 の同ファイル実物（723 B）。 |
| `build/17/se2_17/ccui/DefaultModuleSettings~ipad.plist/` | §5 の証拠：iPad 17.7 の同ファイル実物（639 B）。 |
| `build/17/se2_17/kb/KBLayouts_iPhone.dat/` | 抽出確認済みの `KBLayouts_iPhone.dat` 実物（2,347,928 B）。 |
| `refs/iphone-7-7p-ios-17/artifacts/se2_files.txt` | ground truth（1,028 件、2026-12-30 取得）。 |

削除した大容量ファイル（抽出後に削除、18 用と同様）: SE 2 17.7 OTA zip（5,791,173,238 B、SHA-256 照合済み）、`build/17/se2_17/se2_root17.dmg`（5,669,228,752 B）、`build/17/se2_17/se2_root17_apfs.dmg`（6,572,474,368 B）。再取得は `fetch_se2_root17_stream.py` および §1 の OTA URL で可能。

## 訂正履歴

- 2026-12-30〜31（初版）: SE 2 17.7 (21H16) 由来の N112 版オーバーレイリストを作成。採用 887 件／除外 19 件／合計 906 件。OTA 抽出は VM の `aa` 不在で失敗したため IPSW root イメージ経由で抽出（§0）。ControlCenterUI は 17 世代形式のため採用（§4）。
