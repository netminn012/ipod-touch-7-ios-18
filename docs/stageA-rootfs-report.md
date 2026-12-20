# Stage A: IPSW・システム解析レポート (分野1)

対象: iPad 7 (iPad7,11 / J171AP) iPadOS 18.7.12 (22H390)
作業日: 2026-11-30
担当: 分野1サブエージェント

凡例: = 実際にコマンドを実行して確認した事実 / = まだ試せていない事項

---

## 1. ツール導入

- blacktop/ipsw v3.1.754 (Linux x86_64) を GitHub Releases から取得し、
`tools/ipsw-tool/ipsw` に導入した。`ipsw version` の動作を確認済み
(Version: 3.1.754, BuildCommit: 89bc00177203a39cbb5969945216d68a55fc5406)。
- 導入時の注意: tar 展開時に所有権変更エラー (uid 501/gid 50) が出るが、
バイナリ自体は正常に展開され実行できる。
- GitHub API はレート制限 (104.29.200.238) に当たったため、リリース資産は
既知の URL パターンで直接取得した。

## 2. 対象 IPSW の特定

- ipsw.me API (api.ipsw.me/v4/device/iPad7,11) で確認:
- 18.7.12 / 22H390 / **signed: True** (2026-11-30 時点)
- URL: https://updates.cdn-apple.com/2026WinterFCS/97c69315-c496-45a3-9112-dca545d5188f/iPad_10.2_18.7.12_22H390_Restore.ipsw
- ツールの能力確認:
- `ipsw extract --remote --files --ranged` で、DMG を丸ごと落とさず
HTTP Range でファイル単位の抽出が可能 (help 出力で確認)。
- `ipsw fw aea` で AEA1 の鍵取得 (--fcs-key / --key) と復号 (-o) が可能
(help 出力で確認)。FCS 鍵は ipsw 本体に組み込みの鍵データベースを使う設計。

## 3. 障害: リモート抽出が未実施

- `ipsw info --remote <URL>` を実行したが、CDN への HEAD リクエストが
EOF で失敗した (failed to get reader length: Head "...": EOF)。
ログ: logs/ipsw_info_remote.log
- 同コマンドは長時間化し、承認リクエストがタイムアウトしたため、
**再試行は行っていない**。続行には再承認が必要。
- 考えられる原因 (推測の域を出ない):
- Apple CDN が ipsw ツールの HEAD/Range の扱いを拒否した可能性
- VM 側ネットワークの一時的な切断
- 次に試すべき手順 (未実施):
1. `curl -I` で同 URL への HEAD が通るか切り分ける
2. 通るなら `ipsw extract --remote --files --ranged --pattern` で
小さいファイル (SystemVersion.plist) から試す
3. リモートが全滅なら、既存の自作 Range 抽出スクリプト
(scripts/ipsw_partial.py) で.dmg.aea 本体だけを取得し、
`ipsw fw aea` でローカル復号する経路に切り替える
(rootfs dmg.aea は数GB級。ディスク残量 142GB あり収容可能)

## 4. 未実施の調査項目 (Stage A 残作業)

以下はすべて rootfs 復号が前提のため、現時点では:

| 項目 | 状態 |
|---|---|
| rootfs.dmg.aea の AEA 復号 (22H390 の FCS 鍵が ipsw 内蔵DBにあるか) | 未実施 |
| Cryptex.dmg.aea の AEA 復号 | 未実施 |
| jetsam プリセット一覧と iPod9,1 用の有無 / iPad7,5 用の上限値 | 未実施 |
| MobileGestalt の機種定義 (iPod9,1 / iPad7,5) の有無 | 未実施 |
| usr/lib/dyld 内 "cryptex1/current" 文字列の実在 | 未実施 |
| DriverKit dext の Firmware 等、N112 名義ファイルの 18 側配置 | 未実施 |
| SpringBoard / idiom の iPod 向け設定の有無 | 未実施 |
| Cryptex os.dmg からの trustcache / root_hash 抽出 | 未実施 |

## 5. 成果物

- ツール: `tools/ipsw-tool/ipsw` (v3.1.754, 動作確認済み)
- ログ: `logs/ipsw_info_remote.log` (失敗の記録)
- 本レポート: `docs/stageA-rootfs-report.md`
- build/rootfs/ は抽出先として用意したが、現時点で中身は空

## 追記 (2026-11-30 11:36–11:40、メイン担当が継続実施)
- 切り分け結果: CDN への HEAD は curl では正常 (200)。失敗していたのは Python urllib 経由の Range 取得 (IncompleteRead / RemoteDisconnected の連続)。**curl の Range 取得に切り替えたら安定した**。
- Cryptex SystemOS `094-33089-046.dmg.aea` (1,610,612,736 バイト) を curl で全量取得し、`ipsw fw aea` で **AEA 復号に成功** → `build/rootfs/cryptex_dec/094-33089-046.dmg` (3,963,617,280 バイト、`file` 判定: Apple File System (APFS), blocksize 4096)。**22H390 の FCS 鍵は ipsw 内蔵 DB で解決できることが実証された** (Stage A の関門は通過)。
- rootfs 本体 `094-32804-046.dmg.aea` (5,905,580,032 バイト) は curl で取得中 (完了後に同じ手順で復号する)。
- APFS の中身読み出し: この VM には /dev/fuse が無くマウント不可。ipsw の Go 実装 APFS リーダを使う経路 (ローカル IPSW として extract) を使う。

## 追記2 (2026-11-30 12:15–12:35、分野1の完了分)
- rootfs 本体 `094-32804-046.dmg.aea` (5,905,580,032 バイト) の取得と **AEA 復号が完了**: `build/rootfs/rootfs_dec/094-32804-046.dmg` (6,845,104,128 バイト、APFS として妥当)。Cryptex と合わせて **両 dmg の復号が Linux で完結**した。
- APFS の読み出し: `ipsw extract --files` は apfs-fuse (マウント) 前提で、この VM は /dev/fuse の作成自体が禁止されており不可。一方 `ipsw disk apfs` は ipsw 内蔵パーサで **一覧取得が可能** で、構造確認はこれで実施した。ファイル内容の抽出は現 VM では不可 (解除条件: /dev/fuse が使える環境、macOS、または Go 製リーダのビルド環境)。
- **jetsam【実証】**: rootfs の /System/Library/LaunchDaemons にある jetsamproperties は **J171 と J172 の2点のみ**。iPod9,1/N112 用は存在しない → N112 用 jetsam plist の新規作成が rootfs 側の必須作業として確定 (J171 版を土台に 2GB 前提へ調整する設計)。
- **Cryptex 側【実証】**: /System/Library/Caches/com.apple.dyld に dyld_shared_cache_arm64 本体+分割 (.01–.05…) が存在。dyld 本体の `cryptex1/current` 文字列の実在確認はファイル抽出が前提のため未実施 (上記の環境制約)。
- **MobileGestalt【部分確認】**: rootfs の /System/Library/Caches に CacheData ファイルは無く (kernelcaches と factorydata リンクのみ)、機種定義は DSC 内 libMobileGestalt 側とみられる。iPod9,1 定義の有無は抽出環境が整ってからの確認事項。
- 復号済みイメージ2点は build/rootfs/ に保存済みで、抽出環境さえあれば即座に続きができる。

## 追記3 (2026-12-18 10:00–10:15、APFS ファイル抽出経路の確立)

### 抽出経路: 確立した (statically verified)
- 前提の誤りが判明: `ipsw disk apfs` (v3.1.754) は**一覧取得のみ**。ソース
  (`cmd/ipsw/cmd/disk/apfs.go`) を読んで確認: `RunE` は `fs.List(root)` を
  呼ぶだけで、抽出用 `--search`/`--flat` フラグはコメントアウトされ、
  `-o` は誤った viper キー (`disk.hfs.output`) に束縛されて無視される。
  実機でも `-o` 付きで実行し、メタデータ表示のみでファイルが書かれない
  ことを確認した。
- 代替として同パーサ `github.com/blacktop/go-apfs` v1.0.37 の `APFS.Copy`
  (decmpfs 展開対応: LZVN/LZFSE/ZLIB) を使う最小 Go プログラム
  `tools/apfs-extract/` を新規作成。Go 1.27.5 は公式 prebuilt tarball を
  `tools/go/` に展開 (sha256 `174b28ea…ff91`、go.dev の manifest と照合済み)。
  ビルドは低メモリ対応 (`GOMAXPROCS=1 GOFLAGS=-p=1 CGO_ENABLED=1`、
  lzfse-cgo のため CGO 必須、約40秒、バイナリ約3.5MB)。
  libfsapfs 経路は不要になったため未実施。
- 同ツールに `-list` / `-tree` / `-walk [-match]` も実装。`-walk` は
  `apfs.OpenReader` による全量再帰走査 (固定サイズキャッシュでメモリ有界)。
  全量ウォーク: rootfs 384,466 パス (`logs/rootfs-walk.txt`, 41MB)、
  Cryptex 2,899 パス (`logs/cryptex-walk.txt`)。詳細は
  `tools/apfs-extract/README.md`。
- 抽出は `APFS.Copy` が書込サイズを期待値と照合するため、破損抽出は
  エラーになる。抽出物はすべて `build/rootfs/extracted/` 配下 (新規)。

### 抽出物と分析結果
| 項目 | 場所 (抽出先) | 結果 | 状態 |
|---|---|---|---|
| jetsam J171 全文 | `extracted/com.apple.jetsamproperties.J171.plist/` (121,469 B、plist として parse 可) | Version4、11セクション。System Override Global: UserReclaimableLimit 65 / KernelHighWaterMark 82 / DarkBootSystemUIHardLimit 150。プロセス別制限は Override 側に `ActiveSoftMemoryLimit` / `InactiveHardMemoryLimit` (MB) 形式 (例: wifid 17/11、CommCenter 36/20、WebKit.GPU 300、localspeechrecognition 300)。backboardd は -1 (無制限)。**SpringBoard 自体の明示エントリは無し** (既定値にフォールバック) | analysed |
| jetsam J172 全文 | `extracted/com.apple.jetsamproperties.J172.plist/` (121,469 B) | **J171 と内容完全一致** (`plistlib` 比較で等価)。J171/J172 は同一 jetsam | analysed |
| jetsam 全一覧 | `extracted/LaunchDaemons/` (558ファイル) | jetsamproperties は J171・J172 の2点のみ。iPod9,1/N112 用は存在しない (追記2の結論を再確認)。N112 用は J171 を土台に新規作成が必要 | analysed |
| usr/lib/dyld | `extracted/dyld/dyld` (968KB、Mach-O arm64、magic `cf fa ed fe`) | **`"cryptex1/current"` 文字列が実在** (strings 行 2430)。他に `cryptex1 sniff` / `detecting cryptex1 directory` / `failed to stat cryptex1 canary` / `__cryptex1_sniff_payload_check` 等。dyld 自体が cryptex1 を嗅ぎ分ける実装を持つ | statically verified |
| dyld_shared_cache | `extracted/com.apple.dyld/` (4.5GB、分割 .01–.60 + `.33.dylddata` / `.35.dyldlinkedit` / `.58.dylddata` / `.60.dyldlinkedit` + `.symbols` 828MB + `.atlas`。先頭 magic `dyld_v1   arm64`) | `ipsw dyld str` で `"iPod9,1"` は 5イメージに存在: SiriCrossDeviceArbitrationFeedback / AppleCV3DMOVKit / ProductKit / Sharing / AirPlaySupport (機能対応リスト的な出現)。`"N112"` は AVConference / AppleCV3D / AppleCV3DMOVKit (+ Sharing の `"N112ish"`)、`"J171"`/`"J171-J172"` は AppleCV3D / AVFCapture / CoreMedia / SpringBoardHome。`"iPad7,11"` は AVConference / AssistantServices / ProductKit | analysed |
| libMobileGestalt | `extracted/dsc-dylibs/libMobileGestalt.dylib` (1,139,536 B、Mach-O arm64、`ipsw dyld extract /usr/lib/libMobileGestalt.dylib` で DSC から抽出。なお `ipsw dyld extract libMobileGestalt` の短名指定は "not found" になるのでフルパス指定が必要) | **iPod9,1 / N112 / iPad7,1x の文字列は一切無し** (strings 全 6,894 行中に iPhone/iPad/iPod のモデル文字列が 0件)。MG 質問キー (`kMGQ*`、`MGCopyAnswer`) は含む。機種別定義はこの dylib 内の文字列テーブルには無く、DeviceTree / gestalt キャッシュ等、別経路にあるとみられる。`/usr/lib/libMobileGestalt.dylib` という実ファイルは rootfs・Cryptex のどちらにも存在しない (DSC 内のみ) | analysed |
| DriverKit dext Firmware | `extracted/com.apple.DriverKit-AppleBCMWLAN.dext/` (7.7MB) | Firmware は `/System/Library/DriverExtensions/com.apple.DriverKit-AppleBCMWLAN.dext/Firmware/C-4355__s-C1/` (ruddera/rudderb(-NA/-R) の `.trx` / `.clmb` / `.txcb` + `.txt`、BCM4355 系)。他に `/System/DriverKit/.../AppleWiFiFirmwareDriverkit.framework/` (Info.plist のみ、8KB) も抽出済み。Info.plist の IOKitPersonalities は PCI / wifibus マッチで、ボードIDによるゲートは無し。**ファイル名に "N112" を含むものは rootfs・Cryptex 全量走査で 0件** | analysed |
| SpringBoard / idiom | `extracted/SpringBoard.app/` (2.8MB、バイナリ含む) | 場所は rootfs の `/System/Library/CoreServices/SpringBoard.app` (Cryptex 側に SpringBoard 関連パスは 0件)。Info.plist: `UIDeviceFamily [1, 2]` (iPhone+iPad 両対応)、`UIRequiredDeviceCapabilities [arm64]`、MinimumOSVersion 18.7。idiom は plist ではなく実行時判定とみられる (バイナリ内に iPod/idiom のリテラル文字列は見つからず)。`DefaultIconState.plist` (iPhone) と `DefaultIconState~ipad.plist` は別物: iPhone 側ドックは Phone/Safari/Messages/Music、iPad 側は 7項目で Phone 無し・DocumentsApp 有り。`com.apple.springboard-cloud-users.defaults` は SBMedusaEnabled=true 等 (iPad 向け既定値)。`com.apple.springboard.*` の実ファイルは上記 2点のみ | analysed |
| Cryptex 全体像 | `logs/cryptex-walk.txt` | Cryptex os.dmg は 2,899 パスしかなく、実質 DSC + 少量。Firmware / SpringBoard / jetsam / libMobileGestalt の実ファイルは Cryptex 側に存在しない | analysed |

### N112 移植への含意 (分析、未実証)
- jetsam は J171 を土台に N112 (2GB) 用を新規作成する方針で変わらず。
  ただし J171/J172 が同一内容だったため、土台はどちらでも同じ。
- dyld の cryptex1 対応は 18.7.12 の dyld 自体に組み込み済みで、別途の
  dyld パッチは不要とみられる (実機での動作確認は別途必要)。
- libMobileGestalt に iPod9,1 の定義が無いことは、N112 対応がこの dylib
  の差し替えでは済まず、DeviceTree 側の `product-name` / `compatible` 等
  と組み合わせた検討が必要なことを示唆する。未確認事項であり、断定しない。
- WiFi: iPad 7 の dext は BCM4355 系ファームウェア。N112 (iPod touch 7)
  の WiFi チップが同一かは本タスクでは未確認 (docs 内にも記載なし)。
  dext がそのまま使えるかは要実機確認。

### 残作業
- `ipsw dyld extract --all` 等での DSC 全量展開は未実施 (必要に応じて)。
- trustcache / root_hash の Cryptex からの抽出 (追記2からの残件) は未着手。
- 上記すべて静的解析のみ。実機への接続・書き込みは行っていない。
- 注意: `~/MEMORY.md` によれば 2026-12-18 夕に方針が rootfull palera1n
  fakefs による実機ルートに決まったが、本タスクは VM 内静的抽出のみで、
  その方針変更に伴う実機作業は含まない。

## 追記4 (2026-12-18 19:10、親担当)
- N112 用 jetsam plist を新規作成した：`build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist`。
  土台は本報告の追記3で抽出した J171 版（J171/J172 はパース後内容が完全一致）。
  MB 単位のプロセス別上限を 2/3 倍（3GB→2GB の RAM 比）にスケールし、四捨五入・最小 1。
  割合値（UserReclaimableLimit 65、KernelHighWaterMark 82）、AddressLimit、-1（無制限）は不変。
  エントリの追加・削除なし。生成スクリプト `scripts/make_n112_jetsam.py` で再現可能。
  検証：構造は J171 と完全一致、スポットチェック合格（wifid 17→11、WebKit.GPU 300→200 等）。
  詳細は `docs/jetsam-n112-report.md`。実機での受理とチューニングは needs-device-verification。
- dyld の `cryptex1/current` 文字列は実在と確認済み（静的検証済み）。libMobileGestalt 内に
  iPod9,1 / N112 の機種定義は無し（DeviceTree 等の別経路とみられる）。
  DriverKit dext（BCM4355 系 Firmware）は抽出済みだが、N112 の WiFi チップとの同一性は未確認。
  「N112」をファイル名に含むものは両イメージ全量走査で 0件。

## 追記5 (2026-12-18 19:47–20:05、Stage F: Cryptex trustcache / root_hash の抽出)

### 結論 (statically verified)
- **Cryptex イメージ内に trustcache / root_hash ファイルは存在しない。**
  System Cryptex (`build/rootfs/cryptex_dec/094-33089-046.dmg`、2,899 パス) と
  App Cryptex (`data/cryptex/ipsw_18.7.12/094-32850-046.dmg`、1,254 パス) の
  全量走査で、ファイル名に `trustcache` / `root_hash` / `trust` / `hash` を
  含むものは 0件。rootfs イメージ (`build/rootfs/rootfs_dec/094-32804-046.dmg`、
  384,466 パス) 内にも同名ファイルは 0件。
- したがって「Cryptex イメージ内のセット」は空集合であり、イメージ内セットと
  IPSW 抽出済みセットの同一性比較は**比較対象が存在しないため不成立**。
  設計 (`docs/cryptex-design.md` §4.2 (3)) が必要とするのは IPSW の
  `Firmware/` 内 sidecar 4点 (`data/cryptex/ipsw_18.7.12/` に保存済み) のみであり、
  これが唯一のセットである。イメージ内からの抽出物は 0件のため、
  `build/rootfs/extracted/` への新規配置は無し。既存抽出物は untouched。
- これは構造上も想定通り: root_hash は APFS ハッシュツリーの頂点ハッシュ
  (イメージの封印そのもの) であり、イメージ内部のファイルとして格納される
  ものではない。trustcache も Cryptex に対しては IPSW の sidecar IM4P として
  外付けされる設計である。

### 検証コマンド (statically verified)
- 既存ウォークログの grep: `grep -i -E "trustcache|root_hash" logs/cryptex-walk.txt`
  → 0件。同様に `logs/rootfs-walk.txt` → 0件。
- ツールによる独立再確認 (`tools/apfs-extract/apfs-extract -walk -match`、
  大文字小文字を区別しない部分一致):
  - System Cryptex: `-match trustcache` / `root_hash` / `trust` / `hash` → すべて 0件
  - App Cryptex: `-match trustcache` / `root_hash` → 0件 (全量 `-walk` は 1,254 パス)
  - rootfs: `-match trustcache` / `root_hash` / `StaticTrustCache` → すべて 0件

### IPSW sidecar 4点の台帳 (statically verified)
`data/cryptex/ipsw_18.7.12/`。全点 DER 形式の IM4P として完全パース可
(消費バイト数 = ファイルサイズ、余り無し)。`file` 判定は全点 `data`。

| ファイル (IPSW 内パス) | サイズ | SHA-256 | IM4P type / ver | ペイロード |
|---|---|---|---|---|
| `094-33089-046.dmg.aea.trustcache` (Cryptex1,SystemTrustCache) | 2,183 B | `ad5caadacc557a291d3e7b2f6e22e283b988cb4da174cb5e98b36fb7ea8a9ec4` | `trcs` / `1` | 2,160 B。trustcache version=2 (LE uint32 先頭) |
| `094-33089-046.dmg.aea.root_hash` (Cryptex1,SystemVolume) | 229 B | `b20c9a78f1a61d80ac247bdb4312c001cf8eee82edb81d0b9476413f32a1113b` | `cssy` / `0` | 208 B。ヘッダ (2,0,1,32) + 32 B ハッシュ + ゼロ埋め |
| `094-32850-046.dmg.trustcache` (Cryptex1,AppTrustCache) | 767 B | `413712e18fcce810dc0888db6ee2b2118dda4e05f84b79185fc042ff13483460` | `trca` / `1` | 744 B。trustcache version=2 |
| `094-32850-046.dmg.root_hash` (Cryptex1,AppVolume) | 229 B | `4aae947768df1a75341b68a31beda297fa7240e5de86daa538d9ac95034b2fc1` | `casy` / `0` | 208 B。ヘッダ (2,0,1,32) + 32 B ハッシュ + ゼロ埋め |

- root_hash の 32 B ハッシュ値 (ペイロード offset 16):
  - System: `a57acb60bed57a76e092d388e0cd0b9693fbd05bb906ceebaf443ccf5e719a65`
  - App: `b628660be092caeb6a2547df6a589008ea065f541367611e85039d15dd40eb9f`
  - いずれもペイロード offset 48 以降は全ゼロ (非ゼロバイト 0)。
- **設計書の記載訂正**: `docs/cryptex-design.md` §2 は trustcache の
  FourCC を `'trtc'`、System root_hash を `'csyy'` 相当と記すが、実物は
  それぞれ `'trcs'`、`'cssy'` である (App の `'trca'` / `'casy'` は設計書通り)。
  設計書側の修正は本追記の所管外のため、ここに記録するのみとする。
- dryrun 容器 (`data/cryptex/dryrun_container/cryptex1/currend/`) 内の
  `os.dmg.root_hash` / `os.dmg.trustcache` / `app.dmg.root_hash` /
  `app.dmg.trustcache` / `app.dmg` は上記 IPSW 原本と SHA-256 が完全一致
  (コピーであり別セットではない)。

### trustcache エントリ形式について (analysed — パースは未確定)
- ペイロード先頭の version=2 は両ファイルで確認済み。ただしエントリの
  1件あたりのバイト数はサイズ割り算だけでは定まらない:
  System は 22 B × 98 件で割り切れ、App は 20 B × 37 件で割り切れるが、
  両者は互いに矛盾する。エントリ先頭バイトが `0x02` になる規則性も
  stride 解析 (18–33 B、全 phase) で見つからなかった。
- 結論: **合わないパースを無理に当てはめない**。IM4P 容器と version=2
  までが確認済みの範囲であり、エントリ構造の確定は残件とする。
  確定には img4tool 等の既存 trustcache パーサとの照合が必要。
  なおエントリ数 98 / 37 が何を数えているか (DSC 内イメージの cdhash 数
  との対応等) も未確認。

### rootfs イメージ内の対応物 (analysed)
- rootfs イメージ内に `trustcache` / `root_hash` という名のファイルは無し
  (上記の通り 0件)。`/System/Library/Caches/com.apple.kernelcaches` は
  ディレクトリとして存在するが、中に trustcache ファイルは無い。
- rootfs 系の sidecar は Cryptex 系とは別系統で、BuildManifest 上は
  `StaticTrustCache` = `Firmware/094-32804-046.dmg.aea.trustcache`、
  `SystemVolume` = `Firmware/094-32804-046.dmg.aea.root_hash`、
  `Ap,SystemVolumeCanonicalMetadata` = `Firmware/094-32804-046.dmg.aea.mtree`
  (logs/cryptex_manifest_probe.log)。これら 3点はワークスペース内に未抽出
  (find で確認済み)。本タスクの所管は Cryptex 側のため、rootfs 系 sidecar の
  抽出は行っていない。

### BLOCKERS §1 の器設計の問いに対する進展 (analysed)
- BLOCKERS §1 設計案3「root_hash / trustcache の生成: 18 の cryptex dmg
  自身から生成できる」は、本追記の結果により**生成は不要と確定**した:
  18.7.12 本来の sidecar が IPSW に実在し、設計 §4.2 (3) がそれをそのまま
  使う方針であり、イメージ内からの生成・抽出という経路自体が存在しない。
  部品レベルでは sidecar 4点は固まった (statically verified)。
- 残る問い (設計 §6 と対応):
  1. IPSW の生 IM4P sidecar が、個人化済み IMG4 の代わりに受理されるか
     (設計 §6-2)。→ needs-device-verification。
  2. sidecar の root_hash が復号済み dmg の APFS ハッシュツリーと実際に
     一致するかの静的照合。→ 未実施。APFS の封印ルートハッシュを算出する
     ツール (macOS の apfs.util 相当、またはスナップショットメタデータの
     パース) が VM 内に無いため。KPF graft パッチが検証を無効化する前提
     (設計 §4.3) では必須ではないが、整合確認としては価値がある。
  3. trustcache エントリ形式の確定 (上記)。→ analysed のまま残件。
  4. apticket の調達と dyld / cryptexd 側の検証有無 (設計 §6-1)。
     → 実機工程のため未着手、needs-device-verification。

### 残作業
- trustcache エントリ形式の確定 (既存パーサとの照合)。
- root_hash と復号済み dmg の APFS ハッシュツリーとの静的照合 (ツール要)。
- rootfs 系 sidecar 3点 (StaticTrustCache / SystemVolume / .mtree) の抽出は
  本タスクの所管外。必要になれば別途。
- 上記すべて静的解析のみ。実機への接続・書き込みは行っていない。

## 追記6 (2026-12-20、trustcache エントリ形式の確定 — 追記5の残件を解決)

### 結論 (statically verified)
- **エントリ形式は確定した。** Linus Henze の iOS 16 Launch Constraints 解説
  （gist `LinusHenze/4cd5d7ef057a144cda7234e2c247c056`）にある
  `Version2TrustCache` / `Version2TrustCacheEntry` と完全一致し、実物バイナリ
  との照合でも検証済み。
- ヘッダ (24 B): `version` u32 LE (= 2) + `uuid[16]` + `entry_count` u32 LE
  (offset 20)。count は両ファイルでエントリ数と一致 (89 / 30)。
- エントリ (24 B): `cdhash[20]` + u8 `hash_type` (= 2) + u8 `flags` +
  u8 `constraint_category` + u8 `reserved0`。
  - 旧表記 (Henze の gist) では `cdhash[20]` + `hash_type` u16 LE +
    `category` u16 LE と書かれていたが、これは誤りである。正しい構造は
    4×u8 で、u16 分割は byte 21 (`flags`) と byte 23 (`reserved0`) を
    隠してしまう。本データでは `flags` と `reserved0` は全 119 エントリで
    0 のため、両表記は数値的に一致する（`hash_type` u16 = 2、
    `category` u16 = `constraint_category` の値）。数値の一致は偶然ではなく、
    flags/reserved0 が 0 であることの帰結であり、構造の正しさを u16 側が
    証明するものではない。flags が非 0 の場合、u16 読みでは `hash_type` が
    誤読される（例：flags=1 → 0x0102 = 258）。
- **cdhash の定義: SHA-256(CodeDirectory blob) の先頭 20 バイト。**
  CodeDirectory の `hashType` = 2 (SHA-256) に対応し、trustcache の
  `hash_type` = 2 はこれと一致する。SHA-1 ではない。
- `constraint_category` (Launch Constraint カテゴリ、Henze 解説による):
  - 0: No Constraints
  - 1: Self: `(on-authorized-authapfs-volume || on-system-volume) &&
    launch-type == 1 && validation-category == 1`; Parent: `is-init-proc`
    (launchd 起動のシステムサービス)
  - 2: Self: `on-authorized-authapfs-volume || on-system-volume`
  - 3: Self: `(on-authorized-authapfs-volume || on-system-volume) &&
    (launch-type == 0 || launch-type == 1) && validation-category == 1`
  - 4: Self: 3 と同じ; Parent: `(on-system-volume &&
    signing-identifier == "com.apple.mbfloagent" &&
    validation-category == 1) || is-init-proc`
  - 5: Self: `validation-category == 1`; Parent: 4 と同じ
  - 6, 7: gist 参照 (本データには出現しない)
- 分布: System (89 件): constraint_category 0 ×70、5 ×7、2 ×6、4 ×5、1 ×1。
  App (30 件): constraint_category 1 ×16、2 ×14。

### 検証方法と結果 (statically verified)
- パーサ `scripts/parse_trustcache.py`: IM4P 容器 (DER) をパースし、
  version / uuid / count / エントリを抽出。両ファイルとも
  `24 + 24 × count = ペイロード長` が完全一致し、count フィールドが
  エントリ数と一致する。
  - 注意: IM4P の version は INTEGER ではなく IA5String `"1"` として
    符号化されている (当初パーサは 0x31 = 49 と誤読した)。追記5 の台帳の
    ver=1 と一致。
  - 注意: ヘッダの count は offset 20 (uuid の後)。offset 4 は uuid の
    先頭であり count ではない (当初パーサはここを誤読した)。
  - 旧仮説の否定: 20 B / 22 B ストライドでは両ファイルを同一形式で
    割り切れない (System は 22 B × 98、App は 20 B × 37 と互いに矛盾)。
    24 B ストライドのみが両ファイルを同一形式で割り切る。
- 照合スクリプト `scripts/cdhash_check.py`: Mach-O の LC_CODE_SIGNATURE →
  superblob → CodeDirectory を抽出し、SHA-1(CD) と SHA-256(CD)[:20] の
  両候補を trustcache エントリと比較する。
  - 作業中のバグ: CSMAGIC_EMBEDDED_SIGNATURE を `0xFADF1CC0` と誤記
    (正しくは `0xFADE0CC0`)。修正後に照合成功。
  - App Cryptex: 抽出先 `build/scratch/app-cryptex/` (APFS 抽出、1,104 ファイル)。
    Mach-O 15 ファイル (全て fat、arm64 + arm64e の 2 スライス)。
    **30/30 エントリが一致、15/15 バイナリが一致**。一致方法は全て
    SHA-256(CD)[:20]、スロットは全て primary CodeDirectory (slot 0)、
    CodeDirectory の hashType は全て 2。
  - System Cryptex: サンプル抽出 `build/scratch/sys-cryptex-sample/`
    (AccessibilityBundles / Accounts / ExtensionKit / DigitalSeparation)。
    Mach-O 6 ファイル。**6/6 が SHA-256(CD)[:20] で一致**。
    89 エントリ中、残り 83 件の対応バイナリは未照合
    (System Cryptex 全量の抽出・照合は未実施)。
  - 結論: 両 trustcache の cdhash は「SHA-256(CodeDirectory) の先頭 20 バイト」
    で確定。SHA-1 候補は 0 件。
- エントリ全表: `logs/trustcache-entries.txt` (119 件、cdhash + hash_type +
  flags + constraint_category + reserved0)。
- System trustcache の 89 件が何をカバーするか: App 側と同様、System Cryptex 内の
  standalone Mach-O バイナリ (DSC 外) が対応物とみられる。サンプル 6/6 が
  standalone バイナリで一致し、抽出済み DSC 由来の dylib (libMobileGestalt) や
  dyld は一致しなかった。DSC イメージ側の照合は未実施のため「みられる」と留める。

### 含意
- 追記5 の残件「entry format still undetermined」は**解決した**。
- Xystem 設計への含意: Cryptex 器の sidecar は実物のまま使える。エントリの
  constraint_category は AMFI の起動制約であり、KPF graft パッチが検証を無効化する前提
  では運用上の変更は不要。ただし constraint_category 1 のバイナリ
  (launchd 起動のシステムサービス) は、18 側で launchd から起動される際の
  親制約 (is-init-proc) が働く点に注意 (実機検証時に意識すること)。
- 注意: /tmp は 512 MB tmpfs で、System Cryptex の /System/Library/Caches
  (DSC) 抽出で満杯になった。大きな抽出は `build/scratch/` を使うこと。

### 残作業 (追記6時点)
- System trustcache 残り 83 エントリの対応バイナリ照合
  (System Cryptex 全量抽出＋cdhash 照合)。形式の確定には不要だが、
  台帳の完全性のため。
- root_hash と復号済み dmg の APFS ハッシュツリーとの静的照合
  (追記5 からの残件、ツール要)。
- 上記すべて静的解析のみ。実機への接続・書き込みは行っていない。

## 追記7 (2026-12-20、trustcache エントリ定義の訂正 — Antigravity レビュー指摘)

- 追記6 はエントリ後半 4 バイトを `hash_type` u16 + `category` u16 と
  記載していたが、正しい構造は **u8 `hash_type` + u8 `flags` + u8
  `constraint_category` + u8 `reserved0`** である。追記6 の該当箇所を
  訂正済み。カテゴリ値そのもの（分布・意味）は変わらない。
- 実データによる照合（2026-12-20、両 trustcache・全 119 エントリ）：
  byte 20 (`hash_type`) は全件 2、byte 21 (`flags`) は全件 0、byte 23
  (`reserved0`) は全件 0、byte 22 (`constraint_category`) の分布は
  System {0:70, 1:1, 2:6, 4:5, 5:7}、App {1:16, 2:14} で追記6 の
  分布と一致。u16 読みと 4×u8 読みが数値的に一致するのは flags /
  reserved0 が 0 だからであり、構造の区別は実データだけでは付かない。
  訂正の根拠は構造定義そのもの（4×u8 が正しいエントリ構造）である。
- 修正したもの：`scripts/parse_trustcache.py`（docstring とパースを
  4×u8 化し、`constraint_category` / `reserved0` の分布を表示。修正後の
  実測で上記の分布を確認。`scripts/cdhash_check.py` は従来から 5 要素
  タプルで 4×u8 として扱っており、照合結果 30/30・6/6 に変化なし。
  表示ラベル `cat=` / `res=` を `constraint_category=` /
  `reserved0=` に改めた）、`logs/trustcache-entries.txt`（全表を
  5 列で再生成。値は不変）、`docs/PRE_DEVICE_READINESS.md` の台帳記述。
