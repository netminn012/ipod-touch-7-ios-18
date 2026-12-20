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
