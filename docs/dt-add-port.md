# dt_add17 / dt_add18 の N112 移植記録

作成: 2026-12-20。対象: `refs/iphone-7-7p-ios-18/tools/dt_add17.py` /
`dt_add18.py` (iPhone 7 向け) を N112 (iPod touch 7) 向けに移植したもの。
元スクリプトは読み取りのみでロジックを理解し、実行・コピーはしていない。
実装は本プロジェクトのバイナリ DT 形式 (`scripts/dt_tool.py` の Node ツリー)
向けに一から書いた。

## 結論

- `scripts/dt_add17_n112.py` / `scripts/dt_add18_n112.py` を新規作成。
  N112 15.8.8 DT (コピー) に順に適用し、出力の全移植プロパティがドナーと
  バイト一致、phandle 重複 0 件、roundtrip バイト一致を確認した。
- 出力: `build/devicetree/dt_n112_add17.fdt` (135,280 bytes, 192 ノード)、
  `build/devicetree/dt_n112_add17_add18.fdt` (137,924 bytes, 204 ノード)。
  コミット済みの DeviceTree ドラフト (`build/devicetree/DeviceTree.n112-ios18-draft.bin`)
  は上書きしていない。
- N112 15.8.8 IPSW の全量ダウンロードを開始した (`ipsw/`、.gitignore 済み)。
  J171 17.7 DT は Range 取得で入手済み (`data/dt_j171_17.7.fdt`)。
- v2 ドラフトとの突き合わせで、v2 には ave reg の 5 本目が無いこと
  (4 本のまま) と、PROPS 類・serial-device・device-tree-tag が未移植なことを
  確認した。v2 ドラフトのコピーに本スクリプトを適用するマージ経路も
  /tmp で検証済み (207 ノード、amcc-ctrr-b/c/d を維持)。**マージは
  2026-12-28 に v3 として適用済み** (`build/devicetree/DeviceTree.n112-ios18-draft-v3.bin`、
  138,212 バイト、SHA-256 `bb8364fdc9da3b535a96588ecd2fe872e9025f0d6037909f0524eab4e8ad716b`、
  独立検証 33 PASS / 0 FAIL。詳細は `docs/devicetree-report.md` の v3 節と
  `logs/dt_draft_verify_v3.log` を参照)。

## 1. IPSW の取得

### N112 iOS 15.8.8 (19H422)

- URL (api.ipsw.me で確認、2026-12-20 時点で signed=True):
  `https://updates.cdn-apple.com/2025FallFCS/fullrestores/122-76865/68174A8B-44B2-4689-B8D4-C8F42F4FFBEE/iPodtouch_7_15.8.8_19H422_Restore.ipsw`
  (`scripts/extract_llb.py` の URL と同一)
- サイズ 5,013,514,038 bytes (5.01 GB)。SHA-256 (ipsw.me 公表値):
  `922336ecf7a00f3f650694fcb40105932c51e6dab8f2a7720b62b3a5c1d12cc9`
- 取得方法: `scripts/ipsw_partial.py` で Central Directory を確認
  (40 エントリ、`Firmware/all_flash/DeviceTree.n112ap.im4p` あり) した上で、
  全量ダウンロードを `curl -C -` (レジューム可) で `ipsw/` に開始し、
  2026-12-20 08:40 JST に完了。サイズ 5,013,514,038 bytes、SHA-256 は
  ipsw.me 公表値 `922336ec...12cc9` と一致 (照合済み)。
  進捗ログ: `logs/n112_ipsw_download.log`、完了ログ:
  `logs/n112_ipsw_download_done.log`。
- Range 検証: `DeviceTree.n112ap.im4p` を Range 取得 → DER ペイロード
  (bvx2 = LZFSE) を抽出 → 復号した結果、既存の `data/dt_n112.fdt`
  (134,328 bytes) と**バイト一致**。既存 DT が live IPSW と同一であることを
  確認した。
- LZFSE 復号の注意: `tools/lzfse` は `liblzfse.so` が無く実行できない
  (VM 入れ替えで失われたとみられる)。今回は /tmp に lzfse/lzfse を
  ビルドして復号した (`/tmp/lzfse-build/build/bin/lzfse`、ephemeral)。
  今後の DT 抽出でも復号手段の確保が必要。

### J171 iPadOS 17.7 (21H16、dt_add17 のドナー)

- URL (api.ipsw.me、signed=False):
  `https://updates.cdn-apple.com/2024FallFCS/fullrestores/062-78914/A081E8C4-D00A-4FC5-A650-A42EA1726236/iPad_10.2_17.7_21H16_Restore.ipsw`
  (6.86 GB。全量は取得していない)
- `DeviceTree.j171ap.im4p` のみ Range 取得 → LZFSE 復号 →
  `data/dt_j171_17.7.fdt` (157,904 bytes) として保存。
  `ipsw dtree --summary` で iPad7,11 / J171AP を確認した。
- J171 18.7.12 DT (`data/dt_j171.fdt`、160,616 bytes) は既存のものを使用。

## 2. 移植スクリプト

### 設計

- 入力はバイナリ FDT のまま。`scripts/dt_tool.py` の `parse` /
  `serialize` を使い、プロパティ値は (名前, flags, 生バイト) のまま
  コピーする。JSON 経由にしないため、数値プロパティの解釈違いが無い。
- 両スクリプトとも自己検証付き: 出力を読み直し、コピーした全プロパティが
  ドナーとバイト一致すること、移植ノードの存在、phandle の一意性、
  model `iPod9,1` / compatible `N112AP` の不変を確認し、失敗時は exit 1。
- 安全装置: ベースが N112 / ドナーが J171 でなければ中断。
  出力先が入力ファイルと同じパスなら中断 (元 DT の上書き防止)。
- 元スクリプトとの実装差分: 移植ノードに子ノードがあっても
  再帰的に phandle を振り直して移植する (元スクリプトは子ありで中断。
  dt_add18 の osenvironments 子は set-* 子を持つため再帰が必須)。

### dt_add17_n112.py — `scripts/dt_add17_n112.py`

使い方: `dt_add17_n112.py <base.fdt> <donor17.fdt> <out.fdt> [--eapfs]`

| 移植内容 | 結果 |
|---|---|
| `/device-tree` device-tree-tag (17 世代値) | added |
| `/device-tree/product` app-macho-architecture (`arm64`) | added |
| `/device-tree/product` partition-style (`iOS`) | added |
| `/device-tree/defaults` trm-enabled (`1`) / trm-profile (`3`) | added |
| `/device-tree/chosen` cl4-entropy / host-os-information | added |
| `/device-tree/arm-io/ave` reg (5 本目を追加) | replaced |
| `/device-tree/filesystems` e-apfs | 2026-12-28 に RD17 分割＋e-apfs ON で決定。v4 で適用済み (値 `1`、ドナーとバイト一致)。v3 は未分割テスト用に残す |
| `/device-tree/chosen/dynamic-object-map` | added (phandle 191) |
| `/device-tree/machine-timeouts` | added (phandle 192) |
| 改名 watch-companion / gps-capable / uart2/gps compatible・device_type | **対象が N112 に存在しないため全て skip** (ログに記録)。N112 には `/product` の watch-companion / gps-capable も `/arm-io/uart2` 自体も無い (実測) |
| chrome-identifier / framebuffer-identifier | 入れない (元スクリプトと同じ) |

- ave reg: N112 の 4 本目までと J171 17.7 の 4 本目はバイト一致。
  追加される 5 本目は `0x07c00000/0xc000` (元スクリプトの注記の通り)。
- 実行ログ: `logs/dt_add17_n112.log`。出力 135,280 bytes、192 ノード、VERIFY OK。

### dt_add18_n112.py — `scripts/dt_add18_n112.py`

使い方: `dt_add18_n112.py <base.fdt> <donor18.fdt> <out.fdt>`

| 移植内容 | 結果 |
|---|---|
| `/device-tree` device-tree-tag (18 世代値 `EmbeddedDeviceTrees-9747.140.47.702.1` に置換) | replaced |
| `/device-tree/chosen` darwinos-security-environment / repair-environment / repair-history (`syscfg/RCHL`) / sidp-rom-manifest-hash / unrestricted-subsystem-root | added |
| `/device-tree/product` has-virtualization (`1`) / exclaves-enabled (`0`) / has-exclaves (`0`) | added |
| `/device-tree/product/audio` supports-auto-mic-mode | added |
| `/device-tree/defaults` serial-device | added = `0x37` (下記) |
| `/device-tree/osenvironments` embedded / macos / trusted-darwinos / repair-environment (set-* 子付き) | added (phandle 193–203) |
| `/device-tree/osenvironments/recovery-environment/image4-allow-magazine-updates` | added (phandle 204) |
| mobiledevice-min-ver / time-stamp | 入れない (元スクリプトと同じ) |

- **serial-device の向け直し**: ドナー値は `0x3c` でドナー側の
  `/arm-io/uart0` (phandle 60) を指す。ベース側の同じパス
  `/arm-io/uart0` の phandle は **55 (`0x37`)** なので、その値を書き込んだ。
  ドナーの値をそのまま使うと XNU がコンソール前に止まる (元スクリプトの注記)。
- 実行ログ: `logs/dt_add18_n112.log`。出力 137,924 bytes、204 ノード、VERIFY OK。

## 3. 出力の確認 (独立検証)

最終出力 `build/devicetree/dt_n112_add17_add18.fdt` について、
スクリプトの自己検証とは別に確認した結果:

- `dt_tool.py roundtrip`: バイト一致 (137,924 bytes)。
- 移植プロパティ 17 件のうち 16 件がドナーとバイト一致 (mismatch 0 件)。serial-device のみ自機 `/arm-io/uart0` の phandle (`0x37`) へ向け直したため、ドナー値 `0x3c` とは異なる。
- ave reg は 5 本 (`0x7d00000/0x300000`、`0x7c80000/0x80000`、
  `0x7cc0000/0x1000`、`0xe088000/0x4000`、`0x7c00000/0xc000`)。
- serial-device `0x37` = 自機 `/arm-io/uart0` の phandle。
- model `iPod9,1` / compatible `N112AP` は不変。
  e-apfs / chrome-identifier / framebuffer-identifier /
  watch-companion / gps-capable はいずれも無し。
- phandle は 204 件すべて一意、最大 204。新規 14 ノードは 191–204 を取得。
- 移植サブツリー内の残存ドナー phandle 参照: 0 件
  (4 バイト値が旧ドナー phandle と一致するものを全走査。
  set-* 子の `value` は 5 / 1 などの小さい enum 値で、phandle 参照ではない)。
- 冪等性: 両スクリプトとも再実行でバイト一致の同一出力を返す。
- 上書きガード: 出力先 = 入力パスで exit 2 を確認。
- **v2 ドラフトとの突き合わせ** (下記 §4)。

## 4. Stage B v2 ドラフトとの突き合わせ

`build/devicetree/DeviceTree.n112-ios18-draft.bin` (206 ノード) と
本出力 (204 ノード) の差分:

- v2 にあって本出力に無いもの: `/chosen/lock-regs/amcc/amcc-ctrr-b/c/d`
  (3 ノード。dt_tool transplant 由来で、dt_add17/18 の対象外)。
- 本出力にあって v2 に無いもの:
  `recovery-environment/image4-allow-magazine-updates` (1 ノード)。
- v2 が持たない PROPS 類: device-tree-tag、app-macho-architecture、
  trm-enabled、cl4-entropy、serial-device、has-virtualization など
  (本移植で追加したもの)。v2 が持つのは darwinos-security-environment と
  repair-environment のみで、値は本出力とバイト一致。
- **v2 の ave reg は 4 本のまま** (5 本目が無い)。v2 には AVE panic 回避の
  5 本目が未移植ということになる。
- マージ経路の検証: v2 ドラフトの**コピー** (/tmp) に dt_add17 →
  dt_add18 を適用すると 207 ノードになり、amcc-ctrr-b/c/d を維持したまま
  ave 5 本、serial-device `0x37`、18 世代タグ、image4 ノードが揃い、
  phandle 重複 0 件、roundtrip バイト一致を確認した。
  **マージは 2026-12-28 に v3 として適用済み** (上記参照)。

## 5. 副次的な発見: dt_parse.py の JSON は phandle を壊す

`data/dt_n112.json` とバイナリを突き合わせたところ、**95 ノードで
AAPL,phandle の値が不一致**だった。原因は `scripts/dt_parse.py` の
`decode_value`: 4 バイト値は整数として読む前に「印字可能 ASCII または
NUL の並びなら文字列」とする分岐があり、phandle の低位バイトが印字可能
文字 (例: `0x37` = `'7'`) だと `"7"` のような文字列になってしまう。
例: `/arm-io/uart0` の phandle は JSON では `7`、バイナリでは `55`
(`0x37`)。プロパティ名の集合は一致しており、phandle 以外の値は
JSON でも概ね読めるが、**phandle 値は JSON を見てはいけない**。
本移植がバイナリ経由である理由の一つ。`dt_n112.json` /
`dt_j171.json` の phandle 欄は今後も信用しないこと。

## 6. 未解決点

- **e-apfs / RD17 分割の判断**: 2026-12-28 に **RD17 分割＋e-apfs ON** で決定
  （iPhone 7 前例と同じ組み合わせ）。v4 として適用済み
  (`build/devicetree/DeviceTree.n112-ios18-draft-v4.bin`、138,252 バイト、
  SHA-256 `76359708b9bee75807acd6a18895d32816d4e6727b8f8dbdbb66810334e764df`、
  独立検証 11 PASS / 0 FAIL)。v3 は未分割 Data でのテスト起動用に残してある。
  v4 を未分割の Data で起動してはならない（keybagd が再起動する）。
  RD17 分割の実行自体は実機工程で未実施（実行前に `bk_files` の事前カウントを行うこと）。
- **v2 ドラフトへのマージ**: 2026-12-28 に v3 として適用済み
  (`build/devicetree/DeviceTree.n112-ios18-draft-v3.bin`)。
  v2 ファイル自体は無変更で残してある。
- **N112 IPSW の全量ダウンロード**: 完了済み (SHA-256 照合済み、§1 参照)。
  15-files 抽出に進める状態。
- **実機未検証**: 出力 DT は VM 内での静的検証のみ。ブート可否は
  実機ゲート (sep_racer、KPF、kernelcache など) と合わせて確認すること。
- **serial-device の実機確認**: 値は自機 uart0 の phandle (`0x37`) に
  向け直したが、N112 の uart0 が実際にコンソールとして使えるかは
  実機での確認事項。
- **対象外**: thermalmonitord の N112AP パッチ、kernelcache 構築、
  15-files 抽出は本タスクの範囲外。IPSW 全量が揃えば 15-files 抽出に
  進める。

## 訂正履歴

- 2026-12-20: Antigravity レビューは未実施。`agy --dangerously-skip-permissions
  --mode plan` の実行時に `RESOURCE_EXHAUSTED (429): Individual quota reached`
  が返り、レビューが走らなかった (reset まで 167h5m43s と表示)。
  429 は hard stop のため再試行していない。クォータ回復後または別アカウントで
  レビューを行い、指摘があればここに追記すること。
  なお本記録の検証 (§3) はスクリプトの自己検証とは別の独立した確認である。

## DeepSeek review (2026-12-29, direct OpenRouter, paid)

- Reviewer: `deepseek/deepseek-v4.1-flash-1214` via direct OpenRouter call
  (runner `~/workspace/run-openrouter-review.py`, max_tokens 16000, cost
  $0.00268). The model could NOT access the repo or files: it reviewed from
  the document text pasted into the prompt. Full text:
  `~/workspace/ipod18-review-deepseek-dtadd.md` (truncated mid-§3: the model
  spent 13,548 of 16,000 tokens on reasoning, leaving ~2,500 text tokens).
- Verdict: **NEEDS FIXES**.
- Verified findings (checked against the real files by Muse after the review):
  1. `serial-device` contradiction — REAL doc error. The doc claims
     "移植プロパティ 17 件すべてドナーとバイト一致 (mismatch 0 件)"
     (L129), but in the same section it documents `serial-device` as
     retargeted: donor `0x3c` → N112 output `0x37` (L112, L117-119),
     because the N112 `/arm-io/uart0` phandle is 55 (`0x37`). A retargeted
     value cannot be "ドナーとバイト一致". Fix: say 16 properties
     byte-match and `serial-device` alone is retargeted, or exclude
     `serial-device` from the 17-count. The review also notes the "17 件"
     count is only coherent if `ave reg` and `e-apfs` are silently
     excluded; the doc does not state these exclusions.
  2. v3→v4 +40-byte delta — REVIEW CLAIM REFUTED. The review argued one
     4-byte `e-apfs` property should add only ~23-24 bytes under standard
     FDT layout. Muse diffed the actual v3/v4 JSON copies
     (`data/DeviceTree.n112-ios18-draft-v3.json` vs `-v4.json`): exactly
     ONE difference exists, `/children[15]/properties/e-apfs` = 1, only
     in v4. Sizes (138,212 → 138,252 B) and hashes
     (`bb8364fd…`, `76359708…`) match the doc. So the doc's "diff is the
     e-apfs addition only" is true at the semantic level; the 40-byte file
     delta is dt_tool/Apple-DT serialization overhead for that one
     property, not an extra change. The review's FDT-layout assumption
     does not apply to this format.
  3. Node-count arithmetic — review states it is internally consistent
     (v2 206 nodes vs final 204, explained by the amcc-ctrr and
     image4-allow-magazine-updates differences); the review text was cut
     off mid-§3, so this is recorded as verified-from-text only.
- Unverified (separate): everything needing the real binaries beyond the
  JSON diff above; the review's later sections were truncated.
- Fixes to apply: correct the "17 件すべてドナーとバイト一致" wording
  (finding 1). No change needed for the +40-byte delta (finding 2 refuted).
