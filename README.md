# iPadOS 18.7.12 / iOS 18 port for iPod touch 7 (N112AP, A10)

このプロジェクトは、iPod touch 7（第7世代）に iPadOS 18 を載せるためのものです。ドナーとなる iPad 7 の iPadOS 18.7.12 を使い、iPhone 7 への iOS 18 移植と同じ方法で移植します。最終的には iPadOS としてではなく、iOS として動作させることを目指します。

現在は作業中で、まだ起動には至っていません。これまでの作業はすべて Linux の仮想マシン内での調査とビルドだけで、実機への書き込みや復元、初期化は行っていません。

## 概要

- 対象は iPod touch 7（iPod9,1、ボード名 N112AP、A10 Fusion、RAM 2GB）です。Apple の公式対応は iOS 15.8.8 までです。
- ドナーは iPad 7（J171AP、同じ A10）です。iPad 7 は A10 搭載機の中で唯一、公式に iPadOS 18 に対応しています。
- 起動方法は checkm8 と palera1n の fakefs を使います。iPad 6 への iPadOS 18 移植や、iPhone 7 への iOS 18 移植と同じ方法です。
- 目標は二段階です。まずブートの実証（SpringBoard かアクティベーション画面まで起動し、SSH で接続できること）を目指し、その後、実用化を目指します。実用化は Activation Lock の問題があるため、別の段階として扱います。
- ファームウェアはこのリポジトリには含まれていません。Apple から自分で取得する必要があります。

## 進捗（2026-12-20 時点）

仮想マシン内での調査とビルドの段階で、DeviceTree のドラフト v2 まで完了しました。まだ起動には至っていません。詳しい進捗は [docs/PROGRESS.md](docs/PROGRESS.md) を見てください。

## AI の利用について

このリポジトリの解析やドキュメントの多くは、AI（Muse、Antigravity）の支援を受けて作られています。内容は実際のコードや実測値と照合して確認していますが、AI の誤りが混ざっている可能性もあります。見つかった誤りは、訂正履歴としてドキュメントに記録しています。

## Todo（優先順）

1. iPad 7 の iPadOS 18.7.12 の kernelcache を展開し、表示ドライバが 4 つ揃っているか確認する
2. kc_tool、またはそれに代わる構築方法を見つける（iPhone 7 のリポジトリにはビルド済みのものしかない）
3. sep_racer v1.0.4 を入手する（sep.lol には仮想マシンから接続できないため、PC 経由で入手する必要がある）
4. 実機に触る前の準備をする。バックアップ（G-4）、デバイス上の blob の取得（G-5）、20GB 以上の空き容量の確保（G-6）
5. N112 用の iOS 15.8.8 IPSW を取得する（カメラ、音声、Wi-Fi などのデバイス固有ファイルのため）
6. dt_add17 と dt_add18 を N112 向けに移植し、方式を統一する
7. Activation Lock への対応（第2段階）。Setup Assistant のバイパス方法を調べる

## 注意

- まだ実験段階で、何も起動していません。
- 起動はテザード方式で、毎回 PC と pwned DFU が必要です。
- Activation Lock はこのプロジェクトでは解除できません。ロックされた実機では、ブートの実証までが限界です。
- ワイプ、復元、初期化は行いません。iOS 15 はロールバック用に残します。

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

## ライセンス

このリポジトリは MIT License です。詳細は [LICENSE](LICENSE) を見てください。
