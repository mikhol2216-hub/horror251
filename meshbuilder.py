"""Построитель геометрии: боксы с материалами, закодированными в альфа-канале цвета."""
import math
from panda3d.core import (Geom, GeomNode, GeomTriangles, GeomVertexData, GeomVertexFormat,
                          GeomVertexWriter, NodePath)

# Идентификаторы материалов (декодируются в шейдере)
M_PLASTER, M_WOODFLOOR, M_WALLPAPER, M_TILE, M_CARPET, M_WOOD, M_METAL, M_FABRIC, M_GLASS, \
    M_GRASS, M_GRAVEL, M_BARK, M_FOLIAGE, M_SIDING, M_SHINGLE, M_EMISSIVE, M_MATTE, M_PAINT, \
    M_RUBBER, M_CEILING, M_SCREEN, M_LEATHER, M_PAPER = range(23)


def _rot(h, p, r):
    ch, sh = math.cos(math.radians(h)), math.sin(math.radians(h))
    cp, sp = math.cos(math.radians(p)), math.sin(math.radians(p))
    cr, sr = math.cos(math.radians(r)), math.sin(math.radians(r))
    rz = [[ch, -sh, 0], [sh, ch, 0], [0, 0, 1]]
    rx = [[1, 0, 0], [0, cp, -sp], [0, sp, cp]]
    ry = [[cr, 0, sr], [0, 1, 0], [-sr, 0, cr]]

    def mm(a, b):
        return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]
    return mm(rz, mm(rx, ry))


def _apply(m, v):
    return (m[0][0] * v[0] + m[0][1] * v[1] + m[0][2] * v[2],
            m[1][0] * v[0] + m[1][1] * v[1] + m[1][2] * v[2],
            m[2][0] * v[0] + m[2][1] * v[1] + m[2][2] * v[2])


FACES = {
    '+x': ((1, 0, 0), [(1, -1, -1), (1, 1, -1), (1, 1, 1), (1, -1, 1)]),
    '-x': ((-1, 0, 0), [(-1, 1, -1), (-1, -1, -1), (-1, -1, 1), (-1, 1, 1)]),
    '+y': ((0, 1, 0), [(1, 1, -1), (-1, 1, -1), (-1, 1, 1), (1, 1, 1)]),
    '-y': ((0, -1, 0), [(-1, -1, -1), (1, -1, -1), (1, -1, 1), (-1, -1, 1)]),
    '+z': ((0, 0, 1), [(-1, -1, 1), (1, -1, 1), (1, 1, 1), (-1, 1, 1)]),
    '-z': ((0, 0, -1), [(-1, 1, -1), (1, 1, -1), (1, -1, -1), (-1, -1, -1)]),
}


class MeshBuilder:
    def __init__(self):
        self.verts = []   # (x,y,z,nx,ny,nz,r,g,b,a)
        self.tris = []

    def quad(self, pts, n, col, mat):
        a = int(round(mat * 10))
        base = len(self.verts)
        c = (int(col[0] * 255), int(col[1] * 255), int(col[2] * 255), a)
        for p in pts:
            self.verts.append((p[0], p[1], p[2], n[0], n[1], n[2]) + c)
        self.tris += [(base, base + 1, base + 2), (base, base + 2, base + 3)]

    def box(self, cx, cy, cz, sx, sy, sz, col, mat, rot=None, faces=None, skip=()):
        """Бокс по центру/размерам. faces: {'+x': (col, mat)} — переопределение граней."""
        m = _rot(*rot) if rot else None
        hx, hy, hz = sx / 2, sy / 2, sz / 2
        for name, (n, corners) in FACES.items():
            if name in skip:
                continue
            fc, fm = (faces[name] if faces and name in faces else (col, mat))
            pts = []
            for c in corners:
                v = (c[0] * hx, c[1] * hy, c[2] * hz)
                if m:
                    v = _apply(m, v)
                pts.append((v[0] + cx, v[1] + cy, v[2] + cz))
            nn = _apply(m, n) if m else n
            self.quad(pts, nn, fc, fm)

    def bounds(self, x0, y0, z0, x1, y1, z1, col, mat, **kw):
        self.box((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2, x1 - x0, y1 - y0, z1 - z0, col, mat, **kw)

    def cyl(self, cx, cy, cz, r, h, col, mat, seg=10, axis='z'):
        """Вертикальный цилиндр (axis z) — боковые грани + крышки."""
        for i in range(seg):
            a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg
            x0, y0, x1, y1 = math.cos(a0) * r, math.sin(a0) * r, math.cos(a1) * r, math.sin(a1) * r
            am = (a0 + a1) / 2
            n = (math.cos(am), math.sin(am), 0)
            self.quad([(cx + x0, cy + y0, cz), (cx + x1, cy + y1, cz),
                       (cx + x1, cy + y1, cz + h), (cx + x0, cy + y0, cz + h)], n, col, mat)
            self.quad([(cx, cy, cz + h), (cx + x0, cy + y0, cz + h), (cx + x1, cy + y1, cz + h),
                       (cx, cy, cz + h)], (0, 0, 1), col, mat)

    def blob(self, cx, cy, cz, r, col, mat, seg=8, rings=5, sy=1.0):
        """Простая сфера (эллипсоид)."""
        for j in range(rings):
            t0, t1 = math.pi * j / rings, math.pi * (j + 1) / rings
            for i in range(seg):
                a0, a1 = 2 * math.pi * i / seg, 2 * math.pi * (i + 1) / seg

                def P(t, a):
                    return (cx + r * math.sin(t) * math.cos(a), cy + r * math.sin(t) * math.sin(a),
                            cz + r * sy * math.cos(t))
                p = [P(t0, a0), P(t0, a1), P(t1, a1), P(t1, a0)]
                n = (math.sin((t0 + t1) / 2) * math.cos((a0 + a1) / 2),
                     math.sin((t0 + t1) / 2) * math.sin((a0 + a1) / 2), math.cos((t0 + t1) / 2))
                self.quad([p[0], p[3], p[2], p[1]] if False else p, n, col, mat)

    def build(self, name='mesh'):
        fmt = GeomVertexFormat.get_v3n3c4()
        vdata = GeomVertexData(name, fmt, Geom.UH_static)
        vdata.setNumRows(len(self.verts))
        vw = GeomVertexWriter(vdata, 'vertex')
        nw = GeomVertexWriter(vdata, 'normal')
        cw = GeomVertexWriter(vdata, 'color')
        for v in self.verts:
            vw.addData3(v[0], v[1], v[2])
            nw.addData3(v[3], v[4], v[5])
            cw.addData4(v[6] / 255.0, v[7] / 255.0, v[8] / 255.0, v[9] / 255.0)
        prim = GeomTriangles(Geom.UH_static)
        for t in self.tris:
            prim.addVertices(*t)
        geom = Geom(vdata)
        geom.addPrimitive(prim)
        node = GeomNode(name)
        node.addGeom(geom)
        return NodePath(node)

    def empty(self):
        return not self.verts
