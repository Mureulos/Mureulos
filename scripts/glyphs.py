"""Minimal TrueType -> SVG path outliner (no dependencies).

GitHub shows SVGs as images, which cannot load fonts, so all text is drawn as paths.
"""
import struct
from pathlib import Path


class Font:
    def __init__(self, path):
        self.d = d = Path(path).read_bytes()
        count = struct.unpack_from(">H", d, 4)[0]
        self.t = {}
        for i in range(count):
            tag, _, off, _ = struct.unpack_from(">4sIII", d, 12 + 16 * i)
            self.t[tag.decode()] = off
        self.upm = struct.unpack_from(">H", d, self.t["head"] + 18)[0]
        self.long_loca = struct.unpack_from(">h", d, self.t["head"] + 50)[0]
        self.n_metrics = struct.unpack_from(">H", d, self.t["hhea"] + 34)[0]
        self.cmap = self._cmap()

    def _cmap(self):
        d, base = self.d, self.t["cmap"]
        for i in range(struct.unpack_from(">H", d, base + 2)[0]):
            _, _, off = struct.unpack_from(">HHI", d, base + 4 + 8 * i)
            s = base + off
            if struct.unpack_from(">H", d, s)[0] != 4:
                continue
            n = struct.unpack_from(">H", d, s + 6)[0] // 2
            ends = s + 14
            starts, deltas, ranges = ends + 2 * n + 2, ends + 4 * n + 2, ends + 6 * n + 2
            out = {}
            for j in range(n):
                end = struct.unpack_from(">H", d, ends + 2 * j)[0]
                start = struct.unpack_from(">H", d, starts + 2 * j)[0]
                delta = struct.unpack_from(">H", d, deltas + 2 * j)[0]
                ro = struct.unpack_from(">H", d, ranges + 2 * j)[0]
                for c in range(start, min(end, 0xFFFE) + 1):
                    if ro:
                        g = struct.unpack_from(">H", d, ranges + 2 * j + ro + 2 * (c - start))[0]
                        g = (g + delta) & 0xFFFF if g else 0
                    else:
                        g = (c + delta) & 0xFFFF
                    out[c] = g
            return out
        raise ValueError("no format 4 cmap")

    def advance(self, gid):
        i = min(gid, self.n_metrics - 1)
        return struct.unpack_from(">H", self.d, self.t["hmtx"] + 4 * i)[0]

    def contours(self, gid):
        d, loca = self.d, self.t["loca"]
        if self.long_loca:
            a, b = struct.unpack_from(">II", d, loca + 4 * gid)
        else:
            a, b = (2 * v for v in struct.unpack_from(">HH", d, loca + 2 * gid))
        if a == b:
            return []
        p = self.t["glyf"] + a
        n = struct.unpack_from(">h", d, p)[0]
        p += 10
        if n < 0:  # composite
            out = []
            while True:
                flags, child = struct.unpack_from(">HH", d, p)
                p += 4
                fmt = ">hh" if flags & 1 else ">bb"
                dx, dy = struct.unpack_from(fmt, d, p) if flags & 2 else (0, 0)
                p += struct.calcsize(fmt)
                xx = yy = 1.0
                xy = yx = 0.0
                if flags & 8:
                    xx = yy = struct.unpack_from(">h", d, p)[0] / 16384
                    p += 2
                elif flags & 64:
                    xx, yy = (v / 16384 for v in struct.unpack_from(">hh", d, p))
                    p += 4
                elif flags & 128:
                    xx, xy, yx, yy = (v / 16384 for v in struct.unpack_from(">hhhh", d, p))
                    p += 8
                for c in self.contours(child):
                    out.append([(x * xx + y * yx + dx, x * xy + y * yy + dy, on) for x, y, on in c])
                if not flags & 32:
                    return out
        ends = struct.unpack_from(f">{n}H", d, p)
        p += 2 * n
        p += 2 + struct.unpack_from(">H", d, p)[0]
        flags = []
        while len(flags) <= ends[-1]:
            f = d[p]
            p += 1
            flags.append(f)
            if f & 8:
                flags += [f] * d[p]
                p += 1
        coords = []
        for short, same in ((2, 16), (4, 32)):
            v, vals = 0, []
            for f in flags:
                if f & short:
                    v += d[p] if f & same else -d[p]
                    p += 1
                elif not f & same:
                    v += struct.unpack_from(">h", d, p)[0]
                    p += 2
                vals.append(v)
            coords.append(vals)
        pts = [(x, y, f & 1) for x, y, f in zip(*coords, flags)]
        start, out = 0, []
        for e in ends:
            out.append(pts[start:e + 1])
            start = e + 1
        return out

    def width(self, text, size, track=0, sx=1.0):
        w = sum(self.advance(self.cmap.get(ord(c), 0)) for c in text)
        return (w * size / self.upm + track * max(len(text) - 1, 0)) * sx

    def path(self, text, x, y, size, track=0, sx=1.0):
        s = size / self.upm
        out, pen = [], x
        for ch in text:
            gid = self.cmap.get(ord(ch), 0)
            for c in self.contours(gid):
                pts = [(pen + px * s * sx, y - py * s, on) for px, py, on in c]
                out.append(_contour(pts))
            pen += (self.advance(gid) * s + track) * sx
        return "".join(out)


def _mid(a, b):
    return ((a[0] + b[0]) / 2, (a[1] + b[1]) / 2, 1)


def _contour(pts):
    if not pts[0][2]:
        pts = [pts[-1] if pts[-1][2] else _mid(pts[0], pts[-1])] + pts
    first = pts[0]
    d = [f"M{first[0]:.1f} {first[1]:.1f}"]
    ctrl = None
    for p in pts[1:] + [first]:
        if p[2]:
            d.append(f"Q{ctrl[0]:.1f} {ctrl[1]:.1f} {p[0]:.1f} {p[1]:.1f}" if ctrl else f"L{p[0]:.1f} {p[1]:.1f}")
            ctrl = None
        else:
            if ctrl:
                m = _mid(ctrl, p)
                d.append(f"Q{ctrl[0]:.1f} {ctrl[1]:.1f} {m[0]:.1f} {m[1]:.1f}")
            ctrl = p
    return "".join(d) + "Z"
