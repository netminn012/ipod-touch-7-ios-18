# Cryptex・Preboot 設計書 (分野2)

対象: iPod touch 7 (N112AP / iPod9,1 / T8010) に iPad 7 の iPadOS 18.7.12 (22H390) を
iPad 6 方式で移植する際の、Cryptex「器」の設計。
凡例: **** = 実物・一次ソースで確認。**** = 根拠のある解釈。**** = 現時点で不明。
先行文書: `docs/BLOCKERS.md` §1、`docs/ipad6-ipados18-analysis.md` §1「Cryptex / SSV」。

---

## 1. iOS 17 世代の Preboot / cryptex1 構造

iPadOS 17 の Preboot ボリューム (disk1s5、実機では /mnt6 にマウント) の直下に:

```
<preboot>/
active # 使用中 boot-manifest-hash が書かれたファイル
<boot-manifest-hash>/ # 最も長いフォルダ名 = boot manifest hash
System/Library/Caches/com.apple.kernelcaches/kernelcache(d)
usr/standalone/firmware/devicetree(d).img4, FUD/...
cryptex1/
current/ # ← ここが Cryptex の「器」
apticket.j71bap.im4m # Cryptex 用に個人化された IM4M (チケット)
os.dmg # System Cryptex 本体
os.dmg.root_hash # System Cryptex の封印 (root hash)
os.dmg.trustcache # System Cryptex の trustcache
app.dmg # App Cryptex 本体
app.dmg.root_hash
app.dmg.trustcache
```

根拠と補足:
- cryptex1 は **boot-manifest-hash フォルダの中ではなく Preboot 直下**にある
(ipad6 README L167–169、L205–206 のパスが `/mnt6/cryptex1/current/...`)。
macOS の `Preboot/<UUID>/cryptex1/current` とは階層が違うので混同しないこと。
- ファイル名はビルド固有の `094-xxxxx-046.dmg` ではなく汎用名
`os.dmg` / `app.dmg` + 接尾辞 `.root_hash` / `.trustcache`。
(ipad6 README が `*.{root_hash,trustcache}` の glob でコピーし、`os.dmg` 名で upload する。
macOS の cryptex1/current の実物一覧でも同名規則: Eclectic Light の実測記事)
- apticket は `apticket.<boardconfig小文字>.im4m` 形式
(macOS 実物例 `apticket.vma2macosap.im4m`、ipad6 README の glob `apticket.*.im4m`)。
- 各ファイルの役割:
- `os.dmg` (System Cryptex): dyld 共有キャッシュやシステムライブラリ群を含む封印 APFS イメージ。
起動時に rootfs へ graft される (APFS FSIOC_GRAFT)。
- `app.dmg` (App Cryptex): Safari 等のアプリ側コンポーネントを含む小さい封印イメージ。
- `*.root_hash`: 対応する dmg の APFS ハッシュツリーの頂点ハッシュ (封印検証の基準)。
- `*.trustcache`: dmg 内バイナリのコード署名ハッシュ (cdhash) の集合。AMFI の信頼判定に使う。
- `apticket.*.im4m`: 上記 sidecar 群を個人化 (Personalize) した際の IM4M。
復元時に restored が TSS 応答から生成し、sidecar のダイジェストを束ねる。

## 2. iPad 7 / 18.7.12 (22H390) の実測エントリ

j171ap / Erase identity の Manifest における Cryptex1 系キー (全キー精読済み):

| Manifest キー | IPSW 内パス | サイズ | Personalize | 備考 |
|---|---|---|---|---|
| Cryptex1,SystemOS | `094-33089-046.dmg.aea` | 1,610,612,736 | false | System Cryptex。AEA 暗号化 |
| Cryptex1,SystemTrustCache | `Firmware/094-33089-046.dmg.aea.trustcache` | 2,183 | true | |
| Cryptex1,SystemVolume | `Firmware/094-33089-046.dmg.aea.root_hash` | 229 | true | root_hash 本体 |
| Cryptex1,AppOS | `094-32850-046.dmg` | 16,777,216 | false | App Cryptex。平文 dmg |
| Cryptex1,AppTrustCache | `Firmware/094-32850-046.dmg.trustcache` | 767 | true | |
| Cryptex1,AppVolume | `Firmware/094-32850-046.dmg.root_hash` | 229 | true | |

- sidecar (trustcache / root_hash) は IPSW 内ですでに **DER 形式の IM4P**。
実物ヘッダ: trustcache は `30 82.. 16 04 'IM4P' 16 04 'trtc'`、
root_hash は System が `'csyy'` 相当、App が `'casy'` 相当の IM4P ペイロードタイプを持つ
(logs/cryptex_extract_probe.log)。Personalize=true のため、実機上ではこれが IM4M と
組み合わさった IMG4 として Preboot に置かれる。
- rootfs 本体は別系統: `OS` = `094-32804-046.dmg.aea` (5.9GB)、
その sidecar は `StaticTrustCache` / `SystemVolume` / `Ap,SystemVolumeCanonicalMetadata` (.mtree)。
Cryptex とは混同しないこと。
- ipad6 README の記述「2つの.dmg.aea のうち大きい方が rootfs、小さい方が
system cryptex」「20MB 未満の小さい.dmg が app cryptex」は上表と一致する。
- 抽出済みの実物 (trustcache×2、root_hash×2、App Cryptex dmg) は
`data/cryptex/ipsw_18.7.12/` に保存済み。System Cryptex 本体は AEA 復号 (別工程) が必要なため未抽出。

## 3. iOS 15 の Preboot との差分

- iPod9,1 / 15.8.8 (19H422) の BuildManifest には **Cryptex1,* キーが1つも無い**
(全キー精読、logs/cryptex_extract_probe.log)。Cryptex の導入は iOS 16。
- boot-manifest-hash は **boot manifest (IM4M) の SHA-384 ハッシュ**で、
DeviceTree の `/chosen/boot-manifest-hash` にも同値が入る
(公開 OSS の実装コメント: "iBoot's SHA-384 of the boot manifest")。
フォルダ名はその16進文字列。15 でも hash フォルダ + kernelcache /
usr/standalone/firmware の骨格は同じ系統。
- 15 の Preboot には cryptex1 が存在せず、apticket ファイルも cryptex 用の
置き場所が無い。15 世代のチケット相当物は、復元された各ブートイメージの IM4M と、
実機の onboard blob ストレージ (disk2) に埋め込まれたマニフェストであり、
ipad6 方式でも LLB 用に `img4 -i disk2.bin -m IM4M` で取り出している。
- まとめ: 骨格 (hash フォルダ + active) は流用できるが、**cryptex1 以下は丸ごと新規に作る**
必要がある。これが本設計の対象。

## 4. N112 向け Cryptex 構成の設計

### 4.1 配置レイアウト (iPad 6 方式に準拠)

```
<preboot (15.8.8 の既存ボリューム)>/
active # 既存 (触らない)
<boot-manifest-hash>/ # 既存。kernelcachd / devicetred は他分野の担当
cryptex1/
currend/ # ← 新規作成 (current でなく currend。理由は 4.4)
apticket.n112ap.im4m # §4.2 (1)
os.dmg # §4.2 (2) 復号済み System Cryptex
os.dmg.root_hash # §4.2 (3)
os.dmg.trustcache # §4.2 (3)
app.dmg # §4.2 (4) 18.7.12 の平文 dmg をそのまま
app.dmg.root_hash # §4.2 (3)
app.dmg.trustcache # §4.2 (3)
```

### 4.2 部品の調達元

| # | 部品 | 調達元 | 状態 |
|---|---|---|---|
| (1) | apticket.n112ap.im4m | 実機 onboard blob (disk2 dump) から抽出した **自機の IM4M** をリネームして流用 | 実機工程のため未取得。設計上の最大の代用品 |
| (2) | os.dmg | 18.7.12 の `094-33089-046.dmg.aea` を AEA 復号 (分野1/Stage A の担当) | 未復号 (1.6GB) |
| (3) | *.root_hash / *.trustcache | 18.7.12 IPSW の Firmware/ 内 IM4P をそのまま配置 | **実物抽出済み** (`data/cryptex/ipsw_18.7.12/`) |
| (4) | app.dmg | 18.7.12 の `094-32850-046.dmg` (平文) | **実物抽出済み** |

調達方針の判断:
- sidecar について: iPad 6 方式は 17 の (旧い) sidecar を複製し 18 の dmg と組み合わせた。
N112 には旧 sidecar が存在しないためこの手は使えない。代わりに **18 本来の sidecar** を
使う方がダイジェスト整合の面では正しい。ただし実機上の sidecar は IM4M で個人化された
IMG4 形式であり、IPSW の生 IM4P がそのまま受理されるかは(§6)。
kernel 側の graft 検証は KPF パッチで無効化される (4.3) ため、残る関門は
dyld / cryptexd 側の libimg4 検証である。
- apticket について: iPad 6 の前例では、apticket は 17 の Cryptex 用に個人化された物で、
中身の dmg は 18 の物 (ダイジェスト不一致) でも起動に至っている。
つまりこの起動経路では apticket と dmg の厳密な対応は (少なくとも kernel graft 時には)
要求されていないと読める。N112 では自機 IM4M を流用するが、N112 の IM4M には
Cryptex 系コンポーネントのダイジェスト項目自体が含まれないため、前例より条件は悪い。
ここは実機検証での最初の確認点とする。

### 4.3 KPF パッチとの整合

- palera1n KPF (PongoOS iOS15 ブランチ) の graft パッチ2本
(`checkra1n/kpf/main.c` L2133–2196) が、cryptex graft 時の root hash 検証と
payload+manifest の Image4 検証を無効化する。これが「器と中身の厳密な整合なしに
graft を通す」前提条件。
- 同じく KPF の `ipad6_ipados18` 判定 (同 L5110–5123) の model リストに iPod9,1 を
追加することが必須 (分野4の担当)。この判定が効かないと graft パッチ自体が当たらない。
- 本設計の器は「KPF パッチが当たったカーネルで起動する」ことを前提にしており、
パッチ無しの素の 18 カーネルで検証が通ることは目指していない (目指せない)。

### 4.4 dyld のパス書き換え (currend の理由)

- iPad 6 方式は 18 rootfs の `/usr/lib/dyld` 内の文字列 `cryptex1/current` を
`cryptex1/currend` に書き換え ldid で再署名する。本設計もフォルダ名を `currend` に
揃え、この書き換えと対にする (rootfs 側の作業は分野1の担当)。
- `current` でなく `currend` にする意味: 正規の updater (ramrod) が `current` を
管理対象として触る/消す可能性を避けるための隔離、と読める。

## 5. 構築スクリプトと検証結果

実装: `scripts/build_cryptex_container.py`
- 入力7点 (os.dmg / app.dmg / IM4M / System・App の trustcache と root_hash) を受け、
`cryptex1/<name>/` (既定 `currend`) に on-device 命名でコピー配置する。
- 部品不足 → 終了コード 2 で停止。IM4P/IM4M の形式簡易チェック (DER 先頭 + FourCC 位置)
失敗 → 終了コード 3 (--allow-dummy で警告に格下げし BUILD_INFO.json に記録)。
- 既存の器は上書きしない (終了コード 4)。配置後に SHA-256 照合し、
台帳 `BUILD_INFO.json` (出所・サイズ・ハッシュ・警告) を器内に残す。

ドライラン検証 (2026-11-30、logs/build_cryptex_dryrun.log / _dryrun2.log):
- 実データ使用: App Cryptex dmg 本体 (16,777,216 バイト) と sidecar 4点
(root_hash 229 バイト×2、trustcache 2,183 / 767 バイト) は 18.7.12 IPSW の実物。
- ダミー使用: os.dmg (AEA 復号待ち) と IM4M (実機 dump 由来のため取得不可) は
プレースホルダ。`--allow-dummy` で警告を台帳に記録した上で器の生成を確認。
- 生成物: `data/cryptex/dryrun_container/cryptex1/currend/` (部品7点 + BUILD_INFO.json)。
**これは検証用の器であり、そのまま実機に置ける完成品ではない** (os.dmg と apticket がダミー)。
- 副次的な発見: 形式チェックの初版は「ファイル全体から 'IM4M' を探す」実装で、
ダミーのテキストに含まれた "IM4M" の文字列で誤って通ってしまった。DER 先頭 +
冒頭位置を見るよう修正済み (この種の「検証したつもり」が一番危ない)。

## 6. 未解決事項

1. dyld / cryptexd (libimg4) が graft 前に apticket を検証するか。
検証する場合、検証主体は KPF の届かないユーザーランド初期段階であり、
自機 IM4M の流用 (Cryptex 項目なし) では弾かれる可能性がある。
次の手: 18 rootfs 側の dyld / cryptexd の静的解析 (分野1と連携)。
   → **追記 (2026-12-20)：dyld 側は検証しないと確定。** 18 dyld の逆アセンブルにより、libignition の全 payload_check は no-op、apticket はファイル名導出＋open＋graft syscall への fd 渡しのみ、dyld は libimg4 をリンクせず（libimg4 は libramrod＝アップデータ経路のみ）。唯一の検証はカーネル側 graft syscall 内で、KPF パッチの無効化対象。詳細は `docs/PRE_DEVICE_READINESS.md` §4-4 追記。残る未解決は KPF パッチの 18.7.12 カーネルへの適合（実機のみ）。
2. IPSW の生 IM4P sidecar が、個人化済み IMG4 の代わりに受理されるか。
対案: 実機工程が解禁された後に、17 世代機の実物 sidecar とバイト比較して形式差を確定する。
現段階では IPSW 実物を使う設計とし、形式差は実機検証の確認項目に明記する。
3. 15 の Preboot の `active` ファイルと hash フォルダの運用が 17 と完全に同じか。
ipad6 方式は hash フォルダ側 (kernelcache 等) を流用するため、15 側の既存フォルダを
そのまま使う前提だが、実機で `cat /mnt6/active` 相当を確認するまでは推定。
4. os.dmg 復号後に判明する事項: System Cryptex 内の dyld 共有キャッシュが
N112 (arm64, 非 arm64e) でそのまま使えるかは rootfs 解析 (分野1) の担当。
Cryptex の器の設計自体はアーキテクチャに依存しない。
5. apticket のファイル名: `apticket.n112ap.im4m` は命名規則からの。
実機の 17 世代で確認されたのは他機種の実例と ipad6 の glob のみ。

## 出典

- asdfugil/ipad6-ipados18 README (ローカル clone を精読): Preboot パス、cryptex1/currend 方式、aea 復号手順
- iPad 7 18.7.12 (22H390) BuildManifest.plist (本プロジェクトで Range 抽出して精読): Cryptex1,* キーと Path/Personalize
- iPod touch 7 15.8.8 (19H422) BuildManifest.plist (同上): Cryptex1,* キーの不在
- Eclectic Light Company, "How does Ventura update faster? Inside the macOS update process" / "How Cryptexes are changing macOS Ventura": cryptex1/current の実物ファイル一覧と命名
- ios-cepheus (公開 OSS) の実装コメント: boot-manifest-hash = iBoot's SHA-384 of the boot manifest
