# KPF パッチノート — iPod9,1 対応 (分野4)

作成: 2026-11-30。対象: palera1n/PongoOS `iOS15` ブランチ (codeload tarball で取得、tools/kpf-src/PongoOS-iOS15/)。
成果物: `patches/kpf-ipod9_1.patch` (unified diff、checkra1n/kpf/main.c への1ハンク)。
状態: **実装済み / 静的検証済み (コード読み + パッチ適用検証) / ビルド未実施 / 実機検証が必要**。

## 0. 先行解析との行番号の差異について (重要)

先行解析 (SOURCE_AUDIT §2.2) は main.c 6,116行版を前提に L5110–5123 としていたが、**今回取得した iOS15 ブランチ現行 tarball の main.c は 3,172行**で、該当箇所は **L2641–2652** にある。内容 (判定条件・graft パッチ・boot_args 変換) は先行解析の記述と一致したため、行番号だけが版差異。パッチや今後の参照は本書の行番号を使うこと。現行 3,172行版での主要箇所（実コードで確認済み、2026-12-20）：コールバック2本 `kpf_apfs_root_hash_new()` L1096–1117 と `kpf_apfs_handle_fsioc_graft_new()` L1119–1135（あわせて L1096–1135）、maskmatch 登録ブロック L1410–1447（`if (ipad6_ipados18)` L1410〜2本目の登録 L1446–1447）、`ipad6_ipados18` 判定 L2641–2652。

## 1. 実物で確認した発動条件と経路

- 判定 (main.c L2641–2652): `bool ipad6_ipados18` は `#if !defined(KPF_TEST)` の下で、DT の `model` プロパティ (dt_prop(gDeviceTree, "model", NULL)) と `gKernelVersion.darwinMajor == 24` を見て決まる。従来は iPad7,1〜7,6 のみ。
- 経路1 boot_args (L2649–2680): フラグが立つと "Fixing up bootargs" として、iOS13 形式 boot_args を iOS18 形式 (Revision=3 / Version=2、iOS18.CommandLine へコピー) に組み替え、DT /chosen/memory-map に "FunnyBootArgs" を登録し、/chosen の debug-enabled を 1 にする。
- 経路2 graft パッチ (L2753 → kpf_apfs_patches の第4引数): `kpf_apfs_patches()` 内 L1410 の `if (ipad6_ipados18)` で2本の maskmatch が登録される:
  - `apfs_graft_new` (L1413–1422、required=true) → コールバック `kpf_apfs_root_hash_new()` (L1096–1117): 検証結果を見る `cbz w0` の直前の `bl` を `0x52800000` (mov w0,#0) に置換し root hash 検証を常時成功化。
  - `handle_fsioc_graft_new` (L1425–1447、required=false) → コールバック `kpf_apfs_handle_fsioc_graft_new()` (L1119–1135): 同方式で FSIOC_GRAFT の payload+manifest の Image4 検証を無効化。
- KPF_TEST ビルド時は元々 `darwinMajor==24 && PLATFORM_IOS` で無条件に有効 (L2682–2683) なので、変更は通常ビルド経路のみ。

## 2. パッチ内容と最小性

変更は判定条件への `|| strcmp(model, "iPod9,1") == 0` の追加と、理由を記したコメント6行のみ。
- 変数名 `ipad6_ipados18` は**あえて改名していない**。参照箇所が関数引数・KPF_TEST 分岐・kpf_apfs_patches のシグネチャまで複数あり、改名は差分を広げて上流追従を壊すため。意味の一般化はコメント側で補った。
- iPod9,1 を足す根拠: N112 (T8010) が起動するカーネルは iPad 7 の iPadOS 18 kernelcache で iPad 6 の場合と同一バイナリであり、graft 検証と boot_args 形式はカーネル側の都合であって機種側の都合ではないため。

## 3. 適用手順

```
# PongoOS iOS15 ブランチのツリーのルートで
patch -p1 < kpf-ipod9_1.patch
# 以後のビルドは従来どおり (checkra1n/kpf を DEV_BUILD=1 で gmake)
```
適用済みの参照コピーを `tools/kpf-src/main.c.ipod9_1-patched.reference` に置いた (ビルド対象ツリー外)。

## 4. 静的検証の内容と結果

1. **パッチ適用検証**: スクラッチコピーに `patch -p1 --dry-run` → 実適用し、結果が編集済みコピーとバイト一致することを cmp で確認 (OK)。
2. **制御フロー確認 (grep + 実読)**: パッチ後ファイルで、判定 (L2644–2645) → boot_args ブロック (L2649) → kpf_apfs_patches への引数渡し (L2753) → `if (ipad6_ipados18)` (L1410) → 2本の maskmatch 登録 → 各コールバックの `0x52800000` 書き換え、まで一続きに追えることを確認 (OK)。
3. **構文チェック**: `gcc -fsyntax-only` を試行したが、kpf.h が要求する `<mach-o/loader.h>` 等 PongoOS クロスビルド環境前提のヘッダがホストに無く、コンパイルには至らなかった (ビルド環境依存であり、パッチ自体の問題ではない)。変更は既存の式への `||` 項追加のみで、新しい構文要素は導入していない。
4. **原本の保全**: tools/kpf-src のツリーは無変更であることを cmp で確認済み。編集は作業コピー上でのみ行った。

## 5. 同分岐周辺の iPad 前提ハードコード調査 (main.c 全文検索)

- `iPad` / `iPhone` / `iPod` の文字列出現は3件のみ: L1328 のコメント (iPad 6 16.1.1 の逆アセンブル例)、L2530 のコメント、L2645 の判定本体。**判定以外に機種名の決め打ちは無い**。
- ボード名 (J171/N112 等) の出現は0件。`v_display = 0` (L3107) は verbose boot 時の汎用処理で機種依存ではない。
- つまり main.c 内で N112 の障害になる iPad 前提は、この model リスト1箇所だけだった (静的確認の範囲)。

## 6. 未解決・注意事項

- **ビルド未実施**: PongoOS のクロスビルド (gmake DEV_BUILD=1) は今回の範囲外 (対象コードを実行しない条件と、ツールチェーン未整備のため)。ビルド可否は次段。
- **model が NULL の場合**: dt_prop が model を返さない DT では従来コードでも strcmp(NULL) になり得るが、N112 用 DT には model プロパティが実在する (プロジェクトの DT 解析で確認済み) ため、パッチでは触っていない。
- **DEV_BUILD の自己検証**: 先行解析の通り、想定外世代では panic する自己検証がある。iPod9,1 + Darwin 24 の組み合わせが DEV_BUILD の検証文字列と矛盾しないかは、ビルド/実機段での確認事項。
- パターン自体 (ubfx アンカー等) が 22H390 のカーネルに当たるかは、カーネルバイナリが iPad 6 の場合と同一のため同条件の見込みだが、実機 (または対象カーネルへの静的マッチ確認) が必要。
