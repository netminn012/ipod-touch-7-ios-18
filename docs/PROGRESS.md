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

検証 A（13 件注入）は bundle ID 集合が prebuilt の 241 件と完全一致し、検証 B（N112 用 10 件注入）は 238 件（228＋10）になりました。**ただし機能的には未完成です。** クロスバージョン fixup で解けないポインタが A で 192 件、B で 53 件残り、診断モードでは 0 置換のためそのままでは動作しません。クリーンモードでは最初の未解決ポインタで abort します。17.7→18.7 でコード自体が変わりすぎており、窓照合も関数レベル照合も半分ほどしか解けませんでした。不足 3 件（AppleCS42L81Audio、AppleCS35L19Amp、AppleMultitouchSPIN102）は供給源が N112 15.8.8 のみで未注入です。なお、検証の過程で出力の `__PRELINK_INFO.__info` セクションが旧アドレスを指したままになる不具合が見つかり、修正済みです（`ipsw kernel kexts` で 241 件／238 件を返すことを確認）。詳しくは `docs/kc-tool-equivalent.md` を見てください。**2026-12-28 の二相化 fixup で未解決ポインタは A で 192 件→102 件、B で 53 件→42 件に改善しました（`tools/kc-tool/kctool.c` は 2,448 行）。不足 3 件は供給しないと決定しました（Darwin 21 バイナリの Darwin 24 への移植はルール違反、防御可能な供給源なし。音声・タッチなしでも SpringBoard／SSH 到達は plausible）。LZSS は `complzss` で作成でき、署名 im4p は VM では作れないことを確認しました。クリーンモードは依然として出力拒否のため、ブート可能な kernelcache はまだ作れていません。詳しくは `docs/kctool-fixup-report.md` を見てください。**

### KPF パッチの適合性

純正 18.7.12 kernelcache に対して静的に確認しました。KPF が探す kext 3 件（APFS、sandbox、AppleMobileFileIntegrity）はいずれも存在し、`ipad6_ipados18` ゲートは Darwin 24 とモデル名で判定され、iPod9,1 パッチにより N112 でも真になります。APFS 用のアンカー文字列も存在し、ビルド済み KPF に `iPod9,1` が含まれていることも確認済みです。**2026-12-28 に graft パターンの静的照合も PASS しました（`xnu_pf_maskmatch`＋両コールバックを忠実に再現：`apfs_graft_new` は VA `0xfffffff0066a78ac` で 1 件のコールバック通過、`handle_fsioc_graft_new` は VA `0xfffffff006709244` で 1 件のコールバック通過。root-hash／graft-Image4 のアンカー文字列の xref も近傍に確認）。ただしこれは静的確認であり、真の適合確認はブート時のみです。**詳しくは `docs/kc-tool-investigation.md` の KPF 節と `docs/predevice-loose-ends.md` を見てください。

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

## 2026-12-28 の進捗（実機接続直前までの VM 作業）

すべて Linux の仮想マシン内での作業で、実機への接続・書き込み・復元・ワイプは行っていません。

### DT v3（dt_add17/18 マージ）と v4（e-apfs 適用）

dt_add17/18 を v2 ドラフトにマージして v3 を作りました（`build/devicetree/DeviceTree.n112-ios18-draft-v3.bin`、138,212 バイト、SHA-256 `bb8364fd…`、独立検証 33 PASS / 0 FAIL）。e-apfs／RD17 分割の判断（分割＋e-apfs ON）により、v3 に e-apfs を 1 件追加した v4 を作りました（`build/devicetree/DeviceTree.n112-ios18-draft-v4.bin`、138,252 バイト、SHA-256 `76359708…`、独立検証 11 PASS / 0 FAIL、v3→v4 の差分は e-apfs 追加 1 件のみ）。v3 は未分割 Data でのテスト起動用に残します。v4 は分割済み前提で、未分割 Data では起動しません。詳しくは `docs/devicetree-report.md` の v3／v4 節を見てください。

### 15-files 抽出

N112 15.8.8 IPSW から 15-files オーバーレイを抽出しました。108 ファイル／10 グループ（`build/15-files/files/`、8.2 MB）、適用可能なグループの欠落は 0 件です。Wi-Fi は BCM4345 の `C-43452__s-A3/`（`baccus-2.trx/.clmb/.txcb`＋`.txt` 2 件）と `baccus-2-PlatformConfig.plist`、カメラは 8MP（3264×2448、背面センサー `0x0229`、前面 `0x0190`）、AOP は `aopfw-n112aop.im4p` です。**thermalmonitord は N112AP ハッシュ `0xec58b0` を 18.7.12 バイナリの実コードから再導出し、iPhone 7 スクリプトの既知 4 値をすべて再現して検証したうえで、5 ワード（20 バイト）のみ変更のパッチ済みバイナリを生成・検証しました**（`build/15-files/thermalmonitord/thermalmonitord.18-n112-patched`、SHA-256 `cf1b896f…`、722,144 B）。残る未解決事項：thermal plist に UPO 値が無い（fallback `-1` のままか別経路か要決定）、Wi-Fi PlatformConfig の dext 内配置の未決定、パノラマ ACT 値未調査、カメラ `hasFlash: True` の要確認、パッチ済みバイナリの未署名（ad hoc 再署名が必要）。詳しくは `docs/15-files-report.md` を見てください。

### kctool fixup（二相化）

vtable アライメントの二相化（フェーズ1で `match_vtable` を無効化して失敗を defer し、フェーズ2でバインディングキャッシュ完成後に全件リトライ）により、未解決ポインタは検証 A で 192 件→102 件、検証 B で 53 件→42 件に改善しました。C 実装は Python v5 プロトタイプと完全一致（90 値すべて解決、0 漏れ、0 余分）。不足 3 件（AppleCS42L81Audio、AppleCS35L19Amp、AppleMultitouchSPIN102）は供給しないとの決定は 2026-12-28 に撤回され、再調査中です。LZSS は `complzss` で作成でき、署名 im4p は VM では作れないことを確認しました。クリーンモードは依然として出力拒否のため、ブート可能な kernelcache はまだ作れていません。詳しくは `docs/kctool-fixup-report.md` を見てください。

### KPF graft パターンの静的照合、Cryptex 器の最終確認、署名再確認

KPF の 2 つの graft パッチを実 18.7.12 kernelcache に対して静的に照合し、両方ともコールバック通過を確認しました（上記の「KPF パッチの適合性」を参照）。Cryptex 器は部品レベルで最終確認しましたが、**ステージング中の apticket はダミーのままです（111 バイトのプレースホルダ、SHA-256 `102a42bf…`）。実機由来の実物 IM4M への差し替え（G-5）が必須で、ダミーのまま実機に置いてはいけません。** またステージング中の DT は v2 のままで、`scripts/stage_xystem.sh` が v2 をハードコードしているため、実機使用前に v4 への再ステージングが必要です。15.8.8 の署名は 2026-12-28 12:23:44 JST 時点で signed: True（唯一の署名バージョン）でしたが、これは情報のみで、実機工程の直前に必ず再確認します。詳しくは `docs/predevice-loose-ends.md` を見てください。

### prebuilt kernelcache の直接利用の評価

iPhone 7 プロジェクトの prebuilt kernelcache（`refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p`、展開後 51,085,312 バイト、SHA-256 `dd4a97d8…`）を、kctool で自作する代わりに N112 の起動用としてそのまま使う案を評価しました。**結論：ステージ 1（ヘッドレス SSH 起動の試行）には使用可。ただし不足あり。** 現時点でブート可能な kernelcache はこれしかありません。ドナーと同一カーネル（Darwin 24.6.0、xnu-11417.140.69.706.66）で、kext は 241 件（stock 228＋注入 13、削除 0）。セグメント比較では 14 件がバイト一致し、差分は `__TEXT` のヘッダ領域 60 バイト、`__TEXT_EXEC` の 51 バイト（9 箇所の小パッチ）、`__PLK_TEXT_EXEC` の 28 バイト（3 箇所、うち 2 関数は `return 0` にスタブ化）のみで、カーネル本体のコードはドナーと同一です。KPF graft のアンカー 2 箇所もドナーと同一のため、graft 静的照合の結果がそのまま移行します。N112 の 10 件のうち 9 件が prebuilt にあり、不足は TopCase（ハプティクス）のみ。iPhone 7 専用の 4 件（CS42L71Audio、CS35L26Amp、MaggieARCAudio、HIDTransportUART）は、IONameMatch が N112 DT の compatible 文字列（`cs42l81`／`cs35l19`）と一致せず、起動しないことを実測で確認しました。不足 3 kext は prebuilt にも無く、別途調査中です。署名は素の IM4P（KBAG・マニフェストなし）で、インストール時に実機由来の IM4M で再ラップするため、kctool 製の無署名 im4p と同じ扱いです。WiFi については、18 の dext バイナリに BCM4345 用チップマネージャ（`AppleBCMWLANChipManagerPCIe43452`）が入っていることを確認しましたが、ファームウェアは 15-files からの供給が必要で、PlatformConfig の配置は未決定のままです。詳しくは `docs/prebuilt-kernelcache-evaluation.md` を見てください。

## 未解決・未着手

残っている課題は README の Todo を見てください。大きなものは、**kctool のクロスバージョン fixup の未解決ポインタ（2026-12-28 の二相化で検証 A で 102 件、B で 42 件まで改善したが、クリーンモードは依然として出力拒否。ブート可能な kernelcache はまだ作れていない。ただし 2026-12-28 の prebuilt 評価により、iPhone 7 プロジェクトの prebuilt kernelcache がステージ 1 の起動用として使用可（不足あり）と判明。詳細は `docs/prebuilt-kernelcache-evaluation.md`）**、sep_racer の入手（ユーザーの PC 経由）、実機前のゲート（G-2 署名再確認、G-4 バックアップ、G-5 onboard blob ダンプ＝実物 IM4M の取得、G-6 空き 20GB 以上）、RD17 分割の実機実行（e-apfs／RD17 分割の判断は 2026-12-28 に分割＋e-apfs ON で決定済み、v4 適用済み。実行前に jailbreak 済み 15 環境から `bk_files` の事前カウントを行う）、Antigravity レビューの再実施（クォータ回復後）、Activation Lock への対応です。残る VM 側の小作業は、thermal UPO 値の決定、Wi-Fi PlatformConfig の配置決定、Xystem の v4 への再ステージング、sep-firmware の抽出です。kernelcache の表示ドライバ 4 件の確認と `dt_tool.py` の再現確認、N112 IPSW の取得、dt_add 移植、SE 2 リスト、RD17 精査、sepOS 準備、iBoot64Patcher の実適用、ドキュメント指摘の修正、kctool の構築と検証 A／B（bundle ID 集合の一致まで）は 2026-12-20 に完了しました。15-files 抽出、KPF graft パターンの静的照合、Cryptex 器の最終確認、署名再確認は 2026-12-28 に完了しました。
