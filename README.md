# iPod touch 7 への iPadOS 18 / iOS 18 移植 (N112AP, A10)

iPod touch 7（第7世代）に、iPad 7 の iPadOS 18.7.12 を載せるプロジェクト。
iPhone 7 の iOS 18 移植手法を応用して、iPadOS ではなく iOS として振る舞わせる。

**状態：作業中。まだ起動していない。** これまでの作業はすべて Linux VM 内での解析・ビルド・検証のみ。実機の書き込み・復元・ワイプはしていない。

## 概要

- 対象：iPod touch 7（iPod9,1、N112AP、A10 Fusion、2GB RAM）。公式は iOS 15.8.8 まで
- ドナー：iPad 7（J171AP、同じ A10）。A10 で公式に iPadOS 18 に対応した唯一の機種
- 手法：checkm8 + palera1n fakefs。iPad 6 の iPadOS 18 移植、iPhone 7 の iOS 18 移植と同じ型
- 目標は二段構え：(1) ブート実証（SpringBoard またはアクティベーション画面まで＋SSH）、(2) 実用化（Activation Lock の問題が残るため別段階）
- ファームウェア類はこのリポジトリに含まれない。Apple から各自で取得すること

## 進捗（2026-12-20 時点）

VM 内での解析・ビルド段階。DeviceTree ドラフト v2 まで完了。まだ起動していない。
具体的な進捗は [docs/PROGRESS.md](docs/PROGRESS.md)。

## Todo（優先順）

1. iPad 7 18.7.12 の kernelcache を展開し、表示ドライバ 4 件を確認する
2. kc_tool（または同等の構築法）を特定する。iPhone 7 のリポジトリには prebuilt しかない
3. sep_racer v1.0.4 を入手する（sep.lol は VM から到達不可、PC 経由が必要）
4. 実機前のゲート：バックアップ（G-4）、オンボード blob ダンプ（G-5）、20GB 以上の空き（G-6）
5. N112 の iOS 15.8.8 IPSW を取得する（カメラ・音声・Wi-Fi 等の自機ファイル用）
6. dt_add17/18 を N112 に移植し、方式を統一する
7. Activation Lock（第2段階）：Setup Assistant バイパスの調査

## 注意

- 実験段階。まだ何も起動していない
- テザード起動。毎回 PC + pwned DFU が必要
- Activation Lock はこのプロジェクトでは解除できない。ロックされた実機はブート実証までが限界
- ワイプ・復元・初期化は禁止。iOS 15 はロールバック用に残す

## クレジット

- asdfugil (Nick Chan) — iPad 6 iPadOS 18 移植、openra1n、iBootPatch2
- amy-and-nicole — iPhone 7 iOS 18 / iOS 16 移植
- pwnerblu — iPhone SE iOS 16 移植（手法ドナー）
- palera1n チーム、checkra1n チーム — palera1n、PongoOS、KPF
- turdus merula チーム (sep.lol) — sep_racer
- khanhduytran0 — devicetree-parse
- verygenericname — SSHRD_Script
- blacktop — ipsw (AEA 復号)
- LukeZGD — Legacy-iOS-Kit

## 参考文献

- iPad 6 iPadOS 18: https://github.com/asdfugil/ipad6-ipados18
- iPhone 7 iOS 18: https://github.com/amy-and-nicole/iphone-7-7p-ios-18
- iPhone SE iOS 16: https://github.com/pwnerblu/iphonese-ios16
- palera1n: https://palera.in
- ipsw.me（署名状態）: https://ipsw.me

## 詳細ドキュメント

- [docs/PROGRESS.md](docs/PROGRESS.md) — 具体的な進捗
- [docs/NEXT_STEPS.md](docs/NEXT_STEPS.md) — 段階とゲート、全体の進め方
- [docs/iphone7-ios18-adaptation.md](docs/iphone7-ios18-adaptation.md) — iPhone 7 手法の N112 適応計画
- [docs/fakefs-xystem-design.md](docs/fakefs-xystem-design.md) — fakefs / Xystem 設計
- [docs/display-investigation.md](docs/display-investigation.md) — 表示まわりの調査
