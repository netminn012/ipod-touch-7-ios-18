# レビュー依頼（iPod touch 7 iOS 17 ポート、17 トラック成果物）

あなたは技術レビュアーである。対象は iPod touch 7（N112AP、A10、2GB RAM、iOS 15.8.8）へ iPad 7（J171AP、A10、3GB RAM）の iPadOS 17.7 を移植するプロジェクトの成果物である。手法は公開プロジェクト amy-and-nicole/iphone-7-7p-ios-18、amy-and-nicole/iphone-7-7p-ios-16、asdfugil/ipad6-ipados18 を ground truth とする。Web 検索を含むフルアクセスで、主張をこれらのリポジトリ・Apple 公開ドキュメント・ipsw.me と照合してよい。

## 出力形式（厳守・簡潔に）
- 最初の行に判定：`判定: OK` または `判定: NEEDS FIXES`。
- 指摘は最大 5 件、重要な順。各指摘は：重要度（critical / major / minor）、何が誤りか（2〜3 文）、根拠・出典（ローカルファイルはパス＋行番号、Web は URL）、修正提案（1〜2 文）。
- 正しいと確認できた点は最大 5 件、各 1 行。
- 前置きなし。文書の全文を繰り返すな。
- パス・行番号・数値をでっち上げないこと。確認できなかったものは「未検証」と明記すること。

## レビュー対象文書（以下にインラインで含める）
対象：docs/15-files-report.md §4 項番 3〜5（パノラマ ACT 値、カメラ hasFlash、thermalmonitord 再署名の項番）。
レビュー観点：(1) パノラマ ACT 値：ACTFrameWidth 3264／ACTFrameHeight 2448／ACTPanoramaMaxWidth 13632、ドナーの plist をそのまま使う決定は正しいか。(2) カメラ hasFlash：【注意】この項番は 2026-12-31 に訂正済みである。結論は「背面の hasFlash／hasTorch は削除しない。15 plist の True のまま残す」である。iPod touch 7 の背面カメラに LED フラッシュがあるという訂正後の結論が正しいか、EveryMac／PhoneArena／Notebookcheck の仕様記載と照合して検証すること。訂正前の「削除する」決定は誤りであり、正しい前提として扱ってはならない。ドナー J171 の plist に背面の両キーが無いのは iPad に背面フラッシュが無いため、という説明は正しいか。(3) thermalmonitord 再署名の項番（§3.5〜3.6 への参照）の記述は整合しているか。
```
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
5. **thermalmonitord の再署名。** §3.5–3.6 のとおり。VM 内では署名手段が
   無いため、オーバーレイ組み込み前にユーザーの PC 側（Ubuntu USB 環境）
   で ad hoc 再署名すること。`thermalmonitord.18-n112-patched` は未署名の
   まま置いてある。手順：
   1. 環境：ユーザーの Ubuntu USB（永続 Ubuntu デスクトップ。2026-12-31
      決定）または macOS。VM 内では行わない（§3.6）。
   2. ツール：ldid。入手経路：(a) ソースからビルド
      （github.com/ProcursusTeam/ldid。検証可能な経路）、(b) リポジトリ内の
      プリビルト `tools/legacy-kit/bin/linux/x86_64/ldid`
      （v2.1.5-procursus7）。Ubuntu の apt には ldid は無い。
      macOS では上流と同じ `codesign -f -s - <binary>` でもよい
      （`docs/iphone7-ios18-adaptation.md` L21、L172）。
   3. 元ファイルは変更しないこと。コピーを作って署名する：
      `cp build/15-files/thermalmonitord/thermalmonitord.18-n112-patched /tmp/thermalmonitord.18-n112-patched-signed`
      → `ldid -S /tmp/thermalmonitord.18-n112-patched-signed`
      （ad hoc。entitlements ファイルは付けない。thermalmonitord に
      entitlements は不要 — iPhone 7 の thermalfix
      （`refs/iphone-7-7p-ios-18/tools/thermalfix/`）はパッチのみで
      entitlements を付けていない）。stock は
      `thermalmonitord.18-stock` として保持済み（上流の `.orig` 慣行と
      同じ。`docs/iphone7-ios18-adaptation.md` L44）。
   4. 完成品は `build/15-files/thermalmonitord/thermalmonitord.18-n112-patched-signed`
      として VM に戻す。
   5. 検証（署名後に行うこと）：
      - `ldid -e` / `otool -l` / `ipsw macho info` で LC_CODE_SIGNATURE
        の存在を確認する。
      - 5 ワードが intact であること：`scripts/thermalmonitord_switch_sim.py
        <signed-binary>`（引数にバイナリのパスを取る）で N112AP が CASE に
        到達することを再確認する。`scripts/thermalmonitord_hash.py` で
        ハッシュ再現も行う。
      - 注意：署名でファイル全体の SHA-256 は変わる（署名 blob の追加＋
        LC_CODE_SIGNATURE）。検証はファイル全体のハッシュ比較ではなく
        5 ワード／__TEXT の比較で行うこと。
   未署名の patched バイナリをデバイスに置いた場合の動作は未検証。
   （stock の署名は 5 ワードの変更で無効化されている。§3.5）。
```
