# N112AP (iPod touch 7) への iPadOS 18 移植 — 全文解析 (他AI引き継ぎ用)

このファイル1つで文脈が完結するよう、プロジェクト概要・制約・実測事実・全解析を統合したもの。
生成日: 2026-11-30。個別文書 (SOURCE_AUDIT.md 等) と内容は同一で、こちらは配布用。

## プロジェクト概要と絶対条件
- 目的: iPod touch 7 (N112AP / iPod9,1 / T8010 / BDID 0x16) に、同じ A10 の iPad 7 が公式対応する iPadOS 18 を非公式に移植する技術検証。
- 手法の土台: asdfugil/ipad6-ipados18 (iPad 6 = A10/2GB への iPadOS 18 移植の公開実装)。
- 制約: 実機への接続・書き込み・復元・初期化は禁止。VM 内のソース解析・ビルド・静的解析のみ。
- 対象実機は Activation Lock 状態のジャンク品であり、本プロジェクトはバイパスの手段ではない。
- 表記: 【実証】= ソース/実測に直接の根拠あり。【推定】= 解釈。【未確認】= 現時点で不明。

## 確定している実測事実 (要点)
- 3機種とも CPID 0x8010 (T8010)。BDID は N112=0x16、J71b=0x18、J72b=0x1A、J171=0x1C、J172=0x1E。
- ドナーは iPad 7 (J171) の iPadOS 18.7.12 (22H390) のみ。A12 以降は arm64e/PAC のため A10 で実行不能で、ドナーになり得ない。
- iPad 6 方式はカスタム IPSW を作らない (詳細は第1部)。
- 最大の新規課題は Cryptex の器 (第4部 §1)、最大のブラックボックスは sep_flag 0x12 (第4部 §2)。

---


# 第1部: iPad 6 移植の基礎解析

# asdfugil/ipad6-ipados18 徹底解析

対象: https://github.com/asdfugil/ipad6-ipados18 (master, commit f1d3f08 "fix bluetooth" 時点)
読み方: 本体 repo (README.md / dt-j71bap.diff / dt-j72bap.diff /.gitmodules) は実物を精読した。
サブモジュール10件は本体 repo に実体が含まれないため、各 upstream の GitHub ページ (README/構成) で確認した。
凡例: **** = ソース/README/差分ファイルに直接書かれている事実。**** = そこからの私の解釈・外挿。**** = 読んだ範囲では分からなかった点。

注意: この repo は復元やカスタム IPSW を作らない。下記の「移植」の実態はそれとかなり違う。

---

## 0. 手法の全体像

iPad 6 移植は「カスタム IPSW を焼く」方式ではない。手順は:

1. 前提: 対象機は **iPadOS 17.7.x がインストール済み**でなければならない (README 冒頭に明記)。
2. SSH Ramdisk (verygenericname/sshrd_script、`./sshrd.sh 17.7`) で 17.7 の実機に入る。
3. 実機の onboard blob を dump し、ホストで IM4M を作る。
4. iPad 7 の 18.x IPSW から rootfs と System Cryptex の `.dmg.aea` を取り出し、aeota で鍵を得て復号する。
5. 実機上に **新しい APFS System ボリュームを新規作成** (newfs_apfs、disk1s8/9) し、`apfs_invert` で 18 の root.dmg を流し込む。17 のシステムは消さずに残る。
6. Preboot に 18 の Cryptex (os.dmg / app.dmg) を配置する (後述の `currend` 方式)。
7. 17 の rootfs から自機固有ファイルを 18 側へコピーし、一部コンポーネント (Wallpaper / Audio Plug-Ins / BlueTool) を 17 版に差し戻す。
8. DeviceTree は自機 (iPad 6) の 17.7 用 DT に diff を当てて 18 対応化し、カーネルは iPad 7 の物をそのまま IM4M で包み直して、どちらも Preboot の boot-manifest-hash フォルダへ置く。
9. palera1n rootless で 17 を起動し、fakefs の向き先を新ボリュームに変え (nvram `p1-fakefs-rootdev=disk1s8`、snaputil)、17 側の kernelcache をリネームして 17 を「殺す」。
10. 起動は毎回: openra1n (専用 ipad6 ブランチ) → PongoOS (Turdus 版) → 自作 LLB → palera1n KPF (PongoOS iOS15 ブランチ + cryptex パッチ) → sep_racer で SEP ファームを流し込み → jbinit の ramdisk/binpack を overlay して bootx。

既知の制限: 完全テザード / Lightning AV・VGA アダプタ不可 / SSV チェックを iBoot で潰していないため容量を無駄にする / 純正カメラで動画撮影不可 / 「すべてのコンテンツと設定を消去」でブートループ / ベースバンド不可 (Cellular は事前にアクティベーション済みであることが必要)。

---

## 1. カーネル・SEP・DeviceTree の構成 (質問1)

### カーネル: ドナー 100%、無改造
- `kernelcache.release.ipad7c` (iPad 7 IPSW の物) を取り出し、`img4 -i... -M <onboard IM4M> -o kernelcachd` で**自機の IM4M で包み直すだけ**。バイナリへのパッチは repo 内に存在しない。
- カーネルパッチは起動時に PongoOS 上の KPF (palera1n PongoOS の `iOS15` ブランチ、cryptex パッチ入り) が当てる。つまりパッチは「保存されたバイナリ」ではなく「毎回起動時にメモリ上で当てる」方式。
- カーネルが無改造で済むのは、iPad 6 と 7 で SoC・GPU・大半の周辺が共通で、差分が DT 側に寄っているため。前回実測した「ipad7c カーネルは J171/J172 共通の1本」とも整合する。

### SEP: ドナーのファームを「焼かずに毎回流し込む」
- 使うのは iPad 7 IPSW の `sep-firmware.j171.RELEASE.im4p` (Wi-Fi機) / `j172` (Cellular機)。ファイル名の付け替えすらしていない。
- 復元で書き込むのではなく、PongoOS 上で turdus のモジュール `sep_racer` (turdus merula 1.0.4 同梱物と同一ファイルと明記) を読み、`sep payload` → `sep sep_flag 0x12` → `sep pwn` の順で SEP を攻略してから SEP ファームを送信する (pongoterm への投入スクリプトに明記)。
- つまり SEP の互換性問題は「永続化された復元」で解いておらず、**毎回のテザード起動時に blackbird 系の手法で SEP を制圧してドナーの sepOS を載せる**ことで回避している。これが前回「順方向移植の前例がない」とした評価への重要な訂正: 前例はあるが、形態が「起動時ロード」だった。
- `sep_flag 0x12` の意味と機種依存性。N112 で同じ値が使えるかはソース (turdus 側 PongoOS) の精読が別途必要。

### DeviceTree: ドナー品は使わない。自機 DT + 差分移植
- 使うのは iPad 6 自身の 17.7 IPSW の `DeviceTree.j71bap.im4p` / `j72bap.im4p`。
- khanhduytran0/devicetree-parse で JSONC 化し、同梱の `dt-j71bap.diff` / `dt-j72bap.diff` を当てて repack し、自機 IM4M で包む。
- diff の中身 (2ファイルとも実物を読んだ。要点は同一):
- `chosen` への `repair-environment` / `darwinos-security-environment` プロパティ追加。
- WLAN の `module-instance` を `figaroa/b` → **`ruddera/b`** に変更 (18 側の呼称に合わせる変更と読める)。
- **`jpeg1` ノードと `dart-jpeg1` (IOMMU) ノードを丸ごと追加** (compatible は `jpeg,t8010` / `dart,t8010`。18 カーネルが要求する新ノードの移植)。
- `product` ノードへ `has-virtualization`、`exclaves-enabled=0` / `has-exclaves=0` 追加。
- manifest (ファームウェア許可リスト) に `darwinos-environment` 系ノード群と `image4-allow-magazine-updates` を追加。
- その他 `serial-device`、FaceTime/オーディオ系の supports-* フラグ追加。
- 評価: diff は「全面書き換え」ではなく「18 カーネルが必須とするノード/プロパティの追加 + 呼称の世代合わせ」。**自機 DT を土台にする**という設計判断がこの手法の肝。

### LLB / ブートチェーン
- LLB は自機 (iPad 6) の 17.7 用を、TheAppleWiki の Firmware Keys で復号 → iBoot64Patcher で署名チェック無効化 → iBootPatch2 (asdfugil fork、dora2ios 作) で追加パッチ → onboard IM4M で再署名。
- iBSS/iBEC はドナーからも自機 IPSW からも使わない。DFU からの入り口は openra1n (asdfugil の ipad6 ブランチ) + PongoOS が担う。

### Cryptex / SSV
- Cryptex: Preboot の `cryptex1/current` を**そのまま使わず**、コピー先 `cryptex1/currend` (綴りは原文ママ) を作り、既存 current から `apticket.*.im4m` と `*.root_hash` / `*.trustcache` をコピーした上で、18 の `os.dmg` (System Cryptex) と `app.dmg` (App Cryptex) をそこへ置く。さらに 18 rootfs 内の dyld の文字列 `cryptex1/current` を `cryptex1/currend` に書き換え、ldid で再署名する。
- SSV: iBoot の SSV チェックは**パッチしていない** (作者自身が「too lazy to patch SSV checks in iBoot」「Wastes storage」と明記)。代わりに、署名が正規に通る 17 システムを残したまま palera1n の fakefs で 18 ボリュームをマウントする迂回路を取る。つまり SSV は「破った」のではなく「正規ボリュームの影で起動する」ことで回避している。

---

## 2. iPad 6 の 17.7 前提は iPod の 15.8.8 で代替できるか (質問2)

17.7 が担っている役割を分解し、項目ごとに判定する。

| 17.7 の役割 | 15.8.8 での代替 | 判定 |
|---|---|---|
| SSHRD で入れる土台 OS (sshrd.sh 17.7) | SSHRD / palera1n 系 ramdisk は iOS 15 でも確立した手法 (checkm8 + 15 系 iBSS) | 可 |
| onboard blob の dump 元 (disk2 → IM4M) | IM4M は端末の恒常的な署名マニフェスト由来で、OS 世代に依存しない部分が大きい | 概ね可 (要検証) |
| LLB の供給元 + 復号キー (Firmware Keys 17.x) | N112 用 15.x のファームウェアキーは TheAppleWiki に iPod touch 7 向けページが存在する世代。キーが揃うかは LLB 分の個別確認が必要 | (確認可能) |
| Preboot の `cryptex1/current` (apticket/root_hash/trustcache の供給元) | **iOS 15 には Cryptex が存在しない** (導入は 16)。Preboot に cryptex1 自体が無い | **不可 — 最大の構造差**。apticket IM4M の調達経路を別に設計する必要がある (候補: 15 の Preboot の boot-manifest 構造からの抽出、または TSS/BuildManifest からの合成) |
| rootfs からの自機固有ファイル供給 (j7[12]b パターンでコピー) | N112 名義ファイルは 15.8 rootfs から取れる。ただし 18 rootfs が期待するファイル構成は 16/17 世代を経た物で、15 世代のファイルで穴が埋まるかは個別確認が必要 | △ 部分的に可 |
| ダウングレード部品の供給 (Wallpaper / Audio Plug-Ins / BlueTool) | 世代差が 1 (17→18) と 3 (15→18) では話が違う。特に BlueTool は Bluetooth スタックと対で、15 版が 18 のスタックで動く保証はない | △ 危険 |
| palera1n rootless で起動し fakefs を操作する踏み台 | palera1n は iOS 15 + iPod touch 7 をサポートする | 可 |
| SSV の「正規ボリューム」としての存在 | SSV 自体は iOS 15 で導入済みなので、15.8.8 のシステムも封印付きボリュームではある | 概念は可。ただし fakefs/snaputil の作法が 15 と 17 で同じかは要検証 |

総評: **「ブートストラップの土台」としては 15.8.8 で代替できるが、「Cryptex 前提の部品供給元」としては代替できない。** この1点が iPad 6 方式をそのまま N112 に持ち込む際の最初の設計変更点になる。

---

## 3. iPad 6 用パッチの N112AP 転用可否 (質問3)

| 対象 | 転用可否 | 根拠 |
|---|---|---|
| 手順書 (README の工程そのもの) | ◎ 設計図として転用可 | §2 の Cryptex 供給と §3 の DT 差分を除き、工程は機種非依存に書かれている |
| dt-j71bap.diff / dt-j72bap.diff (ファイルそのもの) | ✕ 不可 | J71b/J72b 専用の JSONC への diff。ただし**変更のカテゴリ** (darwinos 環境ノード追加、jpeg/dart ノード追加、WLAN 呼称変更、exclaves 無効化) は N112 用 diff を作る際のチェックリストとして転用できる。N112 では 15→18 のため、16/17 世代で増えた DT 要素も追加で必要になる見込み |
| devicetree-parse / repack (ツール) | ◎ 可 | Apple DT バイナリ ⇔ JSONC の汎用ツール (Brandon Azad 系譜)。前回自作した LZFSE 展開と接続できる |
| iBootPatch2 (asdfugil fork) | △ ツールは可、適用は要検証 | 同梱アセンブリが `a10_a11rxw.S` で A10 iBoot が射程内。ただしオフセット探索は iBoot のビルド依存で、15.8 世代の LLB (iBoot も古い) にそのまま当たるかは未検証 |
| iBoot64Patcher (署名チェック無効化) | ◎ 概ね可 | SSHRD 界隈の汎用パッチャで世代跨ぎの実績が多い |
| palera1n KPF (PongoOS iOS15 ブランチ + cryptex パッチ) | ◎ 可能性高 | パッチ対象のカーネルが同一バイナリ (kernelcache.release.ipad7c) のため、KPF 側の仕事は iPad 6 の時とほぼ同じになる |
| openra1n (ipad6 ブランチ) | △ 要検証 | checkm8 ローダ部は SoC 世代で共通化できるはずだが、ブランチ名が示す通り iPad 6 向け調整が入っている可能性がある。中身は未読 |
| sep_racer + Turdus PongoOS | △ 原理は可、値は要検証 | SEP 制圧は T8010 という SoC レベルの話なので土台は共通。`sep_flag 0x12` 等の定数が N112 でも同じかは turdus 側ソースの精読が必要 |
| jbinit ramdisk / binpack | ◎ 可 | palera1n の汎用部品 |
| rootfs へのファイルコピー規則 (`find /mnt1 -iregex '.*j7[1-2]b.*'`) | △ 概念のみ可 | N112 ではパターンが `n112` になるのは当然として、15 世代 rootfs と 18 世代 rootfs の間でファイルの置き場所・形式が変わっている可能性がある |
| EventTimingProfiles のシンボリックリンク (J171→J71b) | △ 同型の作業が必要 | N112 に対応するプロファイルが 18 rootfs 内に存在するか自体が未確認 (iPod 用プロファイルは iPadOS 側に無い可能性が高い) |

---

## 4. SEP・Cryptex・SSV 手順の差分 (質問4、N112 でどう変わるか)

- **SEP**: 手順の形は同じにできる見込み (Pongo + sep_racer + ドナー j171 ファームの起動時ロード)。差分候補は2つ。(a) N112 には Touch ID がなく、SEP の保存領域 (ペアリング/鍵階層) が 15 世代 sepOS によって作られている。18 sepOS がそれを引き継げるかは iPad 6 (17 世代で作成) より条件が悪い。(b) `sep_flag` 等の定数の機種依存性。
- **Cryptex**: **手順が根本的に変わる**。iPad 6 方式は「17 が用意した cryptex1/current の器 (apticket・root_hash・trustcache) を currend に複製して中身を 18 に差し替える」もの。N112/15.8 には器そのものが無いので、器の製造 (Preboot フォルダ構成、apticket IM4M の正規な調達、boot-manifest-hash との整合) から設計する必要がある。dyld のパス書き換え + ldid 再署名の部分はそのまま使える。
- **SSV**: 迂回路の形 (正規ボリュームを残し fakefs で新ボリュームを起動) は流用できる見込み。ただし土台が 15 世代の palera1n fakefs 作法になる点と、新ボリューム側のスナップショット (orig-fs) の作り方が 17 と同じ手順で通るかは要検証。なお iPad 6 方式でも SSV は iBoot パッチで破っていないため、「SSV パッチを新規に書く」必要はどちらの機種でも発生していない。これは朗報として記録する。

---

## 5. Linux VM で可能な工程 / macOS が要る工程 (質問5)

### Linux VM で可能
- IPSW の展開 (ZIP/ZIP64)、BuildManifest 解析、IMG4 の包み直し (img4lib は C 製)。
- AEA の**鍵取得** (aeota の `get_key.py` は Python 3 + requests/pyhpke、OS 非依存と README に明記)。
- DeviceTree の parse (devicetree-parse は C 製) と diff 作成。
- iBootPatch2 / iBoot64Patcher のビルドと適用 (Legacy-iOS-Kit が Linux x86_64 バイナリを同梱していることが傍証)。
- PongoOS (Turdus 版 / palera1n KPF) と jbinit のビルド (gmake + clang のクロスビルド)。
- pongoterm のビルドと実行 (**libusb バックエンド**が README に明記され、Linux で使える)。
- SSHRD_Script の実行 (Linux 対応を謳うツール。iBoot64Patcher の OS 別フォルダに Linux がある)。
- palera1n / openra1n のホスト実行 (libusb 系、Linux リリースあり)。

### macOS が必要 (repo の手順どおりにやる場合)
- AEA の**復号そのもの**: 手順書は macOS の `aea` コマンドを使用。aeota 側の `aastuff` も macOS 12+ 前提 (libAppleArchive 利用) と README に明記。
- 代替として blacktop の `ipsw` ツール (Linux 対応、AEA 復号機能あり) で置き換えられる可能性があるが、本プロジェクトでは未検証。検証すれば Linux で閉じる見込みの工程。
- DeviceTree の **repack**: `devicetree-repack` の実体は `repack.m` (Objective-C)。macOS が素直で、Linux では GNUstep 等の検証が必要。
- pongoterm の IOKit バックエンド (macOS 専用。ただし libusb 版で代替可なので必須ではない)。

### ホスト OS ではなく「実機必須」の工程 (今回は実施禁止の範囲)
- SSHRD の起動と実機上での作業全般 (onboard blob の dump、newfs_apfs / apfs_invert / mount_apfs、Preboot への配置、nvram / snaputil 操作)。
- PongoOS 経由の起動シーケンスと SEP ロード、初回起動後の /var 調整。
- これらは Linux/macOS どちらでも「ホスト」にはなるが、実機を繋いだ時点で本プロジェクトの現在の許可範囲を超える。

---

## 6. 前回評価の訂正

1. ~~「SEP の順方向移植の公開事例は未確認」~~ → **訂正**。iPad 6 移植がまさにそれで、形態は「復元で焼く」ではなく「テザード起動時に sep_racer でロードする」。ハードルは「前例なし」から「定数と SEP 保存領域の引き継ぎの検証が必要」に下がる。
2. ~~「カスタム IPSW 合成が Stage 4」~~ → **訂正**。最有力手法は IPSW を作らない。APFS ボリューム追加 + Preboot 配置 + Pongo 起動という構成に組み替えるべき。
3. ~~「DT は 18 系フォーマットで再構成が必要」~~ → **一部訂正**。土台は自機 DT で、必要なのは 18 世代要素の差分移植。ただし N112 では差分が 3 世代分になる点は変わらない。
4. 新規ブロッカーとして **Cryptex の器が 15 には無い** ことを筆頭に追加する (SEP を抜いて実質最大の設計課題)。


# 第2部: ソース監査

# SOURCE_AUDIT — 全ソース解析

解析日: 2026-11-30。方法: 各 repo の実ファイルを読み取り専用で精読 (実行・ビルドはしていない)。
凡例: = ソースに直接書かれている事実 (ファイル名・行番号つき)。= 解釈。= 読んだ範囲で不明。
先行解析 (手法全体像・DT diff・Cryptex/SSV) は `docs/ipad6-ipados18-analysis.md` にあり、本書はその詳細版・続編。

---

## 1. asdfugil/ipad6-ipados18 本体 (Phase 1)

構成ファイルは全て精読済み: `README.md`、`.gitmodules`、`.gitignore`、`dt-j71bap.diff`、`dt-j72bap.diff` の5件のみ (残りはサブモジュール参照)。
本体に実行コードは無い。実体は「手順書 + DT 差分 + 依存の版指定」であり、コードは全て依存側にある。

### ハードコード値の抽出
- 前提ビルド: iPad 6 側 17.7.2 (README の LLB 復号キー例が 17.7.2 用)。ただし「other 17.7.x can work too」と併記。
- ドナー: iPad 7 の 18.x IPSW (版は固定されていない)。
- LLB 復号キー例 (17.7.2 J71b/J72b 共通表記): README 内に平文で記載 (TheAppleWiki Firmware Keys 17.x 由来)。
- 新ボリューム名: `Xystem`。ボリュームデバイス: Wi-Fi 機 disk1s8 / Cellular 機 disk1s9。
- Cryptex 配置先: `/mnt6/cryptex1/currend` (綴りは原文ママ。dyld 内文字列も `cryptex1/current` → `cryptex1/currend` に書き換える)。
- SEP 起動パラメータ: `sep sep_flag 0x12` (意味は §2.1 の通り未確認)。
- 起動引数: pongoterm 投入列の末尾 `xargs serial=3`。
- sep_racer の取得元: `https://sep.lol/files/releases/v1.0.4/<sha256>/sep_racer` (turdus merula 1.0.4 同梱モジュールと同一と明記)。

### 失敗時の挙動
- 手順書ベースのため自動リカバリは無い。明記された破壊的失敗: 「すべてのコンテンツと設定を消去」でブートループ、Cellular の事前セットアップ未完了だとアクティベーション不可。
- ボリューム番号 (disk1s8/9) の取り違えは README が「DOUBLE CHECK」と警告する手作業依存。

---

## 2. 依存プロジェクト (Phase 2)

### 2.1 turdus-m3rula/PongoOS — SEP 実装 (sep.c 全2,347行 / sep_racer.S 全354行 / sep.h を通読)

- turdus fork の `master` の sep.c は checkra1n/PongoOS の sep.c と行数一致・冒頭683行バイト同一。turdus のデフォルトブランチ `dev/sephaxx` には sep ドライバ自体が無い。
- PongoOS 標準の sep コマンドは17種 (help/auto/ping/tz0/tz0a/fwload/artload/resume/panic/rand/pwn/peek/poke/jump/boot/encrypt/decrypt)。ディスパッチは `sep_cmd()` (sep.c L2189)、コマンド表 L2129–2169。
- **`sep payload` と `sep sep_flag` は標準コマンドに存在しない。** ipad6 手順で使うこの2つは、modload される sep_racer モジュール (turdus 1.0.4 同梱、ソース非公開) が追加登録するコマンドとみられる。`0x12` に対応する SEPROM opcode も sep.c 内に無い (opcode は 1/5/6/8/10/16/17 のみ、L341 経由)。
- SEP 制圧の本体 `seprom_fwload_race()` (L1238–1666): IM4R に 0x41 を 0x30 バイト埋めた細工 IMG4 を作り、TZ0 末尾ブロックを「検証後・実行前」に差し替える TOCTOU レース (sep_racer.S L97–271 が block0 の2回変化と通知 opcode 0x6a を監視)。陥落後は共有スロット経由の blackbird プリミティブ (read sts=1 / write sts=2 / jump sts=3,5 / block copy sts=4) で SEP メモリを任意操作できる。
- 本命 SEPOS の投入 `reload_sepi()` (L1003–1234): 陥落した SEP 自身の AES エンジン (GID 鍵) で目標 SEPOS の KBAG を復号し、平文を SEP メモリへ直接書き込む (読み戻し照合あり)。IMG4 の個人化検証は経由しない。
- BPR パッチ `sepfw_kpf()` (L173–195): 平文 SEPOS 内の命令ワード `0xe1810200` の最初の一致を `0xe3a00000` (mov r0,#0) に書き換える。起動後 `sep_pwned_boot_auto()` (L859–891) が A10 の BPR 物理アドレス `0x2102d0030` を確認し、bit0 が立っていれば明示的に panic する (黙って進まない設計)。
- `sep_auto()` (L2038–2126) の分岐は `socnum` (CPID) のみ: **0x8010/0x8011/0x8012 は Case 2 = レース実行**と明記。BDID・ボード名・機種名の分岐は sep.c / sep_racer.S の全体に存在しない。アドレス定数 (AOP SRAM 0x210E00000、BPR 0x2102d0030、AES 0xcd300000) も SoC 世代レベル。
- `sep_setup()` (L2226–2328) の DT 前提: `/device-tree/arm-io/sep` ノード、`reg`、`interrupts` (4要素)、`/chosen/memory-map` の `SEPFW` (長さ16) が無いと panic。
- turdusra1n (本体はクローズドソース) の A10 起動形式: `turdusra1n -t [iBoot.img4] -i [signed-SEP.img4] -p [target-SEP.im4p] -x`。署名済み SEP と目標 SEP を分けて渡す設計 (ios.cfw.guide)。

### 2.2 palera1n/PongoOS (iOS15 ブランチ) — KPF

- 「cryptex パッチ」の実体は `checkra1n/kpf/main.c` (3,172行) の **`ipad6_ipados18` 専用分岐**。有効化条件 (L2641–2652): カーネルの Darwin メジャーが 24 (= iOS 18) かつ DT の `model` が **iPad7,1〜7,6** のいずれか。
- パッチ1 `kpf_apfs_root_hash_new()` (L2133–2165): APFS の graft 時 root hash 検証の呼び出し `bl` を `mov w0,#0` (0x52800000) に置換し、検証を常時成功化。アンカーは `ubfx x2, xN, #3, #1` 命令パターン。
- パッチ2 `kpf_apfs_handle_fsioc_graft_new()` (L2170–2196): FSIOC_GRAFT の payload+manifest の Image4 検証も同方式で無効化。
- 付随処理 (L5126–5185): 同条件で boot_args を iOS13 形式レイアウトから **iOS18 形式 (Revision=3/Version=2) へ組み替え**、DT `/chosen/memory-map` に `FunnyBootArgs` として登録する。17 の LLB が渡す旧形式のままでは 18 カーネルが読めないための措置。
- バージョン差の吸収は全面パターンマッチ (`xnu_pf_maskmatch`) + 文字列アンカー + 実行時バージョン解析 (`kpf_kernel_version_init()` L256–405)。オフセットテーブルは使わない。DEV_BUILD では想定外世代を panic で弾く。
- trustcache パッチ (`checkra1n/kpf/trustcache.c`): AMFI に「全て trustcache 入り」と信じさせる (旧型 L69–128 / 新型 L131–176)。cryptex 由来コードの実行許可側は ipad6 専用ではなく常時適用。
- 最終起動で効く封印回避: `palera1n_flags 0x1` (rootful のみ、ssv なし) の場合、main.c L5877–5924 がカーネル内文字列 `com.apple.os.update-` の先頭を `x` に書き換えて封印スナップショット参照を殺し、DT の `root-snapshot-name` も書き換える。
- fakefs の心臓 `kpf_ramdisk_bootprep()` (checkra1n/kpf/ramdisk.c L283–417): rootful+ssv フラグ時に、NVRAM の `p1-fakefs-rootdev=` を読み、DT `/chosen/root-matching` を書き換えてカーネルに fakefs ボリュームを root として選ばせる。値が無いと panic。

### 2.3 palera1n 本体 / jbinit

- 公式サポート (docs/palera1n.1): 対象 iOS/iPadOS 15–26、fakefs-rootful は 15.0 以降、**サポート機種に iPod touch (第7世代) と iPad (第6世代) を明記**。
- jbinit の `setup_fakefs()` (src/payload/loader/setup_fakefs.c L312–562): ロール Recovery・名前 "Xystem" のボリュームを作成し、`p1-fakefs-rootdev` を NVRAM に書き、`fs_snapshot_create(..., "orig-fs",...)` でスナップショットを作る。ipad6 手順はこれを使わず SSH ramdisk 上で手作業再現している。
- ramdisk.dmg = 起動の頭脳 (ploosh + fakedyld。KPF がカーネル内文字列 `/sbin/launchd` を `/cores/ploosh` に置換して最初に動かす)。binpack.dmg = 道具箱 (KPF の `overlay` コマンド経由で /cores/binpack にマウントされる Procursus ユーザーランド一式)。
- ipad6 手順の palera1n 使い分け: `-l` = 土台 17 の通常 rootless 起動 (SSH ポート44で /var 調整・nvram・snaputil を手作業)。`-D` = DFU ヘルパーのみ (本体には boot させず openra1n に主導権を渡す)。`-fp -k <Turdus Pongo.bin>` = Pongo を turdus 版に差し替えてシェルで止め、SEP ロード→KPF→ramdisk/overlay→bootx を pongoterm から手動実行する。

### 2.4 asdfugil/ibootpatch2 (ipad6 ブランチ、patch.c 全371行を通読)

- 役割は署名チェックではない。パッチは4点のみ:
1. `check_bootmode` 関数を `mov x0,#0; ret` にし **LOCAL_BOOT を強制** (patch.c L267–289)。
2. 文字列 `kernelcache` の先頭を `d` にし **`kernelcachd`** を読ませる (L295–301)。
3. `AVE.img4` → **`EVA.img4`** に文字列置換 (L306–315)。
4. `devicetree.img4` → **`devicetred.img4`** (オフセット34の文字を `d` に、L319–325)。
→ ipad6 手順の Preboot 配置ファイル名 (kernelcachd / devicetred.img4 / EVA.img4) はこのパッチと対になっている。
- 探索は `offsetfinder.c` の `find_kc / find_check_bootmode / find_dtre / find_avef` による文字列・パターン探索で、固定オフセット依存ではない。iBoot ベースアドレスは入力の `0x300` から読む (L199)。
- バグ: `find_avef` の直後のチェックが `if(!dtre)` になっており (L251、本来は `!avef`)、AVE 文字列が見つからない場合に avef=0 のまま `idata+0` を書き換えてファイルを壊しうる。失敗が握り潰される経路がある点に注意。

### 2.5 Cryptiiiic/iBoot64Patcher (main.cpp 427行 + libpatchfinder)

- 世代判定はオフセット `0x280` の `"iBoot-XXXX"` 文字列の数値ベース (libpatchfinder `make_ibootpatchfinder64` L131–298)。閾値: >=7400 iOS15 / >=8400 iOS16 / >=10000 iOS17 / >=11800 iOS18 クラス。iOS15 用サブクラス (761行) が存在する。
- sigcheck パッチ (iOS15 実装 `get_sigcheck_img4_patch` L90–196): IMG4 種別ディスパッチの命令パターンを探索し、検証関数の戻りを `movz x0,#0` に書き換えて常時成功化する。全て命令パターン/文字列 xref 探索で固定オフセットではない。
- その他: debug-enabled 強制 (条件: `__PAGEZERO` 文字列の存在 = カーネルロードルーチン有無)、boot-args 置換 (`-b`)、nvram アンロック+freshnonce (`-n`)、cmd-handler 差し替え (`-c`)。
- 標準実行では BPR パッチ (`get_skip_set_bpr_patch`、t8010 の BPR アドレス 0x2102d0030 を内蔵 L656) は**呼ばれない**。
- 失敗時: 各パッチは try/catch で囲まれ、例外時はエラーを出して return -1、出力ファイルは書かない (main.cpp L188–302)。ただし iOS15 の sigcheck 探索は無限ループ型で、パターン不在時の打ち切りが見当たらない。

### 2.6 verygenericname/sshrd_script (sshrd.sh 819行)

- 流れ: OS 判定 → gaster 自動 DL → DFU 待機 → `irecovery -q` で CPID/MODEL/PRODUCT 取得 → ipsw.me API で**バージョン完全一致**の IPSW を特定 → `gaster pwn` → 同梱汎用 shsh (CPID 別、`0x8010.shsh` 実在) から IM4M 生成 → pzb で部分 DL → iBSS/iBEC 復号 → iBoot64Patcher → 再梱包 → 起動。
- **ファームウェアキーは使わない。** iBSS/iBEC の復号は iOS 18 系 (darwin_major>=24) を除き `gaster decrypt` = pwn 済み実機の SEP kbag 復号に依存する。
- Linux 制約: darwin_major > 22 (iOS 16.1+) の ramdisk 作成は Linux では "doesn't work on Linux" で exit。**iOS 15.8.8 は darwin_major=21 のため Linux でも成立する**設計。
- 起動時の `irecovery -c go` は CPID 0x8010/0x8011/0x8012/0x8015 のみ対象 (N112 は含まれる)。
- 失敗時: `set -e` + ERR_HANDLER で停止し work/ を削除する。ただし sshramdisk/ 側の途中生成物は掃除されず、古い生成物で boot しうる構造。

### 2.7 LukeZGD/Legacy-iOS-Kit

- `bin/linux/x86_64/` に iBootpatch2 / iBoot64Patcher / Kernel64Patcher / KPlooshFinder / kerneldiff / img4 / img4tool / gaster 等の Linux バイナリが実在 (本 VM のローカル展開でも確認済み)。
- restore.sh 本体 (14,000行超) の文字列検索では `Kernel64Patcher` と `ibootpatch2` は **0件**。現行 main のカーネルパッチ実務は `device_ramdisk64()` (L13918–14425) 内の KPlooshFinder + kerneldiff が担う。同梱 ibootpatch2 は別フロー/手動用とみられる。
- Legacy Kit の ramdisk はファームウェアキー依存 (TheAppleWiki 系 JSON から iv/key を取得 L14075)。SSHRD (キー不要) と成立条件が異なる。
- iOS 18 の ramdisk は明示的に拒否される: build が `22*` なら `error "iOS 18 is not supported..."` (L13959)。

### 2.8 asdfugil/openra1n (ipad6 ブランチ、openra1n.c 全3,004行)

- gaster 由来の単一ファイル checkm8 実装 (`gaster_checkm8()` L2756–2880)。機種判定は DFU の USB シリアル内の **SRTG (SecureROM バージョン) 文字列**で行い、`iBoot-2696.0.0.1.33` → CPID 0x8010 (L1400–1404)。**BDID・ボード名による分岐は存在しない。**
- T8010 用定数は全て SecureROM/SRAM の SoC レベル値 (insecure_memory_base 0x1800B0000、func_gadget 0x10000cc44 等、L1406–1436)。stage2 ペイロードは CPID 単位の switch (L2418–2505)。
- ipad6 ブランチの本質 (main との compare): ペイロードに **sigcheck パッチ**を入れたこと (payloadssrc/t8010.S 先頭 `loc_34` の `first patch sigchecks`、SecureROM 0x1004474AC へ mov w0,#0) と、Pongo バイナリを実行時引数に外出ししたこと。iPad 6 という機種専用ではなく「署名なし iBoot を DFU から通す」用途一般の変更。
- Pongo は引数ファイルから読み LZ4 圧縮して送信する (`checkm8_boot_pongo()` L2621–2753)。細かい不具合: `main()` は成功時も EXIT_FAILURE を返す (L2984/L3000)。

### 2.9 dhinakg/aeota (get_key.py 全190行)

- 依存は requests + pyhpke のみ。AEA1 の auth data blob から `com.apple.wkms.fcs-response` / `fcs-key-url` を読み、**Apple のサーバ (wkms-public.apple.com) から秘密鍵 PEM を HTTP GET** し、HPKE (P256/HKDF-SHA256/AES256-GCM) で鍵を開封する (L44–147)。オフラインでは動かない。
- 復号自体は aeota の範囲外で、手順書は macOS の `aea` コマンドか aastuff (macOS 12+) を使う。
- Linux 代替: blacktop の `ipsw` (Go 製、Linux 版あり) は AEA 秘密鍵を内蔵し `ipsw fw aea --pem/--key-val` で復号まで完結する (公式ガイド)。鍵の解決順は 内蔵鍵 → pem-db → Apple サーバ。
- ipsw の内蔵鍵が 18.7.12 (22H390) の FCS 鍵を含むかは未検証 (実行確認はしていない)。

### 2.10 khanhduytran0/devicetree-parse

- フォーマット仕様 (devicetree-parse.c): ノード = u32 n_properties + u32 n_children。プロパティ = char name[32] + u16 size + u16 flags + data (4バイト整列)。flags は iBoot による syscfg 値差し替えの印。
- 本プロジェクトでこの仕様どおりに自作した `scripts/dt_parse.py` が、N112/J171 両 DT を全バイト (134,328 / 160,616 バイト) パース完了した。仕様は 15 世代・18 世代の両 DT で同一だった。
- repack 側 (`repack.m`、Objective-C) の Linux 動作。


# 第3部: 依存関係と実行順序

# DEPENDENCY_MAP — 依存関係と実行順序

対象: asdfugil/ipad6-ipados18 の工程を、依存 (どの部品が何を消費し何を生むか) として整理したもの。
N112 版への読み替えは `N112_COMPATIBILITY.md` を参照。凡例は SOURCE_AUDIT.md と同じ。

## 1. 依存グラフ (テキスト図)

```
[前提] 対象機に 17.7.x がインストール済み・通常起動できること
│
├─(A) SSHRD 系: gaster → iBSS/iBEC (17.7) → SSH Ramdisk 起動
│ └─ 実機作業: onboard blob dump → IM4M
│ 新 APFS ボリューム作成 (Xystem, disk1s8/9)
│
├─(B) ホスト側ビルド系:
│ iPad6 LLB (17.7 IPSW) ─Firmware Key→ 復号 → iBoot64Patcher (sigcheck)
│ → iBootPatch2 (LOCAL_BOOT + kernelcachd/devicetred/EVA 改名) → IM4M で再署名 = LLB.img4
│ iPad7 DT ではなく自機 DT (17.7) → devicetree-parse → dt diff 適用 → repack → IM4M = devicetred.img4
│ iPad7 kernelcache.release.ipad7c → IM4M で包むだけ = kernelcachd
│ iPad7 AVE ファーム → IM4M = EVA.img4
│ iPad7 SEP ファーム (j171/j172) → そのまま sep-firmware.im4p
│ PongoOS (Turdus 版) ビルド → Pongo.bin
│ PongoOS (palera1n iOS15 ブランチ) ビルド → checkra1n-kpf-pongo (KPF)
│ jbinit ビルド → ramdisk.dmg / binpack.dmg
│ turdus 1.0.4 配布物 → sep_racer (モジュール単体)
│ openra1n (ipad6 ブランチ) ビルド
│
├─(C) rootfs 系:
│ iPad7 18 IPSW の rootfs.dmg.aea ─aeota get_key.py (Apple サーバから鍵) → aea 復号→ root.dmg
│ iPad7 18 IPSW の cryptex.dmg.aea ─同上→ os.dmg / app.dmg は平文 dmg を IPSW から直接
│ root.dmg → (実機上で) apfs_invert → 新ボリューム
│ 17 rootfs から: 自機名義ファイル群コピー / Wallpaper・Audio Plug-Ins・BlueTool 差し戻し
│ 18 rootfs 内 dyld: 文字列 cryptex1/current→currend 書換 + ldid 再署名
│ Preboot: cryptex1/currend を作り 17 の apticket/root_hash/trustcache を複製 + os.dmg/app.dmg 配置
│ boot-manifest-hash フォルダへ kernelcachd / devicetred.img4 / EVA.img4 配置
│
└─(D) palera1n rootless で 17 を起動し /var 調整:
nvram p1-fakefs-rootdev=disk1s8、snaputil -c orig-fs、17 の kernelcache を.bak に改名
│
▼
(E) 起動シーケンス (毎回・テザード) — §2
```

## 2. 起動シーケンスの実行順序

| # | 操作 | 担い手 | 入力 → 出力 |
|---|---|---|---|
| 1 | `palera1n -D` | palera1n CLI | DFU 入りのガイドのみ。本体は boot しない |
| 2 | `openra1n <Turdus Pongo.bin>` | openra1n (gaster 系) | DFU 端末 → checkm8 (sigcheck パッチ入り stage2) → PongoOS 起動 |
| 3 | `irecovery -f LLB.img4` | libirecovery | パッチ済み LLB を端末へ送信 (保持させる) |
| 4 | `palera1n -fp -k <Turdus Pongo.bin>` | palera1n CLI | rootful フラグ準備 + Turdus Pongo をシェルで停止状態に |
| 5 | `fuse lock` / `/send sep_racer` / `modload` | PongoOS | sep_racer モジュールをロード (sep payload / sep_flag コマンドが出現) |
| 6 | `/send sep-firmware.im4p` → `sep payload` | sep_racer | ドナー SEP ファームを取り込み |
| 7 | `sep sep_flag 0x12` | sep_racer | 戦略フラグ設定 (意味未確認) |
| 8 | `sep pwn` | PongoOS sep ドライバ + sep_racer.S | SEPROM を TOCTOU レースで制圧し、目標 SEPOS を SEP メモリへ配置 |
| 9 | `/send checkra1n-kpf-pongo` / `modload` | PongoOS | KPF をロード (ipad6_ipados18 分岐: graft 検証無効化 + boot_args 18 形式化) |
| 10 | `palera1n_flags 0x1` | KPF | rootful ビットのみ (ssv なし → 封印スナップショット参照を殺す経路) |
| 11 | `/send ramdisk.dmg` → `ramdisk` | KPF/jbinit | ploosh 起動環境を md0 に配置 |
| 12 | `/send binpack.dmg` → `overlay` | KPF | binpack を /cores/binpack 用に登録 |
| 13 | `xargs serial=3` → `bootx` | PongoOS | LLB.img4 経由で kernelcachd + devicetred を読み、18 を起動 |

手順 3 で送った LLB.img4 が手順 4 の Pongo 再ロードを跨いでどう保持・使用されるか (ステージングの正確な受け渡し) は、openra1n/turdus 側の未読部分に残る。

## 3. 部品の出所一覧

| 部品 | 出所 repo / 配布元 | 版指定 |
|---|---|---|
| 手順・DT diff | asdfugil/ipad6-ipados18 | master (f1d3f08 時点) |
| sep_racer | sep.lol (turdus merula 配布物) | v1.0.4 固定 (URL に sha256) |
| PongoOS (Turdus 版) | turdus-m3rula/PongoOS | submodule |
| PongoOS (KPF) | palera1n/PongoOS | `iOS15` ブランチ (palera1n 公式も -K 差し替え時に同ブランチを指定) |
| KPF 本体 | 上記 checkra1n/kpf | DEV_BUILD=1 でビルド |
| jbinit | palera1n/jbinit | main |
| openra1n | asdfugil/openra1n | `ipad6` ブランチ |
| iBootPatch2 | asdfugil/ibootpatch2 | `ipad6` ブランチ |
| iBoot64Patcher | Cryptiiiic/iBoot64Patcher (SSHRD 同梱版もあり) | — |
| devicetree-parse | khanhduytran0/devicetree-parse | master |
| img4 | xerub/img4lib | — |
| aeota | dhinakg/aeota | main |
| SSHRD | verygenericname/sshrd_script | main |
| palera1n CLI | palera1n/palera1n | リリース版 |
| pongoterm | palera1n/PongoOS `iOS15` の scripts/pongoterm.c | libusb 版が Linux 可 |


# 第4部: 機種互換性と転用判定

# N112_COMPATIBILITY — 機種差分と転用判定

Phase 3 (差分) と Phase 4 (A–E 判定) をまとめた文書。根拠は SOURCE_AUDIT.md の行番号を参照。
凡例: A=そのまま利用可能 / B=設定変更で利用可能 / C=コード修正が必要 / D=新規実装が必要 / E=実現可能性が低い。

## 1. 機種パラメータ比較

| 項目 | iPod touch 7 (対象) | iPad 6 (移植元) | iPad 7 (ドナー) |
|---|---|---|---|
| 識別子 | iPod9,1 | iPad7,5 / 7,6 | iPad7,11 / 7,12 |
| BoardConfig | N112AP | J71bAP / J72bAP | J171AP / J172AP |
| CPID | 0x8010 | 0x8010 | 0x8010 |
| BDID | 0x16 | 0x18 / 0x1A | 0x1C / 0x1E |
| SoC | T8010 (A10, 1.64GHz に制限) | T8010 (A10) | T8010 (A10) |
| RAM | 2GB | 2GB | 3GB |
| 画面 | 4.0" 1136×640、MIPI DSI | 9.7" 2048×1536 | 10.2" 2160×1620、eDP (displayport) |
| Touch ID | なし | あり | あり |
| Cellular | なし | あり (J72b) | あり (J172) |
| 最終 OS | iOS 15.8.8 (19H422) | iPadOS 17.7.11 (21H461) | iPadOS 18.7.12 (22H390) |
| 音声コーデック | Cirrus CS42L81 | — | — |

## 2. DeviceTree 差分

- ノード差分: N112 のみに存在 20件 / J171 のみに存在 54件。
- 表示系が最大の構造差: N112 は `arm-io/mipi-dsim/lcd` (MIPI DSI)、J171 は `arm-io/displayport/lcd` (eDP)。**ドナー DT の表示ノードは移植対象ではなく、N112 側ノードを残すのが正解**。
- タッチ: N112 は `spi2/multi-touch`、J171 は `spi3/multi-touch`。接続バスから違う。
- J171 のみに存在し、18 世代で必須性が疑われるもの: `/osenvironments` の darwinos 環境ノード群 (embedded/macos/trusted/repair)、`/machine-timeouts`、`/chosen/dynamic-object-map`、`/chosen/lock-regs/amcc/amcc-ctrr-b/c/d`。N112 の 15 世代 DT には丸ごと無い。
- iPad 6 の dt diff が追加した jpeg1/dart-jpeg1 ノードは、J71b の 17 世代 DT に 18 カーネルが要求するノードが欠けていたための追加。N112 側で同種の欠落があるかは、N112 DT と J171 DT のノード対応表を作って個別に判定する必要がある (パーサで機械的に出せる)。
- ルートプロパティ差分は compatible / model / target-type 等の識別系のみで、構造的な差は小さい。

## 3. CPU クロック・電源管理

- `arm-io/pmgr` ノードは両 DT でほぼ同一: `voltage-states0`、`perf-regs`、`lost-perf-thresholds`、`clocks` の中身まで一致。
- 検出できた数値差は `mcx-fast-cpu-frequency` の **1644 (N112) / 1944 (J171)** 等の少数。
- 結論: 自機 DT を土台にする iPad 6 方式では、クロック/電圧テーブルは自動的に N112 の値になる。残る検証は「18 世代の CLPC/pmgr ドライバが 15 世代のテーブル形式を受け付けるか」で、プロパティ名と構造が同一であることは実測済みの追い風。

## 4. コンポーネント別 転用判定 (Phase 4)

| # | コンポーネント | 判定 | 根拠 |
|---|---|---|---|
| 1 | openra1n (ipad6 ブランチ) | **A** | 判定は SRTG 文字列→CPID のみ (openra1n.c L1400–1404)。BDID 分岐なし。T8010 全機共通 |
| 2 | img4 (img4lib) | **A** | 汎用ツール。IM4M での包み直しは機種非依存 |
| 3 | aeota get_key.py | **A** | Python + requests/pyhpke、OS 非依存 (get_key.py L24–26)。要ネットワーク |
| 4 | AEA 復号 (blacktop ipsw) | **B** | Linux で完結する仕組みは公式ガイドで実証。22H390 の FCS 鍵の内蔵有無が未検証 |
| 5 | devicetree-parse (parse 側) | **A** | フォーマット仕様が 15/18 両 DT で同一と実測 (自作パーサで全バイト解析成功) |
| 6 | devicetree-repack | **B** | Objective-C 製 (repack.m)。Linux 動作が未検証。自作パーサの逆変換で代替する手もある |
| 7 | iBoot64Patcher | **B** | 世代判定は iBoot バージョン文字列で iOS15 クラスが実在 (libpatchfinder L201–293)。LLB では `__PAGEZERO` 有無で boot-args/debug パッチが黙って外れる点に注意 |
| 8 | iBootPatch2 | **C** | 探索は文字列ベースで 15 世代 LLB にも当たる見込みだが、実物未検証。加えて find_avef のチェックバグ (patch.c L251) の修正が先 |
| 9 | SSHRD_Script (15.8.8 用) | **A** (ツールとして) | darwin_major=21 で Linux 可、キー不要 (gaster decrypt)、0x8010 用 shsh 同梱。※実機使用は現在の許可範囲外 |
| 10 | Legacy-iOS-Kit | **B** | Linux バイナリ一式あり。ただし ramdisk はキー依存で iOS 18 は明示拒否 (restore.sh L13959)。補助ツールとして |
| 11 | turdus PongoOS + sep_racer | **C** | ローダ層は socnum のみで分岐し 0x8010 は明示対象 (sep.c L2089–2124) = 原理は A 相当。ただし sep_racer はクローズドで `sep_flag 0x12` の意味が不明。値を変える必要が出た場合に手が出せない |
| 12 | SEP ファーム (j171) の起動時ロード | **B** | 機構は T8010 で実績あり (iPad 6)。N112 向けの変数は DT 前提 (sep_setup の panic 条件) と SEP 永続データの世代引き継ぎ (未確認) |
| 13 | palera1n KPF (iOS15 ブランチ) | **C** | **必須修正を特定**: `ipad6_ipados18` 判定 (kpf/main.c L2641–2652) の model リストが iPad7,1〜7,6 のみで **iPod9,1 が含まれない**。ここに iPod9,1 を足さないと graft 検証無効化と boot_args 18 形式化が発動しない。カーネルが同一バイナリのためパターン側は問題ない見込み |
| 14 | palera1n CLI / jbinit | **A** | 公式サポートに iPod touch 7 × iOS 15 が明記 (palera1n.1)。setup_fakefs は本手法では未使用 |
| 15 | カーネル (kernelcache.release.ipad7c) | **A** | 無改造で IM4M 包み直しのみ。iPad 6 の実績どおり |
| 16 | LLB (N112 の 15.8.8) | **B** | 復号は gaster kbag (キー不要) か Firmware Keys の二経路。パッチ連鎖 (iBoot64Patcher→iBootPatch2→IM4M) は設計済み |
| 17 | DeviceTree (N112 用 18 対応版) | **D** | 土台 (自機 DT) と道具 (パーサ) はあるが、15→18 の差分そのものは新規作成。差分カテゴリは iPad 6 の diff と本書 §2 が雛形になる |
| 18 | Cryptex 環境 (15 の Preboot に構築) | **D** | 最大の新規実装。設計案は BLOCKERS.md §1 |
| 19 | rootfs 固有ファイル移植・差し戻し | **C** | コピー規則は `n112` パターンに読み替え。BlueTool 等の差し戻しは世代差3で効くか不明、個別検証が必要 |
| 20 | MobileGestalt / idiom 調整 | **B** | rootfs 構築時に plist を直接編集できる立場 (misaka26 系の知見)。4インチ向け SpringBoard 挙動の詰めは残る |
| 21 | jetsam / 2GB 対応 | **B** | iPad 6 (2GB) が 18 を起動した実績が土台。jetsam プリセットの機種別 plist は rootfs 復号後に確認・移植 (BLOCKERS.md §6) |

E 判定は今回なし。全コンポーネントに「実績のある経路」か「具体的な修正点」がある。


# 第5部: ブロッカーと重点調査

# BLOCKERS — 未解決問題と Phase 5 重点調査

凡例は SOURCE_AUDIT.md と同じ。には根拠のファイル・行番号を併記。

## §1. iOS 15 の Preboot に Cryptex 環境を構築する方法 (Phase 5-1)

### 状況
- iPad 6 方式は、17 の Preboot に既存の `cryptex1/current` (apticket.*.im4m、*.root_hash、*.trustcache) を `cryptex1/currend` へ複製し、18 の os.dmg/app.dmg を差し込む (ipad6 README)。
- iOS 15 には Cryptex が無く、N112 の Preboot に cryptex1 自体が存在しない。器から作る必要がある。

### 設計案 (部品は全て実在が確認できた)
1. **フォルダ構成の複製**: 17 世代の Preboot 構造 (cryptex1/currend + boot-manifest-hash 配下) を 15 の Preboot 上に手作業で作る。構造自体はファイル配置の問題で、OS 世代に依存する検証は次項が担う。
2. **apticket IM4M の調達**: LLB 構築で使う onboard blob 由来の IM4M (実機の disk2 dump から生成) が候補。iPad 6 方式でも IM4M は「その端末の署名マニフェスト」として各所で再利用されている。
3. **root_hash / trustcache の生成**: 18 の cryptex dmg 自身から生成できる。trustcache は CRKatri/trustcache 等のツールで dmg から抽出・生成可能で、root_hash は cryptex イメージのハッシュツリーから得る (SE 移植でも trustcache の自機マージが行われていた)。
4. **検証側の無効化**: KPF の graft パッチ2本 (kpf/main.c L2133–2196) が「cryptex の root hash が apticket 側と一致するか」の検証を潰すため、器と中身の厳密な整合はカーネル側では要求されなくなる。**ただし前提として KPF の model リスト修正 (iPod9,1 追加) が必須**。
5. **dyld のパス書き換え**: ipad6 方式の `cryptex1/current` → `currend` 書き換え + ldid 再署名はそのまま使える。

### 残る未確認
- dyld が cryptex をマウントする際、KPF パッチの届かない初期段階 (iBoot→カーネル→dyld のどこか) で apticket の検証が走るかどうか。
- 15 の Preboot の boot-manifest-hash の算出方法が 17 と同一か (フォルダ名の決定規則)。

## §2. N112 で iPad 7 の SEP ファームを起動時ロードできる可能性 (Phase 5-2)

### 追い風
- PongoOS の SEP 制圧は socnum のみで分岐し、0x8010 はレース対象として明記 (sep.c L2089–2124)。BDID・ボード依存は皆無。
- 「餌」となる署名済み SEP について: turdusra1n は `-i` (署名済み) と `-p` (目標) を分ける設計 (ios.cfw.guide)。N112 では自機の 15.8.8 用 SEP が (確認時点で) 署名中であり、餌の候補になる。
- SEPROM の検証を経由しない投入経路 (reload_sepi) と BPR パッチ・事後確認まで一式が公開ソースで読める (sep.c L1003–1234、L173–195、L859–891)。

### リスク
- `sep sep_flag 0x12` の意味。sep_racer モジュールはクローズドで、この値がボード依存だと N112 では変える必要があるが、変える根拠も手段も現状ない。**本プロジェクト最大のブラックボックス**。
- 15 世代 sepOS が作った SEP 永続データ (鍵階層・ペアリング) を 18 世代 sepOS (j171) が引き継げるか。iPad 6 の前例は 17→18 の1世代で、3世代の引き継ぎは前例がない。
- Touch ID 非搭載の影響はローダではなく sepOS 本体とユーザーランド側 (BiometricKit 等) に出る。iPad 6→7 は両機とも Touch ID 搭載のため前例にならない。

## §3. iPad 6 用 KPF の N112 転用 (Phase 5-3)

- ブロッカーは1点に特定できた: `ipad6_ipados18` 判定 (palera1n/PongoOS iOS15 ブランチ `checkra1n/kpf/main.c` L2641–2652) の model リストに iPod9,1 が無い。**修正はこのリストへの iPod9,1 追加 (と、それに伴う分岐名の一般化) のみ**で、パッチ本体 (命令パターンマッチ) はカーネルが同一バイナリのため iPad 6 と同条件で当たる見込み。
- 同じ分岐で boot_args の iOS18 形式への組み替え (L5126–5185) も行われるため、この修正を入れないと graft 以前に boot_args で詰まる可能性が高い。

## §4. N112 用 DeviceTree に必要な 16〜18 世代の差分 (Phase 5-4)

### 実測で確定した欠落カテゴリ
- `/osenvironments` の darwinos 環境ノード群 (iPad 6 の diff が J71b に追加した物と同種)。
- `/machine-timeouts`、`/chosen/dynamic-object-map`、`/chosen/lock-regs/amcc/amcc-ctrr-b/c/d`。
- iPad 6 の diff カテゴリ全般 (chosen への repair-environment / darwinos-security-environment、exclaves 無効化フラグ、manifest への darwinos ノード追加、WLAN module-instance の世代呼称変更) は N112 でも点検対象。ただし WLAN の呼称変更 (figaro→rudder) は iPad 固有の可能性があり、N112 のモジュール名は N112 DT と 18 カーネルの期待値を別途照合する必要がある。

### やってはいけない移植
- 表示系 (displayport/lcd) とタッチ (spi3/multi-touch) は J171 側の物を移植しない。N112 は MIPI DSI + spi2 で、ドライバのマッチは自機ノードが担う。

### 作業手順 (VM 内で完結する)
1. 自作パーサで N112/J171 のノード対応表を作り (完了済み)、J171 にあって 18 カーネルが要求しそうなノードを iPad 6 diff のカテゴリで仕分ける。
2. J171 DT から該当ノードを JSON レベルで移植し、phandle の振り直しを行う repack 実装を用意する (devicetree-repack の Linux 動作確認、または自作)。

## §5. CPU クロック上限と電圧制御 (Phase 5-5)

- pmgr テーブルは両 DT でほぼ同一 (N112_COMPATIBILITY.md §3)。実装方針は「何もしない (自機 DT の値を正とする)」で、iPad 側テーブルを持ち込まない限り過電圧・過クロックの経路は無い。
- 18 世代 CLPC ドライバが 15 世代の `clpc` ノード (p-e-perf-ratio 等) をどう解釈するか。実測では clpc の差は `function-amcperfcounters` の1値のみで、小さい。

## §6. 2GB RAM での iPadOS 18 の動作条件 (Phase 5-6)

- iPad 6 (2GB) が iPadOS 18 を起動し Wi-Fi/BT が動作した実績がある (ipad6-ipados18 本体 + iDownloadBlog の動作報告)。「2GB では起動自体が不可能」ではない。
- 体感が重い主因は jetsam のメモリ上限と SpringBoard の常駐量。jetsam の機種別設定は rootfs 内の `com.apple.jetsamproperties.<識別子>.plist` 系で、iPadOS 18 の rootfs には iPad7,5/7,6 (2GB 機) 用プロファイルが含まれる見込み。
- iPod9,1 用プロファイルが 18 rootfs に存在するか。無ければ iPad7,5 用を土台にリネーム移植するのが現実解。rootfs の AEA 復号 (NEXT_STEPS の Stage A) が終われば VM 内で確認できる。

## §7. その他の未解決

- Activation Lock: 対象実機がロック状態の場合、起動後のアクティベーション通過は本プロジェクトの範囲外 (バイパスは行わない)。SEP/アクティベーションの関係は §2 の永続データ問題とも接続する。
- iBootPatch2 の find_avef バグ (patch.c L251): 使用前に修正必須。
- LLB.img4 のステージング (DEPENDENCY_MAP §2 の未確認): 起動シーケンスの #3→#4 の受け渡し。
- sep_racer のビルド元リポジトリの特定 (turdus の dev/sephaxx ブランチ側の調査が残っている)。


# 第6部: 次のステップ

# NEXT_STEPS — 次に実施する作業と優先順位

全て VM 内の静的解析・ビルド・検証の範囲。実機工程は含まない (許可が別途出るまで凍結)。
根拠は N112_COMPATIBILITY.md / BLOCKERS.md を参照。

## Stage A: rootfs を開く (最優先 — 後段すべての前提)

1. blacktop `ipsw` を VM に入れ、iPad 7 18.7.12 IPSW の rootfs / Cryptex の `.dmg.aea` が Linux で復号できるか検証する (FCS 鍵が 22H390 に対応するかが関門)。ダメなら aeota get_key.py (オンライン取得) + 復号ツールの代替を探す。
2. 復号した rootfs から確認する:
   - `com.apple.jetsamproperties.*.plist` に iPod9,1 用があるか、iPad7,5 用の中身 (BLOCKERS §6)。
   - MobileGestalt の機種定義と idiom 判定まわり (N112_COMPATIBILITY #20)。
   - N112 名義で必要になるファイル (ドライバ dext の Firmware 等) の 18 側の置き場所。
   - `usr/lib/dyld` の cryptex パス文字列の実在確認。
3. Cryptex dmg (os.dmg) から trustcache / root_hash を抽出し、BLOCKERS §1 の器設計を部品レベルで固める。

## Stage B: DeviceTree の 18 対応版を設計する

1. dt_parse のノード対応表から、J171→N112 へ移植すべきノード一覧を確定する (osenvironments、machine-timeouts、dynamic-object-map、amcc-ctrr 群、jpeg/dart の要否)。
2. repack の経路を決める: devicetree-repack を Linux でビルドできるか試し、ダメなら自作パーサの逆変換 (JSON→DT バイナリ) を書く。
3. N112 DT (15) に差分を適用した「N112-18 DT」のドラフトを JSON レベルで作り、往復変換 (parse→repack→parse) で壊れないことを検証する。

## Stage C: KPF の N112 対応

1. palera1n/PongoOS (iOS15 ブランチ) の kpf/main.c L2641–2652 の model リストに iPod9,1 を追加するパッチを作成する (ローカルにソースを取得し、diff として保管。ビルド可否も確認)。
2. ipad6_ipados18 分岐の他の前提 (Darwin 24 判定、boot_args 組み替え) が iPod9,1 でもそのまま妥当か精読する。

## Stage D: ブート部品の静的検証

1. iPod 15.8.8 IPSW から LLB を取り出し (Range 抽出で可)、iBoot64Patcher の iOS15 パターンが当たるか**ドライラン**で確認する。iBootPatch2 は find_avef バグ修正版を用意して同様に確認。
2. N112 DT の `/arm-io/sep` ノードが sep_setup() の前提 (reg / interrupts 4要素 / memory-map SEPFW) を満たすか、パース済み JSON で照合する。
3. SSHRD の 15.8.8 対応はソース上で確認済みのため、実機なしでできる範囲 (スクリプトのドライラン、生成物の構造確認) まで。

## Stage E: 残るブラックボックスの調査

1. `sep_flag 0x12` の意味: turdus の dev/sephaxx ブランチと sep_racer のビルド元を追う。分からなければ「iPad 6 と同じ値を使うしかない」ことを前提条件として明記する。
2. SEP 永続データの世代引き継ぎ: 公開事例 (ダウングレード方向の turdus 利用例) から、sepOS 世代が変わった際のデータ互換の報告を探す。

## 優先順位の考え方

Stage A が全ての前提 (jetsam、MobileGestalt、Cryptex 部品が rootfs の中にある)。次に B (DT) と C (KPF) は独立に進められる。D は A〜C の部品が揃ってからでも遅くない。E は並行調査。
