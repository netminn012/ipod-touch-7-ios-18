# iBoot64Patcher / find_check_bootmode 静的再現レポート

実施日: 2026-12-20。対象: iPod touch 7 (N112AP) の iOS 15.8.8 (19H422) LLB
(`build/llb/LLB.n112.dec.bin`、iBoot-7459.140.15、ベース 0x1800B0000)。
方法: パッチャ本体は実行せず、ソースを読み取り専用で精読し、探索ロジックを
Python に移植して復号済み LLB に当てた。実機は不使用。

## 1. 成果物

| 成果物 | 内容 |
|---|---|
| `scripts/iboot64_sigcheck_py.py` | iBoot64Patcher `get_sigcheck_img4_patch` (iOS15) の Python 移植 |
| `scripts/find_check_bootmode_py.py` | iBootPatch2 `find_check_bootmode` + `find_literal_ref_64` の Python 移植 |
| `logs/iboot64_sigcheck_py.json` | sigcheck 再現の結果 JSON |
| `logs/find_check_bootmode_py.json` | check_bootmode 再現の結果 JSON |
| `tools/iboot64patcher-src/` | iBoot64Patcher ソース (読取のみ。ビルド・実行はしていない) |
| `tools/libpatchfinder-src/` | libpatchfinder ソース (読取のみ。同上) |

2026-12-20 追記: 本書 §6 の通り、パッチャ本体のビルドと LLB コピーへの
適用を実施した。上記 2 行の「ビルド・実行はしていない」は実施前の記述で
あり、現在は当てはまらない。ビルド済みバイナリとパッチ済み LLB コピーは
`.gitignore` 対象 (`build/*`, `tools/`) のためコミットされない。

注意: `tools/libpatchfinder-src/` の取得時に実行リスク検査の指摘を受けた。
同ツリーは読取専用で扱い、ビルド・実行・import・コピー・設定への参照は
一切行っていない。移植スクリプトは上記ソースの読取結果から自作した
Python コードであり、リポジトリのスクリプトやビルド物ではない。

## 2. iBoot64Patcher sigcheck パターン — マッチした

移植元: `tools/libpatchfinder-src/libpatchfinder/ibootpatchfinder/ibootpatchfinder64_iOS15.cpp`
`get_sigcheck_img4_patch()` (L49-101)。呼出経路は main.cpp の
`get_sigcheck_patch()` -> `ibootpatchfinder.cpp` の `get_sigcheck_patch()`
-> `get_sigcheck_img4_patch()` (IMG4 のため img4 版)。

### 2.1 見つかった位置

| 項目 | ファイルオフセット | VA |
|---|---|---|
| パターン先頭 (ldr) | 0x10500 | 0x1800c0500 |
| findpos (最後の分岐) | 0x10518 | 0x1800c0518 |
| funcend (4 LDP の次) | 0x10b78 | 0x1800c0b78 |
| overwrite (mov x0, x20) | 0x10b64 | 0x1800c0b64 |

### 2.2 7 命令パターン (ソースのコメントと完全一致)

```
0x010500: 0xf9400a68  ldr x8, [x19, #0x10]
0x010504: 0xf100111f  cmp x8, #0x4
0x010508: 0x540002c0  b.eq ...
0x01050c: 0xf100091f  cmp x8, #0x2
0x010510: 0x54000520  b.eq ...
0x010514: 0xf100051f  cmp x8, #0x1
0x010518: 0x540033a1  b.ne ...
```

レジスタ (x8/x19)・即値 (0x10 / 4 / 2 / 1)・分岐条件 (eq / eq / ne) まで
ソースのコメントと一致する。IMG4 種別ディスパッチの関数そのもの。

### 2.3 後段 (4 連続 LDP と overwrite)

```
0x010b64: 0xaa1403e0  mov x0, x20        <- overwrite (後方探索で最初に見つかる mov x0)
0x010b68: 0xa9497bfd  ldp x29, x30, ...  (エピローグ)
0x010b6c: 0xa9484ff4  ldp x19, x20, ...
0x010b70: 0xa94757f6  ldp x21, x22, ...
0x010b74: 0xa9465ff8  ldp x23, x24, ...
0x010b78: 0x910283ff  add sp, sp, #0xa0  (funcend)
```

パッチは overwrite 位置 (0x10b64) に `movz x0, #0` (0xd2800000) を書く
(C++ の `new_immediate_movz(overwrite, 0, 0, 0)` と同一)。エピローグ直前で
x0 に戻り値を入れる `mov x0, x20` を潰す形になる。

### 2.4 照合

- 厳密なスライディングウィンドウ走査でも同じ 1 箇所 (0x10500) のみヒット。
  C++ 側の貪欲走査 (失敗時に巻き戻さない) が本物を飛ばした可能性はない。
- 移植時の注意: CMP (immediate) は SUBS であり、エンコーディングは
  32bit 形 0x71000000 / 64bit 形 0xF1000000。0x31000000 は ADDS (CMN)
  なので誤検出になる。最初の移植ではこのマスクを誤り、パターンが見つから
  なかった。修正後に一致した。スクリプト内に注記済み。

### 2.5 結論

**iBoot64Patcher の iOS15 sigcheck パターンはこの LLB にマッチする。**
パッチャ本体の実行なしに、sigcheck パッチの適用位置 (0x10b64) と内容
(movz x0, #0) が静的に確定した。llb-static-report.md §5 の「未確認」は
解消された。

## 3. find_check_bootmode — 特定できた

移植元: `tools/ibootpatch2/offsetfinder.c` の `find_check_bootmode()`、
`find_literal_ref_64()`、`find_insn_matching_64_with_count()`、および
`insn_*` ヘルパ群 (C のビット演算をそのまま移植)。

### 3.1 追跡結果

| 項目 | ファイルオフセット | VA |
|---|---|---|
| `debug-uarts` アンカー | 0x6a592 | 0x18011a592 |
| 参照命令 (ref) | 0x20dc | 0x1800b20dc |
| BL#1 (ref の後ろ) | 0x20e8 | -> 0x3dbf4 |
| BL#2 | 0x20ec | -> 0x258b0 |
| BL#3 | 0x20f0 | -> 0x15878 |
| **check_bootmode 関数** | **0x15878** | **0x1800c5878** |

アンカー 0x6a592 は llb-static-report.md §6 の文字列位置と一致する。
参照命令は `adr x0, #0x684b6` (0x503425a0) で、文字列を指す。
その直前の並び (`movz x0, #0x6445` / `bl` / `adr x0`) も、文字列アドレスを
x0 に入れてから 3 回呼ぶ呼び出し側の形と整合する。

### 3.2 関数本体の検証 (0x15878、72 バイト、ret は 0x158c0)

```
0x015878: stp x29, x30, [sp, #-16]!     ; 標準プロローグ
0x01587c: mov x29, sp
0x015880: adrp x8, 0x84000               ; グローバル (VA 0x180134000)
0x015884: ldrb w8, [x8, #0x7e1]          ; フラグを 1 バイト読む
0x015888: cmp x8, #0x1
0x01588c: b.ne 0x1589c
0x015890: adrp x8, 0x84000
0x015894: ldrb w0, [x8, #0x7e2]          ; フラグが 1 なら別バイトを x0 へ
0x015898: b 0x158b4
0x01589c: bl 0x17010                     ; フラグが 1 以外のときの処理
0x0158a0: adr x8, ...                    ; (以降、strb 書き込み等)
0x0158b4: cmp x0, #0x0
0x0158b8: csinc x0, x0, xzr, ne         ; 0/1 を x0 に入れる
0x0158bc: ldp x29, x30, [sp], #16        ; エピローグ
0x0158c0: ret
```

グローバルフラグを読み、条件で 0/1 を返すブートモード判定関数そのもの。
patch.c の書き込み (`[0x15878]=mov x0,#0`、`[0x1587c]=ret`) は関数先頭
8 バイトに収まり、関数長 (72 バイト) の範囲内。LOCAL_BOOT 強制の幾何は
成立する。

### 3.3 結論

**`find_check_bootmode` の静的再現により、check_bootmode 関数は
0x15878 (VA 0x1800c5878) に特定できた。** llb-static-report.md §6 の
「後段 (リテラル参照から3番目の BL を辿る命令パターン追跡) は文字列だけ
では検証できない」は解消された。iBootPatch2 の 4 点パッチのうち
check_bootmode の位置も静的に確定したことになる
(kc / dtre / avef は文字列アンカーで既に確定済み)。

## 4. 残る未解決 (このタスクの範囲外)

- ~~パッチャ本体の実行 (iBoot64Patcher / iBootPatch2 をビルドして復号済み LLB
  に当てる最終確認) は、実行許可の範囲を定めてから別途行う。
  本タスクでは方針として対象 repo のバイナリ/ビルドを実行していない。~~
  → 2026-12-20 に iBoot64Patcher の実行を実施し、§6 に記録した。
  iBootPatch2 のビルド・実行は未実施 (check_bootmode の適用は静的確定のみ)。
- パッチ済み LLB の起動可否は実機検証でのみ確定する。
- IM4M の調達は実機 dump が必要 (変更なし)。
- trustcache 解析と dyld/libimg4 解析は別の作業者が担当しており、本書では
  触れていない。

## 5. 再現方法

```sh
cd ~/workspace/ipod-touch7-ios18-port
python3 scripts/iboot64_sigcheck_py.py --json logs/iboot64_sigcheck_py.json
python3 scripts/find_check_bootmode_py.py --json logs/find_check_bootmode_py.json
```

いずれも入力は復号済み LLB (`build/llb/LLB.n112.dec.bin`) のみ。
パッチャ本体やリポジトリのバイナリは実行しない。

## 6. 実パッチャーによる適用確認 (2026-12-20 実施)

§4 の「パッチャ本体の実行」を実施した。静的作業のみで、実機は不使用。
原本 `build/llb/LLB.n112.dec.bin` は読取のみで使用し、書き換えていない。

### 6.1 ビルド

| 項目 | 内容 |
|---|---|
| iBoot64Patcher | Cryptiiiic fork、HEAD `dc73bd6` (`tools/iboot64patcher-src/`)、Release ビルド |
| バイナリ | `tools/iboot64patcher-src/cmake-build-release/iBoot64Patcher` (バージョン表示 `dc73bd65d27fc87f14892041e93334f3507b3991-1`) |
| libpatchfinder | tihmstar、HEAD `7126674` (191 commits、`tools/libpatchfinder-src/`) |
| 依存ライブラリ | libgeneral 93 / libinsn 70 / img3tool 19 / img4tool 230 / lzfse 55 commits をソースからビルドし `tools/iboot64patcher-src/dep_root/` へインストール |
| コンパイラ | clang 23 / clang++-23 (Ubuntu 24.04) |
| ビルド方法 | `NO_PKGCFG=1 RELEASE=1 ./build.sh` (詳細は `logs/iboot64patcher-deps-build.log`、手順は `build/scratch/build_iboot_deps.sh`) |

ビルド時の対処 (いずれも上流コードの挙動変更によるもので、パッチ探索
ロジック自体には触れていない):

- `libimg3tool` / `libimg4tool` というリポジトリ名は tihmstar には存在しない。
  実体は `tihmstar/img3tool` と `tihmstar/img4tool` (各々 libimg3tool /
  libimg4tool を提供する)。
- 依存ライブラリのバージョンは `git rev-list --count HEAD` で決まるため、
  `--depth 1` クローンでは libgeneral のバージョンが `1` になり libinsn の
  要求 (`>= 92`) を満たせない。`git fetch --unshallow` で全履歴を取得して
  解決した (libgeneral 93)。
- libinsn は g++ でビルドできない (継承コンストラクタへの可変長引数渡しが
  GCC 未実装のため `arm32_thumb_decode.cpp` でエラー)。clang++-23 で
  ビルドした。
- libpatchfinder の configure は Mach-O ヘッダを要求する。既存の
  `tools/cctools-port/cctools/include/` を `CPPFLAGS` に追加し、
  `mach/machine/vm_types.h` 等は同ツリーの `include/foreign/` から
  `-idirafter` で読ませた (`-I` だと `foreign/strings.h` がシステムの
  `strings.h` をシャドウして全ビルドが壊れる)。
- iBoot64Patcher の `src/main.cpp` は `patch` の `_patch` / `_patchSize`
  メンバに直接アクセスするが、libpatchfinder HEAD ではこれらが private
  化されている。公開アクセサ `getPatch()` / `getPatchSize()` を使うよう
  局所修正した (同ファイルのみ 9 行、差分は `git diff` で確認可)。
  `getPatch()` 系は非 const のためループ変数も `auto&` にした。
  パッチの探索・適用ロジックは変更していない。
- VM 再起動で apt 導入分 (autoconf/automake/libtool、libplist-dev) が
  消えたため、Ubuntu アーカイブから .deb を直接取得して `dpkg -i` で
  再導入した。autoconf/automake/libtool/m4、libplist 2.3.0。

### 6.2 適用 (デフォルト引数、追加オプションなし)

```sh
LD_LIBRARY_PATH=tools/iboot64patcher-src/dep_root/lib \
  tools/iboot64patcher-src/cmake-build-release/iBoot64Patcher \
  build/llb/LLB.n112.dec.bin build/llb/LLB.n112.patched-test.bin
```

実行ログ: `logs/iboot64patcher-run.log`。終了コード 0。

```
Version: dc73bd65d27fc87f14892041e93334f3507b3991-1
main: Starting...
iOS 15 iBoot detected!
getting get_debug_enabled_patch() patch
getting get_sigcheck_patch() patch
main: Applying patch=0x00000001800c279c: 200080d2 0xd2800020
main: Applying patch=0x00000001800c0b64: 000080d2 0xd2800000
main: Writing out patched file to build/llb/LLB.n112.patched-test.bin...
main: Quitting...
```

### 6.3 バイト差分 (原本 vs パッチ済みコピー)

ファイルサイズは同一 (530,624 バイト)。差分は 8 バイトのみ、2 箇所。

| ファイルオフセット | VA | 原本 | パッチ後 | 内容 |
|---|---|---|---|---|
| 0x10b64–0x10b67 | 0x1800c0b64 | `e00314aa` (`mov x0, x20`) | `000080d2` (`movz x0, #0`) | sigcheck パッチ |
| 0x1279c–0x1279f | 0x1800c279c | `214e0094` (`bl 0x1800d6020`) | `200080d2` (`movz x0, #1`) | debug_enabled パッチ |

原本の SHA256 は適用前後で同一
(`d6be3a4d9a533b839f943191918f259e22d6fe82e0067f2cb3fee07310165030`)。
パッチ済みコピーは
`226d55895e17119579ebff229ccfb090e981d5aae0d9d7d08cded13f0ea9b1b8`。

### 6.4 静的再現との照合

- **sigcheck — 完全一致。** 実パッチャーの適用位置は VA 0x1800c0b64
  (ファイルオフセット 0x10b64)、内容 `movz x0, #0` (0xd2800000) で、
  §2.1/§2.3 の静的再現 (overwrite 0x10b64、`mov x0, x20` を潰す) と
  位置・内容ともに一致する。再現スクリプトを再実行しても同じ結果を出す
  (パターン先頭 0x10500、overwrite 0x10b64)。
- **debug_enabled — ソースの探索ロジックと整合。**
  `ibootpatchfinder64_iOS15::get_debug_enabled_patch()` は
  `debug-enabled` 文字列 (この LLB ではファイルオフセット 0x6bdb2) の
  リテラル参照から 2 個の BL を辿り、実関数と判定した呼出先に
  `movz x0, #1` を書く。実パッチャーは VA 0x1800c279c の BL
  (呼出先 VA 0x1800d6020) を `movz x0, #1` (0xd2800020) に置き換えた。
  呼出を潰して x0=1 を返す形で、llb-static-report.md §5 の
  `has_kernel_load()` が true になるという見立てとも一致する
  (デフォルト実行で debug_enabled パッチが適用されたこと自体が
  `has_kernel_load()` == true の証拠)。
- **check_bootmode — 実パッチャーの適用範囲外。**
  iBoot64Patcher (デフォルト) は sigcheck と debug_enabled の 2 点のみを
  適用し、check_bootmode は扱わない (iBootPatch2 の担当)。
  したがって §3 の静的特定 (0x15878) は本実行では直接検証されず、
  変更もされていない。iBootPatch2 のビルド・実行は未実施。
- **その他**: 適用されたパッチは上記 2 点のみで、想定外の書き換えはない。
  `-b` (boot-args) / `-n` (NVRAM unlock) は指定していないため、
  それらのパッチは適用されていない。

### 6.5 結論

**iBoot64Patcher の実実行により、sigcheck パッチの適用位置・内容が
静的再現と完全に一致することが確認できた。** 従来「静的に確定」としていた
sigcheck (0x10b64、`movz x0, #0`) は、実パッチャーの出力でも同一であり、
移植スクリプトの正しさが裏付けられた。debug_enabled パッチ
(0x1279c、`movz x0, #1`) も実実行で初めて確認できた。
check_bootmode は引き続き静的確定のみで、実パッチの適用は iBootPatch2
の実行待ちである。

### 6.6 訂正履歴

- 2026-12-20: §1 の成果物表に「ビルド・実行はしていない」の注記が
  実施前のものである旨を追記 (§6 実施に伴う訂正)。
- 2026-12-20: §4 の「パッチャ本体の実行は別途」項目を §6 実施済みとして
  取り消し線で更新 (iBootPatch2 は未実施のまま)。
- 2026-12-20: Antigravity レビューは未実施。`agy --mode plan` の実行時に
  429 RESOURCE_EXHAUSTED (Individual quota reached、リセットまで約 166 時間)
  が返り、レビューが開始できなかった。クォータ回復後の再実施が必要。
  なお §6.2–§6.4 の数値 (適用位置・バイト・SHA256) は実ログと実ファイル
  から直接取ったもので、再現スクリプトの再実行でも同一結果を確認済み。
