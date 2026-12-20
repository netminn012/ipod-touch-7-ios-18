# SE 2 オーバーレイリスト（N112 版）

作成: 2026-12-20。対象: `refs/iphone-7-7p-ios-18/artifacts/se2_files_18.txt`（1,010 エントリ、SE 2 の iOS 18.7.8 OTA から `get_se2_18_files` が抽出する `~iphone` リソース群）。
前提ドキュメント: `docs/iphone7-ios18-adaptation.md` §1(d)・§2、および同ドキュメント末尾の「訂正履歴（Antigravity 検証 2026-12-20）」。

## 結論

- **採用 997 件 / 除外 13 件**（合計 1,010 件）。
- 採用はすべて非 Mach-O リソース（`.art` / `.png` / `.strings` / `.html` / `.caml` / `.HEIC` / `.xml` / `.plist` / `.loctable` / `.dat`）。Mach-O バイナリや sealed bundle はこのリストに含まれない（Phone.app / Wallet / Journal / fairplayd H2 は別アーティファクトで扱う。§4 参照）。
- `~iphone` を含むエントリは 1,008 件。含まないのは `TextInputUI.framework/KBLayouts_iPhone.dat` と `System/Library/Carrier Bundles/iPhone`（ディレクトリ指定）の 2 件のみ。
- 除外は「Watch スタック本体」「セルラー」「Phone.app・Wallet・Touch ID 関連」「SE 2 専用の規制表示」に限定し、非 Mach-O リソースは原則残す（phone idiom でのキー名露出・クラッシュを避けるため）。なお CoreTelephony.framework（162 件）はセルラー関連だが文字列リソースのみのため例外的に採用している。

## 1. 採用カテゴリ（997 件）

| # | カテゴリ | 件数 | 内容・採用理由 |
|---|---|---|---|
| 1 | 壁紙コレクション（`Library/Wallpaper/`） | 49 | Clownfish 24 件、iOS_17 23 件、`Collections~iphone.plist`・`DefaultWallpapers~iphone.plist` 各 1 件。phone idiom の WallpaperKit / PosterBoard が参照する `~iphone` 壁紙。**注意：SE 2 は 375w-667h@2x、N112 は 320w-568h@2x。7 Plus のときのようなリネーム・再宣言が必要か要確認（適応計画 §2「壁紙の論理サイズ」の行）。** |
| 2 | NanoUniverse.framework（Astronomy 壁紙アート） | 361 | `.art` 361 件（惑星 p01–p09 × 時刻バリアント等）。**残す。削ると PosterBoard がクラッシュループし、天体が欠落する（`run.tool` L1002–1004、適応計画 §2）。** |
| 3 | NanoTimeKit.framework（Kaleidoscope 壁紙アート） | 28 | `Kaleidoscope-Asset*.art` 28 件。**残す。削ると万華鏡が黒画面になる（同上）。** |
| 4 | WatchFacesWallpaperSupport.framework | 40 | `PlugIns/KaleidoscopePoster.appex` 配下 40 件。**残す。Watch 本体ではなくロック画面の壁紙ポスター拡張。** |
| 5 | Settings / DisplayAndBrightnessSettings.framework | 249 | 画面の明るさ設定のプレビュー画像。16 個の `~iphone.ca` バンドル配下のファイル（`.png` 201 件・`.caml` 32 件・`.xml` 16 件）で、`.ca` 自体はファイルではなくバンドルディレクトリ。phone idiom の設定 UI が参照する `~iphone` リソース。なお 16 バンドルのうち 8 個はホームインジケータ付きの `Modern-*`（Face ID 機向け）で、N112（ホームボタン機）では `Classic-*` が使われる見込み。 |
| 6 | CoreTelephony.framework | 162 | `Bifrost~iphone.strings` / `CBMessage~iphone.strings` / `InfoPlist~iphone.strings` 各 54 言語。**非 Mach-O リソースは残す。** CommCenter 本体は iPad 7 ドナー側のものを使い、セルラー機能自体は N112 では不要だが、文字列リソース欠損による設定 UI のキー名露出を避ける。 |
| 7 | StoreKitUI / MobileStoreUI / iTunesStoreUI.framework | 35 | StoreKitUI 12 件、MobileStoreUI 12 件、iTunesStoreUI 11 件。いずれも `~iphone` 画像リソース（ギフトカード・ストア UI 等）。 |
| 8 | ProgressUI.framework | 6 | `apple-logo*~iphone.png` 6 件。ブート／更新のプログレス画面のロゴ。無ければロゴが出ない（`run.tool` L1008、LOGO_FIX）。うち 4 件は iPhone XR（N84、1792h）向けで、汎用は `apple-logo@2x~iphone.png` と `apple-logo-black@2x~iphone.png` の 2 件。さらに `run.tool` L1085–1091 には、自機の 15.8.8 の `apple-logo*~iphone.png` を `cp -n` で補完する別処理がある（SE 2 側が優先）。 |
| 9 | その他フレームワークの `~iphone` リソース | 8 | PhotoLibraryServices 2 件、MobileIcons 2 件、Widgets 1 件、TextInputUI 1 件（`KBLayouts_iPhone.dat`）、PromotedContentUI 1 件、PhotoLibrary 1 件。**`KBLayouts_iPhone.dat` は必須。iPad userland には `KBLayouts_iPad.dat` しか無く、phone idiom ではキーボードが死ぬ（`run.tool` L1000–1001）。** |
| 10 | SpringBoard / IconsetResources / AccountSettings | 6 | `SpringBoard.app/DefaultIconState~iphone.plist` ほか 2 件（`DefaultIconState-375w-667h~iphone.plist` と **`DefaultIconState-568h~iphone.plist`（N112 の高さ 568 に一致）** を含む。計 3 件）、`IconsetResources.bundle/DefaultIcon-60@2x~iphone.png` 1 件、`AppleAccountSettings.bundle` の chevron 画像 2 件。**未決：`DefaultIconState-375w-667h~iphone.plist` は SE 2 の幅 375 向け。N112 は幅 320 のため残すか削るか未判断。** |
| 11 | ProductDocuments / Notices | 53 | `BuiltInApps.bundle/<言語>.lproj/builtinapps~iphone.html` 53 言語。内蔵アプリの法的表示。 |
|  | **採用合計** | **997** |  |

## 2. 除外カテゴリ（13 件）

| # | カテゴリ | 件数 | 除外理由 |
|---|---|---|---|
| 1 | ProductDocuments / RegulatoryImages | 10 | `RegulatoryInfo-D79AP-*` 8 件（A〜D 各 2 件）とインド BIS 規制表示 2 件（`IndiaBISMappings~iphone.plist`、`IndiaBISMarking@2x~iphone.png`）。**いずれも D79AP（SE 2）専用で N112 のものではない。**`IndiaBISMappings~iphone.plist` も SE 2 のモデル番号対応表とみられる。入れてしまうと誤った規制表示が出る恐れがある。iPad 7 ドナー側の J171 版が残る。 |
| 2 | Passbook.app（Wallet）関連 | 1 | `AppPlaceholders/Passbook.app/Library/SharedWebCredentials/wallet.apple.com~iphone.json`。N112 は NFC 無し・Wallet 不要のため Passbook.app 自体を除外する（§3）。 |
| 3 | BiometricKitUI.framework | 1 | `Enrollment-rings-alpha~iphone.mov`（Touch ID 登録チュートリアル動画）。N112 は Touch ID 非搭載のため不要。 |
| 4 | Carrier Bundles / iPhone | 1 | `System/Library/Carrier Bundles/iPhone`（ディレクトリ指定 1 件。実体はこの配下のバンドル群）。N112 はモデム無し・セルラー不要のため `build_cell_overlay` ごと除外（適応計画 §1(f)・§2）。 |
|  | **除外合計** | **13** |  |

## 3. このリストに含まれないもの（別アーティファクト・別途判断）

| 項目 | 扱い（N112） |
|---|---|
| Phone.app（MobilePhone.app＋ボイスメール・Spotlight appex） | **除外。** `se2_files_18.txt` には含まれない（`deps/se2_18/apps/` 側）。モデム無しのため不要。`e2a` 翻訳＋再署名も不要になる。 |
| Wallet（Passbook.app、18.6.2 IPSW） | **除外。** NFC 無しのため不要。同上。 |
| Watch スタック（Bridge.app＋約 190 のデーモン・プラグイン＋dyld キャッシュ由来の 45 フレームワーク） | **除外（`NO_WATCH` 相当）。** iPod は Watch ペアリング不可。`launchreg`（Watch スタックのためだけに要る launchd ジョブ登録）も不要になる。**ただし NanoUniverse / WatchFacesWallpaperSupport / NanoTimeKit の 3 フレームワークは Watch 本体ではなく壁紙アートのため §1 の通り残す。** |
| Journal（`artifacts/journal_se2_18.6.2_a10.tar.gz`） | **任意。** iPad 18.7.12 userland に Moments 系は既にある。入れてもよいが必須ではない（`run.tool` ではデフォルト ON、`NO_JOURNAL=1` で除外）。 |
| fairplayd H2（`artifacts/fairplayd.H2.se2_18.7.8_a10`） | **維持（別途）。** iPad userland の fairplayd.A2 は iPhone ハードで SAP セットアップが拒否される（HTTP 500）ため、SE 2 の H2 を A2 として差し替える。`se2_files_18.txt` には含まれない。 |
| ControlCenterUI `DefaultModuleSettings~iphone.plist` | **意図的に含めない（`run.tool` L1012–1017）。** 18 の Control Center はモジュールごとに `gridSize` 文字列を読むが、17 世代のファイルは `size` の幅・高さ dict 形式のため、`SBHIconGridSizeClassSet` 初期化で SpringBoard が abort する。18 SE 2 には該当ファイル自体が無い。18 自身の `DefaultModuleSettings.plist` を使う。 |

## 4. 低〜中リスクの注意点

### (a) phone idiom の参照欠損

- このリストは「iPad 18.7.12 root に無い `~iphone` ファイル」の抽出であり、**iPad root に `~iphone` 以外の名前で存在するファイルの phone idiom 対応はカバーしない。** phone idiom でしか参照されないキー・画像が iPad 側に欠けていると、設定／UI に生のキー名（例：`CONTACTS_TITLE`）が出るか、クラッシュする。
- `get_se2_18_files` は OTA の `post.bom` から空の `<言語>.lproj` フォルダも再作成する（`tools/se2_18/ota_dirs.py`、`run.tool` L692–697）。これが無いと Phone.app でキー名露出が起きた実例がある（`run.tool` L694–695）。**N112 では Phone.app を除外するため同症状の発生箇所は減るが、他アプリでも同種の欠損は起こり得る。** 採用分の壁紙コレクションにも `Localizable.loctable` が 2 件（Clownfish / iOS_17 各 1 件）含まれており、壁紙名ローカライズ等に空フォルダ再作成が関係し得る。Linux 移植時は `ota_dirs.py` 相当のフォルダ再作成を忘れないこと。**また `ota_dirs.py` はパターンに一致したディレクトリをそのまま作るため、N112 で除外する RegulatoryImages / Passbook.app / BiometricKitUI / Carrier Bundles の空ディレクトリが残らないよう抽出パターンの調整が必要。**

### (b) passd / Setup Assistant の挙動

- Wallet（Passbook.app）を除外しても、iPad 7 ドナー由来の `passd` 自体は userland に残る見込み（iPadOS にも Apple Pay があるため）。passd が Wallet アプリ不在でどう振る舞うかは未確認。
- **Setup Assistant は phone idiom で Apple Pay / Wallet のセットアップ手順を提示する可能性がある。** Passbook.app 不在でその手順がスキップされるか、エラーで止まるかは未確認。ブート実証の第1段（アクティベーション画面表示または SSH 到達）では表面化しない可能性があるが、実用化トラックでは要検証。Activation Lock の問題（適応計画 §3）と合わせて、Setup Assistant まわりは未検証事項として扱うこと。

### (c) biometrickitd / coreauthd の挙動

- Touch ID 関連ファイルを除外しても、**iPad 7 の 18 ルートと 17 sepOS は Touch ID 搭載機前提**のため、mesa（指紋センサー）不在の N112 で `biometrickitd` / `coreauthd` / Setup Assistant が引っかからないか検証が必要（適応計画 §2「不要な部分」の Touch ID の行）。
- 関連パッチとして `build_overlay` 内の ModuleACM パッチ（`bl setData:type:error:` → `mov w0,#1`。18 の coreauthd が送る Stolen Device Protection 設定を 17 sepOS が拒否する問題）と lockdownd パッチ（Trust this computer の評価ポリシー変更）は、Touch ID 除外とは独立に必要とみられる。N112 でも流用する方針だが、mesa 不在との相互作用は未検証。

### (d) 壁紙の論理サイズ（再掲）

- §1 カテゴリ 1 の通り、壁紙コレクションは 375w-667h@2x（SE 2 サイズ）。N112 は 320w-568h@2x。7 Plus のときのようなリネーム・再宣言が必要か、スケーリング／クロップで済むかは要確認。`DefaultIconState-568h~iphone.plist` がリストに含まれているのは好都合（N112 の高さ 568 に一致）。

### (f) Linux 移植時の抽出まわりの注意

- **パーミッション：** `ipsw` は OTA ファイルを 750/640 で展開するため、`run.tool` L727 の通り `chmod -R u+rwX,go+rX,go-w` で 755/644 に直す処理が必須。Linux 移植時も同等の処理を入れること。
- **完全性チェックの書き換え：** `run.tool` L691–692 は `Carrier Bundles/iPhone/Default.bundle` の存在を必須チェックしている。N112 ではキャリアバンドルを除外するため、このチェックは移植時に書き換えが必要。代わりの必須チェックは `KBLayouts_iPhone.dat`（同 L691、残す）のみになる。

### (g) 抽出ルールの限界

- `run.tool` L1005 のコメントは「the 460 `~iphone` resources」と書いているが、**実測は 1,010 エントリ（`~iphone` 含有は 1,008 件）で、コメントは旧版のままである。** 適応計画ドキュメント末尾の訂正履歴で既に「約 460 は誤り」と訂正済み。本リストの件数は `se2_files_18.txt` の実測に基づく。
- このリストは SE 2 の **18.7.8 OTA** 由来。ドナーの iPad 7 は 18.7.12 で、バージョン差（22H352 vs 22H390）による `~iphone` リソースの差分は未評価。18.7.12 の SE 2 相当リソースが別途必要になる可能性は低いとみられるが、未確認。

## 5. 集計（検証方法）

`se2_files_18.txt` に対する集計コマンドの結果（読み取りのみで実施。ファイルの実行・コピーはしていない）：

- 総エントリ数：1,010（`wc -l` 実測）
- 拡張子別：`.art` 429 件、`.png` 260 件、`.strings` 162 件、`.html` 53 件、`.caml` 42 件、`.HEIC` 24 件、`.xml` 21 件、`.plist` 13 件、`.loctable` 2 件、`.mov` 1 件、`.json` 1 件、`.dat` 1 件、拡張子なし（ディレクトリ指定）1 件。合計 1,010 件。
- 採用 997 件の内訳：壁紙 49 ＋ NanoUniverse 361 ＋ NanoTimeKit 28 ＋ WatchFacesWallpaperSupport 40 ＋ DisplayAndBrightnessSettings 249 ＋ CoreTelephony 162 ＋ StoreKitUI 12 ＋ MobileStoreUI 12 ＋ iTunesStoreUI 11 ＋ ProgressUI 6 ＋ その他フレームワーク 8 ＋ SpringBoard 等 6 ＋ Notices 53 ＝ 997。
- 除外 13 件の内訳：RegulatoryImages 10 ＋ Passbook 1 ＋ BiometricKitUI 1 ＋ Carrier Bundles 1 ＝ 13。
- 997 ＋ 13 ＝ 1,010 で一致。
- 内訳の細部（実測）：NanoUniverse 361 件は `p01`–`p09` × `i00`–`i23` の `-a/-n/-c/-e` バリアント 360 件＋`p07-g-calliope~iphone.art` 1 件。CoreTelephony は 54 言語（3 種の strings × 54）、Notices は 53 言語で、差は `es_US.lproj`（CoreTelephony 側のみ）。DisplayAndBrightnessSettings は `.png` 201 件・`.caml` 32 件・`.xml` 16 件（`.ca` は 16 個のバンドルディレクトリ）。

## 訂正履歴

- 2026-12-20（初版）：`se2_files_18.txt`（1,010 エントリ）を分類し、N112 版オーバーレイリストを作成。採用 997 件／除外 13 件。
- 2026-12-20（Antigravity レビュー反映）：指摘 6 件＋抜け 5 件を実コードで検証し、すべて正しいことを確認して修正。RegulatoryImages の内訳（D79AP 8 件＋インド BIS 2 件）、SpringBoard「ほか 2 件」、適応計画ドキュメントに §8 は無いこと（訂正履歴は末尾の無番号セクション）、DisplayAndBrightnessSettings の `.ca` はバンドルディレクトリであること、結論の除外基準の要約と §2 の不整合、`run.tool` 行番号 4 箇所（LOGO_FIX L1008、KBLayouts L1000–1001、DefaultModuleSettings L1012–1017、ota_dirs L692–697）。追加した注意点：壁紙の `.loctable` 2 件と除外ディレクトリの空フォルダ再作成、ProgressUI の XR 向け 4 件と 15.8.8 自機ロゴの `cp -n` 補完、展開パーミッション 750/640→755/644、Carrier Bundles 完全性チェックの書き換え、Journal のデフォルト ON、DefaultIconState-375w-667h の扱い未決。誤読と判明した指摘は無し。
