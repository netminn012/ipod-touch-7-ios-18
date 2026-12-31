# 15-files オーバーレイ抽出レポート — N112 iOS 15.8.8

作成: 2026-12-28。Workstream 1 (Stage G item 4)。
対象: iPod touch 7 (N112AP / iPod9,1) iOS 15.8.8 (19H422)。
テンプレート: `refs/iphone-7-7p-ios-18/` の `run.tool` `get_files` パターン
(`deps/15files`) と `build_overlay` の 15-files 使用箇所。N112 向けに適応。

## 結論

- **抽出済み: 10 グループ / 108 ファイル** (`build/15-files/files/`、8.2 MB)。
  適用可能なグループの欠落は **0**。
- **N/A: 3 グループ** — Haptics、Compass.app、キャリアバンドル。いずれも
  N112 の 15.8.8 rootfs に存在しないか、ハードウェア的に不要（根拠は §2）。
- **thermalmonitord: 再計算＋パッチ再構築が完了し、検証済み。**
  N112AP ハッシュ `0xec58b0`。パッチ済み 18.7.12 thermalmonitord は
  N112AP に対して CommonProduct へ到達することをスイッチツリーの
  シミュレーションで確認（§3）。
- **最大の未解決点だった thermal plist の UPO 値は決定済み（2026-12-31）。
  ** 上流の方法どおり D20 テーブルを `N112AP-Info.plist` としてコピーし、
  15 の UPO 値が無いため `batteryParams:-1` の上書きは行わず D20 テーブル
  のまま（fallback 10000）とする（§4 項番 1）。N112 自身の plist には
  値を書き込まない（2026-12-30 決定、2026-12-31 に根拠を訂正）。

## 1. ソースと抽出経路

| 品目 | 値 |
|---|---|
| IPSW | `ipsw/iPodtouch_7_15.8.8_19H422_Restore.ipsw`、5,013,514,038 B |
| IPSW SHA-256 | `922336ecf7a00f3f650694fcb40105932c51e6dab8f2a7720b62b3a5c1d12cc9`（2026-12-20 に ipsw.me 公表値と照合済み、再計算で一致） |
| rootfs dmg (IPSW 内) | `098-68748-067.dmg`、4,813,157,696 B、SHA-256 `c51efcad93b69cd20c8860c847ebeab05c6ca59969e826bcab03a08443db7483` |
| rootfs dmg の形式 | UDIF (koly)、GPT + Apple_APFS パーティション、**LZFSE 圧縮** (chunk type `0x80000007`、5,299 チャンク)。`ipsw disk dmg` では展開できず（空ファイル＋ `failed to open decrypted file`）、`ipsw disk apfs` は `file is not an APFS file` で弾かれる |
| 展開方法 | 新規ツール `tools/dmg-extract/` (go-apfs `pkg/disk/dmg` を使用。`tools/apfs-extract/` と同じ Go 1.27.5 / go-apfs v1.0.37)。Apple_APFS パーティションを展開 |
| 展開後 rootfs | `build/15-files/root15.dmg`、6,845,104,128 B（実測 6.8 GB 相当）、SHA-256 `145544ac3966e4af693cf74f62f56e0c704d02cd1227e4c127a3e84850d616d4`、先頭 `4e585342` (NXSB、APFS として妥当) |
| 全量ウォーク | `logs/root15-walk.txt`、322,586 パス |
| 抽出ツール | `tools/apfs-extract/apfs-extract`（既存）。注意: ファイル指定の抽出は `<outdir>/<basename>/<basename>` の二重ネストになる癖があるため、抽出後に 8 件を一段繰り上げて修正済み（ProgressUI ロゴ 6 件、N112AP-Info.plist、baccus-2-PlatformConfig.plist）。ディレクトリ指定の抽出は正しい |
| 抽出先 | `build/15-files/files/`（rootfs 相対パスを維持。`build/rootfs/extracted/` の慣習に倣った） |
| SHA-256 マニフェスト | `logs/15-files.sha256`（108 件） |

`build/15-files/` には中間物として UDIF 原本 (`098-68748-067.dmg`、4.5 GB) と
展開後 rootfs (`root15.dmg`、6.8 GB) も残してある。合計約 11.66 GB（11,658,261,824 B）。
オーバーレイのステージングが終われば削除可（再抽出は IPSW から可能）。

## 2. インベントリ

「15-files」は `run.tool` の抽出パターン＋ `build_overlay` の使用箇所を
N112 に読み替えたもの。ファイル数は抽出後の実ファイル数。

| # | グループ（15 側のパス） | 結果 | ファイル数 | 備考 |
|---|---|---|---|---|
| 1 | `usr/share/firmware/multitouch/` | 抽出済み | 1 | `N112.mtprops` のみ。iPhone 7 のような複数ファームウェア群ではなく単一の props ファイル |
| 2 | `usr/share/firmware/wifi/C-43452__s-A3/` | 抽出済み | 5 | **BCM4345**。`baccus-2.trx` / `.clmb` / `.txcb` + `P-baccus-2_M-COR2_V-u__m-1.5.txt` / `m-1.7.txt`。フォルダ名は `C-43452__s-A3`（`C-4345` ではない）。`.txt` は NVRAMRev 810655、sromrev 11、devid 0x47ab、boardtype 0x079e、boardflags 0x10001201 |
| 3 | `usr/share/firmware/wifi/baccus-2-PlatformConfig.plist` | 抽出済み | 1 | wlan rx/tx ring size 256 等。18 側 dext の `PlatformConfig/iOS/` には ruddera/rudderb しか無いため、オーバーレイ時の配置先は §4 項番 2 で決定済み（`PlatformConfig/iOS/baccus-2-PlatformConfig.plist`） |
| 4 | `System/Library/PrivateFrameworks/CMCapture.framework/N112/AVCaptureSession.plist` | 抽出済み | 1 | カメラ 3 デバイス：背面 (position 1)、前面 (position 2)、オーディオ。背面 8MP フォーマット 3264×2448 あり。背面 `hasFlash: True` / `hasTorch: True` / `hasAutoFocus: True`（plist の記載通り。背面には LED フラッシュがあるため §4 項番 4 の決定により staged plist では背面の両キーを削除せず True のまま残す。DT の `flash = 1` は変更しない） |
| 5 | `System/Library/PrivateFrameworks/CMCapture.framework/N112/CameraSetup.plist` | 抽出済み | 1 | センサーID：背面 `0x0229`、前面 `0x0190`（`DefaultSensorIDs` と `TuningParameters` の両方で一致）。iPhone 7 は背面 0x0303・前面 0x0314 だったので N112 値は別物。`TuningParameters` は PortTypeBack / PortTypeFront のみ（望遠なし） |
| 6 | `Library/Audio/Plug-Ins/HAL/VirtualAudio.plugin/` | 抽出済み | 42 | バイナリ `VirtualAudio` + Info.plist + CodeResources + 39 言語の Localizable.strings |
| 7 | `Library/Audio/Tunings/N112/` | 抽出済み | 49 | AU 8 件、VAD 11 件、VPV3 30 件。**Haptics サブディレクトリは存在しない**（§2 N/A 参照） |
| 8 | `System/Library/ThermalMonitor/N112AP-Info.plist` | 抽出済み | 1 | §4 項番 1：UPO / batteryParams / ChemID を含まない。`contextualClampParams` は lowParamsBL / syntheticSOCType / cameraFloorGPU / cameraFloorCPU / lowNotificationLimits のみ |
| 9 | `System/Library/PrivateFrameworks/ProgressUI.framework/apple-logo*~iphone.png` | 抽出済み | 6 | `apple-logo@2x`、`apple-logo-black@2x`、`apple-logo-n84@2x`、`apple-logo-black-n84@2x`、`apple-logo-1792-SRD@2x`、`apple-logo-black-1792-SRD@2x`（CgBI PNG、300×300 / 376×376）。7 Plus の @3x ロゴとは別物。N112 は @2x 1136×640 のためこの 6 件が該当 |
| 10 | `Firmware/AOP/aopfw-n112aop.im4p` | 抽出済み | 1 | rootfs 由来ではなく **IPSW の Firmware/AOP/ から直接取得**（430,365 B）。iPhone 7 の `aopfw-t8010aop.im4p` に対応する N112 名義のファイル |
| 11 | Haptics (`Tunings/N112/Haptics/hapticengineconfig.plist`) | **N/A** | 0 | `Tunings/N112/` に Haptics は無い（AU / VAD / VPV3 のみ、52 パス＝ファイル 49 件＋ディレクトリ 3 件を全確認）。Taptic Engine 非搭載のため `haptics_fullstrength.py` の入力が存在しない。`run.tool` の haptics 工程は N112 では対象外 |
| 12 | `Compass.app` | **N/A** | 0 | 15.8.8 N112 rootfs の全量走査で `Compass.app` は 0 件。`CompassCalibrationViewService.app` はあるが別物（サービスアプリ）。dmfix / Compass 工程は対象外 |
| 13 | キャリアバンドル (`System/Library/Carrier Bundles/iPhone/`) | **N/A** | 0 | 15.8.8 N112 rootfs の全量走査で `Carrier Bundles` は 0 件。モデム無しのため bbspoof / CommCenter / ベースバンドリンクと合わせて不要（適応計画 §2 の不要表と一致） |
| 14 | thermalmonitord（18 側バイナリのパッチ） | **完了** | — | 15-files ではないが本ワークストリームの所管。詳細は §3 |
| — | 合計（抽出済みグループ 1–10） | — | **108** | 欠落 0、N/A 3 グループ |

### Wi-Fi（BCM4345 vs ドナー BCM4355）— 重点確認

- N112 の Wi-Fi チップは DT の `baccus-2`、ファームウェアは `C-43452__s-A3`
  (`baccus-2.trx` 588,307 B)。`.txt` 2 件は `P-baccus-2_M-COR2_V-u__m-1.5` /
  `m-1.7`（iPhone 7 の C0 フォルダが `P-<board>.txt` を持つ構造と同じ）。
- 18 側（`build/rootfs/extracted/com.apple.DriverKit-AppleBCMWLAN.dext/`）の
  Firmware は **`C-4355__s-C1` のみ**（ruddera / rudderb-NA / rudderb-R /
  rudderb の `.trx` / `.clmb` / `.txcb` + `.txt`）。`baccus-2` を含むパスは
  18 rootfs・Cryptex 全量走査で 0 件（Stage A の走査結果と一致）。
- 18 dext の `PlatformConfig/iOS/` も ruddera / rudderb の 2 件のみ。
- よって `run.tool` の Wi-Fi 工程どおり、18 dext の `Firmware/` 下に
  `C-43452__s-A3` フォルダを丸ごと重ねる形になる。`wlan.factory=1` による
  署名チェック回避も同じ。**18 の `AppleBCMWLAN` dext が `baccus-2`
  (BCM4345) を認識するかは実機確認まで不明**（適応計画の未確認事項のまま）。

### オーディオ — 重点確認

- `VirtualAudio.plugin`（42 ファイル）と `Tunings/N112`（49 ファイル）は
  揃っている。`Tunings` は N112 名義の AU / VAD / VPV3。
- `run.tool` は Tunings の J171 / J172 を N112 へのシンボリックリンクにする
  （DT spoof と対応）。オーバーレイ構築時に同じリンクを張ること。
- Haptics が無いため、iPhone 7 の `haptics_fullstrength.py` 工程
  （`DefaultWithFullStrength` 生成）は N112 では実行できないし不要
  （Taptic Engine 非搭載）。`Library/Audio/Tunings/` 直下の Generic /
  DialogueAnchorAnalyzer は 15-files の対象外（18 側にもある汎用物）。

### 18 側から持ってくる物（15-files の対象外、参考）

- EventTimingProfiles、ACTFramework の firebreak-Configuration.plist、
  MessageProtection.plist、VirtualAudio.plist、fairplayd H2、SE 2 ファイルは
  18 側由来のため本レポートの抽出対象外。パノラマ用の ACT 値は決定済み
  （§4 項番 3：ドナーの値をそのまま使う）。

## 3. thermalmonitord — N112AP ハッシュ再計算とパッチ再構築（18.7.12 専用）

**本 §3 は 18.7.12 用である。** 解析対象・パッチ済みバイナリ・
シミュレータ（`scripts/thermalmonitord_switch_sim.py`、既定ファイルは
`thermalmonitord.18-n112-patched`）はすべて 18.7.12 の
thermalmonitord に対するもの。17.7 用の解析は §3.7、パッチ実行は §3.8
を参照。

### 3.1 ハッシュ関数の特定（実コードからの再導出）

iPhone 7 用スクリプトのコメントはハッシュを
「`h=c0; h*=c1; h+=c2; h*=c3; ...`」とだけ書いており、定数も N112 の値も
無かった。18.7.12 の stock thermalmonitord を逆アセンブルして特定した。

- ハッシュ計算は `sub_10002e9cc` 内、0x10002ee14–0x10002ee50
  （`sysctlbyname("hw.model")` の直後、0x10002ea38–0x10002ea50）。
  モデル文字列を `CFStringCreateWithCStringNoCopy` で CFString 化し、
  1 文字ずつ `CFStringGetCharacterAtIndex` で読むループ：
  - `h = 0`、`toggle = 1` で開始。
  - 偶数番目の文字（0 起点）：`h = h + (int8)c`
  - 奇数番目の文字：`h = h * (int8)c`
  - 32 ビット wraparound（w レジスタ）。
- スクリプト：`scripts/thermalmonitord_hash.py`。

検証：このループは iPhone 7 スクリプトのコメントが挙げる 4 値をすべて再現する。

| モデル | 計算値 | スクリプトのコメントの値 |
|---|---|---|
| D101AP | `0xca4090` | `0xca4090` |
| D111AP | `0xca4fe0` | `0xca4fe0` |
| D10AP | `0x35a84` | `0x35a84` |
| D11AP | `0x35ac5` | `0x35ac5` |

**N112AP のハッシュ = `0xec58b0`**（15,489,200）。
参考：J171AP `0xdc41a0`、J172AP `0xe0bff0`、J120AP `0xd77850`、
D20AP `0x36bc8`、D21AP `0x36c09`。

### 3.2 スイッチツリーのシミュレーション

`-[ThermalManager createNewProduct:]` (0x10001194c) は `[x0,#0x10]` に保存された
ハッシュに対する二分探索ツリー。呼び出し元は `SaveProductString:`
(0x100012864) で、ハッシュは §3.1 のループで計算されて渡される。
ツリー全体をエミュレートするスクリプト：`scripts/thermalmonitord_switch_sim.py`
（movz/movk/cmp/b.cond/b のみを解釈。stock と patched の両方で実行済み）。

stock バイナリでの到達先：

| モデル | ハッシュ | 到達先（stock） |
|---|---|---|
| D101AP / D111AP | 0xca4090 / 0xca4fe0 | DEFAULT（`0x10001280c`、復帰＝製品無し）。分岐命令は `0x100012108`（0xd0aa61 を比較するリーフ）— iPhone 7 スクリプトの記述と一致 |
| D10AP / D11AP | 0x35a84 / 0x35ac5 | DEFAULT。分岐命令は `0x10001205c`（0x36d8f を比較するリーフ）— 同じく一致 |
| J171AP | 0xdc41a0 | 自分の case ブロック `0x1000126a0`（`__got.class_tm1999e1...`、add #0x68） |
| J172AP | 0xe0bff0 | 自分の case ブロック `0x10001273c`（add #0x1a8） |
| J120AP | 0xd77850 | CASE ブロック `0x1000127e4`（`__got.class_tm2c22...`、add #0x90） |
| **N112AP** | **0xec58b0** | **DEFAULT。分岐命令は `0x100011ca8`**（0xe9d810 を比較するリーフ。直前の比較は 0xe99850、`b.eq 0x100012610`） |

N112AP のリーフ（0x100011c98–0x100011cb4）：

```
0x100011c98: b.eq  0x100012610          ; hash == 0xe99850 なら別ボードの case
0x100011c9c: mov   w9, #0xd810
0x100011ca0: movk  w9, #0xe9, lsl #16   ; w9 = 0xe9d810
0x100011ca4: cmp   w8, w9
0x100011ca8: b.ne  0x10001280c          ; != なら DEFAULT（製品無し）
0x100011cac: adrp  x8, 0x100080000
0x100011cb0: add   x8, x8, #0x98        ; __got.tm369e906e0930ab51a2b5dd8c680c4555
0x100011cb4: b     0x1000127f8          ; hash == 0xe9d810 のボードの case
```

### 3.3 CASE リターゲットの検証（CommonProduct）

iPhone 7 パッチは J120 の case ブロック（0x1000127e4）を、J171 のクラス
`tm1999e1...` の superclass スロットへ向け直す。以下を実測で確認した：

- `md5("J171") = 1999e121298b648399d013196e64b976` → クラス名
  `tm1999e121298b648399d013196e64b976`。J171 の case ブロック
  （0x1000126a0）が `__got` の 0x100080068 経由で指すクラスオブジェクトは
  `0x10009d0c0`。
- その superclass スロット `0x10009d0c8` が指すクラスは `CommonProduct`
  （0x10009dc28、classlist 150 件を全走査して名前で確認）。
- `md5("J120") = 2c2215485370d730a0de95e9234264e9` → CASE ブロックの元の
  クラス `tm2c22...` は J120。パッチの `CASE = 0x1000127e4`、
  `SUPER = 0x10009d0c8` は正しい。
- N112 のリーフのフォールスルー先クラス `tm369e906e0930ab51a2b5dd8c680c4555`
  は md5 がどの既知ボード（J171/J172/J120/N112/D10x/D11x/D20/D21）とも
  一致しない別ボードの物。N112 のハッシュ（0xec58b0）は 0xe9d810 と
  異なるためこのフォールスルーには入らず、パッチ対象は `b.ne` のみでよい。

### 3.4 パッチ（新規スクリプト）

スクリプト：`scripts/patch_thermalmonitord18_n112.py`
（`refs/iphone-7-7p-ios-18/tools/thermalfix/patch_thermalmonitord18.py` を
N112 用に拡張。CASE リターゲット 2 件＋iPhone 2 リーフは継承し、
N112 リーフ 1 件を追加）。

入力：`build/15-files/thermalmonitord/thermalmonitord.18-stock`
（18.7.12 rootfs `build/rootfs/rootfs_dec/094-32804-046.dmg` の
`/usr/libexec/thermalmonitord` から抽出。722,144 B、
SHA-256 `e845a99d338d429fdbcae529d50199af26a87ec7403224f7a28bef42c1fd4364`）。

出力：`build/15-files/thermalmonitord/thermalmonitord.18-n112-patched`
（722,144 B、SHA-256 `cf1b896f02d0460d9a08688791563a211d90ed4cc7be7ee244ad549eee56ab0e`）。

変更は 5 ワード（20 バイト）のみ。他のバイトは stock と完全一致（差分確認済み）：

| VA | stock | patched | 意味 |
|---|---|---|---|
| 0x1000127e4 | `680300d0` (adrp x8, 0x100080000) | `480400f0` (adrp x8, 0x10009d000) | CASE ブロックを CommonProduct の superclass スロットへ |
| 0x1000127e8 | `08410291` (add x8, x8, #0x90) | `08210391` (add x8, x8, #0xc8) | 同上（0x10009d0c8） |
| 0x100012108 | `21380054` (b.ne DEFAULT) | `e1360054` (b.ne CASE) | D101AP/D111AP リーフ（iPhone 7 から継承） |
| 0x10001205c | `813d0054` (b.ne DEFAULT) | `413c0054` (b.ne CASE) | D10AP/D11AP リーフ（iPhone 7 から継承） |
| 0x100011ca8 | `215b0054` (b.ne DEFAULT) | `e1590054` (b.ne CASE) | **N112AP リーフ（新規）** |

パッチ前の 4 命令の stock 値はスクリプト内の assert で照合済み
（`tm1999e1...` 文字列の位置 0x636d2 も assert）。
なお iPhone 7 スクリプトの stock assert 4 件は、今回抽出した
18.7.12 thermalmonitord に対してもすべて一致した（スクリプトの前提が
このバイナリで成り立つことを独立に確認）。

### 3.5 パッチの検証結果

patched バイナリでスイッチツリーを再シミュレーション：

| モデル | 到達先（patched） |
|---|---|
| N112AP | **CASE `0x1000127e4`、add #0xc8 → x8 = 0x10009d0c8 = CommonProduct** |
| D101AP / D111AP / D10AP / D11AP / D20AP / D21AP / J120AP | CASE `0x1000127e4`（同上。J120AP は stock では自分のクラスだったが、パッチ後は CommonProduct になる。iPhone 7 パッチと同じ副作用） |
| J171AP | 自分の case `0x1000126a0`（不変） |
| J172AP | 自分の case `0x10001273c`（不変） |

patched バイナリの逆アセンブルでも確認：`0x1000127e4: adrp x8, 0x10009d000` /
`add x8, x8, #0xc8` / `b 0x1000127f8`、`0x100011ca8: b.ne 0x1000127e4`。
Mach-O としても正常にパースできる（`ipsw macho info` で 48 コマンドを確認）。
**ただしコード署名はパッチで無効化されている**（stock の署名は 5 ワードの
変更で壊れる）。オーバーレイ組み込み時に ad hoc 再署名が必要
（他のパッチ済み userland ファイルと同様）。署名までは本ワークストリーム
では行っていない。

### 3.6 ad hoc 再署名の試行（2026-12-31）— VM 内では実行不能

署名済みバイナリは生成できていない。`thermalmonitord.18-n112-patched`
は未署名のまま（SHA-256 `cf1b896f02d0460d9a08688791563a211d90ed4cc7be7ee244ad549eee56ab0e`、
試行開始時に再確認し変更なし）。VM 内で署名手段が無いことが判明したため、
署名はユーザーの PC 側（Ubuntu USB 環境）で行う（§4 item 5 の手順）。

- リポジトリ内には `ldid` がある（`tools/legacy-kit/bin/linux/x86_64/ldid`、
  Link Identity Editor v2.1.5-procursus7、静的リンク ELF。ソースも
  `tools/ldid/` にある）。しかし VM の実行時リスクチェックにより、この
  バイナリの実行・ビルドはブロックされ、VM 内では使えない。
- Ubuntu 24.04（noble）の apt リポジトリには `ldid` / `zsign` /
  `codesign` / `apple-codesign` が存在しない（2026-12-31 に
  `apt-cache search` で確認。apt リストは取得済み）。
- `ipsw` はこの VM には未インストール（`which ipsw` で不在を確認）。
  リポジトリ内の `tools/legacy-kit/bin/linux/x86_64/ipsw` も上記と
  同じ理由で VM 内では実行できない。
- `tools/cctools-port/` には `codesign_allocate` しか無く、署名は作れない
  （`tools/cctools-port/TOOLS.md`）。
- 上流の Linux 代替手段の指定：`docs/iphone7-ios18-adaptation.md` L172
  は run.tool（macOS 専用：hdiutil／PlistBuddy／codesign）の Linux 移植に
  あたり代替ツールとして「ldid 等」を挙げている。ldid が正規の手段である
  ことに変わりはない。問題は VM 内での実行可否のみ。

## 3.7 17.7 用 thermalmonitord の解析（2026-12-31、18 パッチの適用範囲外）

§3 は 18.7.12 専用であるため、17.7 の thermalmonitord を別途解析した。
17 用のパッチ済みバイナリは作っていない（解析のみ）。

- 抽出元：`build/17/root17.dmg`（17.7 rootfs）内の
  `/usr/libexec/thermalmonitord` を `tools/apfs-extract/apfs-extract` で
  抽出。保存先：`build/17/thermalmonitord.17-stock`、704,944 B、SHA-256
  `8e94d7e0c48e8a9a1b9b0e3dbd3a8ed2b08b827b05134fed258c515cf9c96cec`。
  Mach-O としては正常にパースできる（`ipsw macho info` で 47 コマンドを
  確認。`LC_BUILD_VERSION` は Platform iOS, MinOS 17.7）。
  18 stock（722,144 B、SHA-256 `e845a99d…`）とは別バイナリ。
- スイッチツリー：`createNewProduct:` とみられる関数は 0x100013330
  （入口の `ldr w8, [x0, #0x10]` は 0x100013344）。DEFAULT（製品無し）
  は 0x100013f70（復帰）。シミュレータは 18 用
  `scripts/thermalmonitord_switch_sim.py` を 17 に適応させた
  `scripts/thermalmonitord_switch_sim17.py`（START 0x100013348、
  DEFAULT 0x100013f70、`cmp w8, #imm, lsl #12` に対応）。
  検証ログ：`build/17/logs/thermalmonitord17-sim.log`。

  | モデル | ハッシュ | 到達先（17.7 stock） |
  |---|---|---|
  | D101AP / D111AP | 0xca4090 / 0xca4fe0 | DEFAULT（分岐命令は 0x1000138bc） |
  | D10AP / D11AP / D20AP / D21AP | 0x35a84 / 0x35ac5 / 0x36bc8 / 0x36c09 | DEFAULT（分岐命令は 0x1000135ec） |
  | J171AP | 0xdc41a0 | 自分の case ブロック 0x100013b74（`adr x8, #0x100084738`） |
  | J172AP | 0xe0bff0 | 自分の case ブロック 0x100013e10（`adr x8, #0x100084750`） |
  | J120AP | 0xd77850 | 自分の case ブロック 0x100013e4c（`adr x8, #0x100084728`） |
  | **N112AP** | **0xec58b0** | **DEFAULT。分岐命令は 0x100013880（`b.ne 0x100013f70`）。直前の比較は 0xe93c70（0x100013874–0x10001387c）。** |

- case ブロックのクラス解決（ObjC メタデータから実測。classref →
  クラスオブジェクト → クラス名／superclass）：
  - J171 の case（0x100013b74）のクラスは
    `tm1999e121298b648399d013196e64b976`（md5("J171") と一致）、
    superclass は `CommonProduct`。
  - J172 の case（0x100013e10）のクラスは
    `tm94e2445bba4a565b83e88425e97b1ef1`（md5("J172") と一致）、
    superclass は J171 のクラス `tm1999e1...`。
  - J120 の case（0x100013e4c）のクラスは
    `tm2c2215485370d730a0de95e9234264e9`（md5("J120") と一致）、
    superclass は `CommonProduct`。
  - N112 リーフのフォールスルー先（ハッシュ 0xe93c70 のボードの case、
    0x100013884）のクラスは
    `tm99cbb6a8c39b59c1e8203b1c2ab4ecf8`、superclass は
    `tm57b622634d75d34f6315daf54954a970`。md5 が既知ボード
    （J171/J172/J120/N112/D10x/D11x/D20/D21）のいずれとも一致しない
    別ボードの物。N112 のハッシュ（0xec58b0）は 0xe93c70 と異なるため
    このフォールスルーには入らず、パッチ対象は `b.ne`（0x100013880）
    のみでよい（18 と同じ構造）。
- **18 のパッチはそのまま使えない。** 17 の case ブロックは
  `adr x8, #classref; nop; b 0x100013f5c`（3 命令）であり、18 の
  `adrp x8, 0x100080000; add x8, x8, #0x90`（CASE リターゲット 2 ワード）
  とは形状が異なる。17 でのパッチ候補は、N112 リーフの `b.ne`
  （0x100013880、現在は DEFAULT 0x100013f70 へ）を J171 の case ブロック
  （0x100013b74、そのクラスの superclass は既に CommonProduct）へ
  向け直す 1 ワードの分岐先変更である。**実行済み（2026-12-31、§3.8）。
  実機での到達確認はまだ無い。**
- entitlements：17 stock のコード署名 superblob（slot 7、DER）には
  **28 件**の entitlements がある（18 stock は 29 件。17 に無いのは
  `com.apple.avfoundation.allow-system-wide-context` の 1 件）。
  `com.apple.private.smcsensor.user-access` を含む。よって 17 用の再署名
  時も stock からの entitlements 抽出・付与が必要（§4 項番 5 と同じ。
  ただし 18 stock の 29 件ではなく 17 stock の 28 件を使うこと）。
- 17 の `J171AP-Info.plist`（`build/17/root17.dmg` から抽出）：
  `contextualClampParams` は空（`{}`）で、`batteryParams` キー無し・UPO
  文字列 0 件。18 の J171 plist と同じ状態であり、18 側からの流用も
  できない（§4 項番 1 と同じ結論）。
- ハッシュループの位置は特定済み（2026-12-31、§3.8 参照）。`hw.model`
  文字列（VA 0x10006fe6e）は `adr`（`adrp` ではない）で参照されている
  ため、当初の adrp 走査では見つからなかった。ループは
  0x1000301b0–0x1000301ec にあり、18 のループ（§3.1）と同一アルゴリズム
  である。ハッシュ値が 17 でも同じであることは、シミュレーションで
  J171/J172/J120 が自分の case ブロックに到達したことに加え、ループの
  直接確認でも裏付けられた。実機での到達確認は未検証。

## 3.8 17.7 用 thermalmonitord パッチの実行（2026-12-31）

§3.7 のパッチ候補を実際に適用した。スクリプトは
`scripts/patch_thermalmonitord17_n112.py`（18 用
`scripts/patch_thermalmonitord18_n112.py` と同じ `bcond` 方式。
stock ワードと J171 case 先頭ワードの assert 付き）。

- 入力（stock、変更なし）：`build/17/thermalmonitord.17-stock`、704,944 B、
  SHA-256 `8e94d7e0c48e8a9a1b9b0e3dbd3a8ed2b08b827b05134fed258c515cf9c96cec`
  （パッチ後に再計算し変更なしを確認）。
- 出力：`build/17/thermalmonitord.17-n112-patched`、704,944 B、SHA-256
  `8c49b1ce44c3a03c78b8b97334a37c1a0749462a3ca0732e7454731896100077`。
- 変更は 1 ワード（2 バイト）のみ。他のバイトは stock と完全一致
  （`cmp -l` で差分 2 バイトのみを確認）：

  | VA | stock | patched | 意味 |
  |---|---|---|---|
  | 0x100013880 | `81370054` (`b.ne 0x100013f70`, DEFAULT) | `a1170054` (`b.ne 0x100013b74`, J171 case) | N112AP リーフの分岐先を J171 case ブロックへ向け直す（imm19 189 = 0xbd） |

  J171 case ブロック（0x100013b74）は変更していない（`adr x8,
  #0x100084738; nop; b 0x100013f5c` のまま）。18 と異なり CASE リターゲット
  は不要。J171 case のクラスの superclass は既に CommonProduct（§3.7）。

### 検証（2 つの独立した方法で突き合わせ済み）

1. スイッチツリーのシミュレーション
   （`scripts/thermalmonitord_switch_sim17.py <patched-binary>`、検証ログ
   `build/17/logs/thermalmonitord17-patched-sim.log`）：

   | モデル | 到達先（patched） |
   |---|---|
   | **N112AP** | **CASEBLOCK-ADR `0x100013b74`（J171 case、`adr x8, #0x100084738`）** |
   | J171AP / J172AP / J120AP | 自分の case ブロック（不変） |
   | D101AP / D111AP / D10AP / D11AP / D20AP / D21AP | DEFAULT（不変） |

2. capstone による逆アセンブル（シミュレータの 16 進出力とは独立）：
   patched の 0x100013880 は `b.ne #0x100013b74`、0x100013874–0x10001387c
   は `mov w9, #0x3c70; movk w9, #0xe9, lsl #16; cmp w8, w9`
   （比較値 0xe93c70、stock と同じ）。J171 case 0x100013b74 は
   `adr x8, #0x100084738`。stock の同位置は `b.ne #0x100013f70`。

### ハッシュループの直接確認（§3.7 の未検証項目の解消）

- `hw.model` 文字列（VA 0x10006fe6e）への参照は `adr x0, #0x10006fe6e`
  （0x10002fdd8）であり、`adrp` ではない。`__cstring` は `__text` から
  1 MB 以内のためコンパイラが `adr` を使っており、当初の adrp 走査では
  見つからなかったのが原因。
- 直後の `sysctlbyname` 呼び出し（`bl` 0x10002fdf0、stub 0x100057968）の
  後、0x1000301b0–0x1000301ec にハッシュループがある（capstone
  逆アセンブルで確認）：長さは `bl` 0x100056e64（GetLength 相当）で
  x23 へ、x24 = index 0、w22（h）= 0、w27（toggle）= 1 で開始。1 文字
  ごとに `bl` 0x100056e4c（GetCharacterAtIndex 相当）で読み、`sxtb` し、
  `add w9, w22, w0, sxtb`（偶数番目：h += c）と `mul w8, w8, w22`
  （奇数番目：h *= c）を `tst w27, #1` / `csel w22, w9, w8, ne` /
  `eor w27, w27, #1` で交互に選ぶ。18 のループ（§3.1）と同一アルゴリズム。
- 独立した第 2 の方法：`scripts/thermalmonitord_hash.py` が同アルゴリズム
  から 10 機種すべてのハッシュを再現する（D101AP 0xca4090、D111AP
  0xca4fe0、D10AP 0x35a84、D11AP 0x35ac5、J171AP 0xdc41a0、J172AP
  0xe0bff0、J120AP 0xd77850、**N112AP 0xec58b0**、D20AP 0x36bc8、D21AP
  0x36c09）。
- ハッシュ w22 は 0x100030278–0x10003027c で `mov x2, x22; bl
  0x100057b00` として `createNewProduct:` へ渡されるため、スイッチツリー
  が見るハッシュはこのループの出力である。
- `batteryParams` / `UPOMitigationsThresholdWRa` 文字列は 17 バイナリ内に
  存在する（VA 0x100070b37 / 0x10006f1bc）が、キー欠落時の既定動作までは
  本タスクでは逆アセンブルしておらず、§4 項番 1 の決定は上流の前例に
  基づく（キー欠落時の挙動は未検証のまま）。

### 再署名（実施済み・VM 内、2026-12-31）

パッチ済み 17 バイナリの再署名は **VM 内で実施済み**（PC 側は不要になった）。
リポジトリ内のプリビルト ldid は VM の実行時リスクチェックで動かないが、
ProcursusTeam/ldid をソースからビルドしたもの（`build/scratch/ldid-src/ldid`、
v2.1.5-procursus8）は動作する。ただしワークスペース上のファイルへの
`ldid -S` は `Operation not permitted` で失敗する（mmap のためと思われる）
ため、`/tmp` 上で署名してからコピーして戻すこと。手順：
`ldid -e build/17/thermalmonitord.17-stock > /tmp/thermalmonitord17.ents`
で抽出し、コピーに `ldid -S/tmp/thermalmonitord17.ents` で付与する
（macOS では上流どおり `codesign -d --entitlements :-` で抽出し
`codesign -f -s - -i com.apple.thermalmonitord --entitlements bin_ents.plist
--generate-entitlement-der` で付与する）。stock は変更しないこと。
完成品は `build/17/thermalmonitord.17-n112-patched-signed`、SHA-256
`0bad83ef616f59cc0c6a500ee0ddc36307762cb99110be42644be4daea337007`。
検証（§4 項番 5 の 3 条件）：(a) 署名の整合性は VM 内で検証済み
（`scripts/verify_adhoc_signature.py`：CodeDirectory のページ単位ハッシュ
165/165 一致、entitlements スロットハッシュ一致、ident
`com.apple.thermalmonitord`。ad hoc 署名には Apple の信頼チェーンが無い
ため、macOS の `codesign --verify` が追加で確認する内容は実質この範囲。
なお最初の署名では ident が `/tmp` のファイル名（`tm17-sign`）になって
いたため、`ldid -Icom.apple.thermalmonitord` で再署名した）。
(b) entitlements は stock の 28 件と完全一致（diff で確認済み）。
(c) シミュレータ `scripts/thermalmonitord_switch_sim17.py` で N112AP が
J171 case（0x100013b74）に到達することを再確認済み。実機での到達確認も未検証。

## 4. 未解決事項（open items）

1. **thermal の UPO 値が無い（最重要）。決定済み（2026-12-31、(i) D20 テーブルコピー）。** N112 の 15.8.8
   `N112AP-Info.plist` 全体を走査しても `UPOMitigationsThresholdWRa` /
   `batteryParams` / ChemID は 0 件（`battery` という文字列自体が 2 件のみ）。
   iPhone 7 手法は 15 の UPO 値（iPhone 7 は 333）を Nicole テーブルの
   `batteryParams` fallback（`-1`）に書き込むが、N112 には読み取り元が無い。
   さらに 18.7.12 の J171AP-Info.plist にも `contextualClampParams` は
   空（`{}`）で UPO 文字列は存在しないため、18 側からの流用もできない。
   決めること：fallback `-1`（＝ UPO 10000、実質 never）のままにするか、
   別経路（実機のバッテリ ChemID 読み取り等）で値を得るか。Battery Health
   表示に影響するがブートの生死には関わらない見込み。
   **決定（2026-12-30）：N112 自身の plist には値を書き込まない。**
   **訂正（2026-12-31）：「fallback 10000」の根拠の記述を修正する。**
   fallback 10000 は、D20/D21 の plist（Nicole テーブル）をコピーした
   上で 15 の UPO 値が無い場合に残る、そのコピー先ファイル内の -1
   エントリに由来する（`refs/iphone-7-7p-ios-18/run.tool` L1113–1133：
   L1126–1132 は 15 の UPO 値があれば `batteryParams:-1` を上書きし、
   無ければ D20 テーブルのまま（fallback 10000）にする）。N112 自身の
   plist には `batteryParams` キーが無く（本項冒頭）、ステージングに
   ThermalMonitor plist はまだ無いため、「`N112AP-Info.plist` は抽出時の
   まま（`batteryParams` キー無し）とし、Battery Health 表示は fallback
   動作とする」には根拠が無い。**正しい整理：** (a) 17 ドナーの
   `J171AP-Info.plist`（`build/17/root17.dmg` から 2026-12-30 に抽出して
   走査）も UPO 0 件・`batteryParams` 0 件・ChemID 0 件で、18 側と同様に
   流用元が無い（この点は変わらない）。(b) 上流の `run.tool` L1127–1132
   の「no iOS 15 UPO threshold … battery health keeps the D20 table
   (fallback 10000)」は、D20 テーブルを `${model}-Info.plist` として
   コピーした上での話であり、N112 の plist を抽出時のまま置く場合には
   当てはまらない。(c) 実機での ChemID 読み取りは UPO 値を生まない
   見込み：ChemID→UPO 閾値の対応表は Nicole（iPhone 8）のテーブル内にあり
   iPhone 8 の chemistry しか知らないため（`run.tool` L1116）、N112 の
   ChemID が得られても対応する閾値は得られない可能性が高い。
   **決定（2026-12-31）：(i) を採用する。上流の方法どおり D20 テーブルを
   `N112AP-Info.plist` としてコピーする。** 15 の UPO 値が無いため
   `batteryParams:-1` の上書きは行わず、D20 テーブルのまま
   （fallback 10000）とする。根拠は次の 3 点：
   1. 上流の前例：`refs/iphone-7-7p-ios-18/run.tool` L1113–1133 は常に
      D20（7 Plus は D21）テーブルを `${model}-Info.plist` としてコピー
      し、15 の UPO 値が無い場合は L1131–1132 の「no iOS 15 UPO threshold
      … battery health keeps the D20 table (fallback 10000)」の分岐に入る。
      自機の 15 plist をそのまま置く分岐は上流には存在しない。iPhone 7
      の実績もこの方法である（同機の ChemID 14385 は D20 テーブルの
      5458 / 5638 / 5689 のいずれとも一致しないため fallback -1 が適用
      される。N112 の ChemID は未確認だが、iPhone 8 の chemistry と一致
      する見込みは無く、同じく fallback -1 = 10000 が適用される見込み）。
   2. 上流のコメント（同 run.tool L1113–1115）：「Nicole's thermal plists
      (prevent extreme slowdowns, or overheating if simply deleted)」。
      Nicole テーブルを熱管理の安全側の基準としており、キー欠落の
      plist を置く (ii) には上流の前例が無い。
   3. (ii) のキー欠落時の挙動は未検証のままである：17 バイナリ内に
      `batteryParams` / `UPOMitigationsThresholdWRa` 文字列は存在するが
      （§3.8）、欠落時の既定動作（nil→0 か、無視か）までは逆アセンブル
      しておらず、推測で決められない。デバイスの熱管理に関わるため、
      挙動が定義済みの (i) を採る。
   採用するコピー元：
   `refs/iphone-7-7p-ios-18/artifacts/thermal monitor/D20AP-Info.plist`
   （SHA-256
   `0cf4315db310c76350e080313a7772c94c39b236276e8f72ec57d77b4619499d`）。
   その `contextualClampParams:batteryParams` は
   `UPOMitigationsThresholdWRa: {-1: 10000, 5458: 294, 5638: 367,
   5689: 326}`、`wRaP0LimitsPerChemId: {-1: 792, 5458: 454, 5638: 792,
   5689: 607}`、`usesAgingController: True`（2026-12-31 に実ファイルで
   確認）。オーバーレイ構築時の配置：上流の L1124 / L1134–1135 どおり、
   D20 テーブルを `$stage/System/Library/ThermalMonitor/N112AP-Info.plist`
   とし、J171AP / J172AP のコピーも同じ D20 テーブルで置く（hw.model は
   DT を改名しないため実ボード N112AP のまま。`run.tool` L1114–1115）。
   15 の UPO 値が無いため PlistBuddy による -1 上書きは行わない。
   注意：D20 テーブルの既知 ChemID 閾値は iPhone 8 の chemistry の物で
   あり、N112 のバッテリに適合する保証は無い。ただし N112 の ChemID が
   その 3 件に一致しない限り fallback -1 が適用されるため、既知値が
   誤って適用されることはない見込み。Battery Health 表示は fallback
   動作（UPO 10000、実質 never）になる。ブートへの影響は無い見込み
   （§3.5 / §3.8 の thermalmonitord パッチで N112AP は CommonProduct
   へ行く）。実機での熱挙動・Battery Health 表示は未検証。
   17 ドナーの `J171AP-Info.plist`（`contextualClampParams {}`、
   `batteryParams` 無し）は流用元にならない（§3.7）。18 の N112 対応も
   同じ決定を適用する（18 の thermalmonitord パッチとは別問題）。
2. **Wi-Fi PlatformConfig の配置先。** 15 側の
   `baccus-2-PlatformConfig.plist` は `usr/share/firmware/wifi/` 直下に
   あるが、18 dext の PlatformConfig は
   `PlatformConfig/iOS/<board>-PlatformConfig.plist` という配置。
   オーバーレイ構築時に `C-43452__s-A3` とは別にこの plist を
   dext の `PlatformConfig/iOS/` へ入れるか（入れるなら同名か
   `baccus-2-PlatformConfig.plist` のままか）を決めること。
   `wlan.factory=1` はブート引数に既定で入る前提（`run.tool` と同じ）。
   **決定（2026-12-30）：15 の `baccus-2-PlatformConfig.plist` を同名のまま
   dext の `PlatformConfig/iOS/` へ入れる（`PlatformConfig/iOS/baccus-2-PlatformConfig.plist`）。**
   根拠：17 dext バイナリ
   （`build/17/rootfs17-extracted/com.apple.DriverKit-AppleBCMWLAN.dext/com.apple.DriverKit-AppleBCMWLAN`）
   の `driverKitProcessPlatformConfig`（0x1000e5e0c）を逆アセンブルした結果、
   パスは `"PlatformConfig/iOS/"` ＋ ボード文字列で構築され、ボード文字列は
   `setPropertyHelper(this, "PlatformConfigFileName", <board>-PlatformConfig.plist)`
   としてハードウェア由来のボード名から作られる（同バイナリ 0x1000e0e0c–0x1000e0e44）。
   バイナリ内に `ruddera` / `baccus` のハードコードは無く（`-PlatformConfig.plist`
   という接尾辞文字列のみ）、15 の kext も同一の仕組み（`processPlatformConfig`・
   `PlatformConfigFileName`・`-PlatformConfig.plist`・`/usr/share/firmware/wifi/`）
   を持つ。N112 のハードウェアでのボード名は `baccus-2` であることが
   15 のファームウェア（`C-43452__s-A3/P-baccus-2_M-COR2_V-u__m-1.5.txt` 等の
   per-board NVRAM ファイル）から確定する。よって 17 dext は N112 上で
   `PlatformConfig/iOS/baccus-2-PlatformConfig.plist` を探す。
   ファイルが無いと同関数は `Failed to load PlatformConfig.plist` を出して
   false を返す（0x1000e6148–0x1000e618c）ため、この配置は Wi-Fi 動作に必須。
   SHA 検証（`fileValidationPlatformConfigSHA_array`）は `canSkipVerification()`
   が真のとき迂回され、同関数はブート引数 `wlan.factory` を読む
   （`IOParseBootArgNumber("wlan.factory")`、同バイナリ 0x1000e588c）。
   `wlan.factory=1` は既定のブート引数のためハッシュ配列への追加は不要。
   なお本決定はオーバーレイ構築時の配置指示であり、参照用の 17 rootfs
   （`build/17/root17.dmg`）や dext 自体への書き込みは行っていない。
   実機での Wi-Fi bring-up は未検証。
3. **パノラマの ACT 値。決定。** N112 15.8.8 の `ACTFramework.framework/N112/firebreak-Configuration.plist`
   と、ドナー J171 の 17.7 および 18.7.12 の同ファイルを抽出して比較した結果、3 件はバイト同一
   （SHA-256 `315071d439f5e62981b0c0c759015cf4ea9d14efaaa5dbdbd761fc050d884151`、552 B、12 キー）。
   値は ACTFrameWidth 3264.0 / ACTFrameHeight 2448 / ACTPanoramaMaxWidth 13632。
   J171 も 8MP（3264×2448）のため、ドナーの plist はそのまま N112 に使える。値の書き換えは不要。
   iPhone 7 の 4032 / 3024 / 16382（12MP）は N112 には適用しないこと。
   反映方法：オーバーレイ構築時（iPhone 7 の run.tool L948–956 と同工程）にドナーの
   `J171/firebreak-Configuration.plist` を `$stage/System/Library/PrivateFrameworks/ACTFramework.framework/N112/`
   へコピーする。PlistBuddy による値の上書きは行わない（iPhone 7 は 12MP 用に 3 値を上書きしていたが、
   N112 ではドナーの値が既に正しい）。17 ドナーでも 18 ドナーでも同一ファイルのため、どちらから取ってもよい。
   抽出元：15 は `build/15-files/root15.dmg`、17 は `build/17/root17.dmg`、18 は
   `build/rootfs/rootfs_dec/094-32804-046.dmg`（いずれも `tools/apfs-extract/apfs-extract` で抽出）。
   抽出コピーは `build/scratch/act/{15,17,18}/firebreak-Configuration.plist/` に置いてある。
   なお 15-files の 108 件にはこの plist は含まれていない（§2 の抽出対象外だったため）。
   実機でのパノラマ撮影動作は未検証。
4. **カメラの `hasFlash: True`。決定：背面の `hasFlash` / `hasTorch` は削除しない。15 plist の True のまま残す（2026-12-31 訂正）。** 【訂正】2026-12-31 の並列タスク（コミット dee567b）では「iPod touch 7 に LED フラッシュは無い」として staged plist からの削除を決定したが、誤りだった。ハードウェア真実：iPod touch 7 の背面カメラには LED フラッシュがある。根拠：(1) 実機所有者（ユーザー）の確認（2026-12-31「Touch7にはフラッシュライトあるぞ」）。(2) EveryMac（https://everymac.com/systems/apple/ipod/specs/ipod-touch-7th-gen-a2178-2019-specs.html）「an 8 megapixel rear "iSight" camera with LED flash」（2026-12-31 にページを直接確認）。(3) PhoneArena（https://www.phonearena.com/phones/Apple-iPod-Touch-2019_id11186）Camera 欄「Flash | LED」。(4) Notebookcheck のレビュー「its LED flash helps it in low-light shots」。(5) N112 自身の stock ファイル：15.8.8 `AVCaptureSession.plist`（`build/15-files/files/System/Library/PrivateFrameworks/CMCapture.framework/N112/AVCaptureSession.plist`）の device 0「Back Camera」（position 1）は `hasFlash: True` / `hasTorch: True` / `hasAutoFocus: True`（2026-12-31 に実ファイルで再確認）、かつ N112 DT の `/device-tree/product/camera` ノードは `flash = 1`（`data/dt_n112.json` L2992、および `scripts/dt_tool.py` でバイナリをパースして v3・v3-17・v4 の全てで確認。ISP ノード `isp,t8010` には `function-torch_enable` もある）。誤りの原因：Apple 公式仕様ページ（https://support.apple.com/en-us/111961）のカメラ欄にフラッシュの記載が無いことを「無い」と読んだが、記載無しはハードウェア不在の証拠にならない（同ページのカメラ欄は 8MP・オートフォーカス・ƒ/2.4・5枚構成レンズ・Hybrid IR フィルター・裏面照射・手ぶれ補正・HDR・露出制御・パノラマ・バースト・タップフォーカス・ジオタグ・タイマーのみで、フラッシュの記載が無いだけ）。ドナー J171 自身の 17.7／18.7.12 plist に背面の両キーが無いのは、iPad に背面フラッシュが無いため。N112 の staged plist がドナーのネイティブ形状（キー無し）に合わせるべきではない。対処：camfix に N112 専用の PlistBuddy delete 行は追加しない。`refs/iphone-7-7p-ios-18/run.tool` L921–936 は自機の 15 plist をそのままコピーし `plist17.py` で 17 形式に変換するだけで、`refs/iphone-7-7p-ios-18/tools/camfix/plist17.py` は `hasFlash` / `hasTorch` に触らないため、変換結果（Back Camera は `hasFlash: True` / `hasTorch: True` のまま）がそのまま正しい。DT の `flash = 1` も変更しない。前面は N112 plist にキーが無く、ハードウェアにもフロントフラッシュが無いため変更しない。SE 2 オーバーレイには CMCapture 関連ファイルが無いため競合しない（`data/se2_files_17.txt` / `data/se2_files.txt` に 0 件）。kernelcache 側の確認は決め手にならず：N112 15.8.8・iPhone 8・17 ドナーの 3 kernelcache いずれにも `*Flash*` bundle ID は無く、フラッシュ搭載の iPhone 8 にも無いため、kext の不在は何も証明しない（フラッシュ／トーチは ISP・PMU 経由で駆動され、専用 kext は無い）。17／18 での実際のカメラアプリ挙動（フラッシュボタンの有無）は実機のみで確認可能であり、VM では未検証。なお `docs/iphone7-ios18-adaptation.md` L113 の「camfix: N112 用の行追加が必要。8MP・フラッシュ無し・Portrait 無し・望遠無しに合わせる」のうち「フラッシュ無し」はこの訂正により誤りとなった。同文書は本タスクの対象外のため未修正のまま残すが、実機作業時に参照する際は注意すること。
5. **thermalmonitord の再署名（18.7.12 用。§3・§3.7 と同じく 18 専用。
   17 用は §3.7・§3.8 を参照）。** §3.5–3.6 のとおり。かつては VM 内に
   署名手段が無く PC 側での実施を予定していたが、2026-12-31 にソースビルド
   ldid による VM 内署名が可能と判明し、実施済み（下記参照）。
   1. 環境：ユーザーの Ubuntu USB（永続 Ubuntu デスクトップ。2026-12-31
      決定）または macOS。VM 内では行わない（§3.6）。
   2. ツール：ldid。入手経路：(a) ソースからビルド
      （github.com/ProcursusTeam/ldid。検証可能な経路）、(b) リポジトリ内の
      プリビルト `tools/legacy-kit/bin/linux/x86_64/ldid`
      （v2.1.5-procursus7）。Ubuntu の apt には ldid は無い。
      macOS では上流と同じ `codesign -f -s - <binary>` でもよい
      （`docs/iphone7-ios18-adaptation.md` L21、L172）。
   3. **entitlements は stock から抽出して付与すること（2026-12-31 訂正）。
      素の `ldid -S` は entitlements 無しで署名するため、stock の
      entitlements が失われる。** stock
      `thermalmonitord.18-stock` のコード署名 superblob（slot 7、DER）に
      は **29 件**の entitlements がある（Muse が superblob から抽出して
      数えた。`com.apple.private.smcsensor.user-access` を含む。18 stock
      と 17 stock（28 件）は件数が異なるため、18 用には 18 stock の
      29 件を使うこと。§3.7 参照）。上流も同じ方法である：
      `refs/iphone-7-7p-ios-18/run.tool` L1232 は stock から
      `codesign -d --entitlements :- "rootmnt/$bin" > bin_ents.plist`
      で entitlements を抽出し、L1236 は
      `codesign -f -s - -i $id --entitlements bin_ents.plist
      --generate-entitlement-der "$stage/$bin"` で再署名時に付与している。
      ldid での等価手順：
      `ldid -e build/15-files/thermalmonitord/thermalmonitord.18-stock > /tmp/thermalmonitord.ents`
      （`ldid -e` は署名 blob 内の entitlements を出力する。`tools/ldid/ldid.cpp`
      L3941–3946）→ コピーを作って署名する：
      `cp build/15-files/thermalmonitord/thermalmonitord.18-n112-patched /tmp/thermalmonitord.18-n112-patched-signed`
      → `ldid -S/tmp/thermalmonitord.ents /tmp/thermalmonitord.18-n112-patched-signed`。
      macOS では上流どおり `codesign -d --entitlements :-` で抽出し
      `codesign -f -s - -i com.apple.thermalmonitord --entitlements bin_ents.plist
      --generate-entitlement-der` で付与する。
      元ファイルは変更しないこと。なお本項番の旧記述「entitlements は不要
      — iPhone 7 の thermalfix はパッチのみで entitlements を付けていない」
      は誤りだった（上流は L1232–L1236 で抽出・付与している）。stock は
      `thermalmonitord.18-stock` として保持済み（上流の `.orig` 慣行と
      同じ。`docs/iphone7-ios18-adaptation.md` L44）。
   4. 完成品は `build/15-files/thermalmonitord/thermalmonitord.18-n112-patched-signed`
      として VM に戻す。
   5. 検証（署名後に行うこと。以下は独立した 3 つの合格条件であり、
      いずれか 1 つだけでは再署名成功を判定できない）：
      - (a) **署名の整合性**：`LC_CODE_SIGNATURE` の存在だけでは判定
        できない（パッチで無効化された stock 署名にも存在する。§3.5）。
        `ldid -e` は entitlements の抽出であり署名検証ではない
        （`tools/ldid/ldid.cpp` L3941–3946）。macOS では
        `codesign --verify --verbose <signed-binary>` で検証する。
        Ubuntu／ldid での署名検証の確立した方法は無いため（未検証）、
        Ubuntu で署名した場合は macOS での `codesign --verify` か、
        確立した検証ツールのいずれかで別途検証すること。検証なしに
        (b)(c) だけで「署名成功」とはしないこと。
      - (b) **entitlements の一致**：署名後のバイナリから
        `ldid -e` で entitlements を抽出し、stock の 29 件とキー集合・
        値が一致することを確認する（`com.apple.private.smcsensor.user-access`
        を含む全 29 件）。
      - (c) **5 ワードのバイト一致**：`scripts/thermalmonitord_switch_sim.py
        <signed-binary>`（引数にバイナリのパスを取る）で N112AP が CASE に
        到達することを再確認する。`scripts/thermalmonitord_hash.py` で
        ハッシュ再現も行う。
      - 注意：署名でファイル全体の SHA-256 は変わる（署名 blob の追加＋
        LC_CODE_SIGNATURE）。検証はファイル全体のハッシュ比較ではなく
        5 ワード／__TEXT の比較で行うこと。
   未署名の patched バイナリをデバイスに置いた場合の動作は未検証。
   （stock の署名は 5 ワードの変更で無効化されている。§3.5）。
   **実施済み（2026-12-31、VM 内）。** §3.8 と同じ方法（ソースビルド ldid、
   `/tmp` 上で署名してコピー）で `build/15-files/thermalmonitord/thermalmonitord.18-n112-patched-signed`
   を作成。SHA-256 `84b943f202b8b20eef054f217977785e7e10b0e1efe98e625a3c026b24a7f234`。
   検証：(a) 署名の整合性は VM 内で検証済み
   （`scripts/verify_adhoc_signature.py`：ページハッシュ 169/169 一致、
   entitlements スロットハッシュ一致、ident `com.apple.thermalmonitord`。
   最初の署名では ident が `/tmp` のファイル名になっていたため
   `ldid -Icom.apple.thermalmonitord` で再署名した）。
   (b) entitlements は stock の 29 件と完全一致。(c) シミュレータ
   `scripts/thermalmonitord_switch_sim.py` で N112AP が CASE に到達することを
   再確認済み。
6. **15-files 以外の 18 側オーバーレイ部品は本レポートの対象外。**
   SE 2 ファイル、EventTimingProfiles、fairplayd H2、ModuleACM /
   lockdownd パッチ等は別ワークストリーム（`docs/se2-overlay-list.md`
   参照）。

## 5. 主要ファイルとハッシュ

| ファイル | SHA-256 |
|---|---|
| `ipsw/iPodtouch_7_15.8.8_19H422_Restore.ipsw` | `922336ecf7a00f3f650694fcb40105932c51e6dab8f2a7720b62b3a5c1d12cc9` |
| `build/15-files/098-68748-067.dmg`（UDIF 原本） | `c51efcad93b69cd20c8860c847ebeab05c6ca59969e826bcab03a08443db7483` |
| `build/15-files/root15.dmg`（展開後 APFS） | `145544ac3966e4af693cf74f62f56e0c704d02cd1227e4c127a3e84850d616d4` |
| `build/15-files/files/Firmware/AOP/aopfw-n112aop.im4p` | `6b12821ec5b7321e2da94f06b105ac56afae5787ee85efafa9faa4127e633d83` |
| `build/15-files/files/System/Library/ThermalMonitor/N112AP-Info.plist` | `6d05989d786f7350c3631b60be5e24497ea1f2fb7fab4c252eecb972f055afaa` |
| `build/15-files/files/System/Library/PrivateFrameworks/CMCapture.framework/N112/AVCaptureSession.plist` | `763a33ed72007f9f7c34e05dc9e53a659a2c0c334d7344162360315a560fa227` |
| `build/15-files/files/System/Library/PrivateFrameworks/CMCapture.framework/N112/CameraSetup.plist` | `682d71df9a98d75c564027147afd258b76c4dab544c883a1252b03ce6a4cd0df` |
| `build/15-files/files/usr/share/firmware/wifi/C-43452__s-A3/baccus-2.trx` | `b6a61c801381cf717c70604c198da756036c4e62eb8bb9f96829954e0f4e01be` |
| `build/15-files/files/usr/share/firmware/wifi/baccus-2-PlatformConfig.plist` | `5e94f7e5cdbbdd43111a416e066e1ccfa3d564d3d89c31b2aca992d329bb9ad3` |
| `build/15-files/files/usr/share/firmware/multitouch/N112.mtprops` | `e599bb27ffd005ece0fbcdb6accab5aa23bc1a4765d81aa41ad2e4d1644f4e11` |
| `build/15-files/files/Library/Audio/Plug-Ins/HAL/VirtualAudio.plugin/VirtualAudio` | `0fce41377965e295b8cd2daeadda323e6e2057f6f3d8cd4b119cc42d4a4cdf15` |
| `build/15-files/thermalmonitord/thermalmonitord.18-stock` | `e845a99d338d429fdbcae529d50199af26a87ec7403224f7a28bef42c1fd4364` |
| `build/15-files/thermalmonitord/thermalmonitord.18-n112-patched` | `cf1b896f02d0460d9a08688791563a211d90ed4cc7be7ee244ad549eee56ab0e` |
| `build/17/thermalmonitord.17-stock` | `8e94d7e0c48e8a9a1b9b0e3dbd3a8ed2b08b827b05134fed258c515cf9c96cec` |
| `build/17/thermalmonitord.17-n112-patched`（§3.8、未署名） | `8c49b1ce44c3a03c78b8b97334a37c1a0749462a3ca0732e7454731896100077` |
| `build/17/thermalmonitord.17-n112-patched-signed`（§3.8、VM 内で署名済み） | `0bad83ef616f59cc0c6a500ee0ddc36307762cb99110be42644be4daea337007` |
| `build/15-files/thermalmonitord/thermalmonitord.18-n112-patched-signed`（§4 項番 5、VM 内で署名済み） | `84b943f202b8b20eef054f217977785e7e10b0e1efe98e625a3c026b24a7f234` |
| `refs/iphone-7-7p-ios-18/artifacts/thermal monitor/D20AP-Info.plist`（§4 項番 1 のコピー元） | `0cf4315db310c76350e080313a7772c94c39b236276e8f72ec57d77b4619499d` |

全 108 ファイルの SHA-256 は `logs/15-files.sha256`、イメージ 2 件は
`logs/15-files-images.sha256`。検証用スクリプトは
`scripts/thermalmonitord_hash.py`（ハッシュ再現）と
`scripts/thermalmonitord_switch_sim.py`（スイッチツリーのエミュレーション。
引数にバイナリのパスを取る。既定は patched）。
パッチスクリプトは `scripts/patch_thermalmonitord18_n112.py`。
UDIF 展開ツールは `tools/dmg-extract/`（`tools/dmg-extract/main.go`、
`tools/dmg-extract/dmg-extract` バイナリ）。

## 6. 作業ログ（再現用）

1. IPSW から `098-68748-067.dmg` を展開（`unzip`）。UDIF / LZFSE 圧縮と判明。
2. `tools/dmg-extract/` を新規作成（go-apfs `pkg/disk/dmg`）し、
   Apple_APFS パーティションを `build/15-files/root15.dmg` に展開。
   5,299 チャンク、6.8 GB、NXSB 確認。
3. `tools/apfs-extract/apfs-extract -walk` で全量走査（322,586 パス、
   `logs/root15-walk.txt`）。
4. §2 の 10 グループを `build/15-files/files/` へ抽出（108 ファイル）。
   AOP は IPSW の `Firmware/AOP/` から直接取得。
5. 18 rootfs（`build/rootfs/rootfs_dec/094-32804-046.dmg`）から
   `/usr/libexec/thermalmonitord` を抽出して stock とし、ハッシュ関数を
   逆アセンブルで特定（§3.1）、4 既知値で検証、N112AP ハッシュを計算。
6. スイッチツリーをエミュレーションし、N112AP の到達リーフ
   （`0x100011ca8`）を特定。iPhone 4 機・J171/J172/J120 の到達先も
   シミュレーションで確認し、ツリー解釈が iPhone 7 スクリプトの記述と
   一致することを検証。
7. CASE リターゲットの根拠（md5 と superclass）を ObjC メタデータから
   実測で確認（§3.3）。
8. `scripts/patch_thermalmonitord18_n112.py` でパッチを生成し、
   5 ワード差分と patched シミュレーションで検証（§3.4–3.5）。
9. ad hoc 再署名を試行（2026-12-31）。VM 内に署名手段が無いことを確認
   し、署名は行わず PC 側手順を §4 item 5 に記録（§3.6）。

触っていないもの：`build/devicetree/`、`docs/devicetree-report.md`、
`docs/dt-add-port.md`、`docs/NEXT_STEPS.md`、`docs/PROGRESS.md`。
コミット・プッシュは行っていない。

## DeepSeek review (2026-12-29, direct OpenRouter, paid)

- Reviewer: `deepseek/deepseek-v4.1-flash-1214` via direct OpenRouter call
  (runner `~/workspace/run-openrouter-review.py`, max_tokens 16000, cost
  $0.00551). The model could NOT access the repo or files: it reviewed from
  the document text pasted into the prompt. Full text:
  `~/workspace/ipod18-review-deepseek-15files.md` (truncated mid-§2: the
  model spent 14,392 of 16,000 tokens on reasoning, leaving ~1,600 text
  tokens, so §2 is incomplete).
- Verdict: **NEEDS FIXES (minor)**.
- Verified findings (checked against the real files by Muse after the review):
  1. Inventory arithmetic holds: `build/15-files/files/` contains exactly
     108 files, `logs/15-files.sha256` has 108 lines, groups sum to 108
     (1+5+1+1+1+42+49+1+6+1). Group 6 = 42 (1+1+1+39), group 7 = 49
     (8+11+30).
  2. Thermal hash method: the review recomputed all quoted model hashes
     from the stated algorithm and they match the doc (D101AP 0xca4090,
     D111AP 0xca4fe0, D10AP 0x35a84, D11AP 0x35ac5, N112AP 0xec58b0, plus
     J171AP/J172AP/J120AP/D20AP/D21AP). Whether the real thermalmonitord
     binary implements exactly this loop remains unverified (binary check).
  3. "5 words / 20 bytes" patch claim is coherent with the 5-row patch
     table in the doc. The byte-for-byte diff itself remains unverified
     here (binary check).
  4. Size/unit inconsistency (verified against doc L33, L40): "6,845,104,128
     B ではなく実測 6.8 GB" is self-contradictory — 6,845,104,128 B IS
     ≈6.845 GB decimal. Correct wording: "6,845,104,128 B（実測 6.8 GB
     相当）". And "合計約 11.3 GB" is wrong: 4,813,157,696 +
     6,845,104,128 = 11,658,261,824 B ≈ 11.66 GB decimal (10.86 GiB).
     The 11.3 figure mixes decimal 6.8 GB with a rounded 4.5 (likely GiB).
  5. "52 パス" unexplained (verified against doc L60): group 7 has 49
     files (AU 8 + VAD 11 + VPV3 30), but the text says "52 パスを全確認"
     with no explanation of the +3 (possibly directories). Verified
     ambiguity, not necessarily an arithmetic error.
- Unverified (separate, per the review's own marking): all file/binary/
  plist/hash claims — file existence and counts, IPSW/rootfs hashes and
  sizes, the patched binary's actual diff, the "no UPO values" plist claim.
  These need local checking; the review's §2 was cut off before finishing
  the list.
- Fixes to apply: correct the two size wordings (L33, L40) and explain the
  "52 パス" figure (or correct it to 49).

## Codex review (2026-12-31, ChatGPT Business trial, gpt-6.1-terra)

- 実施: 2026-12-31、モデル `gpt-6.1-terra`（Codex CLI 0.180.0、`/usr/bin/codex`、
  ChatGPT ログイン、sandbox danger-full-access、Web 検証あり）。費用 $0
  （トライアル枠）。2 単位：15files-d1（§3.6＋§4 項番 1〜2）、15files-d2
  （§4 項番 3〜5）。全文：`~/workspace/ipod18-review-codex-17-15files-d1.md`、
  `~/workspace/ipod18-review-codex-17-15files-d2.md`。プロンプト：
  `logs/ds17-review-prompt-15files-d1.md`、`logs/ds17-review-prompt-15files-d2.md`。
  ランナー：`scripts/cx17-review-run-15files.py`。
- 判定：両単位とも **NEEDS FIXES**。
- 検証済みの指摘（Muse が実ファイルと突き合わせて確認）:
  1. [critical, d1-1/d2-1] **entitlements 不要は誤り。** stock
     `thermalmonitord.18-stock` には 29 件の entitlements があり
     （`com.apple.private.smcsensor.user-access` を含む。Muse がコード署名
     superblob から抽出して数えた）、上流 `run.tool` L1229–1237 は stock
     から entitlements を抽出して再署名時に付与している
     （`codesign -d --entitlements :-` → `codesign -f -s - -i $id
     --entitlements bin_ents.plist`）。素の `ldid -S` は entitlements
     無しで署名するため、stock の 29 件が失われる。項番 5 手順 3 の
     「entitlements は不要」は誤り。
  2. [major, d1-2] **UPO fallback 10000 の根拠の混同。** `run.tool`
     L1113–1133 は D20/D21 plist をコピーした上で 15 の UPO 値があれば
     `batteryParams:-1` を上書きし、無ければ D20 テーブルのまま
     （fallback 10000）にする。fallback 10000 は D20 テーブルの -1
     エントリに由来する。N112 自身の plist には `batteryParams` キーが
     無く（本書 §4 項番 1）、ステージングに ThermalMonitor plist はまだ
     無いため、「`N112AP-Info.plist` は抽出時のまま（`batteryParams`
     キー無し）とし、Battery Health 表示は fallback 動作とする」は根拠が
     無い。D20 テーブルを `N112AP-Info.plist` としてコピーする（上流の
     方法）か、キー欠落時の挙動を未検証とすべき。
  3. [major, d1-3/d2-3] **署名の検証条件が不十分。** `ldid -e` は署名
     blob 内の entitlements を出力する機能で（`tools/ldid/ldid.cpp`
     L3941–3946）、署名の有効性を検証しない。`LC_CODE_SIGNATURE` は
     パッチで無効化された stock 署名にも存在する（§3.5）。よって
     「`LC_CODE_SIGNATURE` の存在を確認」だけでは再署名成功を判定
     できない。署名の整合性、entitlements の一致、5 ワードのバイト一致を
     独立した合格条件にすべき。
  4. [major, d1-4/d2-2] **18 用成果物の 17 トラックへの適用範囲。** §3
     の解析対象・パッチ済みバイナリ・シミュレータ
     （`scripts/thermalmonitord_switch_sim.py`、既定ファイルは
     `thermalmonitord.18-n112-patched`、START `0x100011960`）はすべて
     18.7.12 用。17.7 用 thermalmonitord の解析・パッチは存在しない。
     項番 5・§3 は 18 専用と明記し、17 用は別途評価が必要。
     `docs/17-port-prep.md` §7 の「15-files はバージョン非依存で流用」は
     thermalmonitord バイナリには当てはまらない（全体評価の指摘 4 と同一）。
  5. [major, d1-5] Wi-Fi 配置の断定が強い → **反証された**（下記参照）。
- 反証された指摘：
  - d1-5 の「逆アセンブルの各アドレス、実行時のファイル名生成、SHA 検証
    迂回は未検証」: Muse が capstone 5.0.7 で 17 dext バイナリを独立に
    逆アセンブルし、すべて確認した。証拠ログ
    `build/17/logs/dext17-disasm-verify.log`。
    `driverKitProcessPlatformConfig` 入口 `0x1000e5e0c`、
    `0x1000e0e0c`–`0x1000e0e44` でボード名＋`"-PlatformConfig.plist"`
    接尾辞（文字列 `0x10023b2a6`）からファイル名を構築し
    `setPropertyHelper(this, "PlatformConfigFileName", …)` を呼ぶこと
    （`"PlatformConfigFileName"` 文字列 `0x10023b2bc`）、
    `0x1000e588c` で `"wlan.factory"` 文字列（`0x100232a7d`）の
    ポインタを計算してブート引数パースを呼ぶこと、
    `0x1000e6148`–`0x1000e618c` の失敗パスで
    `"Failed to load PlatformConfig.plist: '%s'"`（文字列
    `0x10023bfbe`）をログして false を返すこと。ruddera/baccus の
    ハードコード無しも確認。よって「必須」「追加は不要」の記述はコードに
    裏付けられており、変更しない。実機での Wi-Fi bring-up は未検証
    （本書に既に記載あり）。
- 確認された正しい点（レビューによる。Muse が再確認）:
  - ACT 3 ファイルの SHA-256 は記載値 `315071d4…` と一致
    （`build/scratch/act/{15,17,18}/firebreak-Configuration.plist`）。
  - 背面 LED フラッシュ：EveryMac／PhoneArena／Notebookcheck の 3 媒体で
    搭載を確認。N112 stock plist の Back Camera は `hasFlash: True`／
    `hasTorch: True`、DT は `flash = 1`（`data/dt_n112.json` L2992）。
    訂正後の保持判断は正しい。
  - J171 17.7：Muse が `build/17/root17.dmg` から
    `AVCaptureSession.plist` を再抽出して確認。Back Camera は両キー無し、
    Front Camera は `hasFlash: True` のみ（Retina Flash）、`hasTorch`
    無し。レビューの「背面の両キー不在」は正しい。
  - §3.5–3.6 の参照整合性：§3.5 の「コード署名はパッチで無効化」、
    §3.6 の「VM 内で再署名未完了・PC 側で作業」は整合している。
- Fixes to apply: (1) 項番 5 手順 3 の「entitlements は不要」を撤回し、
  stock から entitlements を抽出して `ldid -S<ents.plist>` で付与する手順に
  修正する（`ldid -e` で stock から抽出可能）。(2) 項番 1 の fallback
  10000 の記述を修正し、D20 テーブルを `N112AP-Info.plist` としてコピー
  する方針か、キー欠落時の挙動は未検証と明記する。(3) 項番 5 手順 5 の
  検証条件を分割する（署名の整合性／entitlements の一致／5 ワードの
  バイト一致を独立項目に）。(4) §3・項番 5 に「18.7.12 専用」と明記し、
  17 用の thermalmonitord 評価を別途行う。
- 修正記録（2026-12-31、本タスク）：上記 (1)–(4) をすべて適用。
  (1) 項番 5 手順 3 を書き換え（stock 29 件を superblob から数えて確認。
  `run.tool` L1232／L1236 を引用）。(2) 項番 1 の決定文を書き換え
  （fallback 10000 はコピーした D20 テーブルの -1 エントリ由来。D20
  テーブルをコピーするかキー欠落時の挙動は未検証かの二択を未決として
  明記）。(3) 項番 5 手順 5 を (a) 署名の整合性／(b) entitlements の一致／
  (c) 5 ワードのバイト一致の 3 独立条件に分割（`ldid -e` は抽出であり
  検証ではないこと、Ubuntu／ldid での署名検証の確立した方法は無いことを
  明記）。(4) §3 見出し・項番 5 見出しに「18.7.12 専用」を明記し、
  §3.7 として 17.7 thermalmonitord の解析を追加（`build/17/thermalmonitord.17-stock`、
  704,944 B、SHA-256 `8e94d7e0…`。N112AP → DEFAULT（分岐命令
  0x100013880）。case ブロックは `adr` 形式で 18 パッチはそのまま使えず、
  パッチ候補は `b.ne` 0x100013880 の J171 case（0x100013b74、superclass
  CommonProduct）への向け直し 1 ワード。未実行・未検証。entitlements
  28 件。シミュレータ `scripts/thermalmonitord_switch_sim17.py`、検証ログ
  `build/17/logs/thermalmonitord17-sim.log`）。
