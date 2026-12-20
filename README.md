# iPod touch 7 (N112AP / T8010) への iOS 18 相当移植プロジェクト

最終目標: iPod touch (第7世代) で iPadOS 18 系 (iPad 7 由来) を起動する。
本リポジトリは **VM 内の調査・解析のみ**。実機の復元・初期化・書き込みは一切行っていない (禁止事項として明記する)。

最終更新: 2026-11-30

---

## 0. 結論 (実現可能性評価)

**判定: 条件付きで実現可能性あり — ただし「カーネルが N112 で起きるか」が未証明のまま残る、難易度は SE 初代の iOS 16 移植より明確に高い。**

根拠の要約:

- ✅ 追い風1: ドナーである iPad 7 は「checkm8 対象機の中で唯一 iPadOS 18 に正式対応した機種」。つまり **T8010 用の iOS 18 カーネル・SEP・iBoot が公式 IPSW の中に実在する**。移植は「存在しないバイナリを作る」仕事ではなく「実在するバイナリを別ボードに適合させる」仕事になる。
- ✅ 追い風2: 同じ A10 / 2GB RAM の iPad 6 へ iPadOS 18 を載せた実績 (asdfugil / Nick Chan, 2025-06) があり、Wi-Fi/Bluetooth 動作まで動画で公開されている。**「A10 + 2GB で 18 が起動する」こと自体は実証済み**。
- ✅ 追い風3: SE 初代への iOS 16.1 移植 (pwnerblu, 2026-11) が「多ドナー合成 + turdus merula でテザード復元」という再現可能な手順を公開した。本件も同じ型に乗せられる。
- ⚠️ 難所1: iPad 6 移植と違い、本件は **フォームファクタを跨ぐ** (タブレット→小型端末)。ただしユーザーランドの idiom 層は MobileGestalt 改変 (misaka26 系の知見) で寄せられる見込み (§7-5)。残るのは表示・タッチ・音声・電源管理の実ドライバ部で、SE 移植の patchsrc (pmuhax / wlanhax / mthax / kextport 等) に相当する新規パッチが要る。
- ⚠️ 難所2: 世代ジャンプが **15 → 18 の3世代分** (SE 移植は 15→16 の1世代、iPad 6 移植は 17→18 の1世代)。間に Cryptex 導入 (16)、OS イメージの AEA 暗号化、SSV の進化を全部含む。
- ⚠️ 難所3: SEP。iPad 7 の 18 系 SEP ファームを N112 の SEP で動かす必要がある。blackbird / turdus merula の実績は主にダウングレード方向であり、**「3世代新しい SEP ファームの順方向移植」の公開事例は未確認** (2026-11-30 時点の調査範囲)。
- ⚠️ 前提条件: 起動はテザード (毎回 PC + pwned DFU が必要) が現実解。アン・テザードには N112 用の署名済み経路が存在しない。また対象の実機が Activation Lock 状態の場合、本プロジェクトはその解除手段にはならない (SEP/アクティベーションは別問題。過去に確認済みのとおり正規解除は Apple への購入証明提出のみ)。

段階目標 (小さい検証から):

| Stage | 内容 | 状態 |
|---|---|---|
| 0 | IPSW メタデータ・マニフェスト・DeviceTree の実測比較 | ✅ 本調査で完了 |
| 1 | DeviceTree の完全パース (Apple DT バイナリ) と N112↔J171 ノード差分の全量抽出 | 次 |
| 2 | kernelcache の IMG4 剥離・kext 一覧比較 (ipad7c vs n112 の 15 系) で「18 カーネルに N112 固有 kext が要るか」を判定 | 次 |
| 3 | 18 系 RestoreRamDisk を N112 の iBSS/iBEC (パッチ済み) で RAM 起動する設計 (実機は使わない。ビルドまで) | 未着手 |
| 4 | カスタム IPSW 合成 (SE 方式) のビルドスクリプト Linux 化 | 未着手 |
| 5 | (別途ユーザーが許可した場合のみ) 実機でのテザード起動検証 | **現時点では禁止・未実施** |

---

## 1. ハードウェア比較 (実測・出典付き)

出典: ipsw.me API (`api.ipsw.me/v4/device/<id>`) の boards 情報、TheAppleWiki、Apple 技術仕様。詳細な機械可読版は `scripts/compare_devices.py` / `data/compare_devices.out.txt`。

| 項目 | iPod touch 7 | iPad 7 (Wi-Fi) | iPad 7 (Cellular) |
|---|---|---|---|
| 識別子 | iPod9,1 | iPad7,11 | iPad7,12 |
| BoardConfig | **N112AP** | **J171AP** | **J172AP** |
| BDID | **0x16 (22)** | **0x1C (28)** | **0x1E (30)** |
| CPID / Platform | 0x8010 / t8010 | 0x8010 / t8010 | 0x8010 / t8010 |
| SoC | A10 Fusion APL1W24 (1.64GHz にアンダークロック) | A10 Fusion APL1W24 (2.34GHz) | 同左 |
| RAM | **2GB** | **3GB** | 3GB |
| 画面 | 4.0" 1136×640 | 10.2" 2160×1620 | 同左 |
| Touch ID | なし | あり | あり |
| セルラー / ベースバンド | なし | なし | Intel PMB9955 |
| 最新公式 OS | iOS 15.8.8 (19H422, 署名中※) | iPadOS 18.7.12 (22H390, 署名中※) | 18.7.x |
| IPSW サイズ (最新) | 5,013,514,038 B | 7,891,278,721 B | — |

※署名状態は 2026-11-30 に ipsw.me API で確認した値。変わり得る。

要点:
- CPID が同一なので BootROM (SecureROM) は同一シリコン。checkm8 / blackbird の適用範囲は両機とも含まれる (checkm8 は A5–A11。A12 以降は恒久対策済み)。
- 相違は SoC の「外側」: RAM 容量、画面/タッチ、Touch ID の有無、PMIC まわり、オーディオコーデック (N112 の DT から `AppleCS42L81Audio` = Cirrus CS42L81 を確認)、クロック (アンダークロック)。
- ドナーは必ず **J171 (Wi-Fi)** を使う。J172 はベースバンド等、iPod に存在しない部品を含むため。

## 2. IPSW 展開・解析方法 (本調査で実装・実測済み)

IPSW は ZIP (4GB 超は ZIP64)。全量ダウンロード (iPad 7 で 7.9GB) しなくても、HTTP Range で末尾の Central Directory だけ読めば目次が得られ、必要なファイルだけ抽出できる。これを実装したのが `scripts/ipsw_partial.py` (ZIP64 EOCD / ZIP64 extra field 対応)。

実測結果 (`logs/manifest_diff.log`, `scripts/manifest_diff.py`):

**iPad 7 / iPadOS 18.7.12 (22H390)** — BuildIdentities は J171/J172 の Erase/Update 計4件:
- KernelCache: `kernelcache.release.ipad7c` — **J171/J172 で共通の1本だけ** (17,194,515 B)。カーネルはボード非依存で、ボード差分は DeviceTree 側に寄せられている傍証。
- DeviceTree: `DeviceTree.j171ap.im4p` (33,838 B) / `j172ap` (34,533 B) と分離。
- SEP: `sep-firmware.j171.RELEASE.im4p` と `j172` は**同サイズ 1,433,110 B** (中身の同一性は未検証)。
- iBSS/iBEC/LLB: `*.ipad7c.*` で両ボード共通。
- OS イメージ: `094-32804-046.dmg.aea` — **AEA 暗号化形式** (15 系の平文 .dmg と違う)。復号鍵はマニフェスト経由で配られる仕組みの理解が Stage 2 以降で必要。
- Cryptex: trustcache が複数同梱 (`*.dmg.aea.trustcache` 等)。16 以降の構成要素。

**iPod touch 7 / iOS 15.8.8 (19H422)** — BuildIdentities は N112 の Erase/Update 2件:
- KernelCache: `kernelcache.release.n112`、DeviceTree: `DeviceTree.n112ap.im4p` (24,775 B)、SEP: `sep-firmware.n112.RELEASE.im4p`、iBSS/iBEC/LLB も全て `n112` 名義でボード専用。
- OS イメージは平文 `.dmg`、Cryptex なし。**15 系と 18 系では IPSW の内部構造自体が世代違い**。

DeviceTree 解析 (`scripts/dt_strings.py` + 自作手順):
- DT の IM4P ペイロードは **LZFSE (bvx2) 圧縮**されていた。Apple 公式 lzfse リファレンス実装を VM でビルド (`tools/lzfse`) して展開に成功。
- 展開物は標準 FDT (0xd00dfeed) ではなく **Apple 独自 DT バイナリ形式** (先頭ワードがプロパティ数: N112=0x14, J171=0x17)。専用パーサが Stage 1 の課題。
- 文字列レベルでは両者のルート構造はよく似ており、`compatible` は N112AP/iPod9,1 vs J171AP/iPad7,11、DT バージョン表記は `EmbeddedDeviceTrees-6331.140.11.700.2` (N112/15系) vs `9747.140.47.702.1` (J171/18系) と大きく離れている。**「18 系 DT フォーマットに N112 のノードを移植する」作業が本丸の1つ**。

## 3. カーネル・ドライバ・DT の流用可能性

| 部品 | 判定 | 根拠 |
|---|---|---|
| BootROM / checkm8 | ◎ 共通 | CPID 0x8010 同一 |
| XNU カーネル | △ | ipad7c カーネルは T8010 用 arm64 で実在。ただし同梱 kext 集合が iPad 前提 (大型画面・Touch ID 等)。SE 移植では「ドナーカーネルに自機カーネルの diff を当てる (kerneldiff) + kextport」で解決しており、同型の作業が必要 |
| DeviceTree | ✕ そのまま不可 / 移植対象 | BDID・周辺デバイスが全てボード固有。18 系フォーマットへの再構成が必要 (Stage 1) |
| iBSS/iBEC/LLB | △ | ipad7c 共通コードだが IMG4 は CPID/BDID/ECID で個人化される。pwned DFU 前提のパッチ版を使うのが先行事例の方式 |
| SEP ファーム | △ 最大の未知数 | §0 難所3 参照。SE 移植では「ドナー (iPad 5) の SEP ファームを自機名義にリネームして投入 + sepfix」が効いたが、世代差1と3では話が違う可能性が高い |
| Wi-Fi/BT | △ | SE 移植でも wlanhax が必要だった箇所。N112 側 15 系のファーム/設定を 18 系 DriverKit dext に合わせる作業になると予想 (未実測) |
| 表示/タッチ | ✕ 流用不可 | パネル解像度・タッチ IC (J171/J172_Multitouch.im4p が別途存在) が別物。N112 側情報の移植が前提 |
| GPU | ◎ 見込み | 両機とも PowerVR GT7600 系 (A10 共通)。A12 以降の Apple 設計 GPU と違い、ここは世代内で閉じている |
| オーディオ | △ | N112 は CS42L81。SE 移植の audioport.py に相当する作業候補 |
| RAM 2GB | △ | iPad 6 (2GB) で 18 起動実績あり。ただし jetsam 制限値など iPad 3GB 前提の設定調整は必要 (SE 移植でも jetsam plist の書き換えを実施) |

## 4. ドナー選定 (iPad 7 方式 vs iPhone 11 等の別世代方式)

判定コード: `scripts/donor_compare.py` (実行結果 `logs/donor_compare.log`)。
ゲート条件 = 「そのドナーの kernelcache / SEP / iBoot を A10 実機で実行できるか」。

- **iPad 7 (T8010): 全ゲート通過する唯一の候補。主ドナーに決定。**
  - SoC・CPID・GPU が同一、arm64 (PAC なし) の 18 系バイナリが公式に実在、SEP も同世代。
- **iPhone 11 / SE2 (A13, T8030)・iPhone XS/XR・iPad Air3/mini5 (A12, T8020): カーネル/SEP ドナーとしては不可。**
  - A12 から arm64e (ARMv8.3 + ポインタ認証 PAC) が前提。A10 (ARMv8.1 系、PAC なし) では arm64e カーネルは実行できない。
  - CPID が違うため IMG4 個人化も一致しない。checkm8 も A12 以降は対策済みで、ドナー側のエコシステム (パッチ済み iBoot 等) が流用できない。
  - GPU も Apple 設計に変わっておりグラフィクススタックが別系統。
  - 使えるのは plist やリソース類の「参照」だけ。実行バイナリは arm64e のため流用不可。**「画面が小さい phone フォームだから」という理由で iPhone 11 を選ぶのは技術的に誤り**。
- **iPhone 8 / X (A11, T8015): 不可。** そもそも iOS 18 のファームが存在しない。SE 初代移植で iPhone 8 が主力ドナーになれたのは「A11 に公式 iOS 16.1 があった」ためであり、本件 (A10/A11 帯に公式 18 が無い) では再現しない。
- **iPhone 7 / iPod 自身 (A10, iOS 15):** OS ドナーにはなれないが、SE 方式における「自機の最終公式 IPSW = ベース」の役割を担う (ボード固有部品の供給元)。

**最終構成 (SE 初代方式の多ドナー合成を本件に当てはめたもの):**
- ベース: iPod touch 7 iOS 15.8.8 (19H422) — N112 ボード固有部品
- 主ドナー: iPad 7 (J171) iPadOS 18.7.12 (22H390) — kernel / SEP / Cryptex / OS
- 手法ドナー: ipad6-ipados18 (A10 に 18 を載せるパッチ知見、SSV patch、iBootpatch2)、iphonese-ios16 (合成手順、patchsrc 群)
- 起動 (将来・要許可): checkm8 + blackbird 系 / turdus merula のテザード起動

なお SE 移植の実物スクリプト (`tools/iphonese-ios16/build-ipsw.sh`, 335行) を精読した要点:
- ルートFSの土台は iPhone 8 (phone フォーム) の 16.1、カーネルは iPad 5 の物を kerneldiff で自機化、Cryptex は iPad 5 から平坦化して移植、SEP は iPad 5 の物を自機名義にリネーム、復元は turdus merula。
- つまり SE でも「iPad がカーネル/SEP/Cryptex の供給元」という構図は本件と全く同じで、違いは phone フォームの土台 (iPhone 8 の 16.1) が本件には存在しないこと。本件では iPadOS の土台のまま phone 的に振る舞わせる調整 (idiom / jetsam / SpringBoard 設定) が追加作業になる。

## 5. 既存プロジェクト・成功事例

| プロジェクト | 内容 | 本件への関係 |
|---|---|---|
| [pwnerblu/iphonese-ios16](https://github.com/pwnerblu/iphonese-ios16) | iPhone SE 初代 (A9) に iOS 16.1 を移植。Mac 必須、40–50GB、turdus merula でテザード復元。動作: カメラ/Wi-Fi/BT/音声/SEP/Touch ID 等。不可: マイク | 合成手順と patchsrc (kextport/pmuhax/wlanhax/mthax/dscpatch/backboardhax/audioport/sepfix) が直接の雛形。本調査で clone 済み (`tools/iphonese-ios16/`) |
| [asdfugil/ipad6-ipados18](https://github.com/asdfugil/ipad6-ipados18) (Nick Chan) | iPad 6 (A10/2GB) に iPadOS 18 を移植 (2025-06)。palera1n 系 + PongoOS。18.2 で Wi-Fi/BT 動作の動画あり | **最も近い先行事例**。SE スクリプトもこの repo の `ssv-patch` ブランチから iBootpatch2 を取得している |
| [LukeZGD/Legacy-iOS-Kit](https://github.com/LukeZGD/Legacy-iOS-Kit) | 復元/ダウングレード/Blob 保存/脱獄の統合ツール。Linux/macOS 対応 | 本調査で tarball 取得・展開済み (`tools/legacy-kit/`)。Linux x86_64 用バイナリ一式 (gaster, iBoot64Patcher, Kernel64Patcher, futurerestore, apfs-tool 等) が同梱され、Linux 解析環境の中核になる。ただし iOS 16 以降を受けた機種は機能限定と明記されている点に注意 |
| turdus merula (sep.lol) | checkm8 + blackbird (SEP exploit) による A9–A10X 向け復元/ダウングレード。Blob なしはテザード、Blob ありはアン・テザード | SE 移植の復元経路。本件でも起動経路の第一候補 (実機段階の話) |
| palera1n | checkm8 系脱獄。iOS/iPadOS 15–18 系、iPad 7 / iPod touch 7 対応 | 18 起動後の脱獄・検証環境として |

## 6. Linux 解析環境 (VM 内に構築済み)

場所: `~/workspace/ipod-touch7-ios18-port/`

```
scripts/
  ipsw_partial.py   # IPSW を Range 取得で目次・部分抽出 (ZIP64対応)
  manifest_diff.py  # 2つの IPSW の BuildManifest を実測比較
  dt_strings.py     # DeviceTree (IM4P) の文字列抽出
  compare_devices.py# ハードウェア比較表の生成
  donor_compare.py  # ドナー候補のゲート判定
tools/
  lzfse             # Apple 公式 LZFSE リファレンス実装を自前ビルド (DT 展開用)
  iphonese-ios16/   # pwnerblu の移植 repo (clone)
  legacy-kit/       # Legacy-iOS-Kit (tarball 展開、bin/linux/x86_64 一式)
data/               # 展開済み DeviceTree (dt_n112.fdt / dt_j171.fdt 等)
logs/               # 各スクリプトの実行ログ (実測の証跡)
ipsw/               # (空) 全量 IPSW を置く場合の置き場。現状は Range 解析のみで未配置
```

環境メモ:
- VM: x86_64 Linux、空き 142GB (開始時)。IPSW 全量を2本置いても足りるが、当面は Range 解析で足りる。
- Legacy-iOS-Kit の git clone は回線途絶で失敗し tarball で取得した (160MB、展開済み)。pylzfse は wheel ビルド失敗のため LZFSE は C 実装を自前ビルドした。
- SE 移植の build-ipsw.sh は macOS 前提 (`hdiutil` 等)。Linux 化には legacy-kit 同梱の apfs-tool / dmg 系と、APFS 書き込み手段の検証が別途必要 (Stage 4)。

## 7. 発見した問題・ブロッカー一覧

1. **Cryptex の器が 15 には無い** — iPad 6 方式は 17 が Preboot に用意した cryptex1/current を複製して使うが、iOS 15 には Cryptex 自体が無く、器から作る必要がある。詳細は docs/ipad6-ipados18-analysis.md。
2. **SEP の世代跨ぎ** — 当初「順方向の前例なし」としたが訂正 (2026-11-30): iPad 6 移植が「ドナー SEP ファームをテザード起動時に sep_racer でロードする」実例だった。残る論点は定数と SEP 保存領域の世代引き継ぎ。
3. **DT フォーマットの世代差** — Apple DT バイナリは独自形式で、6331 系 (15) と 9747 系 (18) ではツール/構造の互換性確認から必要。ただし iPad 6 方式では土台は自機 DT で、18 世代要素の差分移植が仕事の中心 (devicetree-parse が既製品として存在)。
4. **OS イメージの AEA 暗号化** — 15 系の平文 DMG と違い、18 系は `.dmg.aea`。鍵取得は aeota (Python、Linux 可)。復号は macOS の `aea` が手順書の前提で、Linux では blacktop `ipsw` 等での代替が要検証。
5. **SSV** — iPad 6 方式は iBoot の SSV チェックを破っておらず、正規ボリュームを残して palera1n fakefs で新ボリュームを起動する迂回。新規に SSV パッチを書く必要はない見込み。
5. **phone フォームの土台が無い** — §4 参照。ただし 2026-11-30 にユーザーが指摘したとおり、この問題は2層に分けて考えるべきで、上の層は見通しが良い:
   - 上層 (idiom / 機能フラグ): iOS の「自分が何者か」は MobileGestalt が決める部分が大きく、misaka26 (MobileGestalt 改変ツール、TrollPad で iPhone に iPad UI を出すのが代表例) が「同一 OS イメージ内で idiom を後から切り替えられる」ことを実証している。本件は rootfs を組む段階で手を入れられるので、エクスプロイト経由ではなく **ビルド時に MobileGestalt / 関連 plist を直接 N112 向けに書く**ことができ、条件は misaka26 より良い。
   - 下層 (実ドライバ): 1136×640 パネルとタッチをカーネル/DT が実際に駆動する部分は MobileGestalt では直らない。こちらは従来どおり難所として残る。
6. **アンダークロック差** — iPod の A10 は 1.64GHz 制限。DT の opp / クロックテーブルは iPad の 2.34GHz 前提をそのまま使うと危険 (発熱・電源)。N112 側の値を正とする。
7. **Activation Lock** — 対象実機がロック状態の場合、起動できてもアクティベーションで止まる可能性が高い。これは本プロジェクトの範囲外 (バイパスは行わない)。

## 8. 次のステップ (優先順)

1. Apple DT バイナリのパーサを書く (Stage 1): N112/J171 両 DT をノードツリーとして JSON 化し、全差分を出す。
2. kernelcache 2本 (n112 の 15 系 / ipad7c の 18 系) を IMG4 から剥がし、kext バンドル ID 一覧を比較する (Stage 2)。`tools/legacy-kit/bin/linux/x86_64/` の img4 系と Kernel64Patcher が使えるか検証する。
3. AEA 復号の手順確認: BuildManifest の鍵情報から OS dmg を開けるか、legacy-kit / ipsw (blacktop) ツールでの対応状況を調べる。
4. ~~ipad6-ipados18 のパッチ実物を精読し、N112 に転用できる物/できない物を仕分ける~~ → **完了 (2026-11-30)**: docs/ipad6-ipados18-analysis.md。手法は「カスタム IPSW」ではなく「17 を土台に APFS ボリューム追加 + Pongo 起動」。N112 では Cryptex の器の製造が追加設計になる。
5. N112 用 DT 差分の設計: devicetree-parse で N112 (15) と J171 (18) の DT を JSONC 化し、iPad 6 の diff カテゴリを雛形に 15→18 の必要差分を洗い出す。
6. ここまでで「Stage 3 (iPad 6 方式の N112 版ブート設計) に進む価値があるか」を再判定する。

## 出典

- ipsw.me API: https://api.ipsw.me/v4/device/iPod9,1?type=ipsw / https://api.ipsw.me/v4/device/iPad7,11?type=ipsw (boards, CPID/BDID, 署名状態, IPSW URL・サイズを実測)
- TheAppleWiki「iPad (7th generation)」: iPad 7 は checkm8 対象で iOS 18 対応の唯一の機種、J171AP=BDID 0x1C / J172AP=0x1E — https://theapplewiki.com/wiki/IPad_(7th_generation)
- Wikipedia「iPadOS 18」: iPadOS 18 は A10 の iPad 6 / A10X の Pro を切りつつ A10 の iPad 7 を残した — https://en.wikipedia.org/wiki/IPadOS_18
- Wikipedia「iPod touch (7th generation)」: A10 は 1.64GHz にアンダークロック、対応は iOS 15.8.8 まで — https://en.wikipedia.org/wiki/IPod_touch_(7th_generation)
- pwnerblu/iphonese-ios16 README と build-ipsw.sh (実物精読): https://github.com/pwnerblu/iphonese-ios16
- iDownloadBlog: iPad 6 への iPadOS 18.2 移植で Wi-Fi/BT 動作 — https://www.idownloadblog.com/2024/12/26/ipados-18-2-on-ipad-6-generation-demo/
- asdfugil/ipad6-ipados18 本体 repo 実物精読 (README / dt-j71bap.diff / dt-j72bap.diff / .gitmodules、commit f1d3f08): https://github.com/asdfugil/ipad6-ipados18 — 詳細解析は docs/ipad6-ipados18-analysis.md
- aeota README (AEA 鍵取得は Python、aastuff は macOS 前提): https://github.com/dhinakg/aeota
- devicetree-parse (Apple DT ⇔ JSONC 変換): https://github.com/khanhduytran0/devicetree-parse
- Wikipedia「Checkm8」: 対象は A5–A11、A12 以降は対策済み — https://en.wikipedia.org/wiki/Checkm8
- LLVM への arm64e 提案 (2019): arm64e/PAC は ARMv8.3、Apple では A12 から — https://lists.llvm.org/pipermail/llvm-dev/2019-October/136091.html
- turdus merula 解説 (iDownloadBlog): checkm8 + SEP exploit、A9–A10X、テザード/アン・テザード — https://www.idownloadblog.com/2025/03/31/turdus-merula-a9-a10x-firmware-downgrade-utility/
- Legacy-iOS-Kit README: Linux/macOS 対応、iOS 16 以降の機種は機能限定 — https://github.com/LukeZGD/Legacy-iOS-Kit
