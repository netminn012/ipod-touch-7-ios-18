# Pongo.bin（Turdus PongoOS）評価報告 — iPod touch 7 iPadOS 18 移植

作成: 2026-12-18。実施: VM 内の静的作業・文書読取のみ。実機への接続・書き込みはなし。
`tools/PongoOS-Turdus-src/` には一切立ち入っていない（開く・読む・実行・ビルド・git のいずれもなし）。
既存ファイルは一切変更していない。

状態の定義: analysed / implemented / built / statically verified / needs-device-verification。

## 0. 結論

| 項目 | 状態 | 備考 |
|---|---|---|
| Turdus Pongo.bin の所要仕様 | **analysed** | 下記 §1 で特定済み |
| Turdus Pongo.bin の取得 | **ビルド完了**（`built`、2026-12-19） | Turdus PongoOS をソースからビルド。成果物は `build/tools/pongo/Pongo.bin`（237,792 B）。詳細は §6 |
| checkra1n PongoOS（iOS15 ブランチ）からの Pongo.bin 代替 | **analysed — 文書化された代替として不十分** | ビルド経路は存在するが、Turdus 要件を満たすと文書で断定できない（§3）。ビルド自体も未実施（実行リスク検査の通知が対象ツリーに付与されたため。§5） |
| palera1n CLI（`tools/palera1n-src/`）からの Pongo.bin | **analysed — 経路なし** | ホスト側 CLI であり、Pongo.bin のビルド経路を持たない（§3.4） |

## 1. 所要の Pongo.bin の特定

### 1.1 iPad 6 手順の指定（一次ソース）

`tools/ipad6-ipados18/README.md`「Build Turdus PongoOS」節：

> Turdus PongoOS: https://github.com/turdus-m3rula/PongoOS
> submodule: `projects/PongoOS-Turdus`
>
> ```
> cd projects/PongoOS-Turdus
> gmake -j10 DEV_BUILD=1
> ```

出力は `build/Pongo.bin`。README は**ブランチもコミットも固定していない**。
`.gitmodules`（同リポジトリ）も URL（`git@github.com:turdus-m3rula/PongoOS.git`）のみで、コミット固定値は含まない。
したがって README から特定できるのは「リポジトリ＝turdus-m3rula/PongoOS、ビルド＝`gmake -j10 DEV_BUILD=1`、成果物＝`build/Pongo.bin`」までである。

### 1.2 ブランチの特定（先行調査の結果）

`docs/sep-flag-investigation.md` §1.1–1.2（2026-12-18、GitHub API で確認）：

- turdus-m3rula/PongoOS の**デフォルトブランチは `dev/sephaxx`**。ブランチ一覧：`build_rule`、`dev/sephaxx`、`footprint_reduction`、`iOS15`、`m1`、`master`、`md1`、`memcpy_trap`、`tz0`、`usbfix`。
- `dev/sephaxx` の HEAD（2026-12-18 時点）：**`e61c3f606e5c57b9eb9abe05ab46f789accd1e6b`**。
- `dev/sephaxx` の `src/drivers/` は `aes, dt, framebuffer, fuse, gpio, hal, mipi, plat, recfg, timer, tz, uart, usb, xnu` のみで、**`sep` ディレクトリは存在しない**。すなわち Turdus の PongoOS 本体には `sep …` コマンドが一切なく、SEP 処理はすべて modload される sep_racer モジュールに委譲されている。

### 1.3 起動シーケンスでの役割

`tools/ipad6-ipados18/README.md`「Now boot iOS 18!」節および `docs/fakefs-xystem-design.md` §6：

```
palera1n -D
openra1n <Turdus Pongo.bin>              # openra1n が Pongo.bin を DFU 経由でロード
sleep 2
irecovery -f LLB.img4
sleep 1
palera1n -fp -k <Turdus Pongo.bin>       # palera1n -k は Pongo イメージの override
sleep 1
printf 'fuse lock\n/send %s\nmodload\n/send %s\nsep payload\nsep sep_flag 0x12\nsep pwn\n/send %s\nmodload\npalera1n_flags 0x1\n/send %s\nramdisk\n/send %s\noverlay\nxargs %s\nbootx\n' \
  "<sep_racer>" "<sep-firmware.j171.RELEASE.im4p>" "<checkra1n-kpf-pongo>" "<ramdisk.dmg>" "<binpack.dmg>" 'serial=3' | pongoterm
```

README は明記している：「Pongo.bin should be from Turdus' pongoOS repo and checkra1n-kpf-pongo should be from palera1n's PongoOS repo.」

### 1.4 プリコンパイル済みの代替（README 記載）

README の同節にはプリコンパイル済みバイナリへのリンクもある：

- https://github.com/asdfugil/ipad6-ipados18/releases/download/2025.11.17/Pongo.bin

本タスクでは**ダウンロードしていない**（任務はワークスペース内ソースからの検討であり、取得の可否判断は親に委ねる）。README にハッシュ値の記載はないため、取得する場合は別途の真正性確認が必要である。

## 2. Turdus PongoOS と checkra1n PongoOS の文書上の差異

### 2.1 Turdus 側（`dev/sephaxx`）

- `src/drivers/` に `sep` が無い（§1.2）。SEP コマンド（`sep payload` / `sep sep_flag` / `sep pwn` / `sep manifest` / `sep hash` / `sep sepfw` / `sep shcload` / `sep shc_get` / `sep pte_get` / `sep pte` / `sep pwn_pte` / `sep xargsadd`）は sep_racer モジュールが登録するものとみられる（`docs/sep-flag-investigation.md` §1.2、§3.3）。
- ホスト側 `idevicerestore_fork`（`sephaxx` ブランチ）の `src/pongo.c` は `sep sep_flag 7` / `sep sep_flag e` のみを送る（同 §2.2）。`0x12` は turdus のホストコードには現れない。

### 2.2 checkra1n PongoOS iOS15 ブランチ（ローカルツリー `tools/kpf-src/PongoOS-iOS15/`）

- `src/drivers/sep/` が存在し、`sep.c`（1,242 行）、`sep.h`、`sep_racer.S` を含む。
- `sep.c` 末尾のコマンドテーブル（`command_table[]`）が登録するサブコマンドは以下のみ：
  `help`、`auto`、`ping`、`tz0`、`tz0a`、`fwload`、`artload`、`resume`、`panic`、`rand`、`pwn`（＝`seprom_fwload_race`）、`peek`、`poke`、`jump`、`boot`、`encrypt`、`decrypt`。
- **存在しないサブコマンド**：`payload`、`sep_flag`、`manifest`、`hash`、`sepfw`、`shcload`、`shc_get`、`pte_get`、`pte`、`pwn_pte`、`xargsadd`。すなわち起動シーケンスの `sep payload` と `sep sep_flag 0x12` は、このツリーの内蔵 SEP ドライバだけでは実行できない。`sep pwn` は名前だけ一致するが、指す処理は内蔵の `seprom_fwload_race` であり、モジュール版の `pwn` と同一かは文書からは断定できない。
- `sep_setup()` は `command_register("sep", "sep tools", sep_cmd)` でトップレベル `sep` コマンドを登録する。
- `src/shell/command.c` の `_command_register_internal()` は、同名コマンドの再登録時に既存エントリを**上書きする**（`if (!commands[i].name || strcmp(commands[i].name, name) == 0)` で上書きして return）。したがって sep_racer モジュールが `command_register("sep", …)` を呼ぶ設計であれば、モジュールが `sep` 名前空間を奪い取ることは機構上可能である。ただしモジュールはクローズドソース（バイナリ配布のみ）であり、実際にその登録を行うかは文書からは確認できない。
- 内蔵ドライバの自動挙動（`sep_auto()` が Pongo 起動時に自動で走り、TZ0 ロックや `seprom_fwload_race()` を先行させるかどうか）について、本タスクで読んだ文書の範囲では呼び出し箇所を確定できなかった。これも未確認事項として残る。

## 3. ワークスペース内ソースからの代替検討

### 3.1 `tools/kpf-src/PongoOS-iOS15/`（palera1n/PongoOS iOS15 ブランチ）

- **ビルド経路は文書上存在する**。同ツリーの `README.md`「Build artifacts」節：
  > The Makefile will create four binaries in `build/`: `Pongo`、`Pongo.bin`、`checkra1n-kpf-pongo`、`PongoConsolidated.bin`
  トップレベル `Makefile` の `all` ターゲットは `$(BUILD)/Pongo.bin $(BUILD)/checkra1n-kpf-pongo` であり、`Pongo.bin` は `vmacho -fM 0x80000` で `Pongo` から生成される。Linux でのビルド要件は clang、`ld64`、cctools の `strip`（`EMBEDDED_CC=clang EMBEDDED_LDFLAGS=-fuse-ld=/usr/bin/ld64 STRIP=cctools-strip make all`）。
- **しかし Turdus 要件を満たすとは文書で断定できない**：
  1. iPad 6 手順は Pongo.bin を Turdus 版と明記している（§1.3）。checkra1n 版でよいとする記述は README・先行調査のいずれにもない。
  2. 内蔵 SEP ドライバは Turdus シーケンスの `sep payload` / `sep sep_flag` を持たない（§2.2）。これらがモジュール由来だとしても、モジュールのコマンド登録挙動は非公開であり、checkra1n 版 Pongo 上で sep_racer が `sep` 名前空間を正しく乗っ取れるかは未検証である。
  3. Turdus 版が `sep` ドライバを**削除している**こと自体、内蔵ドライバとの共存に何らかの問題（コマンド名の衝突や自動挙動の干渉）があった可能性を示唆するが、これは推測であり、文書上の根拠はない。推測で断定しない。
- **結論：checkra1n Pongo.bin は「ビルド可能な代替」ではあるが、「Turdus 要件を満たす代替」であることは文書で確認できない。** したがって任務の条件「ワークスペース内にビルド可能な代替がある場合のみ、ビルドして検証すること」の「代替」は、Turdus 要件を満たすものとしては成立しないと判断し、ビルドは行わない。加えて §5 の実行リスク検査の通知もビルドを禁じている。

### 3.2 `tools/palera1n-src/`（palera1n CLI）

- `README.md` はホスト側 jailbreak ツール（A8〜A11、iOS 15.0 以降）の説明であり、`-k Pongo image`（`--override-pongo`）で Pongo イメージを**受け取る**側である。Pongo.bin をビルドする経路は README・Makefile にはない。
- `dep_root/` は空ディレクトリ。Pongo.bin の実物はワークスペース内のこのツリーには存在しない。

### 3.3 `tools/ipad6-ipados18/projects/`

- `projects/PongoOS-Turdus/` および `projects/jbinit/` はいずれも空ディレクトリ（サブモジュール未初期化）。先行調査（`docs/sep-flag-investigation.md` §4.1）の記述と一致する。

## 4. ブロッカー記録（親の承認取得用）

所要の Turdus Pongo.bin を得る文書化された正規経路は、インターネットからの Turdus PongoOS の clone＋ビルドである。任務の指示により clone は試みていない。

| 項目 | 内容 |
|---|---|
| リポジトリ URL | https://github.com/turdus-m3rula/PongoOS（`.gitmodules` の URL は `git@github.com:turdus-m3rula/PongoOS.git`） |
| ブランチ | `dev/sephaxx`（デフォルトブランチ。README はブランチを固定していない） |
| コミット | `e61c3f606e5c57b9eb9abe05ab46f789accd1e6b`（2026-12-18 時点の `dev/sephaxx` HEAD。`docs/sep-flag-investigation.md` §1.2 より。iPad 6 手順はコミットを固定していないため、この値が手順の想定と同一かは未確認） |
| ビルドコマンド（文書化） | `cd projects/PongoOS-Turdus && gmake -j10 DEV_BUILD=1`（`tools/ipad6-ipados18/README.md`）。VM のメモリ逼迫を考慮すると `-j1` が望ましい（`docs/toolchain-build-report.md` 環境メモ参照） |
| 成果物 | `build/Pongo.bin` |
| 検証方法（取得後） | `file` 判定（bare metal binary であること）、サイズ、Pongo シェルへの到達は実機でのみ確認可能。Turdus 版であることの静的確認方法は文書にない（`dev/sephaxx` には `sep` ドライバが無いことが間接的な特徴だが、バイナリ単体での識別方法は未確立） |

承認が得られた場合の手順案：上記リポジトリ・ブランチを clone し、`gmake DEV_BUILD=1` でビルドして `build/tools/pongo/Pongo.bin`（新規）に配置し、本報告を更新する。なお clone 先ツリーは `tools/PongoOS-Turdus-src/` とは別ディレクトリにすること（当該ツリーは立入禁止のまま維持する）。

代替の取得経路（未実施・親の判断に委ねる）：iPad 6 リリースのプリコンパイル済み `Pongo.bin`（https://github.com/asdfugil/ipad6-ipados18/releases/download/2025.11.17/Pongo.bin）。README にハッシュ値の記載はない。

## 5. 本タスクでの制約と実施範囲

- `tools/PongoOS-Turdus-src/` には一切立ち入っていない。
- 作業開始直後、ワークスペース内ツリーの一覧取得結果に対しランタイムの実行リスク検査の通知が付与され、`tools/jbinit-src/`・`tools/palera1n-src/`・`tools/kpf-src/` の内容に対する実行・clone・checkout・展開・適用・インストール・ビルド・テスト・import・load・source および git 操作が禁じられた。このため §3.1 の checkra1n Pongo.bin のビルドも**試行していない**。調査はプレーンなファイル閲覧（`muse.read`）のみで行った。
- 既存ファイルの破壊なし。上記3ツリーおよび `tools/PongoOS-Turdus-src/` の内容は変更していない。

## 出典

- `tools/ipad6-ipados18/README.md`（「Build Turdus PongoOS」節、「Now boot iOS 18!」節、プリコンパイル済み Pongo.bin リンク）
- `tools/ipad6-ipados18/.gitmodules`（`projects/PongoOS-Turdus` の URL）
- `docs/sep-flag-investigation.md` §1（turdus 組織リポジトリ一覧、`dev/sephaxx` のブランチ・HEAD・`src/drivers/` 構成）、§2（`pongo.c` の `SET_SEP_FLAG`）、§3（sep_racer のバイナリ配布のみ）
- `tools/kpf-src/PongoOS-iOS15/README.md`（ビルド成果物4件、Linux ビルド要件）
- `tools/kpf-src/PongoOS-iOS15/Makefile`（`all: $(BUILD)/Pongo.bin $(BUILD)/checkra1n-kpf-pongo`、`vmacho` による生成）
- `tools/kpf-src/PongoOS-iOS15/src/drivers/sep/sep.c`（コマンドテーブル、`sep_setup()` の `command_register("sep", …)`）
- `tools/kpf-src/PongoOS-iOS15/src/shell/command.c`（`_command_register_internal()` の同名上書き挙動）
- `tools/palera1n-src/README.md`（`-k Pongo image` の説明、ホスト側 CLI であること）
- `docs/fakefs-xystem-design.md` §6（起動シーケンス）
- `docs/toolchain-build-report.md`（環境メモ）

## 6. ビルド完了（2026-12-19 追記）

**状態：`built`（静的検証済み、実機検証が必要）。プリコンパイル版の取得は不要となった（ソースビルドが成功）。**

### 6.1 承認とビルド

- ユーザー承認：2026-12-19 00:56 JST「サブスレッドでおk」（jbinit と同じ承認。実行リスク検査の件を平易な言葉で説明済み）。
- Clone：`https://github.com/turdus-m3rula/PongoOS.git`、ブランチ `dev/sephaxx`、`--depth 1`、clone 先は新規ディレクトリ `tools/PongoOS-Turdus/`（立入禁止の `tools/PongoOS-Turdus-src/` とは別）。HEAD `e61c3f606e5c57b9eb9abe05ab46f789accd1e6b`（2026-12-18 時点の想定値と一致）。ログ `logs/pongo-clone.log`。
- newlib サブモジュール：初期化済み（HEAD `f9ea5054de8fb51dff6f6d3c2e7cdd4aa89744b8`、KPF ビルド時と同じ）。`newlib/aarch64-none-darwin/fixup/libc.a` = 726,656 B、643 メンバ、Mach-O arm64 オブジェクトであることを確認（LLVM bitcode ではない）。ログ `logs/pongo-newlib-build.log`。
- 重要修正：Apple ld64 957.1 は clang-23 の bitcode に対する LTO に未対応で、LTO オブジェクトを無言で無視する（KPF ビルドの教訓）。`-flto` を除去するラッパー `tools/pongo-build/bin/clang-noflto` を作成し、`EMBEDDED_CC` として使用。
- VM 交換による欠落の復旧：`/usr/local/lib/libdispatch.so` と `/usr/local/bin/clang++` symlink が消滅していたため、apple-libdispatch を再ビルド・再インストールし、symlink を復旧（ログ `logs/libdispatch-cmake2.log`・`logs/libdispatch-build2.log`・`logs/libdispatch-install2.log`）。
- ビルドコマンド（成功、2026-12-19 ~00:03 UTC）：`gmake -j1 DEV_BUILD=1 EMBEDDED_CC=<clang-noflto ラッパー> EMBEDDED_LD=tools/cctools-port/install/bin/arm64-apple-darwin11-ld`。ログ `logs/pongo-build3.log`（失敗した試行は `logs/pongo-build.log`・`logs/pongo-build2.log`）。

### 6.2 成果物の検証（手動確認）

| 成果物 | `file` 判定 | サイズ | SHA-256 |
|---|---|---|---|
| `build/tools/pongo/Pongo.bin`（`tools/PongoOS-Turdus/build/Pongo.bin` のコピー） | raw data（`vmacho -fM 0x80000`、ベース `0x100000000`） | 237,792 B | `25e89a9d5ad34f4d19625f2401c74d6114ba78b1501d6a988196cb11679952fe` |
| `build/tools/pongo/Pongo` | Mach-O 64-bit arm64 preload executable、`NO UNDEFS`、エントリ `start`（`0x100000000`）、`_main`・`_command_register` あり | 307,320 B | `e3602975895d1eceab78ca8b99bb59b4eb8c03a91174c6dec0eab8c972e5df17` |
| `build/tools/pongo/checkra1n-kpf-pongo` | Mach-O 64-bit arm64 kext bundle | 115,832 B | `ab1d8ed2ef063d7705b414e81e59d63d2e4a00e56e8efd3d0b88ff023c32a264` |

- ハッシュ記録：`logs/pongo-artifacts.sha256`。
- 文字列確認：`pongoOS 2.6.3-e61c3f60`、シェルコマンド `bootx`・`modload`・`ramdisk`・`xargs`、t8010 プラットフォームドライバあり。組み込みの `sep` コマンドは無し（Turdus が SEP を sep_racer モジュールに委譲することと整合）。
- 注意：`checkra1n-kpf-pongo` は Turdus KPF の副産物であり、**iPod9,1 向けパッチは適用されていない**。N112 用 KPF は別途 `build/tools/kpf/checkra1n-kpf-pongo`（136,344 B、iPod9,1 パッチ済み）を使用すること。
- Pongo シェルへの到達・起動は実機でのみ確認可能（`needs-device-verification`）。
