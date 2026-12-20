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

- パッチャ本体の実行 (iBoot64Patcher / iBootPatch2 をビルドして復号済み LLB
  に当てる最終確認) は、実行許可の範囲を定めてから別途行う。
  本タスクでは方針として対象 repo のバイナリ/ビルドを実行していない。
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
