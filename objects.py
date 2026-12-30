"""Интерактивные объекты: двери, ящики, свет, выключатели, укрытия, заметки."""
import math
import random
from panda3d.core import Vec3, NodePath, Point3
from meshbuilder import *


def ray_aabb(o, d, bmin, bmax):
    tmin, tmax = 0.0, 1e9
    for i in range(3):
        if abs(d[i]) < 1e-9:
            if o[i] < bmin[i] or o[i] > bmax[i]:
                return None
        else:
            t1, t2 = (bmin[i] - o[i]) / d[i], (bmax[i] - o[i]) / d[i]
            if t1 > t2:
                t1, t2 = t2, t1
            tmin, tmax = max(tmin, t1), min(tmax, t2)
            if tmin > tmax:
                return None
    return tmin


class Inter:
    """Базовый интерактивный объект: AABB для луча взгляда."""
    reach = 2.3

    def __init__(self, g, pos, half, prompt='Использовать', nid=None):
        self.g = g
        self.pos = Vec3(*pos)
        self.half = Vec3(*half)
        self.prompt = prompt
        self.enabled = True
        self.nid = nid
        g.inters.append(self)
        if nid:
            g.by_id[nid] = self

    def bounds(self):
        return (self.pos - self.half, self.pos + self.half)

    def label(self, g):
        return self.prompt

    def use(self, g, who=None):
        pass

    def set_state(self, st):
        pass

    def get_state(self):
        return None


class Callback(Inter):
    def __init__(self, g, pos, half, prompt, fn, nid=None, once=False, cond=None, hold_label=None):
        super().__init__(g, pos, half, prompt, nid)
        self.fn, self.once, self.cond = fn, once, cond
        self.used = False

    def label(self, g):
        if self.cond and not self.cond():
            return None
        return self.prompt if not callable(self.prompt) else self.prompt()

    def use(self, g, who=None):
        if self.cond and not self.cond():
            return
        self.fn()
        if self.once:
            self.enabled = False


class Door(Inter):
    LEAF_H = 2.05

    def __init__(self, g, spec):
        self.spec = spec
        self.name = spec['name']
        axis, pos, c, w = spec['axis'], spec['pos'], spec['c'], spec['w']
        hinge, swing = spec['hinge'], spec['swing']
        self.z0 = g.LZ[spec['level']]
        self.axis, self.w, self.hinge, self.swing = axis, w, hinge, swing
        self.s = -hinge
        if axis == 'x':
            self.hx, self.hy = pos, c + hinge * w / 2
        else:
            self.hx, self.hy = c + hinge * w / 2, pos
        self.pos_line, self.c = pos, c
        self.locked = spec.get('key')
        self.stuck = False
        self.ang = 0.0
        self.target = 0.0
        self.speed = 120.0
        self.max_ang = 98.0
        self.slam = False
        self.last_sound = 0
        super().__init__(g, (0, 0, 0), (.5, .5, 1.0), 'Открыть', nid='door_' + self.name)
        # геометрия
        mb = MeshBuilder()
        col = spec.get('mat', (.36, .26, .17))
        mb.bounds(0.0, -0.022, 0, w, 0.022, self.LEAF_H, col, M_PAINT)
        mb.bounds(0.08, -0.026, 0.12, w - 0.08, 0.026, 0.95, tuple(c_ * .8 for c_ in col), M_PAINT)
        mb.bounds(0.08, -0.026, 1.05, w - 0.08, 0.026, 1.95, tuple(c_ * .8 for c_ in col), M_PAINT)
        mb.bounds(w - 0.16, -0.05, 0.98, w - 0.08, 0.05, 1.04, (.6, .5, .25), M_METAL)
        self.node = mb.build('door_' + self.name)
        self.node.reparentTo(g.scene.root)
        self.node.setPos(self.hx, self.hy, self.z0)
        # коллайдер закрытой двери
        if axis == 'x':
            r = dict(x0=pos - .07, x1=pos + .07, y0=c - w / 2, y1=c + w / 2)
        else:
            r = dict(x0=c - w / 2, x1=c + w / 2, y0=pos - .07, y1=pos + .07)
        r.update(z0=self.z0, z1=self.z0 + self.LEAF_H, tag='door', off=False, door=self)
        self.collider = r
        g.colliders.append(r)
        self._apply()

    def dir_at(self, ang):
        t = math.radians(ang)
        if self.axis == 'x':
            return (self.swing * math.sin(t), self.s * math.cos(t))
        return (self.s * math.cos(t), self.swing * math.sin(t))

    def _apply(self):
        d = self.dir_at(self.ang)
        self.node.setH(math.degrees(math.atan2(d[1], d[0])))
        mx, my = self.hx + d[0] * self.w / 2, self.hy + d[1] * self.w / 2
        self.pos = Vec3(mx, my, self.z0 + 1.0)
        self.half = Vec3(abs(d[0]) * self.w / 2 + .15, abs(d[1]) * self.w / 2 + .15, 1.0)
        self.collider['off'] = self.ang > 24

    def label(self, g):
        if self.stuck:
            return 'Заело'
        if self.target > 0:
            return 'Закрыть'
        if self.locked:
            if g.has_item('key_' + self.locked):
                return 'Открыть ключом'
            return 'Заперто'
        return 'Открыть'

    def use(self, g, who=None):
        if self.target > 0:
            self.close(g)
            return
        if self.stuck:
            g.sound('creak', self.pos, .5, variants=3)
            g.think('Не поддаётся.')
            return
        if self.locked:
            if g.has_item('key_' + self.locked):
                g.sound('unlock', self.pos, .9)
                self.locked = None
                g.on_door_unlocked(self)
                g.net_event('state', self.nid, self.get_state())
            else:
                g.sound('lock_click', self.pos, .8)
                g.think('Заперто. Нужен ключ.' if self.name != 'front' else 'Ключ не поворачивается.')
                g.noise(self.pos, 3)
                return
        self.open(g)

    def open(self, g, silent=False, ang=None):
        self.target = ang if ang is not None else self.max_ang * random.uniform(.88, 1.0)
        self.speed = 110
        if not silent:
            g.sound('door_open', self.pos, 1.0, variants=2)
        g.on_door_event(self, True)
        g.net_event('state', self.nid, self.get_state())

    def close(self, g, slam=False, silent=False):
        if not slam and g.player_in_door_way(self):
            g.think('Что-то мешает.')
            return
        self.target = 0
        self.slam = slam
        self.speed = 420 if slam else 105
        g.on_door_event(self, False)
        g.net_event('state', self.nid, self.get_state())
        if slam and not silent:
            g.sound('door_slam', self.pos, 1.4, near=5, far=45)
            g.noise(self.pos, 14)

    def get_state(self):
        return dict(t=self.target, l=self.locked, s=self.stuck, slam=self.slam)

    def set_state(self, st):
        self.locked = st.get('l')
        self.stuck = st.get('s', False)
        if st['t'] > 0 and self.target == 0:
            self.target = st['t']; self.speed = 110
            self.g.sound('door_open', self.pos, 1.0, variants=2)
        elif st['t'] == 0 and self.target > 0:
            self.target = 0; self.slam = st.get('slam', False); self.speed = 420 if self.slam else 105

    def update(self, dt):
        if abs(self.ang - self.target) > .01:
            prev = self.ang
            step = self.speed * dt
            self.ang += max(-step, min(step, self.target - self.ang))
            if self.target == 0 and prev > 2 and self.ang <= 2 and not self.slam:
                self.g.sound('door_close', self.pos, 1.0, variants=2)
                self.g.noise(self.pos, 6)
            if self.target == 0 and self.ang <= 0.01:
                self.slam = False
            self._apply()
            self.g.phys.door_changed(self)


class Switch(Inter):
    def __init__(self, g, spec, nid):
        x, y, z = spec['pos']
        super().__init__(g, (x, y, z), (.2, .2, .22), 'Выключатель', nid)
        self.lights = spec['lights']

    def label(self, g):
        return 'Выключатель'

    def use(self, g, who=None):
        g.sound('switch', self.pos, .6)
        ls = [l for l in g.lights if l.name in self.lights]
        on = not any(l.on for l in ls)
        for l in ls:
            l.on = on
        if not g.circuit_on(ls[0].circuit if ls else 'main'):
            g.think('Света нет.')
        g.net_event('state', self.nid, on)

    def set_state(self, on):
        for l in self.g.lights:
            if l.name in self.lights:
                l.on = on


class Light:
    def __init__(self, g, spec):
        self.g = g
        self.spec = spec
        self.name = spec['name']
        self.pos = Vec3(*spec['pos'])
        self.color = spec['color']
        self.power = spec['power']
        self.radius = spec['radius']
        self.bounds = spec['bounds']
        self.circuit = spec['circuit']
        self.style = spec.get('style', 'ceiling')
        self.on = self.power > 0
        self.mult = 1.0
        self.flicker = 0.0       # оставшееся время мерцания
        self.dead = False
        self.node = None
        if self.style != 'none' and self.power > 0:
            mb = MeshBuilder()
            if self.style == 'ceiling':
                mb.bounds(-.16, -.16, -.03, .16, .16, .03, self.color, M_EMISSIVE)
            elif self.style == 'lamp':
                mb.bounds(-.1, -.1, -.1, .1, .1, .12, self.color, M_EMISSIVE)
            else:
                mb.bounds(-.15, -.15, -.12, .15, .15, .12, self.color, M_EMISSIVE)
            self.node = mb.build('bulb_' + self.name)
            self.node.reparentTo(g.scene.root)
            self.node.setPos(self.pos.x, self.pos.y, self.pos.z + (.1 if self.style == 'ceiling' else 0))
            self.node.hide(g.SHADOW_BIT)

    def intensity(self):
        if self.dead or not self.on or self.power <= 0:
            return 0.0
        if not self.g.circuit_on(self.circuit):
            return 0.0
        return self.mult

    def update(self, dt):
        if self.flicker > 0:
            self.flicker -= dt
            self.mult = 0.0 if random.random() < .45 else random.uniform(.15, 1.0)
            if self.flicker <= 0:
                self.mult = 1.0
        elif self.mult != 1.0:
            self.mult = 1.0
        if self.node:
            i = self.intensity()
            self.node.setColorScale(i, i, i, 1)
            if i > .02:
                self.node.show()
            else:
                self.node.setColorScale(.05, .05, .05, 1)


class Container(Inter):
    def __init__(self, g, spec):
        self.spec = spec
        self.cid = spec['id']
        self.kind = spec['kind']
        self.locked = spec.get('locked')
        self.open_amt = 0.0
        self.target = 0.0
        self.contents = list(spec['contents'])
        self.taken = set()
        self.spawned = []
        self.title = spec['title']
        x, y, z = spec['pos']
        w, hg = spec['w'], spec['hgt']
        self.w, self.hg = w, hg
        h = spec['h']
        rad = math.radians(h)
        self.out = Vec3(math.sin(-rad) * -1 if False else -math.sin(rad) * 0 + 0, 0, 0)
        # вектор «наружу» = локальный -y, повёрнутый на heading
        self.out = Vec3(math.sin(rad), -math.cos(rad), 0)
        super().__init__(g, (x, y, z), (.3, .3, .3), spec['title'], 'cont_' + self.cid)
        self.base = Vec3(x, y, z)
        self.pos = self.base + self.out * .1
        self.half = Vec3(abs(self.out.y) * w / 2 + abs(self.out.x) * .25 + .1, abs(self.out.x) * w / 2 + abs(self.out.y) * .25 + .1, hg / 2 + .08)
        col = spec['col']
        mb = MeshBuilder()
        d = spec['depth']
        if self.kind == 'drawer':
            mb.bounds(-w / 2, -.02, -hg / 2, w / 2, .014, hg / 2, col, M_WOOD)
            mb.bounds(-.06, -.04, -.01, .06, -.02, .02, (.5, .4, .2), M_METAL)
            tray = (.3, .2, .12)
            mb.bounds(-w / 2 + .02, .014, -hg / 2, w / 2 - .02, d, -hg / 2 + .015, tray, M_WOOD)
            mb.bounds(-w / 2 + .02, .014, -hg / 2, -w / 2 + .035, d, hg / 2 - .02, tray, M_WOOD)
            mb.bounds(w / 2 - .035, .014, -hg / 2, w / 2 - .02, d, hg / 2 - .02, tray, M_WOOD)
            mb.bounds(-w / 2 + .02, d - .015, -hg / 2, w / 2 - .02, d, hg / 2 - .02, tray, M_WOOD)
        else:
            mb.bounds(-w / 2, -.015, -hg / 2, w / 2, .015, hg / 2, col, M_WOOD)
            mb.bounds(w / 2 - .09, -.04, -.04, w / 2 - .05, -.015, .04, (.5, .4, .2), M_METAL)
        self.node = mb.build('cont_' + self.cid)
        self.node.reparentTo(g.scene.root)
        self.node.setPos(x, y, z)
        self.node.setH(h)
        if self.kind == 'hinged':
            # петля по левому краю: центр панели смещаем
            self.pivot = g.scene.root.attachNewNode('pivot')
            self.pivot.setPos(self.local_to_world(Vec3(-w / 2, 0, 0)))
            self.pivot.setH(h)
            self.node.reparentTo(self.pivot)
            self.node.setPos(w / 2, 0, 0)
            self.node.setH(0)
            self.recess = MeshBuilder()
            self.recess.bounds(-w / 2 + .02, .0, -hg / 2 + .02, w / 2 - .02, .01, hg / 2 - .02, (.03, .025, .02), M_MATTE)
            rn = self.recess.build('rec_' + self.cid)
            rn.reparentTo(g.scene.root)
            rn.setPos(x, y, z); rn.setH(h)
            self.recess_np = rn

    def local_to_world(self, v):
        rad = math.radians(self.spec['h'])
        c, s = math.cos(rad), math.sin(rad)
        return Vec3(self.base.x + v.x * c - v.y * s, self.base.y + v.x * s + v.y * c, self.base.z + v.z)

    def label(self, g):
        if self.locked:
            return self.title + ' — заперто' if not g.flag('code_known') else self.title + ' — ввести код'
        return ('Закрыть: ' if self.target > 0 else 'Открыть: ') + self.title.lower()

    def use(self, g, who=None):
        if self.target > 0:
            self.set_open(False)
            g.net_event('state', self.nid, self.get_state())
            return
        if self.locked:
            g.ui_code_lock(self)
            return
        self.set_open(True)
        g.net_event('state', self.nid, self.get_state())

    def unlock(self):
        self.locked = None
        self.g.sound('unlock', self.base, .9)
        self.set_open(True)
        self.g.net_event('state', self.nid, self.get_state())

    def set_open(self, o):
        g = self.g
        self.target = 1.0 if o else 0.0
        g.sound('drawer_open' if o else 'drawer_close', self.base, .8)
        g.noise(self.base, 4)
        if o:
            self._spawn()
        else:
            self._despawn()

    def _spawn(self):
        g = self.g
        d = self.spec['depth']
        for i, c in enumerate(self.contents):
            if i in self.taken or any(sp[0] == i for sp in self.spawned):
                continue
            off = c.get('off', (0, d * .5, -self.hg / 2 + .03))
            slide = .0
            wp = self.local_to_world(Vec3(off[0], off[1] - (.32 if self.kind == 'drawer' else 0.0) - 0.0, off[2] + .02))
            if self.kind == 'hinged':
                wp = self.local_to_world(Vec3(off[0], off[1] - .18, off[2]))
            p = g.phys.spawn_prop(dict(c, pos=(wp.x, wp.y, wp.z + .03)), frozen=True)
            p.container = (self, i)
            self.spawned.append((i, p))

    def _despawn(self):
        for (i, p) in self.spawned:
            if p.alive and p.container and not p.held:
                self.g.phys.remove_prop(p)
        self.spawned = []

    def taken_item(self, idx):
        self.taken.add(idx)

    def get_state(self):
        return dict(t=self.target, l=self.locked, taken=list(self.taken))

    def set_state(self, st):
        self.taken = set(st.get('taken', []))
        self.locked = st.get('l')
        if st['t'] > 0 and self.target == 0:
            self.set_open(True)
        elif st['t'] == 0 and self.target > 0:
            self.set_open(False)

    def update(self, dt):
        if abs(self.open_amt - self.target) > .001:
            self.open_amt += max(-dt * 2.2, min(dt * 2.2, self.target - self.open_amt))
            if self.kind == 'drawer':
                self.node.setPos(self.base + self.out * (.32 * self.open_amt))
                # контейнер сдвигается в мировых координатах; вернём в локаль
            else:
                self.pivot.setH(self.spec['h'] + (-105 * self.open_amt if True else 0))
            for (i, p) in self.spawned:
                if p.frozen and p.body is not None and not p.held:
                    pass


class HideSpot(Inter):
    def __init__(self, g, spec):
        self.spec = spec
        super().__init__(g, spec['pos'], (.45, .45, .8) if spec['kind'] == 'closet' else (.6, .6, .35), spec['title'], 'hide_' + spec['id'])
        if spec['kind'] == 'bed':
            self.pos = Vec3(spec['pos'][0], spec['pos'][1], spec['pos'][2])
        self.kind = spec['kind']

    def use(self, g, who=None):
        g.enter_hide(self)
