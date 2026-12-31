# Ubuntu 導入メモ（SD カード、デバイスフェーズ用）

## 目的

iPod touch 7 のデバイスフェーズ（再脱獄、G-4 バックアップ、G-5 blob ダンプ、
sep_racer、RD17 分割）を、ユーザーの Windows PC 上のデスクトップ Linux で行う。
palen1x だけでは作業しにくいため。

## 決定事項（2026-12-31）

- 媒体は SD カード（64GB、Generic SD/MMC/MS PRO）。128GB SSD はあるが
  裏蓋を開けるのが面倒なため使わない。SD スロットからブートできない場合は
  USB カードリーダー経由が代替案
- パーティション: `/` Ext4 約 62GB、`/boot/efi` 512MB、ブートローダーも SD カード
- swap パーティションなし（カード寿命のため）。インストール後の swapfile も
  無効化すること
- Ubuntu 26.04 "resolute"（インストーラーのログより）

## セットアップ

インストール後、リポジトリを clone してセットアップスクリプトを実行する。

```sh
git clone https://github.com/netminn012/ipod-touch-7-ios-18.git
cd ipod-touch-7-ios-18
./scripts/ubuntu-setup.sh
```

スクリプトの中身: パッケージ類、capstone、ldid のソースビルド、
palera1n 公式インストーラ、usbmuxd 起動コマンドの表示。
リポジトリは 2026-12-31 16:38 JST に GitHub へ push 済み（commit 6aae903）。

## インストール失敗（2026-12-31 17:43 JST）

### 症状

インストールの最終段階で GRUB インストールが失敗し、インストーラーが停止した。
Ubuntu 本体（カーネル、パッケージ、fstab 等）はすべて正常にインストール済み。
Windows（NVMe）は無傷。失敗したのはブートローダーだけ。

```
grub-install: error: cannot copy `/usr/lib/shim/mmx64.efi' to
`/boot/efi/EFI/ubuntu/mmx64.efi': No space left on device.
```

### 原因（ログから確認済み）

- 使われた ESP は、作り直した 512MB のものではなかった。SD カードに残っていた
  Ventoy 時代の 32MiB パーティション（ラベル `VTOYEFI`、`/dev/sda2`、
  33,554,432 バイト、partition_type 0xef）がそのまま使われた
- しかもフォーマットされず `preserve: True` で使われたため、Ventoy の
  EFI ファイルが残っており、空きが足りず `mmx64.efi` のコピーで ENOSPC になった
- ログ全体で `mkfs` が実行されたのは `/dev/sda1`（Ext4、ルート）のみ。
  ESP に対する mkfs は一度もない
- ブート先の選択自体は正しい。インストーラーは SD カードを対象にしていた
  （インストール時の SD カードは `/dev/sda`。画面上の `sdc` との違いは
  デバイス名の enumeration の揺れで、選択ミスではない）

## 復旧手順（再インストール不要）

ライブ USB のままターミナルを開き（Ctrl+Alt+T）、実行する。
デバイス名は起動のたびに変わるため、まず `lsblk` で 62.53GB の
Generic SD/MMC/MS PRO の文字を確認し、`sdX` を置き換えること。
手打ちが面倒な場合は、復旧スクリプト `scripts/grub-fix.md` を使う。
`/dev/sda2` のラベルが `VTOYEFI` でなければ中断する安全装置つき。

```sh
curl -sSL https://muse.ai/files/1422043894324282/1184445067785354/ps0afqc4dgj2l83w5vcic0hz/grub-fix.md -o /tmp/grub-fix.md
```

ダウンロードしたら開いて、コードブロック内のコマンドを実行する。
（.md はそのままでは実行できないため、ダウンロードして読む形になる）

```sh
lsblk -o NAME,SIZE,MODEL,LABEL
sudo mount /dev/sdX1 /mnt
sudo mount /dev/sdX2 /mnt/boot/efi
sudo rm -rf /mnt/boot/efi/EFI
sudo mount --bind /dev /mnt/dev
sudo mount --bind /proc /mnt/proc
sudo mount --bind /sys /mnt/sys
sudo mount --bind /run /mnt/run
sudo mount --bind /sys/firmware/efi/efivars /mnt/sys/firmware/efi/efivars
sudo chroot /mnt
grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=ubuntu
update-grub
exit
sudo umount -R /mnt
sudo reboot
```

`rm -rf /mnt/boot/efi/EFI` で消すのは Ventoy のブートファイルのみ。
このカードは Ubuntu 用にするため問題ない。再起動後、Ubuntu が
ブートメニューに出るはず。

## 代替案

復旧がうまくいかない場合は再インストール。そのときは ESP を 512MB にし、
ESP のフォーマットにもチェックを入れること。

## 状態

- 2026-12-31 17:50 JST 時点: 復旧手順は提示済み、実行結果は未確認
- ログ原本: ユーザー提供の subiquity ログ
  （`Dec_31_17_20_41_ubuntu_2_g1f7.txt`、6015 行）
