# 進捗（2026-12-20 時点）

ここでは 2026-12-20 時点の進捗を詳しく書きます。すべて Linux の仮想マシン内での作業で、実機への書き込みや復元、ワイプは行っていません。

## 完了したもの

### rootfs と Cryptex の復号・展開

iPad 7 の iPadOS 18.7.12 に含まれる、AEA で暗号化されたディスクイメージを復号し、APFS イメージを展開しました。rootfs は 384,466 ファイル、Cryptex は 2,899 ファイルです。詳しくは `docs/stageA-rootfs-report.md` を見てください。

### KPF の iPod9,1 対応ビルド

palera1n の KPF に iPod9,1 対応のパッチを当て、ビルドしました。成果物は `build/tools/kpf/checkra1n-kpf-pongo` です。パッチは `patches/kpf-ipod9_1.patch`、手順は `docs/kpf-patch-notes.md` にあります。

### Pongo.bin と jbinit のビルド

Turdus の Pongo.bin と、jbinit の `ramdisk.dmg` / `binpack.dmg` を自分でビルドしました。ハッシュ値は `logs/pongo-artifacts.sha256` と `logs/jbinit-artifacts.sha256` にあります。手順は `docs/pongo-evaluation-report.md` と `docs/jbinit-build-report.md` を見てください。

### trustcache v2 の形式の解明

trustcache v2 の形式を解明しました。ヘッダーは 24 バイト、エントリも 24 バイトで、cdhash は CodeDirectory の SHA-256 の先頭 20 バイトです。119 個のエントリをすべて実際のバイナリと照合して確認しました。ツールは `scripts/parse_trustcache.py` と `scripts/cdhash_check.py` です。

### dyld と apticket の検証経路の解析

dyld が graft の前に apticket を検証しないことを確認しました。検証が行われるのはカーネル側の graft システムコール（549）だけです。ただし dyld は apticket のバッファを AMFI にも渡すため、AMFI 側でマニフェストの検査が行われるかどうかはまだ確認できていません。

### iBoot64Patcher の静的再現

復号した LLB に対して、sigcheck のパターンと `find_check_bootmode` を Python で再現しました。パッチャー自体のビルドと適用はまだ行っていません。`scripts/iboot64_sigcheck_py.py`、`scripts/find_check_bootmode_py.py`、`docs/ibootpatcher-static-repro.md` を見てください。

### DeviceTree ドラフト v2

N112（iOS 15.8.8）の DeviceTree を土台に、J171（iPadOS 18.7.12）のノードを移植したドラフト v2 を作りました。phandle の衝突 5 件を修正し、221 項目のチェックがすべて通りました。成果物は `build/devicetree/DeviceTree.n112-ios18-draft.bin` で、詳しくは `docs/devicetree-report.md` を見てください。

### 表示まわりの調査

DeviceTree にはパネルのタイミング情報が無いため、画面の解像度が原因でブートが止まることはありません。表示できるかどうかは、iPad 7 の iPadOS 18.7.12 カーネルに含まれる 4 つのドライバ（`mipi-dsim-1`、`lcd,pinot`、`display-pmu,chestnut`、`backlight,lm3534`）があるかどうかにかかっています。確認はまだです。詳しくは `docs/display-investigation.md` を見てください。

### F-1 の解決

iOS 15 のベースは rootless のままで、`palera1n -fp` を使って iPadOS 18 の fakefs を起動できることが分かりました。rootfull 化もワイプも必要ありません。詳しくは `docs/f1-resolution-report.md` を見てください。

### iPhone 7 iOS 18 手法の N112 適応計画（Stage G）

amy-and-nicole による iPhone 7 への iOS 18 移植の方法を、N112 に当てはめた計画を作りました。Antigravity による検証も受け、指摘 16 項目を反映しています。訂正の履歴は同ドキュメントの §8 にあります。`docs/iphone7-ios18-adaptation.md` を見てください。

## 未解決・未着手

残っている課題は README の Todo を見てください。大きなものは、kernelcache の表示ドライバ 4 件の確認、kc_tool の特定、sep_racer の入手、実機前のゲート（G-4、G-5、G-6）、N112 の iOS 15.8.8 IPSW の取得、dt_add17/18 の移植と方式の統一、Activation Lock への対応です。
