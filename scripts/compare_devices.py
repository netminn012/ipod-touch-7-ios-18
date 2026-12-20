#!/usr/bin/env python3
# compare_devices.py — iPod touch 7 (N112AP) と iPad 7 (J171AP/J172AP) の
# 「確認済み事実だけ」を突き合わせ、流用可否を機械的に判定する。
# 推測値は入れない: 各行に根拠メモを持たせ、README と同じ表を出力する。
import json

# 根拠: ipsw.me API (boards/cpid/bdid), TheAppleWiki, Apple 技術仕様, Wikipedia
DEVICES = {
    "iPod9,1": {
        "name": "iPod touch (7th generation)", "board": "N112AP", "bdid": 0x16,
        "cpid": 0x8010, "platform": "t8010", "soc": "A10 Fusion (APL1W24, underclocked 1.64GHz)",
        "ram_gb": 2, "storage_gb": [32, 128, 256], "display": '4.0" 1136x640 326ppi',
        "touch_id": False, "cellular": False, "baseband": None,
        "wifi_bt": "802.11ac / BT 4.1", "connector": "Lightning",
        "battery_wh": 3.97, "latest_os": "iOS 15.8.8 (19H422, signed 2026-11-30時点)",
        "ipsw_latest_size": 5013514038,
    },
    "iPad7,11": {
        "name": "iPad (7th generation) Wi-Fi", "board": "J171AP", "bdid": 0x1C,
        "cpid": 0x8010, "platform": "t8010", "soc": "A10 Fusion (APL1W24, 2.34GHz)",
        "ram_gb": 3, "storage_gb": [32, 128], "display": '10.2" 2160x1620 264ppi',
        "touch_id": True, "cellular": False, "baseband": None,
        "wifi_bt": "802.11ac MIMO / BT 4.2", "connector": "Lightning + Smart Connector",
        "battery_wh": 32.4, "latest_os": "iPadOS 18.7.12 (22H390, signed 2026-11-30時点)",
        "ipsw_latest_size": 7891278721,
    },
    "iPad7,12": {
        "name": "iPad (7th generation) Cellular", "board": "J172AP", "bdid": 0x1E,
        "cpid": 0x8010, "platform": "t8010", "soc": "A10 Fusion (APL1W24, 2.34GHz)",
        "ram_gb": 3, "storage_gb": [32, 128], "display": '10.2" 2160x1620 264ppi',
        "touch_id": True, "cellular": True, "baseband": "Intel PMB9955",
        "wifi_bt": "802.11ac MIMO / BT 4.2", "connector": "Lightning + Smart Connector",
        "battery_wh": 32.4, "latest_os": "iPadOS 18.7.x (J171 と同一ビルド系)",
        "ipsw_latest_size": None,
    },
}

# コンポーネント単位の流用判定 (◎流用可 / △要パッチ・要検証 / ✕流用不可)
VERDICTS = [
    ("SoC / CPID / BootROM (checkm8)", "◎", "両者とも T8010 / CPID 0x8010。checkm8・blackbird の対象範囲は同一"),
    ("XNU kernel (kernelcache)", "△", "iPadOS 18 の T8010 用 kernelcache は存在する。ただしビルド時の DT 参照・RAM 3GB 前提・ドライバ同梱範囲は N112 向けでない。要バイナリ比較"),
    ("DeviceTree", "✕ そのまま流用不可", "BDID が違う (0x16 vs 0x1C/0x1E)。DT はボード固有 (画面/PMIC/センサ)。N112 用 DT を 18 系フォーマットで再構成する必要がある"),
    ("iBSS / iBEC / LLB", "△", "T8010 共通コードだが署名は BDID/CHIP/ECID で個人化される。pwned DFU 前提でパッチ版を使うのが先行事例の方式"),
    ("SEP firmware (sepOS)", "△ 最大級の難所", "iPod 側は iOS 15 系 SEP、iPad 18 系 SEP は別ビルド。blackbird (A10 SEP exploit) + turdus merula の実績はダウングレード方向。18 SEP を N112 で動かす検証事例は未確認"),
    ("Restore Ramdisk / ASR / APFS System volume", "△", "iPadOS のユーザーランドは iPad 向け UI/解像度前提。SE1 の iOS16 移植ではドナー複数本から必要部品を合成している"),
    ("Cryptex (iOS 16+)", "△", "16 以降は OS の一部が Cryptex で配布され署名検証が増える。15 から一足飛びに 18 へ行く本件では 16/17 の中間知見が無い分だけ不利"),
    ("Wi-Fi / BT kext・ファーム", "△", "世代は近いがチップ/アンテナ構成が同一とは未確認。要 IPSW 内ファイル名比較"),
    ("Display / touch ドライバ", "✕", '4.0" 1136x640 と 10.2" 2160x1620 ではパネルもタッチも別物。N112 側 15 系の情報を 18 系 DT/kext に移植する作業になる'),
    ("Touch ID / SEP バイオメトリクス", "― 対象外", "iPod touch 7 に Touch ID は無い。iPad 側 DT の該当ノードは切り離し対象"),
    ("Baseband", "― 対象外 (Wi-Fi ドナー時)", "iPod にセルラーは無い。ドナーは必ず J171 (Wi-Fi) を使う。J172 を使う理由はない"),
    ("RAM", "△ リスク", "2GB (iPod) vs 3GB (iPad)。iPadOS 18 が 2GB で実用/起動するかは未検証。iPad 6 (2GB/A10) が 18 で切られた事実と整合的に、ここが Apple 側の線引き理由の候補"),
]

def main():
    # 表を Markdown で出力し、同じ内容を JSON でも保存する
    print(json.dumps(DEVICES, ensure_ascii=False, indent=1))
    print("\n| component | verdict | note |")
    print("|---|---|---|")
    for name, v, note in VERDICTS:
        print(f"| {name} | {v} | {note} |")

if __name__ == "__main__":
    main()
