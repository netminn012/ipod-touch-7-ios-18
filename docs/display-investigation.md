# ディスプレイ調査報告 — N112 パネル (1136×640) の iPadOS 18 表示スタック可否

調査日: 2026-12-20。範囲: VM 内の静的解析のみ。実機検証なし。
結論の要約: **DT 側に表示の障害はない（N112 の表示ノードはそのまま残せる）が、
ipad7c カーネルキャッシュの確認が 2026-12-20 に完了し、4 ドライバ中 2 件が
欠落している。MIPI DSI ホストと lm3534 バックライトは有るが、pinot パネルと
chestnut 表示 PMU は無い。したがって N112 パネルが映る見込みは低い。
ヘッドレス起動（SSH）は別経路のため影響を受けない見込み。**（§4 参照）

## 1. N112 (iOS 15) のディスプレイ関連ノード一覧と 18 DT への移植可否

根拠: `data/dt_n112.json` / `data/dt_j171.json`（全プロパティ実測）。

| ノード | N112 (15) | J171 (18) | 18 DT での扱い |
|---|---|---|---|
| `/arm-io/mipi-dsim` | 有。`mipi-dsim-1,synopsys`、`#lanes=2`、`mipi-version=2`、`sac-version=3`、`interrupt-parent=24` (AIC)、`interrupts=163`、`function-device_reset` | 無 | **そのまま残す**（J171 側の物と交換しない） |
| `/arm-io/mipi-dsim/lcd` | 有。`compatible=lcd,pinot`、`function-lcd_ldo`、`function-reset`。`raw-panel-id` / `lcd-panel-id` は空（実行時充填）。**タイミング用プロパティ（width/height/pixel-clock 等）は無い** | 無（代わりに displayport/lcd） | **そのまま残す** |
| `/arm-io/displayport` | 無 | 有。`displayport,t8010`、`embedded=1`、`min_lane_count=4`、`phy`、`interrupt-parent=28` (AIC)、`interrupts=162` | **移植しない**（N112 は eDP ではない） |
| `/arm-io/displayport/lcd` | 無 | 有。`compatible=lcd,edp` | **移植しない** |
| `/arm-io/lpdp-phy0` | 無 | 有。`lpdp-phy,t8010`（DP 用 PHY） | 移植しない |
| `/arm-io/i2c0/display-pmu` | 有。`display-pmu,chestnut` | 無 | **そのまま残す**（N112 専用部品） |
| `/arm-io/i2c0/lm3534` | 有。`backlight,lm3534` | 無（代わりに `lp8559`） | **そのまま残す** |
| `/backlight` | 有。補正テーブル類、`backlight-calibration=syscfg/BLCl/0x10`、`use-AAB-architecture=1`、`use-AAP=1` | 有（同じ構造、補正値は別） | **そのまま残す**（N112 の補正値） |
| `/arm-io/pwm` | 有。`pwm,t8010`、reg は両 DT で同一 | 有（同一） | 共通、変更なし |
| `/arm-io/disp0` + `/arm-io/dart-disp0` + `/arm-io/scaler0` | 有。`disp0,t8010` / `dart,t8010` / `scaler,t8010` | 有（同一 compatible） | 共通。表示 DMA 経路は両機で同じ |
| `/chosen` の `display-rotation` / `display-corner-radius` / `display-boot-rotation` / `display-scale` | 全て空（0 バイト） | 全て空 | 実行時充填のため DT では何もしない |
| `dcp` を含むノード | **両 DT とも無し**（"dcp" 文字列は DT 全体で 0 件） | 同左 | **T8010 に独立した DCP は存在しない**ため DT にも現れない（§2 参照）。表示制御は AP 側ドライバ群 |

### 移植可否の判定
- **表示ノードの移植は不要。N112 側を丸ごと残すのが正解**（BLOCKERS §4 の方針通り）。
  iPad 6 の dt diff（`tools/ipad6-ipados18/dt-j71bap.diff`、全 171 行）も表示ノードを
  **1 行も触っていない**。表示まわりで DT 側にやることは無い。
- 重要な構造的事実：**lcd ノードにパネルタイミングが存在しない**。
  パネル識別は `compatible`（`lcd,pinot` / `lcd,edp`）のみで、解像度・タイミングは
  DT に書かれていない。つまりタイミングはカーネルのパネルドライバ（compatible で
  マッチ）が持つ。DT をいじって解像度を変える余地は無いし、逆に言えば
  **DT が解像度を理由に表示を拒む経路も無い**。
- 電源シーケンス（`function-lcd_ldo`、`function-reset`、`function-device_reset`）は
  DT 内の function プロパティとして残るため、シーケンス情報は N112 DT に保持される。

## 2. DCP について — 訂正（2026-12-20）

**T8010（A10）世代に独立した DCP（Display Co-Processor）は存在しない。** 表示制御は AP 側の `disp0,t8010` 等のドライバ群が行う。旧版の本節にあった「DCP ファームウェアは SoC 単位（T8010）の blob で、基板・パネル単位ではない」という推論と、「DCP ファームウェア blob の内部にパネル別テーブルがあって pinot を拒む可能性」という未知数は、**DCP 自体が存在しないため撤回する**。DCP ファームウェアを IPSW から展開して調べるという確認項目も不要。

したがって表示の可否は、§1 の結論通り、カーネルドライバの有無だけにかかる。DT に `dcp` を含むノードが両 DT とも無いのは、DT で記述されないからではなく、T8010 に DCP が存在しないためである。

### カーネルドライバの有無が本当の関門
表示が映るかは、実質次の 4 ドライバが `kernelcache.release.ipad7c` に含まれるかに帰着する。
**2026-12-20 に確認が完了した（§4）。結果は 2 件有り・2 件無し。**

| ドライバ（DT compatible） | 必要性 | 確認結果（2026-12-20） |
|---|---|---|
| MIPI DSI ホスト `mipi-dsim-1,synopsys` | 必須。無ければリンク自体が上がらない | **有り**。`AppleSynopsysMIPIDSI` kext、IONameMatch `mipi-dsim-1,synopsys`（§4） |
| パネル `lcd,pinot` | 必須。無ければタイミング・初期化シーケンスが出ない | **無し**。`pinot` は展開済み kernelcache 全 48MB 中 0 件（§4） |
| 表示 PMU `display-pmu,chestnut` | 必須の可能性大。無ければパネル電源レールが上がらない | **無し**。`chestnut` / `display-pmu` は全 48MB 中 0 件（§4） |
| バックライト `backlight,lm3534` | 必須（映っても真っ暗なら意味がない） | **有り**。`AppleLMBacklight` kext、IONameMatch 配列に `backlight,lm3534`（§4） |

- iPad 6 の前例はこの問いを解決しない。J71b の diff は表示を触っておらず、
  J71b の表示インタフェース（mipi-dsim か displayport か）は同リポジトリ内に
  記載が無い（README・diff 全文確認済み）。もし J71b が mipi-dsim なら
  「18 カーネルに MIPI DSI ドライバがある」ことの傍証になるが、現状は不明。
  確認方法：iPad 6 の iPadOS 17 IPSW から `DeviceTree.j71bap.im4p` を展開し、
  `mipi-dsim` / `displayport` の有無を見る。

## 3. 解像度 1136×640 が iPadOS 18 の想定外である場合の影響

### DT・フレームバッファ層
- DT に解像度は書かれていないため、**解像度を理由にブートが止まる経路は DT には無い**。
  フレームバッファのサイズは実行時にパネルドライバ（pinot のタイミング）から決まる。
- `chosen` の `display-scale` は両 DT とも空、`product` の `artwork-scale-factor=2` は
  両機で同一。解像度のホワイトリスト的な物は DT には見当たらない。

### UI 層（SpringBoard）
- 実測：18 の `SpringBoard.app/Info.plist` は `UIDeviceFamily=[1, 2]`（iPhone・iPad
  両対応のユニバーサルバイナリ）。`DefaultIconState.plist` と
  `DefaultIconState~ipad.plist` が両方バンドル内に存在する。
  → SpringBoard 自体は phone idiom でも動作する作りで、idiom が phone だから
  クラッシュする類の物ではない（弱い傍証）。
- N112 DT の `product` ノード：`artwork-device-idiom=phone`、
  `artwork-device-subtype=568`（4 インチ＝568pt 高）、`artwork-scale-factor=2`。
  J171 は `idiom=pad`、`subtype` は空。N112-18 DT がこのままなら、SpringBoard は
  568×320pt の phone レイアウトで描画する可能性が高い。
- J171 にあって N112 に無い UI 関連プロパティ：`chrome-identifier=
  com.apple.dt.devicekit.chrome.tablet`、`framebuffer-identifier=0`、
  `peek-ui-width=346`、`medusa-overlay-app-capability=1`、`multiuser-sessions`。
  N112 DT で SpringBoard の chrome 選択がどうなるかは静的には不明。

### 想定される 2 つの帰結
1. **表示パイプラインが上がらない場合（ドライバ欠落）→ 真っ黒。**
   パネル・PMU・バックライト・DSI のいずれかのドライバが ipad7c カーネルに無ければ
   表示は一切出ない。デバイス自体は起動しうる（palera1n 経由の SSH は別経路）ため、
   ヘッドレスでの確認・作業は可能。表示だけが死ぬパターン。
2. **パイプラインが上がる場合 → 映るが iPadOS の UI は崩れる。**
   568×320pt は iPadOS の想定する最小サイズ（768pt 幅〜）を大きく下回る。
   Dock・コントロールセンター・マルチタスク（Split View / Stage Manager）・
   多くのアプリの iPad レイアウトは 320pt 幅に収まらず、はみ出し・重なりが起きる。
   基本操作（ロック解除・アプリ起動・設定）はできる可能性があるが、実用性は低い。
   phone idiom で描画されれば iPhone 風レイアウトになるが、iPadOS のアプリ群は
   pad idiom 前提のため挙動は混在する。

### 決着をつける静的チェック（優先順位順）
1. **最優先：`kernelcache.release.ipad7c` の展開とドライバ確認。**
   **完了（2026-12-20、§4）。結果は 2 件有り・2 件無し。**
   pinot と chestnut の欠落により、表示が映る見込みは低いと判断する。
   残る作業はこの欠落への対処（15.8.8 からの流用可否など、§4 末尾参照）。
2. J71b DT の表示インタフェース確認（iPad 6 の 17 IPSW から DeviceTree 展開）。
   mipi-dsim なら MIPI DSI が 18 カーネルにある傍証になる。
3. ~~DCP ファームウェアのパネルテーブル確認（IPSW Firmware 展開）。~~
   **撤回（2026-12-20）：T8010 に独立した DCP は存在しないため不要。**

## 付記：表示以外で今回の実測で判明したこと
- **jpeg1 / dart-jpeg1 は N112 に既に存在する**（iPad 6 の jpeg 問題は N112 には
  当てはまらない）。J171 にあって N112 に無い dart は `dart-apcie2` のみ。
  N112 に該当 PCIe ポートが無いための欠落とみられるが未確認。移植の要否は
  18 カーネルの PCIe ドライバが dart-apcie2 を要求するかに依存する。
- **WLAN の module-instance 呼称**：N112 は `baccus-2`（BCM4345）、J171 は
  `ruddera`（BCM4355）。iPad 6 の diff は `figaro`→`rudder` に変更していた。
  N112 の `baccus-2` が 18 カーネルの WLAN ドライバに認識されるかは未確認
  （Wi-Fi が上がらないリスクとして別途記録）。
- **割り込みコントローラの phandle は基板で違う**：N112 の AIC=24、J171 の AIC=28。
  N112 の 28 は `pmgr/clpc`。J171 由来のノードをそのまま移植すると
  `interrupt-parent=28` が誤ったノードを指す。`fix_phandle_refs` の allowlist
  に `interrupt-parent` を入れた根拠の 1 つ（iPad 6 diff の jpeg1 も
  `interrupt-parent=28` を持つ実例）。
- **product ノードの 18 世代差分**（v2 未適用）：J171 にあって N112 に無い
  `has-virtualization=1`、`has-exclaves`、`exclaves-enabled`、
  `framebuffer-identifier=0`、`chrome-identifier` 等。
  iPad 6 の diff は `has-virtualization=1`・`exclaves-enabled=0`・
  `has-exclaves=0` を追加していた。N112-18 DT への追加要否は v2 残課題。

## 4. kernelcache 確認結果（2026-12-20、決着）

### 取得方法（IPSW 全量は落としていない）
- 対象: iPad 7 (iPad7,11 / J171AP) iPadOS 18.7.12 (22H390)。
  IPSW URL は `docs/stageA-rootfs-report.md` §2 と同一
  （`updates.cdn-apple.com`、全量 7,891,278,721 バイト）。
- `scripts/ipsw_partial.py` の HTTP Range 部分取得で `kernelcache.release.ipad7c`
  のみ抜いた。Central Directory エントリ: method=8 (deflate)、
  csize=17,194,515、usize=17,218,386、lhofs=7874078781。
  転送量は末尾 1MB（EOCD/CD 検索用）＋ kernelcache 約 17MB のみ。
  ログ: `logs/kernelcache_fetch.log`。
- 展開先は `build/kernelcache/`。`.gitignore` の `build/*` により除外済みで
  あることを `git check-ignore` で確認した。Apple ファームウェアのため
  リポジトリにはコミットしない。`logs/*` により確認用ログも除外対象。
- 鍵・ECID・認証情報は使っていないし保存もしていない。
  IM4P に KBAG は無く、暗号化されていない（下記）。

### 展開結果
- IM4P、type `krnl`、version `KernelCacheBuilder_release-2931.140.3`、
  圧縮 LZFSE、非暗号化（KBAG 無し）。`ipsw img4 im4p extract` で展開。
- 展開後 48,562,204 バイト、Mach-O arm64（単一アーキテクチャ）。
  ログ: `logs/kernelcache_extract.log`。
- SHA-256: IM4P
  `1cb8e42594018d6e1af3e228506890c0973b9013e6266129f46d1d98bb2de22f`、
  展開後
  `d55b653df0cea1858e565abef805174f77a0b44010b14d874fc853335cb5bf3e`。
- kext 数 228（`ipsw kernel kexts`）。一覧: `logs/kernelcache_kexts.log`。

### ドライバ 4 件の有無（1 件ずつ）
判定は prelink Info.plist の `IONameMatch`（カーネル自身のマッチング表）と
展開済み kernelcache 全体の文字列検索の両方で行った。
根拠の抜粋: `logs/kernelcache_display_evidence.txt`。

1. **MIPI DSI ホスト `mipi-dsim-1,synopsys` — 有り。**
   `com.apple.driver.AppleSynopsysMIPIDSI` kext が存在し、その
   `IONameMatch` は `mipi-dsim-1,synopsys`（N112 DT の compatible と完全一致）。
   ファイルオフセット 0x2b957ae。
2. **パネル `lcd,pinot` — 無し。**
   `pinot`（大文字小文字を問わず）は展開済み kernelcache 全 48MB 中 **0 件**。
   `ApplePinot` に類する kext は無い。`lcd,` を含む文字列は `lcd,edp` のみ
   （`AppleDPDisplay`、iPad 側 eDP パネル用）。
   `panel` 関連の文字列は汎用的なもののみ（`panel-gamma`、
   `raw-panel-serial-number`、`setup_panel_table`、`enableLinearToPanel` 等）で、
   pinot 専用のテーブル・ドライバは見当たらない。
3. **表示 PMU `display-pmu,chestnut` — 無し。**
   `chestnut` は全 48MB 中 **0 件**、`display-pmu` も **0 件**。
   `AppleChestnut` / `AppleDisplayPMU` に類する kext は無い。
   `AppleARMPMU` は存在するが主 PMU であり、display-pmu とは別物。
4. **バックライト `backlight,lm3534` — 有り。**
   `com.apple.driver.AppleLMBacklight` kext が存在し、その `IONameMatch` 配列は
   `backlight,lm3534` / `backlight,lm3539` / `backlight,lp8559` /
   `backlight,lm36923` を含む。

### 関連する有無（参考）
- `AppleMobileDispH9P`（`disp0,t8010` / `disp1,t8010` にマッチ）は有り。
  表示 DMA 経路のドライバ自体は揃っている。
- `IODisplayPortFamily` / `AppleDPDisplay`（iPad の eDP 用）も有り。
  N112 の MIPI 経路とは無関係。
- `AppleDCP` は 0 件で、T8010 に独立した DCP が無いこと（§2）と整合する。

### 結論と残る不確実性
- **表示は映らない見込みが高い。** MIPI ホストとバックライトは揃っているが、
  パネルの初期化・タイミングを出す pinot ドライバと、パネル電源レールを上げる
  chestnut ドライバが両方無い。「リンクも電源も無い」のではなく
  「ホストとバックライトはあるがパネルだけが駆動できない」状態。
- したがって §3 の帰結 1（真っ黒・ヘッドレスのみ）が現実的な見通しになる。
  デバイス自体の起動と SSH は表示ドライバに依存しない別経路のため、
  第1段の達成基準（アクティベーション画面表示または SSH 到達）のうち
  SSH 到達はこの欠落の影響を受けない見込み。
- 残る不確実性：文字列検索だけでは、数値パネル ID をキーにした pinot 用
  テーブルが `AppleMobileDispH9P` 内にバイナリで埋め込まれている可能性を
  完全には排除できない。ただし専用ドライバ（compatible 文字列を持つ kext）が
  存在しないことは確実で、タイミング・初期化シーケンスがどこから来るのかの
  説明がつかないため、見通しは変えない。
- 次の検討（未着手）：N112 の iOS 15.8.8 kernelcache から pinot / chestnut
  ドライバを 18.7.12 の kernelcache へ流用できるか。`kc_tool` の特定とセット
  で検討すること。15.8.8 IPSW の取得が先行条件（`docs/NEXT_STEPS.md` 参照）。
  代替案として、15 カーネル側の該当 kext を 18 に載せる案は Darwin 24 との
  互換性が未知数で危険とされている（同書）。

### 訂正履歴
- 2026-12-20: §2 の「プロジェクト内のファイルでは確認できない（kernelcache
  が無い）」は本節の確認により解消。§3 の「決着をつける静的チェック」項目 1
  は完了に更新。要約も「2 件有り・2 件無し」に更新。
- 2026-12-20（レビュー未実施の記録）: 本節および dt_tool 再現の Antigravity
  レビューを試みたが実施できていない。1 回目は実行中にランタイム再起動で
  中断し出力が残らず、2 回目は `agy` が quota 429（Individual quota reached、
  Resets in 167h8m32s）で拒否された。429 は再試行停止のため再実行していない。
  したがって §4 の結論は Antigravity 未レビューである。ログ:
  `logs/agy-review-kernelcache-dt.log`。
