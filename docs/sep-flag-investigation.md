# sep_flag 0x12 静的調査 — iPod touch 7 (N112AP) への iPadOS 18.7.12 移植

- 調査日: 2026-12-18
- 方法: Web 公開情報・GitHub リポジトリの読解のみ（raw/API 閲覧）。clone・ビルド・実機接続は一切行っていない。
- 凡例: **事実** = 公開ソースで確認できたこと / **推測** = 根拠のある仮説だが未検証 / **未確認** = 公開情報では決着しなかったこと
- 状態ラベル: `analysed`（静的調査で結論が出た）/ `needs-device-verification`（実機でしか決着しない）/ `unconfirmed`（公開情報に存在しない）
- 先行資料: `docs/sep-cpu-report.md` §1–2、`docs/BLOCKERS.md` §2・§7、`docs/PRE_DEVICE_READINESS.md` §4.1、`tools/ipad6-ipados18/README.md`

---

## 0. 結論サマリ

| # | 項目 | 結論 | 状態 |
|---|---|---|---|
| 1 | `sep_flag` の送り手 | turdus のホスト側 `idevicerestore_fork/src/pongo.c` の状態機械。値は `7`（通常）か `e`（pte ブロック取得時）のみで、分岐条件は `get_pte_block` フラグのみ。CPID・BDID・ボード名は一切見ていない | `analysed` |
| 2 | `sep_flag 0x12` の出自 | asdfugil の ipad6-ipados18 README 初版コミット（2025-06-08）から存在。説明・根拠の記述なし。独立した第2のプロジェクト（amy-and-nicole/iphone-7-7p-ios-16、iPhone 7/7 Plus）も同一バイナリ・同一シーケンスで `0x12` を使用 | `analysed` |
| 3 | 0x12 のビット意味 | 非公開。ビット分解の仮説は §5 参照。`7`/`e`/`0x12` に共通するビットは bit 1 のみ。`0x12` だけ bit 4 が立つ | `unconfirmed`（仮説のみ） |
| 4 | sep_racer のビルド元 | ソースリポジトリは存在しない。配布は sep.lol の v1.0.4 バイナリのみ。`idevicerestore_fork` にはスタブヘッダ＋生成物（gitignore 対象）のみ | `analysed`（不存在の確定） |
| 5 | sep_flag のボード依存性 | 公開ソースの範囲ではボード非依存。SEP 処理全体が socnum（0x8010）のみで分岐し、BDID はどこにも現れない。ただしモジュール内部の分岐は静的に排除できない | `analysed`（公開範囲）/ 残余リスクは `needs-device-verification` |
| 6 | SEP 永続データの世代引き継ぎ（15→18） | 直接の先例なし。OTA 方向（旧データ→新 sepOS）の鍵維持は 17→18 で実測 100/100 の第三者報告あり。逆方向（新 sepOS＋旧 OS）の実績多数とは別問題 | `unconfirmed` |
| 7 | 前提条件 | **iPad 6 と同じ値 `0x12` を使うしかない**。代替値の根拠は公開情報に存在しない | `needs-device-verification` |

---

## 1. turdus のリポジトリ構成（事実）

### 1.1 turdus-m3rula 組織の公開リポジトリ

GitHub API（`https://api.github.com/orgs/turdus-m3rula/repos?per_page=100`、2026-12-18 確認）および組織ページで確認した公開リポジトリは 7 件で、sep_racer のソースリポジトリは無い：

| リポジトリ | 内容 |
|---|---|
| `turdus-m3rula/PongoOS` | checkra1n/PongoOS のフォーク。デフォルトブランチは `dev/sephaxx` |
| `turdus-m3rula/idevicerestore_fork` | ホスト側復元ツール。デフォルトブランチは `sephaxx` |
| `turdus-m3rula/libirecovery` | libirecovery フォーク |
| `turdus-m3rula/turdusra1n_lib` | turdusra1n ライブラリ（archived、2025-03-29 時点） |
| `turdus-m3rula/bugTracker` | issue 専用リポジトリ |
| `turdus-m3rula/libdmg-hfsplus` / `libfragmentzip` | 依存ライブラリのフォーク（先行調査 `docs/sep-cpu-report.md` §1 と一致） |

### 1.2 PongoOS `dev/sephaxx` ブランチ — SEP 処理は本体に存在しない（事実）

- ブランチ一覧（API、2026-12-18）：`build_rule`、`dev/sephaxx`（HEAD `e61c3f606e5c57b9eb9abe05ab46f789accd1e6b`）、`footprint_reduction`、`iOS15`、`m1`、`master`、`md1`、`memcpy_trap`、`tz0`、`usbfix`。
- `src/drivers/` の内容（API `contents/src/drivers?ref=dev/sephaxx` で確認）：`aes, dt, framebuffer, fuse, gpio, hal, mipi, plat, recfg, timer, tz, uart, usb, xnu` のみ。**`sep` ディレクトリは存在しない**。
- すなわち turdus の PongoOS 本体には `sep …` コマンドが一切なく、SEP 処理はすべて modload される sep_racer モジュールに委譲されている。先行調査の結論と一致。
- 参考：上流 checkra1n/PongoOS（`master`）には `src/drivers/sep/sep.c`（2,347 行）・`sep_racer.S` が存在し、`sep pwn` = `seprom_fwload_race()`、`sep payload` 相当 = `seprom_fwload` 等のコマンドテーブルを持つ（§4 参照）。turdus のモジュールはこの系譜のコードをモジュール化＋拡張したものとみられるが、**その対応関係を裏付ける公開ソースはない**。

### 1.3 ホスト側の turdusra1n

- 配布は sep.lol 経由のバイナリ（`turdusra1n`、`turdus_merula`）。ホスト側のソースとして公開されているのは `idevicerestore_fork`（`sephaxx` ブランチ）のみで、turdusra1n 本体のソースリポジトリは組織内に存在しない。
- バージョン情報（公開ログより）：v1.0.0（2025-03-29 初公開）→ v1.0.4（ipad6 手順が使用）→ v1.2（ログ上の sep_racer は 1,211,608 bytes）→ v1.3r3（2026-04-10、turdusra1n モジュール形式の更新あり。出典：https://sekin.in/turdus-merula-explained-sep-exploit-downgrades-for-a9-a10x-iphones-and-ipads/）。
- **注意**：v1.2 以降で sep_racer バイナリが差し替わっている可能性があるため、ipad6 手順が固定する v1.0.4 のバイナリと現行版が同一とは限らない。ipad6 手順は v1.0.4 を明示的に指定している。

---

## 2. ホスト側 `sep_flag` の扱い（事実 — 最も重要な確定部分）

出典：`https://raw.githubusercontent.com/turdus-m3rula/idevicerestore_fork/sephaxx/src/pongo.c`（全 1,343 行、2026-12-18 閲覧）。

### 2.1 状態機械の全体像

`pongo_shell()` 内の `CURRENT_STAGE` 状態機械が、sep_racer の modload 後に次の順序で送信する：

| 順序 | ステージ | 送信内容 | pongo.c |
|---|---|---|---|
| 1 | `SEND_SEP_MODULE` | sep_racer バイナリ本体 | L716–725 |
| 2 | `LOAD_SEP_MODULE` | `modload` | L729–767 |
| 3 | `SET_XARGS` | `sep xargsadd serial=3`（任意） | L805–829 |
| 4 | `SEND_APIGM4TICKET` → `LOAD_APIGM4TICKET` | ApImg4Ticket → `sep manifest` | L917–937 |
| 5 | `SEND_APIGM4TICKET_HASH` → `LOAD_APIGM4TICKET_HASH` | ハッシュ → `sep hash` | L941–961 |
| 6 | `SEND_RSEP` → `LOAD_RSEP` | RestoreSEP → `sep sepfw` | L965–985 |
| 7 | `SEND_SEP_PAYLOAD` → `LOAD_SEP_PAYLOAD` | SEP ペイロード → `sep payload` | L989–1019 |
| 8 | `SEND_SHELLCODE` → `LOAD_SHELLCODE` | シェルコード 128 bytes → `sep shcload`（**CPID 0x8000 / 0x8001 / 0x8003 の場合のみ**） | L1005–1009、L1023–1043 |
| 9 | `SET_SEP_FLAG` | `sep sep_flag 7` または `sep sep_flag e` | **L1047–1065** |
| 10 | `PWN_SEPROM` | `sep pwn` | L1069–1133 |

その他のモジュールコマンド（同ファイル）：`sep shc_get`（L773）、`sep pte_get`（L787）、`sep pte`（L847）、`sep pwn_pte`（L861）。

### 2.2 `SET_SEP_FLAG` の原文（L1047–1065）

```c
if (CURRENT_STAGE == SET_SEP_FLAG) {
    if (idr_client->get_pte_block) {
        PONGO_SEND_MSG("sep sep_flag e\n", "sep_flag");
    }
    else {
        PONGO_SEND_MSG("sep sep_flag 7\n", "sep_flag");
    }
    CURRENT_STAGE = PWN_SEPROM;
    continue;
}
```

**分岐条件は `get_pte_block` の真偽のみ**。CPID・BDID・ボード名・SEP バージョン・デバイス種別はこの分岐に一切関与しない。`sep_flag` の値として公開ホストコードに現れるのは `7` と `e` の 2 値のみで、`0x12` は turdus のホストコードには**一度も現れない**。

### 2.3 N112（CPID 0x8010）への含意（事実＋推論の境界に注意）

- turdus フローでは N112 の CPID 0x8010 は `SEND_SHELLCODE` の条件（0x8000/0x8001/0x8003）に合致しないため、シェルコード送信はスキップされ、`sep payload` の直後に `SET_SEP_FLAG` へ進む（L1005–1015）。
- ipad6 手順のシーケンス（`sep payload` → `sep sep_flag 0x12` → `sep pwn`）は、この「シェルコードなし」の分岐と**同じ形**である。異なるのはフラグ値（7 ではなく 0x12）と、manifest/hash/RestoreSEP の送信を省略している点のみ。

---

## 3. sep_racer モジュールのビルド元追跡（事実 — 不存在の確定）

### 3.1 配布形態：バイナリのみ

- ipad6 README の指定 URL：`https://sep.lol/files/releases/v1.0.4/046aaa68a518c270f3050363c4ce6e0eab0129797a8a0b711f1e9f526266970c47eb4b482298d620e9b8d6546f764fd3/sep_racer`。「This is the same file as the module embedded within turdus 1.0.4」と明記（`tools/ipad6-ipados18/README.md` L65–66、および GitHub 上の同 README）。
  - **未確認**：本調査時点で sep.lol トップページへの fetch は `destination_unavailable` で失敗した。URL 自体の到達性は未検証。ipad6 リリースに同梱のバイナリ有無も未確認（README にはダウンロード先として sep.lol のみ記載）。
- ログに現れるバイナリサイズ：v1.0.4 系で 758,208 / 758,472 bytes（bugTracker #8、#29）、v1.2 系で 1,211,608 bytes（先行調査）。サイズ差はバージョン間でモジュールが大きく変わっていることを示す。
- 他プロジェクトでの同一バイナリ使用：amy-and-nicole/iphone-7-7p-ios-16 の `run.tool` L298 が**同一 URL**から sep_racer を取得している。

### 3.2 `idevicerestore_fork` への組み込み方法（事実）

- `src/pongo.c` L29：`#include "stuff/sep_racer_bin.h"`。
- `src/stuff/sep_racer_bin.h`（140 bytes）は extern 宣言だけのスタブ：
  ```c
  extern unsigned char sep_racer_bin[];
  extern unsigned int sep_racer_bin_len;
  ```
- `src/stuff/.gitignore` は `*.c` の 1 行のみ。すなわちバイト列本体を含む `.c` はビルド時にローカルで生成され、リポジトリにはコミットされない。**バイナリの出自をコミット履歴から追う経路は存在しない**。
- 結論：sep_racer のビルド元リポジトリ・コミットを特定することは公開情報では不可能。`docs/BLOCKERS.md` §7 の「sep_racer のビルド元リポジトリの特定」は「**特定不能（ソース非公開・バイナリ配布のみ）と確定**」として扱うのが正確（§8 参照）。

### 3.3 モジュールの正体に関する間接情報（推測）

- モジュールが登録するコマンド群（`manifest/hash/sepfw/payload/shcload/sep_flag/pwn/shc_get/pte_get/pte/pwn_pte/xargsadd`）のうち、`pwn`・`payload` 系は上流 checkra1n/PongoOS の `sep.c` コマンドテーブル（`SEP_COMMAND("pwn", …, seprom_fwload_race)`、L2153 等）と対応する。`manifest/hash/sepfw/sep_flag/shc_get/pte_get` は上流に存在しない turdus 追加コマンドとみられる。
- したがって sep_racer は「上流 sep.c のレース本体＋ turdus 独自の前処理（manifest/RestoreSEP/シェルコード取り回し）とフラグ制御」を一体化したモジュールである可能性が高い。ただしこれは対応関係からの推測であり、**モジュール内部の実装を断定する根拠はない**。

---

## 4. `sep_flag 0x12` の出自（事実）

### 4.1 ipad6-ipados18 での初出

- `tools/ipad6-ipados18/README.md` L357（および GitHub 上の同ファイル）の起動シーケンス：
  ```
  printf 'fuse lock\n/send %s\nmodload\n/send %s\nsep payload\nsep sep_flag 0x12\nsep pwn\n…'
  ```
- GitHub blame（`master` ブランチ）によれば、この行は**リポジトリ初版コミット（2025-06-08）から存在**し、その後変更されていない。コミットメッセージ・README 内に値の説明は一切ない。0x12 の選択理由は公開記録に残っていない。
- ローカルの `tools/ipad6-ipados18/projects/` はサブモジュール未初期化（空ディレクトリ）のため、追加の手がかりはローカルには無い。

### 4.2 独立した第2の使用例：iphone-7-7p-ios-16（事実 — 重要）

- `https://raw.githubusercontent.com/amy-and-nicole/iphone-7-7p-ios-16/main/run.tool` L408–418（`boot_device` 関数）：
  ```
  /send sep_racer
  modload
  /send custom_sep.im4p
  sep payload
  sep sep_flag 0x12
  sep pwn
  ```
- 同プロジェクトは iPhone 7 / 7 Plus（d10ap / d11ap、CPID 0x8010、**BORD は C / 8 / E / A の 4 通りを run.tool L565–623 で分岐**）を対象とし、**ボードが異なっても `0x12` を変えていない**。sep_racer バイナリも ipad6 と同一 URL（v1.0.4）から取得している（run.tool L298）。
- すなわち `0x12` は「iPad 6 専用の値」ではなく、**A10（T8010）機の payload-only フローで少なくとも 2 つの独立プロジェクトが共通して使う値**である。ただし両プロジェクトとも asdfugil の手順を参照している可能性が高く（run.tool L333 に "largely based on Nick Chan's ios 18 for ipad 6" と明記）、完全に独立した発見とは言えない点に注意。

### 4.3 その他の出現箇所

- Web 検索（`"sep_flag"`、2026-12-18）でヒットする公開資料は ipad6 README、turdus bugTracker のログ（値は出ない）、および上記 2 プロジェクトのみ。フォーラム・ガイド・issue のいずれにも `0x12` の定義・説明は存在しない。
- turdus の issue ログは "sent sep_flag msg" としか記録せず、値はログに出ない（bugTracker #8）。

---

## 5. 0x12 のビット分解と仮説（推測 — 未検証であることを明示）

### 5.1 既知の 3 値の二進表示（事実）

| 値 | 10進 | 二進 | ビット位置（立っているもの） |
|---|---|---|---|
| `7`（turdus 通常） | 7 | `0b00111` | 0, 1, 2 |
| `e`（turdus・pte 取得時） | 14 | `0b01110` | 1, 2, 3 |
| `0x12`（ipad6 / iphone-7 手順） | 18 | `0b10010` | 1, 4 |

### 5.2 観察できる関係（事実としてのビットパターン）

1. **bit 1 は 3 値すべてに共通して立つ唯一のビット**である。
2. `e` は `7` を 1 ビット左シフトしたもの（`7 << 1 = 14`）と等しい。
3. `0x12` だけ bit 4 が立つ。`7`・`e` には bit 4 はない。
4. `0x12` は `7`・`e` と bit 0・2・3 を共有しない。

### 5.3 仮説 A：ビットマスク説（推測）

`sep_flag` が「事前にモジュールへ渡したアイテム／適用する処理の選択」を表すビットマスクだとする：

- turdus フル装備フロー（manifest＋hash＋RestoreSEP＋payload＋shellcode）が `0b111`（7）、pte 取得時が `0b1110`（e）、payload-only フローが `0b10010`（0x12）。
- この解釈では、bit 1 が 3 フロー共通＝レース実行そのものに必須の何か（例：fwload レースの実行）、bit 4 が payload-only フロー固有の何か（例：manifest/RestoreSEP 無しでの起動、または RestoreSEP を使わず SEP ペイロードを直接ロードする経路）を示す可能性がある。
- **根拠の限界**：ビットと処理の対応付けは、3 つの観測値だけからは一意に定まらない。`7` と `e` の差分は `get_pte_block` という 1 条件に対応するが、`0x12` との差分に対応する条件は公開情報にない。モジュール内部の分岐は静的に追えないため、この仮説は検証不能のままである。

### 5.4 仮説 B：モード番号（enum）説（推測）

`sep_flag` がビットマスクではなく処理モードの番号だとする：

- 7＝turdus 標準モード、14（e）＝pte キャプチャモード、18（0x12）＝payload-only（＝「餌」なし・直接ロード）モード。
- この場合ビット分解は無意味であり、値を変えることはモード切替と等価になる。`e = 7 << 1` という関係は偶然の一致となる。
- 仮説 A と B は公開情報では区別できない。

### 5.5 参考：上流 sep.c のシェルコード・ディスパッチ（事実・ただし別機構）

- 上流 `sep.c` の `seprom_fwload_race()`（L1238–1666）は、AOP SRAM に置くシェルコード内で `remote_sts` の値 1〜5 をディスパッチする（L1430–1450 付近：`cmp r0, #1` … `cmp r0, #5`）。各値は「クリア／読取／書込／呼出／ジャンプ」系の操作に対応する。
- **注意**：これは `sep_flag` とは別の機構（レース中の SEP 側シェルコードと AP 側の通信プロトコル）であり、`sep_flag` のビット定義と直接結びつける根拠はない。混同しないこと。ここに挙げるのは「turdus モジュール内部にも同種の小さい整数ディスパッチが存在しうる」という類推の材料としてのみである。

### 5.6 仮説のまとめ

- どの仮説も「0x12 の意味」を確定させない。**静的調査で到達できるのは「3 値のビットパターンと、そのパターンから読める制約」まで**である。
- 唯一の確実な手がかりは §4.2 の実績面：`0x12` は A10 機の payload-only フローで複数ボードにわたり実際に使われ、起動実績がある値である。

---

## 6. sep_flag はボード依存か（事実＋残余リスク）

### 6.1 公開ソースで確認できた分岐条件（事実）

| レイヤ | 分岐のキー | ボード（BDID）の出現 |
|---|---|---|
| turdus ホスト `pongo.c` の `SET_SEP_FLAG` | `get_pte_block` のみ（L1049） | なし |
| turdus ホストのシェルコード送信可否 | CPID 0x8000/0x8001/0x8003（L1005） | なし（SoC 世代の区別のみ） |
| 上流 PongoOS `sep.c` の `sep_auto()` | socnum 0x8010/0x8011/0x8012 → レース、0x8015 → スキップ（L2089–2124） | なし |
| 上流 PongoOS `sep.c` の BPR 確認 | socnum 0x8010/0x8011 → `0x2102d0030`、0x8015 → `0x2352d0030`（L861–881） | なし |
| 上流 PongoOS `sep.c` のパニック長判定 | socnum < 0x8015 → 64 bytes、0x8015 → 400 bytes（L442–444） | なし |
| `reload_sepi()` / `seprom_fwload_race()` | SoC 依存のアドレス・サイズのみ（TZ0 ベース等） | なし |

- **N112 の socnum は 0x8010** で、iPad 6（j71b/j72b）・iPhone 7（d10ap/d11ap）と同じくレース対象の分岐に入る。SEP 処理の公開コードはすべて SoC 番号で分岐し、BDID・ボード名は一度も現れない。
- ボード依存の入力は SEP ファームウェアイメージ自体（j171 用と n112 用は別物）と、個人化に使うマニフェスト／チケット側に集約されている。`sep_flag` 自体にボード固有値を入れる設計である証拠は公開ソースにない。

### 6.2 残余リスク（推測・未確認）

- sep_racer モジュールはクローズドソースのため、モジュール内部で DT・BDID・SEP ファームウェアのバージョン等を読み分岐している可能性を**静的に排除できない**。ただしそのような分岐が存在する証拠もない。
- 実績面では、同一値 `0x12` が j71b・j72b・d10ap・d11ap（BORD 4 通り）で使われていることが、ボード依存説に対する反証材料になる（§4.2）。
- **結論**：公開ソースの範囲では `sep_flag` はボード非依存と判断できる。残る不確実性はモジュール内部のみであり、実機検証でしか潰せない。

---

## 7. SEP 永続データの世代引き継ぎ（15 世代 → 18 世代）（事実＋未確認）

### 7.1 方向の整理（事実）

本プロジェクトの方向は、公開実績の主流とは**逆向き**である：

| 方向 | 内容 | 公開実績 |
|---|---|---|
| 新 sepOS ＋ 旧 OS（ダウングレード方向） | turdus の主用途。最大約 6 世代差の復元例あり（iOS 9.3.1/10.3.3/11.4 ← 署名中 15.8.3/16.7.x の SEP）。症状カタログあり（LukeZGD gist） | 多数 |
| 旧データ → 新 sepOS（OTA と同方向） | 通常の iOS アップデートと同じ方向。Apple が毎世代検証している経路 | 間接的な報告のみ（§7.2） |
| 旧データ → 新 sepOS、かつ**別ボードの sepOS**（本プロジェクト） | 15 世代 N112 の SEP 永続データを 18 世代 j171 sepOS が読む | **先例なし** |

### 7.2 OTA 方向の鍵維持に関する第三者実測（事実・間接証拠）

- SentinelOne 系ブログ "Secure Enclave key persistence on iOS: a tested matrix"（https://sentinelden.com/blog/secure-enclave-key-persistence-ios）によれば、SE 保護鍵 100 個 × 3 種のアクセス制御設定で、**iOS 17 → 18 アップグレード後の鍵生存率は 100/100**。同記事は「Apple has historically maintained SEP key continuity across iOS upgrades」「migration uses an SEP-internal re-encryption process」と述べる。
- **限定事項**：これは通常の OTA アップグレード（同一デバイス・同一ボードの sepOS）での keychain 鍵の生存実測であり、（a）3 世代差（15→18）、（b）別ボード（j171）の sepOS、（c）パスコード試行カウンタ・ペアリング等の SEP 永続データ全般、のいずれについても直接の証拠にはならない。引用は「OTA と同方向である限り、原理的にはダウングレード方向より条件が良い」という作業仮説の支持材料にとどまる。

### 7.3 逆方向の実績が示すこと（事実）

- blackbird 初公開デモ（2023-07、iPhone 6s → iOS 10.0.1）ではパスコードが機能し続けたことが特筆された（iDownloadBlog）。裏を返せば、SEP を非互換のままにしたダウングレードではパスコード処理・暗号データアクセス・Touch ID・Apple Pay が壊れるのが従来の常態だった。
- futurerestore 世代の症状カタログ（LukeZGD gist、https://gist.github.com/LukeZGD/9d781f1b03a69fa46869384a9407a41a）：iOS 16 SEP は iOS 14.2 以下と完全非互換、14.3–15.x とも部分非互換。
- feiyehua/atera1n の報告：iPad mini 4 を iOS 15.8.8 から 11.4 へ復元し「パスワード、Touch ID、スリープを含む全てが正常動作」（約 4 世代差、逆方向）。
- これらはいずれも逆方向の話であり、本プロジェクトの順方向の可否を直接証明しない。

### 7.4 本プロジェクト固有の事情（事実）

- 対象 iPod touch 7 は Activation Lock 中のジャンク個体であり、アクティベーション可否は本プロジェクトの成否基準に含めない（バイパス用途ではない）。したがって SEP 永続データの引き継ぎ失敗が直ちにプロジェクト失敗を意味するわけではないが、パスコード・鍵階層の扱いは起動可否・データアクセス可否に直結しうる。
- **結論**：15 世代 SEP 永続データ → 18 世代 sepOS の引き継ぎ可否について、公開事例・報告は見つからなかった（無いと明記する）。実機でのみ決着する。

---

## 8. 前提条件とリスク（needs-device-verification）

### 8.1 採用する前提条件

- **SEP ロード時は `sep sep_flag 0x12` を iPad 6 手順どおりに使う**。代替値（turdus 標準の `7` 等）の根拠は公開情報に存在しないため、0x12 以外の値を試す合理的根拠はない。
- 使用する sep_racer バイナリは **turdus v1.0.4 のもの**（ipad6 手順・iphone-7 手順と同一の URL・同一世代）。v1.2 以降のバイナリ（1,211,608 bytes）は別物であり、0x12 との組み合わせ実績は確認されていない。
- シーケンスは payload-only（`sep payload` → `sep sep_flag 0x12` → `sep pwn`）とし、manifest/hash/RestoreSEP/shcload は送らない。SEP ファームウェアは j171 用（`sep-firmware.j171.RELEASE.im4p`）を用いる。

### 8.2 リスク一覧

| # | リスク | 根拠・現状 | 影響 | 検証方法（実機） |
|---|---|---|---|---|
| R1 | モジュールが `0x12` を受理しない／想定外の経路に入る | ビット定義が非公開。受理可否はモジュール内部のみが知る | SEP 起動失敗、以降の bootx に進めない | 実機でシーケンスを実行し、Pongo ログ・SEP 起動の成否を確認する |
| R2 | `0x12` が N112 固有の条件（Touch ID 無し等）と干渉する | 公開ソースにボード分岐はないが、モジュール内部は排除できない | SEP 初期化失敗／panic | 同上。失敗時は Pongo の panic ログを確認する |
| R3 | v1.0.4 バイナリと 18.7.12 の j171 sepOS の組み合わせが未検証 | ipad6 実績は 18.x の j171/j172、iphone-7 実績は 16.6.1 のカスタム SEP。18.7.12 との組み合わせは ipad6 の 18.x 実績に依存する | SEP ロード失敗 | 同上 |
| R4 | SEP 永続データ（15 世代）が 18 世代 sepOS に引き継げない | §7 のとおり直接の先例なし | パスコード・鍵階層の不整合、最悪の場合起動後の暗号データアクセス不能 | 実機で起動後の動作確認。ただし Activation Lock 個体のため評価範囲は限定される |
| R5 | sep.lol の v1.0.4 バイナリが入手不能になる | 本調査時点で sep.lol トップへの fetch が失敗（`destination_unavailable`）。URL 自体の到達性は未検証 | 手順の再現不能 | 入手経路の再確認（ipad6 リリース同梱物の有無等）。バイナリの入手・保管は実機作業前の準備項目とする |

### 8.3 失敗時のフォールバック候補（推測 — 実機フェーズでの検討用）

- turdus 標準フローへの切り替え：manifest＋hash＋RestoreSEP＋payload＋（CPID 条件外のため shcload なし）＋`sep sep_flag 7`＋`sep pwn`。ただし RestoreSEP（署名中の 15.8.8 用 SEP 等）の調達と、ipad6 手順からの大幅な逸脱を伴うため、**0x12 失敗時の第2候補**として位置づける。現時点で `7` が N112 で正しいという根拠はない。
- `sep_flag` の値を変えるだけの試行（例：`7` を payload-only フローで送る）は、仮説 A/B のいずれが正しいかで意味が変わるため、場当たり的な試行は避け、Pongo ログの観察を先行させること。

---

## 9. `docs/BLOCKERS.md` への反映提案（親への報告用 — 本ドキュメントでは更新しない）

### §2（SEP）への反映提案

- リスク項目「`sep sep_flag 0x12` の意味」は**内容を更新すべき**。現状の「ボード依存だと N112 では変える必要があるが、変える根拠も手段も現状ない」という記述に対し、本調査で以下が追加された：
  1. turdus ホストコードの分岐条件は `get_pte_block` のみで、ボード依存の証拠はない（§2.2、§6.1）。
  2. 独立した第2プロジェクト（iphone-7-7p-ios-16）が 4 通りの BORD で同一値 `0x12` を使用している（§4.2）。
  3. したがって「ボード依存の可能性」は弱まったが、モジュール内部の分岐は排除できないため、リスク自体は残る。**結論は「0x12 をそのまま使う前提」に変わらないが、根拠の強さは上がった**。
- リスク項目「15 世代 sepOS が作った SEP 永続データ〜」は変更なし。ただし OTA 方向の鍵維持に関する第三者実測（17→18 で 100/100）を間接証拠として追記できる（§7.2）。

### §7（その他）への反映提案

- 項目「sep_racer のビルド元リポジトリの特定」は**調査完了として扱える**：ソースリポジトリは存在せず、配布は sep.lol の v1.0.4 バイナリのみで、組み込みは gitignore 対象の生成物経由と確定した（§3）。「特定」ではなく「不存在の確定」としてクローズし、残課題を「バイナリの入手・保管（R5）」に置き換えるのが適切。

---

## 10. 未解決事項リスト

1. `sep_flag` 各ビットの正式な定義 — 公開情報に存在しない。残る経路は sep_racer バイナリの静的解析（本調査の範囲外）または実機での挙動観察のみ。
2. `0x12` を N112AP に送ったときの受理可否と起動経路 — 実機のみ。
3. 15 世代 SEP 永続データ → 18 世代 sepOS の引き継ぎ可否 — 公開先例なし。実機のみ。
4. sep.lol の v1.0.4 バイナリ URL の到達性 — 本調査時の fetch が失敗。未検証。
5. turdus v1.2 以降の sep_racer と `0x12` の組み合わせ可否 — 実績なし。ipad6 手順は v1.0.4 に固定しているため当面は対象外。

---

## 出典一覧

- turdus-m3rula/idevicerestore_fork（`sephaxx`）`src/pongo.c` — https://raw.githubusercontent.com/turdus-m3rula/idevicerestore_fork/sephaxx/src/pongo.c（`SET_SEP_FLAG` L1047–1065、`LOAD_SEP_PAYLOAD` L1001–1019、シェルコード条件 L1005–1009）
- turdus-m3rula/idevicerestore_fork（`sephaxx`）`src/stuff/sep_racer_bin.h`（スタブ）・`src/stuff/.gitignore`（`*.c`）— GitHub API 経由で確認
- turdus-m3rula/PongoOS（`dev/sephaxx`）— https://github.com/turdus-m3rula/PongoOS/tree/dev/sephaxx（`src/drivers/` に `sep` なし。API で確認。HEAD `e61c3f60`、ブランチ一覧は API `…/PongoOS/branches`）
- turdus-m3rula 組織リポジトリ一覧 — https://api.github.com/orgs/turdus-m3rula/repos?per_page=100
- checkra1n/PongoOS（`master`）`src/drivers/sep/sep.c` — https://raw.githubusercontent.com/checkra1n/PongoOS/master/src/drivers/sep/sep.c（`seprom_fwload_race()` L1238–1666、`sep_auto()` の socnum 分岐 L2089–2124、BPR 確認 L861–881、コマンドテーブル L2129–2161）
- asdfugil/ipad6-ipados18 README — https://github.com/asdfugil/ipad6-ipados18（`sep sep_flag 0x12` は README L357。blame によれば初版コミット 2025-06-08 から存在。sep_racer URL は同 README L65）
- amy-and-nicole/iphone-7-7p-ios-16 `run.tool` — https://raw.githubusercontent.com/amy-and-nicole/iphone-7-7p-ios-16/main/run.tool（`sep sep_flag 0x12` L408–418、sep_racer 取得 L298、BORD 分岐 L565–623）
- turdus-m3rula/bugTracker #8 / #29 — https://github.com/turdus-m3rula/bugtracker/issues/8、https://github.com/turdus-m3rula/bugtracker/issues/29（"sent sep_flag msg" ログ、sep_racer 758,208 / 758,472 bytes）
- Turdus Merula 解説（バージョン履歴 v1.3r3 等）— https://sekin.in/turdus-merula-explained-sep-exploit-downgrades-for-a9-a10x-iphones-and-ipads/
- iOS Guide（turdus merula）— https://ios.cfw.guide/turdusmerula/
- SEP key persistence 実測（17→18 で 100/100）— https://sentinelden.com/blog/secure-enclave-key-persistence-ios
- blackbird 初デモ報道 — https://www.idownloadblog.com/2023/07/31/blackbird-sep-downgrade/、https://blog.rottenwifi.com/blackbird-sep-exploit-enabled-the-first-public-iphone-firmware-downgrade-with-working-passcode-support/
- SEP 非互換症状カタログ — https://gist.github.com/LukeZGD/9d781f1b03a69fa46869384a9407a41a
- feiyehua/atera1n — https://github.com/feiyehua/atera1n

## 追記（2026-12-18 19:00 JST、親担当による確認）

- sep.lol からの `sep_racer` v1.0.4 バイナリの直接取得を VM から試みたが、接続自体が失敗した
 （`curl https://sep.lol/files/releases/v1.0.4/046aaa68a518c270f3050363c4ce6e0eab0129797a8a0b711f1e9f526266970c47eb4b482298d620e9b8d6546f764fd3/sep_racer` → http:000、0バイト）。
  子エージェントの fetch 失敗と一致し、**sep.lol はこの VM から到達不可**と確定。
  バイナリの入手は別経路（ユーザーの PC 等の別ネットワーク、または turdus 1.0.4 配布物そのもの）
  が必要。入手後は `data/sep/sep_racer` に保管し、SHA-256 を本書に記録すること。
- BLOCKERS.md §2・§7 への反映は親担当が実施済み（本書の提案どおり）。
