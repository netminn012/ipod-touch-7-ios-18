# RD17 `bk_files` ハードゲート精査

作成: 2026-12-20。対象: `refs/iphone-7-7p-ios-18/tools/rd17/rd17payload.c`（776 行、REAL SPLIT v21 相当のソース）。
読み取りのみで精読。実行・コピーなし。照合対象: `docs/iphone7-ios18-adaptation.md` §1(h)・§2・§3。

## 結論

- `bk_files` は「アクティベーションファイルのバックアップで、読み取りに成功した通常ファイルの数」である。アクティベーションレコード（`activation_records`）だけを数えるのではない。Data 直下の 6 経路＋`containers/Data/System/<uuid>/Library/{activation_records, internal}` を合計する。
- ゲート `if (!bk_files) { goto out; }` は **REAL_SPLIT ビルド限定**（`#ifdef REAL_SPLIT`）。同梱バイナリは build スクリプトの注記上 REAL SPLIT v21 であり、`run.tool` も `REAL_SPLIT=1` でビルドすると述べているため、実際に使うバイナリにはゲートが入る見込み。ただし `.c` を無条件でコンパイルするとドライランになり、バックアップ呼び出しもゲートもコンパイルされない。
- 未アクティベート端末（`activation_records` 不在）でも、`mobile/Library/Preferences` 等の他経路にファイルがあれば `bk_files > 0` となりゲートは通る。`activation_records` の不在だけでは 0 にならない。N112 での実測は未確認。
- ゲートに引っかかっても Data は壊れない。分割せず、そのまま 30 秒後にリブートする安全側の失敗である。ただしゲートの結果は NVRAM には残らないため、画面・ログの確認が必要。
- 分割の成否と Activation Lock の解決は別問題。分割に成功しても、18 初回起動時の Setup Assistant によるアクティベーション要求は残る（`iphone7-ios18-adaptation.md` §3 の第2の問題）。

## 1. `backup_activation()` が何を数えているか

### 呼び出し位置と条件

- 呼び出しは `rd17payload.c` L645、`#ifdef REAL_SPLIT` 内。Data ボリュームの read-only マウント（`mount_apfs -R -o rdonly`、L618）が成功（`mrc == 0`）した場合にだけ呼ばれる。マウント失敗時は L662–663 で `goto out` し、バックアップ自体が走らない。
- バックアップ先は fakefs 上の `<sdir>/backup`（`sdir` は `/mnt8/portdiag/rd17-NN`）。fakefs がマウントできていない（`sdir[0] == 0`）場合、L346 で即 return し、コピーは 0 件のままになる。

### カウント対象（すべて Data マウント `/mnt2` からの相対パス）

固定の 6 経路（L351–352）：

| # | 相対パス（`/mnt2/` 以下） | 内容 |
|---|---|---|
| 1 | `root/Library/Lockdown` | ペアリング・Lockdown 状態 |
| 2 | `wireless/Library/Preferences` | 無線関連の設定 |
| 3 | `mobile/Library/FairPlay` | FairPlay 関連 |
| 4 | `keybags` | Data の鍵袋（keybag） |
| 5 | `mobile/Library/Preferences` | ユーザ設定（通常ファイルが多数ある経路） |
| 6 | `root/Library/Preferences` | システム設定 |

さらに、`/mnt2/containers/Data/System/` 下の各 UUID ディレクトリについて（L358–376）：

- `Library/activation_records` — アクティベーションレコード本体
- `Library/internal` — `data_ark` 等

### カウントの規則（`copy_tree()`、L314–336）

- 数えるのは **読み取りに成功した通常ファイル（`DT_REG`）のみ**。`bk_files++` は `open(a, O_RDONLY)` 成功後に `copy_file(a, b)` を呼んでから行われる（L328–331）。
- ディレクトリは別カウンタ `bk_dirs`（L319）。シンボリックリンクは数えない（`DT_DIR`／`DT_REG` 以外は無視）。
- 開けなかったファイルは `bk_fail++` で、数えない。コメント（L311–312）によれば、パスコード未入力時のデータ保護クラスが原因の unreadable がここに入る。
- 存在しない経路は無言で 0 件寄与（`opendir` 失敗で即 return、L317–318）。エラーにならない。
- 再帰の深さ上限は 12（L326）。それより深いファイルは数えない。
- **注意：カウントは「列挙できた数」であり「書き込み成功数」ではない。** `copy_file()`（L298–312）の書き込み先 open 失敗は無視され、それでも `bk_files++` される。fakefs が満杯・read-only 等でバックアップ実体が壊れていても、ゲートは通る可能性がある。

### 終了時の報告

L377–379：`backup: %d files, %d dirs, %d unreadable -> <base>` を画面と summary に出す。`bk_files` の値はここで確認できる。

## 2. ゲート `if (!bk_files) goto out` の正確な挙動

### ソース上の位置

L701–705（`#ifdef REAL_SPLIT` 内、L695 から始まるブロック）：

```c
#ifdef REAL_SPLIT
	if (have_user) {
		say("a \"User\" volume already exists: the split was already done. NOT running apfs_migrator again");
		sum("User volume exists: migrator NOT run");
		goto out;
	}
	if (!bk_files) {
		say("the activation backup copied nothing: NOT splitting");
		sum("no backup: migrator NOT run");
		goto out;
	}
#endif
```

- ゲートは `apfs_migrator` 呼び出し（L707 以降）の直前にある。`have_user`（User ボリュームが既に存在＝分割済み）のチェックが先にあり、次が `bk_files` ゲート。
- `bk_files == 0` の場合：画面に `the activation backup copied nothing: NOT splitting`、summary に `no backup: migrator NOT run` を残し、`out:` ラベルへ飛ぶ。**`apfs_migrator` は実行されず、チェックポイントのコミットも行われない。**

### `goto out` の先で起きること（L752–776）

- gigalocker のシャットダウン（`gl == 0 || idp == 0` の場合）、xART のアンマウント、`save_logs()`、fakefs のアンマウント。
- summary を画面に再表示し、30 秒後に `reboot(0)`。端末は分割前の状態のまま再起動する。Data への書き込みは行われていない（Data は read-only マウント＋アンマウントのみ。ただし `APFS_FSCTL_UNMOUNT_CRYPTO_HINT` の fsctl 呼び出し 2 回は実行済み）。
- すなわちゲートに引っかかる失敗は**安全側の no-op**であり、データ破壊や半分割状態を生まない。再試行は `run.tool` の `RD17=1` での再実行で可能（`run.tool` L2084 のメッセージ通り）。

### ゲート結果の観測方法（注意点）

- ゲートの判定結果は **NVRAM（`rd17=...`）には書き込まれない**。NVRAM に残るのは `start`、デバイス一覧、`nofake`／`nodata`、`xmnt=… idp=… gl=…`、`mnt=…`、`hint4=…` まで。`mig=…` は migrator 実行後にしか書かれない（L744）。
- したがってゲートで止まった実行は、NVRAM 上では「`hint4=` まで進んで `mig=` が無い」状態として見える。`mig=` が無いことだけでは migrator 失敗とゲート停止の区別がつかない。区別には画面の summary（`no backup: migrator NOT run`）か、fakefs 上の `/portdiag/rd17-NN/rd17.log` が必要。fakefs マウント失敗時はログも画面のみになる。
- `bk_files` の値そのものは `backup: N files, ...` の行（L378）で確認できる。これが 0 か否かがゲート判定と一致する。

### ビルド条件の注意（adaptation.md §3 への訂正）

- adaptation.md §3 はゲートを無条件の記述として扱っているが、正確には **`#ifdef REAL_SPLIT` 付き**である。
- `build_rd17.sh` L26–34：`COMPILE=1 REAL_SPLIT=1` のときだけ `-DREAL_SPLIT` でコンパイルされる。無指定でコンパイルするとドライランになり、`MODE_NAME` は `DRY RUN`、migrator には `-n` が付き（L709–711）、`backup_activation()` の呼び出しも `have_user`／`bk_files` ゲートもコンパイルされない。
- 実際に使う同梱バイナリ `tools/rd17/rd17payload` については、`build_rd17.sh` L26 の注記「The shipped tools/rd17/rd17payload is the REAL SPLIT v21 build」および `run.tool` L2068–2070（`built by tools/rd17/build_rd17.sh with REAL_SPLIT=1, v21`）により、ゲート入りとみなす。**本タスクではバイナリの実物検証はしていない**（読み取り対象は `.c` のみ、実行・コピー禁止のため）。バイナリとソースの対応は注記の記載に依存する。
- 実績：`run.tool` L2072 の注記によれば、これまでの実分割は run 20 の 1 回のみ（iPad 7 の stock sepOS をソースとして iPhone 7 をターゲットにした実分割）。アクティベート済み iPhone 7 での成功例であり、未アクティベート機での実行例はリポジトリ内に無い。

## 3. `bk_files` が 0 になる条件

`bk_files` は静的変数で 0 初期化（L314）。`backup_activation()` が 1 回だけ呼ばれ、加算されるのは上記カウント規則による。0 のままになるのは次のいずれか。

### (a) fakefs がマウントできていない（最も現実的な経路）

- fakefs の検出は `find_volumes()`（L458–486）で、`/portdiag` を含むボリュームを内容で探す。見つからない／`mount_apfs` が失敗すると L570–572 で `sdir[0] = 0`、`nv("nofake")`。
- その後の `backup_activation()` は L346 で即 return（`backup: fakefs not mounted, NO BACKUP`）。`bk_files` は 0 のままゲートに到達し、分割しない。
- この場合、ログも fakefs に残らず画面のみになる。

### (b) Data のカウント対象がすべて空・不存在・読取不可

- 6 経路すべてに通常ファイルが無く、かつ `containers/Data/System/<uuid>/Library/{activation_records, internal}` にも読取可能な通常ファイルが無い場合。
- 個別の要因：経路自体が存在しない（opendir 失敗で 0 件寄与）、ファイルが 0 件、すべてシンボリックリンク、すべてデータ保護で開けない（`bk_fail` に回る）、再帰深さ 12 を超えている。
- 実機の Data ボリュームが iOS 15 で一度でも起動していれば、`mobile/Library/Preferences` と `root/Library/Preferences` に通常ファイルが存在するのが通常であり、この条件は成立しにくい。ただし N112 の Data の実内容は未確認（§4 参照）。

### (c) バックアップが呼ばれない（ゲートに到達すらしない）

厳密には `bk_files == 0` ではないが、結果として分割しない別経路。区別のために列挙する：

| 条件 | ソース | 結果 |
|---|---|---|
| Data ボリュームが見つからない | L575–579 | `nodata`、即 `goto out` |
| `init_data_protection` 失敗（`idp != 0`） | L609–612 | `init_data_protection failed: NOT touching Data`、`goto out`。`gl != 0` だけでは止まらない（L613 の注記通り、`idp` のみがゲートする） |
| Data マウント失敗（`mrc != 0`） | L660–664 | `Data mount failed`、`goto out` |
| Data マウントが 25 秒ハング | L624–637 | stackshot 2 回→5 分待機→`reboot(4)`（`RB_NOSYNC`）で return。ゲートにも migrator にも到達しない |
| User ボリュームが既に存在 | L696–700 | `have_user` ゲートで `goto out`（分割済みのため再実行しない） |

### ゲートをすり抜ける失敗モード（補足）

- §1 の通り、バックアップの書き込み失敗はカウントに反映されない。`bk_files > 0` でゲートを通っても、fakefs 上のバックアップ実体が壊れている可能性がある。ゲートは「バックアップの完全性」ではなく「列挙できたファイル数」を検査している。
- xART が 10 回試してもアンマウントできない場合（L689）はゲートではなく警告（`xART STILL BUSY`）だけで先に進み、migrator が `EBUSY` 等で失敗する可能性がある。ゲートはこれを止めない。

## 4. 未アクティベート端末（`activation_records` 不在）での扱い

### コード上の扱い

- `backup_activation()` は `activation_records` の有無を検査しない。存在すればコピーし、無ければその分が 0 件寄与するだけである（L362–375：`opendir` 失敗で `continue`）。
- `activation_records` はカウント対象の 8 系統（固定 6 経路＋`activation_records`＋`internal`）のうち 1 系統に過ぎない。残りの 7 系統（固定 6 経路：Lockdown、wireless Prefs、FairPlay、keybags、mobile Prefs、root Prefs、＋`Library/internal`）はアクティベーションの有無と独立に存在しうる。
- したがって **`activation_records` 不在だけでは `bk_files` は 0 にならない**。adaptation.md §3 の「`mobile/Library/Preferences` 等も数えるため 0 件にならない可能性はある」は正しく、さらに言えば `activation_records` は寄与のごく一部である。

### 分割して問題ないか

- 分割そのもの（`apfs_migrator` による Data→Data＋User）はアクティベーションレコードを消費しない。バックアップは安全のためのコピーであり、分割の前提条件ではない。コード上、未アクティベートであることを理由に分割を拒む処理は無い。
- 未アクティベート機で分割が「問題ない」かは、2 段階に分けて考える必要がある：
  1. **分割の実行**：`bk_files > 0` であればゲートは通る。`activation_records` 不在は分割の障害にならない見込み。
  2. **分割後の利用**：分割に成功しても、18 初回起動時の Setup Assistant がアクティベーションを要求し、Activation Lock がある N112 は前所有者の Apple ID なしではホーム画面に到達しない（adaptation.md §3 の結論通り）。分割の成功は実用化を意味しない。

### 既知の挙動・実績

- リポジトリ内の実績は run 20 の 1 回のみで、アクティベート済み iPhone 7 での分割である（`run.tool` L2072）。**未アクティベート機での RD17 実行例は無い。**
- N112 の Data ボリュームの実内容（6 経路＋containers 下に読取可能な通常ファイルが何件あるか）は未確認のため、`bk_files > 0` は推論であり保証ではない。

### 事前検証の方法（実機前・VM 外の確認）

ドライランビルドでは `backup_activation()` の呼び出しがコンパイルされないため（関数定義自体が `#ifdef REAL_SPLIT` 内かは未確認）、ドライランで `bk_files` を測ることはできない。代わりに、実分割の前に次のいずれかで Data の内容を確認する：

1. **既存の脱獄環境（iOS 15）から Data の対象経路を数える。** `/mnt2/` 相当の Data 直下で、6 経路と `containers/Data/System/*/Library/{activation_records, internal}` 内の読取可能な通常ファイル数を数える。これが `bk_files` の予測値になる。ただし ramdisk マウント時と通常起動時ではデータ保護クラスの読取可否が異なる可能性があるため、通常起動時の件数は上限値として扱う。N112 のパスコード状態は未確認（adaptation.md §3 付記）のため、データ保護クラスによる読取可否の差は断定できない。
2. **RD17 実実行時の画面・ログで確認する。** `backup: N files, M dirs, K unreadable` の行と、ゲート停止時の `no backup: migrator NOT run` を見る。ゲート停止は no-op のため、確認後に原因を潰して再試行できる。

### 回避の方法（`bk_files == 0` だった場合）

- まず原因を切り分けること。fakefs マウント失敗（§3(a)）なら fakefs 側の問題であり、ゲートを外すのは誤り。Data が本当に空（§3(b)）なら、Data 自体の状態を確認する。
- ゲートは安全装置であり、`apfs_migrator` 自体は `bk_files` を要求しない。したがって、Data が健全で `activation_records` 以外の経路にもファイルが無いことが確認できた場合に限り、ゲートを外す（または `bk_files` の判定を変える）再ビルドは技術的には可能である。ただしそれは「未アクティベート機には保存すべきアクティベーション状態が無い」ことを根拠にする明示的な判断であり、安易なバイパスはしないこと。現時点では N112 で `bk_files == 0` になる証拠は無く、回避策の実装は不要と判断する。
- 代替の安全策として、実分割の前に上記の事前カウントを行い、`bk_files` が 0 になる見込みが高い場合にだけ対処を検討する、という順序を推奨する。

## 5. N112（Activation Lock 状態の未アクティベート端末）への影響

| 観点 | 影響 |
|---|---|
| RD17 ゲート | `activation_records` 不在だけでは通る見込み。`mobile/Library/Preferences` 等が残っていれば `bk_files > 0`。未確認のため事前カウントを推奨 |
| ゲート停止時の被害 | 無し。分割せず 30 秒後に再起動するだけ。Data は read-only マウントのみで変更されない |
| 分割成功後のブート | 第1段の目標（ブート実証・アクティベーション画面表示または SSH 到達）には進める見込み。ただし Setup Assistant のアクティベーション要求は残り、ホーム画面には到達しない |
| fakefs マウント失敗 | N112 固有ではないが、発生すればゲートで分割が止まる。fakefs の検出は `/portdiag` の有無に依存するため、インストール時に fakefs が正しく作られていることが前提 |
| パスコード | 対象端末のパスコード状態は未確認（adaptation.md §3 付記）。パスコード有りでデータ保護クラスが読めないファイルが多いと `bk_fail` が増え、最悪 `bk_files` が 0 に近づく。実機前ゲートでの確認事項 |

## 6. adaptation.md §3 への訂正・補足

1. **ゲートは REAL_SPLIT ビルド限定である。** §3 の「`if (!bk_files) { goto out; }` により、バックアップが 0 件だと分割自体が実行されず中断する」は、実使用バイナリ（REAL SPLIT v21）では正しいが、ソースを無条件でコンパイルしたドライランにはゲート自体が存在しない。ビルド条件の注記が必要。
2. **「`backup_activation()` は `mobile/Library/Preferences` 等も数える」は正しいが、対象はそれだけではない。** 固定 6 経路＋UUID ごとの `activation_records`／`internal` の合計である。`activation_records` は寄与の一部に過ぎない。
3. **「fakefs マウント失敗時等で 0 件になると分割が走らない」は正しい。** 経路は L346 の早期 return（`sdir` 空）である。加えて、Data マウント失敗・gigalocker 失敗・Data 不在はゲート以前の `goto out` で止まる（ゲートとは別経路）。
4. **ゲート停止は NVRAM に残らない。** `mig=` の欠落だけでは migrator 失敗と区別できない。画面・ログでの確認が必要である旨を補う。
5. **ゲートはバックアップの完全性を検査しない。** 書き込み失敗でもカウントされるため、`bk_files > 0` がバックアップ成功を意味しない。

## 訂正履歴

- 2026-12-20：初版。`rd17payload.c` 精読に基づき作成。

## DeepSeek review (2026-12-29, direct OpenRouter, paid)

- Reviewer: `deepseek/deepseek-v4.1-flash-1214` via direct OpenRouter call
  (runner `~/workspace/run-openrouter-review.py`, max_tokens 16000, cost
  $0.00202). The model could NOT access the repo or files: it reviewed from
  the document text pasted into the prompt. Full text:
  `~/workspace/ipod18-review-deepseek-rd17.md`.
- Verdict: **NEEDS FIXES** (minor internal contradictions; the `bk_files`
  gate logic itself is described coherently).
- Verified findings (checked against the real doc by Muse after the review):
  1. "7 系統" is inconsistent (L8, L133): the count targets are 6 fixed
     paths + `activation_records` + `internal` = 8. L133 says "7 系統の
     うち 1 系統" and then lists 1 + 6 + `internal` = 8 items. Fix to
     "8 系統（固定 6 経路＋`activation_records`＋`internal`）" or state
     explicitly that `internal` is excluded from the "7 系統" count.
  2. Passcode state contradiction (L152 vs L169): "N112 はパスコード無し
     が前提" vs "対象端末のパスコード状態は未確認". If unknown, do not
     state "前提". Fix L152 to "パスコード状態は未確認であるため、データ
     保護クラスによる読取可否の差は断定できない".
  3. `gigalocker`/`idp` table label is misleading (L118, L78): the row
     says "gigalocker が上がらない（`idp != 0`）" while its own note says
     only `idp` gates (`gl != 0` alone does not stop). Rename to
     "`init_data_protection` 失敗（`idp != 0`）".
  4. `bk_files` gate description is coherent overall (REAL_SPLIT-only,
     DT_REG read-success counting, count ≠ write success, `activation_records`
     absence alone does not zero it, no NVRAM write of the result). No
     contradiction found; no fix needed.
  5. No verified conflict with well-known iPad 7 / iPod touch 7 facts in
     the pasted text.
- Unverified / clarification (separate):
  - The RD17/e-apfs combination claim is NOT in this document (it lives
    in `docs/dt-add-port.md` and the decision record), so it cannot be
    confirmed from this paste alone.
  - run 20 attribution (L93): "(stock iPad 7 sepOS 使用). アクティベート
    済み iPhone 7 での成功例" — clarify source sepOS vs target device
    explicitly (natural reading: target iPhone 7, source iPad 7 sepOS).
  - "ドライランビルドでは `backup_activation()` 自体がコンパイルされない"
    (L150) vs "呼び出しも…コンパイルされない" (L91): whether the function
    definition itself is inside `#ifdef REAL_SPLIT` is unverified.
  - Shipped binary being REAL SPLIT v21, N112 Data contents / `bk_files > 0`,
    `run.tool` line annotations, `gigalocker`/`gl` semantics: all unverified
    without local checking.
- Fixes to apply: items 1, 2, 3 above, plus the run-20 and
  `backup_activation()` clarifications.
