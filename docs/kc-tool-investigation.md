# kc_tool 構築法の調査

作成: 2026-12-20。調査範囲は読み取りのみ（`refs/iphone-7-7p-ios-18/` は実行リスク検査でブロック中のため、実行・ビルド・コピー禁止）。
関連: `docs/iphone7-ios18-adaptation.md` §1(a)。

## 結論

- **`kc_tool` は作者 amy-and-nicole の非公開・自作ツールで、公開リポジトリのどこにもソース・バイナリは無い。元の `kc_tool` の入手・ソース再現は公開情報だけでは不可能（同等機能の再実装は別）。**
- 入手経路は二択：(a) 作者への問い合わせ（GitHub issue で公開の可否を聞く）、(b) 自前で同等ツールを構築する。
- 自前構築の出発点はプロジェクト内にすでにある：`tools/iphonese-ios16/patchsrc/kextport.c`（prelinked kext の graft）と `audioport.py` の `KC` クラス。**18.7.12 kernelcache の形式は実測済みで FAT＋MH_EXECUTE＋`__PRELINK_*`（`LC_FILESET_ENTRY` 無し）のため、kextport.c の形式面の障壁は無い。** 残る実課題は `__PRELINK_INFO` 末尾のゼロパディング容量（実測 3,633 バイトのみ）と、dst に渡す前の FAT ヘッダ除去である。

## 特定できたこと

### 1. kc_tool は非公開であることの直接証拠

- iOS 16 ポートのリポジトリ（`amy-and-nicole/iphone-7-7p-ios-16`）の README に明記されている：
  > "Custom tooling was developed to transfer kernel drivers between kernelcaches, extract libraries from the dyld cache, and unpack/patch/repack SEP firmware. (Currently, the output artifacts are shipped rather than the tools.)"
  > "While AI was used to write the tooling, ..."
  すなわちカーネルドライバ転送ツールは AI を使って自作したもので、成果物（prebuilt kernelcache）のみ配布し、ツール自体は出していない。
- `kc_tool` という名前が出るのは README／`run.tool` のコメントのみ。出現箇所：
  - `iphone-7-7p-ios-18/README.md`: "That kernelcache is the iPad 7's, with the iPhone 7 drivers moved in by `kc_tool`."
  - `iphone-7-7p-ios-17/README.md`: "That kernelcache is the iPad 7's, with the iPhone 7 and iPhone 8 drivers (modems, audio codec, camera, proximity, charger) moved in by `kc_tool`."
  - `iphone-7-7p-ios-18/run.tool` L11–15：カーネルは "kc18 run 9c"（Intel）と "run 9d"（Qualcomm）。"Older kernels: kc18/build/kernelcache_run*.im4p (KC_FILE=...)"。
  - `iphone-7-7p-ios-17/run.tool` L8：`kc17/PORT_LOG.md` を参照。
- 公開リポジトリ全 5 件（`iphone-7-7p-ios-16/17/18`、`ipad-pro-2-ios-18`、`ipad-1-ios-7`）を GitHub API 経由で確認した範囲では、`kc_tool` のソース・バイナリはどこにも無い。
  - 16 リポジトリの `src/` は `metal shim.m` と `sep patch.zsh` のみ。
  - `ipad-pro-2-ios-18` の `src/` は `aea`、`camfix`、`p2tool` のみ。`p2tool.c` は DeviceTree パッチ＋Mach-O への `LC_LOAD_WEAK_DYLIB` 追加＋指定オフセットのバイト置換を行うツールで、kernelcache とは無関係。
  - `ipad-pro-2-ios-18` の README も kernelcache は "iPad 7's kernelcache + A10X kexts from tvOS kernelcache" と prebuilt の説明だけで、構築法の記載は無い。

### 2. kc_tool の入出力（間接証拠からの推定）

- 入力（ベース）：iPad 7 18.7.12（22H390）の kernelcache。
- 入力（ドナー）：「iPhone 7 の 17 ポート最終カーネルの全 kext」（`run.tool` L11–14）。display、PMU、チャージャー SN2400＋C26、ホームボタン、haptics、audio、Prox、IOBorealisOwl。なお Touch ID は「iPad 7 17.7 スタック」（`run.tool` L12）で、iPhone 7 由来の kext とは別系統である。
- 出力：LZSS 圧縮の im4p。モデムで 2 ビルド（Intel＝18 自身の ICE スタック、Qualcomm＝iPad Pro 2 17.7.11 の MAV ベースバンドスタック）。**圧縮方式の変換が起きている**：純正 iPad 7 18.7.12 kernelcache は LZFSE 圧縮（17,218,386 B）だが、prebuilt の `kernelcache.im4p`（23,563,877 B）と `kernelcache_qc.im4p`（23,898,301 B）はいずれも `complzss`（LZSS）。kc_tool（または再パック工程）で LZFSE→LZSS に変換されている。
- 系譜は 16→17→18 の反復：16 は iPad 7 16.6.1 ベースに iPhone 8・15.8.8・iPad Pro 2 由来の kext、17 は iPad 7 17.7 ベースに iPhone 7/8 の kext、18 は 17 ポート最終カーネルの全 kext。**15.8.8 の kext を直接 18 に載せるのではなく、17 を経由して追従させた kext を移植している**（`iphone7-ios18-adaptation.md` §1(a) の警告と一致）。
- 作業ディレクトリ名は `kc16`／`kc17`／`kc18` とみられる。`run.tool` のヘッダーが参照する作者ローカルのパス（`~/Documents/iPhone 7 iOS 17/run/run.tool`、`~/Documents/iPad Pro 2 iPadOS 18`）と `../NOTES.md`・`../PORT_LOG.md` はリポジトリ内に存在しない（`iphone7-ios18-adaptation.md` の訂正注記と一致）。

### 3. 自前構築の出発点（プロジェクト内の既存資産）

#### kextport.c（`tools/iphonese-ios16/patchsrc/kextport.c`、1543 行）

- pwnerblu の iphonese-ios16 由来。「graft prelinked kexts between arm64 kernelcaches」。
- やること：送信側（src）kernelcache から **ハードコード固定の 3 kext**（AppleChestnutDisplayPMU、ApplePinotLCD、AppleSN2400Charger。`kext_count = 3`）を抜き、受信側（dst）の空きギャップへ配置し、`__PRELINK_INFO` plist へエントリを注入する。受信側の全長は変えない。オフセット決め打ちや UUID ゲートは無し。cross-build の private import は masked instruction windows、xref、metaclass 参照レコード、base-vtable チェックで解決する。曖昧・非対応の入力はカーネルを出さずに失敗する。
- **配置先はセグメントごとに異なる**：`__TEXT` → `__PRELINK_TEXT` 内の逐次ヘッダチェーン末尾の空きスロット、`__TEXT_EXEC` → `__PLK_TEXT_EXEC`（フォールバックでカーネル `__TEXT_EXEC`）、`__DATA` → `__PRELINK_DATA`、`__DATA_CONST` → カーネル `__DATA_CONST` のパディング（`__PLK_DATA_CONST` のギャップは探索のみで未使用）。`__LINKEDIT` はコピーされない。
- **入出力の形式条件**：送信側は FAT／universal wrapper（`0xcafebabe`／`0xcafebabf`）に対応し、`select_source_slice()` で plain arm64 スライスを 1 つだけ選ぶ。**単一 thin Mach-O 前提なのは受信側のみ**（`select_source_slice()` は src にしか適用されない）。`LC_FILESET_ENTRY` の処理と filetype チェックは無いが、18.7.12 kernelcache は実測で FAT＋MH_EXECUTE＋`__PRELINK_*`（下記）のため、この点は障壁にならない。ただし dst に渡す前に FAT ヘッダ（0x1c バイト）を外す前処理が要る。
- **ドナー kext の制約**：セグメント構成は 5 個固定（`__TEXT`、`__TEXT_EXEC`、`__DATA`、`__DATA_CONST`、`__LINKEDIT`）。`OSBundleLibraries` の依存 kext がすべて dst 側に無いと失敗する。dst に移植対象 kext が既に存在すると即失敗する。有効な `LC_SYMTAB` が必須（実測の iPad 7 18.7.12 kernelcache には `nsyms=6212` 有り）。
- **`_PrelinkLinkKASLROffsets`（KASLR テーブル）の解析・拡張を既に実装済み**（`parse_kaslr_table()`、DATA／DATA_CONST 領域の KASLR 追跡ポインタの fixup、新規オフセットの追加）。KASLR の扱いは未解決ではなく、既存資産が処理している。
- **最大の制約：`__PRELINK_INFO` 末尾のゼロパディング容量。** 注入する plist エントリと KASLR テーブル拡張はこのパディングに収まらなければならない。実測の iPad 7 18.7.12 kernelcache では末尾ゼロパディングは **3,633 バイトのみ**（`__PRELINK_INFO` 全体は 3,325,952 バイト）。3 kext 分のエントリ＋KASLR 拡張が収まるかは要検証。なおハードコード 3 件のうち 2 件（AppleChestnutDisplayPMU、ApplePinotLCD）は、`docs/display-investigation.md` §4 で欠落が確定した表示ドライバ 2 件とそのまま一致する。
- ビルド済みバイナリはプロジェクト内に無い（ソースのみ）。使用実績は iOS 16 時代の SE 1→iPad 5 相当。なお `build-ipsw.sh` のパイプラインは `pmuhax → kextport → audioport.py → mthax → Kernel64Patcher → kerneldiff2 → img4 -P` という順序で、kextport はその一段である。

#### audioport.py の KC クラス（`tools/iphonese-ios16/patchsrc/audioport.py`、SevenUP 由来のベンダ分）

- FAT（`cafebabe` のみ。`cafebabf` には非対応）対応の Mach-O パーサ。`__PRELINK_INFO` を読んで kext 辞書化する。`ksegments()` は `KC` クラスのメソッドだが、`transplant_apply()` と `mc2_apply()` はモジュールレベル関数である。
- `transplant_apply()` はオーディオ特化ではなく、既存 kext スロット置換向けの汎用ヘルパである。`jmx/SevenUP`（BSD-3-Clause）の `kernel_transplant.py` 等がベンダされており、iPhone 7 向け iOS 16.1 ポートのオープンソース先行資産として、自前構築の調査候補になる。

#### 使えないもの（確認済み）

- Legacy-iOS-Kit の `Kernel64Patcher`：バイト列の検索・置換によるパッチ専用で、kext の転送はできない。`img4` ツールは im4p の展開・再ラップと `-P` による差分適用のみ。`tools/legacy-kit/bin/linux/x86_64/` にはほかに `kerneldiff` と `libimg4_patcher` もあるが、いずれも kext 移植ツールではない。
- asdfugil の ipad6-ipados18：**純正 iPad 7 kernelcache（`kernelcache.release.ipad7c`）を自機 IM4M で包み直すだけ**の設計で、kc_tool 相当の kext 移植は存在しない（`docs/ipad6-ipados18-analysis.md` L34）。バイナリパッチは無く、起動時に PongoOS 上の KPF がメモリ上でパッチする。
- `refs/iphone-7-7p-ios-18/tools/` 配下のスクリプト：`kc_tool` や kernelcache への言及は無い（dylib パッチ、DT 追加、SEP ビルド等のみ）。`refs/iphone-7-7p-ios-18/artifacts/tools/` 配下の 6 バイナリ（`devicetree-parse`、`devicetree-repack`、`iBootpatch2`、`lzvn`、`openra1n`、`pongoterm`）にも `kc_tool` は無い。

## 特定できなかったこと

- **kc_tool そのものの所在・入手方法。** 非公開のため、公開情報からは特定不能。作者に聞く以外に確実な入手経路は無い。
- **kc_tool の内部手法**（kext をどこへ配置するか、PRELINK_INFO をどう書き換えるか、KASLR テーブルをどう扱うか等）。prebuilt と純正 kernelcache の kext 差分が出れば逆算できるが、純正 kernelcache の展開は別作業者が実施中で、この調査では行っていない（親が後で実施）。なお「署名」については、IM4P 自体は未暗号化・未署名で、インストール時に自機 IM4M でラップするだけ（`run.tool` L1602）である。
- ~~**18.7.12 kernelcache の Mach-O 形式**（MH_FILESET か旧来の単一 Mach-O か）。kextport.c／audioport.py がそのまま使えるかどうかの判断材料になるが、未確認。~~ **解消済み（2026-12-20 Antigravity レビュー指摘により実測）**：`build/kernelcache/kernelcache.decompressed`（48,562,204 B）は FAT（`0xcafebabe`、1 スライス、オフセット 0x1c、サイズ 0x2e50000）＋ MH_EXECUTE（`filetype=0x2`）＋ `__PRELINK_*` 形式で、`LC_FILESET_ENTRY`（0x35）は無い。`__PRELINK_INFO` 末尾ゼロパディングは 3,633 バイト。詳細は `docs/display-investigation.md` §4。

## prebuilt と純正 kernelcache の kext 差分（2026-12-20 実測）

- 純正：iPad 7 18.7.12 `kernelcache.release.ipad7c`（`build/kernelcache/kernelcache.decompressed`、48,562,204 B）。Darwin 24.6.0、xnu-11417.140.69.706.66、RELEASE_ARM64_T8010。kext 228 件（bundle ID は 227 件が一意）。
- prebuilt：`refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p`（Intel 用）を展開したもの（51,085,312 B）。Darwin 24.6.0、同じ xnu ビルド。kext 241 件が一意（2026-12-20 訂正：240 件は誤り。228＋13、削除 0）。
- kc_tool が注入した kext は **13 件のみで、削除は 0 件**。純粋に加算のみで、既存 kext の置き換えは無い：
  1. `com.apple.audio.IOBorealisOwl`
  2. `com.apple.driver.AppleAD81006`
  3. `com.apple.driver.AppleC26Charger`
  4. `com.apple.driver.AppleCS35L26Amp`
  5. `com.apple.driver.AppleCS42L71Audio`
  6. `com.apple.driver.AppleChestnutDisplayPMU`
  7. `com.apple.driver.AppleD2333PMU`
  8. `com.apple.driver.AppleHIDTransportUART`
  9. `com.apple.driver.AppleMaggieARCAudio`
  10. `com.apple.driver.ApplePinotLCD`
  11. `com.apple.driver.AppleProxDriver`
  12. `com.apple.driver.AppleSN2400Charger`
  13. `com.apple.driver.AppleVirtualMCA`
- 表示まわり：純正に無かった `ApplePinotLCD` と `AppleChestnutDisplayPMU` が注入されている。`docs/display-investigation.md` §4 で欠落が確定した 2 件と一致する。N112 で表示を出すには、同じ 2 件の注入が必要になる（供給源は 17 ポートの kext 等。15.8.8 kext の直接流用は §1(a) の警告通り危険）。
- `kextport.c` のハードコード 3 件（AppleChestnutDisplayPMU、ApplePinotLCD、AppleSN2400Charger）は、いずれも注入された 13 件に含まれる。残り 10 件は別の手段（または後継版の kc_tool）で注入されたとみられる。
- 注入されていないもの：Touch ID（AppleMesaSEPDriver）やモデム（AppleBasebandD101）は注入リストに無い。Touch ID は iPad 7 17.7 スタック、Intel モデムは 18 自身の ICE スタックを使うため、kc_tool の注入対象外とみられる。
- 注意：`logs/kernelcache_kexts.log` は 129 行しかなく途中で切れていたため、差分は `ipsw kernel kexts` で純正を再生成した 228 件のリストと突き合わせた。旧ログのまま差分を取ると注入数が 112 件と誤って大きく出る。

## KPF パッチの適合性（2026-12-20、純正 18.7.12 kernelcache に対する静的確認）

- KPF が bundle ID で探す kext 3 件は、いずれも純正 kernelcache に存在する：`com.apple.filesystems.apfs`、`com.apple.security.sandbox`、`com.apple.driver.AppleMobileFileIntegrity`。
- `ipad6_ipados18` ゲート（`main.c` L2641–2652）は Darwin メジャー 24 とモデル名（iPad7,1〜iPad7,6）を判定する。純正カーネルは Darwin 24.6.0 で条件を満たし、`patches/kpf-ipod9_1.patch` が `iPod9,1` を追加しているため、N112 の DT（モデル名は書き換えない）でもゲートは真になる。
- APFS ルートスナップショット用のアンカー文字列 `com.apple.os.update-` はカーネル内に存在する（1 件）。
- ビルド済み KPF（`build/tools/kpf/checkra1n-kpf-pongo`）に `iPod9,1` の文字列が含まれており、パッチがビルド物に入っていることを確認済み。
- 限界：maskmatch の命令パターンは静的には検証できない。真の適合確認はブート時（Pongo のログ）のみ。また `DEV_BUILD=1` ビルドの自己チェックによる panic リスクは残る。

## 次に調べるべき具体的な手がかり

1. **作者への問い合わせ（最短・最確実）。** `amy-and-nicole/iphone-7-7p-ios-18` に GitHub issue を立て、`kc_tool` の公開可否・方針を聞く。同リポジトリは issue が活発（2026-12-19〜20 にも新規 issue あり）。公開されなくても、方針（例：kext 配置方式、PRELINK_INFO の扱い）だけ聞ける可能性がある。
2. ~~**prebuilt と純正の kext 差分（親の後続作業）。**~~ **解消済み（2026-12-20 実測、上記）**：注入は 13 件のみで削除は 0 件。表示ドライバ 2 件（ApplePinotLCD、AppleChestnutDisplayPMU）が含まれる。`kextport.c` の手法（§3）との突き合わせは次の通り：ハードコード 3 件は注入リストに含まれるが、残り 10 件の注入手段は不明。N112 用の注入対象は、表示 2 件＋オーディオ・充電・PMU 等の N112 固有分を、N112 の 15.8.8 kernelcache または 17 ポートの kext から選ぶ必要がある。
3. ~~**純正 iPad 7 18.7.12 kernelcache の形式確認。** 展開後に Mach-O ヘッダ（filetype、LC_FILESET_ENTRY の有無）を確認する。MH_FILESET なら kextport.c は FILESET 対応の拡張が要る。旧形式なら kextport.c をそのまま評価できる。~~ **解消済み**：上記「特定できなかったこと」の通り FAT＋MH_EXECUTE＋`__PRELINK_*` で、`LC_FILESET_ENTRY` は無い。残る前処理は dst の FAT ヘッダ除去（0x1c バイト）と、`__PRELINK_INFO` 末尾 3,633 バイトへの収まり評価である。
4. **kextport.c の 18 対応の机上評価。** 17 ポートの kernelcache 等を材料に VM 内だけで graft の再現性を試す（実機への書き込みは禁止）。特に cross-build import fixup が Darwin 24 カーネル相手に通るか、受信側の長さ不変という制約下で N112 用の kext セットが収まるかを見る。**注意：`docs/iphone7-ios18-adaptation.md` §1(a) の警告通り、15.8.8 の kext を Darwin 24 カーネルにそのまま載せる組み立ては危険。** この評価はツールの動作・配置規則の確認に限定し、実用 kext の供給源としては 17 ポート等を用いること。15.8.8 kernelcache は材料にしない。
5. **（任意）16 ポートの `custom_kc.im4p` と 17 ポートの kernelcache の比較。** 16→17 でも同じ kc_tool が使われたとみられるため、2 世代分の差分からツールの挙動の癖（配置規則など）が読める可能性がある。優先度は低い。

## 訂正履歴

- 2026-12-20 初版。
- 2026-12-20 Antigravity レビュー（`~/.gemini/antigravity-cli/brain/4d8dd8b0-8365-49d0-a073-c411f71bfa5f/kc_tool_review_plan.md`）の指摘 8 件を実コード・実バイナリで検証し、すべて正しいことを確認して反映。誤読と判明した指摘は無し。反映内容：(1) ipad6-ipados18 のドナーは iPad 6 ではなく iPad 7 kernelcache（`kernelcache.release.ipad7c`）に訂正、(2) kextport.c は src 側 FAT 対応・dst のみ thin 前提に訂正、(3) 固定 3 kext・セグメント別配置先・5 セグメント固定・OSBundleLibraries 依存チェック・LC_SYMTAB 必須・KASLR テーブル実装済み・PRELINK_INFO 末尾 3,633 バイト制約を追加、(4) 18.7.12 kernelcache の形式を実測で解消済みに更新（FAT＋MH_EXECUTE＋`__PRELINK_*`、LC_FILESET_ENTRY 無し）、(5) LZFSE→LZSS の圧縮変換、Touch ID の由来区別、SevenUP の先行資産としての位置づけ、`artifacts/tools/`・パイプライン・`kerneldiff`／`libimg4_patcher` の確認結果を追加、(6) 「再現不可能」の表現を「元の kc_tool の入手・ソース再現は不可能（同等機能の再実装は別）」に明確化、(7) 15.8.8 kext の扱いに §1(a) の警告との整合注記を追加。
