# iPhone 7 iOS 18 手法の N112 適応計画

作成: 2026-12-20。対象リポジトリ: `refs/iphone-7-7p-ios-18/`（amy-and-nicole/iphone-7-7p-ios-18、2026-12-18 公開、コミット 1 件）。
iOS 18.7.12 を iPhone 7 / 7 Plus（A10、T8010）に載せるポート。iPad 7 の iPadOS 18.7.12 userland＋カーネルを土台に、iPhone 7 自身のカーネルドライバと DeviceTree、iPhone SE 2 の iPhone 用アプリ・ファイルを重ねる。

## 結論

- 「iOS にできるか」の答えはこのリポジトリが持っている。**iOS 化は可能（実例あり）**。手法は本プロジェクトの骨格（iPad 7 ドナー、KPF、LLB パッチ、DT、fakefs/Xystem）とほぼ同じで、差分は「iPhone 用ファイルのオーバーレイ」と「カーネルへの自機ドライバ移植」の二つ。
- 流用できる部分が多い一方、**二つの硬い欠落**がある。(1) kernelcache の構築法（`kc_tool`）がリポジトリに含まれていない。prebuilt の kernelcache だけが置いてある。(2) Activation Lock。リポジトリは「15.8.8 でセットアップとアクティベーション済み」が前提で、対象の iPod はそれを満たせない。
- したがって適応計画は「ブート実証までは進める、実用化は Activation Lock のバイパス調査と切り分ける」の二段構えにする。

注意: `run.tool` のヘッダー（2026-12-09 付）には "NOTHING HERE HAS BEEN TESTED ON A DEVICE YET" とあるが、README は D101 を main test device として tested とする。ヘッダーの記述は旧版の残りとみられるが、単一コミットの新規リポジトリである点は割り引いて見ること。（2026-12-20 訂正：`run.tool` のコメントが参照する `PORT_LOG`（2026-12-07〜11）および `NOTES.md` は `refs/iphone-7-7p-ios-18/` 内に存在しない。検証記録として引用しないこと。）

## 1. リポジトリの手法（抽出）

### 全体構成

- ドナー: iPad 7（J171、Wi-Fi）iPadOS 18.7.12（22H390）の root＋SystemOS/AppOS cryptex（AEA 復号）。自機の 15.8.8 DT＋ドライバ、SE 2 の iPhone ファイルを重ねる。
- テザード起動。Mac とリポジトリのコピーが毎回必要。per-ECID ブートファイル（`boot_<ECID>/`）を使い回す。
- 前提: 対象機は iOS 15.8.8（19H422）、セットアップとアクティベーション済み、パスコード無し・Touch ID 無し。15 側のデータは保持され、18 は隣の新規システムボリュームに入る。初回は約 20GB の空きが必要。
- `run.tool` は zsh＋Mac 専用ツール（hdiutil、PlistBuddy、codesign）の 2164 行スクリプト。**VM（Linux）ではそのまま動かない。手法は流用できるが、スクリプトは Linux 版に書き直す必要がある。**

### (a) kernelcache 構築

- `run.tool` はビルド済みの `artifacts/kernelcache.im4p`（Intel モデム用）と `artifacts/kernelcache_qc.im4p`（Qualcomm モデム用）を使うだけ。**`kc_tool` のソース・バイナリはリポジトリ内に無い。**構築法はこのリポジトリからは再現できない。詳細は `docs/kc-tool-investigation.md`（2026-12-20 調査）。
- 中身（ヘッダーより）: iPad 7 18.7.12 の kernelcache＋iPhone 7 の 17 ポート最終カーネルの全 kext。display、PMU、チャージャー SN2400＋C26、ホームボタン、Touch ID（iPad 7 17.7 スタック）、haptics、audio、Prox、IOBorealisOwl。LZSS im4p。
- **注意（2026-12-20 検証で判明）：15.8.8 の kext を Darwin 24（18.7.12）カーネルにそのまま載せる前提の組み立て案は危険。** iPhone 7 ポートは 15→16→17 と追従させた「17 ポートの kext」を 18 に移植している（`run.tool` L11–14）。N112 用 kext セットを決める際は 15.8.8 kext の流用ではなく、17 ポート等を含めた現実的な供給源を再検討すること。
- 2 ビルドはモデムで使い分ける（Intel＝18 自身の ICE スタック、Qualcomm＝iPad Pro 2 17.7.11 の MAV ベースバンドスタック）。旧カーネルは `KC_FILE=` で差し替え可。`KC_ONLY=1` で kernelcachd だけの更新も可。

### (b) DeviceTree 構築（`build_dt`）

- ベースは**自機の 15.8.8 DT**（モデル名は書き換えない。userspace は iPhone の identity を見る。j171ap の im4m が DT バイトに署名するのでラップは有効なまま）。
- `dt_add17.py`（ドナーは iPad 7 17.7 DT）で 17 の新規プロパティを追加: device-tree-tag、`/filesystems` e-apfs（`--eapfs`、Enhanced APFS のスプリット User ボリュームに必須）、`/product` app-macho-architecture・partition-style、`/defaults` trm-enabled・trm-profile、`/chosen` cl4-entropy・host-os-information、`/arm-io/ave` reg（5 本目の範囲 0x07c00000/0xc000。無ければ AVE panic）。ノードは `/chosen/dynamic-object-map` と `/machine-timeouts` を移植。
- `dt_add18.py`（ドナーは iPad 7 18.7.12 DT）で 18 の新規プロパティを追加: `/chosen` darwinos-security-environment・repair-environment・repair-history・sidp-rom-manifest-hash・unrestricted-subsystem-root、`/product` has-virtualization・exclaves-enabled・has-exclaves、`/product/audio` supports-auto-mic-mode、`/defaults` serial-device（phandle。自機の `/arm-io/uart0` に向け直す。iPad の値をそのまま使うと XNU がコンソール前に止まる）、**`/device-tree` の `device-tree-tag` を 18 用に置換**。ノードは `/osenvironments` の embedded・macos・trusted-darwinos・repair（set-* 子付き）と recovery-environment/image4-allow-magazine-updates。
- 意図的に入れないもの: chrome-identifier / framebuffer-identifier（入れると userspace が端末を iPad 扱いする）、mobiledevice-min-ver、time-stamp。watch-companion は `watch-companion-off` に改名（1 だと locationd がハング）、gps-capable は `gps-capable-off` に改名。**ただし N112 の DT（`data/dt_n112.json` 実測）には `/product` の watch-companion／gps-capable も `/arm-io/uart2/gps` も元々無いため、N112 では改名の対象自体が無い。** 一方 `/arm-io/aop/iop-aop-nub/compass` は DT 上に存在する（実測）。
- 新規ノードには新しい AAPL,phandle を振り直す。

### (c) カスタム sepOS 構築（`tools/build_custom_sep.sh`）

- 素材: iPad Pro 2（j121、T8011）の 17.7 sepOS を、T8010 用にパッチして iPad 7（j171）17.7 の sepOS 鍵で再暗号化し、j171 の im4p に再ラップする。
- パッチ 3 点（LZVN 展開後の sepOS 内）: CHIPID_OFF 645980（`movw r0,#0x8011` → `#0x8010`）、CRC_OFF 2568292（CRC32 チェックの分岐を Thumb NOP NOP に）、STUB_OFF 5612（展開後チェックサム確認を ARM NOP に）。圧縮サイズフィールド（オフセット 16）も再計算。
- 鍵: SRC は j121 の復号 KBAG、DST は j171 21H16 の sepOS 鍵（`DST_IV`/`DST_KEY`、2026-12-08 に検証済み。鍵が違うと SEP ROM がノイズを復号して stage 1 で失敗する）。
- フォールバック `SEP=stock`: 純正の iPad 7 17.7 sepOS（ブートはするがホームボタンと Touch ID が動かない）。
- 17 の sepOS を 18 の userland 下で使うための追加パッチ（`build_overlay` 内）: ModuleACM（0x3404、`bl setData:type:error:` → `mov w0,#1`。18 の coreauthd が送る Stolen Device Protection 設定を 17 sepOS が拒否する問題）と lockdownd（0x177d0、`mov w9,#0x404` → `mov w9,#2`。Trust this computer の評価ポリシー変更）。いずれも ad hoc 再署名、元ファイルは `.orig` で保持。

### (d) SE 2 ファイルのオーバーレイ内容

- 取得元: SE 2 の 18.7.8 OTA（6.6GB、`get_se2_18_files` で `ipsw ota extract`＋`artifacts/se2_files_18.txt` のパス指定抽出）と 18.6.2 IPSW（Wallet 用の root イメージ）。
- 中身: `~iphone` リソース（KBLayouts_iPhone.dat＝キーボードレイアウト。iPad userland には無いので phone idiom ではキーボードが死ぬ、壁紙コレクション、CoreTelephony の `~iphone.strings`、SpringBoard の DefaultIconState`~iphone`、MobileIcons、Touch ID チュートリアル等、**`artifacts/se2_files_18.txt` は 1,010 エントリ（実測。旧記載の「約 460」は誤り）**。Mach-O や sealed bundle は含まない）、キャリアバンドル（`Carrier Bundles/iPhone`）、Phone.app（MobilePhone.app＋ボイスメール・Spotlight appex。arm64e→arm64 に `e2a` で翻訳し ad hoc 再署名）、Wallet（Passbook.app、18.6.2 IPSW から）、Journal（18.6.2。`artifacts/journal_se2_18.6.2_a10.tar.gz`）、Watch スタック（18.6.2 の Bridge.app＋約 190 のデーモン・プラグイン＋dyld キャッシュ由来の 45 フレームワーク。`launchreg` で launchd ジョブを登録。`xpcmach.dylib`＋`a10dispatch.dylib` が要る。デフォルト ON、`NO_WATCH=1` で除外）。
- FairPlay: iPad userland の fairplayd.A2 は iPhone ハードで SAP セットアップが拒否される（HTTP 500）ため、SE 2 の 18.7.8 の fairplayd.H2（`e2a` 翻訳済み、`artifacts/fairplayd.H2.se2_18.7.8_a10`）を fairplayd.A2 として差し替え。元は `.orig` で保持。

### (e) 15.8.8 からの自機ファイル（`build_overlay` の `deps/15files`）

- multitouch ファームウェア（`usr/share/firmware/multitouch`）。
- Wi-Fi ファームウェア: iPhone 7 の BCM4355 C0（`usr/share/firmware/wifi/C-4355__s-C0`。18 の dext には C1 しか無い。署名チェックは `wlan.factory=1` で回避）。
- カメラ: 自機の 15 の AVCaptureSession.plist（16 ポートで追加されたキーを足す。`plist17.py` で 17 形式に変換）と CameraSetup.plist（センサーID は自機の 15 のもの。iPhone 7: 背面 0x0303、前面 0x0314。7 Plus は望遠も）。ACTFramework の panorama 設定（自機の 12MP フレームサイズとパノラマ幅 16382）。
- オーディオ: 自機の 15 の VirtualAudio.plugin、オーディオチューニング（`/Library/Audio/Tunings/<model>`、J171/J172 はリンク）、haptics の DefaultWithFullStrength（`haptics_fullstrength.py` で自機のレイヤーから生成）。MessageProtection.plist の Kyber 鍵 2 項目を削除（17 sepOS が SEP 内 Kyber を作れず identityservicesd がトラップするため）。
- EventTimingProfiles: iPad 7 の J171 のもの（60Hz パネル）を 4 ボード分コピー（無ければ "Misconfigured Device"）。
- thermal: 自機の 15 の thermal plist から UPO 閾値（`UPOMitigationsThresholdWRa`。iPhone 7: 333）を読み、Nicole のテーブルに反映。Battery Health のため powerd（**`AppleSmartBattery` → `IOPMPowerSource` にマッチクラス変更**〔`tools/powerdfix/patch_powerd.py` L14–17 実測。旧記載の `AppleARMPMUCharger` は誤り。`AppleARMPMUCharger` は `IOPMPowerSource` の一種である旨のコメントが元コードにある〕＋バッテリ認証を "authenticated" に強制）と thermalmonitord と BatteryUsageUI（認証無し＝0 に）をパッチ。**thermalmonitord は流用不可。** 実コード（`tools/thermalfix/patch_thermalmonitord18.py` L29–31）は D101AP／D111AP／D10AP／D11AP のハッシュ値リーフ 2 箇所だけを `CommonProduct` へ分岐させており、N112AP はハッシュ値が別。switch ツリーを解析して N112AP 用のパッチを作り直す必要がある。
- ProgressUI のブートロゴ（自機の 15 の `apple-logo*~iphone.png`）。7 Plus は壁紙を 414w-736h@3x 用にリネーム・再宣言。
- AOP ファームウェア: **iPhone 7 の 15.8.8 のもの（`aopfw-t8010aop.im4p`）を使う。iPad 7 の 17 のもの（`ipad7caop`）ではない。** AOP は haptics・オーディオ・ボタンも動かす。カーネルは名前で AOP を引かないのでファイルパス（FUD/AOP.img4）が重要。
- AVE ファームウェア: 18.7.12 の `AppleAVE2FW_H9.im4p`（iPad 7 IPSW から。18 カーネルの AppleAVE2 ドライバは自リリースのファームウェアと組にする）。
- その他: MobileGestalt キャッシュリセット（rc.d）、staged_system_apps の移動（rc.d）、Wi-Fi SSH（dropbear 2222 番、鍵認証。**`artifacts/portssh_key` はリポジトリに同梱されておらず、`run.tool` が初回実行時に `ssh-keygen` で生成する**）、amsengagementd のリネーム（A10 で Settings スクロール時の CPU 25〜35% を削減）、camfix（Camera.app に弱ロード。iPadOS の AVFCapture テーブルに D10x/D11x 行が無いので SE 2（D79）行のボードグループを書き換え。7 Plus は XS 行に望遠を追加。rc.d の camfix.sh が毎ブート差し替え）、Siri の corespeechd（SensorKit 許可キーを entitlements から削除。iPad userland に SensorKit.framework が無く segfault するため。**2026-12-20 再確認：`run.tool` L1269 は read-only マウントの `rootmnt` から `.orig` へコピーしており、パッチ済みバイナリが `.orig` に入るバグは該当しない。** Linux 移植時も stock 由来の `.orig` を残すこと）。

### (f) セルラーまわり（N112 では不要。参考まで）

- `bbspoof.dylib` を CommCenter に弱ロード（liblinkguard のスロットを書き換え）。Intel は iPhone 8 兄弟（D201/D211）の無線 identity＋FDR リンク ICE17→ICE16、Qualcomm は J208AP（iPad Pro 10.5 Cellular、同じ Mav16 モデム）の identity＋iPhone 12 の phone caps。キャリアバンドルは SE 2 のもの。ベースバンドリンク（`install_baseband_links`）は FactoryData（disk0s1s5）側で ICE17→ICE16／Mav17→Mav16 と FDR ファイルのリンクを張る。

### (g) インストール（`do_install`）

- 新規 APFS ボリューム `Xystem`（`newfs_apfs -A -D -o role=r -v Xystem`。失敗時の残骸があれば再利用）。`root.dmg` を送り `apfs_invert` で反転。Preboot（disk0s1s6）を /mnt6、新ボリュームを /mnt8 にマウント。
- cryptex: `os.dmg`・`app.dmg` を `/mnt6/cryptex1/current/` に。trustcache／root_hash は `cryptex.tar` で同所に。apticket は spoof ボード（j171ap）と自機ボード 4 種（d10ap/d101ap/d11ap/d111ap）の両方にコピー（DT は spoof していないので libignition が自機ボード名で引く可能性があるため）。**N112 では `apticket.n112ap.<ecid>.im4m`（＋`apticket.j171ap.<ecid>.im4m`）が必要。** なお本プロジェクトの既存 runbook は `cryptex1/currend`＋`dyld` パッチ＋`orig-fs` スナップショット前提だが、iPhone 7 手法は `cryptex1/current`（`dyld` 無改変）＋`orig-fs` 作成なし。N112 は自機 cryptex が無いため `current` で足りる見込みだが、方式の統一は未解決事項（§4 参照）。
- overlay.tar → /mnt8、preboot.tar → /mnt6/`$preboot_folder`、cryptex.tar → /mnt6/cryptex1/current（`tar -xf -m --no-overwrite-dir`）。
- `nvram p1-fakefs-rootdev=disk1s<vol_num>`。iOS 15 の kernelcache と kernelcache.bak を削除（以後 15 はこのスクリプト経由でしか起動しない）。**ロールバック方針の統一は未解決事項。** 既存設計は可逆な `.bak` 改名だが、`run.tool` の `do_install` は `rm -f` で削除する。N112 では `.bak` 改名に統一する方針で検討すること。
- **任意で iOS 15 のシステムボリューム（disk0s1s1）を `newfs_apfs` で消去するプロンプトがある。N112 では禁止（ワイプ禁止。15 を残してロールバック経路を維持する）。**

### (h) ブート（`boot_device`）

- DFU → openra1n で Pongo.bin → `irecovery -f llb.img4`（yolodfu、非署名 LLB）→ `palera1n-macos-universal -f -p -k Pongo.bin`。
- pongoterm: `/send sep_racer` → modload → `/send sep-firmware.im4p` → `sep payload` → `sep sep_flag 0x12` → `sep pwn` → `/send checkra1n-kpf-pongo` → modload → `palera1n_flags 0x4000001` → `/send ramdisk.dmg` → ramdisk → `/send binpack.dmg` → overlay → `xargs -v wdt=-1 wlan.factory=1` → `xfb` → `bootx`。
- RD17 分割（`run_rd17`）: Apple の 17.7 Upgrade ramdisk＋rd17 ペイロード（`tools/rd17`、REAL_SPLIT v21）。gigalocker-init、Data マウント、**アクティベーションファイルのバックアップ（/portdiag/rd17-NN）**、apfs_migrator による Data→Data＋User 分割。User ボリュームが既にあれば何もしない。分割には純正の iPad 7 sepOS を使う（SEP 指定が無ければ）。**ハードゲート：`tools/rd17/rd17payload.c` の `if (!bk_files) { goto out; }` により、バックアップが 0 件だと分割自体が実行されず中断する。** `backup_activation()` は `mobile/Library/Preferences` 等も数えるため 0 件にならない可能性はあるが、fakefs マウント失敗時等で 0 件になると分割が走らない。未アクティベート機での挙動は未確認。
- 診断・更新用のモード: `PREBOOT_DIAG=1`（読み取り専用で preboot 状態を取得）、`KC_ONLY=1`（kernelcachd だけ差し替え）、`DT_ONLY=1`、`FW_ONLY=1`、`CELL_ONLY=1`、`SSH_INSTALL=1`、`NVRAM_RESET=1`、`AUTOBOOT_FIX=1`。

### (i) 依存ファイルの取得（`check_and_get_deps`）

- SSHRD_Script、sshtars、gaster、asdfugil/ipad6-ipados18 リリース 2025.11.17 の Pongo.bin／ramdisk.dmg／checkra1n-kpf-pongo／binpack.dmg、sep_racer v1.0.4（sep.lol、ハッシュ付き URL）、palera1n v2.4。
- ファームウェア: iOS 15.8.8（iPhone 7／7 Plus 両 IPSW）、iPadOS 17.7、iPadOS 18.7.12、SE 2 18.7.8 OTA（6.6GB）＋18.6.2 IPSW、iPad Pro 2 17.7（sepOS 用）。
- 取り出す部品: BuildManifest 17／18、sep-firmware.j171（17.7）、sep-firmware.j121（iPad Pro 2 17.7）、DeviceTree.j171（17.7／18.7.12、DT プロパティのドナー）、AVE18（AppleAVE2FW_H9.im4p）、AOP（iPhone 7 15.8.8 の `aopfw-t8010aop.im4p`）、DeviceTree.d10／d11、LLB.d10／LLB.d11（LLB 鍵はスクリプト内に直書き）。
- AEA 復号は blacktop の `ipsw` ツール（v3.1.754、SHA-256 固定）で Apple の鍵サービスから鍵を取得。

## 2. N112 への当てはめ

### 流用できる部分

| 項目 | 備考 |
|---|---|
| 全体骨格 | iPad 7 ドナー＋自機 DT・ドライバ＋SE 2 ファイル。Xystem／apfs_invert／cryptex 配置／`p1-fakefs-rootdev` は本プロジェクトの Xystem 設計と同一 |
| ブート手順 | DFU→openra1n→yolodfu LLB→`palera1n -fp`→sep_racer（`sep_flag 0x12`。N112 の socnum も 0x8010 で同じ分岐に入るとみられるが、これは前提であり確定ではない。`sep_racer` はバイナリのみで `0x12` のビット定義は不明、sep.lol は VM から到達不可。詳細は `docs/sep-flag-investigation.md`）→KPF→ramdisk→binpack→bootx。ブート引数 `-v wdt=-1 wlan.factory=1` もそのまま。**注意：`run.tool` の prebuilt `checkra1n-kpf-pongo` は `iPod9,1` 未対応のため、Stage C のパッチ済み自前ビルドを使うこと。** |
| カスタム sepOS のレシピ | パッチは SoC 単位（0x8011→0x8010）で N112 も 0x8010 のため、同じ `build_custom_sep.sh` が使える見込み。鍵・オフセットはスクリプト内の値を使う。**ただし「15 世代の永続データ＋Touch ID 非搭載 DT＋17 世代 iPad 7／Pro 2 sepOS＋18 userland」の組み合わせは先例ゼロの未検証事項として扱うこと。** N112 には Touch ID が無いため stock sepOS でも通る可能性はあるが、未検証。 |
| DT 手法 | 自機 15 DT＋dt_add17／dt_add18 の流儀。chrome-identifier／framebuffer-identifier を入れない、watch-companion-off、gps-capable-off、serial-device の向け直し等の勘所はそのまま使える。**ただし N112 の DT には watch-companion／gps-capable が元々無いため改名の対象は無い。** dt_add18 は `/device-tree` の `device-tree-tag` も 18 用に置換する。**e-apfs の扱いは RD17 判断とセットで決めること。** `dt_add17.py` の `--eapfs` を有効化したまま Data 未分割（User ボリューム無し）で起動すると `keybagd` が再起動する。逆に分割後に `--eapfs` 無しで起動しても壊れる。 |
| RD17 分割の考え方 | e-apfs＋Data→Data＋User。Apple の 17.7 Upgrade ramdisk＋rd17 ペイロードの流用。**`bk_files` が 0 件だと分割しないハードゲートがある（§1(h) 参照）。** アクティベーションバックアップの挙動は未確認（§3 参照） |
| userland 修正の多く | powerd（書き換え先は `IOPMPowerSource`）／BatteryUsageUI、fairplayd H2 差し替え、ModuleACM／lockdownd パッチ、corespeechd の SensorKit 除外、amsengagementd リネーム、mgcache_reset、staged_system_apps 移動、Wi-Fi SSH。**thermalmonitord は流用不可（§1(e) 参照）。N112AP 用の作り直しが必要。** |
| AVE ファームウェア | 18.7.12 の `AppleAVE2FW_H9.im4p` をそのまま使う。`dt_add17` の ave reg 5 本目も同様（N112 の ave ノードの reg 範囲は要確認） |
| EventTimingProfiles | J171 のものを N112 名でコピー（60Hz パネル）。iPhone 7 と同じ方法 |

### N112 専用に作り直す部分

| 項目 | 内容 |
|---|---|
| kernelcache | **最大の欠落。**`kc_tool` がリポジトリに無く、構築法が不明。prebuilt を流用できない（iPhone 7 用のドライバが入っている）。N112 用は別途構築法を入手するか、kext 差分から自機 kext セットを決めて組み立てる必要がある。**注意：15.8.8 の kext を Darwin 24 カーネルに載せる前提の案は危険（§1(a) 参照）。17 ポートの kext 等、現実的な供給源を再検討すること。** |
| DeviceTree | ベースを N112 の 15.8.8 DT にする。Stage B の v2 ドラフトはノード移植（osenvironments 子 4 種＋machine-timeouts＋dynamic-object-map＋amcc-ctrr-b/c/d、計 16 ノード）まで済み。残りは dt_add17／dt_add18 の PROPS 類（e-apfs、app-macho-architecture、partition-style、trm-*、cl4-entropy、host-os-information、ave reg、chosen の darwinos-security-environment 等、product の has-virtualization／exclaves、audio supports-auto-mic-mode、**`/device-tree` の device-tree-tag の 18 用置換**）の移植と、serial-device の N112 uart0 への向け直し。v2 と dt_add17／dt_add18 の突き合わせが必要。**e-apfs の扱いは RD17 判断とセットで決めること（§2 流用表の DT 手法の行を参照）。** |
| 15-files オーバーレイ | N112 の 15.8.8 から持ってくる。カメラ（8MP。センサーID は N112 の CameraSetup.plist から。iPhone 7 は背面 0x0303・前面 0x0314）、オーディオ（VirtualAudio.plugin、Tunings、haptics は Taptic Engine が無いので不要の見込み）、Wi-Fi（**BCM4345** のファームウェア。iPhone 7 は BCM4355 C0。18 の dext が baccus-2 を認識するか未確認）、thermal（N112 の ChemID／UPO 値。**thermalmonitord は N112AP ハッシュの再計算＋パッチの作り直しが必要**）、AOP（N112 自身の 15.8.8 のもの。ファイル名は IPSW で確認。iPhone 7 は `aopfw-t8010aop.im4p`）、multitouch ファームウェア、ProgressUI ロゴ。**N112 15.8.8 IPSW 自体の取得が先**（プロジェクト内には DT・LLB の抽出物のみ） |
| camfix | N112 用の行追加が必要。8MP・フラッシュ有り（背面 LED フラッシュ有り。2026-12-31 訂正：以前は「フラッシュ無し」と記載していたが誤り。15 plist の hasFlash: True／hasTorch: True のまま残す）・Portrait 無し・望遠無しに合わせる。AVCaptureSession.plist／CameraSetup.plist は N112 の 15 のものを使う。パノラマは 8MP のフレームサイズ（3264×2448）に合わせる |
| locspoof のターゲット | iPhone 7 では SE 2（Intel）／iPhone 8 D20（Qualcomm）。N112 はモデム無し・GNSS 無しのため、SE 2 identity は Intel モデムクライアントを起こす恐れがある。**N112 での locspoof 要否は未確定。** iPad identity のままだと GNSS 欠如で locationd が落ち得る一方、SE 2 identity だとモデムクライアントを起こしてハングし得る。ターゲット（N112 自身か、モデムを要求しない identity か）は要検討。locationd 自体は iPad identity だと GNSS スタック欠如で落ちるため、何らかの spoof は必要とみられる。なお `locspoof` の AOP 互換プローブ（`hook_spulib()`）は locationd 用であり Compass とは別物なので混同しないこと |
| 壁紙の論理サイズ | SE 2 は 375w-667h@2x、N112 は 320w-568h@2x。7 Plus のときのようなリネーム・再宣言が必要か要確認 |
| thermal plist | N112 の 15 の thermal plist から ChemID／UPO 値を読む（iPhone 7 は ChemID 14385、UPO 333） |
| 表示 | N112 の表示ノードはそのまま残す（`docs/display-investigation.md` と一致。iPhone 7 の手法も「自身の DT＋ドライバ」を使う）。生死は kernelcache のドライバ有無（mipi-dsim-1、lcd,pinot、display-pmu chestnut、backlight lm3534）。1136×640 はブートを止めない。映れば SpringBoard は 568×320pt で描画し iPadOS レイアウトは崩れる |

### 不要な部分（iPhone 7 固有）

- bbspoof、CommCenter 差し替え、キャリアバンドル、ベースバンドリンク、`CELL_ONLY`（モデム無し）。**ただしキャリアバンドル除外の際、非 Mach-O リソース（CoreTelephony.framework の `~iphone.strings` 等）は残す方針とする。** phone idiom で設定／UI のキー名露出を避けるため、まずリソース系は削らない。locationd の扱いは別途（§2 作り直し表の locspoof の行を参照）。
- Phone.app（MobilePhone.app）、Wallet／Passbook（NFC 無し）、Touch ID 関連、BiometricKitUI。**Touch ID 関連はファイル除外の有無に関わらず、iPad 7 の 18 ルートと 17 sepOS が Touch ID 搭載機前提のため、mesa 不在の N112 で `biometrickitd`／`coreauthd`／Setup Assistant が引っかからないか検証が必要。**
- ccfix（7 Plus の Control Center 専用。N112 は 320pt。レイアウトがどう出るかは未確認だが ccfix の対象外）。
- Watch スタック（iPod は Watch ペアリング不可。`NO_WATCH` 相当）。Journal は任意（入れてもよいが必須ではない）。**警告：`NanoUniverse.framework`・`WatchFacesWallpaperSupport.framework`・`NanoTimeKit.framework` は Watch 本体ではなくロック画面の Astronomy／Kaleidoscope 壁紙アートのため残すこと。誤って削ると PosterBoard がクラッシュループし、万華鏡が黒画面、天体が欠落する（`run.tool` L1002–1004）。**
- dmfix／Compass（磁気センサー無しなら不要。**DT 上には `/arm-io/aop/iop-aop-nub/compass` が存在する（実測）ため、ハードウェアの有無は別途確認すること。** iPod touch 7 にコンパスの有無は仕様で確認すること）。
- 7 Plus 用の壁紙リネーム、7 Plus 用の telephoto 処理。
- カスタム sepOS の必然性は低い（Touch ID・ホームボタンの SEP 機能が無いため、stock sepOS でもブート可の見込み。ただし sep_racer＋sep payload 自体はブートチェーンに必要）。

### iPod 固有の有利な点

- モデム・Touch ID・GPS が無い分だけオーバーレイと修正が軽い。
- ホームボタンは SEP 非依存（Touch ID が無い）。sepOS まわりの要求が iPhone 7 より低い。
- Wi-Fi 専用のため、セルラーまわりの不確定要素が一切無い。

## 3. Activation Lock の評価

### 前提の不一致

リポジトリは「iOS 15.8.8 でセットアップとアクティベーション済み」が前提。対象の iPod はジャンク購入で Activation Lock あり、前所有者の Apple ID 無し。**この前提を満たせない。**

### 引っかかる場所

1. **RD17 分割時のアクティベーションファイルのバックアップ。** 分割ペイロードはアクティベーションファイルをシステムボリューム（/portdiag/rd17-NN）にバックアップする。未アクティベート端末ではバックアップ対象が存在しないか不完全とみられる。**致命的な注意：`rd17payload.c` の `if (!bk_files) { goto out; }` により、バックアップが 0 件だと分割自体が実行されず中断する。** `backup_activation()` は `mobile/Library/Preferences` 等も数えるため 0 件にならない可能性はあるが、fakefs マウント失敗時等で 0 件になると分割が走らない。未アクティベート機で `activation_records` 不在のまま分割して問題ないかも未確認。
2. **18 初回起動時の Setup Assistant によるアクティベーション要求。最大の問題。** 18 の Setup Assistant は Apple のサーバーとアクティベーションを確認する。Activation Lock がある端末は前所有者の Apple ID を要求される。インストール・ブートチェーン自体はアクティベーションを検査しない（SSH ramdisk 経由のため）ので、ブートまでは進む見込みだが、ホーム画面には到達しない。
3. インストール自体は進む。`run.tool` のインストールフローにアクティベーションの確認は無い。

### 結論

- **ブート実証（SpringBoard／アクティベーション画面まで）は可能見込み。実用（ホーム画面で使える状態）は Setup Assistant のバイパスなしには不可。**
- したがって本プロジェクトの目標を二段に分ける。第1段：ブート実証（18 が上がることの確認）。第2段：実用化（Setup Assistant バイパス）。第2段は別トラックとし、実用化を約束しない。

### 回避の見込み

| 方法 | 評価 |
|---|---|
| SSH 経由の Setup Assistant スキップ（Setup.app の無効化・SetupDone 設定等の脱獄コミュニティの既知手法） | 有効性は iOS 18.7.12 では未確認。別途調査が必要。Wi-Fi SSH が入れば試せる位置にはある |
| checkm8 系のアクティベーション・バイパスツール（ramdisk 経由でアクティベーションレコードを注入する類） | 存在は知られているが 18 での動作は未確認。本リポジトリの範囲外。採用の判断は別途 |
| 前所有者の Apple ID | 入手不可。ジャンク購入で所有者不明 |
| Apple への解除申請 | 購入証明が無いため不可 |
| （参考）iPhone 7 プロジェクト側の立場 | 「Activation has to be done on iOS 15 before the install」と明記し、解決策は提示していない |

付記: パスコード無しが前提。対象端末のパスコード状態は実機準備時の確認事項とする（G-4 バックアップと合わせて確認）。

## 4. 次の作業の優先順位（VM 内で完結）

（2026-12-20 検証で入れ替え。kernelcache 展開と表示ドライバ確認を最優先にし、kc_tool 特定は並列とする。）

1. **iPad 7 18.7.12 IPSW から kernelcache を展開し、表示ドライバ 4 件（mipi-dsim-1、lcd,pinot、display-pmu chestnut、backlight lm3534）の有無を確認する。** `docs/display-investigation.md` の決着点。低コストで表示の可否に白黒がつく。**（2026-12-20 完了：`docs/display-investigation.md` §4。mipi-dsim-1 有り、lcd,pinot 無し、display-pmu chestnut 無し、backlight lm3534 有り。kernelcache は FAT＋MH_EXECUTE＋`__PRELINK_*` 形式。）** 同時に `refs/iphone-7-7p-ios-18/artifacts/kernelcache.im4p` との kext 差分も調べ、`kc_tool` がどう注入したかの手がかりを得る。**（kext 差分は未実施。親が後で実施。）**
2. **kernelcache 構築法の特定（1 と並列可）。** `kc_tool` の所在を特定する（同作者の別リポジトリ、iPad Pro 2 ポート、asdfugil のツール類を当たる）。**（2026-12-20 完了：`docs/kc-tool-investigation.md`。`kc_tool` は作者の非公開ツールと判明。次は作者への問い合わせ、または `tools/iphonese-ios16/patchsrc/kextport.c` を出発点とする自前構築。）** 無ければ、**15.8.8 kext の流用は危険なため**、iOS 17 ポート等を含めた現実的な供給源を再検討する。
3. **ブート必須部品のブロッカー解消。** `sep_racer` v1.0.4 の別経路入手（sep.lol は VM から到達不可）、G-7（Pongo.bin／jbinit ramdisk.dmg／binpack.dmg）の承認・準備、Stage C のパッチ済み自前 KPF の確認（**`run.tool` の prebuilt `checkra1n-kpf-pongo` は `iPod9,1` 未対応**）。
4. **N112 15.8.8 IPSW の取得と 15-files の抽出（前倒し）。** カメラ・オーディオ・Wi-Fi（BCM4345）・thermal・AOP・multitouch・ProgressUI。センサーID・ChemID・UPO 値の読み取りを含む。**thermalmonitord の N112AP ハッシュ再計算もここで前倒しする。**
5. **dt_add17／dt_add18 の N112 移植と方式統一。** ベースは N112 15 DT。Stage B v2 ドラフトと突き合わせ、PROPS 類の追加と serial-device の N112 uart0 への向け直しを行う。chrome-identifier／framebuffer-identifier は入れない。**方式統一の未解決事項：** `cryptex1/current`（iPhone 7 手法）vs `cryptex1/currend`＋`dyld` パッチ＋`orig-fs`（既存 runbook）、kernelcache の `rm -f` 削除 vs `.bak` 改名、e-apfs の扱い（DT 設計と RD17 判断はセットで決めること）。**`run.tool` のスライス番号決め打ち（Preboot=disk0s1s6、FactoryData=disk0s1s5）は N112 での実機確認が必要**（既存設計の「決め打ち禁止」原則と矛盾する）。`run.tool`（macOS 専用：hdiutil／PlistBuddy／codesign／lsbom／e2a）を Linux VM に移植する際の代替ツール（ldid 等）の見積もりもここで行う。
6. **SE 2 オーバーレイの N112 版リスト作成。** KBLayouts_iPhone.dat、`~iphone` リソース、壁紙の 320w-568h 問題。Phone／Wallet／Watch は除外。Journal は任意。FairPlay H2 は維持。**`NanoUniverse`／`WatchFacesWallpaperSupport`／`NanoTimeKit` は残すこと。非 Mach-O リソースは保守的に残すこと。**
7. **RD17 分割の N112 適応。** Apple の 17.7 Upgrade ramdisk＋rd17 ペイロードの流用。**`bk_files` ハードゲートと未アクティベート時の挙動を精査すること。**
8. **カスタム sepOS の検証準備。** j121 17.7 sep-firmware＋j171 17.7 sep-firmware＋鍵。`build_custom_sep.sh` の流用可否を確認する。stock sepOS でもブート可の見込みのため、優先度は kernelcache・DT より低い。
9. **Activation Lock：Setup Assistant バイパスの調査。** 実用化の約束なし。第1段（ブート実証）とは切り分ける。**第1段の達成基準を「アクティベーション画面表示または SSH 到達」と明確に定義する。**
10. **runbook 更新。** `docs/xystem-build-runbook.md` に iOS 化の分岐（SE 2 オーバーレイ、15-files、DT の dt_add17／18 相当）を追加する。

未確認事項（いずれも実機前ゲートで確認）：対象個体のパスコード有無、`Data` マウント可否、BCM4345（`baccus-2`）を 18 の `AppleBCMWLAN` dext が認識するか（Wi-Fi SSH の生命線）。

## 参考

- `refs/iphone-7-7p-ios-18/README.md`、`run.tool`（2164 行）、`tools/build_custom_sep.sh`、`tools/dt_add17.py`、`tools/dt_add18.py`、`artifacts/se2_files_18.txt`
- `docs/display-investigation.md`（N112 の表示ノードはそのまま残す、DT にパネルタイミング無し、表示の生死は kernelcache のドライバ有無）
- `docs/sep-flag-investigation.md`（N112 の socnum 0x8010、sep_racer v1.0.4、sep_flag 0x12）
- `docs/NEXT_STEPS.md` Stage B（DT ドラフト v2、移植ノード 16 件、221 PASS／0 FAIL）
- `docs/PRE_DEVICE_READINESS.md`、`docs/xystem-build-runbook.md`、`docs/fakefs-xystem-design.md`

## 訂正履歴（Antigravity 検証 2026-12-20）

- powerd の書き換え先を `AppleARMPMUCharger` → `IOPMPowerSource` に訂正（`tools/powerdfix/patch_powerd.py` L14–17 実測）。
- thermalmonitord を「流用可」から「流用不可」に訂正。N112AP はハッシュ値が別のため作り直しが必要。
- DCP の位置づけを訂正。T8010 世代に独立した DCP は存在しない（`docs/display-investigation.md` §2 も訂正）。表示の生死は 4 ドライバの有無にかかる、という結論は維持。
- kernelcache 構築の 15.8.8 kext 流用案は危険と明記。iPhone 7 ポートは 17 ポートの kext を 18 に移植している。
- `se2_files_18.txt` は 1,010 エントリ（旧記載「約 460」は誤り）。`PORT_LOG`／`NOTES.md` はリポジトリ内に存在しない。`portssh_key` は同梱されず `run.tool` が初回に生成する。
- apticket は `apticket.n112ap.<ecid>.im4m`（＋j171ap）が必要と明記。
- sep_flag の記述を弱めた（断定寄りの「流用できる」→前提としての扱い）。「15 世代永続データ＋Touch ID 非搭載 DT＋17 世代 sepOS＋18 userland」は先例ゼロの未検証事項と明記。
- Watch 除外の警告を追加（NanoUniverse 等は壁紙アートのため残す）。locationd／キャリアバンドルの注意を追加。RD17 の `bk_files` ハードゲート、e-apfs と Data 分割の結合、方式矛盾（`current` vs `currend`、`rm -f` vs `.bak`、スライス番号決め打ち）を未解決事項として明記。優先順位を入れ替え（kernelcache 展開・表示ドライバ確認を最優先、kc_tool 特定は並列）。
- **再確認で検証指摘が誤読と判明した件：** corespeechd の `.orig` について、検証は「パッチ済みバイナリを `.orig` に退避するバグ」としたが、実コード（`run.tool` L1269）は read-only マウントの `rootmnt` からコピーしており `.orig` には stock が入る。バグは該当しない。Linux 移植時も stock 由来の `.orig` を残すこと。
