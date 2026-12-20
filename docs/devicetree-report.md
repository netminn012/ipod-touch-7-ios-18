# DeviceTree 作業報告 (分野3)

実施日: 2026-11-30。状態サマリ: **実装済み・静的検証済み (ドラフト v1)**。実機検証は未実施 (当然、起動可否は実機でしか分からない)。

## 成果物
- `scripts/dt_tool.py` — 無損失 DT パーサ/シリアライザ (parse / serialize / transplant)。
- `build/devicetree/DeviceTree.n112-ios18-draft.bin` — N112 用 iOS 18 向け DT ドラフト (137,032 バイト)。
- 検証ログ: `logs/dt_transplant.log`、`logs/dt_draft_verify.log`、`logs/dt_parse.log`。

## 検証結果
1. **往復変換**: N112 / J171 両 DT とも parse→serialize で**バイト完全一致** (134,328 / 160,616 バイト)。repack 実装の正しさはこの範囲で実証済み。
2. **ドラフトの健全性**: 元の N112 の全190ノードが保持され、意図した chosen への追加を除き**全ノードのプロパティが無変更** (検証スクリプトで全数確認、diff 0件)。

## ドラフトの変更内容 (全て J171 DT からの移植 + iPad 6 diff のカテゴリ適用)
- `/osenvironments` へ darwinos 環境ノード4種を追加 (macos / embedded / trusted / repair)。N112 側にも osenvironments 自体は存在したが、18 世代の子ノードが欠けていた (当初「丸ごと無い」と見ていたのは誤りで、本作業で訂正)。
- `/machine-timeouts` を追加。
- `/chosen/dynamic-object-map` を追加。
- `/chosen/lock-regs/amcc` へ amcc-ctrr-b/c/d を追加。
- `chosen` へ `repair-environment=0`、`darwinos-security-environment=0` を追加 (iPad 6 の dt diff と同種)。
- 移植ノードの AAPL,phandle は N112 側の最大値以降に振り直し、移植サブツリー内の phandle 参照も追随させた。

## ドラフト v2 (2026-12-20) — phandle 衝突の修正

Antigravity (Gemini) レビュー指摘の取り込み。詳細は `docs/display-investigation.md`
（表示調査）および `logs/dt_transplant_v2.log` を参照。

### 修正内容
- **AAPL,phandle 衝突 4 件を修正**（実測で確認済み）。
  `dynamic-object-map` 7→203、`amcc-ctrr-b` 13→204、`amcc-ctrr-c` 14→205、
  `amcc-ctrr-d` 15→206。原因は `dt_tool.py` の `cmd_transplant` が
  `/osenvironments`・`/machine-timeouts` にだけ振り直しを適用し、
  `dynamic-object-map` と `amcc-ctrr-b/c/d` を `deepcopy` のまま追加していたため。
- **`dt_tool.py` の修正**（`scripts/dt_tool.py`）:
  - `dynamic-object-map` / `amcc-ctrr-b/c/d` の移植時にも `renumber_phandles` +
    `fix_phandle_refs` を適用（共有の `next_ph` カウンタを使用）。
  - `fix_phandle_refs` を `PHANDLE_REF_PROPS={"interrupt-parent"}` の allowlist
    制限に変更。旧実装は 4 バイト値の偶然一致で無関係なスカラーまで書き換える
    危険があった。実測：donor の移植対象サブツリー内に真の phandle 参照は 0 件で、
    候補は全てスカラーだった（`value=1/4/5/6`、`interrupt-masked-debug-mode=2`）。
    v1 では mapping のキーが 191/215–225 と大きく偶然一致しなかったため
    誤変換は 0 件だった（donor 値 vs draft 値の全数比較で確認）。
    なお `interrupt-parent` が真の phandle 参照であることは iPad 6 diff の
    jpeg1（`interrupt-parent=28`→AIC）が裏付ける。
    また N112 の AIC=24、J171 の AIC=28 と基板で違い、N112 の 28 は
    `pmgr/clpc` であるため、J171 由来ノードの `interrupt-parent` を
    そのまま移植すると誤ったノードを指す（移植時の注意点）。
- **成果物**：`build/devicetree/DeviceTree.n112-ios18-draft.bin`（v2、137,032 バイト、
  SHA-256 `5cdc9d6c0e79da92823de47b9f1bbc4d2fa2c12e43e5c2acab912400f9aeef7a`）。
  v1 は `DeviceTree.n112-ios18-draft-v1.bin` として保存（SHA-256
  `4ad4fe8049ac1d2b71d2108eb4e64a5b61c21a9018a9c985e03554123a19ce62`）。
  `data/DeviceTree.n112-ios18-draft.json` と
  `build/staging/xystem/rootfs/DeviceTree.n112-ios18-draft.bin` も v2 に更新済み。

### 検証結果（v2）
- 自作パーサ/シリアライザの往復：base / donor / v1 ともバイト完全一致。
- v2 の phandle 重複 **0 件**（206 ノード、最大 206）。
- 元の 190 ノード無変更（chosen への 2 プロパティ追加のみ）。
- v1→v2 のバイト差分は **4 バイトのみ**（各 phandle ワードの先頭 1 バイト）。
- 移植 16 ノードの phandle 以外のプロパティは donor と一致。
- 検証ログ：`logs/dt_draft_verify_v2.log`（221 PASS / 0 FAIL）、
  `logs/dt_transplant_v2.log`。

### 実行上の注意（重要）
- **`dt_tool.py` の再現確認は 2026-12-20 に実施済み。**
  再現コマンド
  `python3 scripts/dt_tool.py transplant data/dt_n112.fdt data/dt_j171.fdt build/devicetree/DeviceTree.n112-ios18-draft.bin`
  を実行し、出力が v2 と**バイト完全一致**（SHA-256
  `5cdc9d6c0e79da92823de47b9f1bbc4d2fa2c12e43e5c2acab912400f9aeef7a`、
  137,032 バイト）であることを確認した。実行前に `/tmp/dt-repro.bin` への
  出力で一致を事前検証してから、指定コマンドで正式ファイルへ再実行した。
  ログ: `logs/dt_transplant_repro.log`（/tmp 出力分）、
  `logs/dt_transplant_repro2.log`（正式ファイル分）。
  これにより「修正版ツールが v2 を再現する」ことは実証済みとなり、
  本節の旧記載「再現確認は未実施」は解消した。
  （旧記載：本セッション冒頭のディレクトリ列挙が実行リスク検査に引っかかった
  ため、修正版ツールの実行は見送り、v2 バイナリは独立実装の再生成・検証
  スクリプトで生成した、という経緯は事実として残す。）
- **repack 経路の決定**：自作パーサ（`dt_tool.py`）を repack 経路とする。
  parse→serialize の往復バイト完全一致を base / donor / v1 / v2 で実測済み。
  `devicetree-repack`（Objective-C）の Linux ビルドは未試行（実行リスク検査の
  ため見送り。かつ自作シリアライザで既に同等以上の検証が取れているため不要と判断）。

## まだやっていないこと (ドラフト v2 の限界)
- iPad 6 の diff にあった細目 (jpeg1/dart-jpeg1 の要否、WLAN module-instance の呼称、audio の supports-* フラグ群、product ノードの has-virtualization / exclaves 系) は未適用。J171 側ノードとの対応付けを個別に行う v2 作業が必要。
- phandle 参照の修正は「移植サブツリー内の4バイト値が旧 phandle と一致したら差し替える」ヒューリスティクス。偶然の一致による誤変換の可能性を v2 で精査する。
- DT を IM4P に包む工程 (devicetred.img4 化) は IM4M が必要なため実機工程とセット。バイナリ単体の検証までが VM 内の範囲。

### v2 での追加判明事項（2026-12-20 実測）
- **jpeg1 / dart-jpeg1 は N112 に既に存在する**。iPad 6 の jpeg 問題は N112 には
  当てはまらない。J171 にあって N112 に無い dart は `dart-apcie2` のみ
  （該当 PCIe ポートが無いための欠落とみられるが未確認）。
- **WLAN**：N112 は `baccus-2`（BCM4345）、J171 は `ruddera`（BCM4355）。
  iPad 6 diff は `figaro`→`rudder` に変更。N112 の呼称が 18 カーネルに認識されるか未確認。
- **audio**：J171 の `/product/audio` に `supports-spatial-facetime` /
  `supports-auto-mic-mode` / `supports-always-listening` /
  `supports-advanced-vp-chatflavor` があるが N112 には無い（iPad 6 diff は前 3 者を追加）。
- **product**：J171 にあって N112 に無い `has-virtualization=1`、`has-exclaves`、
  `exclaves-enabled`、`framebuffer-identifier=0`、`chrome-identifier` 等。
  iPad 6 diff は `has-virtualization=1`・`exclaves-enabled=0`・`has-exclaves=0` を追加。
  N112-18 DT への追加要否は残課題。
- **ディスプレイ調査**：`docs/display-investigation.md` を参照。
  N112 の表示ノード（mipi-dsim/lcd,pinot、display-pmu,chestnut、lm3534）は
  そのまま残す方針。DT にタイミングは無く、表示の生死は ipad7c カーネルキャッシュの
  ドライバ有無（MIPI DSI・pinot・chestnut・lm3534）にかかるが、kernelcache が
  プロジェクト内に無いため未確認。1136×640 の UI 影響も同書に記載。
