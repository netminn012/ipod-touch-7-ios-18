# GRUB 復旧スクリプト（Ubuntu SD インストール用）

2026-12-31 のインストールは `grub-install` で失敗した。原因は、
SD カードに残っていた Ventoy 時代の 32MB ESP（`VTOYEFI`）が
フォーマットされずに使われ、容量不足（`mmx64.efi` のコピーで ENOSPC）に
なったこと。Ubuntu 本体は正常にインストール済みで、ブートローダーだけ
欠けている状態。このスクリプトは Ventoy の EFI ファイルを消し、
chroot 内で GRUB を入れ直す。

ライブ USB のセッションで実行する。`/dev/sda2` のラベルが `VTOYEFI`
でなければ中断する安全装置つき。

```bash
#!/bin/bash
# GRUB recovery for the Ubuntu SD install (2026-12-31).
set -e

# --- safety check: /dev/sda must be the SD card ---
LABEL=$(lsblk -no LABEL /dev/sda2 2>/dev/null || true)
if [ "$LABEL" != "VTOYEFI" ]; then
  echo "ABORT: /dev/sda2 is not VTOYEFI (got: '$LABEL'). Check lsblk first."
  exit 1
fi
echo "OK: /dev/sda is the SD card (sda2 = VTOYEFI). Continuing."

sudo mount /dev/sda1 /mnt
sudo mount /dev/sda2 /mnt/boot/efi
echo "--- ESP contents before cleanup ---"
ls /mnt/boot/efi/EFI
df -h /mnt/boot/efi
sudo rm -rf /mnt/boot/efi/EFI
sudo mount --bind /dev /mnt/dev
sudo mount --bind /proc /mnt/proc
sudo mount --bind /sys /mnt/sys
sudo mount --bind /run /mnt/run
sudo mount --bind /sys/firmware/efi/efivars /mnt/sys/firmware/efi/efivars
sudo chroot /mnt /bin/bash <<'EOF'
set -e
grub-install --target=x86_64-efi --efi-directory=/boot/efi --bootloader-id=ubuntu
update-grub
EOF
sudo umount -R /mnt
echo "Done. Reboot and select Ubuntu from the boot menu."
```

## 使い方

```sh
curl -sSL https://muse.ai/files/1422043894324282/1184445067785354/ps0afqc4dgj2l83w5vcic0hz/grub-fix.md -o /tmp/grub-fix.md
```

中身を確認して、コードブロック内のコマンドを実行する。
