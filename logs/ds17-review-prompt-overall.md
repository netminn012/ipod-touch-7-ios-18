# レビュー依頼（iPod touch 7 iOS 17 ポート、全体評価）

あなたは技術レビュアーである。対象は iPod touch 7（N112AP、A10、2GB RAM、iOS 15.8.8）へ iPad 7（J171AP、A10、3GB RAM）の iPadOS 17.7 を移植するプロジェクト全体である。手法は公開プロジェクト amy-and-nicole/iphone-7-7p-ios-18、amy-and-nicole/iphone-7-7p-ios-16、asdfugil/ipad6-ipados18 を ground truth とする。Web 検索を含むフルアクセスで、主張をこれらのリポジトリ・Apple 公開ドキュメント・ipsw.me と照合してよい。

## 読むもの（作業ディレクトリは ~/workspace/ipod-touch7-ios18-port。パスはそこからの相対パス）

- docs/17-port-prep.md、docs/PROGRESS.md、docs/NEXT_STEPS.md、docs/BLOCKERS.md
- docs/15-files-report.md、docs/dt-add-port.md、docs/prebuilt-kernelcache-evaluation.md、docs/xystem-build-runbook.md、docs/se2-overlay-list-17.md
- 今回の Codex レビュー 13 単位の結果（~/workspace/ipod18-review-codex-17-*.md：17prep-b1、se2-a1、se2-a2、se2-b1、se2-b2、stage17-script-a、stage17-script-b、stage17-rb、stage18-script-a、stage18-script-b、stage18-rb、15files-d1、15files-d2）
- DeepSeek の 17 トラックレビュー 2 件（~/workspace/ipod18-review-deepseek-17-17prep-a.md、~/workspace/ipod18-review-deepseek-17-17prep-b2.md）

レビュー結果ファイルは他のレビュアーの指摘の要約であり、検証済みの事実ではない。各指摘の真偽は上記の原典ドキュメントおよび実ファイルと突き合わせて自分で判断すること。レビュー結果を鵜呑みにして引用してはならない。

## 判定してほしいこと

1. 17-first の判断は正しかったか（18 直行と比べた根拠付きで）。
2. 現状の準備は stage-1 SSH ブートに向けて十分か、何が足りないか。
3. 最も弱いリンクはどこか。
4. このまま実機フェーズに進むべきか。

## 出力形式（厳守・簡潔に）

- 最初の行に結論：`結論: GO` または `結論: NEEDS FIXES` または `結論: NO-GO`。いずれか一つをはっきり付けること。
- 次に上記 4 問への回答を各 2〜4 文で。
- 指摘は最大 5 件、重要な順。各指摘は：重要度（critical / major / minor）、何が誤りか（2〜3 文）、根拠・出典（ローカルファイルはパス＋行番号、Web は URL）、修正提案（1〜2 文）。
- 正しいと確認できた点は最大 5 件、各 1 行。
- 前置きなし。文書の全文を繰り返すな。
- パス・行番号・数値をでっち上げないこと。確認できなかったものは「未検証」と明記すること。
