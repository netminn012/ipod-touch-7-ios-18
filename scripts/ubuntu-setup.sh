#!/bin/bash
# Ubuntu setup for the iPod touch 7 iOS 17 port, device phase.
# Run on the Ubuntu machine (SD card install) after first boot.
# What it does, in order:
#   1. installs the packages palera1n and the project scripts need
#   2. installs capstone (used by the dext / thermalmonitord analysis scripts)
#   3. clones this repo (needs the 28 unpushed commits pushed to GitHub first)
#   4. builds ldid from source (the same method that works in the VM)
#   5. installs palera1n from the official palera.in installer
#   6. prints the usbmuxd commands to run before connecting the device
# It does NOT touch the iPod, and it does NOT wipe or restore anything.
set -e
cd "$HOME"

echo "== 1. packages =="
sudo apt update
sudo apt install -y git curl python3 python3-pip build-essential cmake \
    pkg-config libplist-dev libssl-dev \
    libimobiledevice-utils usbmuxd libusb-1.0-0 libusbmuxd-dev

echo "== 2. capstone (Python) =="
pip install --break-system-packages capstone

echo "== 3. clone the project repo =="
if [ ! -d ipod-touch-7-ios-18 ]; then
    git clone https://github.com/netminn012/ipod-touch-7-ios-18.git
fi
cd ipod-touch-7-ios-18
echo "repo HEAD: $(git log -1 --oneline)"
echo "(expect a439b2a or newer; if it shows an older commit, the push has not happened yet)"

echo "== 4. build ldid from source =="
if [ ! -x build/scratch/ldid-src/ldid ]; then
    mkdir -p build/scratch
    git clone --depth 1 https://github.com/ProcursusTeam/ldid.git build/scratch/ldid-src
    make -C build/scratch/ldid-src -j"$(nproc)"
fi
./build/scratch/ldid-src/ldid --help | head -2

echo "== 5. install palera1n (official installer) =="
if ! command -v palera1n >/dev/null 2>&1; then
    sudo /bin/sh -c "$(curl -fsSL https://static.palera.in/scripts/install.sh)"
fi
command -v palera1n

echo "== done =="
echo "Before connecting the iPod, run in a separate terminal:"
echo "  sudo systemctl stop usbmuxd"
echo "  sudo usbmuxd -f -p"
echo "Then, in another terminal, re-jailbreak with: sudo palera1n -l"
echo "Device-phase order after that: G-2 signing recheck, G-4 backup,"
echo "G-5 onboard blob dump, G-6 free space, sep_racer, RD17 split."
echo "Details: docs/xystem-build-runbook.md"
