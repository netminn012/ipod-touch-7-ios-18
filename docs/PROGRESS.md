# 進捗（2026-12-20 時点）

ここでは 2026-12-20 時点の進捗を詳しく書きます。すべて Linux の仮想マシン内での作業で、実機への書き込みや復元、ワイプは行っていません。

## 完了したもの

### rootfs と Cryptex の復号・展開

iPad 7 の iPadOS 18.7.12 に含まれる、AEA で暗号化されたディスクイメージを復号し、APFS イメージを展開しました。rootfs は 384,466 ファイル、Cryptex は 2,899 ファイルです。詳しくは `docs/stageA-rootfs-report.md` を見てください。

### KPF の iPod9,1 対応ビルド

palera1n の KPF に iPod9,1 対応のパッチを当て、ビルドしました。成果物は `build/tools/kpf/checkra1n-kpf-pongo` です。パッチは `patches/kpf-ipod9_1.patch`、手順は `docs/kpf-patch-notes.md` にあります。

### Pongo.bin と jbinit のビルド

Turdus の Pongo.bin と、jbinit の `ramdisk.dmg` / `binpack.dmg` を自分でビルドしました。ハッシュ値は `logs/pongo-artifacts.sha256` と `logs/jbinit-artifacts.sha256` にあります。手順は `docs/pongo-evaluation-report.md` と `docs/jbinit-build-report.md` を見てください。

### trustcache v2 の形式の解明

trustcache v2 の形式を解明しました。ヘッダーは 24 バイト、エントリも 24 バイトで、cdhash は CodeDirectory の SHA-256 の先頭 20 バイトです。119 個のエントリをすべて実際のバイナリと照合して確認しました。ツールは `scripts/parse_trustcache.py` と `scripts/cdhash_check.py` です。

### dyld と apticket の検証経路の解析

dyld が graft の前に apticket を検証しないことを確認しました。検証が行われるのはカーネル側の graft システムコール（549）だけです。ただし dyld は apticket のバッファを AMFI にも渡すため、AMFI 側でマニフェストの検査が行われるかどうかはまだ確認できていません。

### iBoot64Patcher の静的再現と実適用

復号した LLB に対して、sigcheck のパターンと `find_check_bootmode` を Python で再現しました。**2026-12-20 に iBoot64Patcher をソースからビルドし、復号済み LLB のコピーに適用しました。終了コード 0 で、パッチは 2 点・8 バイトのみ。sigcheck は静的再現と位置・内容ともに完全一致（0x10b64、`movz x0, #0`）し、debug_enabled（0x1279c、`movz x0, #1`）も初めて確認しました。原本は無改変です。** `scripts/iboot64_sigcheck_py.py`、`scripts/find_check_bootmode_py.py`、`docs/ibootpatcher-static-repro.md` §6 を見てください。check_bootmode の実適用（iBootPatch2）はまだで、Antigravity レビューもクォータ切れで未実施です。

### DeviceTree ドラフト v2

N112（iOS 15.8.8）の DeviceTree を土台に、J171（iPadOS 18.7.12）のノードを移植したドラフト v2 を作りました。phandle の衝突 5 件を修正し、221 項目のチェックがすべて通りました。成果物は `build/devicetree/DeviceTree.n112-ios18-draft.bin` で、詳しくは `docs/devicetree-report.md` を見てください。**2026-12-20 に `dt_tool.py` の再現コマンドを実行し、出力が v2 とバイト完全一致（SHA-256 `5cdc9d6c…`、137,032 バイト）であることを確認しました。**

### 表示まわりの調査

DeviceTree にはパネルのタイミング情報が無いため、画面の解像度が原因でブートが止まることはありません。**2026-12-20 に iPad 7 の iPadOS 18.7.12 kernelcache を展開して 4 つのドライバを確認しました（IPSW 全量は落とさず HTTP Range 部分取得、展開先は .gitignore 済みの `build/kernelcache/`）。結果は 2 件有り・2 件無し：MIPI DSI ホスト（`AppleSynopsysMIPIDSI`、`mipi-dsim-1,synopsys` にマッチ）とバックライト lm3534（`AppleLMBacklight`）は有り、パネル pinot（`pinot` は全 48MB 中 0 件）と表示 PMU chestnut（`chestnut` / `display-pmu` は 0 件）は無し。したがって N112 パネルが映る見込みは低く、ヘッドレス起動（SSH）が現実的な第1段の到達点になります。**詳しくは `docs/display-investigation.md` §4 を見てください。

### F-1 の解決

iOS 15 のベースは rootless のままで、`palera1n -fp` を使って iPadOS 18 の fakefs を起動できることが分かりました。rootfull 化もワイプも必要ありません。詳しくは `docs/f1-resolution-report.md` を見てください。

### iPhone 7 iOS 18 手法の N112 適応計画（Stage G）

amy-and-nicole による iPhone 7 への iOS 18 移植の方法を、N112 に当てはめた計画を作りました。Antigravity による検証も受け、指摘 16 項目を反映しています。訂正の履歴は同ドキュメントの §8 にあります。`docs/iphone7-ios18-adaptation.md` を見てください。

### kc_tool 構築法の調査と kext 差分

`kc_tool` は作者の非公開・自作ツールで、公開リポジトリのどこにもソース・バイナリは無いことが分かりました。入手経路は作者への問い合わせか、自前での同等ツール構築の二択です。自前構築の出発点は `tools/iphonese-ios16/patchsrc/kextport.c` です。**2026-12-20 に prebuilt と純正 kernelcache の kext 差分を取りました。kc_tool の注入は 13 件のみで削除は 0 件（純粋に加算のみ）。表示ドライバ 2 件（ApplePinotLCD、AppleChestnutDisplayPMU）が含まれており、N112 で表示を出すには同じ 2 件の注入が必要になります。** 詳しくは `docs/kc-tool-investigation.md` を見てください。

### kc_tool 自前版（kctool）の構築と検証

作者への問い合わせはせず、自前で同等ツールを作りました（`tools/kc-tool/kctool.c`、2028 行）。kextport.c を土台に、対象リストを N 件に一般化し、W1 の実測方式（新規セグメント `extra 0`＋`scratch` を旧 `__PRELINK_INFO` 位置に挿入し、`__PRELINK_INFO` を後ろへ移動して拡張）で注入します。ドナーは iPhone 7 の 17 ポート kernelcache（kc17、Darwin 23.6.0＝17.7 ベース）で、13 件はバージョンまで prebuilt と全件一致することを確認済みです。

検証 A（13 件注入）は bundle ID 集合が prebuilt の 241 件と完全一致し、検証 B（N112 用 10 件注入）は 238 件（228＋10）になりました。**ただし機能的には未完成です。** クロスバージョン fixup で解けないポインタが A で 192 件、B で 53 件残り、診断モードでは 0 置換のためそのままでは動作しません。クリーンモードでは最初の未解決ポインタで abort します。17.7→18.7 でコード自体が変わりすぎており、窓照合も関数レベル照合も半分ほどしか解けませんでした。不足 3 件（AppleCS42L81Audio、AppleCS35L19Amp、AppleMultitouchSPIN102）は供給源が N112 15.8.8 のみで未注入です。なお、検証の過程で出力の `__PRELINK_INFO.__info` セクションが旧アドレスを指したままになる不具合が見つかり、修正済みです（`ipsw kernel kexts` で 241 件／238 件を返すことを確認）。詳しくは `docs/kc-tool-equivalent.md` を見てください。

### KPF パッチの適合性

純正 18.7.12 kernelcache に対して静的に確認しました。KPF が探す kext 3 件（APFS、sandbox、AppleMobileFileIntegrity）はいずれも存在し、`ipad6_ipados18` ゲートは Darwin 24 とモデル名で判定され、iPod9,1 パッチにより N112 でも真になります。APFS 用のアンカー文字列も存在し、ビルド済み KPF に `iPod9,1` が含まれていることも確認済みです。ただし maskmatch の命令パターンは静的には検証できないため、真の適合確認はブート時のみです。詳しくは `docs/kc-tool-investigation.md` の KPF 節を見てください。

### N112 iOS 15.8.8 IPSW の取得と dt_add 移植

N112 の iOS 15.8.8 IPSW を全量（5,013,514,038 バイト）取得し、SHA-256 が ipsw.me 公表値と一致することと、2026-12-20 時点で署名されていることを確認しました。J171 17.7 の DT も Range 取得しました。**dt_add17.py / dt_add18.py を N112 向けに移植し、Linux 用の Python 版を一から書きました（`scripts/dt_add17_n112.py`、`scripts/dt_add18_n112.py`）。移植したプロパティ 17 件はすべてドナーとバイト一致し、phandle の重複は 0 件です。** ただし v2 ドラフトには ave reg の 5 本目や PROPS 類などが未移植であることが分かりました。マージは 2026-12-28 に v3 として適用済みです（`build/devicetree/DeviceTree.n112-ios18-draft-v3.bin`、独立検証 33 PASS / 0 FAIL）。詳しくは `docs/dt-add-port.md` と `docs/devicetree-report.md` の v3 節を見てください。副次発見として、`data/dt_n112.json` の AAPL,phandle は 95 ノードでバイナリと不一致（`dt_parse.py` の文字列化バグ）で、phandle は JSON を見てはいけません。

### SE 2 オーバーレイリスト

SE 2 のファイル一覧（1,010 エントリ）を分類し、N112 向けの採用・除外リストを作りました。採用 997 件、除外 13 件です。NanoUniverse、WatchFacesWallpaperSupport、NanoTimeKit はロック画面の壁紙アートのため残し、非 Mach-O リソースも残します。Watch スタック本体、Phone.app、Wallet、Touch ID 関連は除外です。詳しくは `docs/se2-overlay-list.md` を見てください。

### RD17 ゲートの精査

RD17 の `bk_files` ハードゲートを精読しました。数えるのはアクティベーションレコードだけでなく、Data 直下の 6 経路と UUID ごとの activation_records 等の合計で、読み取りに成功した通常ファイルのみです。`activation_records` が無くても他の経路にファイルがあればゲートは通ります。`bk_files == 0` の主因は fakefs のマウント失敗です。ゲートは REAL_SPLIT ビルド限定で、停止しても分割せず 30 秒後に再起動するだけの安全な動作です。詳しくは `docs/rd17-investigation.md` を見てください。

### カスタム sepOS の検証準備

カスタム sepOS のレシピは N112 にも流用できますが、VM 内で今すぐ実行できる状態ではありません。不足は `img4`、Linux 版 `lzvn`、sep-firmware 2 本の取得などです。N112 は Touch ID が無くホームボタンも SEP 非依存のため、まず stock の j171 sepOS（18.7.12）を試すのが筋で、カスタム sepOS は stock が失敗した場合の第2候補です。詳しくは `docs/custom-sepos-prep.md` を見てください。

### ドキュメント指摘の修正

1 回目の Antigravity レビューで出た残りの指摘 5 件を直しました。trustcache エントリの定義を 4×u8 に訂正、KPF の行番号を現行 3,172 行版に更新、runbook の抜け（mount_tmpfs /mnt5、BSD sed、img4 コマンドと宛先サブディレクトリ、スライス番号の決め打ち）を修正、Pongo／jbinit の未完了扱いを完了に更新、容量見積もりから rootfull コピー約 5GB を除きました（合計は約16〜18GB から約13〜15GB に）。

### Antigravity レビューのクォータ切れ

2026-12-20 の作業中、Antigravity のクォータが切れました（429 RESOURCE_EXHAUSTED、リセットは約 167 時間後、2026-12-27 頃）。kc_tool 調査、SE 2 リスト、カスタム sepOS 準備のレビューはクォータ切れの前に完了しましたが、kernelcache／表示ドライバ、RD17、dt_add 移植、iBoot64Patcher、ドキュメント指摘修正のレビューは未実施です。クォータ回復後に再実施する必要があります。

## 未解決・未着手

残っている課題は README の Todo を見てください。大きなものは、**kctool のクロスバージョン fixup の未解決ポインタ（検証 A で 192 件、B で 53 件）の解消**、不足 3 件（AppleCS42L81Audio、AppleCS35L19Amp、AppleMultitouchSPIN102）の供給源、sep_racer の入手、実機前のゲート（G-4、G-5、G-6）、RD17 分割の実機実行（e-apfs／RD17 分割の判断は 2026-12-28 に分割＋e-apfs ON で決定済み、v4 適用済み）、Antigravity レビューの再実施（クォータ回復後）、Activation Lock への対応です。kernelcache の表示ドライバ 4 件の確認と `dt_tool.py` の再現確認、N112 IPSW の取得、dt_add 移植、SE 2 リスト、RD17 精査、sepOS 準備、iBoot64Patcher の実適用、ドキュメント指摘の修正、kctool の構築と検証 A／B（bundle ID 集合の一致まで）は 2026-12-20 に完了しました。
