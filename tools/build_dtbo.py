"""Build a DTBO image from dtb files (Android DTBO/DT table format).

usage: build_dtbo.py <out.img> <dtb1> [dtb2 ...]
"""
import sys, os, struct

DT_MAGIC = 0xd7b7ab1e
PAGE = 4096


def align(n, a):
    return (n + a - 1) // a * a


def build(out, dtbs):
    n = len(dtbs)
    hsz, esz = 32, 32
    entries_off = hsz
    data_off = entries_off + n * esz
    data_off = align(data_off, PAGE)
    blobs = []
    off = data_off
    for p in dtbs:
        b = open(p, 'rb').read()
        magic = struct.unpack('>I', b[:4])[0]
        assert magic == 0xd00dfeed, 'not a dtb: %s magic=%08x' % (p, magic)
        blobs.append((b, off))
        off = align(off + len(b), PAGE)
    total = off
    hdr = struct.pack('>8I', DT_MAGIC, total, hsz, esz, n, entries_off, PAGE, 0)
    ents = b''
    for i, (b, o) in enumerate(blobs):
        ents += struct.pack('>8I', len(b), o, i, 0, 0, 0, 0, 0)
    buf = bytearray(total)
    buf[0:hsz] = hdr
    buf[entries_off:entries_off + len(ents)] = ents
    for b, o in blobs:
        buf[o:o + len(b)] = b
    open(out, 'wb').write(bytes(buf))
    print('built', out, len(buf), 'bytes, entries', n)
    for p, (b, o) in zip(dtbs, blobs):
        print('   %-60s %8d bytes @ %d' % (os.path.basename(p), len(b), o))

    # read back
    rb = open(out, 'rb').read()
    m, t, hs, es, cnt, eo, pg, ver = struct.unpack('>8I', rb[:32])
    print('readback magic=%08x total=%d hsz=%d esz=%d cnt=%d pg=%d' % (m, t, hs, es, cnt, pg))
    for i in range(cnt):
        s, o, idv, rev = struct.unpack('>4I', rb[eo + i * 32:eo + i * 32 + 16])
        dm = struct.unpack('>I', rb[o:o + 4])[0]
        print('   entry%d size=%d off=%d id=%d rev=%d dtb_magic=%08x' % (i, s, o, idv, rev, dm))


if __name__ == '__main__':
    build(sys.argv[1], sys.argv[2:])
