#!/usr/bin/env python3
# donor_compare.py — 移植元 (ドナー) 候補を「ゲート条件」と「スコア」で判定する。
# ゲート = 1つでも落ちたらカーネル/SEP のドナーにはなれない絶対条件。
# スコア = ゲート通過後の優劣 (フォームファクタ近さ等)。
# 根拠は README の出典節に対応する。推測の数値化はしない: 判定は事実の有無のみ。
DONORS = [
    {
        "name": "iPad 7 Wi-Fi (iPad7,11 / J171AP) — iPadOS 18.7.12 (22H390)",
        "soc": "A10 Fusion T8010", "cpid": 0x8010, "arch": "arm64",
        "os18_official": True, "same_soc": True, "gpu": "PowerVR GT7600 (A10共通)",
        "form": "tablet", "sep_gen": "T8010 SEP (blackbird対象)",
        "gate": True, "gate_note": "全ゲート通過。本プロジェクトで実測: kernelcache は ipad7c 共通1本、SEP/iBSS/iBEC も T8010 系",
        "role": "主ドナー (kernel / SEP / iBoot系 / Cryptex / OSイメージ)",
    },
    {
        "name": "iPhone 11 / SE 2 (A13 / T8030) — iOS 18.x",
        "soc": "A13 Bionic T8030", "cpid": 0x8030, "arch": "arm64e (PAC必須)",
        "os18_official": True, "same_soc": False, "gpu": "Apple設計GPU (A10のPowerVRとは別系統)",
        "form": "phone", "sep_gen": "T8030 SEP (別世代)",
        "gate": False, "gate_note": "kernelcache は arm64e/PAC 前提で A10 (ARMv8.1, PAC無し) では実行不可。CPID違いで IMG4 個人化も不一致。checkm8 非対象 (A12以降で恒久対策)",
        "role": "不可 (カーネル/SEP)。plist等のリソース参照のみ可。実行バイナリは arm64e のため流用不可",
    },
    {
        "name": "iPhone XS/XR, iPad Air 3 / mini 5 (A12 / T8020) — iOS/iPadOS 18.x",
        "soc": "A12 Bionic T8020", "cpid": 0x8020, "arch": "arm64e (PAC必須)",
        "os18_official": True, "same_soc": False, "gpu": "Apple設計GPU",
        "form": "phone/tablet", "sep_gen": "T8020 SEP",
        "gate": False, "gate_note": "iPhone 11 と同じ理由で不可。arm64e 化は A12 から (ARMv8.3 + PAC)",
        "role": "不可 (カーネル/SEP)。同上",
    },
    {
        "name": "iPhone 8 / X (A11 / T8015) — iOS 16.7.x (18なし)",
        "soc": "A11 Bionic T8015", "cpid": 0x8015, "arch": "arm64",
        "os18_official": False, "same_soc": False, "gpu": "Apple設計GPU (初代)",
        "form": "phone", "sep_gen": "T8015 SEP",
        "gate": False, "gate_note": "OS 18 のファーム自体が存在しない。SE初代移植で iPhone 8 が使えたのは「A11 に公式 16.1 があった」ためで、本件では再現しない幸運",
        "role": "不可 (OSドナー)。16時代の手法参照のみ",
    },
    {
        "name": "iPhone 7 / iPod touch 7 自身 (A10 / T8010) — iOS 15.8.8",
        "soc": "A10 Fusion T8010", "cpid": 0x8010, "arch": "arm64",
        "os18_official": False, "same_soc": True, "gpu": "PowerVR GT7600",
        "form": "phone/small", "sep_gen": "T8010 SEP",
        "gate": False, "gate_note": "SoC は同じだが 18 が無いので OS ドナーにはなれない。代わりにベース (ボード固有ファイルの供給元) になる",
        "role": "ベース (N112 の DT/ファーム/ドライバ参照の供給元)。SE初代移植における「SE 15.8.8 IPSW」と同じ位置",
    },
    {
        "name": "iPad 6 (A10 / T8010, J71/J72) — iPadOS 17.7.x + 非公式18移植",
        "soc": "A10 Fusion T8010", "cpid": 0x8010, "arch": "arm64",
        "os18_official": False, "same_soc": True, "gpu": "PowerVR GT7600",
        "form": "tablet", "sep_gen": "T8010 SEP",
        "gate": False, "gate_note": "公式 18 IPSW は無い (ドナーではなく先行事例)。ただし asdfugil/Nick Chan の移植で「iPad 7 の 18 を A10/2GB 機に載せる」実績そのもの",
        "role": "手法ドナー (ipad6-ipados18 のパッチ群・SSV patch・iBootpatch2 を流用検討)",
    },
]

def main():
    # ゲート判定を先に表示し、次に役割分担 (SE初代方式の多ドナー合成) を表示する
    for d in DONORS:
        mark = "PASS" if d["gate"] else "----"
        print(f"[{mark}] {d['name']}")
        print(f"       arch={d['arch']} gpu={d['gpu']} form={d['form']}")
        print(f"       gate: {d['gate_note']}")
        print(f"       role: {d['role']}")
    print("\n結論: カーネル/SEP/iBoot のドナーは iPad 7 (J171) のみゲート通過。")
    print("構成は SE初代方式の多ドナー合成になる:")
    print("  ベース   = iPod touch 7 iOS 15.8.8 (19H422) … N112 ボード固有部品")
    print("  主ドナー = iPad 7 iPadOS 18.7.12 (22H390) … kernel/SEP/Cryptex/OS")
    print("  手法     = ipad6-ipados18 (A10→18 のパッチ知見) + iphonese-ios16 (合成手順)")
    print("  起動     = checkm8 + blackbird / turdus merula 系のテザード起動 (実機段階の話。本調査では実行しない)")

if __name__ == "__main__":
    main()
