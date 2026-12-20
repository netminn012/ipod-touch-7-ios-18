# N112_COMPATIBILITY — 機種差分と転用判定

Phase 3 (差分) と Phase 4 (A–E 判定) をまとめた文書。根拠は SOURCE_AUDIT.md の行番号を参照。
凡例: A=そのまま利用可能 / B=設定変更で利用可能 / C=コード修正が必要 / D=新規実装が必要 / E=実現可能性が低い。

## 1. 機種パラメータ比較

| 項目 | iPod touch 7 (対象) | iPad 6 (移植元) | iPad 7 (ドナー) |
|---|---|---|---|
| 識別子 | iPod9,1 | iPad7,5 / 7,6 | iPad7,11 / 7,12 |
| BoardConfig | N112AP | J71bAP / J72bAP | J171AP / J172AP |
| CPID | 0x8010 | 0x8010 | 0x8010 |
| BDID | 0x16 | 0x18 / 0x1A | 0x1C / 0x1E |
| SoC | T8010 (A10, 1.64GHz に制限) | T8010 (A10) | T8010 (A10) |
| RAM | 2GB | 2GB | 3GB |
| 画面 | 4.0" 1136×640、MIPI DSI | 9.7" 2048×1536 | 10.2" 2160×1620、eDP (displayport) |
| Touch ID | なし | あり | あり |
| Cellular | なし | あり (J72b) | あり (J172) |
| 最終 OS | iOS 15.8.8 (19H422) | iPadOS 17.7.11 (21H461) | iPadOS 18.7.12 (22H390) |
| 音声コーデック | Cirrus CS42L81 | — | — |

## 2. DeviceTree 差分

- ノード差分: N112 のみに存在 20件 / J171 のみに存在 54件。
- 表示系が最大の構造差: N112 は `arm-io/mipi-dsim/lcd` (MIPI DSI)、J171 は `arm-io/displayport/lcd` (eDP)。**ドナー DT の表示ノードは移植対象ではなく、N112 側ノードを残すのが正解**。
- タッチ: N112 は `spi2/multi-touch`、J171 は `spi3/multi-touch`。接続バスから違う。
- J171 のみに存在し、18 世代で必須性が疑われるもの: `/osenvironments` の darwinos 環境ノード群 (embedded/macos/trusted/repair)、`/machine-timeouts`、`/chosen/dynamic-object-map`、`/chosen/lock-regs/amcc/amcc-ctrr-b/c/d`。N112 の 15 世代 DT には丸ごと無い。
- iPad 6 の dt diff が追加した jpeg1/dart-jpeg1 ノードは、J71b の 17 世代 DT に 18 カーネルが要求するノードが欠けていたための追加。N112 側で同種の欠落があるかは、N112 DT と J171 DT のノード対応表を作って個別に判定する必要がある (パーサで機械的に出せる)。
- ルートプロパティ差分は compatible / model / target-type 等の識別系のみで、構造的な差は小さい。

## 3. CPU クロック・電源管理

- `arm-io/pmgr` ノードは両 DT でほぼ同一: `voltage-states0`、`perf-regs`、`lost-perf-thresholds`、`clocks` の中身まで一致。
- 検出できた数値差は `mcx-fast-cpu-frequency` の **1644 (N112) / 1944 (J171)** 等の少数。
- 結論: 自機 DT を土台にする iPad 6 方式では、クロック/電圧テーブルは自動的に N112 の値になる。残る検証は「18 世代の CLPC/pmgr ドライバが 15 世代のテーブル形式を受け付けるか」で、プロパティ名と構造が同一であることは実測済みの追い風。

## 4. コンポーネント別 転用判定 (Phase 4)

| # | コンポーネント | 判定 | 根拠 |
|---|---|---|---|
| 1 | openra1n (ipad6 ブランチ) | **A** | 判定は SRTG 文字列→CPID のみ (openra1n.c L1400–1404)。BDID 分岐なし。T8010 全機共通 |
| 2 | img4 (img4lib) | **A** | 汎用ツール。IM4M での包み直しは機種非依存 |
| 3 | aeota get_key.py | **A** | Python + requests/pyhpke、OS 非依存 (get_key.py L24–26)。要ネットワーク |
| 4 | AEA 復号 (blacktop ipsw) | **B** | Linux で完結する仕組みは公式ガイドで実証。22H390 の FCS 鍵の内蔵有無が未検証 |
| 5 | devicetree-parse (parse 側) | **A** | フォーマット仕様が 15/18 両 DT で同一と実測 (自作パーサで全バイト解析成功) |
| 6 | devicetree-repack | **B** | Objective-C 製 (repack.m)。Linux 動作が未検証。自作パーサの逆変換で代替する手もある |
| 7 | iBoot64Patcher | **B** | 世代判定は iBoot バージョン文字列で iOS15 クラスが実在 (libpatchfinder L201–293)。LLB では `__PAGEZERO` 有無で boot-args/debug パッチが黙って外れる点に注意 |
| 8 | iBootPatch2 | **C** | 探索は文字列ベースで 15 世代 LLB にも当たる見込みだが、実物未検証。加えて find_avef のチェックバグ (patch.c L251) の修正が先 |
| 9 | SSHRD_Script (15.8.8 用) | **A** (ツールとして) | darwin_major=21 で Linux 可、キー不要 (gaster decrypt)、0x8010 用 shsh 同梱。※実機使用は現在の許可範囲外 |
| 10 | Legacy-iOS-Kit | **B** | Linux バイナリ一式あり。ただし ramdisk はキー依存で iOS 18 は明示拒否 (restore.sh L13959)。補助ツールとして |
| 11 | turdus PongoOS + sep_racer | **C** | ローダ層は socnum のみで分岐し 0x8010 は明示対象 (sep.c L2089–2124) = 原理は A 相当。ただし sep_racer はクローズドで `sep_flag 0x12` の意味が不明。値を変える必要が出た場合に手が出せない |
| 12 | SEP ファーム (j171) の起動時ロード | **B** | 機構は T8010 で実績あり (iPad 6)。N112 向けの変数は DT 前提 (sep_setup の panic 条件) と SEP 永続データの世代引き継ぎ (未確認) |
| 13 | palera1n KPF (iOS15 ブランチ) | **C** | **必須修正を特定**: `ipad6_ipados18` 判定 (kpf/main.c L5110–5123) の model リストが iPad7,1〜7,6 のみで **iPod9,1 が含まれない**。ここに iPod9,1 を足さないと graft 検証無効化と boot_args 18 形式化が発動しない。カーネルが同一バイナリのためパターン側は問題ない見込み |
| 14 | palera1n CLI / jbinit | **A** | 公式サポートに iPod touch 7 × iOS 15 が明記 (palera1n.1)。setup_fakefs は本手法では未使用 |
| 15 | カーネル (kernelcache.release.ipad7c) | **A** | 無改造で IM4M 包み直しのみ。iPad 6 の実績どおり |
| 16 | LLB (N112 の 15.8.8) | **B** | 復号は gaster kbag (キー不要) か Firmware Keys の二経路。パッチ連鎖 (iBoot64Patcher→iBootPatch2→IM4M) は設計済み |
| 17 | DeviceTree (N112 用 18 対応版) | **D** | 土台 (自機 DT) と道具 (パーサ) はあるが、15→18 の差分そのものは新規作成。差分カテゴリは iPad 6 の diff と本書 §2 が雛形になる |
| 18 | Cryptex 環境 (15 の Preboot に構築) | **D** | 最大の新規実装。設計案は BLOCKERS.md §1 |
| 19 | rootfs 固有ファイル移植・差し戻し | **C** | コピー規則は `n112` パターンに読み替え。BlueTool 等の差し戻しは世代差3で効くか不明、個別検証が必要 |
| 20 | MobileGestalt / idiom 調整 | **B** | rootfs 構築時に plist を直接編集できる立場 (misaka26 系の知見)。4インチ向け SpringBoard 挙動の詰めは残る |
| 21 | jetsam / 2GB 対応 | **B** | iPad 6 (2GB) が 18 を起動した実績が土台。jetsam プリセットの機種別 plist は rootfs 復号後に確認・移植 (BLOCKERS.md §6) |

E 判定は今回なし。全コンポーネントに「実績のある経路」か「具体的な修正点」がある。
