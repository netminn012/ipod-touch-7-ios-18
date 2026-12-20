# 実機なし工程の到達点 — 統合文書

作成: 2026-11-30。対象: iPod touch 7 (N112AP / iPod9,1) への iPadOS 18.7.12 (22H390) 移植。
状態の定義: 解析済み / 実装済み / ビルド済み / 静的検証済み / 実機検証が必要。
個別報告: stageA-rootfs-report.md / cryptex-design.md / devicetree-report.md / kpf-patch-notes.md / llb-static-report.md / sep-cpu-report.md。

## 1. 完成目標ごとの状態

| 完成目標 | 状態 | 根拠・成果物 |
|---|---|---|
| N112 向け DeviceTree | 実装済み・静的検証済み | `build/devicetree/DeviceTree.n112-ios18-draft.bin`。往復変換バイト一致、全190ノード無変更＋16ノード移植を全数検証 |
| N112 対応 KPF パッチ | **実装済み・ビルド済み**（実機未検証） | `patches/kpf-ipod9_1.patch` (判定に iPod9,1 を追加する1ハンク)。ビルド物 `build/tools/kpf/checkra1n-kpf-pongo`（136,344 B、Mach-O arm64 kext bundle、実 ld64 リンク、`iPod9,1` 文字列と `_module_entry` を確認）。パッチ適用は参照コピーとバイト一致。詳細は `docs/toolchain-build-report.md` |
| N112 LLB パッチ | 解析済み・静的検証済み (パッチ適用自体は未実施) | LLB を公開鍵で復号済み `build/llb/LLB.n112.dec.bin`。iBoot-7459.140.15 = iOS15 クラス確定、`__PAGEZERO` 実在、iBootPatch2 のアンカー文字列と書き換え幾何が全て実物と一致。`patches/ibootpatch2-fix-avef-check.patch` 作成・適用検証済み。**iBootPatch2 本体はビルド済み**（`build/tools/ibootpatch2/iBootpatch2`、復号済み LLB のコピーで機能検証済み：3改名＋LOCAL_BOOT を確認、avef 修正の動作も確認）。openra1n もビルド済み（`build/tools/openra1n/openra1n`、asdfugil/openra1n ipad6 ブランチ fc33c77） |
| Cryptex・Preboot 構成 | 実装済み (ドライラン検証済み)・一部部品は実機待ち | `scripts/build_cryptex_container.py` + ドライラン生成物。sidecar 4点と app.dmg は 18.7.12 実物を抽出済み。os.dmg は AEA 復号済み Cryptex イメージから用意可能 (後述)。IM4M は実機 dump が必須 |
| AEA 復号 (rootfs / Cryptex) | 実装済み・検証済み | 両 dmg とも `ipsw fw aea` で復号完了し APFS イメージとして妥当。22H390 の FCS 鍵は ipsw 内蔵 DB で解決可能と実証。APFS の一覧確認は ipsw 内蔵パーサで実施。ファイル内容の抽出は VM の /dev/fuse 制約で不可 (解除条件は stageA 報告) |
| rootfs 側の必須編集 | **実装済み・静的検証済み** | N112 用 jetsam plist を新規作成済み（`build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist`、J171 版を土台に MB 上限を 2/3 スケール、生成スクリプト `scripts/make_n112_jetsam.py`）。dyld の `cryptex1/current` 文字列は実在と静的検証済み。MobileGestalt の iPod9,1 定義は libMobileGestalt 内に無し（DeviceTree 等の別経路とみられる） |
| 必要ファイル・設定の一覧 | 解析済み | 本書 §2 と各分野報告 |
| ビルド可能なコンポーネント | **5コンポーネントともビルド済み**（実機未検証）。Pongo.bin（`build/tools/pongo/Pongo.bin`、237,792 B、SHA-256 `25e89a9d…952fe`）と jbinit ramdisk（`build/tools/jbinit/ramdisk.dmg`、2,097,152 B、SHA-256 `63334320…5bc18`）/ binpack（`build/tools/jbinit/binpack.dmg`、3,394,876 B、SHA-256 `b9679b9f…2bed`）は **2026-12-19 にビルド完了**（ユーザー承認 2026-12-19 00:56 JST「サブスレッドでおk」により実行リスク検査の保留を解除。詳細は `docs/jbinit-build-report.md` §8、`docs/pongo-evaluation-report.md` §6） | DT ツール・Cryptex 構築スクリプト・LLB 抽出/復号スクリプトは VM 内で動作確認済み。KPF / openra1n / iBootPatch2 は 2026-12-18 に VM 内でビルド完了（`docs/toolchain-build-report.md`）。PongoOS 本体（Pongo.bin）と jbinit ramdisk/binpack は 2026-12-19 に同報告の手順でビルド完了。ゲート G-7（ramdisk / binpack）はビルド完了。残るのは実機検証のみ |
| VM 内検証結果 | 静的検証済み | DT 往復・全数 diff、KPF パッチ適用一致、LLB 復号成功 (ベースアドレス正規値で確認)、iBootPatch2 アンカー幾何一致 |
| 実機接続前の作業手順書 | 本書 §3 と `docs/xystem-build-runbook.md`（フェーズ A〜C） | VM 側ステージングは `scripts/stage_xystem.sh` で 2026-12-18 に実施済み（`build/staging/xystem/`、MANIFEST.json 付き。Cryptex 器は実物 os.dmg + 実物 sidecar で生成済みだが apticket はダミー） |
| 実機でしか解決できない問題 | 本書 §4 | |

## 2. 実機接続前に揃うもの (在庫)

- DeviceTree ドラフト: `build/devicetree/DeviceTree.n112-ios18-draft.bin` (v2 課題は devicetree-report.md)
- KPF パッチ: `patches/kpf-ipod9_1.patch` / 適用済み参照コピー `tools/kpf-src/main.c.ipod9_1-patched.reference`
- iBootPatch2 バグ修正: `patches/ibootpatch2-fix-avef-check.patch`
- LLB 平文: `build/llb/LLB.n112.dec.bin` (公開 Firmware Keys で復号。鍵は `build/llb/keys.json`、出典 TheAppleWiki)
- Cryptex 部品 (18.7.12 実物): `data/cryptex/ipsw_18.7.12/` (trustcache×2、root_hash×2、App Cryptex dmg)
- Cryptex 復号済みイメージ: `build/rootfs/cryptex_dec/094-33089-046.dmg` (APFS)
- N112 用 jetsam plist: `build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist`（J171 版を土台に 2GB 前提へ調整、生成スクリプト `scripts/make_n112_jetsam.py`、報告 `docs/jetsam-n112-report.md`）
- APFS 抽出物: `build/rootfs/extracted/`（jetsam J171/J172 全文、dyld、dyld_shared_cache、DriverKit dext、SpringBoard.app 等。抽出ツール `tools/apfs-extract/`、Go 1.27.5 は `tools/go/`）
- ビルド済みツールチェーン: `build/tools/kpf/checkra1n-kpf-pongo`（KPF、iPod9,1 パッチ済み）、`build/tools/openra1n/openra1n`（asdfugil/openra1n ipad6 ブランチ fc33c77、ペイロード7個同梱）、`build/tools/ibootpatch2/iBootpatch2`（asdfugil/ibootpatch2 ipad6 ブランチ 043bb71、avef 修正適用済み、LLB コピーで機能検証済み）、`build/tools/pongo/Pongo.bin`（Turdus PongoOS dev/sephaxx、237,792 B、2026-12-19 ビルド）、`build/tools/jbinit/ramdisk.dmg`（2,097,152 B）・`build/tools/jbinit/binpack.dmg`（3,394,876 B、2026-12-19 ビルド）。報告 `docs/toolchain-build-report.md`。注意：VM 交換時は apt パッケージ（libusb-1.0-0-dev、xxd、libblocksruntime-dev、libssl-dev、fakeroot、hfsplus、hfsprogs、libplist-dev）、`/usr/local` への libdispatch・libtapi インストール、`/usr/local/bin/clang++` symlink と `/usr/local/bin/ldid`、TAPI 対応 ld64 の再ビルド、SDK（`~/cctools/SDKs/`）の再ステージングが必要（詳細は `docs/toolchain-build-report.md` §4 追記）
- Cryptex 器のドライラン: `data/cryptex/dryrun_container/cryptex1/currend/`
- Xystem 構築手順書: `docs/xystem-build-runbook.md`（フェーズ A〜C、容量予算、ロールバック計画、未検証チェックリスト）
- VM 側ステージング: `build/staging/xystem/`（`scripts/stage_xystem.sh` で生成。tools / preboot / rootfs + MANIFEST.json。rootfs dmg の SHA-256 は `8b8ec97e80acdfb3693c44e871a40c86f10e183817ea1bb1feb99ec72d04e163`）。Cryptex 器は実物 os.dmg + 実物 sidecar で生成済みだが、apticket はダミーのため実機由来の実物への差し替え必須
- trustcache / root_hash の台帳: `data/cryptex/ipsw_18.7.12/` の sidecar 4点が唯一のセット（イメージ内に同名ファイルは存在しない。`docs/stageA-rootfs-report.md` 追記5）。SHA-256：System trustcache `ad5caada…a9ec4`、System root_hash `b20c9a78…1113b`、App trustcache `413712e1…3460`、App root_hash `4aae9477…2fc1`。**エントリ形式は 2026-12-20 に確定（同報告 追記6、定義は追記7 で訂正）**：ヘッダ version(4)+uuid(16)+count(4)、エントリ 24B = cdhash[20] + hash_type u8(=2) + flags u8(=0) + constraint_category u8 + reserved0 u8。cdhash = SHA-256(CodeDirectory)[:20]。App 30/30、System サンプル 6/6 で照合済み。エントリ全表 `logs/trustcache-entries.txt`。ツール `scripts/parse_trustcache.py` / `scripts/cdhash_check.py`
- jbinit / Pongo.bin のビルド報告: `docs/jbinit-build-report.md`（§8：2026-12-19 ビルド完了、ramdisk/binpack 検証済み）、`docs/pongo-evaluation-report.md`（§6：2026-12-19 ビルド完了、Pongo.bin 検証済み）。いずれも実機検証は未実施
- ツール群: `tools/ipsw-tool/ipsw` (v3.1.754)、`scripts/dt_tool.py`、`scripts/build_cryptex_container.py`、`scripts/extract_llb.py` / `analyze_llb.py` / `decrypt_llb.py`

## 3. 実機接続後の手順 (現時点の設計。未実施であり、実施はユーザーの別途許可が必要)

前提: 対象機は checkm8 可能な A10。ストレージに 17 世代相当の「正規ボリューム」を持てない (15.8.8 が上限) ため、SSV 回避策は iPad 6 方式 (palera1n fakefs) の N112 版。**方針は 2026-12-18 に rootfull（palera1n fakefs）で決定**。詳細設計は `docs/fakefs-xystem-design.md`（Xystem ボリューム設計、容量予算、ゲート条件 G-1〜G-8、リスク一覧、ロールバック計画）。
**最重要リスク：対象機は現在 rootless で脱獄済み（2026-12-16 成功）。対象機は Activation Lock 状態で、ユーザーは前所有者の Apple ID を持っていない（2026-12-18 判明）。そのためワイプ（復元・消去）は行わない。ワイプすればアクティベーション画面で永久に止まる（文鎮化）。** なお分岐点 F-1（ベース 15 を rootfull 化する必要が本当にあるか）は **2026-12-18 に解決済み：rootfull 不要**。palera1n/jbinit/KPF の公開ソース精読により、`palera1n -f` は起動時フラグでありベースの変換ではなく、fakefs 作成は別フラグ `-c` の専用操作で `-fp` には含まれず、KPF の root リダイレクトの入力は起動時フラグ＋SSV＋NVRAM 変数 `p1-fakefs-rootdev=` のみであることが確定した。iPad 6 手順もベースを rootless のまま `palera1n -l` で /var 調整と NVRAM 設定を行い `palera1n -fp` で 18 を起動する。したがってワイプは不要になり、Activation Lock リスクはこの経路では発生しない。詳細は `docs/f1-resolution-report.md`。ワイプ禁止の条件は結論に関わらず維持する。

1. DFU 投入 → SSHRD (15.8.8、Darwin 21 のため Linux 可) で SSH ramdisk 起動。
2. onboard blob を dump し IM4M を構築 (LLB 署名と Cryptex の apticket 候補に共用)。
3. LLB 平文に iBoot64Patcher → iBootPatch2 (修正パッチ適用済みソースでビルド) を適用し IM4M で署名 → LLB.img4。DeviceTree ドラフトを IM4P 化 (devicetred.img4 命名)。
4. APFS に 18 用 System ボリューム (Xystem) を新設し、復号済み rootfs を apfs_invert で流し込む。17→18 のコピー/ダウングレード部品セットは N112 版を rootfs 解析から確定する (分野1の残作業)。
5. Preboot に cryptex1/currend を構築スクリプトで配置 (IM4M は手順2のもの)。
6. dyld の `cryptex1/current`→`cryptex1/currend` 書き換え + ldid 再署名。
7. PongoOS 起動: openra1n (ipad6 ブランチ) → LLB.img4 送信 → sep_racer で j171 SEP をロード (`sep sep_flag 0x12` は ipad6 手順の値。意味は §4) → KPF (iPod9,1 パッチ適用済みビルド) → ramdisk/binpack overlay → bootx。

## 4. 実機でしか解決できない問題

1. **sep_flag 0x12 のビット定義**: turdus 本家は通常 7、pte 時 e を送る (ホストコードで確認)。0x12 は payload-only フロー固有と推定されるが、モジュールがクローズドで確定不可。静的バイナリ解析が唯一の残経路。
2. **SEP 永続データの前方移行**: 15 世代の SEP データを 18 世代 sepOS が読み継げるか。公開先例なし (逆方向=新 SEP+旧 OS は turdus で実績多数)。sepOS がクローズドな以上、実機でのみ決着。
3. **Touch ID 無し機への j171 sepOS の振る舞い**: 先例なし。userspace (BiometricKit) 側の不具合可能性は残る。
4. **15 Preboot 上の Cryptex 器の受理可否**: 生 IM4P sidecar が個人化済み IMG4 の代わりに通るか、graft 前に dyld/libimg4 が apticket を検証するか。KPF の届かない領域で、rootfs の dyld 静的解析で部分的に狭められる (継続中)。
   → **追記 (2026-12-20)：dyld 側は解決。残るのはカーネル側 KPF パッチの適合のみ。** 18.7.12 の dyld 本体 (`build/rootfs/extracted/dyld/dyld`、iPad 7 rootfs 由来) を llvm-objdump で逆アセンブルした結果：
   - dyld 内の libignition（dyld に静的リンク）の起動ステージは sniff → select → fetch → graft。`__cryptex1_sniff_payload_check`、`__graft_select_payload_check`、`__graft_fetch_payload_check`、`__graft_payload_check`、`__hello_payload_check`、`__goodbye_payload_check` は**全て no-op**（`mov x0, #0; ret`）。sniff は fstatat による存在確認のみ。
   - `__graft_fire` の実処理は `_cryptex_init`（構造体ゼロ初期化）→ `_cryptex_open`（dmg/seal/im4m の open、`com.apple.root.cryptex` xattr の読み取り、reduced-im4m-spec ポインタのコピー）→ `_cryptex_graft` → `_graftdmg`（syscall 549 に dmg fd / seal path / flags / im4m fd 付き構造体を渡す）→ `_cryptex_load_trust_cache`。apticket の署名検証・ダイジェスト照合はユーザーランドに存在しない。
   - apticket のファイル名は `_object_derive_im4m_name` が chosen boot manifest の値から導出するだけ（`apticket.%s.im4m` / `apticket.%s.%llX.im4m`）。中身は見ない。
   - `_cryptex_spec_get_reduced_im4m_spec` はフィールド参照（`ldr x0, [x0, #0x60]; ret`）のみ。呼び出し元は (a) `dyld::Loader::applyCachePatchesTo`（dylib オーバーライドの所属 cryptex 識別用）と (b) `_cryptex_open` 内のポインタコピー。検証ではない。
   - **dyld は libimg4 をリンクしていない**（LC_LOAD_DYLIB 0 本、自己完結）。DSC 内の libimg4.dylib を import しているのは libramrod（アップデータ用ライブラリ）のみ。img4 検証が関わるのは OS アップデート経路であり、ブート時の dyld ではない。
   - trustcache のロードは graft の**後**（`_cryptex_load_trust_cache` が `.trustcache` を mmap し `_amfi_load_trust_cache` → `__sandbox_ms` #101 で AMFI に渡す）。graft 前の関門ではない。ただし失敗時の分岐に注意：errno >= 0x6a (106) なら `_dyld_halt` でブート停止、それ未満なら "ignoring failure" で次の spec へ進む。
   - **結論：apticket を検証する唯一の場所はカーネル側の graft syscall (549) 内**（root hash 照合＋Image4 マニフェスト検証）であり、それが KPF の graft パッチ 2 本（checkra1n/kpf/main.c L2133–2196）の無効化対象。ブートされるのは KPF 付き 18 カーネル（f1-resolution-report.md L99）なので、パッチが 18.7.12 の kernelcache.release.ipad7c に正しく当たれば、生 IM4P sidecar＋自機 IM4M 流用でも graft は通る見込み。dyld 側に残る関門はない。
   - **残る未解決（実機のみ）**：(i) KPF graft パッチのパターンが 18.7.12 カーネルの実コードに当たるか（実行時パターンマッチのため実機ブート時まで確定しない）。(ii) カーネル側の IM4M パースが、検証パッチの前段で生 IM4P を弾かないか（カーネル側コードは今回の解析対象外）。(iii) `_object_derive_im4m_name` が期待する chosen manifest の値が N112 のブートで得られるか。
5. **iBoot64Patcher の sigcheck パターンの実バイナリ適合**: ~~パッチャ自体を実行しない方針のため未検証。Python 移植による静的再現が代替経路。~~ → **静的再現で確認済み (2026-12-20)**。`get_sigcheck_img4_patch` (iOS15) の Python 移植 (`scripts/iboot64_sigcheck_py.py`) により、7 命令パターンが 0x10500 にマッチし、overwrite 位置は 0x10b64 (`mov x0, x20`、movz x0,#0 を書く)。レジスタ・即値・分岐条件までソースのコメントと完全一致。スライディングウィンドウ照合でも同 1 箇所のみ。詳細は `docs/ibootpatcher-static-repro.md` §2。
6. **find_check_bootmode の後段 (BL 追跡) の静的再現**: ~~同上。~~ → **静的再現で確認済み (2026-12-20)**。`find_check_bootmode` の Python 移植 (`scripts/find_check_bootmode_py.py`) により、check_bootmode 関数は 0x15878 (VA 0x1800c5878) に特定できた。`debug-uarts` アンカー 0x6a592、参照命令 `adr x0` (0x20dc)、3 番目の BL (0x20f0) が同関数を指す。関数本体はグローバルフラグを読み 0/1 を返す形で、patch.c の書き込み (mov x0,#0 + ret) は関数長 72 バイトの範囲内。詳細は `docs/ibootpatcher-static-repro.md` §3。
7. **DVFS の実動作**: DT の pmgr テーブル形式の互換性は強く示唆されるが、1644MHz 上限で 18 の CLPC が回るかは負荷試験のみ。
8. **ディスプレイ/タッチドライバの実動作**: DT は N112 本人のものを土台にしたため配線情報は正しいはずだが、18 世代ドライバの初期化可否は実機のみ。
9. **アクティベーション**: 対象機は Activation Lock 状態 (ユーザー申告)。本プロジェクトはバイパス経路ではない。

## 5. 依存関係・矛盾チェック (統合時に確認したこと)

- **訂正1 (KPF 行番号)**: 先行監査の main.c 行番号は 6,116 行版前提。現行 iOS15 ブランチは 3,172 行で該当箇所は L2641–2652。内容は同一。kpf-patch-notes.md に明記済み。
- **訂正2 (LLB 復号の実機依存)**: 当初「LLB 復号は gaster kbag = 実機必須」としていたが、15.8.8 の Firmware Keys が TheAppleWiki に公開済みで、**実機なしで復号完了**。BLOCKERS の前提が1つ崩れた。
- **訂正3 (Cryptex の置き場所)**: cryptex1 は boot-manifest-hash フォルダ内ではなく **Preboot 直下** (iPad 6 README のパスで実証)。
- **訂正4 (osenvironments)**: N112 の 15 世代 DT にも土台は存在し、欠けていたのは 18 世代の子ノード群だった。DT ドラフトは子単位で移植済み。
- **整合**: Cryptex 設計 (分野2) が前提にする KPF graft パッチは、分野4のパッチで iPod9,1 でも発動するようになった。DT ドラフト (分野3) の chosen 追加項目は iPad 6 の dt diff と分野2の設計の双方と一致。LLB の iBoot 世代 (分野5) は SSHRD の Linux 可否 (Darwin 21) と矛盾しない。
- **分野1の決着 (2026-11-30 12:35)**: 復号は両 dmg 完了。jetsam は「N112 用が無い」ことが実証され、§3 手順4の作業項目が1つ具体化した。dyld 文字列と MobileGestalt 定義は APFS 抽出環境 (FUSE 可用環境 or macOS) が前提の残件で、復号済みイメージは保存済みのため環境さえ用意できれば即再開できる。
