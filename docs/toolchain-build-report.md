# ツールチェーンビルドレポート — iPod touch 7 iPadOS 18 移植

作成: 2026-12-18。実施: VM 内の静的作業・ビルドのみ。実機への接続・書き込みはなし。
既存ツリー `tools/kpf-src/PongoOS-iOS15` および `build/ibootpatch2-src/` は無変更。
作業はすべて新規ディレクトリ (`tools/kpf-build/`、`tools/openra1n/`、`tools/ibootpatch2/`、
`tools/cctools-port/`) で行った。

## 結論

| コンポーネント | 状態 | 成果物 |
|---|---|---|
| KPF (checkra1n-kpf-pongo, iPod9,1 パッチ適用済み) | **built** (実機未検証) | `build/tools/kpf/checkra1n-kpf-pongo` (136,344 B, Mach-O arm64 kext bundle) |
| openra1n (ipad6 ブランチ) | **built** (実機未検証) | `build/tools/openra1n/openra1n` (126,240 B, ELF x86-64) + `payloads/` |
| iBootPatch2 (ipad6 ブランチ + avef 修正) | **built** (LLB 復号物で機能検証済み) | `build/tools/ibootpatch2/iBootpatch2` (22,424 B, ELF x86-64) |
| Apple ld64 (cctools-port 957.1) | **built** (KPF リンクに使用) | `tools/cctools-port/install/bin/arm64-apple-darwin11-ld` |

`docs/PRE_DEVICE_READINESS.md` §1 の「ビルド可能なコンポーネント」行は変わる:
旧「KPF / openra1n / iBootPatch2 のバイナリビルドは未実施 (ツールチェーン整備が次段)」→
新「3コンポーネントとも VM 内でビルド済み。KPF は実 ld64 でリンクした kext bundle、
openra1n は Linux ホスト用、iBootPatch2 は復号済み LLB で機能検証済み。いずれも実機未検証」
(ドキュメントの更新は親が行うこと。ここでは報告のみ。)

## 1. KPF — built

- ソース: `palera1n/PongoOS` `iOS15` ブランチ相当。既存ツリー
  `tools/kpf-src/PongoOS-iOS15/` (tarball 展開、非 git) を
  `tools/kpf-build/PongoOS-iOS15/` にコピーして作業。原本は無変更 (diff で確認)。
- パッチ: `patches/kpf-ipod9_1.patch` を `patch -p1` で適用。結果は
  `tools/kpf-src/main.c.ipod9_1-patched.reference` とバイト一致 (diff なし)。
  main.c は 3,172 行 → パッチ後 3,178 行。`iPod9,1` は L2651 の判定式に追加。
- 前提ツール:
  - newlib (C ライブラリ) が空だったため `checkra1n/newlib`
    (HEAD `f9ea5054de8fb51dff6f6d3c2e7cdd4aa89744b8`) を作業コピー内に clone し、
    `LLVM_BINDIR=/usr/lib/llvm-23/bin` で `make -C newlib all -j1`。
    `newlib/aarch64-none-darwin/fixup/libc.a` (3,023,664 B) を生成。
    ログ: `logs/kpf-newlib-build.log`。
  - 構文チェック: `clang --target=arm64-apple-ios12.0 -fsyntax-only` は
    newlib ヘッダを `-I` に入れて通過 (exit 0)。
- リンクの経緯 (重要):
  1. まず `ld64.lld-23` でリンクを試みた。`-Wl,-platform_version,ios,12.0,12.0
     -Wl,-arch,arm64 -Wl,-e,_module_entry -Wl,-undefined,dynamic_lookup` を
     `KPF_LDFLAGS` に追加し、リンク自体は成功したが、出力は
     `MH_EXECUTE` (filetype 2) で `LC_DYSYMTAB` の `nextrel=0, nlocrel=0`
     (外部・ローカルリロケーション皆無) だった。Pongo の `modload_macho.c` は
     `filetype == MH_KEXT_BUNDLE (11)` を要求し、未定義シンボルの解決を
     extrel のみに依存するため、このバイナリは Pongo にロードできない。
     参考として `build/tools/kpf/checkra1n-kpf-pongo.ld64lld-23` に残置。
     ログ: `logs/kpf-build.log` (コピー `build/tools/kpf/kpf-build-ld64lld-23.log`)。
  2. そこで Apple 純正 ld64 を `tpoechtrager/cctools-port` (HEAD
     `7c795a0577400813459beed403ac1399197cd9a5`, cctools 1035.1.102 / ld64 957.1)
     からビルドした。依存関係として `apple-libdispatch`
     (tpoechtrager フォーク、Swift なしの CMake ビルド) を `/usr/local` に
     インストールし、apt で `libblocksruntime-dev` `libssl-dev` を追加。
     つまずき: `clang++` の unversioned 名が無かった
     (→ `/usr/local/bin/clang++` に symlink)、libtool が吐く
     `,--enable-new-dtags` を clang++ が拒否
     (→ 生成済み Makefile から当該文字列を除去して再ビルド)。
     ログ: `logs/libdispatch-*.log`, `logs/cctools-configure.log`,
     `logs/cctools-ld64-build.log`, `logs/cctools-ld64-install.log`。
     インストール先: `tools/cctools-port/install/bin/arm64-apple-darwin11-ld`。
  3. 実 ld64 での初回リンクは `-flto` が原因で失敗した: clang が出す LLVM
     bitcode オブジェクト (magic `0xDEC0170B`) を ld64 が LTO なしで
     「ignoring file」として無視し、数ファイル分のコードが欠けた
     34,768 B のバイナリが (未定義シンボル許容のため) できてしまった。
     対策として `EMBEDDED_CC_FLAGS` から `-flto` を除いた上で再リンク。
     また Makefile の `strip -x` は Mach-O 非対応のため PATH 上の `strip` を
     no-op に差し替えた (シンボルは残るが Pongo ロードに支障なし)。
     ログ: `logs/kpf-build-ld64.log`。
- 検証 (実 ld64 ビルド):
  - `file`: `Mach-O 64-bit arm64 kext bundle`。`filetype=11 (MH_KEXT_BUNDLE)`。
  - `LC_SYMTAB nsyms=288`、`LC_DYSYMTAB nextrel=56, nlocrel=82`
    (未定義シンボル 56 個ぶんの extrel あり — Pongo のローダが解決できる形式)。
  - `LC_MAIN` なし (kext として正しい)。
  - `strings` に `iPod9,1` と `iPad7,1`〜`iPad7,6` が並存。
  - `_module_entry` (Pongo のローダが探すシンボル)、`_kpf_apfs_patches`、
    `_kpf_cmd` が存在。未定義シンボル 56 個は Pongo 提供のもの
    (`_printf`, `_xnu_pf_*`, `_dt_prop` 等) と newlib 由来
    (`_memcpy`, `_strstr` 等) で、Pongo 側で解決される設計どおり。
  - `DEV_BUILD=1` でビルド (パッチノートの手順どおり)。
- 残る注意: Pongo へのロード可否は実機でのみ確定する (未検証)。
  なお KPF の `strip` は未実施 (no-op 差し替え) のためシンボルが残っている。

## 2. openra1n — built

- ソース: `github.com/asdfugil/openra1n` `ipad6` ブランチ、コミット
  `fc33c77f06008673beade8e8e254057095790654` ("Fix Linux")。
  取得先: `tools/openra1n/` (shallow clone)。ローカルの
  `tools/ipad6-ipados18/projects/openra1n/` は空ディレクトリだったため上流から取得。
- ビルド: `make LIBUSB=1 EMBEDDED_LD=/usr/lib/llvm-23/bin/ld64.lld OBJCOPY=llvm-objcopy -j1`
  (ログ: `logs/openra1n-build-apt.log`、コピー `build/tools/openra1n/openra1n-build-apt.log`)。
- 依存関係と対処:
  - `libusb-1.0-0-dev` と `xxd`: apt の初回 `update` が約15分停滞した
    (ミラー `mirror.cogentco.com` の multiverse が Connection failed。azure ミラー側は取得成功)。
    最初は upstream `libusb.h` v1.0.27 単体 + `.so` symlink + Python 製 `xxd -i`
    シムでビルドし、その後 apt パッケージ導入後にクリーンビルドし直して同一サイズ
    (126,240 B) のバイナリを得た。最終成果物は apt 版。
    (注意: 一度 `rm payloads/*.bin` でリポジトリ同梱の `lz4dec.bin` を誤削除したが
    `git checkout -- payloads/lz4dec.bin` で復旧済み。リポジトリは clean。)
  - ペイロード用 Mach-O リンカ: Makefile は `cctools-ld` を要求するが存在しないため
    `EMBEDDED_LD=/usr/lib/llvm-23/bin/ld64.lld` を指定。さらに ld64.lld が
    `-platform_version` と `-arch` を要求するため、payload 専用の `clang` ラッパ
    (`-Wl,-platform_version,macos,12.0,12.0 -Wl,-arch,arm64` を追加) を PATH 経由で使用。
    (`-platform_version ios` だとオブジェクトの platform macOS と不一致で弾かれたため macos。)
  - `llvm-objcopy` (unversioned) が無いため `llvm-objcopy-23` への symlink を使用。
- ペイロード: `payloadssrc/*.S` 7 個 (s8000/s8001/s8003/t7000/t8010/t8011/t8015) を
  ビルドし `payloads/*.bin` を生成 (t8010.bin 3,324 B — ソース内コメントの 3,300 B と概ね一致)。
  生成ヘッダ `include/payloads/*.h` はビルド時に作られる。
- 検証: `./openra1n` (引数なし) でバナー `openra1n: sigcheck patched edition` と
  `Usage: ./openra1n <pongoOS> [boot]` を表示。`ldd` で `libusb-1.0.so.0` をリンク確認。
  実機 (DFU) での動作は未検証。
- バージョン表記: バイナリに `--version` は無い。コミット `fc33c77` をもって版とする。

## 3. iBootPatch2 — built (機能検証済み)

- ソース: `github.com/asdfugil/ibootpatch2` `ipad6` ブランチ、コミット
  `043bb71a3fd819c6a2f0481873433a40e6420f3b` ("update")。
  取得先: `tools/ibootpatch2/` (shallow clone)。既存の `build/ibootpatch2-src/` は
  `offsetfinder.c` + `patch.c.orig`/`patch.c.fixed` のみの不完全コピーで、触っていない。
- パッチ: `patches/ibootpatch2-fix-avef-check.patch` を `patch -p1` で適用。
  適用後の `patch.c` は `build/ibootpatch2-src/patch.c.fixed` とバイト一致。
  (clone した `patch.c` は 194 行で、パッチの前提と一致。`git status` は `M patch.c`。)
- ビルド: `make` のみ (依存なし)。`cc patch.c offsetfinder.c -fcommon
  -DVERSION="043bb71a3fd819c6a2f0481873433a40e6420f3b-1" -o iBootpatch2`。
  ログ: `logs/ibootpatch2-build.log`。ELF x86-64、22,424 B。
- 修正のビルド物への含有確認 (機能テスト、ログ `logs/ibootpatch2-test.log`):
  - 陽性テスト: 復号済み LLB (`build/llb/LLB.n112.dec.bin` のコピー) に適用し exit 0。
    `kernelcache -> kernelcachd`、`devicetree.img4 -> devicetred.img4`、
    `AVE.img4 -> EVA.img4` の3改名が `llb-static-report.md` §6 の予測位置と一致
    (`EVA.img4` は `0x6c54c`)。`bootmode=0 (LOCAL_BOOT)` も設定された。
  - 陰性テスト (修正の直接証明): `AVE.img4` を `XXX.img4` に置き換えた入力では
    `[ERR] Failed to find AVE firmware string` を出して出力ファイルを書かずに終了。
    修正前 (`if(!dtre)`) なら dtre が見つかるため先に進み `avef=0` で先頭を破壊していた箇所。
    なおエラー時の exit code は 0 のまま (プログラムの仕様。goto end で return 0)。
  - `strings` でも `Failed to find AVE firmware string` と `find_avef` を確認。
  - テストは `/tmp` 上のコピーで行い、`build/llb/` の原本は無変更。

## 環境メモ (再現用)

- VM: Linux x86_64, 4 core, RAM 8GB (作業時 free は ~120–470MB と逼迫。並列度は -j1/-j2)。
- ツール: clang 23.1.8 (`/usr/local/bin/clang`)、gcc 13.3.0、gmake、cmake、git、curl。
  `/usr/lib/llvm-23/bin/` に `ld64.lld`, `llvm-ar`, `llvm-ranlib`, `llvm-objcopy-23`,
  `llvm-strip-23`, `llvm-nm-23`, `llvm-objdump-23` あり。
- このタスクで行ったシステム側の変更 (VM の永続化範囲外の可能性あり。次回 VM 交換時は要再設定):
  - apt: `libusb-1.0-0-dev`, `xxd`, `libblocksruntime-dev`, `libssl-dev` をインストール。
  - `/usr/local/include/libusb-1.0/libusb.h` (upstream v1.0.27) と
    `/usr/lib/x86_64-linux-gnu/libusb-1.0.so` symlink を手動追加
    (apt 導入後は不要だが残置。apt 版と同一ヘッダのため無害)。
  - `/usr/local/bin/clang++` → `/usr/lib/llvm-23/bin/clang++` symlink。
  - `/usr/local/lib/libdispatch.so` + ヘッダ (apple-libdispatch をソースビルドして install)。
  - `/tmp` のシム類 (`/tmp/kpf-bin/strip` no-op、`/tmp/openra1n-bin/*`、
    `/tmp/ora-shim/*`) は一時物。再ビルド時は作り直しが必要。
    なお KPF の最終ビルドは `strip` no-op 前提のため、再現時は同じ差し替えが要る。
    (cctools の `strip` を使う代替もあるが未試行。)
- ビルドコマンドの完全な再現手順は各 `logs/*` を参照。

## 残るもの

- 3コンポーネントとも実機未検証 (KPF の Pongo ロード、openra1n の DFU からの Pongo 起動、
  iBootPatch2 済み LLB の起動)。実機工程は本タスクの範囲外。
- KPF は `strip` 未実施のためシンボル付き (136,344 B)。cctools の `strip` での
  正規の strip は未試行。
- PongoOS 本体 (`Pongo.bin`、Turdus 版) のビルドは本タスクの範囲外。
  実 ld64 が揃ったため、同じ手順でビルド可能見込み。
- `tools/cctools-port/` は ld64 のみビルド・インストール済み (`as` 等の他ツールは未ビルド)。

## 4. VM 交換後の再インストールと jbinit / Pongo ビルド用ツールチェーン（2026-12-19 追記）

2026-12-18 の報告後、VM が交換され、システム側の変更（`/usr/local` 配下・apt パッケージ・symlink）が消滅した。2026-12-19 の jbinit / Pongo ビルドにあたり以下を再インストール・再ビルドした。**いずれも VM 交換で再度消滅するため、再現時はこの節と各ログを参照。**

- `/usr/local/bin/clang++` symlink（→ `/usr/lib/llvm-23/bin/clang++`）を復旧。
- apple-libdispatch（`tpoechtrager/apple-libdispatch`、HEAD `75d416fbffb9ef05e94559d193917ffb007c6f0d`）を cmake で再ビルド・再インストール（prefix `/usr/local`）。ログ `logs/libdispatch-cmake2.log`・`logs/libdispatch-build2.log`・`logs/libdispatch-install2.log`。
- apt パッケージ追加：`libblocksruntime-dev`、`libssl-dev`、`fakeroot`、`hfsplus`、`hfsprogs`（`/usr/sbin/mkfs.hfsplus` を提供。`hfsplus` パッケージ単体では提供されない）、`libplist-dev`（2.3.0、ldid 用）。ログ `logs/apt-reinstall.log`・`logs/apt-hfsprogs.log`・`logs/apt-libplist.log`。
- ldid：`ProcursusTeam/ldid`（HEAD `18255c55405ab1702d8677bf42018eadc76e0b87`、v2.1.5-procursus8、270,256 B）を clang++ 23 でビルドし `/usr/local/bin/ldid` にインストール。ログ `logs/ldid-build.log`・`logs/ldid-install.log`。**注意（quirk）：`ldid -S` は workspace 内の `root:nogroup` 所有ファイルで `chown(tmp, 0, 65534)` が overlayfs/userns に拒否されて失敗する。`/tmp` 上または group root のファイルでは成功する。対処として `chgrp -R 0 tools/jbinit-src tools/PongoOS-Turdus tools/cctools-port` を適用済み。** なお KPF kext への `ldid -S` は `Unsupported Mach-O type` で失敗する（想定内・不要）。
- libtapi：`tpoechtrager/apple-libtapi`（HEAD `2a5705470a92691520fa2ff589482ea6c4039740`、TAPI 1600.0.11.8）をビルドし `/usr/local` にインストール（`/usr/local/lib/libtapi.so.17`、ヘッダ `/usr/local/include/tapi/`）。内包 LLVM のビルドを含むため `-j1` で約 20 分。ログ `logs/libtapi-build.log`・`logs/libtapi-install.log`。これが無いと ld64 は TAPI 非対応でビルドされ、`.tbd` の framework（CoreFoundation 等）がリンクできない。
- ld64 の TAPI 対応再ビルド：cctools を `--with-libtapi=/usr/local` で再 configure（`checking tapi/tapi.h and libtapi support... yes`）。再 configure で生成 Makefile 23件に `,--enable-new-dtags` が再混入するため sed で除去（既知の libtool/clang++ 非互換）。`ld64` のみ clean ビルド＋ install（`-DTAPI_SUPPORT` 確認、`ldd` で `libtapi.so.17` を確認）。ログ `logs/cctools-reconfigure-tapi.log`・`logs/cctools-ld64-rebuild-tapi.log`・`logs/cctools-ld64-rebuild2-tapi.log`・`logs/cctools-ld64-reinstall2-tapi.log`。テストリンク（tvOS 実行ファイル、`-framework CoreFoundation -framework Foundation`）で成功を確認。
- cctools フルビルド：`tools/cctools-port/cctools/` で `gmake -j1`＋`gmake install` を実施し、install 済みの `arm64-apple-darwin11-ar/-strip/-vtool` 等を揃えた。ログ `logs/cctools-full-build.log`・`logs/cctools-full-install.log`。
- ホストツールシム `tools/hostbin/`：`ld64`・`cctools-vtool`・`cctools-strip`・`cctools-ar`（cctools-port install への symlink）、`dsymutil`（→ `/usr/lib/llvm-23/bin/dsymutil`）、2026-12-19 追加で `install_name_tool`（Dobby の cmake が存在を要求）と `cctools-ranlib`（Dobby の cmake が GNU ar ではなく BSD ar/ranlib を使うために必要）。jbinit ビルド時は `PATH=<jbinit-src>/../hostbin:$PATH` で呼び出す。
- SDK のステージング：`~/cctools/SDKs/` に AppleTVOS12.4.sdk（theos/sdks、58 MB）と MacOSX11.3.sdk（phracker/MacOSX-SDKs、ヘッダのみ、46 MB）を配置。**VM 外のため VM 交換で消滅する。** jbinit ビルド用に staged SDK へ適用した shim（`AvailabilityInternal.h` の `__IPHONE_13_0`・bridgeos・macCatalyst、`sys/cdefs.h` の `__enum_decl` 系、`sys/attr.h` の `ATTR_VOL_SPACEUSED`、`mach-o/loader.h` の PLATFORM/LC_/MH_ 定数、`mach/vm_types.h` の `vm_map_read_t`、`libSystem.tbd` の xpc/availability シンボル、`CoreFoundation.h` の CFUserNotification include、`CFUserNotification.h` の iOS SDK からのコピー）は `tools/jbinit-build/availability-13_0.patch.txt` に注釈付きで記録。
- Pongo ビルド用：`tools/pongo-build/bin/clang-noflto` ラッパー（`-flto` を除去して `/usr/local/bin/clang` を呼ぶ。ld64 957.1 の LTO 未対応対策）、newlib ビルド済み（`tools/PongoOS-Turdus/newlib/aarch64-none-darwin/fixup/libc.a`、726,656 B）。

## 5. 残るもの（2026-12-19 追記）

- Pongo.bin は 2026-12-19 にビルド完了（`docs/pongo-evaluation-report.md` §6、`build/tools/pongo/Pongo.bin`）。「残るもの」§（旧）の「PongoOS 本体（Pongo.bin）のビルドは本タスクの範囲外」は当時の記録であり、現在は解消済み。
- jbinit ramdisk/binpack も 2026-12-19 にビルド完了（`docs/jbinit-build-report.md` §8、`build/tools/jbinit/ramdisk.dmg`・`binpack.dmg`）。
- 全コンポーネントとも実機未検証（Pongo の起動、jbinit ramdisk/binpack の overlay、KPF の Pongo ロード、openra1n の DFU からの Pongo 起動、iBootPatch2 済み LLB の起動）。実機工程は本タスクの範囲外。
- KPF は `strip` 未実施のためシンボル付き (136,344 B)。cctools の `strip` での正規の strip は未試行。
