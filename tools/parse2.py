import sys, re

def load(path, out):
    data = open(path, 'rb').read()
    i = data.find(b'===LOGG')
    seg = data[i:] if i >= 0 else data
    j = seg.find(b'\x00' * 64)
    if j > 0:
        seg = seg[:j]
    txt = seg.decode('utf-8', 'replace')
    lines = []
    for line in txt.split('\n'):
        m = re.match(r'^\d+,\d+,\d+,[-c];(.*)', line)
        if m:
            lines.append(m.group(1))
        elif line.strip():
            lines.append(line)
    open(out, 'w', encoding='utf-8').write('\n'.join(lines))
    return lines

if __name__ == '__main__':
    src = sys.argv[1]
    dst = sys.argv[2]
    ls = load(src, dst)
    print('lines=%d -> %s' % (len(ls), dst))
