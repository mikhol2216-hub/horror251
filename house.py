"""Геометрия дома 251 N Main St (Франклин, Индиана): два этажа, 6 спален, лофт, крыльцо, две крытые террасы.
Точная планировка с сайта недоступна как текст — расположение комнат восстановлено по списку помещений."""
import math
from meshbuilder import *

W, D = 13.5, 11.5          # габариты дома
WH = 2.7                    # высота стен
LZ = [0.0, 3.0]             # уровни этажей
STAIR = dict(x0=0.0, x1=1.2, y0=0.8, y1=5.2, n=17)

C = lambda r, g, b: (r, g, b)
OAK = C(.30, .17, .09)
DOOR_WOOD = C(.36, .26, .17)
TRIM = C(.62, .58, .50)
CEIL = C(.66, .64, .60)


class Room:
    def __init__(self, name, title, level, x0, y0, x1, y1, floor, wall, wmat=M_WALLPAPER, fmat=M_WOODFLOOR, kind='room'):
        self.name, self.title, self.level = name, title, level
        self.x0, self.y0, self.x1, self.y1 = x0, y0, x1, y1
        self.floor, self.wall, self.wmat, self.fmat, self.kind = floor, wall, wmat, fmat, kind

    def contains(self, x, y):
        return self.x0 - 1e-6 <= x <= self.x1 + 1e-6 and self.y0 - 1e-6 <= y <= self.y1 + 1e-6

    @property
    def center(self):
        return ((self.x0 + self.x1) / 2, (self.y0 + self.y1) / 2)


def make_rooms():
    R = []
    a = R.append
    TL = C(.55, .55, .52)
    CP = C(.34, .30, .27)
    # этаж 1
    a(Room('foyer', 'Прихожая', 0, 0, 0, 3.0, 8.0, OAK, C(.50, .46, .38)))
    a(Room('great', 'Гостиная', 0, 3.0, 0, 8.0, 5.4, OAK, C(.38, .45, .40)))
    a(Room('dining', 'Столовая', 0, 8.0, 0, W, 5.4, OAK, C(.52, .38, .30)))
    a(Room('kitchen', 'Кухня', 0, 8.0, 5.4, W, D, C(.40, .36, .30), C(.58, .55, .45), wmat=M_PLASTER, fmat=M_TILE))
    a(Room('primary', 'Главная спальня', 0, 3.0, 7.0, 8.0, D, CP, C(.42, .45, .55), fmat=M_CARPET))
    a(Room('pbath', 'Ванная главной спальни', 0, 3.0, 5.4, 5.2, 7.0, TL, C(.55, .60, .58), wmat=M_TILE, fmat=M_TILE))
    a(Room('mbath', 'Ванная', 0, 5.2, 5.4, 8.0, 7.0, TL, C(.58, .58, .52), wmat=M_TILE, fmat=M_TILE))
    a(Room('bed6', 'Спальня 6 / кабинет', 0, 0, 8.0, 3.0, D, OAK, C(.45, .42, .36)))
    # этаж 2
    a(Room('landing', 'Площадка', 1, 0, 0, 3.0, 5.4, OAK, C(.48, .44, .36)))
    a(Room('hall2', 'Коридор', 1, 0, 5.4, W, 6.6, OAK, C(.48, .44, .36)))
    a(Room('bed2', 'Спальня 2', 1, 3.0, 0, 6.6, 5.4, CP, C(.55, .45, .45), fmat=M_CARPET))
    a(Room('jj', 'Ванная Jack-and-Jill', 1, 6.6, 0, 8.4, 3.6, TL, C(.52, .58, .58), wmat=M_TILE, fmat=M_TILE))
    a(Room('laundry', 'Прачечная', 1, 6.6, 3.6, 8.4, 5.4, C(.40, .40, .38), C(.55, .55, .50), wmat=M_PLASTER, fmat=M_TILE))
    a(Room('bed3', 'Спальня 3', 1, 8.4, 0, W, 5.4, CP, C(.42, .50, .45), fmat=M_CARPET))
    a(Room('bed4', 'Спальня 4', 1, 0, 6.6, 3.7, D, CP, C(.50, .50, .40), fmat=M_CARPET))
    a(Room('ubath', 'Ванная наверху', 1, 3.7, 6.6, 5.7, D, TL, C(.55, .58, .55), wmat=M_TILE, fmat=M_TILE))
    a(Room('bed5', 'Спальня 5', 1, 5.7, 6.6, 9.4, D, CP, C(.45, .42, .52), fmat=M_CARPET))
    a(Room('loft', 'Лофт', 1, 9.4, 6.6, W, D, OAK, C(.40, .40, .46)))
    return R


class House:
    def __init__(self):
        self.rooms = make_rooms()
        self.cells = {}
        self.colliders = []     # dict(x0,y0,x1,y1,z0,z1,tag)
        self.doors = []         # DoorSpec dict
        self.windows = []       # (x,y,z,nx,ny)
        self.lights = []
        self.cast_ok = True
        self.build()

    # ---------- вспомогательное ----------
    def b(self, key):
        if key not in self.cells:
            self.cells[key] = MeshBuilder()
        return self.cells[key]

    def room_at(self, level, x, y):
        for r in self.rooms:
            if r.level == level and r.contains(x, y):
                return r
        return None

    def collide(self, x0, y0, x1, y1, z0, z1, tag='wall'):
        self.colliders.append(dict(x0=min(x0, x1), y0=min(y0, y1), x1=max(x0, x1), y1=max(y0, y1), z0=z0, z1=z1, tag=tag))

    def furn(self, cell, x0, y0, z0, x1, y1, z1, col, mat, solid=True, **kw):
        self.b(cell).bounds(x0, y0, z0, x1, y1, z1, col, mat, **kw)
        if solid:
            self.collide(x0, y0, x1, y1, z0, z1, 'furn')

    # ---------- стены ----------
    def _face_info(self, level, axis, pos, t, thick):
        """Цвета двух сторон стены. axis 'x': стена вдоль y в x=pos; 'y': вдоль x в y=pos"""
        e = thick / 2 + 0.12
        if axis == 'x':
            ra, rb = self.room_at(level, pos - e, t), self.room_at(level, pos + e, t)
        else:
            ra, rb = self.room_at(level, t, pos - e), self.room_at(level, t, pos + e)
        def info(r):
            if r is None:
                return (C(.60, .58, .52), M_SIDING)
            return (r.wall, r.wmat)
        return info(ra), info(rb)

    def wall_piece(self, level, axis, pos, t0, t1, z0, z1, thick):
        if t1 - t0 < 1e-3 or z1 - z0 < 1e-3:
            return
        z0 += LZ[level]; z1 += LZ[level]
        (ca, ma), (cb, mb) = self._face_info(level, axis, pos, (t0 + t1) / 2, thick)
        trim = C(.55, .52, .46)
        if axis == 'x':
            faces = {'-x': (ca, ma), '+x': (cb, mb)}
            self.b('shell%d' % level).bounds(pos - thick / 2, t0, z0, pos + thick / 2, t1, z1, trim, M_PAINT, faces=faces)
        else:
            faces = {'-y': (ca, ma), '+y': (cb, mb)}
            self.b('shell%d' % level).bounds(t0, pos - thick / 2, z0, t1, pos + thick / 2, z1, trim, M_PAINT, faces=faces)

    def wall(self, level, axis, pos, a0, a1, openings=(), thick=0.15):
        """openings: dict(c, w, kind=door|cased|window, sill, h)"""
        z = LZ[level]
        cur = a0
        for o in sorted(openings, key=lambda o: o['c']):
            s, e = o['c'] - o['w'] / 2, o['c'] + o['w'] / 2
            self.wall_piece(level, axis, pos, cur, s, 0, WH, thick)
            if axis == 'x':
                self.collide(pos - thick / 2, cur, pos + thick / 2, s, z, z + WH)
            else:
                self.collide(cur, pos - thick / 2, s, pos + thick / 2, z, z + WH)
            k = o.get('kind', 'door')
            if k == 'window':
                sill, h = o.get('sill', 0.85), o.get('h', 1.3)
                self.wall_piece(level, axis, pos, s, e, 0, sill, thick)
                self.wall_piece(level, axis, pos, s, e, sill + h, WH, thick)
                if axis == 'x':
                    self.collide(pos - thick / 2, s, pos + thick / 2, e, z, z + WH, 'window')
                else:
                    self.collide(s, pos - thick / 2, e, pos + thick / 2, z, z + WH, 'window')
                self.window_frame(level, axis, pos, o['c'], o['w'], sill, h, thick)
            else:
                hh = 2.1 if k == 'door' else 2.25
                self.wall_piece(level, axis, pos, s, e, hh, WH, thick)
                self.door_frame(level, axis, pos, o['c'], o['w'], hh, thick, cased=(k == 'cased'))
            cur = e
        self.wall_piece(level, axis, pos, cur, a1, 0, WH, thick)
        if axis == 'x':
            self.collide(pos - thick / 2, cur, pos + thick / 2, a1, z, z + WH)
        else:
            self.collide(cur, pos - thick / 2, a1, pos + thick / 2, z, z + WH)

    def door_frame(self, level, axis, pos, c, w, h, thick, cased=False):
        z = LZ[level]; t = thick + 0.06; fw = 0.07
        s, e = c - w / 2, c + w / 2
        col = C(.66, .62, .54)
        B = self.b('shell%d' % level)
        if axis == 'x':
            B.bounds(pos - t / 2, s - fw, z, pos + t / 2, s, z + h, col, M_PAINT)
            B.bounds(pos - t / 2, e, z, pos + t / 2, e + fw, z + h, col, M_PAINT)
            B.bounds(pos - t / 2, s - fw, z + h - 0.0, pos + t / 2, e + fw, z + h + fw, col, M_PAINT)
        else:
            B.bounds(s - fw, pos - t / 2, z, s, pos + t / 2, z + h, col, M_PAINT)
            B.bounds(e, pos - t / 2, z, e + fw, pos + t / 2, z + h, col, M_PAINT)
            B.bounds(s - fw, pos - t / 2, z + h, e + fw, pos + t / 2, z + h + fw, col, M_PAINT)
        # порог
        if axis == 'x':
            B.bounds(pos - t / 2, s, z, pos + t / 2, e, z + 0.015, C(.3, .2, .12), M_WOOD)
        else:
            B.bounds(s, pos - t / 2, z, e, pos + t / 2, z + 0.015, C(.3, .2, .12), M_WOOD)

    def window_frame(self, level, axis, pos, c, w, sill, h, thick):
        z = LZ[level] + sill
        col = C(.78, .76, .70)
        B = self.b('shell%d' % level)
        t = thick + 0.06; f = 0.06
        s, e = c - w / 2, c + w / 2
        gl = self.b('glass')
        if axis == 'x':
            B.bounds(pos - t / 2, s, z - f, pos + t / 2, e, z, col, M_PAINT)
            B.bounds(pos - t / 2, s, z + h, pos + t / 2, e, z + h + f, col, M_PAINT)
            B.bounds(pos - t / 2, s, z, pos + t / 2, s + f, z + h, col, M_PAINT)
            B.bounds(pos - t / 2, e - f, z, pos + t / 2, e, z + h, col, M_PAINT)
            B.bounds(pos - 0.03, c - 0.02, z, pos + 0.03, c + 0.02, z + h, col, M_PAINT)
            B.bounds(pos - 0.03, s, z + h / 2 - 0.02, pos + 0.03, e, z + h / 2 + 0.02, col, M_PAINT)
            gl.bounds(pos - 0.005, s + f, z, pos + 0.005, e - f, z + h, (.3, .35, .4), M_GLASS)
            nx = 1 if pos < 1 else -1
            self.windows.append((pos, c, z + h / 2, nx, 0))
        else:
            B.bounds(s, pos - t / 2, z - f, e, pos + t / 2, z, col, M_PAINT)
            B.bounds(s, pos - t / 2, z + h, e, pos + t / 2, z + h + f, col, M_PAINT)
            B.bounds(s, pos - t / 2, z, s + f, pos + t / 2, z + h, col, M_PAINT)
            B.bounds(e - f, pos - t / 2, z, e, pos + t / 2, z + h, col, M_PAINT)
            B.bounds(c - 0.02, pos - 0.03, z, c + 0.02, pos + 0.03, z + h, col, M_PAINT)
            B.bounds(s, pos - 0.03, z + h / 2 - 0.02, e, pos + 0.03, z + h / 2 + 0.02, col, M_PAINT)
            gl.bounds(s + f, pos - 0.005, z, e - f, pos + 0.005, z + h, (.3, .35, .4), M_GLASS)
            ny = 1 if pos < 1 else -1
            self.windows.append((c, pos, z + h / 2, 0, ny))

    # ---------- слои ----------
    def floors_ceilings(self):
        for r in self.rooms:
            z = LZ[r.level]
            B = self.b('shell%d' % r.level)
            rects = [(r.x0, r.y0, r.x1, r.y1)]
            if r.name == 'landing':   # проём лестницы
                rects = [(1.2, 0, 3.0, 5.4), (0, 5.2, 1.2, 5.4)]
            for (x0, y0, x1, y1) in rects:
                B.bounds(x0, y0, z - 0.1, x1, y1, z, r.floor, r.fmat, faces={'-z': (C(.3, .3, .3), M_PLASTER)})
                B.bounds(x0, y0, z + WH, x1, y1, z + WH + 0.1, CEIL, M_CEILING, faces={'-z': (CEIL, M_CEILING), '+z': (C(.4, .4, .4), M_PLASTER)})
        # основание и пол этажа 2 над площадкой/лестницей
        B = self.b('shell0')
        B.bounds(-0.3, -0.3, -0.5, W + 0.3, D + 0.3, -0.1, C(.25, .25, .25), M_GRAVEL)
        # потолок первого этажа над лестничным проёмом уже вырезан (комната landing выше)

    def stairs(self):
        S = STAIR
        n = S['n']; rise = LZ[1] / n; tread = (S['y1'] - S['y0']) / n
        B = self.b('stairs')
        for i in range(n):
            y0 = S['y0'] + i * tread
            B.bounds(S['x0'], y0, 0, S['x1'], y0 + tread + 0.001, (i + 1) * rise, C(.33, .20, .11), M_WOOD,
                     faces={'+z': (C(.30, .18, .10), M_WOODFLOOR)})
        # перила
        for k in range(0, 9):
            t = k / 8.0
            y = S['y0'] + t * (S['y1'] - S['y0']); z = t * LZ[1]
            B.bounds(1.17, y - 0.02, z, 1.23, y + 0.02, z + 0.95, C(.45, .35, .25), M_WOOD)
        B.box(1.2, (S['y0'] + S['y1']) / 2, 0.95 + LZ[1] / 2, 0.06, 4.45, 0.05, C(.4, .3, .2), M_WOOD,
              rot=(0, math.degrees(math.atan2(LZ[1], S['y1'] - S['y0'])), 0))
        # верхнее ограждение проёма (этаж 2)
        for k in range(0, 4):
            B.bounds(0.0, 0.78 + 0, 3.0, 1.2, 0.82, 3.95, C(.45, .35, .25), M_WOOD) if k == 0 else None
        self.collide(1.12, S['y0'], 1.28, S['y1'], 0, 4.4, 'rail')
        self.collide(0.0, 0.72, 1.2, 0.88, 3.0, 4.4, 'rail')
        # балясины южной стороны проёма
        # ступенька-ограждение внизу: стена под лестницей
        self.collide(0.0, S['y0'] - 0.0, 0.1, S['y1'], 0, 4.4, 'rail')

    @staticmethod
    def stair_z(x, y):
        S = STAIR
        if S['x0'] <= x <= S['x1'] and S['y0'] <= y <= S['y1']:
            return (y - S['y0']) / (S['y1'] - S['y0']) * LZ[1]
        return None

    # ---------- конструкция ----------
    def build(self):
        self.floors_ceilings()
        # внешние стены этаж 1
        T = 0.3
        self.wall(0, 'y', 0, 0, W, [
            dict(c=2.1, w=1.1, kind='door'),
            dict(c=4.5, w=1.3, kind='window', sill=.8, h=1.4), dict(c=6.5, w=1.3, kind='window', sill=.8, h=1.4),
            dict(c=9.5, w=1.3, kind='window', sill=.8, h=1.4), dict(c=11.8, w=1.3, kind='window', sill=.8, h=1.4)], T)
        self.wall(0, 'y', D, 0, W, [
            dict(c=1.5, w=1.2, kind='window', sill=.9, h=1.3),
            dict(c=4.6, w=1.3, kind='window', sill=.9, h=1.3), dict(c=6.5, w=1.3, kind='window', sill=.9, h=1.3),
            dict(c=9.6, w=1.4, kind='window', sill=1.0, h=1.0), dict(c=11.9, w=1.0, kind='door')], T)
        self.wall(0, 'x', 0, 0, D, [dict(c=3.0, w=0.9, kind='window', sill=.5, h=1.7),
                                    dict(c=9.7, w=1.2, kind='window', sill=.9, h=1.3)], T)
        self.wall(0, 'x', W, 0, D, [dict(c=2.7, w=1.4, kind='window', sill=.85, h=1.3),
                                    dict(c=8.3, w=1.2, kind='window', sill=1.0, h=1.0)], T)
        # внутренние этаж 1
        self.wall(0, 'x', 3.0, 0, D, [dict(c=2.7, w=2.2, kind='cased'), dict(c=7.5, w=.9, kind='door')])
        self.wall(0, 'y', 8.0, 0, 3.0, [dict(c=1.5, w=.9, kind='door')])
        self.wall(0, 'x', 8.0, 0, D, [dict(c=2.7, w=3.0, kind='cased'), dict(c=6.2, w=.85, kind='door')])
        self.wall(0, 'y', 5.4, 3.0, 8.0, [])
        self.wall(0, 'y', 5.4, 8.0, W, [dict(c=10.8, w=2.8, kind='cased')])
        self.wall(0, 'y', 7.0, 3.0, 8.0, [dict(c=4.1, w=.85, kind='door')])
        self.wall(0, 'x', 5.2, 5.4, 7.0, [])
        # этаж 2 внешние
        self.wall(1, 'y', 0, 0, W, [
            dict(c=1.8, w=.8, kind='window', sill=.9, h=1.2),
            dict(c=4.2, w=1.2, kind='window', sill=.85, h=1.3), dict(c=5.6, w=.8, kind='window', sill=.85, h=1.3),
            dict(c=7.5, w=.6, kind='window', sill=1.3, h=.6),
            dict(c=10.2, w=1.2, kind='window', sill=.85, h=1.3), dict(c=12.2, w=1.2, kind='window', sill=.85, h=1.3)], T)
        self.wall(1, 'y', D, 0, W, [
            dict(c=1.8, w=1.2, kind='window', sill=.85, h=1.3), dict(c=4.7, w=.6, kind='window', sill=1.3, h=.6),
            dict(c=7.5, w=1.3, kind='window', sill=.85, h=1.3), dict(c=10.3, w=1.2, kind='window', sill=.9, h=1.2),
            dict(c=12.0, w=1.0, kind='door')], T)
        self.wall(1, 'x', 0, 0, D, [dict(c=3.0, w=1.0, kind='window', sill=.6, h=1.6),
                                    dict(c=8.8, w=1.2, kind='window', sill=.85, h=1.3)], T)
        self.wall(1, 'x', W, 0, D, [dict(c=2.7, w=1.2, kind='window', sill=.85, h=1.3),
                                    dict(c=8.6, w=1.2, kind='window', sill=.85, h=1.3)], T)
        # этаж 2 внутренние
        self.wall(1, 'x', 3.0, 0, 5.4, [])
        self.wall(1, 'y', 5.4, 3.0, W, [dict(c=4.8, w=.9, kind='door'), dict(c=7.5, w=.8, kind='door'), dict(c=10.9, w=.9, kind='door')])
        self.wall(1, 'x', 6.6, 0, 3.6, [dict(c=1.8, w=.8, kind='door')])
        self.wall(1, 'x', 6.6, 3.6, 5.4, [])
        self.wall(1, 'x', 8.4, 0, 3.6, [dict(c=1.8, w=.8, kind='door')])
        self.wall(1, 'x', 8.4, 3.6, 5.4, [])
        self.wall(1, 'y', 3.6, 6.6, 8.4, [])
        self.wall(1, 'y', 6.6, 0, 9.4, [dict(c=2.0, w=.9, kind='door'), dict(c=4.7, w=.85, kind='door'), dict(c=7.5, w=.9, kind='door')])
        self.wall(1, 'x', 3.7, 6.6, D, [])
        self.wall(1, 'x', 5.7, 6.6, D, [])
        self.wall(1, 'x', 9.4, 6.6, D, [])
        # дверные спецификации
        L0, L1 = LZ
        dd = self.doors
        def door(name, level, axis, pos, c, w, hinge, swing, key=None, rooms=None, mat=DOOR_WOOD):
            dd.append(dict(name=name, level=level, axis=axis, pos=pos, c=c, w=w, hinge=hinge, swing=swing, key=key, mat=mat))
        door('front', 0, 'y', 0, 2.1, 1.1, -1, 1, key='front')
        door('back', 0, 'y', D, 11.9, 1.0, 1, -1, key='back')
        door('primary', 0, 'x', 3.0, 7.5, .9, -1, -1)
        door('bed6', 0, 'y', 8.0, 1.5, .9, -1, 1, key='bed6')
        door('pbath', 0, 'y', 7.0, 4.1, .85, -1, 1)
        door('mbath', 0, 'x', 8.0, 6.2, .85, -1, -1)
        door('bed2', 1, 'y', 5.4, 4.8, .9, -1, -1, key='bed2')
        door('laundry', 1, 'y', 5.4, 7.5, .8, -1, -1)
        door('bed3', 1, 'y', 5.4, 10.9, .9, 1, -1, key='bed3')
        door('jj2', 1, 'x', 6.6, 1.8, .8, -1, 1)
        door('jj3', 1, 'x', 8.4, 1.8, .8, 1, -1)
        door('bed4', 1, 'y', 6.6, 2.0, .9, -1, 1, key='bed4')
        door('ubath', 1, 'y', 6.6, 4.7, .85, -1, 1)
        door('bed5', 1, 'y', 6.6, 7.5, .9, -1, 1, key='bed5')
        door('loftdeck', 1, 'y', D, 12.0, 1.0, -1, -1)
        self.stairs()
        self.exterior()

    # ---------- наружная часть ----------
    def exterior(self):
        B = self.b('ext')
        G = self.b('ground')
        # земля
        G.bounds(-60, -60, -0.6, 90, 70, -0.02, C(.07, .10, .06), M_GRASS)
        # дорога (Main Street) спереди
        G.bounds(-60, -16, -0.55, 90, -7.5, -0.015, C(.08, .08, .09), M_GRAVEL)
        G.bounds(-60, -7.5, -0.55, 90, -6.8, -0.01, C(.2, .2, .2), M_GRAVEL)   # бордюр
        # тротуар
        G.bounds(-60, -6.8, -0.55, 90, -4.8, -0.01, C(.25, .25, .24), M_GRAVEL)
        # дорожка к крыльцу
        G.bounds(0.9, -4.8, -0.55, 3.0, -2.4, 0.0, C(.28, .27, .25), M_GRAVEL)
        # парковка сзади (4 машины)
        G.bounds(-1, 14.8, -0.55, 24, 26, -0.01, C(.16, .16, .16), M_GRAVEL)
        # забор
        for x in [i * 0.5 for i in range(-20, 60)]:
            if -9 < x < 0 or True:
                pass
        # крыша
        pk = 8.2
        ang = math.degrees(math.atan2(pk - (LZ[1] + WH + 0.1), D / 2 + 0.6))
        slope_len = math.hypot(D / 2 + 0.6, pk - (LZ[1] + WH + 0.1))
        for side in (-1, 1):
            yc = D / 2 + side * (D / 4 + 0.35)
            B.box(W / 2, yc, (pk + LZ[1] + WH + 0.1) / 2 + 0.0, W + 1.0, slope_len, 0.18, C(.10, .10, .11), M_SHINGLE,
                  rot=(0, -side * ang, 0))
        # фронтоны
        for xx in (-0.35, W + 0.35 - 0.0):
            pass
        B.bounds(-0.3, 0, LZ[1] + WH + 0.1, 0.0, D, LZ[1] + WH + 0.5, C(.5, .5, .45), M_SIDING)
        B.bounds(W, 0, LZ[1] + WH + 0.1, W + 0.3, D, LZ[1] + WH + 0.5, C(.5, .5, .45), M_SIDING)
        # трубы
        B.bounds(10.0, 7.0, 6.0, 10.8, 7.8, 9.6, C(.35, .17, .12), M_SIDING)
        # крыльцо
        P = self.b('porch')
        P.bounds(-0.4, -2.4, -0.15, 8.2, 0.0, 0.1, C(.3, .24, .18), M_WOODFLOOR)
        for x in (-0.2, 3.2, 8.0):
            P.bounds(x - 0.1, -2.35, 0.1, x + 0.1, -2.15, 2.9, C(.62, .6, .55), M_PAINT)
        P.bounds(-0.4, -2.45, 2.9, 8.2, 0.0, 3.1, C(.58, .56, .5), M_PAINT)
        P.box(3.9, -1.3, 3.5, 9.0, 3.0, 0.15, C(.1, .1, .11), M_SHINGLE, rot=(0, 14, 0))
        for x in [i * 0.35 - 0.1 for i in range(0, 24)]:
            if not (1.0 < x < 3.3 + 0.0):
                P.bounds(x, -2.3, 0.1, x + 0.05, -2.25, 1.0, C(.62, .6, .55), M_PAINT)
        P.bounds(-0.4, -2.35, 1.0, 8.2, -2.2, 1.08, C(.62, .6, .55), M_PAINT)
        self.collide(-0.4, -2.45, 8.2, -2.2, 0, 3.0, 'rail')
        # ступени крыльца
        P.bounds(0.9, -3.4, -0.15, 3.0, -2.4, 0.0, C(.28, .27, .25), M_GRAVEL)
        P.bounds(1.0, -3.0, -0.15, 3.0, -2.4, 0.05, C(.3, .24, .18), M_WOODFLOOR)
        # задняя терраса (первый и второй этаж, общая крыша)
        T = self.b('deck')
        for lv in (0, 1):
            z = LZ[lv]
            T.bounds(8.9 if lv == 0 else 9.4, D, z - 0.15, W + 0.2, 14.6, z + 0.02, C(.28, .21, .15), M_WOODFLOOR)
        for x, z0, z1 in [(9.0, 0, 6.0), (W + 0.1, 0, 6.0), (9.0 + 0.0, 0, 6.0)]:
            T.bounds(x - 0.1, 14.45, 0, x + 0.1, 14.65, 5.9, C(.6, .58, .52), M_PAINT)
        T.bounds(8.9, D, 5.7, W + 0.2, 14.7, 5.9, C(.55, .53, .48), M_PAINT)
        T.box((9.0 + W) / 2, 13.2, 6.5, W - 8.6, 3.6, 0.15, C(.1, .1, .11), M_SHINGLE, rot=(0, 0, 0))
        for lv in (0, 1):
            z = LZ[lv]
            x_start = 8.9 if lv == 0 else 9.4
            for x in [x_start + i * 0.3 for i in range(int((W + 0.2 - x_start) / 0.3))]:
                T.bounds(x, 14.5, z, x + 0.04, 14.54, z + 0.95, C(.62, .6, .55), M_PAINT)
            T.bounds(x_start, 14.5, z + 0.95, W + 0.2, 14.58, z + 1.02, C(.62, .6, .55), M_PAINT)
            T.bounds(W + 0.15, D, z + 0.95, W + 0.2, 14.6, z + 1.02, C(.62, .6, .55), M_PAINT)
            self.collide(x_start, 14.45, W + 0.25, 14.6, z, z + 1.1, 'rail')
            self.collide(W + 0.12, D, W + 0.25, 14.6, z, z + 1.1, 'rail')
        self.collide(8.8, D, 8.95, 14.6, 0, 1.1, 'rail')
        self.collide(9.35, D, 9.45, 14.6, 3.0, 4.1, 'rail')
        # стол на террасе размещается в story
        # лестница с террасы во двор (на юг — вдоль западной стороны террасы)
        for i in range(7):
            T.bounds(8.9 - 0.6 - 0.0 - 0.0, 12.0 + 0.0, 0, 8.9, 12.0, 0, C(.2, .2, .2), M_WOOD) if False else None
        # (терраса без отдельной лестницы: спуск с западного края террасы)
        n = 5
        for i in range(n):
            z = 0.0 - 0.0
            T.bounds(8.2 - 0.0, 12.0 + i * 0.0, 0, 8.9, 14.5, 0, C(.2, .2, .2), M_WOOD) if False else None
        # ступени с террасы (юго-запад -> двор), высота террасы 0.02 — ступень условная 0.0
        # вход на террасу со двора со стороны запада
        T.bounds(8.9, D, -0.2, 9.0, 14.6, 0.02, C(.25, .2, .14), M_WOOD)

    def lamp_light(self, name, x, y, z, level, bounds, color=(1.0, .72, .45), power=1.0, radius=6.5, circuit='main'):
        self.lights.append(dict(name=name, pos=(x, y, z), color=color, power=power, radius=radius, bounds=bounds,
                                circuit=circuit, level=level))
