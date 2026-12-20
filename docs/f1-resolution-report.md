# 分岐点 F-1 解決報告：ベース 15 の rootfull 化は不要

作成: 2026-12-18。状態の定義: analysed / implemented / built / statically verified / needs-device-verification。
本書は VM 内の静的作業のみ。実機への接続・書き込みは一切行っていない。

## 結論（resolved, statically verified）

**F-1 =「rootfull 不要」。ベース 15 は rootless のまま `palera1n -fp` で iPadOS 18 の fakefs 起動ができる。**

- `palera1n -f` は「その起動を rootful モードで行う」という起動時フラグであり、ベースの jailbreak モードの変換ではない。fakefs の**作成**は別フラグ `-c`（`--setup-fakefs`）の専用操作であり、`-fp` には含まれない。
- `palera1n -fp` が起動時に読むのは、(a) その起動のフラグ（ホスト側 CLI が `palera1n_flags` コマンドで PongoOS に渡す）、(b) DeviceTree `/chosen/nvram-proxy-data` 内の NVRAM 変数 `p1-fakefs-rootdev=`、(c) それが指す APFS ボリューム（Xystem）と `orig-fs` スナップショット、の3点のみ。ベースが rootless か rootfull かはどのソースにも入力として現れない。
- iPad 6 の実績手順（asdfugil/ipad6-ipados18 README）はベース 17 を **rootless のまま**（`palera1n -l`）で /var 調整と NVRAM 設定を行い、18 起動時に `palera1n -fp` を使う。README 全文に "rootful" の語は一度も現れない。
- したがってワイプは不要であり、Activation Lock による文鎮化リスクはこの経路では発生しない。**ワイプ禁止の条件は結論に関わらず維持する**（Activation Lock のため。G-1 参照）。

## 証拠チェーン（5つのリンク）

### リンク1：`-f` / `-l` は起動時モード選択であり、永続的な変換ではない

- `tools/palera1n-src/src/optparse.c` L197-202（analysed）：
  ```c
  case 'f':
      palerain_flags |= palerain_option_rootful;
      palerain_flags &= ~palerain_option_rootless;
      break;
  ```
  ```c
  case 'l':
      palerain_flags &= ~palerain_option_rootful;
      palerain_flags |= palerain_option_rootless;
      break;
  ```
- `tools/palera1n-src/src/optparse.c` L381-382：ROOTFUL ビルドでは `-f`/`-l` のどちらかの指定が必須（`"Please specify rootful (-f) or rootless (-l)"`）。起動ごとの指定である。
- `tools/palera1n-src/src/optparse.c` L390 + `src/pongo_helper.c` L76：CLI はパースしたフラグから `palera1n_flags 0x…` という PongoOS コマンドを組み立て、起動時に USB 経由で PongoOS へ送る。フラグはデバイスに保存されず、次回起動時に再指定される。
- `tools/palera1n-src/include/paleinfo.h` L18-20：`palerain_option_rootful (1<<0) /* rootful jailbreak */`、`palerain_option_rootless (1<<1) /* rootless jailbreak */`、`palerain_option_setup_rootful (1<<2) /* create fakefs */` — rootful と fakefs 作成は別のビットである。
- `tools/palera1n-src/docs/palera1n.1`（man ページ、analysed）：
  - `-f, --fakefs`：「Proceed in rootful mode. Despite its name, this applies to both full, partial fakefs, as well as realfs, and it still applies even when trying to force revert.」
  - `-l, --rootless`：「Proceed in rootless mode.」
  - `-c, --setup-fakefs`：「When used with -f, creates the new APFS volume required for rootful. Will fail if one already exists.」— fakefs 作成は `-c` の明示的操作であり、`-f` 単独では起きない。

### リンク2：fakefs 作成（`setup_fakefs`）は `-c` 起動でのみ走る。`-fp` 起動では走らない

- `tools/jbinit-src/src/payload/loader/prelaunchd.c` L107-109（analysed）：
  ```c
  if (pinfo_p->flags & palerain_option_setup_rootful) {
      return setup_fakefs(payload_options, pinfo_p);
  }
  ```
  `setup_fakefs` の唯一の呼び出し元である。`-f` だけでは `palerain_option_setup_rootful` は立たないため、`palera1n -fp` では fakefs 作成は走らない。
- `tools/jbinit-src/src/payload/loader/setup_fakefs.c`（analysed）：`setup_fakefs()` は現在ブート中の rootfs（`statfs("/")`）を丸ごとコピーして Recovery ロールの新規 APFS ボリュームを作る操作である。既に fakefs が存在すれば `_panic("fakefs already exists")` で停止する。つまり `-c` は「ベースの fakefs を作る」操作であって、iPad 6 方式の Xystem（手作業で作る 18 rootfs ボリューム）とは別物である。
- `tools/palera1n-src/src/optparse.c` L405-407：`-c` は `-f` なしでは拒否される（`"Cannot setup rootful when rootless is requested. Use -f to enable rootful mode."`）。`-c` は `-f` 起動の中のサブ操作という位置づけである。

### リンク3：jbinit の root マウントは KPF が渡した `pinfo->rootdev` を信頼するだけ

- `tools/jbinit-src/src/fakedyld/main/mountroot.c` L23-37（analysed）：
  ```c
  /* we trust pongoOS and mount whatever is in pinfo_p->rootdev */
  /* ...unless rootful setup is requested */
  ```
  `setup_rootful` フラグが無ければ `pinfo_p->rootdev` を `/` にマウントする。フラグがあれば実 rootfs（BSD 名の末尾を `1` にしたもの）をマウントする。ベースの jailbreak モードへの言及はない。
- 同ファイル L6-20 のコメント：「If the current platform has SSV, palerain_option_ssv will be set by PongoOS in pinfo->flags」「PongoOS will always put something in pinfo->rootdev」「rootful or rootless must be set by the time we get here」— rootful/rootless は「ここに来るまでに」決まっている起動時フラグであり、ベースの状態ではない。
- `tools/jbinit-src/src/fakedyld/main/fakedyld.c` L88-93（analysed）：rootful かどうかで変わるのは launchd へ渡す `JB_ROOT_PATH` 環境変数（rootful なら `/`、rootless なら `/var/jb`）のみ。ブート中のシステムに対する設定である。
- `tools/jbinit-src/src/payload/loader/prelaunchd.c` L85-96（analysed）：rootful+SSV かつ setup/force-revert でない起動では、NVRAM 変数 `p1-fakefs-rootdev` を読む。無ければ `pinfo_p->rootdev` の値を NVRAM へ書くフォールバックがある。変数が実 NVRAM に生きていることの傍証である。

### リンク4：KPF の root リダイレクトの入力は「起動時フラグ＋SSV＋NVRAM 変数」のみ

- `tools/kpf-src/PongoOS-iOS15/checkra1n/kpf/ramdisk.c` L161-216、`kpf_ramdisk_bootprep()`（analysed / statically verified — ビルド済み KPF と同一ソース）：
  ```c
  /* have SSV and rootful */
  if ((palera1n_flags & (palerain_option_rootful | palerain_option_ssv)) == (palerain_option_rootful | palerain_option_ssv)) {
      ...
      char* nvram_proxy_data = dt_prop(chosen, "nvram-proxy-data", &nvram_proxy_data_len);
      if (!nvram_proxy_data) panic("invalid devicetree: no /chosen/nvram-proxy-data!");
      ...
      /* Don't root from fakefs during fakefs setup or force revert */
      if ((palera1n_flags & (palerain_option_setup_rootful | palerain_option_force_revert)) == 0) {
          char* nvram_rootdev = memmem(nvram_proxy_data, nvram_proxy_data_len, "p1-fakefs-rootdev=", 18);
          if (!nvram_rootdev)
              panic("p1-fakefs-rootdev is not found.\n"
                    "Please ensure that there is a fakefs.\n"
                    "If there is a fakefs, load it in palera1n 2.0.1 first.\n");
          snprintf(BSDName, 16, "%s", &nvram_rootdev[18]);
          snprintf(root_matching, root_matching_len,
              "<dict ...><key>BSD Name</key><string ID=\"2\">%s</string></dict>",
              BSDName);
      } else {
          printf("KPF: rooting from original rootfs for fakefs setup or force revert\n");
      }
      ...
  }
  ```
  さらに L216：`snprintf(pinfo_p->rootdev, 16, "%s", BSDName);` — BSD 名を paleinfo へ書き、jbinit（リンク3）がそれをマウントする。
- 判定条件は「この起動のフラグに rootful+SSV があるか」と「`p1-fakefs-rootdev=` が DeviceTree の NVRAM プロキシにあるか」だけである。ベースの jailbreak モードは入力に現れない。`p1-fakefs-rootdev` が無ければ KPF は panic する（＝唯一のハード要件は「変数が NVRAM に設定済みであること」）。
- `tools/kpf-src/PongoOS-iOS15/checkra1n/kpf/main.c` L2577（analysed）：`palera1n_flags |= palerain_option_ssv;` は `is_ssv_required`（カーネルからの SSV 要否判定）で決まり、ベースのモードとは無関係。L2763-2769：rootful/rootless のどちらも未指定なら SSV あり→rootless、SSV なし→rootful を KPF が自動選択する。ここでもベースの状態は読まれない。

### リンク5：唯一の起動間引き継ぎ状態は NVRAM 変数であり、iPad 6 手順はそれを rootless 起動から設定する

- iPad 6 手順の起動間状態は次の4点のみである：(a) Xystem ボリューム（SSHRD で作成、18 rootfs 投入済み）、(b) NVRAM 変数 `p1-fakefs-rootdev=<BSD 名>`、(c) `orig-fs` スナップショット、(d) 共有 /var（`staged_system_apps` 移動済み）。いずれも APFS ボリューム／NVRAM 上の永続物であり、ベースの jailbreak モードという属性を持たない。
- `nvram` による変数書き込みは IORegistry `:/options` への書き込み（`jbinit-src/src/payload/loader/setup_fakefs.c` の `nvram()` ヘルパーと同経路）であり、SSV の封印対象は System ボリュームであって NVRAM ではない。rootless 起動でも root 権限で実行できる。
- 決定的な点：`-fp` 起動の時点でベース 15 はそもそも起動していない。手順は `palera1n -D` → DFU → Pongo → LLB → KPF 付き 18 カーネル → jbinit ramdisk → Xystem を `/` にマウント、という流れであり、ベース 15 のカーネルは一度もブートされない（しかも kernelcache 改名後は通常起動もできない）。「ベースのモード」は `-fp` 起動の入力になりようがない。

## iPad 6 移植手順でのベースの扱い（asdfugil/ipad6-ipados18）

- `tools/ipad6-ipados18/README.md` L296-299（analysed）：
  ```markdown
  ## Now boot into iOS 17 rootless with palera1n
  Run this command on the host:
  palera1n -l
  ```
- 同 README L307-313（/var 調整、rootless 起動のまま実行）：
  ```
  mount_apfs /dev/disk1s8 /cores/fs/fake
  rm -rf /private/var/staged_system_apps
  mv /cores/fs/fake/private/var/staged_system_apps /private/var
  nvram p1-fakefs-rootdev=disk1s8
  snaputil -c orig-fs /cores/fs/fake
  ```
- 同 README L350-355（18 起動）：
  ```
  palera1n -D
  ${PROJECTS}/openra1n/openra1n ${PROJECTS}/PongoOS-Turdus/build/Pongo.bin
  sleep 2;
  irecovery -f LLB.img4
  sleep 1;
  palera1n -fp -k ${PROJECTS}/PongoOS-Turdus/build/Pongo.bin
  ```
  続く pongoterm シーケンス内の `palera1n_flags 0x1` は、リンク1のフラグ（rootful ビット＝`1<<0`）を PongoOS へ再送しているだけである。
- README 全文で "rootful" は **0 回**、"rootless" は L296 の見出しのみ 1 回。ベースを rootfull に変換する工程は存在しない。ベース 17 の jailbreak モードに関する指示は `palera1n -l` だけである。

## iPhone SE 移植手順でのベースの扱い（pwnerblu/iphonese-ios16）

- `tools/iphonese-ios16/README.md`（analysed）：本件 F-1 には**適用外**。SE 移植はカスタム復元 IPSW をビルドし turdus merula でテザー復元する方式であり、fakefs／ベース jailbreak を使う方法ではない。ベースの jailbreak モードに関する記述はない。唯一の関連記述は「Jailbreaking (must use palera1n, Dopamine does not work and causes a kernel panic when exploiting the kernel)」（L41）で、palera1n 必須という点だけが iPad 6 方式と一致する。
- なお復元を伴う方式は Activation Lock のある本機には適用できない（ワイプ＝文鎮化）。SE 方式は本プロジェクトのフォールバックにはならない。

## `-f` in `palera1n -fp` の正確な意味

`-fp` ＝「rootful モードで起動する（`-f`）＋ Pongo シェルを保持する（`-p`）」。この `-f` が指す rootful の対象は**起動する 18 システム（Xystem）**であり、ベース 15 ではない。18 システムは Xystem ボリュームとして存在し、KPF が `p1-fakefs-rootdev` で指して `/` にする。ベース 15 はその起動には関与しない。

## 設計書への影響（訂正）

- `docs/fakefs-xystem-design.md` §0 の「方針は rootfull（palera1n fakefs）」は言い換えが必要：正しくは「**18 システムを rootful（fakefs）で起動する。ベース 15 は rootless のまま**」である。§0 の根拠「rootless では SSV が封印されたままで、新しい System を書き込めない」は、稼働中のベース OS 経由で書く場合の話であり、iPad 6 方式（SSHRD ramdisk で Xystem を作る）には当てはまらない。
- 同書 §4（rootfull 切替の設計）は**不要になったフォールバック**として残置する。実施しない。なお §4.1 の前提「切り替えは端末をワイプする」は公開ソースの精読では確認できなかった（man ページ・ソースにワイプ必須の記述なし）。結論には影響しないため未検証のまま残す。
- 同書 §5.5 の「`palera1n -l`（F-1 の結論次第で `-f`）」は `-l` で確定する。
- ゲート G-1（Activation Lock）は「ワイプを伴う切替が実行不可」という意味ではブロッカーではなくなった。ただし**ワイプそのものは今後も禁止**（復元・消去は Activation Lock で詰む）。G-1 は制約条件として維持する。
- ゲート G-3（F-1）は解決済み。

## 残る不確実性（needs-device-verification）

1. **DeviceTree `nvram-proxy-data` の生成主体**：KPF が読むプロキシが iBoot 由来か PongoOS 由来かは、一次ソース（Turdus PongoOS）でピン留めできていない。同リポジトリの submodule は未初期化で空であり、別途 clone したコピーは本調査では使用していない（実行リスク検査で保留）。ただし結論への影響はない。iPad 6 手順が rootless 起動からの `nvram` 設定→`-fp` 起動という観測可能な契約を実証しており、KPF ソースも「プロキシ内に変数があれば読む」とだけ要求しているためである。
2. **N112 / 15.8.8 での各ステップの実挙動**：`nvram` 書き込み、`snaputil -c orig-fs`、`mount_apfs`、slice 番号の検出は、iPad 6（17.7）での実績を N112（15.8.8）に読み替えたものであり、実機での確認が必要。slice 番号は決め打ち禁止（設計書 §2・§5 のとおり実機で検出する）。
3. **rootless→rootfull 切り替えにワイプが必要か**：公開ソース・man ページでは確認できず未検証のまま。F-1 の結論により不要になったため追わない。

## 検証に使ったソース一覧

| ソース | 版・コミット | 用途 |
|---|---|---|
| `tools/palera1n-src/`（palera1n/palera1n） | HEAD `3ba32c4`（"Fix DFU button guidance for iPod 9,1 (#766)"） | optparse.c、pongo_helper.c、paleinfo.h、docs/palera1n.1 |
| `tools/jbinit-src/`（palera1n/jbinit） | HEAD `df653b8`（"update ellekit"） | setup_fakefs.c、prelaunchd.c、mountroot.c、fakedyld.c |
| `tools/kpf-src/PongoOS-iOS15/`（palera1n/PongoOS iOS15 ブランチ相当） | tarball 展開、非 git（コミット不明） | checkra1n/kpf/ramdisk.c、checkra1n/kpf/main.c |
| `tools/ipad6-ipados18/`（asdfugil/ipad6-ipados18） | HEAD `f1d3f08`（"fix bluetooth"） | README.md（手順の一次ソース） |
| `tools/iphonese-ios16/`（pwnerblu/iphonese-ios16） | （コミット未記録） | README.md（方式が異なることを確認） |

## 出典（引用の所在）

- palera1n/palera1n `src/optparse.c` L155-161（`-c`/`-B`）、L197-202（`-f`/`-l`）、L344（`--force-enable-ssv`）、L381-382（`-f`/`-l` 必須）、L390（`palera1n_flags` 生成）、L405-407（`-c` には `-f` 必須）
- palera1n/palera1n `src/pongo_helper.c` L44、L76、L125-126（`setup_rootful` 時の表示と `palera1n_flags` 送信）
- palera1n/palera1n `include/paleinfo.h` L18-27（フラグ定義）、L60-66（`struct paleinfo` の `rootdev`）
- palera1n/palera1n `docs/palera1n.1` L31-37（rootful/rootless の説明）、L156-164（`-B`/`-c`）、L181（`-f`）、L201-202（`-l`）
- palera1n/jbinit `src/payload/loader/setup_fakefs.c` L81-300（`volume_prefix`、`setup_fakefs` 本体）
- palera1n/jbinit `src/payload/loader/prelaunchd.c` L56-96（force-revert 時の fakefs 削除、`p1-fakefs-rootdev` の読み書き）、L107-109（`setup_fakefs` 呼び出し）
- palera1n/jbinit `src/fakedyld/main/mountroot.c` L6-20（コメント）、L23-37（`pinfo->rootdev` のマウント）
- palera1n/jbinit `src/fakedyld/main/fakedyld.c` L58（`clean_fakefs`）、L88-93（`JB_ROOT_PATH`）
- palera1n/PongoOS iOS15 `checkra1n/kpf/ramdisk.c` L161-216（`kpf_ramdisk_bootprep` の root リダイレクト）
- palera1n/PongoOS iOS15 `checkra1n/kpf/main.c` L2577（SSV フラグ設定）、L2763-2769（rootful/rootless の自動選択）
- asdfugil/ipad6-ipados18 `README.md` L296-313（rootless 起動と /var 調整）、L350-357（`palera1n -fp` による 18 起動）
- pwnerblu/iphonese-ios16 `README.md` L41（palera1n 必須）
