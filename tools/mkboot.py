import struct, zlib, os

def round_up(n, a):
    return (n + a - 1)//a*a

def gunzip_member(data):
    return zlib.decompressobj(16+zlib.MAX_WBITS).decompress(data)

def mini_gzip(data, level=9):
    header = b'\x1f\x8b\x08\x00\x00\x00\x00\x00\x00\x03'
    co = zlib.compressobj(level, zlib.DEFLATED, -15)
    body = co.compress(data) + co.flush()
    return header + body + struct.pack('<II', zlib.crc32(data) & 0xffffffff, len(data) & 0xffffffff)

def parse_cpio(buf):
    """Return list of (name, mode, data) in original order, INCLUDING dirs/symlinks."""
    out = []
    off = 0
    while off < len(buf):
        if buf[off:off+6] not in (b'070701', b'070702'):
            break
        hdr = buf[off:off+110]
        ino    = int(hdr[6:14], 16)
        mode   = int(hdr[14:22], 16)
        uid    = int(hdr[22:30], 16)
        gid    = int(hdr[30:38], 16)
        nlink  = int(hdr[38:46], 16)
        mtime  = int(hdr[46:54], 16)
        fsize  = int(hdr[54:62], 16)
        devmaj = int(hdr[62:70], 16)
        devmin = int(hdr[70:78], 16)
        rdevm  = int(hdr[78:86], 16)
        rdevn  = int(hdr[86:94], 16)
        nsize  = int(hdr[94:102], 16)
        name = buf[off+110:off+110+nsize-1].decode('utf-8','replace')
        doff = round_up(off+110+nsize, 4)
        data = buf[doff:doff+fsize]
        off  = round_up(doff+fsize, 4)
        if name == 'TRAILER!!!':
            break
        out.append(dict(name=name, mode=mode, ino=ino, uid=uid, gid=gid, nlink=nlink,
                        mtime=mtime, devmaj=devmaj, devmin=devmin, rdevm=rdevm,
                        rdevn=rdevn, data=data))
    return out

def cpio_entry(e):
    name = e['name'].encode() + b'\0'
    fields = [e['ino'], e['mode'], e['uid'], e['gid'], e['nlink'], e['mtime'],
              len(e['data']), e['devmaj'], e['devmin'], e['rdevm'], e['rdevn'], len(name), 0]
    hdr = b'070701' + ''.join('%08x' % f for f in fields).encode()
    pad_name = round_up(110+len(name), 4) - (110+len(name))
    pad_data = round_up(len(e['data']), 4) - len(e['data'])
    return hdr + name + b'\0'*pad_name + e['data'] + b'\0'*pad_data

def build_cpio(entries):
    out = b''.join(cpio_entry(e) for e in entries)
    out += cpio_entry(dict(name='TRAILER!!!', mode=0, ino=0, uid=0, gid=0, nlink=1, mtime=0,
                           devmaj=0, devmin=0, rdevm=0, rdevn=0, data=b''))
    return out

def load_boot(path):
    b = open(path,'rb').read()
    ks, ka = struct.unpack_from('<II', b, 8)
    rs, ra = struct.unpack_from('<II', b, 0x10)
    page = struct.unpack_from('<I', b, 0x24)[0]
    koff = page
    roff = round_up(koff+ks, page)
    return dict(raw=b, ks=ks, rs=rs, page=page, koff=koff, roff=roff,
                kernel=b[koff:koff+ks], ramdisk=b[roff:roff+rs])

def save_boot(base_raw, kernel, ramdisk_gz, out_path):
    page = struct.unpack_from('<I', base_raw, 0x24)[0]
    hdr = bytearray(base_raw[:page])
    struct.pack_into('<I', hdr, 8, len(kernel))
    struct.pack_into('<I', hdr, 0x10, len(ramdisk_gz))
    out = bytearray(hdr)
    out += kernel
    out += b'\0' * (round_up(len(out), page) - len(out))
    out += ramdisk_gz
    out += b'\0' * (round_up(len(out), page) - len(out))
    out += b'\0' * (64*1024*1024 - len(out))
    open(out_path,'wb').write(bytes(out))
    return len(out)