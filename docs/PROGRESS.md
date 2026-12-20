# 進捗（2026-12-20 時点）

すべて Linux VM 内での作業。実機の書き込み・復元・ワイプはしていない。

## 完了したもの

### rootfs + Cryptex の復号・APFS 展開

iPad 7 18.7.12 の AEA 暗号化 `.dmg.aea` を復号し、APFS イメージを展開。
rootfs 384,466 パス、Cryptex 2,899 パス。詳細は
`docs/stageA-rootfs-report.md`。

### KPF の iPod9,1 対応ビルド

palera1n KPF に iPod9,1 対応パッチを当ててビルド。
`build/tools/kpf/checkra1n-kpf-pongo`。パッチは
`patches/kpf-ipod9_1.patch`、手順は `docs/kpf-patch-notes.md`。

### Pongo.bin + jbinit のビルド

Turdus の Pongo.bin と、jbinit の `ramdisk.dmg` / `binpack.dmg` を
自前ビルド。ハッシュは `logs/pongo-artifacts.sha256` と
`logs/jbinit-artifacts.sha256`。手順は `docs/pongo-evaluation-report.md`
と `docs/jbinit-build-report.md`。

### trustcache v2 フォーマットの解明

ヘッダー 24B、エントリ 24B。`cdhash` は SHA-256(CodeDirectory) の
先頭 20 バイト。119 エントリ全てを実バイナリと照合して確認済み。
`scripts/parse_trustcache.py`、`scripts/cdhash_check.py`。

### dyld / apticket の検証経路の解析

dyld は graft 前に apticket を検証しない。唯一の検証はカーネル側の
graft システムコール（549）。ただし dyld が apticket バッファを AMFI
にも渡すため、AMFI 側のマニフェスト検査は未確認。

### iBoot64Patcher の静的再現

復号済み LLB に対して sigcheck パターンと `find_check_bootmode` を
Python で再現。パッチャー自体のビルド・適用はまだ。
`scripts/iboot64_sigcheck_py.py`、`scripts/find_check_bootmode_py.py`、
`docs/ibootpatcher-static-repro.md`。

### DeviceTree ドラフト v2

N112（15.8.8）ベースに J171（18.7.12）のノードを移植。
phandle 衝突 5 件を修正し、221 項目チェック通過・0 失敗。
`build/devicetree/DeviceTree.n112-ios18-draft.bin`。
詳細は `docs/devicetree-report.md`。

### 表示まわりの調査

DT にパネルタイミングは無いため、解像度がブートを止めることはない。
表示の生死は iPad 7 18.7.12 カーネル内の 4 ドライバ
（`mipi-dsim-1`、`lcd,pinot`、`display-pmu,chestnut`、
`backlight,lm3534`）の有無にかかる。確認はまだ。
`docs/display-investigation.md`。

### F-1 解決

iOS 15 ベースは rootless のまま、`palera1n -fp` で iPadOS 18 の
fakefs を起動する。rootfull 化は不要で、ワイプも不要。
詳細は `docs/f1-resolution-report.md`。

### iPhone 7 iOS 18 手法の N112 適応計画（Stage G）

amy-and-nicole の iPhone 7 iOS 18 移植手法を N112 に当てはめた計画。
Antigravity による検証を受け、指摘 16 項目を反映済み（訂正履歴は
同ドキュメント §8）。`docs/iphone7-ios18-adaptation.md`。

## 未解決・未着手

優先順は README の Todo 参照。大きいものは以下の通り。

- kernelcache の表示ドライバ 4 件の確認（最優先）
- `kc_tool` の特定（iPhone 7 リポジトリには prebuilt しかない）
- sep_racer v1.0.4 の入手
- 実機前ゲート G-4（バックアップ）、G-5（blob ダンプ）、G-6（20GB 以上の空き）
- N112 15.8.8 IPSW の取得
- dt_add17/18 の N112 移植と方式統一（`cryptex1/current` vs `currend`、
  `orig-fs`、`kernelcache.bak`）
- Activation Lock（第2段階）：Setup Assistant バイパスの調査
