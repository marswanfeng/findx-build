"""Minimal read-only ext4 parser (works on raw .img files)."""
import struct


class Ext4:
    def __init__(self, path):
        self.f = open(path, "rb")
        f = self.f
        f.seek(0)
        head = f.read(4)
        if struct.unpack("<I", head)[0] == 0xED26FF3A:
            raise SystemExit("SPARSE image (0xED26FF3A) - unsparse first: " + path)
        f.seek(1024)
        sb = f.read(1024)
        if struct.unpack_from("<H", sb, 0x38)[0] != 0xEF53:
            raise SystemExit("not ext4: " + path)
        self.first_data_block = struct.unpack_from("<I", sb, 0x14)[0]
        self.log_block_size = struct.unpack_from("<I", sb, 0x18)[0]
        self.inodes_per_group = struct.unpack_from("<I", sb, 0x28)[0]
        self.inode_size = struct.unpack_from("<H", sb, 0x58)[0]
        self.feat_incompat = struct.unpack_from("<I", sb, 0x60)[0]
        self.bs = 1024 << self.log_block_size
        self.is64 = bool(self.feat_incompat & 0x80)
        self.gdt_blk = self.first_data_block + 1
        self._itab0 = self._gdt_itab(0)

    def _gdt_itab(self, grp):
        """GDT is an array of 32-byte descriptors (64-byte when 64BIT)."""
        esz = 64 if self.is64 else 32
        self.f.seek(self.gdt_blk * self.bs + grp * esz)
        g = self.f.read(esz)
        t = struct.unpack_from("<I", g, 8)[0]
        if self.is64:
            t |= struct.unpack_from("<I", g, 0x28)[0] << 32
        return t

    def inode(self, idx):
        grp = (idx - 1) // self.inodes_per_group
        off = ((idx - 1) % self.inodes_per_group) * self.inode_size
        base = (self._itab0 if grp == 0 else self._gdt_itab(grp)) * self.bs
        self.f.seek(base + off)
        ino = self.f.read(self.inode_size)
        mode = struct.unpack_from("<H", ino, 0)[0]
        size = struct.unpack_from("<I", ino, 4)[0]
        size |= struct.unpack_from("<I", ino, 0x6C)[0] << 32
        flags = struct.unpack_from("<I", ino, 0x20)[0]
        return dict(mode=mode, size=size, flags=flags, ib=ino[40:100])

    def blk(self, b, n=1):
        self.f.seek(b * self.bs)
        return self.f.read(self.bs * n)

    def extents(self, ib):
        out = []
        magic, entries, mx, depth, gen = struct.unpack_from("<HHHHI", ib, 0)
        if magic != 0xF30A:
            return out
        for i in range(entries):
            o = 12 + i * 12
            if o + 12 > len(ib):
                break
            if depth == 0:
                lblk, ln, hi, lo = struct.unpack_from("<IHHI", ib, o)
                out.append((lblk, lo | (hi << 32), ln & 0x7FFF))
            else:
                lblk, lo, hi = struct.unpack_from("<IIH", ib, o)
                out.extend(self.extents(self.blk(lo | (hi << 32))))
        return out

    def read(self, ino, limit=1 << 24):
        ex = sorted(self.extents(ino["ib"]))
        data = b""
        for lblk, phys, n in ex:
            if len(data) >= min(limit, ino["size"]):
                break
            data += self.blk(phys, n)
        return data[:min(limit, ino["size"])]

    def listdir(self, ino):
        data = self.read(ino)
        pos, out = 0, []
        while pos + 8 <= len(data):
            ino_n = struct.unpack_from("<I", data, pos)[0]
            rec = struct.unpack_from("<H", data, pos + 4)[0]
            nl = data[pos + 6]
            ft = data[pos + 7]
            nm = data[pos + 8:pos + 8 + nl]
            if rec <= 0:
                break
            if nl:
                out.append((nm.decode("utf-8", "replace"), ft, ino_n))
            pos += rec
        return out

    def lookup(self, path, follow=True):
        idx = 2
        parts = [p for p in path.split("/") if p]
        for i, part in enumerate(parts):
            ents = {n: (t, n_i) for n, t, n_i in self.listdir(self.inode(idx))}
            if part not in ents:
                return None
            t, idx = ents[part]
            if t == 7 and follow:
                tgt = self.read(self.inode(idx), 4096).decode("utf-8", "replace")
                if tgt.startswith("/"):
                    return self.lookup(tgt + ("/" + "/".join(parts[i + 1:]) if i + 1 < len(parts) else ""))
                # relative: resolve against parent
                base = "/".join(parts[:i])
                return self.lookup(base + "/" + tgt + ("/" + "/".join(parts[i + 1:]) if i + 1 < len(parts) else ""))
        return self.inode(idx)

    def isdir(self, ino):
        return ino and (ino["mode"] & 0o170000) == 0o040000

    def listdir_path(self, path):
        ino = self.lookup(path)
        if not ino or not self.isdir(ino):
            return []
        return [n for n, t, i in self.listdir(ino) if n not in (".", "..")]

    def read_path(self, path, limit=1 << 20):
        ino = self.lookup(path)
        if not ino or self.isdir(ino):
            return None
        return self.read(ino, limit)
