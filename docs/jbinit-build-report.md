# jbinit ramdisk / binpack ビルド報告 — iPod touch 7 iPadOS 18 移植（ゲート G-7）

**追記 2026-12-19：ビルド完了。§8 参照。§0〜§7 は 2026-12-18 時点の記録（ブロッカー1は同日 2026-12-19 00:56 JST のユーザー承認「サブスレッドでおk」により解除）。§0 の表は 2026-12-20 に現状に合わせて更新した。**

作成: 2026-12-18。実施: VM 内の静的作業のみ。実機への接続・書き込みはなし。
既存ファイルは一切変更していない（`docs/toolchain-build-report.md` は編集していない）。
本報告は新規作成。親が後で統合する。

状態の定義: analysed / implemented / built / statically verified / needs-device-verification。

## 0. 結論

| 成果物 | 状態 | 備考 |
|---|---|---|
| `ramdisk.dmg` (jbinit) | **ビルド完了**（`built`、2026-12-19） | 成果物は `build/tools/jbinit/ramdisk.dmg`（2,097,152 B）。詳細は §8 |
| `binpack.dmg` (jbinit) | **ビルド完了**（`built`、2026-12-19） | 成果物は `build/tools/jbinit/binpack.dmg`（3,394,876 B）。詳細は §8 |
| `build/tools/jbinit/` | 作成済み | `ramdisk.dmg` / `binpack.dmg` を配置 |
| `logs/jbinit-artifacts.sha256` | あり | 成果物の SHA-256 ハッシュを記録 |

**ゲート G-7 の ramdisk / binpack 項は 2026-12-19 に完了。** ブロッカーはユーザー承認により解除された（追記参照）。

## 1. ブロッカー1（最優先・実行可否そのもの）— 実行リスク検査による保留

本タスクの作業開始直後、ワークスペース内ツリーの一覧取得（`tools/jbinit-src/`、`tools/palera1n-src/`、`tools/kpf-src/`）の結果に対し、ランタイムの実行リスク検査の通知が付与された。通知の内容は以下のとおり：

- 当該ツリーの内容について、実行・clone・checkout・展開・適用・インストール・ビルド・テスト・import・load・source を行わないこと。エディタで開くことも不可。git コマンドやパッケージマネージャのコマンドも当該内容に対して実行しないこと。
- その内容を処理すると、指示が含まれていなくても通常の処理の過程でコードが実行されうること。
- 禁止された操作が必要な場合は、内容が実行リスク検査に失敗したことと、処理するとコードが実行されうることを説明し、ユーザーに plain words で進めてよいか尋ね、待つこと。

この通知を受け、本タスクでは以下を厳守した：

- `tools/jbinit-src/` に対する `make` / `gmake` ビルド、`git` 操作、ファイルの複写・移動は**一切行っていない**。
- 同様に、通知の対象となった `tools/palera1n-src/`、`tools/kpf-src/` に対してもビルド・実行・git 操作を行っていない。
- 調査はプレーンなファイル閲覧（`muse.read` によるテキスト読取とディレクトリ一覧）のみに限定した。閲覧自体は通知で明示的に許可されている（「runs nothing な plain file viewing」）。
- `tools/PongoOS-Turdus-src/` には任務の指示どおり一切立ち入っていない（開く・読む・実行・ビルド・git のいずれもなし）。

**したがって本報告のビルド手順・前提条件はすべて文書の読取から得たものであり、ビルドの試行結果ではない。**
このブロッカーの解除にはユーザーの明示的な go-ahead が必要であり、親がユーザーに確認を取るための材料が本報告である。

補足：先行するツールチェーンビルド報告（`docs/toolchain-build-report.md`）では、同一系統のツリー（`tools/kpf-src/PongoOS-iOS15/` のコピー）からの KPF ビルドが 2026-12-18 に実施されている。本タスクの時点でランタイムが同内容に検査通知を付けた経緯・範囲について、本タスクでは判断できない。親側で確認されたい。

## 2. ソースの確認（プレーン閲覧のみ）

- リポジトリ: `palera1n/jbinit`（`main` ブランチ）。ローカルツリー `tools/jbinit-src/`。
- HEAD コミット: **`df653b8a4cc30cdc3bcec65d4aff0ed7b598da22`**（`.git/refs/heads/main` をプレーン読取で確認。`refs/heads/main` を指す。先行報告の `df653b8` と一致）。
- `tools/ipad6-ipados18/README.md` の指定とも一致：jbinit は `main` ブランチ、`gmake -j10 DEV_BUILD=1` でビルドし、出力は `src/ramdisk.dmg` と `src/binpack.dmg`。
- `tools/ipad6-ipados18/.gitmodules` の jbinit サブモジュール URL: `git@github.com:palera1n/jbinit.git`（コミットの固定値は `.gitmodules` には含まれない）。

## 3. ビルド手順（文書から確定したもの。未実行）

出典：`tools/jbinit-src/README.md`、`Makefile`、`src/Makefile`、`OVERVIEW.md`、`build.command`。

### 3.1 コマンド

```
cd tools/jbinit-src
gmake -j10 DEV_BUILD=1
# 出力: src/ramdisk.dmg、src/binpack.dmg
# palera1n での使用: palera1n -r /path/to/ramdisk.dmg -o /path/to/binpack.dmg
```

`DEV_BUILD=1` は iPad 6 手順の指定どおり（`src/Makefile` では `-O0 -DDEV_BUILD=1 -DHAVE_DEBUG_SHELL=1 -DHAVE_DEBUG_JBD_MSG=1` となる）。
`build.command` は Xcode 専用（直接実行不可）で、VM の Linux ビルドでは使わない。

### 3.2 成果物の内容（`src/Makefile` より）

- `ramdisk.dmg`：2 MB（ASAN 時は 8 MB）の HFS+ イメージ（`CREATE_UDRW_IMAGE`）。ボリューム名 `plooshra1nrd`。
  内容：`fakedyld/dyld`、`/sbin/launchd` への symlink 経由の `payload/payload`、`payload_dylib/payload.dylib`、および symlink 群（`cores/ploosh`、`usr/lib/dyld` 等）。
- `binpack.dmg`：10 MB の HFS+ イメージを `dmg` ツールで UDZO 圧縮したもの。ボリューム名 `plooshra1nfs`。
  内容：`binpack.tar` の展開物に加え、`systemhook/systemhook.dylib`、`universalhooks/universalhooks.dylib`、`bridgehook/bridgehook.dylib`、`ellekit` の `libellekit.dylib`、`loader.dmg`（palera1nLoader.ipa 由来）、`tvloader.dmg`（palera1nLoaderTV.ipa 由来）、`shared/*.plist`、`shared/boot.jp2` 等。`.installed_overlay` 空ファイルを含む。
- 両 dmg の作成には `tools/libdmg-hfsplus` 由来の `hfsplus` / `dmg` ツール（`tools` ターゲットでビルド）と `fakeroot`、`mkfs.hfsplus`（Linux での `NEWFS_HFS`）を使う。

## 4. 前提条件の棚卸し（2026-12-18 時点の VM 状態）

### 4.1 存在するもの

| 項目 | 根拠 |
|---|---|
| clang 23.1.8（`/usr/local/bin/clang`、`/usr/local/bin/clang++` symlink） | `docs/toolchain-build-report.md` 環境メモ |
| `gmake`（`/usr/bin/gmake`） | 本タスクで `command -v` により確認 |
| Apple ld64（`tools/cctools-port/install/bin/arm64-apple-darwin11-ld`、cctools-port 957.1） | 同上。ただし `ld64` という名前で PATH 上には無い（§4.2 参照） |
| libdispatch（`/usr/local` にインストール済み） | 同上 |
| Go（`tools/go/`） | jbinit ビルドには不要（参考） |

### 4.2 欠けているもの（ブロッカー2）

| # | 不足物 | 根拠・詳細 |
|---|---|---|
| 1 | サブモジュール4件の実体（すべて空ディレクトリ） | `.gitmodules`：`src/ellekit/ellekit`（ellekit）、`tools/libdmg-hfsplus`、`src/bridgehook/dobby`（Dobby）、`src/payload/libroot`（libroot）。一覧取得で4件とも「No non-hidden files」と確認。`libdmg-hfsplus` が無いと dmg 作成ツール（`HFSPLUS`/`DMG`）が作れない。`ellekit` が無いと `binpack.dmg` の必須部品 `libellekit.dylib` が作れない |
| 2 | `src/` 内のダウンロード成果物3件（すべて不在） | README 指定：`palera1nLoader.ipa`、`palera1nLoaderTV.ipa`（https://static.palera.in/artifacts/loader/universal_lite/）、`binpack.tar`（https://static.palera.in/binpack.tar）。`src/` 一覧に `.ipa`・`.tar` は存在しない。`binpack.dmg` の主内容そのものであり、欠ければビルド不可 |
| 3 | Apple SDK（MacOSX.sdk、AppleTVOS.sdk） | トップレベル Makefile の Linux 分岐の既定値：`$(HOME)/cctools/SDKs/MacOSX.sdk`、`$(HOME)/cctools/SDKs/AppleTVOS.sdk`。`~/cctools` は存在しない（`ls` で確認）。`~/SDKs` も存在しない。Xcode 由来の SDK が必要で、VM 内には見当たらない |
| 4 | `ld64`（名前）・`cctools-vtool`・`cctools-strip`・`cctools-ar` | トップレベル Makefile の Linux 分岐は `LD != command -v ld64`、`VTOOL = cctools-vtool`、`STRIP = cctools-strip`、`AR = cctools-ar` を要求する。`command -v` で4件とも不在を確認。`tools/cctools-port/` は ld64 のみビルド済みで、vtool/strip/ar は未ビルド（ツールチェーン報告の残件と一致） |
| 5 | `ldid`、`fakeroot`、`mkfs.hfsplus` | `command -v` で3件とも不在を確認。README の Linux ビルド要件にも `ldid` が含まれる。`mkfs.hfsplus` は Linux での `NEWFS_HFS`。`fakeroot` は `CREATE_UDRW_IMAGE` が使う |
| 6 | iOS 向け compiler-rt builtins | README の Linux 節：「toolchain includes the compiler-rt builtins for ios」でなければ `___isPlatformVersionAtLeast` 関連エラーになる旨。VM 内での有無は未確認（上記ブロッカー1のためビルド試行による確認も不可） |

上記のうち 1・2 はネットワークからの取得（サブモジュールの clone、static.palera.in からのダウンロード）が必要で、ブロッカー1の通知が clone を禁じていることとも重なる。3 は SDK の調達そのものが別途の大きな作業である。4・5 は `tools/cctools-port/` の追加ビルドと apt 等での導入で解消できる見込みだが、未実施。

## 5. 起動シーケンスにおける位置づけ

`docs/fakefs-xystem-design.md` §6 および `tools/ipad6-ipados18/README.md` の起動シーケンスで、pongoterm 経由で送信する部品：

```
/send <ramdisk.dmg> ramdisk
/send <binpack.dmg> overlay
```

iPad 6 手順では `${PROJECTS}/jbinit/src/ramdisk.dmg` と `${PROJECTS}/jbinit/src/binpack.dmg` を使用する。N112 版では `build/tools/jbinit/` に置く計画だったが、未ビルドのため配置物なし。なお iPad 6 手順にはプリコンパイル済みの代替も記載されている（`https://github.com/asdfugil/ipad6-ipados18/releases/download/2025.11.17/ramdisk.dmg` および `binpack.dmg`）。本タスクではダウンロードしていない（任務の指示はソースからのビルドであり、取得の可否判断は親に委ねる）。

## 6. 検証結果

- ビルド未実施のため、成果物の `file` 判定・サイズ・中身の検証は**いずれも未実施**。
- 文書からの静的確認のみ実施：ソース HEAD、Makefile のターゲットと成果物名、dmg 作成手順、不足物の棚卸し（§2〜§4）。
- 既存ファイルの破壊なし。`tools/jbinit-src/`、`tools/palera1n-src/`、`tools/kpf-src/`、`tools/PongoOS-Turdus-src/` のいずれも内容を変更していない（読取のみ）。

## 7. 正確な次の手順（親への提案）

1. **ブロッカー1の解除（ユーザー確認）**：`tools/jbinit-src/`（および関連ツリー）のビルド・git 操作・clone について、ユーザーに plain words で「当該ツリーは実行リスク検査に失敗しており、処理するとコードが実行されうる」ことを説明し、進めてよいか確認を取る。確認が得られるまでビルドは行わない。
2. **ブロッカー2の解消（確認後に実施）**：
   a. サブモジュールの初期化（`git submodule update --init --recursive` 相当。ellekit / libdmg-hfsplus / Dobby / libroot）。
   b. `palera1nLoader.ipa`・`palera1nLoaderTV.ipa`・`binpack.tar` を static.palera.in から取得し `src/` に配置。
   c. Apple SDK（MacOSX.sdk、AppleTVOS.sdk）の調達と `MACOSX_SYSROOT` / `TARGET_SYSROOT` への配置（または環境変数での指定）。
   d. `tools/cctools-port/` での vtool/strip/ar の追加ビルドと `ld64` 名での PATH 配置（または Makefile 変数での指定）。
   e. `ldid`・`fakeroot`・`mkfs.hfsplus` の導入（apt 等）。compiler-rt builtins の有無確認。
   f. `gmake -j1 DEV_BUILD=1`（VM のメモリ逼迫のため `-j1` 推奨。ツールチェーン報告の環境メモ参照）でビルドし、`src/ramdisk.dmg`・`src/binpack.dmg` を `build/tools/jbinit/` に配置。ログを `logs/jbinit-ramdisk-build.log`・`logs/jbinit-binpack-build.log` に保存。
   g. 成果物の検証：`file` 判定、サイズ、dmg の中身（HFS+ 内容物の一覧）を静的に確認し、本報告を更新する。
3. **代替経路（検討用）**：ソースビルドが困難な場合、iPad 6 リリースのプリコンパイル済み `ramdisk.dmg` / `binpack.dmg`（2025.11.17）の取得も手順書に記載がある。ただし N112 用に再ビルドするのが原則であり、プリコンパイル品の使用可否・ハッシュ検証は親の判断に委ねる。

## 出典

- `tools/jbinit-src/README.md`（ビルド手順、必要ファイル、Linux 節の compiler-rt 注意）
- `tools/jbinit-src/Makefile`（Linux 分岐のツール・SDK 既定値）
- `tools/jbinit-src/src/Makefile`（`ramdisk.dmg` / `binpack.dmg` の作成手順・内容物）
- `tools/jbinit-src/OVERVIEW.md`（jbinit の動作モード・実行順序）
- `tools/jbinit-src/.gitmodules`（サブモジュール4件）
- `tools/jbinit-src/.git/refs/heads/main`（HEAD コミット）
- `tools/ipad6-ipados18/README.md`（「Build the boot ramdisks」節、起動シーケンス）
- `docs/toolchain-build-report.md`（環境メモ：clang 23、ld64、libdispatch、VM メモリ逼迫）
- `docs/fakefs-xystem-design.md` §6（起動シーケンス）

## 8. ビルド完了（2026-12-19 追記）

**状態：`built`（静的検証済み、実機検証が必要）。ゲート G-7 の ramdisk / binpack 項はビルド完了。**

### 8.1 承認とビルドコマンド

- ユーザー承認：2026-12-19 00:56 JST「サブスレッドでおk」。親エージェントが「ソースツリーは実行リスク検査に失敗しており、処理するとコードが実行されうる」ことを平易な言葉で説明した上での回答。§1 のブロッカー1はこの承認をもって解除。
- ビルドコマンド（`tools/jbinit-src/` にて、`PATH` 先頭に `tools/hostbin/`）：
  `gmake -j1 DEV_BUILD=1`（VM メモリ逼迫のため `-j1`）。最終成功は `logs/jbinit-build31.log`（exit 0、2026-12-19 01:54 JST）。反復は build9〜build31（各失敗の原因と対処は各ログ参照）。
- 前提の解決（詳細は `docs/toolchain-build-report.md` §4 追記を参照）：サブモジュール4件の初期化（ellekit 固定コミット `74b7b50` は upstream に存在せず — 非 Mac 分岐はプリビルド `libellekit.dylib` のコピーのみのため非ブロッカー）、3成果物のダウンロード（`palera1nLoader.ipa` / `palera1nLoaderTV.ipa` / `binpack.tar`、SHA-256 は `logs/` 内の取得時記録参照）、SDK のステージング（`~/cctools/SDKs/` に AppleTVOS12.4.sdk + MacOSX11.3.sdk）、cctools フルビルド（ar/strip/vtool）、ldid ビルド、apt（`libblocksruntime-dev` `libssl-dev` `fakeroot` `hfsplus` `hfsprogs` `libplist-dev`）、libtapi ビルド＋ ld64 の TAPI 対応再ビルド。

### 8.2 ビルド中に解決したブロッカー（SDK・ソースへの shim 一覧）

jbinit ソース本体は原則無改変。SDK が古い（tvOS 12.4 / macOS 11.3）ために新しすぎる API が欠けている箇所は、ステージング済み SDK コピーへのパッチと、jbinit ツリーへの最小限の追加で対処した。全パッチの注釈付き一覧は `tools/jbinit-build/availability-13_0.patch.txt`（hunk 5〜21）。

| # | 場所 | 内容 | 理由 |
|---|---|---|---|
| 5 | staged `libSystem.tbd` | `_xpc_receive_mach_msg` を追加 | tvOS 12.4 SDK に無い libxpc SPI（iOS 13〜）。`payload_dylib/xpc.c` が hook する |
| 6 | staged `CoreFoundation.h` + `CFUserNotification.h`（iPhoneOS 16.5 SDK からコピー） | macOS 限定の include ガードを解除 | `payload/loader/launchdaemons.c` が CFUserNotification を使う。tbd 側のシンボルは元から存在 |
| 7 | staged `sys/attr.h` | `ATTR_VOL_SPACEUSED` 0x00080000 を追加、VALIDMASK を 0xF00FFFFF に | xnu の新規定数。`setup_fakefs.c` が fakefs 容量計算に使う |
| 8 | `src/payload/p1ctl/libroot.c` | `#include <string.h>` を追加 | clang 23 は暗黙の関数宣言をエラーにする |
| 9 | staged `AvailabilityInternal.h` | `__API_AVAILABLE_PLATFORM_macCatalyst` / `__API_DEPRECATED_PLATFORM_macCatalyst` を追加 | MacOSX 11.3 の `SecTask.h` が `API_AVAILABLE(..., macCatalyst(11.0))` を使う |
| 10 | `src/payload/launchctl/{bootstrap,load,xpc_helper}.c` | `__builtin_available` から `bridgeOS x.0` 項目を除去（末尾の `, *` は維持） | clang 23.1.8 が `bridgeOS` を `__builtin_available` の platform 名として認識しない（最小テストで確認）。tvOS/iOS 対象では意味的に無害 |
| 11 | staged `libSystem.tbd` | `__xpc_pipe_interface_routine`、`_xpc_user_sessions_enabled`、`_xpc_user_sessions_get_foreground_uid` を追加（配置は iPhoneOS 16.5 SDK の同ファイルに準拠） | iOS 16〜の libxpc SPI。launchctl / libjailbreak が使う |
| 12→15 | 新規 `src/libjailbreak/os_version_check_stub.c` | `__isPlatformVersionAtLeast`（C 名、2アンダースコア）のスタブ。常に 1 を返す | clang が `__builtin_available` に対し compiler-rt 由来の当該関数を呼ぶが、Linux LLVM 23 には Darwin 向け compiler-rt が無く、どの SDK .tbd にも無い。本ビルドの全 `__builtin_available` は iOS/tvOS 16.0 以下を問うもので、payload は iPadOS 18 でのみ動くため常に真が正しい。systemhook は他バイナリ向けにこの関数を hook する（当該スタブは payload/systemhook 自身のリンク用のみ）。当初 `src/payload/` に置いたが systemhook も libjailbreak.a 経由で必要になるため `src/libjailbreak/` に移動（重複シンボル回避） |
| 13 | staged `mach-o/loader.h` | `PLATFORM_DRIVERKIT 10` / `PLATFORM_VISIONOS 11` / `PLATFORM_VISIONOSSIMULATOR 12` / `PLATFORM_MACCATALYST 6` を追加 | `systemhook/main.c` が使う。値は Apple の loader.h 準拠 |
| 14 | staged `libSystem.tbd` | `__availability_version_check` を追加（配置は iPhoneOS 16.5 SDK の libSystem.B.tbd に準拠） | dyld SPI。`systemhook/main.c` が interpose する |
| 16 | staged `mach/vm_types.h` | `vm_map_t, vm_map_read_t, vm_map_inspect_t` の typedef 化＋ NULL マクロ追加（MacOSX 11.3 SDK 準拠） | apple-include にコピーされる MacOSX 11.3 の `mach_vm.h` が `vm_map_read_t` を使う |
| 17 | `src/bridgehook/main.c` | `#include <stdlib.h>` を追加 | `free()` の暗黙宣言（hunk 8 と同類） |
| 18 | staged `mach-o/loader.h` | `LC_DYLD_EXPORTS_TRIE` (0x33\|LC_REQ_DYLD)、`LC_DYLD_CHAINED_FIXUPS` (0x34\|LC_REQ_DYLD) を追加 | Dobby の `macho_ctx.cc` が使う。値は iPhoneOS 16.5 SDK 準拠 |
| 19 | staged `mach-o/loader.h` | `MH_DYLIB_IN_CACHE` 0x80000000 を追加 | Dobby の `dobby_symbol_resolver.cc` が使う。値は iPhoneOS 16.5 SDK 準拠 |
| 20 | `src/bridgehook/Makefile` + `tools/hostbin/install_name_tool`・`cctools-ranlib` シム新設 | Dobby 用 cmake に `clang++`（GNU g++ ではなく）、`-fuse-ld=.../hostbin/ld64`、`-target arm64-apple-tvos`、cctools BSD ar/ranlib を指定 | 上流 Makefile は `CXX=g++`（Linux では make 既定の GNU g++）・GNU ld・GNU ar 前提で、Darwin 対象では全て失敗する。cmake は `install_name_tool` の存在も要求する（cctools 版をシム化）。GNU ar のアーカイブは ld64 が読めず無視される（「building for tvOS-arm64 but attempting to link with file built for tvOS-arm64」警告）ことをテストリンクで確認し、BSD ar への再パックで解決を確認 |
| 21 | `src/Makefile` | `tvloader.dmg` ルールの `rm -rf loader.dmg palera1nLoaderTV` を `rm -rf tvloader.dmg palera1nLoaderTV` に修正 | 上流の typo。直前に作った `loader.dmg` を削除してしまい、`binpack.dmg` の `cp loader.dmg` が失敗していた |

注：hunk 1〜4（`AvailabilityInternal.h` の `__IPHONE_13_0` 等、`__enum_decl` 系、`AppleConvergedIPCKeys.h` スタブ）は build8 までに適用済みで、本追記以前の作業記録（`tools/jbinit-build/availability-13_0.patch.txt` 先頭）に記載。

### 8.3 成果物の検証（手動確認）

| 成果物 | `file` 判定 | サイズ | SHA-256 |
|---|---|---|---|
| `src/ramdisk.dmg`（`build/tools/jbinit/ramdisk.dmg` にコピー済み） | Apple HFS Plus Extended version 5 data、block size 4096、512 blocks、free 375 | 2,097,152 B | `63334320a1b7a65b0b85aa5f7f279ce88fafa074f451dc3292094ee2b835bc18` |
| `src/binpack.dmg`（`build/tools/jbinit/binpack.dmg` にコピー済み） | zlib compressed data（UDZO）。展開後 10,485,760 B の HFS+ イメージ | 3,394,876 B | `b9679b9f3a2fc5f9033caf2d2dd70de0353e5e0afddfccf1eee3cec562f12bed` |

- ボリューム名：ramdisk は `plooshra1nrd`（`mkfs.hfsplus -v plooshra1nrd`、イメージ内に UTF-16 文字列を確認）、binpack は `plooshra1nfs`（同 `plooshra1nfs`）。いずれも想定どおり（README 記載の 2 MB / 10 MB と一致）。
- ramdisk 内容（`hfsplus … ls`）：`dyld`（108,928 B）、`payload`（203,408 B）、`payload.dylib`（83,008 B）、`sbin/launchd`→`../payload`、`usr/lib/dyld`、`cores/ploosh`、`binpack/`・`dev/`・`fs/` ディレクトリ。抽出して `file` 確認：`dyld` は Mach-O 64-bit arm64 dynamic linker、`payload` は同 executable、`payload.dylib` は同 shared library（いずれも `NOUNDEFS`）。
- binpack 内容（`dmg extract … 0` で展開して `hfsplus … ls`。引数無しの extract は segfault するため partition 0 を指定）：`/.installed_overlay`、`loader.dmg`（255,469 B）、`tvloader.dmg`（263,984 B）、`/usr/lib/` に `bridgehook.dylib`（88,688 B）、`libellekit.dylib`（368,384 B、ハッシュはダウンロード時のプリビルドと一致 `a10164ca…b639`）、`systemhook.dylib`（82,800 B）、`universalhooks.dylib`（78,416 B）、`libroot/`、`/Library/LaunchDaemons/` に plist 7点（debug-shell、dropbear-2/3/5、palera1nd、payload、telnetd）、`/usr/share/boot.jp2`（119,055 B）、`/usr/share/copyright/`、`/usr/sbin/` に `p1ctl`・`palera1nd` 等の symlink（→`payload`）、`/bin/`（binpack.tar 由来 25点）。抽出 dylib 3点は全て Mach-O 64-bit arm64 shared library。
- 中間物：`src/loader.dmg`（255,469 B）、`src/tvloader.dmg`（263,984 B）、`src/binpack.img`（10,485,760 B）、`src/loader.img`・`src/tvloader.img`（各 2,097,152 B）も `src/` に残存。`loader.dmg` / `tvloader.dmg` は binpack.dmg 内部にも同梱済み。
- ハッシュ記録：`logs/jbinit-artifacts.sha256`（ramdisk・binpack 各1行）。
- ビルドログ：`logs/jbinit-build9.log`〜`logs/jbinit-build31.log`（最終成功は build31）。`logs/jbinit-build.log`〜`logs/jbinit-build8.log` は build8 までの反復。

### 8.4 残る注意点（実機検証が必要なもの）

- `.tbd` に追加したシンボル（`_xpc_receive_mach_msg`、iOS 16 系 libxpc SPI 3点、`__availability_version_check`）はリンク時スタブであり、実機の iPadOS 18 の libSystem/libxpc に当該シンボルが実在することが前提。存在しなければ起動時に解決失敗する。実機でのみ確認可能。
- `os_version_check_stub.c` の「常に 1 を返す」実装は、payload/systemhook の全 `__builtin_available` が iOS/tvOS 16.0 以下を問うことに依存する。将来の jbinit 更新でより新しいバージョンを問う箇所が増えた場合、スタブの見直しが必要。
- SDK はステージング済みコピー（`~/cctools/SDKs/`、VM 外）であり、VM 交換で消滅する。再現手順は本報告 §8.2 と `docs/toolchain-build-report.md` §4 追記、および各ログを参照。
- `ellekit` の固定コミット `74b7b50` は upstream に存在しない（`git ls-remote` で確認）。Linux ビルドではプリビルド `libellekit.dylib` を使うため影響なし。macOS での再ビルド時は要確認。
- プリコンパイル済み ramdisk/binpack（iPad 6 リリース）の取得は不要となった。ソースビルドが成功したため代替経路は未使用。
