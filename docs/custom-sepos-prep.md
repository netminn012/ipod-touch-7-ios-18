# カスタム sepOS 検証準備 — `build_custom_sep.sh` 解析

- 作成: 2026-12-20
- 対象: `refs/iphone-7-7p-ios-18/tools/build_custom_sep.sh`（読み取りのみで解析。実行・コピーはしていない）
- 照合先: `docs/sep-flag-investigation.md`、`docs/sep-cpu-report.md`、`docs/iphone7-ios18-adaptation.md` §1(c)
- 注意: 本書には Apple の鍵（KBAG の復号値）の hex を転記しない。鍵の値はスクリプト内のデフォルトおよび TheAppleWiki の Keys ページを参照すること。

## 0. 結論

- レシピ自体は N112（T8010）にも流用可能な形だが、**VM 内で今すぐ実行できる状態ではない**。不足物は Linux 版 `lzvn`、17.7 sep-firmware のうち j121 1 本の取得、スクリプトの `stat` 2 箇所の修正。`img4` は Linux バイナリが `tools/legacy-kit/bin/linux/x86_64/img4` に存在するが（PATH 外）、カスタムワークフローとの適合性は未検証（§3・§6 B2 参照）。なお IPSW を丸ごと落とす必要はなく、HTTP Range による部分取得で im4p だけ取れる（§2・§5 参照）。
- N112 には Touch ID が無くホームボタンも SEP 非依存のため、**まず stock の j171 sepOS を試すのが筋**で、カスタム sepOS は stock が SEP 初期化で失敗した場合の第2候補。iPhone 7 ポートが j121（T8011）ベースのカスタム sepOS を使う理由はホームボタン／Touch ID の SEP 機能のためで、N112 にはその動機が無い。
- さらに、iPhone 7 ポートのカスタム sepOS は **17.7 ベース**だが、ipad6 手順は **18.x の j171 sepOS を stock で使う**。N112 の第1候補は 18.7.12 の stock j171 sepOS であり、17.7 カスタムはそれが駄目だった場合の代替案という位置づけになる。

## 1. スクリプトの処理フロー（解析結果）

`build_custom_sep.sh`（zsh、**93 行**）は次の 6 段階で `deps/custom_sep.im4p` を作る：

1. `img4 -i SRC_IM4P -o dec.bin -k SRC_IVKEY` — j121 sepOS を復号。
2. `dec.bin` の先頭 64 KiB（`dd bs=65536 skip=1`）を除いた部分を `lzvn -d` で展開し `sep.bin` を得る。先頭 64 KiB はブートスタブ領域で、LZVN 圧縮対象外。
3. `sep.bin` 内の 2 箇所をパッチ（§2 参照）。
4. `lzvn -e` で再圧縮し、`dec.bin` の先頭 64 KiB の後に差し戻す。圧縮サイズフィールド（`dec.bin` オフセット 16、4 バイト LE）を再計算して書き込む。
5. `dec.bin` の先頭 64 KiB 内 1 箇所（STUB_OFF）をパッチ。
6. DST 鍵で stock j171 im4p が復号できることを確認（`Built by` 文字列の存在）した上で、`openssl enc -aes-256-cbc` で再暗号化し、`img4 -R` で DST im4p にペイロードを差し替えて出力。

スクリプト内の自己チェックは 2 箇所のみ：CHIPID_OFF のバイトが `0x11` であること、DST 鍵で stock j171 im4p が読めること（検査は `grep -q 'Built by'` のみ。`legion2` はヘッダーコメントの記載）。CRC_OFF／STUB_OFF のパッチ前バイト値は表示されるだけで照合されない（§5 の検証手順で補うこと）。

### 実装上の注意点（検証時に確認すること）

- `dd conv=notrunc bs=65536 seek=1` での差し戻しは、再圧縮後の LZVN が元より**小さい**場合に末尾を切り詰めず古いバイトを残す。圧縮サイズフィールド（オフセット 16）は更新されるため SEP 側は指定サイズまでしか読まないとみられるが、生成物の末尾に旧データが残る点は認識しておくこと。
- 圧縮サイズフィールドの初期値と LZVN 実バイト数の照合検査は無い（表示のみ）。入力が想定どおりの構造であることの確認は検証側で行うこと。
- 再暗号化の `openssl enc -aes-256-cbc` に `-nopad` が無い（既定の PKCS#7 パディングが付与される）。`dec.bin` が 16 バイト境界の場合、暗号文が 16 バイト長くなる。`img4 -R` がそれを受け入れるかは生成物のサイズ比較で確認すること（検証項目として §5 C-10 に追加）。
- CHIPID の `movw r0,#0x8011` はヘッダーコメントによればイメージ内で一意（`the movw is unique in the image`）。オフセットの再特定や他バージョンへの移植時の手がかりになる。
- ヘッダーコメントの出力先表記は `run/deps/custom_sep.im4p` だが、実コードの既定値は `$here/../deps/custom_sep.im4p`（`tools/` の親＝リポジトリ直下の `deps/`）。同じ場所を指す別表現とみられるが、実行時は実コードの値を信じること。

## 2. 必要な入力一覧

| 入力 | 内容 | 入手元 | IPSW から得られるか |
|---|---|---|---|
| SRC_IM4P | iPad Pro 2（j121、T8011）17.7（21H16）の `sep-firmware.j121.RELEASE.im4p` | iPad Pro 10.5 17.7 IPSW（`iPad_Pro_HFR_17.7_21H16_Restore.ipsw`）の `Firmware/all_flash/` から抽出。`run.tool` L133 に Apple CDN の URL あり。**IPSW 全体を落とす必要はなく**、`run.tool` L342–350 の `zip_get` は HTTP Range（`pzb`）による部分取得で im4p だけを取る（`sep-cpu-report.md` §3 も部分取得で実施可能と記載）。ただし `pzb` は `SSHRD_Script/Darwin` の macOS バイナリのため、Linux での部分取得手段は別途要確認 | **可**（IPSW は Apple から公開ダウンロード可能。ただし im4p 自体は暗号化済みで、復号には SRC_IVKEY が別途要る） |
| SRC_IVKEY | j121 sepOS の復号済み KBAG（iv+key、96 hex） | **IPSW からは得られない**。KBAG はデバイスの GID 鍵で暗号化されており、IPSW だけでは復号できない。スクリプト内にデフォルト値として埋め込み済み（出典は 16 ポートの `SEP code.txt` 系とみられる）。本書には転記しない | **不可**（別経路＝公開済みの鍵情報への依存） |
| DST_IM4P | iPad 7（j171）17.7（21H16）の `sep-firmware.j171.RELEASE.im4p`（IPSW 内の実名。`sep-firmware.j171ap.im4p` は `run.tool` がローカルにリネーム保存した名前） | iPad 10.2 17.7 IPSW（`iPad_10.2_17.7_21H16_Restore.ipsw`）の `Firmware/all_flash/` から抽出。`run.tool` L124 に Apple CDN の URL、L455 で BuildManifest の SEP パス経由で部分取得。同様に IPSW 全体を落とす必要はない | **可**（同上） |
| DST_IV／DST_KEY | j171 17.7 sepOS の復号済み KBAG（iv 32 hex／key 64 hex） | **IPSW からは得られない**。スクリプト内にデフォルト値として埋め込み済み。出典は TheAppleWiki `Keys:DawnSecurityCrystal_21H16_(iPad7,11)` で、2026-12-08 に「stock j171 im4p が読める sepOS（`Built by legion2`）に復号できる」ことが検証済みとスクリプトのヘッダーに記載。**ただしこの 2026-12-08 の検証記録も `refs/` 内に裏付けログが存在せず、オフセットの 2026-12-05 検証と同じく主張のみである**（`iphone7-ios18-adaptation.md` 冒頭の訂正と同趣旨）。本書には転記しない。鍵の正誤は §5 C-7 の復号検査で再確認すること | **不可**（別経路＝TheAppleWiki の公開鍵情報への依存） |
| CHIPID_OFF | 645980（LZVN 展開後の sepOS 内。`movw r0,#0x8011` → `#0x8010`、1 バイト `0x11` → `0x10`） | スクリプト内の定数。16.6.1 の 641680 から 17.7 へ移植された値 | —（バージョン固有の定数。IPSW 由来ではない） |
| CRC_OFF | 2568292（同。CRC32 チェックの分岐を Thumb NOP NOP＝`00bf00bf` に） | スクリプト内の定数。16.6.1 の 2482134 から移植 | —（同上） |
| STUB_OFF | 5612（復号イメージのブートスタブ内。展開後チェックサム確認を ARM NOP＝`00f020e3` に） | スクリプト内の定数。16.6.1 の 5580 から移植。**注意：照合先の `iphone7-ios18-adaptation.md` §1(c) は STUB_OFF を「LZVN 展開後の sepOS 内」の 3 パッチに並べているが、スクリプトの実コードでは STUB_OFF は `dec.bin`（LZVN 圧縮対象外の先頭 64 KiB）に適用される。適応計画書の記述が誤りで、本書の記述が正しい** | —（同上） |
| OUT | 出力先（既定 `deps/custom_sep.im4p`） | 任意 | — |

### オフセットの検証状態（注意）

- スクリプトのヘッダーはオフセット 3 点を「2026-12-05 に検証済み（PORT_LOG 2026-12-05）」とするが、`refs/iphone-7-7p-ios-18/` 内に `PORT_LOG`／`NOTES.md` は存在しない（`docs/iphone7-ios18-adaptation.md` の訂正履歴で確認済み）。**したがって「検証済み」の主張は本リポジトリからは裏付けられない。** VM 内での検証時に §5 の手順で実バイトを再確認すること。
- CHIPID_OFF だけはスクリプトが実行時に `0x11` であることを検査するため、誤りなら即座に失敗する。CRC_OFF／STUB_OFF は検査が無いため、誤ったオフセットでも無言で別バイトを壊す。検証時はパッチ前バイトを記録し、CRC_OFF 付近の `cmp r2,r0` 後の `b.w`、STUB_OFF 付近の命令を目視確認すること。

### 鍵の扱いに関する注意

- DST 鍵についてスクリプトは、2026-12-05 に使われた鍵（`gaster decrypt_kbag` 由来）が誤りで SEP ROM がノイズを復号し stage 1 で失敗した事例を記録している。鍵の正誤は `img4 -i DST_IM4P -o out -k <iv><key>` で stock im4p が読める sepOS になるかどうかで判定できる（スクリプトも同じ検査を内蔵）。**新しい鍵を使う場合は必ずこの検査を通すこと。**
- 鍵は「Apple からダウンロード可能なもの」ではなく「誰かがデバイス経由で取り出して公開したもの」への依存である。TheAppleWiki の該当ページが消えれば再入手経路が無くなる点に注意。

## 3. 必要なツールと VM 内の有無

| ツール | 用途 | VM 内の状態 |
|---|---|---|
| `img4` | im4p の復号（`-i -k`）、ペイロード差し替え（`-R`） | **Linux バイナリあり（PATH 外）**。`tools/legacy-kit/bin/linux/x86_64/img4` が存在し、VM 内で実行できる（`-h` で `-k <ivkey> ... to decrypt` と `-R <file> replace payload` を謳う）。`command -v img4` では見つからない。ただし実際の復号・ペイロード差し替えがカスタムワークフロー（`build_custom_sep.sh` L64・L89・L92）で機能するかは未検証。スクリプトは `deps/SSHRD_Script/Darwin` の macOS バイナリを想定。`tools/ipad6-ipados18/projects/img4lib` はサブモジュール未初期化で空。`tools/ipad6-ipados18/projects/SSHRD_Script` も空。代替として `tools/ipsw-tool/ipsw`（v3.1.754、Linux バイナリあり）に `img4 im4p extract --iv/--key`（復号・KBAG 抽出可）があるが、**`im4p` サブコマンドは `create`／`extract`／`info` のみで、既存 IM4P の KBAG・マニフェストを保ったまま暗号化済みペイロードを差し替える（`img4 -R` 相当）機能は無い**（`create` にも暗号化・KBAG 指定フラグが無い。ヘルプで確認済み）。したがって `ipsw` による代替はできず、legacy-kit 版 `img4` が機能しない場合は img4lib のソース取得・ビルドが代替手段になる（§6 ブロッカー B2） |
| `lzvn` | LZVN ストリームの展開・圧縮（`-d`／`-e`） | **Linux では使えない**。`refs/iphone-7-7p-ios-18/artifacts/tools/lzvn` は Mach-O universal バイナリ（macOS 専用）。ただしソース `refs/iphone-7-7p-ios-18/tools/lzvn.c` とビルドスクリプト `tools/build_lzvn.sh` はある。`build_lzvn.sh` は macOS 専用（`clang -arch`＋`lipo`）のため Linux 用に書き換えが必要。Apple の lzfse 1.0 ソースの取得（ネットワーク）と `clang`（`/usr/local/bin/clang` あり）または `gcc` でのビルドで対応可とみられる（§6 ブロッカー B3） |
| `openssl` | AES-256-CBC による再暗号化 | **あり**（`/usr/bin/openssl`） |
| `xxd`、`dd`、`stat`、`zsh` | バイト読み書き、サイズ取得、スクリプト実行 | `xxd`・`dd` はあり。**`zsh` も VM にある**（`/usr/bin/zsh`、5.9）。スクリプトの zsh 専用記法（`${0:A:h}`、`${(P)v}`）はそのまま動くため、bash／POSIX sh への全面移植は不要。Linux で互換性が無いのは BSD 式の `stat -f %z`（2 箇所）のみで、GNU の `stat -c %s` への置き換えで足りる（§6 ブロッカー B4） |
| IPSW 展開 | `sep-firmware.*.im4p` の取り出し | `tools/ipsw-tool/ipsw` あり。`unzip` でも可（IPSW は zip）。ただし 17.7 IPSW 本体は VM 内に無い（`data/sep/` は空。`refs/iphone-7-7p-ios-18/deps/` も存在しない） |

## 4. N112 向け：stock sepOS で通る可能性とカスタム sepOS が必要な条件

### 前提の整理（`docs/sep-cpu-report.md` §3、`docs/iphone7-ios18-adaptation.md` §1(c)・§2 との照合）

- N112（iPod touch 7）は Secure Enclave を持つが **Touch ID センサ・NFC／Apple Pay が無く、DT に mesa ノード自体が無い**（実測済み）。
- iPhone 7 ポートがカスタム sepOS を使う理由は、stock j171 sepOS では「ホームボタンと Touch ID が動かない」ため（`run.tool` L66、`SEP=stock` の説明）。iPhone 7 のホームボタンは SEP 経由の Touch ID スタックに依存する。
- N112 のホームボタンは SEP 非依存（`docs/iphone7-ios18-adaptation.md` §2「iPod 固有の有利な点」）。Touch ID も存在しないため、stock sepOS で失われる iPhone 7 的な機能（ホームボタン／Touch ID）は N112 にはそもそも無い。**ただしこれは SEP 機能の話であって、userland 側の話ではない。** `iphone7-ios18-adaptation.md` §2（不要な部分）が明記するとおり、iPad 7 の 18 ルートと 17 sepOS が Touch ID 搭載機前提のため、mesa 不在の N112 で `biometrickitd`／`coreauthd`／Setup Assistant が引っかからないかは別途検証が必要。stock sepOS がブートしても userland 側で躓く可能性は残る。

### 判断

| 候補 | N112 での見込み | 根拠・条件 |
|---|---|---|
| **stock j171 sepOS（18.7.12）** | **第1候補。ただし「ブートする可能性が高い」ではなく「未検証だが試す価値が最も高い」** | ipad6 手順の実績は 18.x の j171／j172 sepOS を stock で使うものだが、`sep-flag-investigation.md` §8.2 R3 が区別するとおり **sep_racer v1.0.4 と 18.7.12 の j171 sepOS の組み合わせ自体が未検証**。j171 は N112 と同じ T8010 のため chip-id パッチ自体が不要。ただし ipad6 の両機は Touch ID 搭載機であり、「センサ不在」の先例にはならない（`sep-cpu-report.md` §3）。j171 sepOS が初期化時に mesa センサの存在確認をして失敗するかどうかは未確認で、実機でしか決着しない |
| **stock j171 sepOS（17.7）** | 第1候補の代替。18.7.12 版が駄目な場合の切り分け用 | iPhone 7 ポートの `SEP=stock` と同じもの。17 sepOS を 18 userland 下で使う場合は ModuleACM／lockdownd の追加パッチに加え、`MessageProtection.plist` の Kyber 鍵 2 項目の削除が必要（17 sepOS が SEP 内 Kyber を作れず `identityservicesd` がトラップするため。`iphone7-ios18-adaptation.md` §1(e)）。この追加修正一式はカスタム sepOS（j121 17.7 ベース）を使う場合にも同様に必要 |
| **カスタム sepOS（j121 17.7 ベース、本スクリプトの出力）** | **stock が SEP 初期化で失敗した場合の第2候補** | 必要な条件：(a) stock j171 sepOS が N112 で起動しない、(b) 失敗の原因が sepOS 側の chip-id／CRC／センサ関連チェックだと切り分けられた、の両方。j121 ベースを選ぶ積極的な理由は N112 には無い（j121 は T8011 機の sepOS で、T8010 化のパッチが要る分だけ stock j171 より回り道）。iPhone 7 での実績はあるが、N112 での実績は無い |
| カスタム sepOS（j171 17.7 ベースへの作り直し） | 検討余地あり（未検証のアイデア） | j121 ベースではなく j171 ベースに同じ 3 パッチを当てれば chip-id パッチは不要になるが、オフセットは j171 イメージ用に取り直す必要があり、レシピの流用にはならない。新規のオフセット特定作業になるため優先度は低い |

### SEP 永続データの前方移行（どの候補にも共通する未検証リスク）

- 本プロジェクトは 15 世代の N112 の SEP 永続データ（キーバッグ、パスコード試行カウンタ等）を 17／18 世代の sepOS が読み継ぐ方向になる（`sep-flag-investigation.md` §7、`sep-cpu-report.md` §2）。OTA と同方向のため原理的にはダウングレード方向より条件は良いが、**直接の先例はゼロ**で、実機でしか決着しない（同 §8.2 R4）。17→18 で鍵生存率 100/100 の第三者実測はあるが、同一デバイス・同一ボードの OTA での話で、3 世代差＋別ボードの本件を直接裏付けない。
- 対象は Activation Lock 中のジャンク個体でアクティベーション可否は成否基準に含めないが、パスコード・鍵階層の不整合は起動後の暗号データアクセス可否に直結しうる。SEP がブートしても、永続データの移行失敗で起動後の動作が壊れる可能性は残る。フェーズ D の実機試験では SEP ブート可否と起動後の鍵アクセス可否を分けて記録すること。

- どちらの sepOS を使う場合でも、ブートチェーンには sep_racer（`sep payload` → `sep sep_flag 0x12` → `sep pwn`）が必要（`docs/sep-flag-investigation.md` §8）。sep.lol は VM から到達不可で、バイナリ入手は別経路（ユーザーの PC 等）待ち。**カスタム sepOS の実機検証は sep_racer の入手が前提**であり、VM 内の検証だけではブート可否は決着しない。

## 5. 検証の手順（VM 内でできる範囲）

実機の書き込み・復元・ワイプは行わない。以下はすべて VM 内の読み取り・変換作業。

### フェーズ A：素材の入手（ブロッカー B1 解消後）

1. `run.tool` L133 の Apple CDN URL（iPad Pro HFR 17.7 IPSW）から、**IPSW 全体ではなく HTTP Range による部分取得で** `sep-firmware.j121.RELEASE.im4p` だけを取る。j171 17.7（L124）と j171 18.7.12 は取得済み（§6 B1・§7）。Linux での部分取得は `scripts/ipsw_partial.py` の `extract()`＋`build/scratch/extract_sep18.py` の方法で実証済み（18.7.12 j171 で実施）。ただし同方法はアーカイブ固有のキャッシュ済み中央ディレクトリ索引（`build/rootfs/dl/all_entries.json`）に依存し、j121 用の索引は未取得（`scripts/ipsw_partial.py` の `parse_cd()` で再生成できる。未検証）。代替として IPSW 全体を落として `unzip` で取り出す方法もある。
2. 取り出した im4p を保管する。ローカル名は `run.tool` に倣い `sep-firmware.j121.im4p`／`sep-firmware.j171ap.im4p` とする（後者は IPSW 内名 `sep-firmware.j171.RELEASE.im4p` のリネーム）。
3. `ipsw img4 im4p extract --kbag` で両 im4p の KBAG の**有無・種別**を確認する。ここで出る KBAG は暗号化されたものであり、復号済みの鍵（SRC_IVKEY／DST_IV＋DST_KEY）と「対応する」かの確認にはならない。鍵との一致確認はフェーズ C-7／C-8 の復号結果で行う。

### フェーズ B：ツールの準備（ブロッカー B2〜B4 解消）

4. `lzvn` の Linux ビルド：`refs/iphone-7-7p-ios-18/tools/lzvn.c`＋lzfse 1.0 ソースを `clang`／`gcc` でビルドする。`build_lzvn.sh` は macOS 専用のため Linux 用ビルド手順を別途作る。ビルド後にラウンドトリップ試験（展開→再圧縮→一致）を行う。
5. `img4` の確保：まず `tools/legacy-kit/bin/linux/x86_64/img4`（Linux バイナリ、PATH 外）の復号（`-i -o -k`）とペイロード差し替え（`-i -R -o`）がカスタムワークフローで機能するか検証する（ヘルプ上は両機能を謳うが、実動作は未検証）。機能しない場合は img4lib のソース取得・ビルドを行う（`ipsw img4` には `-R` 相当が無いため代替不可。§3 参照）。
6. スクリプトの Linux 対応：`stat -f %z`（2 箇所）を `stat -c %s` に置き換える。zsh 自体は VM にあるため全面移植は不要。**スクリプトのコピー・実行は本タスクの禁止事項だったため未実施。修正は別タスクで行うこと。**

### フェーズ C：鍵とオフセットの検証（フェーズ A・B の後、実機不要）

7. DST 鍵の検証：stock j171 im4p を DST 鍵で復号し、出力に `Built by` が含まれることを確認する（スクリプト内蔵の検査と同じ。`legion2` までは検査しない）。失敗した場合は鍵が誤りであり、作業を止めて鍵の出典（TheAppleWiki）を確認する。
8. SRC 鍵の検証：同じく j121 im4p を SRC 鍵で復号し、読める sepOS になることを確認する。
9. LZVN 展開とオフセットの実測：j121 sepOS を展開し、CHIPID_OFF（645980）のバイトが `0x11` であること、CRC_OFF（2568292）・STUB_OFF（5612）のパッチ前バイトを記録すること。CRC_OFF 付近に `cmp r2,r0` の後の `b.w` があるか、STUB_OFF 付近の命令がスクリプトの想定と一致するかを目視確認する。**不一致ならオフセットは 17.7 用に取り直しが必要で、スクリプトの値は使えない。**
9b. SEP ペイロードのボード間比較（`sep-cpu-report.md` §3・未解決 #1 の提案）：同一バージョン・同一 SoC の複数ボード IPSW から SEP ペイロードを取り出し、復号してハッシュ比較する。ペイロード自体がボード間で同一か、マニフェストのみが異なるかを確定させる。同一なら「j171 sepOS が N112 で動くかは起動時チェック次第」という見立てが強まり、異なるならボード固有ペイロードの差分が次の調査対象になる。
10. パッチ適用のドライラン：スクリプトの修正版で `custom_sep.im4p` を生成し、生成物を再度復号・展開して 3 箇所のパッチが意図どおりに入っていること、圧縮サイズフィールド（オフセット 16）が再圧縮後のサイズと一致すること、再暗号化後の im4p が DST 鍵で復号できること、**出力 im4p の KBAG・IM4P タグ（`sepi` 等）・description が元の DST im4p から維持されていること、暗号文サイズが元の暗号化ペイロードと一致すること（`-nopad` 問題の確認）**を確認する。ここまでが VM 内で到達できる検証の上限。

### フェーズ D：実機検証（VM 外・別タスク）

11. sep_racer 入手後、stock j171 sepOS（18.7.12）でブートシーケンスを試す：`fuse lock` → `/send sep_racer` → `modload` → `/send sep-firmware.im4p` → `sep payload` → `sep sep_flag 0x12` → `sep pwn`。成功すればカスタム sepOS は不要。**sep_racer は v1.0.4 のバイナリに固定すること**（ipad6・iphone-7 両手順と同一 URL・同一世代。v1.2 以降は別バイナリで `0x12` との組み合わせ実績なし）。`sep_flag 0x12` 自体もクローズドなモジュールに対する未確定の前提であり、受理可否は実機でしか分からない（`sep-flag-investigation.md` §8.2 R1・R2）。
12. stock で SEP 初期化が失敗した場合のみ、フェーズ C で生成したカスタム sepOS で同じシーケンスを試す。失敗時の Pongo ログ・panic ログを記録し、失敗原因の切り分けに使う。

## 6. 残っているブロッカー

| # | ブロッカー | 内容 | 解消方法 |
|---|---|---|---|
| B1 | 17.7 sep-firmware のうち j121 1 本が VM 内に無い（2027-01-01 更新） | ~~`data/sep/` は空。`sep-firmware.j121`／`sep-firmware.j171` の im4p が無いため、鍵・オフセットの検証すら開始できない~~ → j171 17.7 は `build/17/Firmware/all_flash/sep-firmware.j171.RELEASE.im4p` に存在（17-port-prep §9-5、1,360,382 B）。j171 **18.7.12** も 2027-01-01 に抽出済み（`build/18/Firmware/all_flash/sep-firmware.j171.RELEASE.im4p`、1,432,670 B、§7）。残る不足は **j121 17.7 のみ**。カスタム sepOS（j121 ベース）の検証にだけ必要で、stock j171 sepOS の試行には不要 | `run.tool` L133 の Apple CDN URL（iPad Pro HFR 17.7 IPSW）から HTTP Range による部分取得で j121 im4p だけを取る（IPSW 全体を落とす必要はない）。Linux での部分取得は `scripts/ipsw_partial.py` の `extract()`＋`build/scratch/extract_sep18.py` の方法で実証済み（18.7.12 j171 で実施）。ただし同方法はアーカイブ固有のキャッシュ済み中央ディレクトリ索引に依存し、j121 用の索引は未取得（`parse_cd()` で再生成可、未検証）。代替として IPSW 全体を落として `unzip` で取り出す方法もある |
| B2 | `img4` のカスタムワークフロー適合性が未検証 | Linux バイナリ `tools/legacy-kit/bin/linux/x86_64/img4` は存在し VM 内で実行できる（`-h` で復号 `-k`・差し替え `-R` を謳う）が、実際の復号・再ラップが `build_custom_sep.sh`（L64・L89・L92）で機能するかは未検証。`ipsw img4` には `-R` 相当の差し替え機能が無く代替不可（ヘルプで確認済み）。img4lib のサブモジュールは未初期化で空 | まず legacy-kit 版 `img4` の実動作を検証する。機能しない場合は img4lib のソース取得・ビルド |
| B3 | Linux 版 `lzvn` が無い | 同梱バイナリは Mach-O（macOS 専用）。ソースはあるが macOS 専用ビルドスクリプト | lzfse 1.0 ソースを取得し、`lzvn.c` を Linux 用にビルドする |
| B4 | スクリプトが Linux でそのまま動かない箇所がある | BSD 式の `stat -f %z`（2 箇所）が GNU stat では動かない。zsh 自体は VM にあるため全面移植は不要 | `stat -f %z` を `stat -c %s` に置き換える（本タスクではコピー・実行が禁止だったため未実施） |
| B5 | オフセットの「検証済み」が裏付けられない | 検証根拠とされる PORT_LOG が `refs/` 内に存在しない（`iphone7-ios18-adaptation.md` 訂正履歴参照） | フェーズ C-9 で実バイトを再確認する。不一致ならオフセットを取り直す |
| B6 | 鍵が IPSW から得られない | SRC／DST の復号済み KBAG は公開鍵情報（TheAppleWiki 等）への依存。IPSW だけでは再現できない | 現状はスクリプト内のデフォルト値に依存する。出典ページの到達性をフェーズ A で確認する |
| B7 | sep_racer が VM から入手不能 | sep.lol は VM から到達不可（`docs/sep-flag-investigation.md` 追記参照）。実機での SEP ブート検証ができない | ユーザーの PC 等の別経路で v1.0.4 バイナリを入手し `data/sep/sep_racer` に保管する（別タスク） |
| B8 | stock sepOS の N112 適合性は実機のみ | mesa 不在環境で j171 sepOS が初期化を完走するかは公開情報に先例なし（`sep-cpu-report.md` §3）。sep_racer v1.0.4 と 18.7.12 j171 sepOS の組み合わせも未検証（`sep-flag-investigation.md` §8.2 R3） | フェーズ D-11 の実機試験で決着。VM 内では決着しない |
| B9 | SEP 永続データの前方移行は実機のみ | 15 世代 N112 の SEP 永続データを 17／18 世代 sepOS が読み継げるか、直接の先例ゼロ（`sep-flag-investigation.md` §7・§8.2 R4、`sep-cpu-report.md` §2）。SEP がブートしても起動後の鍵アクセスが壊れる可能性がある | フェーズ D の実機試験で SEP ブート可否と起動後の鍵アクセス可否を分けて記録する。VM 内では決着しない |

## 7. 18.7.12 sep-firmware の抽出（2027-01-01）

17.7 版と同じ対象メンバ・出力配置で（`docs/17-port-prep.md` §9-5。17.7 版の抽出時の転送手段は同書では特定されていないため「同方法」とは書かない）、iPad 7 18.7.12 IPSW から
stock j171 sepOS を抽出した。VM-only、実機作業なし。

- **出力**: `build/18/Firmware/all_flash/sep-firmware.j171.RELEASE.im4p`
  （17.7 版の `build/17/Firmware/all_flash/` と対称の配置。`build/*` は gitignore 対象のため
  ファイル自体はコミットされず、パス＋サイズ＋SHA-256 をここに記録する）
- **サイズ**: 1,432,670 B（展開後）
- **SHA-256**: `f26444be32bf80a6f4ebeb86e0ae8fc577503a4486cb30491e8d7ecc0aae83d8`
- **取得方法**: IPSW 全量（7,891,278,721 B）は落とさず、`scripts/ipsw_partial.py` の
  `extract()` による HTTP Range 部分取得。中央ディレクトリは既存の
  `build/rootfs/dl/all_entries.json`（2026-11-30 取得）を使用。
  取得したのは圧縮データ 1,433,110 B に加え、Local File Header 30 B を 2 回読む（CRC 照合用に `extract_sep18.py` が 1 回、`ipsw_partial.py` の `extract()` が 1 回）。リプレイ時の応答ボディ合計は 1,433,170 B。当時の実際の転送量はログからは不明。対象エントリ
  `Firmware/all_flash/sep-firmware.j171.RELEASE.im4p`（method 8 deflate、usize 1,432,670、
  lhofs 7,864,503,829）。
  IPSW URL: `https://updates.cdn-apple.com/2026WinterFCS/97c69315-c496-45a3-9112-dca545d5188f/iPad_10.2_18.7.12_22H390_Restore.ipsw`
  （`refs/iphone-7-7p-ios-18/run.tool` L119、`docs/stageA-rootfs-report.md` L25）。
  抽出スクリプト: `build/scratch/extract_sep18.py`。詳細ログ: `build/18/logs/extract-sep18.log`。
- **検証**（すべて実ファイルで確認）:
  - 展開後サイズが usize（1,432,670）と一致
  - CRC-32 が一致（Local File Header 値 `add3d43b` ＝ `zlib.crc32` 展開結果 `add3d43b`）
  - 先頭バイト `30 83 15 dc 59 16 04 49 4d 34 50 ...`（DER SEQUENCE `0x30` 始まり、`IM4P` FourCC。
    17.7 版と同じ構造。17.7 版は `30 83 14 c1 f9 ...`）
  - `tools/ipsw-tool/ipsw img4 im4p info` でパース可：Tag `IM4P`、Type `sepi`、Encrypted `true`、
    Data 1,432,416 B、Keybags 2 件（`[0] PRODUCTION`、`[1] DEVELOPMENT`）。
    暗号化済み KBAG の hex 値は本書には転記しない（§0 の方針通り）。
- **17.7 版との比較**（17.7: `build/17/Firmware/all_flash/sep-firmware.j171.RELEASE.im4p`、
  1,360,382 B、SHA-256 `7ee0fbc8542a74731e3c41c9594e31030656777c7f4846ef9105a10cbc73f5b5`）:

  | 項目 | 17.7 (21H16) | 18.7.12 (22H390) | 差 |
  |---|---|---|---|
  | ファイルサイズ | 1,360,382 B | 1,432,670 B | +72,288 B |
  | ペイロード Data | 1,360,128 B | 1,432,416 B | +72,288 B |
  | IM4P ラッパー overhead | 254 B | 254 B | 同じ |
  | Version フィールド末尾 | `...0400d08000` | `...0400cf8000` | 末尾のみ異なる |
  | Keybags | PRODUCTION + DEVELOPMENT（2 件） | 同じ（2 件） | 同じ |

  ファイルサイズの差はペイロードの差と完全に一致する。ラッパーの構成（タグ・種別・Keybag 2 件・overhead 254 B）は両者で一致するが、Version フィールドが異なるためバイト同一ではない。
  ペイロード自体は暗号化済みのため、内容の差分（sepOS バージョン差）は復号なしには確認できない。復号には 18.7.12 用の鍵素材と `img4` が要るが、フェーズ C-7 の DST 鍵は 17.7（21H16）用のものであり、18.7.12（22H390）にそのまま適用できるものではない。18.7.12 用の鍵素材の有無・適合性は未検証（ブロッカー B2・B6 参照）。なお stock 試行自体にホスト側での復号・再ラップ工程は無い。
- **位置づけ**: §0・§4 の第1候補である stock j171 sepOS（18.7.12）の実物が
  VM 内に揃った。ただし SEP ブート可否は依然として実機のみ（B8）。
  なお §6 B1 の「17.7 sep-firmware 2 本が無い」は、この抽出により
  j171 17.7 は既に `build/17/` に存在し、j171 18.7.12 も本節で揃ったため、
  残る不足は j121 17.7 の 1 本のみとなった（B1 の行も更新済み）。

## 8. 出典

- `refs/iphone-7-7p-ios-18/tools/build_custom_sep.sh`（全行読解。実行・コピーなし）
- `refs/iphone-7-7p-ios-18/run.tool` L66（`SEP=stock`）、L124・L133（17.7 IPSW の Apple CDN URL）、L342–350（`zip_get`＝HTTP Range 部分取得）、L455（j171 sep-firmware の取得・リネーム）、L456–461（j121 sep-firmware の取得 L459・カスタム sepOS ビルド呼び出し L461）
- `refs/iphone-7-7p-ios-18/tools/build_lzvn.sh`、`refs/iphone-7-7p-ios-18/tools/lzvn.c`
- `docs/sep-flag-investigation.md` §8（payload-only シーケンス、sep_racer v1.0.4、sep.lol 到達不可の追記）
- `docs/sep-cpu-report.md` §3（Touch ID 非搭載機への sepOS 載せ替え。先例なし、DT に mesa ノード無し）
- `docs/iphone7-ios18-adaptation.md` §1(c)（カスタム sepOS のレシピ、ModuleACM／lockdownd パッチ）、§2（stock でもブート可の見込み、カスタム sepOS の必然性は低い）
- `tools/ipsw-tool/ipsw` v3.1.754（`img4 im4p extract --iv/--key`、`--kbag` のヘルプで確認）
- `tools/ipad6-ipados18/README.md` L12（`img4` は img4lib 由来）

## 訂正履歴

- 2026-12-20（Antigravity レビューによる訂正。指摘はすべて実コード・実環境で確認済み）：
  - zsh 移植必須の記述を訂正。VM には zsh 5.9 があり、Linux で互換性が無いのは `stat -f %z`（2 箇所）のみ。全面移植は不要。
  - IPSW 2 本の丸ごとダウンロード必須の記述を訂正。`run.tool` の `zip_get` は HTTP Range による部分取得で im4p だけを取る。ただし `pzb` は macOS バイナリのため Linux での手段は別途要確認。
  - DST_IM4P の IPSW 内ファイル名を訂正。`sep-firmware.j171ap.im4p` はローカルのリネーム名で、IPSW 内の実名は `sep-firmware.j171.RELEASE.im4p`。
  - `ipsw img4` の `-R` 相当を「未確認」から「非対応」に訂正（`im4p` サブコマンドは `create`／`extract`／`info` のみで、`create` に暗号化・KBAG 指定フラグなし）。img4lib ビルドが必須。
  - フェーズ A-3 を訂正。`--kbag` で出るのは暗号化された KBAG で、復号済み鍵との対応確認にはならない。確認できるのは KBAG の有無・種別まで。
  - スクリプト行数を「約 70 行」→93 行に訂正。`Built by` 検査は `grep -q 'Built by'` のみ（`legion2` はヘッダーコメントの記載）。
  - `iphone7-ios18-adaptation.md` §1(c) の STUB_OFF の記述が誤り（LZVN 展開後としているが実コードは `dec.bin` の先頭 64 KiB に適用）である旨を明記。
  - stock j171 sepOS（18.7.12）の評価を弱めた。sep_racer v1.0.4 との組み合わせは未検証（`sep-flag-investigation.md` §8.2 R3）。
  - 「stock で失われる機能は N112 には無い」の断定を弱めた。`biometrickitd`／`coreauthd`／Setup Assistant の引っかかりは別途検証が必要。
  - DST 鍵の 2026-12-08 検証にも裏付けログが無い旨を追加（オフセットの 2026-12-05 検証と同等の留保）。
  - SEP 永続データの前方移行リスク（先例ゼロ）を §4・§6（B9）に追加。
  - 17 sepOS＋18 userland の追加修正として `MessageProtection.plist` の Kyber 鍵 2 項目削除を追加。
  - SEP ペイロードのボード間ハッシュ比較（`sep-cpu-report.md` §3・未解決 #1）をフェーズ C（9b）に追加。
  - スクリプト実装上の注意点（`dd` の末尾残存、サイズ照合検査なし、`openssl` の `-nopad` なし、`movw` の一意性、出力先表記のずれ）を §1 に追加。
  - フェーズ D-11 に先行コマンド（`fuse lock`、`/send sep_racer`、`modload`、`/send sep-firmware.im4p`）と sep_racer v1.0.4 固定を追加。
- 2027-01-01（Codex overnight レビューによる訂正。指摘はすべて実ファイル・実コマンドで確認済み。レビュー全文 `~/workspace/ipod18-review-codex-overnight-sep18.md`）：
  - `img4` ツールが無い／img4lib ビルド必須の記述を訂正。`tools/legacy-kit/bin/linux/x86_64/img4`（Linux バイナリ）が存在し VM 内で実行でき、`-h` で復号（`-k`）とペイロード差し替え（`-R`）を謳う。`command -v img4` では見つからない（PATH 外）。ただしカスタムワークフロー（`build_custom_sep.sh` L64・L89・L92）での実動作は未検証のため、B2 は「適合性未検証」に変更し、img4lib ビルドは代替手段として残す。§0・§3・§5 手順 5・§6 B2 を同趣旨で修正。
  - §0 の不足物を更新：j171 17.7 と j171 18.7.12 は取得済みで、残る sep-firmware は j121 17.7 の 1 本のみ。`stat` の箇所数は「1 箇所」→「2 箇所」に訂正（§3・§5・§6 と一致。`build_custom_sep.sh` 内の `stat -f %z` は 2 箇所）。
  - §5 手順 1 と §6 B1 の解消方法を更新：Linux での部分取得は `scripts/ipsw_partial.py`＋`extract_sep18.py` の方法で実証済み（「手段は別途要確認」は解消）。同方法はアーカイブ固有のキャッシュ済み索引（`build/rootfs/dl/all_entries.json`）に依存し、j121 用の索引は未取得（`parse_cd()` で再生成可、未検証）。
  - §7 の取得量を訂正：「圧縮データ 1,433,110 B のみ」→圧縮データに加え Local File Header 30 B を 2 回読む（リプレイ時の応答ボディ合計 1,433,170 B）。当時の実際の転送量は不明。
  - §7 の「同方法」を訂正：17.7 版の抽出時の転送手段は `docs/17-port-prep.md` §9-5 では特定されていないため、「同じ対象メンバ・出力配置」に弱めた。
  - §7 の復号の記述を訂正：フェーズ C-7 の DST 鍵は 17.7 用であり、18.7.12 にそのまま適用できるものではない。18.7.12 用の鍵素材の有無・適合性は未検証。stock 試行自体にホスト側での復号・再ラップ工程は無い。
  - §7 のラッパーの記述を訂正：「ラッパー構造は同一」→構成（タグ・種別・Keybag 2 件・overhead 254 B）は一致するが Version フィールドが異なるためバイト同一ではない。
  - §8 出典の `run.tool` 行番号を訂正：L456–459→L456–461（j121 取得は L459、ビルド呼び出しは L461）。
  - `scripts/ipsw_partial.py` の `range_get()` に HTTP 206／Content-Range の検証を追加（Range を無視するサーバが全量を返すのを防ぐ。実サーバでの Range 取得で動作確認済み）。
  - 検証済み（実ファイルで再確認）：18.7.12／17.7 両ファイルのサイズ・SHA-256・CRC-32（17.7 `7eedf4a6`、18.7.12 `add3d43b`）・DER 先頭バイト・`ipsw img4 im4p info` の Tag／Type／Encrypted／Data／Keybag／Version 末尾、差分 +72,288 B と overhead 254 B の算術、Version 文字列は 112 文字中 2 文字（`d0` vs `cf`）のみ異なる、IPSW URL と `run.tool` L119・L124・L133・L455 の一致。
  - 未検証として記録：j121 の VM 内不在（リポジトリ内のファイル名検索では見つからないが、リネーム済みファイル・アーカイブ内容・他ディレクトリは除外できない）、当時の実際の転送量・索引取得時刻・17.7 抽出時の転送手段、18.7.12 の平文・鍵適合性・カスタムツール適合性・N112 初期化・永続データ移行（復号も実機試験も未実施）、legacy-kit 版 `img4` の実動作。
  - レビュー側の注記：レビュー文中の「R:135,455」は不正確で、正しくは L455 の取得（L135 は `spoof=j171ap` の定義のみ）。文書側の誤りではないため修正なし。
- （以下、追加の訂正があれば追記する）
