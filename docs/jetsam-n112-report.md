# N112 用 jetsam plist 作成レポート

作成: 2026-12-18。土台: iPadOS 18.7.12 (22H390) rootfs から抽出した
`com.apple.jetsamproperties.J171.plist`（バイナリ plist、121,469 バイト）。
生成スクリプト: `scripts/make_n112_jetsam.py`（再現可能）。
成果物: `build/rootfs/n112-jetsam/com.apple.jetsamproperties.N112.plist`
（バイナリ plist、49,166 バイト）。
状態: implemented / statically verified。実機での受理とチューニングは
needs-device-verification。

## 1. 土台の確認（実測）

- 18 rootfs の `/System/Library/LaunchDaemons` 内の jetsamproperties は
  J171・J172 の2点のみ。N112 用は存在しない（APFS 抽出で再確認）。
- J171 と J172 はパース後の内容が完全一致（バイト列は bplist のシリアライズ差のみ）。
  ファイル名以外に J171 固有の識別子は内容に含まれない。
  よって土台は J171（Wi-Fi モデル、N112 も Wi-Fi のみ）で正しい。
- 構造：トップキー `Version4`、カテゴリ 11 個（Angel / App / Daemon / DriverKit /
  Extension / ExternalExtension / System / SystemApp / SystemXPCService /
  XPCService / iOSAppOnMac）、各カテゴリに Default / Override。
  J171 には SpringBoard の明示エントリは無い。

## 2. 調整方法（2GB 前提へのスケーリング）

iPad 7（J171）は 3GB RAM、iPod touch 7（N112）は 2GB RAM。
MB 単位のプロセス別メモリ上限を **2/3 倍**（RAM 比）にスケールし、
四捨五入、最小 1 とした。18 rootfs 内に 2GB 機のプロファイルは存在しないため、
2GB 機の実測値の転用はできず、線形スケールが最良の推定であることを明記する。

スケール対象キー（正の整数値のみ。-1＝無制限は変更しない）：
ActiveHardMemoryLimit、ActiveSoftMemoryLimit、InactiveHardMemoryLimit、
InactiveSoftMemoryLimit、DarkBootSystemUIHardLimit、
ExternalExtension_NonUIHardMemoryLimit、ExternalExtension_UIHardMemoryLimit、
PosterProvider_*SoftMemoryLimit（6キー）。

スケールしないもの（理由付き）：
- UserReclaimableLimit（65）、KernelHighWaterMark（82）：総 RAM に対する割合のため。
- AddressLimit（16508780544 バイト）：仮想アドレス空間の上限で、物理 RAM と無関係。
- LogicalWritesLimit（1024）：フラッシュ書き込み量の予算で、RAM と無関係。
- HardPortLimit / SoftPortLimit：Mach ポート数の上限。
- MallocMaxMagazines：malloc の設定値。
- ThreadLimit、JetsamPriority：優先度・スレッド数で RAM 量と無関係。
- 全ての bool / 文字列値。
- エントリの追加・削除は一切しない（SpringBoard の明示エントリ等は発明しない）。

## 3. 検証結果（静的）

- スケール適用エントリ：1,483 件。変更されたリーフ値：1,481 件
  （差の 2 件は 1MB→1MB で丸めにより不変）。
- 構造（キー集合・型）は J171 と完全一致。
- スポットチェック：wifid ActiveSoft 17→11、InactiveHard 11→7、
  WebKit.GPU ActiveSoft 300→200、WebKit.Networking 840→560、
  securecapture 1700→1133、media-picker 650→433、
  DarkBootSystemUIHardLimit 150→100、UserReclaimableLimit 65・
  KernelHighWaterMark 82 は不変。-1（無制限）の件数は不変。
- 出力はバイナリ plist（`bplist00`）で、元ファイルと同じ形式。

## 4. 配置方法（実機手順への組み込み）

- Xystem ボリュームの `/System/Library/LaunchDaemons/` に
  `com.apple.jetsamproperties.N112.plist` として配置する。
  J171/J172 の元ファイルは残す（削除しない）。
- ファイル名の識別子が `N112` であることが、システムに当該機種用として
  認識される条件とみられる（命名規則からの推定）。

## 5. 未検証・リスク

1. **ボード ID による選択機構**：システムがどの jetsamproperties ファイルを
   読むかの決定機構は未確認。libMobileGestalt の抽出結果では iPod9,1 / N112 の
   機種定義文字列は存在せず、定義は DeviceTree 等の別経路とみられる。
   N112 ファイルが読まれない場合、システムはデフォルト（J171 相当の 3GB 調整値
   または汎用デフォルト）にフォールバックする可能性がある。
   フォールバックしても起動自体はする見込みだが、3GB 調整の上限値では
   2GB 機でメモリ逼迫時の jetsam キルが荒くなる可能性がある。
2. **線形スケールの妥当性**：2/3 スケールは推定であり、Apple の 2GB 機の実測値ではない。
   初回起動後の挙動（SpringBoard やアプリの jetsam キル頻度）を見て調整が必要な
   可能性がある。調整時は本スクリプトの係数・対象キーを変えて再生成する。
3. **SpringBoard の明示エントリ無し**：J171 と同じく無し。SpringBoard は
   Default/Global の規定値で動く。2GB 機で SpringBoard が重い場合の調整は
   実機観測後の課題とする。

## 出典

- 土台ファイル：18.7.12 rootfs 復号イメージから APFS 抽出
  （`tools/apfs-extract/`、docs/stageA-rootfs-report.md 追記3）
- 生成スクリプト：`scripts/make_n112_jetsam.py`
