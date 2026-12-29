# kc_tool 自前版（kctool）— 設計と検証結果

> 作成日：2026-12-20。対象プロジェクト：iPod touch 7 iOS 18 移植。
> ソース：`tools/kc-tool/kctool.c`（2028 行）、対象リスト `tools/kc-tool/targets-13.txt` / `targets-n112.txt`。
> ビルド：`cc -O2 -Wall -Wextra -Werror tools/kc-tool/kctool.c -o <binary>`（依存ライブラリなし）。
> 使い方：`./kctool <dst_kernel> <src_kernel> <output> <targets-file>`。出力ファイルは既存だと `O_EXCL` で失敗する（古い出力は先に消すこと）。

## 訂正：prebuilt は 241 件（240 件は誤り）

`docs/kc-tool-investigation.md` L71 は「kext 240 件が一意」と書いているが**誤り**。
実測：純正 iPad 7 18.7.12 は 228 件、prebuilt（`refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p`、展開後 51,085,312 B）は **241 件（228＋13、削除 0）**。
本ドキュメントの検証 A で、独立した Python 検証器により `A == prebuilt`（集合として完全一致）を確認した。

## 設計（kextport.c からの変更点）

土台は `tools/iphonese-ios16/patchsrc/kextport.c`（1543 行、無改変で残す）。主な変更：

### レイアウト：W1 の kc_tool 実測方式を採用（W2 の案 A は不採用）

- 新規セグメント `extra 0`＋`scratch` を旧 `__PRELINK_INFO` 位置に挿入し、`__PRELINK_INFO` を後ろへ移動（vmaddr +0x248000）して拡張する。注入 13 件のコード・データはすべて `extra 0` 内。
- 不採用の理由（実測）：W2 案 A（`__PRELINK_INFO` をファイル末尾で拡張＋空きギャップ配置）は容量不足。最大の `__PLK_TEXT_EXEC` 空きラン約 12.6 KB に対し CS42L71Audio の `__TEXT_EXEC` は 68,892 B。空き合計約 522 KB に対し必要量は 710 KB。
- kc_tool が行った 5 件の SEP/Touch ID kext の `extra 0` への移動は**行わない**（理由不明・機能上不要）。`__PRELINK_TEXT` の `__text` ヘッダチェーンも拡張しない（prebuilt も未変更）。
- `__PRELINK_INFO` 拡張量は実行時に算出：展開後エントリの実バイト数＋KASLR base64 増加分の上限（kext 毎の実測スロット数から）＋0x2000 の余裕を 0x1000 単位で切り上げ。

### N 件一般化

- 対象リストはファイルで与える（1 行 1 bundle ID）。`used_te[4]` 等の固定長配列を動的化し、13 件・10 件のどちらでも動く。
- 依存チェックを「dst plist にある OR 対象リストにある」へ拡大。13 件間に `OSBundleLibraries` 相互依存は無い（実測）ため、1 回の実行でリスト順に逐次 graft する。
- 参照 kext の発見：宣言依存だけでなく、対象 kext の KASLR スロットを走査して実際に参照している kext を抽出し、依存テーブルに統合する（13 件で 20 依存エントリ、対象同士へのポインタは 0）。KPI 擬似 kext（`com.apple.kpi.*`）はアドレス帳・検証から除外する（LoadAddr が指すオンディスクヘッダに backing が無いため）。

### 依存のコード照合（cross-build fixup）

- `resolve_private` / `match_code` をハードコード 3 依存から全 20 `OSBundleLibraries` 依存へ一般化。コードイメージは同じ方法で構築する。
- `match_code` の窓：サイズ 12/8/6/4（小さい窓を追加）。窓の衝突は「最大の窓が勝つ」「同一サイズで位置が異なればそのサイズを捨てて小さい窓へ」とし、ハード失敗しない。
- `check_vtable` を緩和：クロスバージョンで vtable が進化している実測（スロットの中身が `__cxa_pure_virtual`→実関数へ変化、メソッド挿入による 1 スロットずれ）に対応し、位置比較から**多重集合（順序なし）の重なり比較**へ変更。解決可能スロット 8 未満、または重なり 50% 未満でのみ失敗。
- ADRP fixup を拡張：ADD64/ADD32、LDR/STR（任意サイズ、SIMD 含む、オペコード由来の scale：B=0, H=1, W/S=2, X/D=3, Q=4、ADD は無スケール）を受け付ける。Rd/Rt は任意で、Rn == ADRP レジスタのみ要求。遅延 consumer は最大 8 命令先まで探索し、無条件分岐・return・call・同一レジスタへの再 ADRP/ADR・MOVZ/MOVK/MOVN で停止する。consumer の無いワードはデータとしてそのままコピーする（ログ記録）。LDUR/STUR は対象外（13 件の ADRP consumer に出現 0）。
- `scratch`（kext レベル）：ドナーのバイトをコピーし、KASLR スロットを `__DATA` / `__DATA_CONST` と同様に fixup する。カーネルレベルの `scratch` セグメントはゼロ埋めで出す（kc_tool の 40 バイトスタブは再現不能のため、未解決リスクとして残る）。
- KASLR マージの重複除去を O(n²) 走査から open-addressing ハッシュ集合へ変更（既存 376k＋新規約 12k）。
- `copy_and_fixup_segment` は backing の無いセグメントを無言で飛ばさず失敗する。`fixup_pointers` は `scratch` にも対応。

### 関数レベルフォールバック（`match_function`、新規）

`match_code` で解けないコードポインタ用。依存 kext の `__TEXT_EXEC` を ret 区切りで関数に分割し、src 関数を正規化命令の多重集合で照合（スコア＝重なり ÷ **src 関数長**。分母を `min(src,dst)` にすると 1 語関数が 1.00 になるバグを修正済み）。スコア 0.5 以上の候補（最大 16 件）を集め、ポインタ位置のアンカー（正規化 4/6/8/12/16 語、dst 関数内でちょうど 1 回出現すること）で特定する。重複する候補関数が同じ dst アドレスを指す場合は同一結果として数える。

### dst の FAT ヘッダ除去・出力検証

- dst が FAT の場合、先頭 0x1c バイト（FAT ヘッダ＋アーキテクチャエントリ）を除去して thin として扱う。出力は thin Mach-O。FAT への戻しと im4p 再パックは別ステップ（下記「再圧縮・再パック」）。
- 書き込み前のインメモリ検証：対象が正しい LoadAddr で存在すること、無関係な kext の dict がバイト同一であること、無関係な kext のセグメントバイトが同一であること、出力 KASLR テーブル件数が一致すること、変更された 4 KiB ブロック範囲の報告（想定：ヘッダ、`extra 0`、`scratch`、`__PRELINK_INFO` のみ＋末尾追加）。

### 診断用環境変数（診断のみ。本番出力には使わない）

- `KCTOOL_ALLOW_UNRESOLVED=1`：未解決をログして 0 で置換する（**出力は無効**。件数・内訳の把握用）。
- `KCTOOL_DEBUG_MAP=1` / `KCTOOL_DEBUG_FP=1` / `KCTOOL_DEBUG_VT=1` / `KCTOOL_DEBUG_MF=1`：各段階のトレース。

## 容量の扱い（実測値）

| 項目 | 13 件（検証 A） | 10 件 N112（検証 B） |
|---|---|---|
| コード＋データ | 709,937 B | —（13 件から 4 音声系を除いた分だけ小さい） |
| plist エントリ | 38,694 B（注入分） | 30,961 B（注入分） |
| KASLR 拡張 | 66,528 B 上限、実績 +12,474 スロット（376,092 → 388,566） | 39,028 B 上限、実績 +7,318 スロット（376,092 → 383,410） |
| `extra 0`＋`scratch` 配置 | `__PRELINK_INFO` 位置に挿入、後方へ移動 | 同左 |
| 出力サイズ（thin） | 49,487,872 B | 49,049,600 B |

- 純正 `__PRELINK_INFO` 末尾パディング 3,633 B には収まらないため、上記の挿入方式が必須。
- `sizeofcmds` の余裕：ロードコマンド末尾（オフセット 5168）から最初の `__TEXT` セクション（fileoff 0x44e0）まで 144 バイトのゼロ領域があり、新規 2 コマンドが収まる。
- 新規ロードコマンドはコマンドリスト末尾に追加（インデックス 25, 26）。`extra 0` は maxprot/initprot 7、`scratch` は 5/5、nsects 0、flags 0。`__PRELINK_INFO` はその場で更新し、`__PLK_LLVM_COV` / `__PLK_LINKEDIT` は旧 `__PRELINK_INFO` アドレスを指したままにする（prebuilt と同じ）。

## 検証 A（再現性）：13 件注入

- 入力：純正 iPad 7 18.7.12 `build/kernelcache/kernelcache.decompressed`（FAT、228 件）＋ドナー kc17（`build/scratch/kc17.im4p.decompressed`、iPhone 7 17 ポート、Darwin 23.6.0＝17.7 21H16 ベース）。
- 出力：`build/kernelcache/kernelcache.verify-a`（thin Mach-O、49,487,872 B）。ツール内検証は通過（無関係 228 kext の dict 228 件・セグメント 838 件が同一、KASLR 376,092 → 388,566）。
- **bundle ID 集合：241 件。prebuilt の 241 件と完全一致（差分 0）。**独立した Python 検証器で確認（`A == prebuilt`、追加・欠落なし）。
- 注入 13 件：IOBorealisOwl、AD81006、C26Charger、CS35L26Amp、CS42L71Audio、ChestnutDisplayPMU、D2333PMU、HIDTransportUART、MaggieARCAudio、PinotLCD、ProxDriver、SN2400Charger、VirtualMCA。
- **ただし機能的には未完成。**下記「残るブロッカー」の 192 件の未解決ポインタが 0 で置換されている（診断モード `KCTOOL_ALLOW_UNRESOLVED=1` での出力）。クリーンモード（同変数なし）では最初の未解決ポインタで abort し、出力は出ない。したがってこの kernelcache は**そのままでは動作しない**（vtable スロット等に 0 が入っている）。bundle ID 集合の一致は「注入の再現性」の確認であり、動作保証ではない。

## 検証 B（N112 用）：10 件注入

- 入力は検証 A と同じ。対象リスト `tools/kc-tool/targets-n112.txt`（10 件）。
- 出力：`build/kernelcache/kernelcache.verify-b`（thin Mach-O、49,049,600 B）。ツール内検証は通過（無関係 228 kext 同一、KASLR 376,092 → 383,410）。
- **bundle ID 集合：238 件（228＋10）。想定どおり。**独立検証で `B == stock + 10` を確認。
- 注入 10 件：IOBorealisOwl、AD81006、C26Charger、ChestnutDisplayPMU、D2333PMU、PinotLCD、ProxDriver、SN2400Charger、TopCaseActuatorHIDDriver、VirtualMCA。
- **注意：タスク文は「11 件・239 件」と書いているが、W3 の実際のリストは 10 件（9 コード kext＋コードレスの TopCaseActuatorHIDDriver）で 238 件が正しい。**タスク文の数え方が TopCaseActuatorHIDDriver を「haptics 1 件」と「名前指定 1 件」で二重に数えている。11 件目は存在しないため作っていない。
- こちらも 53 件の未解決ポインタが 0 置換されており、そのままでは動作しない（検証 A と同じ注意）。

### N112 用 kernelcache の内容と不足 3 件

- 含まれるもの：表示 2 件（PinotLCD、ChestnutDisplayPMU）、PMU・充電 3 件（D2333PMU、C26Charger、SN2400Charger）、オーディオ基盤 3 件のうち IOBorealisOwl・AD81006・VirtualMCA（※下記参照）、haptics 1 件（TopCaseActuatorHIDDriver、コードレス）、Prox 1 件（ProxDriver）。
- **不足 3 件（ブロッカー）**：AppleCS42L81Audio、AppleCS35L19Amp、AppleMultitouchSPIN102。供給源は N112 15.8.8 のみで、Darwin 21→24 の直接 graft は危険なため未注入。
- AppleIDV：要否未確定（ブロッカーとして残る）。
- Wi-Fi BCM4345 は kext 問題ではなく dext 側の問題のため、ここでは対象外。

## 修正：`__PRELINK_INFO.__info` セクションの更新（2026-12-20）

### 不具合と発見経緯

kctool は `__PRELINK_INFO` セグメントの移動・拡張時にセグメントコマンド（vmaddr／vmsize／fileoff／filesize）のみ更新し、その中の `__info` セクションエントリを更新していなかった。親が実測で確認：

- 修正前 `kernelcache.verify-a`：セグメント `__PRELINK_INFO` は vmaddr `0xfffffff007da6000`、vmsize `0x348000`、fileoff `0x2bea000`、filesize `0x348000` に移動済みだが、セクション `__info` は addr `0xfffffff007ce0000`、size `0x32c000`、offset `0x2b24000` のまま（旧値）。`0x2b24000` は今は新規セグメント `extra 0` の位置で、バイナリコードを指している。
- 影響：`tools/ipsw-tool/ipsw kernel kexts build/kernelcache/kernelcache.verify-a` が `failed to decode __PRELINK_INFO.__info section: plist: error parsing text property list: missing = in dictionary at line 0 character 6` で失敗。XNU もセクション経由で prelink 情報を読むため、このままではブート時に読めない可能性が高い。
- prebuilt（`refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p` の展開物）ではセクションがセグメントと一致している（`0xfffffff007f28000`／`0x34c000`／`0x2d6c000`）。純正 stock でも `__info` はセグメント全体を覆う（addr＝seg vmaddr、offset＝seg fileoff、size＝seg filesize）。

### 修正内容（`tools/kc-tool/kctool.c`）

`__PRELINK_INFO` コマンドの更新ブロックで、セグメント直後のセクションエントリを走査し、sectname `__info` かつ segname `__PRELINK_INFO` のものに新しい値を設定する：addr＝新 vmaddr、size＝新 filesize、offset＝新 fileoff。`__PLK_LLVM_COV`／`__PLK_LINKEDIT`（size 0、旧アドレスを指したまま）は prebuilt と同じ挙動のため触っていない。

### 他の古い参照の点検（同日実施・問題なし）

移動したセグメントを参照する他のフィールドを点検した。結果は問題なし：

- **LC_SEGMENT_SPLIT_INFO（0x1e）は存在しない。**dst kernelcache のロードコマンド一覧（全 27 個）に 0x1e は無い。したがってセグメントのファイルオフセットを参照する split info データも存在しない。
- **LC_DYLD_INFO_ONLY（0x22）も存在しない。**他にファイルオフセット系のロードコマンドは LC_SYMTAB（symoff `0xaace78`、stroff `0xac52b8`）、LC_DYSYMTAB（シンボル番号のみ）、LC_FUNCTION_STARTS（dataoff `0xaa5660`）のみで、いずれも移動していない `__LINKEDIT` 内を指す。LC_UUID、LC_BUILD_VERSION、LC_SOURCE_VERSION、LC_UNIXTHREAD にはファイルオフセットが無い。
- **LC_SYMTAB のシンボル値も確認済み。**旧 `__PRELINK_INFO` 範囲（`0xfffffff007ce0000`〜`+0x32c000`）を指す n_value を持つシンボルは 0 件（6,212 シンボル全走査）。

### 再検証結果（修正版ビルドで A・B を再実行）

- ビルド：`cc -O2 -Wall -Wextra -Werror tools/kc-tool/kctool.c -o build/scratch/kctool`（警告なし）。
- 検証 A・B とも `KCTOOL_ALLOW_UNRESOLVED=1` の診断モードで再実行（クリーンモードで abort するのは想定どおり）。出力サイズは修正前と同一（A：49,487,872 B、B：49,049,600 B）。未解決ポインタの行数も修正前と同一（A：298 行、B：67 行）で、fixup 挙動に変化なし。（注：298/67 は行頭カウントで、発生件数は A 310 行・B 71 行。現状は `docs/kctool-fixup-report.md` §1 参照：2026-12-29 時点で A 105 件・178 行、B 30 件・46 行。）
- セクション値（修正後）：A はセグメント・`__info` ともに `0xfffffff007da6000`／`0x348000`／`0x2bea000`、B はともに `0xfffffff007d43000`／`0x340000`／`0x2b87000` で一致。
- 独立した Python 検証器（`build/scratch/verify_ids.py`）：**A == prebuilt（241 件）、B == stock+10（238 件）**を再確認。
- **`ipsw kernel kexts` での確認（今回の修正の成否判定）：修正前は上記エラーで失敗していたが、修正後は verify-a が 241 件、verify-b が 238 件を返した。**修正成功。
  - `tools/ipsw-tool/ipsw kernel kexts build/kernelcache/kernelcache.verify-a` → 241 行（exit 0）
  - `tools/ipsw-tool/ipsw kernel kexts build/kernelcache/kernelcache.verify-b` → 238 行（exit 0）

## 再圧縮・再パック（ステップ 5）

- 純正 im4p の圧縮は **bvx2**（`img4tool -i` で確認。タスク文の「LZSS」は iOS 18 の kernelcache には使われていない）。
- **bvx2＋im4p 作成は成功（旧ビルド）。**`img4tool -c <out.im4p> -t krnl --compression bvx2 <raw>` で作成し、`img4` で展開して `cmp` した結果、A・B とも**ラウンドトリップでバイト同一**。
  - `build/scratch/verify-a.im4p`（17,505,058 B）、`build/scratch/verify-b.im4p`（17,355,925 B）。
  - 注意：desc は `Image created by img4tool` になる（純正は `KernelCacheBuilder_release-2931.140.3`）。署名（im4m）は無いため、この im4p をそのまま実機に使うことはできない（別途署名が必要）。
- **LZSS は引数文字列の誤りだった。訂正（2026-12-28）：正しい圧縮名は `complzss` で、`img4tool --compression complzss` により有効な im4p を作成でき、ラウンドトリップでバイト完全一致を確認した**（`build/scratch/verify-a4.im4p` 23,686,580 B、SHA-256 `784c7d54…`、`verify-b4.im4p` 23,490,399 B、SHA-256 `0eda4a2e…`）。**現行の img4tool ビルドには bvx2 が無く、bvx2 での再パックは現環境では不可。**旧 `verify-a.im4p` / `verify-b.im4p` は別ビルド製。詳細は `docs/kctool-fixup-report.md`。
- 再パックの成否は検証 A／B を止めていない（上記のとおり A／B は thin のまま `build/kernelcache/` にある）。

## 残るブロッカー（正直な記録）

### 1. クロスバージョン fixup の未解決ポインタ（最大のブロッカー）

**更新（2026-12-28、詳細は `docs/kctool-fixup-report.md`）：vtable アライメントの二相化（フェーズ1で `match_vtable` を無効化して失敗を defer し、フェーズ2でバインディングキャッシュ完成後に全件リトライ）により、検証 A は 192 件→102 件（310 行→126 行、90 値・184 スロット解決）、検証 B は 53 件→42 件（71 行→58 行、11 値・13 スロット解決）に改善。C 実装は Python v5 プロトタイプと完全一致（90 値すべて解決、0 漏れ、0 余分）。`__DATA_CONST` の相対オフセット ground truth と 92/92 一致。bigram＋サイズ＋プロローグの関数マッチングは 138 件中 24 正解・114 誤りのため C 実装せず。クリーンモード（`KCTOOL_ALLOW_UNRESOLVED` なし）は依然として出力拒否（exit 1）。残り 102 値（A）の内訳：dep データに一切現れないコード 28、整合するアラインなし 44、データ DC 18、ゼロ領域 DATA 12（AppleARMPlatform 11＋AppleDialogPMU 1）。**

**更新（2026-12-29、Antigravity レビュー指摘の修正）：検証 A は 105 件（178 行）、検証 B は 30 件（46 行）。内訳はコード（dep データに現れない）28、アラインなし 61、データ DC 15、ゼロ領域 DATA 1。C 実装は v5 プロトタイプから意図的に乖離（重複アンカー拒否、外挿 ≤8 スロット、`match_vtable` を exact チェックの後に移動）。`__DATA_CONST` の ground truth 照合は 30/30 unique（81/81 スロット）で、92/92 は誤り（92 はベースラインの総数）。関数マッチングは 138 件中 21 正解・94 誤り・23 ambiguous。詳細は `docs/kctool-fixup-report.md`。**

検証 A で **192 件の一意なポインタ（310 行）が未解決**、検証 B で **53 件（71 行）**。いずれも `KCTOOL_ALLOW_UNRESOLVED=1` で 0 置換されているため、出力 kernelcache は機能的に無効。

内訳（検証 A、192 件）：
- 格納場所：`scratch` セグメント 100 件、`__DATA_CONST` 92 件（大半は vtable スロット）。
- 指す先（dep の `__TEXT_EXEC` が約 152 件、`__DATA` / `__DATA_CONST` が約 37 件）。主な依存先：AppleHIDTransport 44、AppleEmbeddedAudio 37、IOMikeyBusFamily 18、IOHIDFamily 15、AppleARMPlatform（`__DATA` 11 を含む）、IOAccessoryManager 10、AppleARMIISAudio 7、AppleHIDTransport `__DATA_CONST` 7、AppleCSEmbeddedAudio 6 など。
- kext 別（行数）：CS42L71Audio 127、HIDTransportUART 56、CS35L26Amp 40、D2333PMU 22、MaggieARCAudio 16、C26Charger 16、ProxDriver 14、VirtualMCA 6、AD81006 4、ChestnutDisplayPMU 3、IOBorealisOwl 3、SN2400Charger 2、PinotLCD 1。検証 B は音声系 4 kext を含まないため 53 件まで減る。

なぜ解けないか（実測で確認したこと）：
- **窓照合は限界。**正規化窓（サイズ 3〜8、全 before 位置）で解けるのは 130 件中 3 件のみ。スケルトン窓（即値をマスク）でも 12/130。ポインタ位置のコード自体が 17.7→18.7 で変わりすぎており、窓が dst に存在しない。
- **関数レベル照合は識別不足。**ret 区切り関数を正規化命令の多重集合で照合すると、真の関数が 1 位になるのは 108 件中 52 件（bigram では 57 件）。中央値は bigram で 1 位だが、約半数は誤った関数を選ぶ。プロトタイプで計算した 134 件のうち真値（prebuilt の解決済み値）と一致したのは 23 件のみ。関数内オフセットも保存されるのは 75/130 件のみで、残りはブロック並べ替え・関数の統合／分割でずれている。
- **vtable アライメントは部分的に有効。**Python 検証で、既知 binding をアンカーに vtable をアラインして読む方法が 53 件中 19 件を正しく解決した。ただしメソッドが依存 kext 自身の vtable に載っていないケースが多く（27 件は src 側 vtable が見つからない）、全体の解決には至らない。
- **scratch の意味論が未解明。**scratch の内容はビルド毎に再生成される（kc17 と prebuilt で同じ kext の scratch ポインタが別物を指す）。コピー＋fixup では追従できない。カーネルレベルの `scratch` セグメントの 40 バイトスタブも再現できていない（ゼロ埋めで代用）。

現状の到達点：`match_function`（C ツール内）で検証 A では 15 件の binding を追加で解決（検証 B では 6 件）。残り 192 件は上記の方法では解けず、**汎用のクロスバージョン fixup としては未完成**。次の手としては、vtable アライメントの C への移植（19 件分）と、依存 kext の関数対応付けの強化（bigram＋サイズ＋プロローグの複合スコア）が考えられるが、いずれも全件解決の保証はない。

**更新（2026-12-28）：vtable アライメントの二相化を C に実装し、検証 A は 102 件、検証 B は 42 件まで減った（上記参照）。ただし 102/42 件が残り、クリーンモードは出力拒否のため、依然としてブート可能な kernelcache は作れていない。**

### 2. 署名なし

再パックした im4p には im4m（署名）が無い。実機利用には別途署名・復元手順が必要（本タスクの範囲外、実機操作禁止）。**更新（2026-12-28）：署名 im4p は VM では作れないことを確認。`img4tool -s/--shsh` は既存 SHSH の添付のみで署名はしない。起動経路は checkm8＋PongoOS バイパス＋自機 IM4M でのインストール時ラップ（デバイスなしでは未検証）。**

### 3. 不足 3 件＋AppleIDV（N112）

上記のとおり。CS42L81Audio、CS35L19Amp、MultitouchSPIN102 は供給源が N112 15.8.8 のみ。AppleIDV は要否未確定。

**更新（2026-12-28、決定は撤回）：3 kext の「供給しない」決定は撤回された。deferred pending investigation, see docs/missing-3-kexts-investigation.md。調査結果：CS42L81Audio／CS35L19Amp は Darwin 21 のみが供給源（Darwin 22/23/24 の kernelcache 8 件を確認し全て不在）で、移植は原理的には可能だが kctool の現状では未解決ポインタ（891／197 件）が blocker。SPIN102 はバイナリ移植不要（N1SPI 実装はドナーに既存、N102 personality の追加のみ）。**

### 4. その他

- `tools/kc-tool/` は `.gitignore` の `/tools/` により git 管理外だった。コミットのため `.gitignore` を変更し、`/tools/*`＋`!/tools/kc-tool` で kctool だけ管理対象にした（コミット cdc4bd4）。
- VM 入れ替えで `/tmp` が全消去された（2026-12-20 ~10:06 JST）。作業ファイルは `~/workspace/ipod-touch7-ios18-port/build/scratch/`（gitignore 済み）に移してある。prebuilt の展開物は `build/scratch/prebuilt.im4p.decompressed` に再作成済み（測定用、コミット対象外）。

## Antigravity レビュー

2026-12-20 19:39 JST に `agy --dangerously-skip-permissions --mode plan`（読み取り専用）でレビューを試みたが、**429 RESOURCE_EXHAUSTED（Individual quota reached）で実行できず**。リセットは約 164 時間 40 分後（2026-12-27 頃）。再試行はしていない。クォータ回復後に、kctool の設計・検証 A／B の妥当性・未解決ポインタの原因分析・`__info` 修正についてレビューを受けること。

## 成果物一覧

- `tools/kc-tool/kctool.c`（2,448 行、2026-12-28 の二相化 fixup 反映、`-Werror` でクリーンビルド）、`targets-13.txt`、`targets-n112.txt`
- `build/kernelcache/kernelcache.verify-a`（13 件、241 kext、thin）
- `build/kernelcache/kernelcache.verify-b`（N112 用 10 件、238 kext、thin）
- `build/scratch/verify-a.im4p` / `verify-b.im4p`（bvx2、ラウンドトリップ同一、旧ビルド製）
- `build/scratch/verify-a4.im4p` / `verify-b4.im4p`（2026-12-28、二相化 fixup 反映、complzss、ラウンドトリップ同一。ただし未解決 fixup 残存のため診断モード出力でありブート不可）
- `build/scratch/` 内の作業ファイル：`kctool` バイナリ、`kc17.im4p` / `kc17.im4p.decompressed`、`prebuilt.im4p.decompressed`、`runA.log` / `runB.log`、各種分析スクリプト（`ground_truth.py`、`vtable_proto.py` 他）、`__info` 修正後の再実行ログ `runA2.log` / `runB2.log`・`ipsw-a2.log` / `ipsw-b2.log`、点検用スクリプト `dump_segs.py` / `check_syms.py`
- 本ドキュメント `docs/kc-tool-equivalent.md`

## 参考：真値の出所（コピー禁止の遵守）

prebuilt の内容は**コピーしていない**。`build/scratch/prebuilt.im4p.decompressed` は測定・真値照合のためだけに展開したもので、kext バイナリの抜き出し・注入への流用はしていない。未解決ポインタの真値は、kc17 のスロット位置と prebuilt の対応スロットを読み比べることで取得し、手法の検証にのみ使った。ツール本体は kc17＋純正 18.7.12 のみから計算する。
