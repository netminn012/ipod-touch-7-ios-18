# BLOCKERS — 未解決問題と Phase 5 重点調査

凡例は SOURCE_AUDIT.md と同じ。には根拠のファイル・行番号を併記。

## §1. iOS 15 の Preboot に Cryptex 環境を構築する方法 (Phase 5-1)

### 状況
- iPad 6 方式は、17 の Preboot に既存の `cryptex1/current` (apticket.*.im4m、*.root_hash、*.trustcache) を `cryptex1/currend` へ複製し、18 の os.dmg/app.dmg を差し込む (ipad6 README)。
- iOS 15 には Cryptex が無く、N112 の Preboot に cryptex1 自体が存在しない。器から作る必要がある。

### 設計案 (部品は全て実在が確認できた)
1. **フォルダ構成の複製**: 17 世代の Preboot 構造 (cryptex1/currend + boot-manifest-hash 配下) を 15 の Preboot 上に手作業で作る。構造自体はファイル配置の問題で、OS 世代に依存する検証は次項が担う。
2. **apticket IM4M の調達**: LLB 構築で使う onboard blob 由来の IM4M (実機の disk2 dump から生成) が候補。iPad 6 方式でも IM4M は「その端末の署名マニフェスト」として各所で再利用されている。
3. **root_hash / trustcache の生成**: 18 の cryptex dmg 自身から生成できる。trustcache は CRKatri/trustcache 等のツールで dmg から抽出・生成可能で、root_hash は cryptex イメージのハッシュツリーから得る (SE 移植でも trustcache の自機マージが行われていた)。
4. **検証側の無効化**: KPF の graft パッチ2本 (kpf/main.c L2133–2196) が「cryptex の root hash が apticket 側と一致するか」の検証を潰すため、器と中身の厳密な整合はカーネル側では要求されなくなる。**ただし前提として KPF の model リスト修正 (iPod9,1 追加) が必須**。
5. **dyld のパス書き換え**: ipad6 方式の `cryptex1/current` → `currend` 書き換え + ldid 再署名はそのまま使える。

### 残る未確認
- dyld が cryptex をマウントする際、KPF パッチの届かない初期段階 (iBoot→カーネル→dyld のどこか) で apticket の検証が走るかどうか。
- 15 の Preboot の boot-manifest-hash の算出方法が 17 と同一か (フォルダ名の決定規則)。

## §2. N112 で iPad 7 の SEP ファームを起動時ロードできる可能性 (Phase 5-2)

### 追い風
- PongoOS の SEP 制圧は socnum のみで分岐し、0x8010 はレース対象として明記 (sep.c L2089–2124)。BDID・ボード依存は皆無。
- 「餌」となる署名済み SEP について: turdusra1n は `-i` (署名済み) と `-p` (目標) を分ける設計 (ios.cfw.guide)。N112 では自機の 15.8.8 用 SEP が (確認時点で) 署名中であり、餌の候補になる。
- SEPROM の検証を経由しない投入経路 (reload_sepi) と BPR パッチ・事後確認まで一式が公開ソースで読める (sep.c L1003–1234、L173–195、L859–891)。

### リスク
- `sep sep_flag 0x12` の意味。**調査更新（2026-12-18、docs/sep-flag-investigation.md）**：
  turdus ホスト側（`turdus-m3rula/idevicerestore_fork` sephaxx、`src/pongo.c` L1047–1065）の
  `SET_SEP_FLAG` は `7`（通常）か `e`（`get_pte_block` 時のみ）で、分岐条件は
  `get_pte_block` の真偽のみ。CPID・BDID・ボード名は一切見ていない。`0x12` は turdus の
  ホストコードには一度も現れない。`0x12` は ipad6 README の初版コミット（2025-06-08）から
  存在し、amy-and-nicole/iphone-7-7p-ios-16 の `run.tool` でも同一バイナリ・同一シーケンスで
  使用され、対象は iPhone 7/7 Plus で BORD が C/8/E/A の 4 通りありボードが変わっても値は同じ。
  つまり **0x12 は iPad 6 専用値ではなく、A10 機の payload-only フローで複数ボードにわたり
  使われている値**であり、ボード依存の証拠は弱まった。ただし sep_racer モジュール内部の分岐は
  静的に排除できず、ビット定義そのものも未確定（仮説のみ）のためリスクは残る。
  **前提条件：iPad 6 と同じ値 `0x12`＋v1.0.4 バイナリ＋payload-only シーケンスを使うしかない。**
  失敗時のフォールバック候補は turdus 標準フロー＋`7`。**本プロジェクト最大のブラックボックス**（継続）。
- 15 世代 sepOS が作った SEP 永続データ (鍵階層・ペアリング) を 18 世代 sepOS (j171) が引き継げるか。iPad 6 の前例は 17→18 の1世代で、3世代の引き継ぎは前例がない。間接証拠として、第三者実測で iOS 17→18 OTA 後の SE 保護鍵生存率 100/100 が確認されているが、同一デバイス・同一ボードの OTA であり、3 世代差＋別ボード sepOS の直接証拠にはならない。
- Touch ID 非搭載の影響はローダではなく sepOS 本体とユーザーランド側 (BiometricKit 等) に出る。iPad 6→7 は両機とも Touch ID 搭載のため前例にならない。

## §3. iPad 6 用 KPF の N112 転用 (Phase 5-3)

- ブロッカーは1点に特定できた: `ipad6_ipados18` 判定 (palera1n/PongoOS iOS15 ブランチ `checkra1n/kpf/main.c` L2641–2652) の model リストに iPod9,1 が無い。**修正はこのリストへの iPod9,1 追加 (と、それに伴う分岐名の一般化) のみ**で、パッチ本体 (命令パターンマッチ) はカーネルが同一バイナリのため iPad 6 と同条件で当たる見込み。
- 同じ分岐で boot_args の iOS18 形式への組み替え (L5126–5185) も行われるため、この修正を入れないと graft 以前に boot_args で詰まる可能性が高い。

## §4. N112 用 DeviceTree に必要な 16〜18 世代の差分 (Phase 5-4)

### 実測で確定した欠落カテゴリ
- `/osenvironments` の darwinos 環境ノード群 (iPad 6 の diff が J71b に追加した物と同種)。
- `/machine-timeouts`、`/chosen/dynamic-object-map`、`/chosen/lock-regs/amcc/amcc-ctrr-b/c/d`。
- iPad 6 の diff カテゴリ全般 (chosen への repair-environment / darwinos-security-environment、exclaves 無効化フラグ、manifest への darwinos ノード追加、WLAN module-instance の世代呼称変更) は N112 でも点検対象。ただし WLAN の呼称変更 (figaro→rudder) は iPad 固有の可能性があり、N112 のモジュール名は N112 DT と 18 カーネルの期待値を別途照合する必要がある。

### やってはいけない移植
- 表示系 (displayport/lcd) とタッチ (spi3/multi-touch) は J171 側の物を移植しない。N112 は MIPI DSI + spi2 で、ドライバのマッチは自機ノードが担う。

### 作業手順 (VM 内で完結する)
1. 自作パーサで N112/J171 のノード対応表を作り (完了済み)、J171 にあって 18 カーネルが要求しそうなノードを iPad 6 diff のカテゴリで仕分ける。
2. J171 DT から該当ノードを JSON レベルで移植し、phandle の振り直しを行う repack 実装を用意する (devicetree-repack の Linux 動作確認、または自作)。

## §5. CPU クロック上限と電圧制御 (Phase 5-5)

- pmgr テーブルは両 DT でほぼ同一 (N112_COMPATIBILITY.md §3)。実装方針は「何もしない (自機 DT の値を正とする)」で、iPad 側テーブルを持ち込まない限り過電圧・過クロックの経路は無い。
- 18 世代 CLPC ドライバが 15 世代の `clpc` ノード (p-e-perf-ratio 等) をどう解釈するか。実測では clpc の差は `function-amcperfcounters` の1値のみで、小さい。

## §6. 2GB RAM での iPadOS 18 の動作条件 (Phase 5-6)

- iPad 6 (2GB) が iPadOS 18 を起動し Wi-Fi/BT が動作した実績がある (ipad6-ipados18 本体 + iDownloadBlog の動作報告)。「2GB では起動自体が不可能」ではない。
- 体感が重い主因は jetsam のメモリ上限と SpringBoard の常駐量。jetsam の機種別設定は rootfs 内の `com.apple.jetsamproperties.<識別子>.plist` 系で、iPadOS 18 の rootfs には iPad7,5/7,6 (2GB 機) 用プロファイルが含まれる見込み。
- iPod9,1 用プロファイルが 18 rootfs に存在するか。無ければ iPad7,5 用を土台にリネーム移植するのが現実解。rootfs の AEA 復号 (NEXT_STEPS の Stage A) が終われば VM 内で確認できる。

## §7. その他の未解決

- Activation Lock: 対象実機がロック状態の場合、起動後のアクティベーション通過は本プロジェクトの範囲外 (バイパスは行わない)。SEP/アクティベーションの関係は §2 の永続データ問題とも接続する。
- iBootPatch2 の find_avef バグ (patch.c L251): 使用前に修正必須。
- LLB.img4 のステージング (DEPENDENCY_MAP §2 の未確認): 起動シーケンスの #3→#4 の受け渡し。
- sep_racer のビルド元リポジトリの特定：**調査完了（2026-12-18）— ビルド元は不存在と確定**。
  turdus-m3rula 組織の公開リポジトリ 7 件にソースなし。`PongoOS dev/sephaxx`
  （HEAD `e61c3f60`）の `src/drivers/` に `sep` ディレクトリは存在しない。
  配布は sep.lol の v1.0.4 バイナリのみ。残課題は「バイナリの入手・保管」に置き換える。
  なお sep.lol はこの VM から到達不可（2026-12-18 に curl で確認、http:000）。
  入手は別ネットワーク経由とし、入手後は `data/sep/sep_racer` に保管して SHA-256 を記録する。

## §8. 分岐点 F-1：ベース 15 の rootfull 化の要否 — 解決済み（2026-12-18）

**結論：rootfull 不要。ベース 15 は rootless のまま `palera1n -fp` で iPadOS 18 の fakefs 起動ができる。**

- `palera1n -f` は「その起動を rootful モードで行う」起動時フラグであり、ベースの jailbreak モードの変換ではない（palera1n `src/optparse.c` L197-202、L390、`src/pongo_helper.c` L76、`docs/palera1n.1` の `-f` 項）。fakefs の作成は別フラグ `-c` の専用操作であり（同 L155-161、man ページ `-c` 項）、`-fp` には含まれない。jbinit は `setup_fakefs` を `palerain_option_setup_rootful` 時のみ呼ぶ（jbinit `src/payload/loader/prelaunchd.c` L107-109）。
- KPF の root リダイレクト（PongoOS iOS15 `checkra1n/kpf/ramdisk.c` L161-216）の入力は「この起動の rootful+SSV フラグ」と「DeviceTree `/chosen/nvram-proxy-data` 内の `p1-fakefs-rootdev=`」のみ。jbinit は KPF が `pinfo->rootdev` に書いた BSD 名を信頼してマウントするだけ（jbinit `src/fakedyld/main/mountroot.c` L23-37）。ベースのモードはどのソースにも入力として現れない。
- iPad 6 手順はベース 17 を rootless のまま（`palera1n -l`、README L296-299）で /var 調整と `nvram p1-fakefs-rootdev=disk1s8` を行い（L307-313）、18 起動時に `palera1n -fp` を使う（L350-355）。README 全文に "rootful" は 0 回。`-fp` 起動の時点でベースはそもそも起動しておらず、唯一の起動間状態は NVRAM 変数＋Xystem ボリューム＋`orig-fs` スナップショット＋共有 /var である。
- iPhone SE 移植はカスタム復元 IPSW＋turdus merula 方式で fakefs を使わず、F-1 には適用外（復元を伴うため Activation Lock 機のフォールバックにもならない）。
- **影響：ワイプは不要になり、Activation Lock による文鎮化リスクはこの経路では発生しない。ゲート G-3 は解決済み。ただしワイプ禁止の条件は維持する**（Activation Lock のため。復元・消去は行わない）。
- 詳細は `docs/f1-resolution-report.md`。残る不確実性は実機確認項目のみ（N112/15.8.8 での `nvram`・`snaputil`・slice 検出の実挙動）。
