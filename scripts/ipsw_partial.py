#!/usr/bin/env python3
# ipsw_partial.py — IPSW (ZIP) を丸ごと落とさず、末尾の Central Directory と
# 指定ファイルだけを HTTP Range で取得する検証ツール。
# 理由: iPad 7 の 18.x IPSW は約 7.9GB あり、全量 DL は VM/回線の無駄。
# ZIP は末尾に目次 (EOCD + Central Directory) があるので、そこだけ読めば
# BuildManifest.plist / Restore.plist のような小さなファイルだけ抜ける。
import struct, sys, urllib.request, plistlib, json

def range_get(url, start, end):
    # 指定バイト範囲だけを取得する (end は inclusive)
    req = urllib.request.Request(url, headers={"Range": f"bytes={start}-{end}", "User-Agent": "ipsw-partial/1.0"})
    with urllib.request.urlopen(req) as r:
        # Range を無視するサーバが全量を返すのを防ぐ: 206 と Content-Range を検証する
        if r.status != 206:
            raise RuntimeError(f"range_get: expected HTTP 206, got {r.status} for bytes={start}-{end}")
        cr = r.headers.get("Content-Range", "")
        if not cr.startswith(f"bytes {start}-{end}/"):
            raise RuntimeError(f"range_get: unexpected Content-Range {cr!r} for bytes={start}-{end}")
        return r.read()

def head_size(url):
    # HEAD で全体サイズを得る (Range の起点計算に必要)
    req = urllib.request.Request(url, method="HEAD", headers={"User-Agent": "ipsw-partial/1.0"})
    with urllib.request.urlopen(req) as r:
        return int(r.headers["Content-Length"])

def parse_cd(url, total):
    # 末尾 1MB を読み、EOCD (PK\x05\x06) を後ろから探して Central Directory を解析する
    tail_len = min(total, 1024 * 1024)
    tail = range_get(url, total - tail_len, total - 1)
    pos = tail.rfind(b"PK\x05\x06")
    if pos < 0:
        raise RuntimeError("EOCD not found in last 1MB")
    _, _, _, _, cd_entries, cd_size, cd_offset, _ = struct.unpack_from("<IHHHHIIH", tail, pos)
    # 4GB 超の IPSW は ZIP64: 通常 EOCD の直前に ZIP64 EOCD (PK\x06\x06) があり、
    # そちらの 8 バイトフィールドが正しい CD 位置を持つ (通常側は 0xFFFFFFFF になる)
    zpos = tail.rfind(b"PK\x06\x06")
    if zpos >= 0:
        cd_size = struct.unpack_from("<Q", tail, zpos + 40)[0]
        cd_offset = struct.unpack_from("<Q", tail, zpos + 48)[0]
    # Central Directory 本体を取得する (通常は数 MB 以下)
    cd = range_get(url, cd_offset, cd_offset + cd_size - 1)
    entries, off = {}, 0
    while off < len(cd) - 4 and cd[off:off+4] == b"PK\x01\x02":
        # Central Directory file header (46 bytes 固定部 + 可変部) を読む
        # 並び: sig, verMade, verNeed, flags, method, time, date, crc, csize, usize,
        #       nlen, elen, clen, disk, intAttr, extAttr, localHeaderOffset
        fields = struct.unpack_from("<IHHHHHHIIIHHHHHII", cd, off)
        method, csize, usize = fields[4], fields[8], fields[9]
        nlen, elen, clen = fields[10], fields[11], fields[12]
        lhofs = fields[16]
        # ZIP64 extra field (0x0001) がある場合、本当のサイズ/オフセットはそちらに入る
        extra = cd[off+46+nlen:off+46+nlen+elen]
        eo = 0
        while eo + 4 <= len(extra):
            tag, sz = struct.unpack_from("<HH", extra, eo)
            if tag == 0x0001:
                p = eo + 4
                if usize == 0xFFFFFFFF:
                    usize = struct.unpack_from("<Q", extra, p)[0]; p += 8
                if csize == 0xFFFFFFFF:
                    csize = struct.unpack_from("<Q", extra, p)[0]; p += 8
                if lhofs == 0xFFFFFFFF:
                    lhofs = struct.unpack_from("<Q", extra, p)[0]
                break
            eo += 4 + sz
        name = cd[off+46:off+46+nlen].decode("utf-8", "replace")
        entries[name] = {"method": method, "csize": csize, "usize": usize, "lhofs": lhofs}
        off += 46 + nlen + elen + clen
    return entries

def extract(url, entries, name):
    # Local File Header を読み、実データ位置を求めてから展開する
    import zlib, bz2, lzma
    e = entries[name]
    hdr = range_get(url, e["lhofs"], e["lhofs"] + 29)
    nlen, elen = struct.unpack_from("<HH", hdr, 26)
    data_start = e["lhofs"] + 30 + nlen + elen
    raw = range_get(url, data_start, data_start + e["csize"] - 1)
    if e["method"] == 0:   # stored (plist 等はこちらが多い)
        return raw
    if e["method"] == 8:   # deflate
        return zlib.decompress(raw, -15)
    raise RuntimeError(f"unsupported method {e['method']} for {name}")

def main():
    # 使い方: ipsw_partial.py <IPSW_URL> [抽出したいパス ...]
    url = sys.argv[1]
    wants = sys.argv[2:] or ["BuildManifest.plist", "Restore.plist"]
    total = head_size(url)
    print(f"total={total} bytes ({total/1e9:.2f} GB)")
    entries = parse_cd(url, total)
    print(f"entries={len(entries)}")
    for n in sorted(entries):
        if any(k in n.lower() for k in ("devicetree", "kernelcache", "ibss", "ibec", "sep", "trustcache")):
            print(f"  {n}  csize={entries[n]['csize']}")
    out = {}
    for w in wants:
        if w in entries:
            data = extract(url, entries, w)
            print(f"extracted {w}: {len(data)} bytes")
            try:
                out[w] = plistlib.loads(data)  # plist として検証できれば成功
            except Exception as ex:
                print(f"  plist parse failed: {ex}")
    # 要点だけ JSON で残す (全 plist は巨大なので保存しない)
    print(json.dumps({k: (list(v.keys())[:20] if isinstance(v, dict) else str(type(v))) for k, v in out.items()}, ensure_ascii=False, indent=1))
    return out

if __name__ == "__main__":
    main()
