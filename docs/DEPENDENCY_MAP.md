# DEPENDENCY_MAP — 依存関係と実行順序

対象: asdfugil/ipad6-ipados18 の工程を、依存 (どの部品が何を消費し何を生むか) として整理したもの。
N112 版への読み替えは `N112_COMPATIBILITY.md` を参照。凡例は SOURCE_AUDIT.md と同じ。

## 1. 依存グラフ (テキスト図)

```
[前提] 対象機に 17.7.x がインストール済み・通常起動できること
│
├─(A) SSHRD 系: gaster → iBSS/iBEC (17.7) → SSH Ramdisk 起動
│ └─ 実機作業: onboard blob dump → IM4M
│ 新 APFS ボリューム作成 (Xystem, disk1s8/9)
│
├─(B) ホスト側ビルド系:
│ iPad6 LLB (17.7 IPSW) ─Firmware Key→ 復号 → iBoot64Patcher (sigcheck)
│ → iBootPatch2 (LOCAL_BOOT + kernelcachd/devicetred/EVA 改名) → IM4M で再署名 = LLB.img4
│ iPad7 DT ではなく自機 DT (17.7) → devicetree-parse → dt diff 適用 → repack → IM4M = devicetred.img4
│ iPad7 kernelcache.release.ipad7c → IM4M で包むだけ = kernelcachd
│ iPad7 AVE ファーム → IM4M = EVA.img4
│ iPad7 SEP ファーム (j171/j172) → そのまま sep-firmware.im4p
│ PongoOS (Turdus 版) ビルド → Pongo.bin
│ PongoOS (palera1n iOS15 ブランチ) ビルド → checkra1n-kpf-pongo (KPF)
│ jbinit ビルド → ramdisk.dmg / binpack.dmg
│ turdus 1.0.4 配布物 → sep_racer (モジュール単体)
│ openra1n (ipad6 ブランチ) ビルド
│
├─(C) rootfs 系:
│ iPad7 18 IPSW の rootfs.dmg.aea ─aeota get_key.py (Apple サーバから鍵) → aea 復号→ root.dmg
│ iPad7 18 IPSW の cryptex.dmg.aea ─同上→ os.dmg / app.dmg は平文 dmg を IPSW から直接
│ root.dmg → (実機上で) apfs_invert → 新ボリューム
│ 17 rootfs から: 自機名義ファイル群コピー / Wallpaper・Audio Plug-Ins・BlueTool 差し戻し
│ 18 rootfs 内 dyld: 文字列 cryptex1/current→currend 書換 + ldid 再署名
│ Preboot: cryptex1/currend を作り 17 の apticket/root_hash/trustcache を複製 + os.dmg/app.dmg 配置
│ boot-manifest-hash フォルダへ kernelcachd / devicetred.img4 / EVA.img4 配置
│
└─(D) palera1n rootless で 17 を起動し /var 調整:
nvram p1-fakefs-rootdev=disk1s8、snaputil -c orig-fs、17 の kernelcache を.bak に改名
│
▼
(E) 起動シーケンス (毎回・テザード) — §2
```

## 2. 起動シーケンスの実行順序

| # | 操作 | 担い手 | 入力 → 出力 |
|---|---|---|---|
| 1 | `palera1n -D` | palera1n CLI | DFU 入りのガイドのみ。本体は boot しない |
| 2 | `openra1n <Turdus Pongo.bin>` | openra1n (gaster 系) | DFU 端末 → checkm8 (sigcheck パッチ入り stage2) → PongoOS 起動 |
| 3 | `irecovery -f LLB.img4` | libirecovery | パッチ済み LLB を端末へ送信 (保持させる) |
| 4 | `palera1n -fp -k <Turdus Pongo.bin>` | palera1n CLI | rootful フラグ準備 + Turdus Pongo をシェルで停止状態に |
| 5 | `fuse lock` / `/send sep_racer` / `modload` | PongoOS | sep_racer モジュールをロード (sep payload / sep_flag コマンドが出現) |
| 6 | `/send sep-firmware.im4p` → `sep payload` | sep_racer | ドナー SEP ファームを取り込み |
| 7 | `sep sep_flag 0x12` | sep_racer | 戦略フラグ設定 (意味未確認) |
| 8 | `sep pwn` | PongoOS sep ドライバ + sep_racer.S | SEPROM を TOCTOU レースで制圧し、目標 SEPOS を SEP メモリへ配置 |
| 9 | `/send checkra1n-kpf-pongo` / `modload` | PongoOS | KPF をロード (ipad6_ipados18 分岐: graft 検証無効化 + boot_args 18 形式化) |
| 10 | `palera1n_flags 0x1` | KPF | rootful ビットのみ (ssv なし → 封印スナップショット参照を殺す経路) |
| 11 | `/send ramdisk.dmg` → `ramdisk` | KPF/jbinit | ploosh 起動環境を md0 に配置 |
| 12 | `/send binpack.dmg` → `overlay` | KPF | binpack を /cores/binpack 用に登録 |
| 13 | `xargs serial=3` → `bootx` | PongoOS | LLB.img4 経由で kernelcachd + devicetred を読み、18 を起動 |

手順 3 で送った LLB.img4 が手順 4 の Pongo 再ロードを跨いでどう保持・使用されるか (ステージングの正確な受け渡し) は、openra1n/turdus 側の未読部分に残る。

## 3. 部品の出所一覧

| 部品 | 出所 repo / 配布元 | 版指定 |
|---|---|---|
| 手順・DT diff | asdfugil/ipad6-ipados18 | master (f1d3f08 時点) |
| sep_racer | sep.lol (turdus merula 配布物) | v1.0.4 固定 (URL に sha256) |
| PongoOS (Turdus 版) | turdus-m3rula/PongoOS | submodule |
| PongoOS (KPF) | palera1n/PongoOS | `iOS15` ブランチ (palera1n 公式も -K 差し替え時に同ブランチを指定) |
| KPF 本体 | 上記 checkra1n/kpf | DEV_BUILD=1 でビルド |
| jbinit | palera1n/jbinit | main |
| openra1n | asdfugil/openra1n | `ipad6` ブランチ |
| iBootPatch2 | asdfugil/ibootpatch2 | `ipad6` ブランチ |
| iBoot64Patcher | Cryptiiiic/iBoot64Patcher (SSHRD 同梱版もあり) | — |
| devicetree-parse | khanhduytran0/devicetree-parse | master |
| img4 | xerub/img4lib | — |
| aeota | dhinakg/aeota | main |
| SSHRD | verygenericname/sshrd_script | main |
| palera1n CLI | palera1n/palera1n | リリース版 |
| pongoterm | palera1n/PongoOS `iOS15` の scripts/pongoterm.c | libusb 版が Linux 可 |
