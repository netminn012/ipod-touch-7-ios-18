# 分野6 追加調査レポート: SEP・CPU・電源管理

- 調査日: 2026-11-30
- 方法: Web 公開情報の読み取りのみ (GitHub リポジトリのページ/raw 閲覧、Web 検索)。コード実行・clone・ビルドは一切行っていない。実機にも触れていない。
- 凡例: **事実** = 公開ソースで確認できたこと / **推測** = 根拠のある推理だが未検証 / **未確認** = 公開情報では決着しなかったこと
- 先行資料: `docs/SOURCE_AUDIT.md` §2.1 (turdus/PongoOS の SEP 監査)、`docs/BLOCKERS.md` §2 (SEP) / §5 (CPU・電源)

---

## 1. `sep_flag 0x12` の追跡

### 事実

- **turdus-m3rula/PongoOS の `dev/sephaxx` ブランチでは、Pongo 本体イメージから SEP 処理が消えている。** `src/drivers/` 配下に sep ディレクトリは存在せず (aes/dt/framebuffer/fuse/gpio/hal/mipi/plat/recfg/timer/tz/uart/usb/xnu のみ)、同ブランチ README は checkra1n KPF (`checkra1n/kpf`) が "currently includes the SEP exploit" と述べるに留まる。実際の turdus 復元フローでは SEP は KPF ではなく、別途 modload される **sep_racer モジュール**が担当する。
- **sep_racer のソースは公開されていない。** turdus-m3rula 組織の公開リポジトリは 7 件のみ (idevicerestore_fork、bugTracker、libirecovery、libdmg-hfsplus、PongoOS、libfragmentzip、turdusra1n_lib) で、sep_racer のソースリポジトリは無い。配布形態はコンパイル済みバイナリのみ:
  - idevicerestore_fork の `src/stuff/sep_racer_bin.h` に埋め込みヘッダとして同梱 (Pongo_bin.h、kpf_bin.h 等と並ぶ)
  - sep.lol のリリース経由 (turdus 1.0.x のログでモジュール 758,208 bytes、v1.2 のログで 1,211,608 bytes)
- **`sep_flag` の意味は、turdus 自身のホストコードから部分的に解読できた。** idevicerestore_fork (デフォルトブランチ `sephaxx`) の `src/pongo.c` (1,343 行) の状態機械は、sep_racer を modload した後にのみ、以下の順でコマンドを送る:
  1. ApImg4Ticket → `sep manifest`
  2. ハッシュ → `sep hash`
  3. RestoreSEP → `sep sepfw`
  4. SEP ペイロード → `sep payload`
  5. CPID 0x8000/0x8001/0x8003 の場合のみ: シェルコード → `sep shcload`
  6. SET_SEP_FLAG 状態 (pongo.c L1047–1065) → **`sep sep_flag 7`** (通常時) または **`sep sep_flag e`** (`get_pte_block` が立っている場合)
  7. `sep pwn`
  
  同ファイルから確認できた他のモジュールコマンド: `sep shc_get`、`sep pte_get`、`sep pte`、`sep pwn_pte`、`sep xargsadd serial=3`。つまり `sep …` 系コマンドは全て sep_racer モジュール自身が登録するもので、PongoOS 本体の sep.c には存在しない (先行監査の結論と一致)。
- **turdus の通常フローが使うフラグ値は 0x7 / 0xe であり、asdfugil の ipad6 手順が使う 0x12 とは異なる。** さらに ipad6 手順は manifest/hash/RestoreSEP/shcload の送信を丸ごと省略し、payload のみを送って `sep_flag 0x12` → `sep pwn` とする。
- turdus-m3rula/bugTracker の issue ログ (#5、#7、#8、#29、#53) は A9/A9X/A10 機で送信シーケンス (sep_racer → modload → ApImg4Ticket → RestoreSEP → SEP → シェルコード 128 bytes → sep_flag → pwn → bootux) が共通であることを裏付ける。ただしホストログは "sent sep_flag msg" としか記録せず、値はログに出ない。shc/pte ブロックはバージョン依存のキャプチャ (SEP シェルコード暗号文 128 bytes、ある v1.2 ログでは restore-shcblock2 が 288 bytes)。

### 推測

- `sep_flag` は「事前にモジュールへ渡したアイテムの組と、適用する戦略バリアント」をモジュールへ伝えるビットマスクである可能性が高い。turdus フロー (全部入り) が 0x7、pte 取得時が 0xe、ipad6 の payload-only フローが 0x12、という分布はこの解釈と整合するが、ビット定義そのものはモジュールがクローズドソースのため検証できない。

### 未確認

- `sep_flag` の各ビットの正式な定義。GitHub コード検索はログイン必須で使えず、フォーラム/ガイド/issue のいずれにも値の定義は見つからなかった。
- 0x12 が ipad6 手順固有の値なのか、turdus の別バージョン/別系統の値なのか。

### 実機なしで確認できた範囲

- SEP 処理の所在 (Pongo 本体 → sep_racer モジュールへ分離)、sep_racer がバイナリ配布のみでソース非公開であること、ホスト側の送信シーケンスと turdus 標準のフラグ値 (0x7/0xe) まで。

### 実機でしか分からないこと

- `sep_flag 0x12` を N112AP に送ったときモジュールが受理するか、受理した場合にどの経路で SEP が起動するか。モジュール内部の分岐は静的公開情報では追えない。

---

## 2. SEP 永続データの世代引き継ぎ

### 事実

- **turdus merula の設計自体が「古い OS + 最新署名 SEP」の組み合わせを前提にしている。** 復元ログでは iOS 9.3.1 / 10.3.3 / 11.4 への復元に対して、署名中の 15.8.3 や 16.7.x を Baseband/SEP/RestoreSEP の供給元として選択する例が確認できる。世代差は最大で約 6 メジャー世代。ios.cfw.guide の turdusmerula 解説も「最新の署名 SEP ファームウェアと互換でないバージョンへの復元」を用途として明記している。
  - https://ios.cfw.guide/turdusmerula/
  - https://ios.cfw.guide/turdusmerula-tethered-macos/ (iOS 10 復元時のアクティベーション問題の警告あり: 一部 A10(X) 機では最新ベースバンドとの非互換でアクティベーションできない場合がある。ただしこれはベースバンド側の問題で SEP ではない)
- **blackbird 系の実働報告:** feiyehua/atera1n の README には、iPad mini 4 (A8) を iOS 15.8.8 から 11.4 へ復元し「パスワード、Touch ID、スリープを含む全てが正常動作」との作者報告がある (約 4 世代の OS ギャップ)。ただし同手法がどの世代の SEP ファームウェアと組になっていたかの詳細は README からは特定できない。
  - https://github.com/feiyehua/atera1n
- **blackbird の初公開デモ (2023 年 7 月、@exploit3dguy、iPhone 6s → iOS 10.0.1) は「パスコードが機能し続けた」ことが特筆点だった** (iDownloadBlog 報道の下記まとめによる)。裏を返せば、SEP を新しい/非互換のままにしたダウングレードではパスコード処理・暗号データアクセス・Touch ID・Apple Pay が壊れるのが従来の常態だった、ということでもある。
  - https://blog.rottenwifi.com/blackbird-sep-exploit-enabled-the-first-public-iphone-firmware-downgrade-with-working-passcode-support/
- **futurerestore 世代で蓄積された SEP 非互換の症状カタログ** (LukeZGD のダウングレード状況 gist):
  - iOS 16 SEP は iOS 14.2 以下と完全非互換、14.3–15.x とも部分非互換で、復元後に SMS/iMessage、VPN、Face ID、Touch ID リセット、サイドローディング等の不具合が報告されている
  - 歴史的には iOS 10.2 の SEP + 10.1.1 で Touch ID が使えなくなる等の事例がある (Prometheus 世代の報告)
  - 互換性は AP↔SEP プロトコルの世代一致の問題であり、症状は「生体認証など一部機能の喪失」から「起動/アクティベーション不能」まで幅がある
  - https://gist.github.com/LukeZGD/9d781f1b03a69fa46869384a9407a41a

### 推測

- 本プロジェクトの方向は上記の実績とは**逆向き**である点に注意: 公開実績はほぼ全て「新しい sepOS + 古い OS (AP 側)」の組み合わせであり、N112 のケースは「古い (iOS 15 世代の) SEP 永続データを、新しい (iPadOS 18 世代の) sepOS が読み継ぐ」方向になる。これは通常の OTA アップデートと同じ方向 (旧データ → 新 sepOS の移行は Apple が毎世代検証している経路) なので、原理的にはダウングレード方向より条件は良いはず、というのが現時点の作業仮説。ただし下記の通り直接の先例は見つかっていない。

### 未確認

- turdus 利用者の報告の中で、パスコード/鍵階層/アクティベーションへの影響を SEP 世代差だけに切り分けて記録したものは見つからなかった (報告の多くは「起動した/しない」「Touch ID の可否」レベル)。
- SEP 永続データの前方移行 (旧世代データ → 新世代 sepOS) について、公式・コミュニティ双方で明示的に論じた公開資料は見つからなかった。
- 本プロジェクト固有の事情として、対象 iPod touch 7 は Activation Lock 中のジャンク個体であり、アクティベーション可否はこのプロジェクトの成否基準には含めない (バイパス用途ではない)。

### 実機なしで確認できた範囲

- 「新 sepOS + 旧 OS」方向では最大約 6 世代差の復元実績と、その際の既知の症状範囲 (生体認証喪失〜起動不能)。blackbird 系ではパスコード維持のままのダウングレード実績があること。

### 実機でしか分からないこと

- iOS 15.8.8 世代の SEP 永続データ (キーバッグ、パスコード試行カウンタ等) を iPadOS 18 世代の sepOS がそのまま解釈できるか。データ形式の移行可否は sepOS がクローズドである以上、静的には判断できない。

---

## 3. Touch ID の無い機種に Touch ID 搭載機の sepOS を載せる

### 事実

- iPod touch 7 (A10 / T8010) は Secure Enclave を搭載するが、生体認証ハードウェアは一切無い (Touch ID センサ無し、NFC/Apple Pay も無し)。純正 sepOS はパスコードと鍵管理のみを担う構成で出荷されている。
- 先行事例の ipad6-ipados18 は iPad 7 の j171 SEP ファームウェアを iPad 6 実機で起動させた**クロスデバイス SEP ロードの実績**だが、iPad 6 / iPad 7 はどちらも Touch ID 搭載機であり、「センサ不在」のケースの先例にはならない。
- 本プロジェクトの DT 実測 (先行解析) では、N112 の DeviceTree には mesa (Touch ID) ノード自体が存在しない。

### 推測

- SEP のメールボックスエンドポイントは AP 側ドライバが要求を発行して初めて使われるもので、DT に mesa ノードが無く対応ドライバがロードされなければ、生体認証系エンドポイントは単に一度も叩かれない、という見方が構造的には自然。ただしこれは sepOS 内部実装が公開されていない以上、あくまで推測の域を出ない。
- sepOS イメージがボードごとにペイロード自体異なるのか、IM4P パーソナライズ/マニフェストのみが異なるのかは、同一バージョン・同一 SoC の複数ボード IPSW から SEP ペイロードのハッシュを比較すれば**実機なしで決着可能** (本プロジェクトの IPSW 部分取得ツールで実施可能)。今回の Web 調査範囲では公開済みの比較データは見つからなかった。

### 未確認

- j171 用 sepOS にボード固有の起動時チェック (接続センサの有無確認等) が含まれるかどうか。
- Touch ID 搭載機向け sepOS が、センサ不在環境で「機能縮退して正常起動」するのか「初期化失敗で停止」するのかの公開報告は存在しない。

### 実機なしで確認できた範囲

- ハードウェア事実 (iPod touch 7 に生体認証系ハードウェアが無いこと)、クロスデバイス SEP ロード自体の先例の存在、その先例が生体認証の有無の差を含まないこと、DT 上の mesa ノード不在。

### 実機でしか分からないこと

- j171 sepOS が N112 ハードウェア上で初期化を完走するか (上記のハッシュ比較で「ペイロード同一性」は先に潰せるが、起動可否そのものは実機でしか分からない)。

---

## 4. CPU/電源: CLPC/PMGR ドライバと 15 世代 DT テーブルの互換性

### 事実

- 本プロジェクトの DT 実測 (先行解析、`scripts/dt_parse.py`) で、N112 (iOS 15.8.8) と J171 (iPadOS 18.7.12) の pmgr ノードはほぼ同一だった: voltage-states0、perf-regs、lost-perf-thresholds、clocks は同一形式・同一値系統で、差分は `mcx-fast-cpu-frequency` (N112: 1644 / J171: 1944、クロック上限値の違い) 程度。clpc 側の差分も `function-amcperfcounters` の 1 値のみだった。つまり **Apple 自身が iPadOS 18 世代のドライバと組になる DT においても、iOS 15 世代と同一のテーブル形式を使い続けている**ことが、同 SoC (T8010) の実物 DT 同士の比較で確認できている。
- PMGR のレジスタレイアウトが SoC 世代を跨いで後方互換であることは、Linux 側の Apple PMGR ドライバ導入時の議論でも前提とされている ("Future SoCs are expected to use backwards compatible registers" — dt-bindings レビュー)。ただしこれは M1 世代以降の ADT 形式についての議論であり、T8010 の iOS DT 形式そのものへの言及ではない。
  - https://lwn.net/ml/linux-kernel/b5b3fcb4-077b-d33d-03cc-ac0611cb56a1@canonical.com/
- ipad6-ipados18 の実績は、iPadOS 17 世代 DT (の pmgr/clpc 部分) を iPadOS 18 カーネルが受理して起動したという **1 世代差の存在証明**になっている。

### 推測

- CLPC/PMGR ドライバは DT テーブルをデータ駆動で解釈する設計 (テーブル形式自体がドライバのバージョンに強く結びついていない) と考えられ、15 世代テーブルが 18 世代ドライバに受理される可能性は高い。形式面の障壁よりも、値の妥当性 (N112 の低クロック上限 1644MHz のまま動くか、電圧テーブルと実シリコンの整合) の方が実務上の論点になるはず。

### 未確認

- XNU オープンソース公開分には AppleCLPC / ApplePMGR の実装本体は含まれておらず (クローズドな kext)、ドライバ側が期待するプロパティ形式をソースから直接裏付けることはできなかった。
- 15→18 の 3 世代差での直接の起動実績は公開情報に無い (ipad6 例は 17→18 の 1 世代差)。

### 実機なしで確認できた範囲

- 同 SoC の 15 世代 DT と 18 世代 DT で pmgr/clpc テーブル形式が同一であること (実物同士の比較による)。レジスタレイアウトの世代間後方互換という設計方針が公開資料でも語られていること。

### 実機でしか分からないこと

- 18 世代ドライバが N112 のテーブル値で実際に DVFS を回せるか、熱・電力制御が暴走しないか。特に `mcx-fast-cpu-frequency` の差 (1644 vs 1944) を N112 側の値のままにする判断が正しいかは、起動後の負荷試験でしか検証できない。

---

## まとめ: 主要発見と未解決

### 主要発見

1. `sep_flag` は sep_racer モジュール (クローズドソース、バイナリ配布のみ) のコマンドであり、turdus 標準フローでは **0x7 / 0xe** が使われる。ipad6 手順の **0x12** は payload-only フローの値とみられ、ビット定義は非公開。
2. SEP 処理は PongoOS の `dev/sephaxx` ブランチ本体から分離され、モジュール側へ移っている。
3. SEP 世代差の公開実績は「新 sepOS + 旧 OS」方向に集中し、最大約 6 世代差の動作例と症状カタログがある。本プロジェクトの「旧データ → 新 sepOS」方向は OTA と同方向で条件は良いはずだが、直接の先例は無い。
4. PMGR/CLPC テーブル形式は T8010 の 15 世代 DT と 18 世代 DT で同一であることが実物比較で確認済み。形式面の互換性は強く示唆される。

### 未解決 (次アクション候補)

1. **SEP ペイロード同一性のハッシュ比較** (実機不要・VM 内で実施可能): 同一バージョン/同一 SoC の複数ボード IPSW から SEP ペイロードを取り出し、ボード間でペイロードが同一かを確定させる。項目 3 の不確実性を大きく減らせる。
2. `sep_flag` のビット定義: sep_racer が非公開である以上、公開情報からはこれ以上追えない。必要ならバイナリの静的解析 (本調査の範囲外) が唯一の経路。
3. SEP 永続データの前方移行可否と、18 世代ドライバでの実 DVFS 動作は、構造上いずれも実機検証でしか決着しない。
