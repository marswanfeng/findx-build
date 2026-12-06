"""Assemble the two images the bootloader actually consumes, from CI output.

usage:
  python ci_assemble.py dtbo  <out.img> <overlay1.dtbo> [overlay2.dtbo ...]
  python ci_assemble.py boot  <out.img> <Image.gz-dtb> <base_boot.img> [cmdline_file]

boot: copies the base boot image untouched except for kernel + cmdline, so the
ramdisk stays the stock ColorOS 11 one (known to boot).
"""
import sys, os, struct
sys.path.insert(0, r"F:\First\co17")
import mkboot as M

DT_MAGIC = 0xd7b7ab1e
PAGE = 4096


def _align(n, a):
    return (n + a - 1) // a * a


def build_dtbo(out, blobs):
    n = len(blobs)
    hsz, esz = 32, 32
    eo = hsz
    off = _align(eo + n * esz, PAGE)
    data = []
    for p in blobs:
        b = open(p, 'rb').read()
        magic = struct.unpack('>I', b[:4])[0]
        if magic != 0xd00dfeed:
            raise SystemExit('not an FDT: %s magic=%08x' % (p, magic))
        data.append((p, b, off))
        off = _align(off + len(b), PAGE)
    total = off
    buf = bytearray(total)
    buf[0:hsz] = struct.pack('>8I', DT_MAGIC, total, hsz, esz, n, eo, PAGE, 0)
    for i, (p, b, o) in enumerate(data):
        buf[eo + i * 32:eo + i * 32 + 32] = struct.pack('>8I', len(b), o, i, 0, 0, 0, 0, 0)
        buf[o:o + len(b)] = b
    open(out, 'wb').write(bytes(buf))
    print('dtbo  %s  %d bytes  entries=%d' % (out, total, n))
    for i, (p, b, o) in enumerate(data):
        print('   [%d] %-56s %7d @ %d' % (i, os.path.basename(p), len(b), o))


def set_cmdline(raw, cmdline):
    c = cmdline.encode()[:511]
    raw[0x40:0x40 + 512] = c + b'\x00' * (512 - len(c))


def build_boot(out, imgzdtb, base, cmdline_file=None):
    b = M.load_boot(base)
    raw = bytearray(open(base, 'rb').read())
    rd = b['ramdisk']
    cpio = M.gunzip_member(rd) if rd[:2] == b'\x1f\x8b' else rd
    gz = M.mini_gzip(cpio, 6)
    kernel = open(imgzdtb, 'rb').read()
    M.save_boot(bytes(raw), kernel, gz, out)

    raw = bytearray(open(out, 'rb').read())
    if cmdline_file:
        cmd = open(cmdline_file, 'r', encoding='utf-8').read().strip()
        set_cmdline(raw, cmd)
        open(out, 'wb').write(bytes(raw))
        print('cmdline set ->', cmd)
    c = M.load_boot(out)
    print('boot  %s  %d bytes  kernel=%d ramdisk=%d' %
          (out, os.path.getsize(out), c['ks'], c['rs']))
    r2 = c['ramdisk']
    r2 = M.gunzip_member(r2) if r2[:2] == b'\x1f\x8b' else r2
    print('entries', [e['name'] for e in M.parse_cpio(r2)])


if __name__ == '__main__':
    what = sys.argv[1]
    if what == 'dtbo':
        build_dtbo(sys.argv[2], sys.argv[3:])
    elif what == 'boot':
        build_boot(sys.argv[2], sys.argv[3], sys.argv[4],
                   sys.argv[5] if len(sys.argv) > 5 else None)
    else:
        raise SystemExit('dtbo|boot')
