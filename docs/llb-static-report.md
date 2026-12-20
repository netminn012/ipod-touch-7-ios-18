# LLB 静的解析レポート (分野5: LLB・ブートチェーン)

対象: iPod touch 7 (N112AP) の iOS 15.8.8 (19H422) LLB
実施日: 2026-11-30。方法: HTTP Range 抽出 + Python によるバイト解析 + 公開鍵による復号 (openssl は OS 標準の AES 計算のみに使用)。対象 repo のコード/バイナリは実行していない。実機は不使用。
凡例: = 実データで確認。= 根拠ある解釈。= 残件。

## 1. 取得結果

- 取得元 IPSW: `iPodtouch_7_15.8.8_19H422_Restore.ipsw` (ipsw.me API で確認した Apple 公式 URL)
- ファイル: `build/llb/LLB.n112.RELEASE.im4p` (IPSW 内パス `Firmware/all_flash/LLB.n112.RELEASE.im4p`)
- サイズ 530,783 バイト、SHA-256 `8dfda5faef9254215c3f82abe4fc780e5277aa4b2ab4aa558ad07fcdb21cbec8`
- 取得スクリプト: `scripts/extract_llb.py` (`scripts/ipsw_partial.py` の Range 抽出を再利用)
- 備考: 同じ IPSW の `iBoot.n112.RELEASE.im4p` は同サイズだが SHA-256 が異なり、LLB とは別物

## 2. IMG4/IM4P 構造

`scripts/analyze_llb.py` の ASN.1 スケルトン解析結果:

| オフセット | 要素 | 内容 |
|---|---|---|
| 0 | SEQUENCE | 全長 530,778 |
| 5 | IA5String | `IM4P` |
| 11 | IA5String | `illb` (イメージタイプ = LLB) |
| 17 | IA5String | `iBoot-7459.140.15` (説明フィールド = iBoot 版数) |
| 36 | OCTET STRING | ペイロード 530,624 バイト (暗号化) |
| 530,665 付近 | KBAG 構造 | 後述 |

## 3. 暗号化と KBAG

- ペイロードのバイトエントロピーは **8.000 bits/byte** (完全ランダム相当) で、全域暗号化されている。
- 文字列 `KBAG` は IM4P の DER 内には現れない (IM4P では KBAG はラベル文字列ではなく構造で格納されるため)。末尾を構造解析すると `SEQUENCE { SEQUENCE { INTEGER 1, OCTET STRING(16)=IV, OCTET STRING(32)=鍵,...}}` という KBAG 形式 (本番/開発の2エントリ) が実在する。
- したがって復号には KBAG を SEP の GID 鍵で開くか、開封済みの IV/Key が必要。後者が公開されていた (§4) ため実機不要で復号できた。

## 4. Firmware Keys の公開状況と復号

- TheAppleWiki の専用ページ **Keys:SkyUpdate 19H422 (iPod9,1)** に、LLB / iBSS / iBEC / iBoot / SEP ファームの IV・Key が公開されている (2026-11-30 に API 経由で取得・確認)。LLB 分は `build/llb/keys.json` に出典付きで保存した。
- その公開鍵で LLB ペイロードを AES-256-CBC 復号 (`scripts/decrypt_llb.py`) し、次で成否を検証した:
- オフセット `0x300` の u64 = **`0x1800B0000`** — T8010 の iBoot ベースアドレスとして正しい値。復号成功の決定的な証拠。
- 復号物: `build/llb/LLB.n112.dec.bin` (530,624 バイト)
- **結論: LLB の復号に実機 (gaster kbag) は不要。** 先行評価で「復号は実機依存」としていた部分は、少なくとも 15.8.8 の LLB/iBSS/iBEC/iBoot については公開鍵で VM 内完結する。これは SSHRD がキー不要方式を採る理由 (実機 kbag) とは別の、もう一つの経路が開いているという意味でもある。

## 5. iBoot64Patcher への適合

- 版数: IM4P 説明フィールドと復号物オフセット `0x280` の文字列の両方が **`iBoot-7459.140.15`**。libpatchfinder の世代判定 (`0x280` の数値) では 7459 ≥ 7400 で **iOS15 クラスが選択される**。
- `__PAGEZERO`: 復号物の **`0x6c404` に存在**。→ iBoot64Patcher の `has_kernel_load()` が true になり、LLB でも debug-enabled / boot-args パッチが「黙ってスキップ」されずに適用対象になる (SOURCE_AUDIT §2.5 の分岐条件を実物で解消)。
- iOS15 用 sigcheck パッチの命令パターン (`get_sigcheck_img4_patch`) がこのバイナリにマッチするかは、libpatchfinder 自体を実行しない方針のため未検証。パターン探索型であることと、同一世代の iBSS/iBEC への適用実績 (SSHRD) からのでは適合見込みは高い。
  → **確認済み（2026-12-20）**：Python 移植 (`scripts/iboot64_sigcheck_py.py`) により 7 命令パターンが 0x10500 にマッチし、overwrite 位置は 0x10b64 (`mov x0, x20`)。レジスタ・即値・分岐条件までソースのコメントと完全一致。詳細は `docs/ibootpatcher-static-repro.md` §2。

## 6. iBootPatch2 への適合

`offsetfinder.c` (ipad6 ブランチ) の探索仕様と、復号済み LLB の実データを突き合わせた:

| 探索関数 | 探索文字列 | N112 LLB での位置 | 判定 |
|---|---|---|---|
| `find_kc` | `/System/Library/Caches/com.apple.kernelcaches/kernelcache` | `0x6acef` | ✅ |
| `find_dtre` | `/usr/standalone/firmware/devicetree.img4` | `0x6ad29` | ✅ |
| `find_avef` | `AVE.img4` | `0x6c54c` | ✅ |
| `find_check_bootmode` | アンカー文字列 `debug-uarts` | `0x6a592` | ✅ (アンカーのみ) |

- 書き換え位置の幾何も一致: `find_kc` の戻り値 (文字列先頭 +0x38) は `kernelcache` 末尾の `e` を指し、`d` への置換で `kernelcachd` になる。`find_dtre` の +34 バイト目も `devicetree` 末尾の `e` で、`devicetred.img4` になる。`find_avef` は先頭2文字の置換で `EVA.img4` になる。iPad 6 で使われた改名規則が N112 の LLB でもそのまま成立する。
- `find_check_bootmode` の後段 (リテラル参照から3番目の BL を辿る命令パターン追跡) は文字列だけでは検証できない。Python への移植による静的再現が次の課題。
  → **確認済み（2026-12-20）**：Python 移植 (`scripts/find_check_bootmode_py.py`) により check_bootmode 関数は 0x15878 (VA 0x1800c5878) に特定できた。`debug-uarts` アンカー 0x6a592、参照命令 `adr x0` (0x20dc)、3 番目の BL (0x20f0) が同関数を指す。関数本体はグローバルフラグを読み 0/1 を返す形。詳細は `docs/ibootpatcher-static-repro.md` §3。
- バグ修正: `patch.c` の `find_avef` 直後の `if(!dtre)` (raw 194行版の133行目。先行精読での表示行 L251 に対応) を `if(!avef)` に直すパッチを作成し、実際に適用できることを検証した → `patches/ibootpatch2-fix-avef-check.patch`。修正しないと、AVE 文字列が無い入力で avef=0 のまま書き換え処理に進み、ファイル先頭を破壊する。

## 7. パッチ連鎖の静的見通し

| 段 | 内容 | 状態 |
|---|---|---|
| 復号 | 公開 Firmware Key で LLB を平文に | ✅ 静的検証済み (本レポート) |
| iBoot64Patcher | sigcheck 無効化 (+ debug/boot-args は `__PAGEZERO` ありで有効) | ✅ 静的再現でパターンマッチ確認済み (2026-12-20)。7 命令パターンは 0x10500、overwrite は 0x10b64。パッチャ本体の実行による最終確認のみ残る |
| iBootPatch2 | LOCAL_BOOT 強制 + kernelcachd/devicetred/EVA 改名 | ✅ 文字列アンカー・書き換え幾何に加え、check_bootmode 追跡も静的再現で確認済み (2026-12-20、関数 0x15878)。バグ修正パッチ作成済み。パッチャ本体の実行による最終確認のみ残る |
| IM4M 再署名 | パッチ済み LLB を端末の IM4M で包む | 実機依存 (下記) |

## 8. 実機依存として残るもの (分離)

- **IM4M の調達**: パッチ済み LLB を起動可能にするには、その端末の onboard blob 由来 IM4M が必要で、これは実機からの dump でしか得られない (iPad 6 方式でも実機工程)。汎用 shsh 由来 IM4M で代替できるかは未確認。
- **gaster kbag 復号**: LLB については公開鍵で不要になった。ただし公開鍵が無い将来ビルドや他コンポーネントでは再び実機 SEP が必要になる経路として残る。
- **パッチャの実行そのもの**: 本タスクでは方針として対象 repo のバイナリ/ビルドを実行していない。パッチ適用の最終確認 (パッチャをビルドして復号済み LLB に当てる) は、実行許可の範囲を定めてから別途行う。
- **起動可否**: LLB がパッチ後に実際に N112 で走るかは実機検証でのみ確定する (現時点では禁止事項)。

## 9. 成果物

- `build/llb/LLB.n112.RELEASE.im4p` — 取得した LLB 本体
- `build/llb/LLB.n112.dec.bin` — 公開鍵で復号した平文 LLB
- `build/llb/keys.json` — TheAppleWiki 公開の LLB IV/Key (出典付き)
- `scripts/extract_llb.py` / `scripts/analyze_llb.py` / `scripts/decrypt_llb.py` — 取得・構造解析・復号/検証スクリプト
- `patches/ibootpatch2-fix-avef-check.patch` — iBootPatch2 バグ修正 (適用検証済み)
- `scripts/iboot64_sigcheck_py.py` / `scripts/find_check_bootmode_py.py` — iBoot64Patcher sigcheck・iBootPatch2 check_bootmode 追跡の Python 静的再現 (2026-12-20)。`docs/ibootpatcher-static-repro.md` に報告
- `logs/iboot64_sigcheck_py.json` / `logs/find_check_bootmode_py.json` — 上記 2 スクリプトの結果 JSON
- `logs/extract_llb.log` / `logs/llb_static.log` / `logs/llb_decrypt.log` — 実行ログ
