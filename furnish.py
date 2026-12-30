"""Меблировка, декор, свет, выключатели, контейнеры, укрытия."""
import math
import random
from meshbuilder import *
from house import C, LZ, W, D, WH, OAK, TRIM

WOOD_D = C(.28, .16, .09)
WOOD_M = C(.42, .27, .15)
WOOD_L = C(.55, .40, .24)
WHITE = C(.75, .74, .70)
FAB = [C(.28, .30, .34), C(.35, .22, .20), C(.24, .30, .26), C(.40, .36, .30), C(.30, .26, .36)]
rnd = random.Random(251)


def furnish(h):
    h.containers, h.hides, h.switches, h.props, h.decor_lights = [], [], [], [], []
    h.tv = []
    h.hideout_lookup = {}

    def box(cell, x0, y0, z0, x1, y1, z1, col, mat, solid=True, **kw):
        h.furn('r_' + cell, x0, y0, z0, x1, y1, z1, col, mat, solid, **kw)

    def deco(cell, x0, y0, z0, x1, y1, z1, col, mat, **kw):
        h.b('r_' + cell).bounds(x0, y0, z0, x1, y1, z1, col, mat, **kw)

    def L(room, name, x, y, z, style='ceiling', power=1.0, radius=6.5, bounds=None, circuit='main', color=(1.0, .72, .46)):
        r = next(r for r in h.rooms if r.name == room)
        z0 = LZ[r.level]
        bb = bounds or (r.x0 - 0.1, r.y0 - 0.1, z0 - 0.05, r.x1 + 0.1, r.y1 + 0.1, z0 + WH + 0.1)
        h.lamp_light(name, x, y, z, r.level, bb, color, power, radius, circuit)
        h.lights[-1]['style'] = style
        return h.lights[-1]

    def sw(room, lights, x, y, z, nx, ny):
        h.switches.append(dict(room=room, lights=lights, pos=(x, y, z), n=(nx, ny)))
        h.b('r_' + room).bounds(x - (0.015 if nx else 0.04), y - (0.015 if ny else 0.04), z - 0.06,
                                  x + (0.015 if nx else 0.04), y + (0.015 if ny else 0.04), z + 0.06, C(.8, .78, .7), M_PAINT)

    def picture(cell, x, y, z, face, w=0.6, hh=0.45, col=None):
        col = col or rnd.choice([C(.25, .3, .28), C(.35, .22, .18), C(.2, .2, .26), C(.4, .36, .26)])
        t = 0.03
        if face in ('+x', '-x'):
            s = 1 if face == '+x' else -1
            deco(cell, x - t / 2 * s - t / 2, y - w / 2, z - hh / 2, x + t / 2, y + w / 2, z + hh / 2, WOOD_D, M_WOOD)
            deco(cell, x + s * 0.02 - t / 2 + (0 if s > 0 else 0), y - w / 2 + .04, z - hh / 2 + .04, x + s * 0.025 + t / 2, y + w / 2 - .04, z + hh / 2 - .04, col, M_MATTE) if False else None
            deco(cell, x + (0.0 if s < 0 else 0.0) - (t if s < 0 else 0) + (t if s > 0 else 0) - (t if s > 0 else 0), y - w / 2 + .04, z - hh / 2 + .04,
                 x + (t * 1.05 if s > 0 else 0), y + w / 2 - .04, z + hh / 2 - .04, col, M_PAPER) if False else None
        else:
            s = 1 if face == '+y' else -1
            deco(cell, x - w / 2, y - t / 2, z - hh / 2, x + w / 2, y + t / 2, z + hh / 2, WOOD_D, M_WOOD)
            deco(cell, x - w / 2 + .04, y + s * t / 2 - (0.001 if s > 0 else -0.001) - (0 if s > 0 else 0.002), z - hh / 2 + .04,
                 x + w / 2 - .04, y + s * (t / 2 + 0.004), z + hh / 2 - .04, col, M_PAPER)

    def pic_x(cell, x, y, z, s, w=0.6, hh=0.45):
        col = rnd.choice([C(.25, .3, .28), C(.35, .22, .18), C(.2, .2, .26), C(.4, .36, .26)])
        deco(cell, x - 0.02, y - w / 2, z - hh / 2, x + 0.02, y + w / 2, z + hh / 2, WOOD_D, M_WOOD)
        deco(cell, x + s * 0.02, y - w / 2 + .04, z - hh / 2 + .04, x + s * 0.026, y + w / 2 - .04, z + hh / 2 - .04, col, M_PAPER) if s > 0 else \
            deco(cell, x - 0.026, y - w / 2 + .04, z - hh / 2 + .04, x - 0.02, y + w / 2 - .04, z + hh / 2 - .04, col, M_PAPER)

    def rug(cell, x0, y0, x1, y1, col, z=0.0):
        deco(cell, x0, y0, z + 0.003, x1, y1, z + 0.013, col, M_CARPET)

    def chair(cell, x, y, face=0, col=WOOD_M, z=0.0, solid=True):
        deco(cell, x - .2, y - .2, z + .42, x + .2, y + .2, z + .46, col, M_WOOD)
        for dx in (-.18, .18):
            for dy in (-.18, .18):
                deco(cell, x + dx - .02, y + dy - .02, z, x + dx + .02, y + dy + .02, z + .42, col, M_WOOD)
        bx = {0: (-.2, .18, .2, .22), 1: (-.2, -.22, .2, -.18), 2: (.18, -.2, .22, .2), 3: (-.22, -.2, -.18, .2)}[face]
        deco(cell, x + bx[0], y + bx[1], z + .46, x + bx[2], y + bx[3], z + .95, col, M_WOOD)
        if solid:
            h.collide(x - .2, y - .2, x + .2, y + .2, z, z + .5, 'furn')

    def table(cell, x0, y0, x1, y1, hgt=.76, col=WOOD_M, z=0.0):
        deco(cell, x0, y0, z + hgt - .05, x1, y1, z + hgt, col, M_WOOD)
        for (px, py) in ((x0 + .08, y0 + .08), (x1 - .08, y0 + .08), (x0 + .08, y1 - .08), (x1 - .08, y1 - .08)):
            deco(cell, px - .04, py - .04, z, px + .04, py + .04, z + hgt - .05, col, M_WOOD)
        h.collide(x0, y0, x1, y1, z, z + hgt, 'furn')

    def bed(cell, x0, y0, x1, y1, head='-x', col=None, z=0.0):
        """Кровать; head — сторона изголовья."""
        col = col or rnd.choice(FAB)
        deco(cell, x0, y0, z + .2, x1, y1, z + .45, WOOD_D, M_WOOD)
        deco(cell, x0 + .03, y0 + .03, z + .45, x1 - .03, y1 - .03, z + .68, C(.62, .6, .55), M_FABRIC)
        # одеяло
        if head in ('-x', '+x'):
            cut = (x1 - x0) * .65
            bx0, bx1 = (x0 + (x1 - x0) * .32, x1 - .02) if head == '-x' else (x0 + .02, x1 - (x1 - x0) * .32)
            deco(cell, bx0, y0 + .01, z + .5, bx1, y1 - .01, z + .72, col, M_FABRIC)
            px0, px1 = (x0 + .05, x0 + .5) if head == '-x' else (x1 - .5, x1 - .05)
            deco(cell, px0, y0 + .1, z + .68, px1, y0 + (y1 - y0) / 2 - .05, z + .8, C(.7, .68, .64), M_FABRIC)
            deco(cell, px0, y0 + (y1 - y0) / 2 + .05, z + .68, px1, y1 - .1, z + .8, C(.7, .68, .64), M_FABRIC)
            hx = x0 - .08 if head == '-x' else x1
            deco(cell, hx, y0 - .03, z + .2, hx + .08, y1 + .03, z + 1.2, WOOD_D, M_WOOD)
        else:
            by0, by1 = (y0 + (y1 - y0) * .32, y1 - .02) if head == '-y' else (y0 + .02, y1 - (y1 - y0) * .32)
            deco(cell, x0 + .01, by0, z + .5, x1 - .01, by1, z + .72, col, M_FABRIC)
            py0, py1 = (y0 + .05, y0 + .5) if head == '-y' else (y1 - .5, y1 - .05)
            deco(cell, x0 + .1, py0, z + .68, x0 + (x1 - x0) / 2 - .05, py1, z + .8, C(.7, .68, .64), M_FABRIC)
            deco(cell, x0 + (x1 - x0) / 2 + .05, py0, z + .68, x1 - .1, py1, z + .8, C(.7, .68, .64), M_FABRIC)
            hy = y0 - .08 if head == '-y' else y1
            deco(cell, x0 - .03, hy, z + .2, x1 + .03, hy + .08, z + 1.2, WOOD_D, M_WOOD)
        h.collide(x0 - .05, y0 - .05, x1 + .05, y1 + .05, z, z + .8, 'furn')
        # укрытие под кроватью
        return (x0, y0, x1, y1)

    def nightstand(cell, x, y, z=0.0, s=.22):
        deco(cell, x - s, y - s, z, x + s, y + s, z + .55, WOOD_M, M_WOOD)
        deco(cell, x - s - .01, y - s - .01, z + .55, x + s + .01, y + s + .01, z + .58, WOOD_D, M_WOOD)
        h.collide(x - s, y - s, x + s, y + s, z, z + .58, 'furn')

    def lamp_static(cell, x, y, z):
        deco(cell, x - .05, y - .05, z, x + .05, y + .05, z + .03, C(.2, .15, .1), M_METAL)
        deco(cell, x - .015, y - .015, z + .03, x + .015, y + .015, z + .25, C(.2, .15, .1), M_METAL)

    def wardrobe(cell, x0, y0, x1, y1, z=0.0, hide=None):
        deco(cell, x0, y0, z, x1, y1, z + 2.0, WOOD_M, M_WOOD)
        h.collide(x0, y0, x1, y1, z, z + 2.0, 'furn')

    def bookshelf(cell, x0, y0, x1, y1, z=0.0, face='+x', hgt=1.9):
        deco(cell, x0, y0, z, x1, y1, z + hgt, WOOD_D, M_WOOD)
        h.collide(x0, y0, x1, y1, z, z + hgt, 'furn')
        # книги
        if face in ('+x', '-x'):
            fx = x1 + .002 if face == '+x' else x0 - .002
            for s in range(5):
                zz = z + .15 + s * .36
                xs = fx if face == '+x' else fx - .02
                n = int((y1 - y0) / .05)
                for i in range(n):
                    if rnd.random() < .85:
                        bh = rnd.uniform(.18, .3)
                        deco(cell, min(x1 - .08 if face == '+x' else x0 - .0, fx), y0 + .03 + i * .05, zz, x1 + .003 if face == '+x' else x0 + .08, y0 + .03 + i * .05 + .04, zz + bh,
                             rnd.choice([C(.3, .1, .1), C(.1, .2, .25), C(.3, .25, .1), C(.15, .15, .15), C(.4, .35, .3)]), M_LEATHER)
        else:
            fy = y1 + .002 if face == '+y' else y0 - .002
            for s in range(5):
                zz = z + .15 + s * .36
                n = int((x1 - x0) / .05)
                for i in range(n):
                    if rnd.random() < .85:
                        bh = rnd.uniform(.18, .3)
                        deco(cell, x0 + .03 + i * .05, y1 - .08 if face == '+y' else y0 - .0, zz, x0 + .03 + i * .05 + .04, y1 + .003 if face == '+y' else y0 + .08, zz + bh,
                             rnd.choice([C(.3, .1, .1), C(.1, .2, .25), C(.3, .25, .1), C(.15, .15, .15), C(.4, .35, .3)]), M_LEATHER)

    def curtain(cell, x0, y0, x1, y1, z0, z1, col=C(.35, .28, .25)):
        deco(cell, x0, y0, z0, x1, y1, z1, col, M_FABRIC)

    def plant(cell, x, y, z=0.0):
        deco(cell, x - .12, y - .12, z, x + .12, y + .12, z + .25, C(.35, .18, .1), M_MATTE)
        h.b('r_' + cell).blob(x, y, z + .6, .3, C(.08, .22, .08), M_FOLIAGE, 6, 4)
        h.collide(x - .14, y - .14, x + .14, y + .14, z, z + .8, 'furn')

    def counter(cell, x0, y0, x1, y1, z=0.0, top=C(.28, .28, .26)):
        deco(cell, x0, y0, z, x1, y1, z + .86, WOOD_M, M_WOOD)
        deco(cell, x0 - .01, y0 - .01, z + .86, x1 + .01, y1 + .01, z + .9, top, M_TILE)
        h.collide(x0, y0, x1, y1, z, z + .9, 'furn')

    def toilet(cell, x, y, face, z=0.0):
        s = {'+y': (0, 1), '-y': (0, -1), '+x': (1, 0), '-x': (-1, 0)}[face]
        deco(cell, x - .19, y - .19, z, x + .19, y + .19, z + .38, WHITE, M_PAINT)
        bx, by = x - s[0] * .22, y - s[1] * .22
        deco(cell, bx - .18 if s[0] == 0 else bx - .08, by - .08 if s[0] == 0 else by - .18, z + .38, bx + .18 if s[0] == 0 else bx + .08, by + .08 if s[0] == 0 else by + .18, z + .85, WHITE, M_PAINT)
        h.collide(x - .25, y - .25, x + .25, y + .25, z, z + .9, 'furn')

    def tub(cell, x0, y0, x1, y1, z=0.0):
        deco(cell, x0, y0, z, x1, y1, z + .55, WHITE, M_PAINT)
        deco(cell, x0 + .06, y0 + .06, z + .55, x1 - .06, y1 - .06, z + .56, C(.2, .22, .24), M_MATTE)
        h.collide(x0, y0, x1, y1, z, z + .6, 'furn')

    def vanity(cell, x0, y0, x1, y1, z=0.0):
        deco(cell, x0, y0, z, x1, y1, z + .82, WOOD_M, M_WOOD)
        deco(cell, x0 - .01, y0 - .01, z + .82, x1 + .01, y1 + .01, z + .86, C(.7, .7, .68), M_TILE)
        h.collide(x0, y0, x1, y1, z, z + .86, 'furn')

    def mirror(cell, x, y, z, face, w=.5, hh=.7):
        if face in ('+x', '-x'):
            s = 1 if face == '+x' else -1
            deco(cell, x if s > 0 else x - .02, y - w / 2, z - hh / 2, x + .02 if s > 0 else x, y + w / 2, z + hh / 2, WOOD_D, M_WOOD)
            deco(cell, x + (.02 if s > 0 else -.025), y - w / 2 + .03, z - hh / 2 + .03, x + (.025 if s > 0 else -.02), y + w / 2 - .03, z + hh / 2 - .03, C(.2, .24, .27), M_METAL)
        else:
            s = 1 if face == '+y' else -1
            deco(cell, x - w / 2, y if s > 0 else y - .02, z - hh / 2, x + w / 2, y + .02 if s > 0 else y, z + hh / 2, WOOD_D, M_WOOD)
            deco(cell, x - w / 2 + .03, y + (.02 if s > 0 else -.025), z - hh / 2 + .03, x + w / 2 - .03, y + (.025 if s > 0 else -.02), z + hh / 2 - .03, C(.2, .24, .27), M_METAL)

    def container(cid, room, x, y, z, face, w, hgt, kind='drawer', depth=.4, col=WOOD_L, contents=None, locked=None, title='Ящик'):
        """Динамический ящик/шкафчик. face: куда смотрит фасад (направление к игроку) '+x','-x','+y','-y'."""
        heading = {'+y': 180, '-y': 0, '+x': 90, '-x': -90}[face]
        h.containers.append(dict(id=cid, room=room, pos=(x, y, z), h=heading, w=w, hgt=hgt, kind=kind, depth=depth,
                                 col=col, contents=contents or [], locked=locked, title=title, face=face))

    def hide_spot(hid, room, pos, view_h, kind, title, enter_pos=None):
        h.hides.append(dict(id=hid, room=room, pos=pos, h=view_h, kind=kind, title=title, enter=enter_pos or pos))

    def prop(kind, x, y, z, **kw):
        h.props.append(dict(kind=kind, pos=(x, y, z), **kw))

    # ======================= ПРИХОЖАЯ =======================
    cell = 'foyer'
    rug(cell, 1.35, 0.9, 2.85, 6.9, C(.35, .12, .12))
    table(cell, 2.55, 4.4, 2.95, 5.9, .8, WOOD_D)
    container('foyer_console', 'foyer', 2.55, 5.15, .55, '-x', .6, .12, 'drawer', col=WOOD_L, title='Ящик консоли')
    mirror(cell, 2.97, 5.15, 1.7, '-x', .7, .9)
    pic_x(cell, 0.17, 6.5, 1.7, 1, .6, .5)
    pic_x(cell, 0.17, 7.4, 1.7, 1, .5, .6)
    # вешалка
    deco(cell, 2.75, .3, 0, 2.85, .4, 1.75, WOOD_D, M_WOOD)
    h.collide(2.7, .25, 2.9, .45, 0, 1.8, 'furn')
    # скамья
    deco(cell, 0.15, 5.7, 0, 0.55, 7.0, .45, WOOD_M, M_WOOD)
    h.collide(0.15, 5.7, 0.55, 7.0, 0, .45, 'furn')
    L('foyer', 'L_foyer', 1.9, 2.6, 2.55, power=1.0, radius=7.5, bounds=(-.1, -.1, -.1, 3.1, 8.1, 2.8))
    L('foyer', 'L_hall', 1.5, 6.4, 2.55, power=.9, radius=5.0, bounds=(-.1, -.1, -.1, 3.1, 8.1, 2.8))
    sw('foyer', ['L_foyer', 'L_hall'], 2.9, .25, 1.3, 0, 1)
    sw('foyer', ['L_foyer', 'L_hall'], 2.92, 7.2, 1.3, -1, 0)
    # ======================= ГОСТИНАЯ =======================
    cell = 'great'
    rug(cell, 3.8, 1.2, 7.4, 4.3, C(.28, .22, .25))
    # секционный диван (Г-образный), лицом на север
    deco(cell, 3.55, 0.7, 0, 7.2, 1.55, .42, FAB[0], M_FABRIC)
    deco(cell, 3.55, 0.45, 0, 7.2, 0.72, .95, FAB[0], M_FABRIC)
    deco(cell, 3.55, 0.7, .42, 7.2, 1.55, .5, C(.2, .22, .26), M_FABRIC)
    deco(cell, 3.55, 1.55, 0, 4.35, 3.0, .42, FAB[0], M_FABRIC)
    deco(cell, 3.3, 1.5, 0, 3.55, 3.0, .95, FAB[0], M_FABRIC)
    for xx in (4.0, 5.0, 6.0):
        deco(cell, xx, 0.78, .42, xx + .9, 1.5, .62, C(.3, .32, .36), M_FABRIC)
    h.collide(3.3, 0.45, 7.2, 1.55, 0, .95, 'furn')
    h.collide(3.3, 1.55, 4.35, 3.0, 0, .95, 'furn')
    # ТВ на северной стене
    deco(cell, 4.5, 5.0, 0, 6.5, 5.35, .5, WOOD_D, M_WOOD)
    h.collide(4.5, 5.0, 6.5, 5.35, 0, .5, 'furn')
    deco(cell, 4.9, 5.28, .6, 6.1, 5.33, 1.3, C(.02, .02, .02), M_RUBBER)
    h.tv.append(dict(room='great', pos=(5.5, 5.265, .95), size=(1.1, .65)))
    # журнальный столик
    table(cell, 4.9, 3.0, 6.3, 3.8, .45, WOOD_D)
    # кресло
    deco(cell, 6.85, 3.5, 0, 7.75, 4.4, .42, FAB[1], M_FABRIC)
    deco(cell, 7.55, 3.5, 0, 7.8, 4.4, .95, FAB[1], M_FABRIC)
    h.collide(6.85, 3.5, 7.8, 4.4, 0, .95, 'furn')
    bookshelf(cell, 3.1, 4.5, 3.4, 5.35, face='+x')
    lamp_static(cell, 7.55, 4.95, 0)
    deco(cell, 7.5, 4.9, .25, 7.6, 5.0, 1.45, C(.2, .15, .1), M_METAL)
    deco(cell, 7.4, 4.8, 1.45, 7.7, 5.1, 1.7, C(.6, .5, .35), M_FABRIC)
    h.collide(7.4, 4.8, 7.7, 5.1, 0, 1.7, 'furn')
    L('great', 'L_great', 5.5, 2.7, 2.5, power=1.0, radius=8.0, bounds=(3.0, -.1, -.1, 8.1, 5.5, 2.8))
    L('great', 'lamp_great', 7.55, 4.95, 1.55, style='floor', power=.7, radius=4.0, bounds=(3.0, 2.0, -.1, 8.1, 5.5, 2.8), color=(1.0, .65, .35))
    sw('great', ['L_great'], 3.07, 1.1, 1.3, 1, 0)
    pic_x(cell, 3.07, 3.6, 1.8, 1, .8, .55)
    # часы на стене (подсказка с цифрой)
    deco(cell, 7.9, 4.0, 1.9, 7.98, 4.4, 2.3, WOOD_D, M_WOOD)
    curtain(cell, 4.0, 0.05, 4.2, 0.16, .6, 2.4)
    curtain(cell, 4.9, 0.05, 5.1, 0.16, .6, 2.4)
    curtain(cell, 5.9, 0.05, 6.1, 0.16, .6, 2.4)
    curtain(cell, 6.9, 0.05, 7.1, 0.16, .6, 2.4)
    # ======================= СТОЛОВАЯ =======================
    cell = 'dining'
    rug(cell, 8.6, 1.0, 13.0, 4.2, C(.25, .18, .15))
    table(cell, 9.0, 1.8, 12.9, 3.2, .76, WOOD_D)
    for i in range(5):
        chair(cell, 9.35 + i * .8, 1.45, 1)
        chair(cell, 9.35 + i * .8, 3.55, 0)
    chair(cell, 8.65, 2.5, 3)
    chair(cell, 13.2, 2.5, 2) if False else None
    deco(cell, 12.95, 2.0, .0, 13.0, 3.0, .01, WOOD_D, M_WOOD)
    # сервант
    deco(cell, 12.7, 3.8, 0, 13.3, 5.2, .95, WOOD_D, M_WOOD)
    h.collide(12.7, 3.8, 13.3, 5.2, 0, .95, 'furn')
    container('sideboard', 'dining', 12.7, 4.5, .55, '-x', .9, .25, 'drawer', col=WOOD_L, title='Ящик серванта')
    pic_x(cell, 13.3, 4.5, 1.8, -1, .7, .5)
    L('dining', 'L_dining', 10.9, 2.5, 2.5, power=1.0, radius=7.0, bounds=(8.0, -.1, -.1, W + .1, 5.5, 2.8))
    sw('dining', ['L_dining'], 8.07, 4.6, 1.3, 1, 0)
    for x in (9.5, 11.8):
        curtain(cell, x - .75, 0.05, x - .55, 0.17, .6, 2.4, C(.4, .3, .25))
        curtain(cell, x + .55, 0.05, x + .75, 0.17, .6, 2.4, C(.4, .3, .25))
    # ======================= КУХНЯ =======================
    cell = 'kitchen'
    counter(cell, 12.7, 5.6, 13.4, 10.9)
    counter(cell, 9.0, 11.0, 12.5, 11.4) if False else None
    counter(cell, 9.15, 11.0, 11.0, 11.4)
    # холодильник
    deco(cell, 8.15, 10.5, 0, 9.1, 11.4, 1.85, C(.62, .62, .6), M_METAL)
    h.collide(8.15, 10.5, 9.1, 11.4, 0, 1.85, 'furn')
    L('kitchen', 'hum_fridge', 8.6, 10.4, 1.0, style='none', power=0, radius=1, circuit='none')
    # плита
    deco(cell, 11.1, 10.9, 0, 11.9 - 0.0, 11.4, .9, C(.55, .55, .55), M_METAL)
    h.collide(11.1, 10.9, 11.7, 11.4, 0, .9, 'furn')
    # остров
    deco(cell, 10.0, 7.3, 0, 12.0, 8.5, .9, WOOD_M, M_WOOD)
    deco(cell, 9.95, 7.25, .9, 12.05, 8.55, .94, C(.25, .25, .23), M_TILE)
    h.collide(10.0, 7.3, 12.0, 8.5, 0, .94, 'furn')
    for x in (10.5, 11.0, 11.5):
        deco(cell, x - .15, 8.7, 0, x + .15, 9.0, .7, WOOD_D, M_WOOD)
        h.collide(x - .15, 8.7, x + .15, 9.0, 0, .7, 'furn')
    container('kitchen_drawer', 'kitchen', 12.7, 7.0, .75, '-x', .6, .14, 'drawer', col=WOOD_L, title='Ящик с мелочами')
    container('kitchen_cab', 'kitchen', 12.7, 9.5, .45, '-x', .7, .7, 'hinged', col=WOOD_L, title='Шкафчик')
    container('island_drawer', 'kitchen', 10.99, 7.3, .6, '-y', .7, .16, 'drawer', col=WOOD_L, title='Ящик острова')
    L('kitchen', 'L_kitchen', 10.8, 8.4, 2.55, power=1.0, radius=8.0, bounds=(8.0, 5.3, -.1, W + .1, D + .1, 2.8))
    sw('kitchen', ['L_kitchen'], 8.07, 5.7, 1.3, 1, 0)
    # ======================= ГЛАВНАЯ СПАЛЬНЯ =======================
    cell = 'primary'
    rug(cell, 3.6, 8.2, 7.4, 11.0, C(.3, .2, .2))
    bed(cell, 4.8, 9.2, 6.5, 11.3, head='+y', col=FAB[2])
    nightstand(cell, 4.45, 11.2); nightstand(cell, 6.85, 11.2)
    container('primary_night', 'primary', 4.45, 10.97, .35, '-y', .35, .15, 'drawer', col=WOOD_L, title='Тумбочка')
    wardrobe(cell, 7.4, 8.2, 7.95, 9.9)
    hide_spot('hide_primary_ward', 'primary', (7.0, 9.05, 1.0), 90, 'closet', 'Спрятаться в шкафу', enter_pos=(7.65, 9.05, 0.0))
    deco(cell, 3.1, 8.6, 0, 3.6, 10.0, .9, WOOD_M, M_WOOD)
    h.collide(3.1, 8.6, 3.6, 10.0, 0, .9, 'furn')
    mirror(cell, 3.1 + .01, 9.3, 1.55, '+x', .6, .8)
    for x in (4.6, 6.5):
        curtain(cell, x - .75, D - .17, x - .55, D - .05, .7, 2.4, C(.3, .25, .3))
        curtain(cell, x + .55, D - .17, x + .75, D - .05, .7, 2.4, C(.3, .25, .3))
    L('primary', 'L_primary', 5.5, 9.2, 2.55, power=1.0, radius=7.0)
    L('primary', 'lamp_pn1', 4.45, 11.2, .95, style='lamp', power=.45, radius=3.2)
    sw('primary', ['L_primary'], 3.07, 7.15, 1.3, 1, 0)
    # ванные
    cell = 'pbath'
    toilet(cell, 3.45, 5.75, '+y'); vanity(cell, 4.5, 5.45, 5.15, 6.4)
    tub(cell, 3.1, 6.3, 3.9, 6.95) if False else None
    mirror(cell, 4.8, 5.43, 1.55, '+y', .6, .7)
    L('pbath', 'L_pbath', 4.1, 6.2, 2.5, power=.8, radius=4.0)
    sw('pbath', ['L_pbath'], 3.95, 6.93, 1.3, 0, -1)
    container('pbath_cab', 'pbath', 4.82, 5.45, 1.55, '+y', .4, .5, 'hinged', depth=.15, col=WOOD_L, title='Шкафчик в ванной')
    cell = 'mbath'
    tub(cell, 5.25, 5.45, 7.05, 6.2); toilet(cell, 7.6, 5.75, '-x'); vanity(cell, 5.3, 6.55, 6.2, 6.95)
    mirror(cell, 5.75, 6.97, 1.55, '-y', .6, .7)
    L('mbath', 'L_mbath', 6.6, 6.3, 2.5, power=.8, radius=4.0)
    sw('mbath', ['L_mbath'], 7.93, 6.6, 1.3, -1, 0)
    # ======================= СПАЛЬНЯ 6 / КАБИНЕТ =======================
    cell = 'bed6'
    table(cell, 0.2, 10.75, 1.8, 11.35, .75, WOOD_D)
    chair(cell, 1.0, 10.3, 1, col=WOOD_D)
    container('desk_drawer', 'bed6', 1.0, 10.74, .6, '-y', .7, .14, 'drawer', col=WOOD_L, title='Ящик стола', locked='code')
    bookshelf(cell, 0.15, 8.15, 0.45, 9.0, face='+x')
    bed(cell, 2.0, 8.7, 2.9, 10.5, head='+x', col=FAB[3])
    L('bed6', 'L_bed6', 1.5, 9.8, 2.55, power=.9, radius=6.0)
    L('bed6', 'lamp_desk', 0.5, 11.15, 1.05, style='lamp', power=.5, radius=3.0)
    sw('bed6', ['L_bed6'], 0.9, 8.07, 1.3, 0, 1)
    pic_x(cell, 0.17, 10.8, 1.6, 1, .5, .7)
    # ======================= ЭТАЖ 2 =======================
    Z = LZ[1]
    cell = 'landing'
    deco(cell, 1.6, 0.2, Z, 2.8, 0.75, Z + .45, WOOD_M, M_WOOD); h.collide(1.6, .2, 2.8, .75, Z, Z + .45, 'furn')
    table(cell, 2.3, 4.2, 2.9, 5.0, .75, WOOD_D, z=Z)
    L('landing', 'L_landing', 2.0, 2.6, Z + 2.5, power=.8, radius=6.0, circuit='up')
    sw('landing', ['L_landing'], 2.93, 5.2, Z + 1.3, -1, 0)
    pic_x(cell, 2.97, 2.5, Z + 1.7, -1, .7, .5)
    cell = 'hall2'
    rug(cell, 3.2, 5.7, 13.0, 6.3, C(.3, .12, .12), z=Z)
    L('hall2', 'L_hall2', 6.0, 6.0, Z + 2.55, power=.9, radius=7.0, circuit='up', bounds=(-.1, 5.3, Z - .1, W + .1, 6.7, Z + 2.8))
    L('hall2', 'L_hall2b', 11.5, 6.0, Z + 2.55, power=.7, radius=5.0, circuit='up', bounds=(5, 5.3, Z - .1, W + .1, 6.7, Z + 2.8))
    sw('hall2', ['L_hall2', 'L_hall2b'], 3.1, 5.55, Z + 1.3, 1, 0)
    pic_x(cell, 0.17, 6.0, Z + 1.7, 1, .5, .6) if False else None
    # спальня 2
    cell = 'bed2'
    rug(cell, 3.5, 1.2, 6.2, 4.5, C(.25, .22, .3), z=Z)
    bed(cell, 3.1, 2.3, 5.1, 3.9, head='-x', col=FAB[1], z=Z)
    nightstand(cell, 3.3, 1.9, z=Z); nightstand(cell, 3.3, 4.3, z=Z)
    container('bed2_night', 'bed2', 3.52, 1.9, Z + .35, '+x', .35, .15, 'drawer', col=WOOD_L, title='Тумбочка')
    deco(cell, 6.1, 3.0, Z, 6.55, 4.6, Z + 1.0, WOOD_M, M_WOOD); h.collide(6.1, 3.0, 6.55, 4.6, Z, Z + 1.0, 'furn')
    container('bed2_dresser', 'bed2', 6.1, 3.8, Z + .6, '-x', .9, .18, 'drawer', col=WOOD_L, title='Комод')
    wardrobe(cell, 3.1, 4.55, 3.7, 5.3, z=Z)
    hide_spot('hide_bed2', 'bed2', (4.1, 3.1, Z + .1), 0, 'bed', 'Спрятаться под кроватью', enter_pos=(4.3, 3.1, Z))
    L('bed2', 'L_bed2', 4.8, 2.7, Z + 2.55, power=.9, radius=6.0, circuit='up')
    L('bed2', 'lamp_b2', 3.3, 4.3, Z + .95, style='lamp', power=.45, radius=3.0, circuit='up')
    sw('bed2', ['L_bed2'], 4.2, 5.33, Z + 1.3, 0, -1)
    # J&J
    cell = 'jj'
    toilet(cell, 6.95, .5, '+y') if False else toilet(cell, 7.0, 0.5, '+y'); vanity(cell, 7.7, 0.15, 8.35, 1.2)
    tub(cell, 6.7, 2.7, 8.35, 3.55) if False else None
    for dz in (0,):
        pass
    deco(cell, 6.7, 2.7, Z, 8.35, 3.55, Z + .55, WHITE, M_PAINT); deco(cell, 6.76, 2.76, Z + .55, 8.29, 3.49, Z + .56, C(.2, .22, .24), M_MATTE)
    h.collide(6.7, 2.7, 8.35, 3.55, Z, Z + .6, 'furn')
    L('jj', 'L_jj', 7.5, 1.8, Z + 2.5, power=.8, radius=4.0, circuit='up')
    sw('jj', ['L_jj'], 6.72, 2.4, Z + 1.3, 1, 0)
    container('jj_cab', 'jj', 7.9, 0.17, Z + 1.5, '+y', .4, .5, 'hinged', depth=.15, col=WOOD_L, title='Шкафчик')
    # прачечная
    cell = 'laundry'
    deco(cell, 6.7, 3.7, Z, 7.3, 4.4, Z + .9, WHITE, M_PAINT); deco(cell, 6.7, 4.4, Z, 7.3, 5.1, Z + .9, WHITE, M_PAINT)
    h.collide(6.7, 3.7, 7.3, 5.1, Z, Z + .9, 'furn')
    deco(cell, 7.9, 3.7, Z, 8.35, 4.3, Z + 1.0, C(.4, .3, .2), M_WOOD) if False else None
    deco(cell, 7.9, 4.5, Z + 1.1, 8.38, 5.3, Z + 1.18, WOOD_M, M_WOOD)
    L('laundry', 'L_laundry', 7.5, 4.5, Z + 2.5, power=.7, radius=3.5, circuit='up')
    sw('laundry', ['L_laundry'], 7.2, 5.33, Z + 1.3, 0, -1)
    # спальня 3
    cell = 'bed3'
    rug(cell, 9.2, 1.0, 12.6, 4.3, C(.22, .26, .22), z=Z)
    bed(cell, 8.55, 2.8, 10.6, 4.4, head='-x', col=FAB[2], z=Z)
    nightstand(cell, 8.75, 2.4, z=Z); nightstand(cell, 8.75, 4.85, z=Z) if False else nightstand(cell, 8.75, 4.8, z=Z)
    deco(cell, 11.4, 4.9, Z, 12.9, 5.35, Z + .95, WOOD_M, M_WOOD); h.collide(11.4, 4.9, 12.9, 5.35, Z, Z + .95, 'furn')
    container('bed3_dresser', 'bed3', 12.15, 4.9, Z + .6, '-y', .9, .18, 'drawer', col=WOOD_L, title='Комод', depth=.45)
    table(cell, 12.6, 0.15, 13.4, 0.9, .75, WOOD_D, z=Z)
    chair(cell, 12.2, .6, 2, z=Z) if False else None
    wardrobe(cell, 12.9, 3.0, 13.4, 4.4, z=Z)
    hide_spot('hide_bed3', 'bed3', (9.4, 3.6, Z + .1), 0, 'bed', 'Спрятаться под кроватью', enter_pos=(9.7, 3.6, Z))
    L('bed3', 'L_bed3', 11.0, 2.7, Z + 2.55, power=.9, radius=6.5, circuit='up')
    L('bed3', 'lamp_b3', 8.75, 2.4, Z + .95, style='lamp', power=.45, radius=3.0, circuit='up')
    sw('bed3', ['L_bed3'], 10.2, 5.33, Z + 1.3, 0, -1)
    # спальня 4
    cell = 'bed4'
    bed(cell, 2.1, 8.4, 3.6, 10.4, head='+x', col=FAB[4], z=Z)
    wardrobe(cell, 0.15, 6.75, 1.4, 7.25, z=Z)
    hide_spot('hide_bed4_ward', 'bed4', (0.8, 7.0, Z + 1.0), 0, 'closet', 'Спрятаться в шкафу', enter_pos=(0.8, 7.6, Z))
    nightstand(cell, 3.4, 8.0, z=Z) if False else None
    deco(cell, 0.15, 10.6, Z, 1.2, 11.4, Z + .9, WOOD_M, M_WOOD); h.collide(.15, 10.6, 1.2, 11.4, Z, Z + .9, 'furn')
    container('bed4_dresser', 'bed4', 0.7, 10.6, Z + .6, '-y', .8, .18, 'drawer', col=WOOD_L, title='Комод')
    L('bed4', 'L_bed4', 1.9, 9.0, Z + 2.55, power=.9, radius=6.0, circuit='up')
    sw('bed4', ['L_bed4'], 2.6, 6.67, Z + 1.3, 0, 1)
    # ванная наверху
    cell = 'ubath'
    deco(cell, 3.8, 10.4, Z, 5.6, 11.4, Z + .55, WHITE, M_PAINT); deco(cell, 3.86, 10.46, Z + .55, 5.54, 11.34, Z + .56, C(.2, .22, .24), M_MATTE)
    h.collide(3.8, 10.4, 5.6, 11.4, Z, Z + .6, 'furn')
    toilet(cell, 4.0, 7.5, '+x'); vanity(cell, 5.2, 8.2, 5.65, 9.4)
    L('ubath', 'L_ubath', 4.7, 8.8, Z + 2.5, power=.8, radius=4.5, circuit='up')
    sw('ubath', ['L_ubath'], 3.78, 6.9, Z + 1.3, 1, 0) if False else sw('ubath', ['L_ubath'], 4.1, 6.67, Z + 1.3, 0, 1)
    # спальня 5
    cell = 'bed5'
    rug(cell, 6.2, 7.3, 9.0, 10.0, C(.3, .2, .28), z=Z)
    bed(cell, 6.8, 9.5, 8.3, 11.4, head='+y', col=FAB[0], z=Z)
    nightstand(cell, 6.45, 11.2, z=Z); nightstand(cell, 8.65, 11.2, z=Z)
    container('bed5_night', 'bed5', 8.65, 10.97, Z + .35, '-y', .35, .15, 'drawer', col=WOOD_L, title='Тумбочка')
    deco(cell, 8.7, 7.0, Z, 9.35, 8.7, Z + 1.0, WOOD_M, M_WOOD); h.collide(8.7, 7.0, 9.35, 8.7, Z, Z + 1.0, 'furn')
    container('bed5_dresser', 'bed5', 8.7, 7.9, Z + .6, '-x', .9, .18, 'drawer', col=WOOD_L, title='Комод', depth=.5)
    wardrobe(cell, 5.8, 8.8, 6.3, 10.0, z=Z)
    hide_spot('hide_bed5_ward', 'bed5', (6.9, 9.4, Z + 1.0), 90, 'closet', 'Спрятаться в шкафу', enter_pos=(6.7, 9.4, Z))
    L('bed5', 'L_bed5', 7.5, 8.8, Z + 2.55, power=.9, radius=6.0, circuit='up')
    L('bed5', 'lamp_b5', 6.45, 11.2, Z + .95, style='lamp', power=.45, radius=3.0, circuit='up')
    sw('bed5', ['L_bed5'], 7.0, 6.67, Z + 1.3, 0, 1)
    # лофт
    cell = 'loft'
    rug(cell, 10.0, 7.4, 13.0, 10.3, C(.2, .24, .3), z=Z)
    deco(cell, 10.3, 10.6, Z, 13.1, 11.4, Z + .45, FAB[0], M_FABRIC); deco(cell, 10.3, 11.2, Z, 13.1, 11.45, Z + .9, FAB[0], M_FABRIC)
    h.collide(10.3, 10.6, 13.1, 11.45, Z, Z + .9, 'furn')
    deco(cell, 12.0, 6.7, Z, 13.3, 7.1, Z + .5, WOOD_D, M_WOOD); h.collide(12, 6.7, 13.3, 7.1, Z, Z + .5, 'furn')
    deco(cell, 12.4, 6.95, Z + .6, 13.2, 7.0, Z + 1.2, C(.02, .02, .02), M_RUBBER)
    h.tv.append(dict(room='loft', pos=(12.8, 7.04, Z + .9), size=(.8, .5), face='+y'))
    bookshelf(cell, 13.05, 8.0, 13.4, 9.3, z=Z, face='-x') if False else None
    table(cell, 10.6, 8.2, 11.6, 9.0, .45, WOOD_D, z=Z)
    deco(cell, 9.6, 8.0, Z, 9.9, 9.2, Z + .9, WOOD_M, M_WOOD) if False else None
    L('loft', 'L_loft', 11.5, 9.0, Z + 2.55, power=1.0, radius=7.0, circuit='up', bounds=(9.3, 6.5, Z - .1, W + .1, D + .1, Z + 2.8))
    sw('loft', ['L_loft'], 9.47, 7.3, Z + 1.3, 1, 0)
    h.hideout_lookup = {hs['id']: hs for hs in h.hides}
    # стол на террасе (для предохранителя)
    T = h.b('deck')
    T.bounds(9.4, 12.4, 0, 10.6, 13.2, .72, WOOD_D, M_WOOD)
    h.collide(9.4, 12.4, 10.6, 13.2, 0, .72, 'furn')
    for (cx, cy) in ((9.8, 13.6), (10.4, 13.7)):
        pass
    # электрощиток (на западной стене террасы) — задаётся в story
    # деревья, соседние дома, забор
    ext = h.b('trees')
    random.seed(7)
    spots = [(-5, -5), (16, -4), (-8, 6), (18, 8), (-6, 18), (20, 18), (4, 20), (14, 22), (-12, -2), (26, 3), (24, 14), (-3, 26)]
    for (tx, ty) in spots:
        hgt = rnd.uniform(5, 8)
        ext.cyl(tx, ty, -0.1, .28, hgt * .55, C(.18, .12, .08), M_BARK, 7)
        for k in range(5):
            ext.blob(tx + rnd.uniform(-1.4, 1.4), ty + rnd.uniform(-1.4, 1.4), hgt * .55 + rnd.uniform(0, hgt * .45),
                     rnd.uniform(1.3, 2.2), C(.06, .17, .07), M_FOLIAGE, 7, 4)
        h.collide(tx - .3, ty - .3, tx + .3, ty + .3, 0, 8, 'tree')
    # дома соседей (силуэты)
    nb = h.b('neighbors')
    for (nx, ny, nw, nd, nhh) in [(-22, 1, 11, 9, 8), (22, 1, 10, 9, 8), (-4, 38, 12, 10, 8), (-30, -24, 14, 10, 9), (6, -28, 14, 10, 9)]:
        nb.bounds(nx, ny, -0.1, nx + nw, ny + nd, nhh, C(.22, .2, .19), M_SIDING)
        nb.bounds(nx - .6, ny - .6, nhh, nx + nw + .6, ny + nd + .6, nhh + .8, C(.07, .07, .08), M_SHINGLE)
        for i in range(3):
            lit = rnd.random() < .3
            nb.bounds(nx + 1 + i * 3, ny - .02, 1.2, nx + 2.2 + i * 3, ny + .02, 2.4, (.9, .65, .3) if lit else (.04, .05, .07), M_EMISSIVE if lit else M_GLASS)
    # уличный фонарь
    s = h.b('lamppost')
    s.bounds(6.0, -5.0, 0, 6.15, -4.85, 5.0, C(.1, .1, .1), M_METAL)
    s.bounds(5.7, -5.1, 5.0, 6.5, -4.7, 5.15, C(.1, .1, .1), M_METAL)
    h.lamppost = (6.1, -4.9, 4.9)
    # забор вдоль участка
    f = h.b('fence')
    for x in [i * 0.6 for i in range(-20, 52)]:
        f.bounds(x, 26.0, 0, x + .45, 26.06, 1.6, C(.3, .28, .25), M_WOOD)
        f.bounds(x, 15.0 - 15.0 + 22.0 * 0 + 0.0, 0, x, 0, 0, C(0, 0, 0), M_WOOD) if False else None
    h.collide(-14, 25.9, 33, 26.2, 0, 2, 'fence')
    h.collide(-14.2, -4.0, -13.9, 26.2, 0, 2, 'fence')
    h.collide(32.8, -4.0, 33.1, 26.2, 0, 2, 'fence')
    h.collide(-14, -4.3, 33, -4.0, 0, 2, 'fence') if False else None
