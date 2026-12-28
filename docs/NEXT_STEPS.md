# NEXT_STEPS — 次に実施する作業と優先順位

全て VM 内の静的解析・ビルド・検証の範囲。実機工程は含まない (許可が別途出るまで凍結)。
根拠は N112_COMPATIBILITY.md / BLOCKERS.md を参照。

## Stage A: rootfs を開く (最優先 — 後段すべての前提)

1. blacktop `ipsw` を VM に入れ、iPad 7 18.7.12 IPSW の rootfs / Cryptex の `.dmg.aea` が Linux で復号できるか検証する (FCS 鍵が 22H390 に対応するかが関門)。ダメなら aeota get_key.py (オンライン取得) + 復号ツールの代替を探す。
2. 復号した rootfs から確認する（**完了、2026-12-18**：APFS 抽出経路を確立し全項目を確認。
   ツール `tools/apfs-extract/`、抽出物 `build/rootfs/extracted/`、報告は stageA-rootfs-report.md 追記3）:
   - `com.apple.jetsamproperties.*.plist` に iPod9,1 用があるか、iPad7,5 用の中身 (BLOCKERS §6)。
     → J171/J172 の2点のみ。N112 用は無し。**N112 用を新規作成済み**
     （`build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist`、報告 `docs/jetsam-n112-report.md`）。
   - MobileGestalt の機種定義と idiom 判定まわり (N112_COMPATIBILITY #20)。
     → libMobileGestalt 内に iPod9,1 / N112 の定義は無し。定義は DeviceTree 等の別経路とみられる。
   - N112 名義で必要になるファイル (ドライバ dext の Firmware 等) の 18 側の置き場所。
     → BCM4355 系 dext の Firmware を抽出済み。「N112」を含むファイル名は両イメージ全量走査で 0件。
       N112 の WiFi チップとの同一性は未確認（要実機確認）。
   - `usr/lib/dyld` の cryptex パス文字列の実在確認。
     → **`cryptex1/current` 文字列は実在（静的検証済み）**。
3. Cryptex dmg (os.dmg) から trustcache / root_hash を抽出し、BLOCKERS §1 の器設計を部品レベルで固める。
   → **完了（2026-12-18）**：イメージ内（System Cryptex 2,899 パス、App Cryptex 1,254 パス、rootfs 384,466 パス）に trustcache / root_hash ファイルは存在せず。IPSW の sidecar 4点（`data/cryptex/ipsw_18.7.12/`、DER IM4P として完全パース可）が唯一のセット。設計案3「18 の cryptex dmg 自身から生成できる」は生成不要と確定（部品レベルで固まった、statically verified）。設計書の記載訂正：trustcache の FourCC は `'trcs'`（`'trtc'` ではない）、System root_hash は `'cssy'`（`'csyy'` ではない）。詳細は `docs/stageA-rootfs-report.md` 追記5。

## Stage B: DeviceTree の 18 対応版を設計する

1. dt_parse のノード対応表から、J171→N112 へ移植すべきノード一覧を確定する (osenvironments、machine-timeouts、dynamic-object-map、amcc-ctrr 群、jpeg/dart の要否)。
   → **確定済み（2026-12-20、v2 で更新）**：移植ノードは osenvironments 子 4 種
   （macos/embedded/trusted/repair）＋ machine-timeouts ＋ dynamic-object-map ＋
   amcc-ctrr-b/c/d の計 16 ノード。**jpeg1 / dart-jpeg1 は N112 に既に存在する**
   ため移植不要（iPad 6 の jpeg 問題は N112 には当てはまらない）。
   J171 にあって N112 に無い dart は `dart-apcie2` のみ（該当 PCIe ポート欠落とみられるが未確認）。
   WLAN は N112 `baccus-2`（BCM4345）vs J171 `ruddera`（BCM4355）で呼称が違い、
   18 カーネルに認識されるか未確認。audio supports-* 4 件、product の
   has-virtualization / exclaves / framebuffer-identifier / chrome-identifier 等は
   J171 にあって N112 に無く、追加要否は残課題（iPad 6 diff は has-virtualization=1・
   exclaves-enabled=0・has-exclaves=0・audio 3 件を追加していた）。
   詳細は `docs/devicetree-report.md` v2 節。
2. repack の経路を決める: devicetree-repack を Linux でビルドできるか試し、ダメなら自作パーサの逆変換 (JSON→DT バイナリ) を書く。
   → **決定済み（2026-12-20）：自作パーサ（`scripts/dt_tool.py`）を repack 経路とする。**
   parse→serialize の往復バイト完全一致を base（134,328B）/ donor（160,616B）/
   v1 / v2 ドラフトで実測済み。`devicetree-repack`（Objective-C）の Linux ビルドは
   未試行 — 本セッション冒頭のディレクトリ列挙が実行リスク検査に引っかかったため
   見送り。かつ自作シリアライザで既に同等の検証が取れているため不要と判断。
3. N112 DT (15) に差分を適用した「N112-18 DT」のドラフトを JSON レベルで作り、往復変換 (parse→repack→parse) で壊れないことを検証する。
   → **ドラフト v2 完成（2026-12-20）**：`build/devicetree/DeviceTree.n112-ios18-draft.bin`
   （137,032B、SHA-256 `5cdc9d6c0e79da92823de47b9f1bbc4d2fa2c12e43e5c2acab912400f9aeef7a`）。
   Antigravity レビュー指摘の AAPL,phandle 衝突 4 件を修正
   （dynamic-object-map 7→203、amcc-ctrr-b 13→204、ctrr-c 14→205、ctrr-d 15→206）。
   `dt_tool.py` も修正済み（全移植ノードの振り直し＋ `fix_phandle_refs` の allowlist 制限）。
   検証は 221 PASS / 0 FAIL（phandle 重複 0 件、元の 190 ノード無変更、v1→v2 差分は
   4 バイトのみ、移植 16 ノードのプロパティは donor と一致）。
   JSON（`data/DeviceTree.n112-ios18-draft.json`）と Xystem ステージングコピーも v2 に更新。
   検証ログ：`logs/dt_transplant_v2.log`、`logs/dt_draft_verify_v2.log`。
   **再現確認は 2026-12-20 に完了**：`python3 scripts/dt_tool.py transplant data/dt_n112.fdt data/dt_j171.fdt build/devicetree/DeviceTree.n112-ios18-draft.bin` を実行し、出力が v2 とバイト完全一致（SHA-256 `5cdc9d6c…`、137,032 B）であることを確認。`docs/devicetree-report.md` に記録済み。
4. ディスプレイ調査（2026-12-20 追加、最優先）→ **完了。`docs/display-investigation.md`。**
   N112 の表示ノード（mipi-dsim/lcd,pinot、display-pmu,chestnut、lm3534、backlight）は
   そのまま残す方針。DT にパネルタイミングは無く、表示の生死は ipad7c カーネルキャッシュの
   ドライバ有無（MIPI DSI・pinot・chestnut・lm3534）にかかる。**2026-12-20 に kernelcache を
   展開して確認した結果、MIPI DSI ホストとバックライト lm3534 は有り、パネル pinot と
   表示 PMU chestnut は無し。N112 パネルが映る見込みは低い。** ただし prebuilt kernelcache
   との kext 差分で、kc_tool が ApplePinotLCD と AppleChestnutDisplayPMU を注入している
   ことが分かったため、N112 でも同じ 2 件の注入が表示への道になる。**DCP については
   2026-12-20 に訂正：T8010 世代に独立した DCP は存在しない。表示制御は AP 側ドライバ群。**
   （旧記載の「DCP ファームウェアは SoC 単位と推定され基板依存は低い」は撤回。詳細は
   `docs/display-investigation.md` §2。）1136×640 の UI 影響：映れば iPadOS レイアウトは
   崩れる（568×320pt は想定外）、映らなければ真っ黒（SSH のみ）。

## Stage C: KPF の N112 対応

1. palera1n/PongoOS (iOS15 ブランチ) の kpf/main.c L2641–2652 の model リストに iPod9,1 を追加するパッチを作成する (ローカルにソースを取得し、diff として保管。ビルド可否も確認)。
   → **完了（2026-12-18）**：パッチ適用済み、ビルド成功。成果物 `build/tools/kpf/checkra1n-kpf-pongo`（Mach-O arm64 kext bundle、実 ld64 リンク）。報告 `docs/toolchain-build-report.md`。
2. ipad6_ipados18 分岐の他の前提 (Darwin 24 判定、boot_args 組み替え) が iPod9,1 でもそのまま妥当か精読する。

## Stage D: ブート部品の静的検証

1. iPod 15.8.8 IPSW から LLB を取り出し (Range 抽出で可)、iBoot64Patcher の iOS15 パターンが当たるか**ドライラン**で確認する。iBootPatch2 は find_avef バグ修正版を用意して同様に確認。
   → **iBootPatch2 は完了（2026-12-18）**：ビルド成功し、復号済み LLB のコピーで機能検証済み（3改名＋LOCAL_BOOT を確認、avef 修正の動作も確認）。成果物 `build/tools/ibootpatch2/iBootpatch2`。openra1n もビルド完了（`build/tools/openra1n/openra1n`、asdfugil/openra1n ipad6 ブランチ fc33c77）。報告 `docs/toolchain-build-report.md`。
   → **iBoot64Patcher sigcheck も静的再現で完了（2026-12-20）**：`get_sigcheck_img4_patch` (iOS15) の Python 移植 (`scripts/iboot64_sigcheck_py.py`) により 7 命令パターンが 0x10500 にマッチ、overwrite は 0x10b64。`find_check_bootmode` の BL 追跡も Python 移植 (`scripts/find_check_bootmode_py.py`) により関数 0x15878 に特定。報告 `docs/ibootpatcher-static-repro.md`。
   → **iBoot64Patcher のソースビルドと実適用も完了（2026-12-20）**：Cryptiiiic fork をソースからビルドし、復号済み LLB のコピーに適用。終了コード 0、パッチは 2 点・8 バイトのみ。sigcheck は静的再現と完全一致（0x10b64、`movz x0, #0`）、debug_enabled（0x1279c、`movz x0, #1`）も初確認。原本は無改変。check_bootmode の実適用（iBootPatch2）は未実施。報告 `docs/ibootpatcher-static-repro.md` §6。
2. N112 DT の `/arm-io/sep` ノードが sep_setup() の前提 (reg / interrupts 4要素 / memory-map SEPFW) を満たすか、パース済み JSON で照合する。
3. SSHRD の 15.8.8 対応はソース上で確認済みのため、実機なしでできる範囲 (スクリプトのドライラン、生成物の構造確認) まで。

## Stage E: 残るブラックボックスの調査

1. `sep_flag 0x12` の意味: turdus の dev/sephaxx ブランチと sep_racer のビルド元を追う。分からなければ「iPad 6 と同じ値を使うしかない」ことを前提条件として明記する。
   → **調査完了（2026-12-18）**：ホスト側の flag は解読済み（7/e のみ、ボード非依存）。0x12 は iPad 6 専用値ではなく A10 機の payload-only フロー共通の値（iPhone 7 向け別プロジェクトでも同一値・4ボード）。sep_racer のビルド元は不存在と確定（sep.lol の v1.0.4 バイナリのみ。sep.lol は VM から到達不可のため別経路で入手が必要）。前提条件：iPad 6 と同じ値 0x12 を使う。報告 `docs/sep-flag-investigation.md`。BLOCKERS.md §2・§7 へ反映済み。
2. SEP 永続データの世代引き継ぎ: 公開事例 (ダウングレード方向の turdus 利用例) から、sepOS 世代が変わった際のデータ互換の報告を探す。
   → 15→18 の公開先例なし。間接証拠として iOS 17→18 OTA 後の SE 保護鍵生存率 100/100 を確認（直接証拠にはならないと限定）。

## Stage F: rootfull / fakefs・Xystem 設計（2026-12-18 追加 — 最優先）

方針は rootfull（palera1n fakefs）で決定。詳細設計は `docs/fakefs-xystem-design.md`。

1. 分岐点 F-1 の解決が最優先：ベース 15 を rootfull 化する必要が本当にあるか。iPad 6 の実績ではベースは rootless のまま。palera1n/jbinit の公開ソース（setup_fakefs.c、ramdisk.c）精読で判定する。結論が出るまでワイプは行わない。
   → **解決済み（2026-12-18）：rootfull 不要。** `-f` は起動時フラグでありベースの変換ではない。fakefs 作成は別フラグ `-c` の専用操作で `-fp` には含まれない。KPF の root リダイレクトの入力は起動時フラグ＋SSV＋NVRAM 変数 `p1-fakefs-rootdev=` のみ。iPad 6 README はベースを rootless のまま（`palera1n -l`）で /var 調整と NVRAM 設定を行い `palera1n -fp` で 18 を起動する（"rootful" は README 全文で 0 回）。ワイプは不要になり Activation Lock リスクはこの経路では発生しない。詳細は `docs/f1-resolution-report.md`。**ワイプ禁止は維持する。**
2. ゲート G-1：Activation Lock の認証情報をユーザーが把握しているか。対象機はジャンク購入で Activation Lock あり。把握していない場合、ワイプを伴う rootfull 切替は行わない（文鎮化リスク）。VM 側では確認不可のため、実施前にユーザーへ直接確認する。
   → **F-1 解決により G-1 はブロッカーではなくなった（ワイプが不要になったため）。** ただしワイプ・復元・消去そのものは今後も禁止（Activation Lock のため）。G-1 は制約条件として維持する。
3. ゲート G-2：15.8.8 の署名状態。2026-12-18 時点では signed: True（唯一の署名バージョン）。実施直前に api.ipsw.me で再確認。
4. Xystem ボリューム設計は `docs/fakefs-xystem-design.md` §5 にあり（容量予算：新規に約13〜15GB、ゲートは空き20GB以上推奨）。実機手順は同書 §5.2〜§5.6 と §6 の起動シーケンスを参照。
5. Pongo.bin（Turdus）と jbinit ramdisk.dmg / binpack.dmg のビルド（ゲート G-7）は**完了（2026-12-19）**：ユーザー承認 2026-12-19 00:56 JST「サブスレッドでおk」により実行リスク検査の保留を解除し、ソースビルドに成功。Pongo.bin は `build/tools/pongo/Pongo.bin`（237,792 B、SHA-256 `25e89a9d…952fe`、turdus-m3rula/PongoOS `dev/sephaxx`）。jbinit は `build/tools/jbinit/ramdisk.dmg`（2,097,152 B、SHA-256 `63334320…5bc18`）・`build/tools/jbinit/binpack.dmg`（3,394,876 B、SHA-256 `b9679b9f…2bed`）。前提条件の欠落（サブモジュール、palera1nLoader.ipa・binpack.tar、Apple SDK、ld64・cctools・ldid・fakeroot・mkfs.hfsplus）はビルド時に全て解決済み。詳細は `docs/jbinit-build-report.md` §8、`docs/pongo-evaluation-report.md` §6。残るのは実機検証のみ。
6. Xystem 構築手順書と VM 側ステージングは**完了（2026-12-18）**：`docs/xystem-build-runbook.md`（フェーズ A〜C、容量予算、ロールバック計画）と `scripts/stage_xystem.sh`（`build/staging/xystem/` に部品を集め MANIFEST.json を生成。Cryptex 器は実物 os.dmg + 実物 sidecar で生成済みだが apticket はダミーのため実機由来の実物への差し替え必須。rootfs dmg の SHA-256 は `8b8ec97e…04e163`）。2026-12-20 にステージングへ Pongo.bin・ramdisk.dmg・binpack.dmg を追加。`tools/PongoOS-Turdus-src/` は未使用のコピーとして削除済み。
7. 残る実機前ゲート：G-2（15.8.8 署名の実施直前再確認）、G-4（バックアップ）、G-5（onboard blob ダンプ）、G-6（空き 20GB 以上）。G-7 はビルド完了（2026-12-19）。残るのは実機検証のみ。G-8 は APFS 抽出完了（trustcache / root_hash の台帳化まで完了）。

## Stage G: iPhone 7 iOS 18 手法の N112 適応（2026-12-20 追加）

`refs/iphone-7-7p-ios-18/`（amy-and-nicole/iphone-7-7p-ios-18、iOS 18.7.12 on iPhone 7/7 Plus）の手法を N112 に当てはめる。詳細は `docs/iphone7-ios18-adaptation.md`。

1. 手法の骨格は本プロジェクトと同一（iPad 7 ドナー、KPF、LLB パッチ、DT、fakefs/Xystem）。差分は「iPhone 用ファイルのオーバーレイ」と「カーネルへの自機ドライバ移植」。「iOS 化」はこのリポジトリが実例を持つ。
2. 流用できる部分：全体骨格、ブート手順（sep_racer `sep_flag 0x12`。N112 の socnum も 0x8010 で同じ分岐に入るとみられるが、これは前提であり確定ではない。`sep_racer` はバイナリのみで `0x12` のビット定義は不明、sep.lol は VM から到達不可）、カスタム sepOS のレシピ（T8010 パッチは SoC 単位。**ただし「15 世代永続データ＋Touch ID 非搭載 DT＋17 世代 sepOS＋18 userland」の組み合わせは先例ゼロの未検証事項**）、DT 手法（dt_add17／dt_add18 の流儀。N112 の DT には watch-companion／gps-capable が元々無いため改名の対象は無い。dt_add18 は device-tree-tag も置換する）、RD17 分割の考え方（**`bk_files` が 0 件だと分割しないハードゲートあり**）、userland 修正の多く（powerd〔書き換え先は `IOPMPowerSource`〕／BatteryUsageUI、fairplayd H2、ModuleACM／lockdownd、corespeechd、amsengagementd、Wi-Fi SSH）、AVE ファームウェア、EventTimingProfiles。**thermalmonitord は流用不可**（N112AP はハッシュ値が別のため作り直しが必要）。
3. N112 専用に作り直す部分：kernelcache（**自前版 kctool を構築済み（`tools/kc-tool/kctool.c`、2,448 行）。検証 A／B で bundle ID 集合は一致。2026-12-28 の二相化 fixup で未解決ポインタは A で 192 件→102 件、B で 53 件→42 件に改善したが、クリーンモードは依然として出力拒否のためブート可能な kernelcache は作れていない。不足 3 件（AppleCS42L81Audio、AppleCS35L19Amp、AppleMultitouchSPIN102）は供給しないとの 2026-12-28 の決定は同日撤回され、再調査中（Darwin 21→24 の移植可否と他 kernelcache の供給源を確認中）。LZSS は `complzss` で作成可、署名 im4p は VM では作れないことを確認。詳細は `docs/kc-tool-equivalent.md`、`docs/kctool-fixup-report.md`**）、DT（ベースを N112 15 DT に。v2 はノード移植まで済み。**dt_add17／dt_add18 のマージは 2026-12-28 に v3 として完了。e-apfs は同日 RD17 分割＋e-apfs ON の決定により v4 として適用済み（`build/devicetree/DeviceTree.n112-ios18-draft-v4.bin`、138,252 バイト、SHA-256 `76359708…`、独立検証 11 PASS / 0 FAIL）。v3 は未分割 Data でのテスト起動用に残す。RD17 分割の実行自体は実機工程で未実施**）、15-files オーバーレイ（カメラ 8MP、オーディオ、Wi-Fi は BCM4345、thermal〔**thermalmonitord は N112AP ハッシュの再計算＋パッチの作り直し。2026-12-28 に完了：N112AP ハッシュ `0xec58b0`、5 ワード（20 バイト）のみ変更のパッチ済みバイナリを生成・検証済み。ただし thermal plist に UPO 値が無く、fallback `-1` のままにするか別経路で値を得るか要決定**〕、AOP、multitouch、ProgressUI。**2026-12-28 に 15-files 抽出を完了：108 ファイル／10 グループ、欠落 0 件。詳細は `docs/15-files-report.md`**）、camfix（N112 用の行追加）、locspoof のターゲット（モデム無し・GNSS 無し。**N112 での locspoof 要否は未確定**）、壁紙の論理サイズ（320w-568h）。
4. 不要な部分：bbspoof・CommCenter 差し替え・キャリアバンドル・ベースバンドリンク、Phone.app、Wallet、Touch ID 関連、ccfix、Watch スタック、dmfix／Compass（磁気センサー無しなら。**DT 上には `/arm-io/aop/iop-aop-nub/compass` が存在するため、ハードウェアの有無は別途確認**）。**警告：`NanoUniverse`／`WatchFacesWallpaperSupport`／`NanoTimeKit` は Watch 本体ではなくロック画面の壁紙アートのため残すこと。誤って削ると PosterBoard がクラッシュループする。キャリアバンドル除外の際、非 Mach-O リソース（CoreTelephony の `~iphone.strings` 等）は残すこと。** Touch ID 関連はファイル除外の有無に関わらず、mesa 不在の N112 で `biometrickitd`／`coreauthd`／Setup Assistant が引っかからないか検証が必要。
5. Activation Lock：リポジトリは「15.8.8 でセットアップとアクティベーション済み」が前提。対象 iPod はそれを満たせない。**ブート実証（SpringBoard／アクティベーション画面まで）は可能見込みだが、実用（ホーム画面で使える状態）は Setup Assistant のバイパスなしには不可。** 目標を二段に分け、第2段は別トラックとする。
6. 次の作業（VM 内。2026-12-20 検証で入れ替え。**2026-12-20 夕方の進捗を反映**）：(1) iPad 7 18.7.12 IPSW から kernelcache を展開し表示ドライバ 4 件の有無を確認（**完了**。MIPI DSI・lm3534 は有り、pinot・chestnut は無し。`artifacts/kernelcache.im4p` との kext 差分も完了。**kc_tool の注入は 13 件のみで削除は 0 件。表示ドライバ 2 件を含む**。詳細は `docs/kc-tool-investigation.md`）、(2) kernelcache 構築法の特定（**完了。作者への問い合わせはせず自前版 kctool を構築（`tools/kc-tool/kctool.c`）。検証 A：13 件注入で bundle ID 241 件が prebuilt と完全一致。検証 B：N112 用 10 件注入で 238 件。ただしクロスバージョン fixup の未解決ポインタは 2026-12-28 の二相化で A で 192 件→102 件、B で 53 件→42 件に改善したが、クリーンモードは依然として出力拒否のためブート可能な kernelcache は作れていない。不足 3 件は供給しないとの決定は 2026-12-28 に撤回され、再調査中。LZSS は `complzss` で作成可、署名 im4p は VM では作れない。詳細は `docs/kc-tool-equivalent.md`、`docs/kctool-fixup-report.md`**）、（3) ブート必須部品のブロッカー解消（`sep_racer` は別経路入手のまま未入手。G-7 はビルド完了。**KPF の適合性は純正 18.7.12 kernelcache に対して静的に確認済み。2026-12-28 に graft パターンの静的照合も PASS：`apfs_graft_new` は VA `0xfffffff0066a78ac` で 1 件のコールバック通過、`handle_fsioc_graft_new` は VA `0xfffffff006709244` で 1 件のコールバック通過。真の確認はブート時のみ。prebuilt KPF は `iPod9,1` 未対応のため自前ビルドを使うこと。詳細は `docs/predevice-loose-ends.md`**）、(4) N112 15.8.8 IPSW の取得と 15-files 抽出（**IPSW 全量の取得は完了。SHA-256 照合済み、署名も確認済み**。**15-files 抽出は 2026-12-28 に完了：108 ファイル／10 グループ（`build/15-files/files/`、8.2 MB）、欠落 0 件。thermalmonitord の N112AP ハッシュ `0xec58b0` を再計算し、5 ワード（20 バイト）のみ変更のパッチ済みバイナリを生成・検証済み（`build/15-files/thermalmonitord/thermalmonitord.18-n112-patched`、SHA-256 `cf1b896f…`）。残る未解決事項：thermal plist の UPO 値なし（fallback `-1` のままか別経路か要決定）、Wi-Fi `baccus-2-PlatformConfig.plist` の dext 内配置の未決定、パノラマ ACT 値未調査、カメラ `hasFlash: True` の要確認、パッチ済みバイナリの未署名（ad hoc 再署名が必要）。詳細は `docs/15-files-report.md`**）、(5) dt_add17／dt_add18 の N112 移植と方式統一（**移植スクリプトは完成。プロパティ 17 件はドナーとバイト一致。v2 ドラフトへのマージは 2026-12-28 に v3 として完了（`build/devicetree/DeviceTree.n112-ios18-draft-v3.bin`、138,212 バイト、SHA-256 `bb8364fdc9da3b535a96588ecd2fe872e9025f0d6037909f0524eab4e8ad716b`、独立検証 33 PASS / 0 FAIL）。e-apfs は同日 RD17 分割＋e-apfs ON の決定により v4 として適用済み（`build/devicetree/DeviceTree.n112-ios18-draft-v4.bin`、138,252 バイト、SHA-256 `76359708b9bee75807acd6a18895d32816d4e6727b8f8dbdbb66810334e764df`、独立検証 11 PASS / 0 FAIL、v3→v4 の差分は e-apfs 追加 1 件のみ）。v3 は未分割 Data でのテスト起動用に残す。RD17 分割の実行自体は実機工程で未実施（実行前に jailbreak 済み 15 環境から `bk_files` の事前カウントを行い、0 件なら分割しない）**。device-tree-tag、serial-device、`cryptex1/current` vs `currend`・`orig-fs`・kernelcache `.bak` の設計統一、スライス番号決め打ちは N112 での実機確認が必要、`run.tool` の Mac 専用ツールの Linux 代替見積もり）、(6) SE 2 オーバーレイの N112 版リスト（**完了。採用 997 件／除外 13 件。詳細は `docs/se2-overlay-list.md`**）、(7) RD17 分割の N112 適応（**精査は完了。`bk_files` は 6 経路＋UUID ごとの合計で、`activation_records` 不在だけでは 0 にならない。ゲートは REAL_SPLIT ビルド限定。詳細は `docs/rd17-investigation.md`**）、(8) カスタム sepOS の検証準備（**完了。レシピは流用可だが、img4・Linux 版 lzvn・sep-firmware 2 本が不足。まず stock j171 sepOS を試すのが筋。詳細は `docs/custom-sepos-prep.md`**）、(9) Activation Lock：Setup Assistant バイパスの調査（別トラック。**第1段の達成基準は「アクティベーション画面表示または SSH 到達」**）、(10) runbook 更新（**1 回目レビューの指摘 5 件を修正済み。trustcache 4×u8、KPF 行番号、runbook の抜け、Pongo／jbinit の完了化、容量見積もりの修正**、(11) 実機前 loose ends の最終確認（**2026-12-28 に完了。KPF graft パターンの静的照合 PASS、Cryptex 器の部品レベル最終確認（apticket はダミーのまま、G-5 での実物差し替え必須）、15.8.8 署名再確認（2026-12-28 12:23:44 JST 時点で signed: True、唯一の署名バージョン。情報のみで実機直前に再確認必須）。詳細は `docs/predevice-loose-ends.md`。残る VM 側の作業：Xystem の v4 への再ステージング（`scripts/stage_xystem.sh` L44 が v2 をハードコード）、sep-firmware の抽出**）、(12) prebuilt kernelcache の直接利用の評価（**2026-12-28 に完了。結論：ステージ 1 の SSH 起動試行に使用可（ただし不足あり）。ドナーと同一カーネル（Darwin 24.6.0）に 13 件注入、N112 の 10 件のうち 9 件あり（不足は TopCase のみ）、iPhone 7 専用 4 件は N112 DT にマッチしないことを実測。KPF graft アンカーはドナーと同一。現行 runbook のステージング入力は stock ドナーなので、採用する場合は入力を prebuilt 展開物に変える。詳細は `docs/prebuilt-kernelcache-evaluation.md`**）。未確認事項：対象個体のパスコード有無、`Data` マウント可否、BCM4345 用ファームウェア／PlatformConfig の dext 内配置（dext バイナリ自体は `AppleBCMWLANChipManagerPCIe43452` を含み、認識はコード面で確認済み。詳細は `docs/prebuilt-kernelcache-evaluation.md` §5）。**Antigravity レビューは 2026-12-20 にクォータ切れ（429、リセットは 2026-12-27 頃）。kc_tool 調査、SE 2 リスト、sepOS 準備のレビューは完了済み。kernelcache／表示、RD17、dt_add、iBoot64Patcher、ドキュメント修正のレビューは未実施で、クォータ回復後に再実施すること。**
7. 制約：`run.tool` は Mac 専用スクリプト（zsh、hdiutil、PlistBuddy、codesign）のため VM ではそのまま動かない。手法を Linux 版に書き直す。iOS 15 システムボリュームの消去プロンプトは N112 では実行しない（ワイプ禁止）。

## 優先順位の考え方

Stage A が全ての前提 (jetsam、MobileGestalt、Cryptex 部品が rootfs の中にある)。次に B (DT) と C (KPF) は独立に進められる。D は A〜C の部品が揃ってからでも遅くない。E は並行調査。**Stage F（rootfull/fakefs 設計）は 2026-12-18 に設計書が完成し、分岐点 F-1 は同日解決済み（rootfull 不要、ワイプ不要）。同日に Xystem 構築手順書（`docs/xystem-build-runbook.md`）と VM 側ステージング（`scripts/stage_xystem.sh`）も完了。G-7（Pongo.bin／jbinit ビルド）は 2026-12-19 に完了。残るのはゲート G-2・G-4・G-5・G-6 の確認と、sep_racer バイナリの入手。**Stage G（iPhone 7 iOS 18 手法の N112 適応）は 2026-12-20 に追加。**2026-12-20 夕方までに Stage G の VM 内作業の多くが完了：kernelcache 展開と表示ドライバ確認（2 件有り・2 件無し）、kext 差分（注入 13 件）、kc_tool は非公開と判明、N112 IPSW 取得、dt_add 移植（マージは 2026-12-28 に v3 として完了）、SE 2 リスト、RD17 精査、sepOS 準備、iBoot64Patcher 実適用、runbook 指摘修正。残る VM 内の大きな作業は、kctool のクロスバージョン fixup の未解決ポインタ解消（2026-12-28 の二相化で A 192 件→102 件、B 53 件→42 件まで改善したが、クリーンモードは依然として出力拒否。残り 102/42 件の内訳は dep データに現れないコード 28、整合するアラインなし 44、データ DC 18、ゼロ領域 DATA 12）、Antigravity レビューの再実施（クォータ回復後）。**2026-12-28 に完了した VM 作業：15-files 抽出（108 ファイル、thermalmonitord N112AP ハッシュ `0xec58b0` 再計算＋パッチ再構築）、KPF graft パターンの静的照合 PASS、Cryptex 器の最終確認、15.8.8 署名再確認（signed: True）。**e-apfs／RD17 分割の判断は 2026-12-28 に決定済み（分割＋e-apfs ON、v4 適用済み）。残るのは RD17 分割の実機実行（`bk_files` 事前カウントを含む）。**残る VM 側の小作業：thermal UPO 値の決定、Wi-Fi PlatformConfig の配置決定、Xystem の v4 への再ステージング、sep-firmware の抽出。**** Activation Lock はブート実証と切り分け、実用化は別トラックとする。**
