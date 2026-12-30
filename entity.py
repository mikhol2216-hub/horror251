"""Смотритель (существо), навигация по дому и «режиссёр страха»."""
import math
import heapq
import random
from panda3d.core import Vec3, NodePath, Point3, Point2
from meshbuilder import *
from house import STAIR, LZ, W, D
from objects import ray_aabb

CELL = 0.4
NX0, NY0 = -0.6, -2.8
NXN, NYN = 38, 44


class Nav:
    def __init__(self, g):
        self.g = g
        self.blocked = {0: set(), 1: set()}
        r = 0.17
        cols = [c for c in g.colliders if c['tag'] not in ('door', 'window')]
        for f in (0, 1):
            zf = LZ[f]
            for ix in range(NXN):
                for iy in range(NYN):
                    x, y = self.cxy(ix, iy)
                    bad = False
                    if f == 1:
                        if not (0 <= x <= W and 0 <= y <= D) and not (9.4 <= x <= W + .1 and D <= y <= 14.5):
                            bad = True
                        if STAIR['x0'] <= x <= STAIR['x1'] and STAIR['y0'] <= y <= STAIR['y1'] + 0.1 and not False:
                            bad = True
                        if x < 1.2 and y < .8:
                            bad = True
                    else:
                        if not (-0.5 <= x <= W + .3 and -2.4 <= y <= 14.5):
                            bad = True
                    if not bad:
                        for c in cols:
                            if c['z0'] > zf + 2.0 or c['z1'] < zf + .3:
                                continue
                            if f == 0 and c['z0'] >= 2.9:
                                continue
                            dx = max(c['x0'] - x, 0, x - c['x1'])
                            dy = max(c['y0'] - y, 0, y - c['y1'])
                            if dx * dx + dy * dy < r * r:
                                bad = True
                                break
                    if bad:
                        self.blocked[f].add((ix, iy))

    def cxy(self, ix, iy):
        return NX0 + CELL * (ix + .5), NY0 + CELL * (iy + .5)

    def cell(self, x, y):
        return int((x - NX0) / CELL), int((y - NY0) / CELL)

    def in_stairs(self, x, y):
        return STAIR['x0'] <= x <= STAIR['x1'] and STAIR['y0'] <= y <= STAIR['y1']

    def z_of(self, f, x, y):
        if f == 0 and self.in_stairs(x, y):
            return (y - STAIR['y0']) / (STAIR['y1'] - STAIR['y0']) * LZ[1]
        return LZ[f]

    def node_for(self, x, y, z):
        f = 1 if z > 1.7 else 0
        ix, iy = self.cell(x, y)
        n = (f, ix, iy)
        if (ix, iy) in self.blocked[f] and not (f == 0 and self.in_stairs(x, y)):
            best = None
            for r in range(1, 6):
                for dx in range(-r, r + 1):
                    for dy in range(-r, r + 1):
                        c = (ix + dx, iy + dy)
                        if 0 <= c[0] < NXN and 0 <= c[1] < NYN and c not in self.blocked[f]:
                            return (f, c[0], c[1])
            return n
        return n

    def free(self, f, ix, iy):
        return 0 <= ix < NXN and 0 <= iy < NYN and (ix, iy) not in self.blocked[f]

    def neighbors(self, n):
        f, ix, iy = n
        for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1), (1, 1), (1, -1), (-1, 1), (-1, -1)):
            nx, ny = ix + dx, iy + dy
            if not self.free(f, nx, ny):
                continue
            if dx and dy and not (self.free(f, ix + dx, iy) and self.free(f, ix, iy + dy)):
                continue
            yield (f, nx, ny), (1.414 if dx and dy else 1.0)
        x, y = self.cxy(ix, iy)
        if f == 0 and self.in_stairs(x, y) and y > STAIR['y1'] - .6:
            for dy in (1, 2):
                if self.free(1, ix, iy + dy):
                    yield (1, ix, iy + dy), 1.0 + dy * .1
        if f == 1 and 0 <= x <= 1.2 and STAIR['y1'] <= y <= STAIR['y1'] + .9:
            for dy in (-1, -2):
                nx, ny = ix, iy + dy
                xx, yy = self.cxy(nx, ny)
                if self.in_stairs(xx, yy) and self.free(0, nx, ny) or (self.in_stairs(xx, yy) and (nx, ny) not in self.blocked[0]):
                    yield (0, nx, ny), 1.0 + abs(dy) * .1
        # со ступеней вниз
        # (обычные соседи по этажу 0 покрывают спуск)

    def path(self, a, b, limit=6000):
        sa = self.node_for(*a)
        sb = self.node_for(*b)
        openh = [(0, 0, sa)]
        came = {sa: None}
        cost = {sa: 0}
        n = 0
        while openh and n < limit:
            _, cc, cur = heapq.heappop(openh)
            n += 1
            if cur == sb:
                break
            for nb, w in self.neighbors(cur):
                nc = cost[cur] + w
                if nb not in cost or nc < cost[nb]:
                    cost[nb] = nc
                    came[nb] = cur
                    xa, ya = self.cxy(nb[1], nb[2])
                    xb, yb = self.cxy(sb[1], sb[2])
                    h = abs(xa - xb) + abs(ya - yb) + (4 if nb[0] != sb[0] else 0)
                    heapq.heappush(openh, (nc + h, nc, nb))
        if sb not in came:
            return None
        out = []
        c = sb
        while c is not None:
            x, y = self.cxy(c[1], c[2])
            out.append(Vec3(x, y, self.z_of(c[0], x, y)))
            c = came[c]
        out.reverse()
        return out

    def random_node(self, rng, floor=None):
        for _ in range(200):
            f = floor if floor is not None else rng.choice((0, 1))
            ix, iy = rng.randrange(NXN), rng.randrange(NYN)
            if (ix, iy) not in self.blocked[f]:
                x, y = self.cxy(ix, iy)
                if 0.5 < x < W - .5 and 0.5 < y < D - .5:
                    if f == 0 and self.in_stairs(x, y):
                        continue
                    return Vec3(x, y, LZ[f])
        return Vec3(1.5, 3, 0)


def build_entity_model():
    parts = {}
    skin, coat = (.62, .6, .55), (.045, .04, .04)
    root = NodePath('guest')

    def part(name, mb, pivot, parent):
        np = mb.build(name)
        n = NodePath(name + '_piv')
        n.reparentTo(parent)
        n.setPos(*pivot)
        np.reparentTo(n)
        np.setPos(-pivot[0] * 0, 0, 0)
        # геометрия задана относительно pivot
        parts[name] = n
        return n
    torso = MeshBuilder()
    torso.bounds(-.22, -.12, -.55, .22, .12, .1, coat, M_FABRIC)
    torso.bounds(-.24, -.13, -.8, .24, .13, -.5, coat, M_FABRIC)
    tn = part('torso', torso, (0, 0, 1.35), root)
    head = MeshBuilder()
    head.blob(0, 0, .0, .115, skin, M_PAPER, 8, 6, sy=1.35)
    head.bounds(-.03, -.12, -.1, .03, -.1, .1, (.02, .02, .02), M_MATTE)
    hn = part('head', head, (0, 0, .3), tn)
    hn.setPos(0, .03, .22)
    hn.setR(12)
    for side, nm in ((-1, 'armL'), (1, 'armR')):
        a = MeshBuilder()
        a.bounds(-.035, -.035, -.95, .035, .035, 0, coat, M_FABRIC)
        a.bounds(-.03, -.03, -1.2, .03, .03, -.95, skin, M_PAPER)
        part(nm, a, (side * .27, 0, .02), tn)
    for side, nm in ((-1, 'legL'), (1, 'legR')):
        l = MeshBuilder()
        l.bounds(-.05, -.05, -.9, .05, .05, 0, coat, M_FABRIC)
        part(nm, l, (side * .1, 0, -.78), tn)
    tn.setP(8)
    return root, parts


class Entity:
    def __init__(self, g):
        self.g = g
        self.rng = random.Random()
        self.root, self.parts = build_entity_model()
        self.root.reparentTo(g.scene.root)
        self.root.hide()
        self.state = 'off'
        self.unlocked = False
        self.pos = Vec3(0, 0, 0)
        self.path = []
        self.hunt_t = 0
        self.nolos_t = 0
        self.known = Vec3(0, 0, 0)
        self.repath_t = 0
        self.gait = 0
        self.step_t = 0
        self.apparition_t = 0
        self.app_cfg = None
        self.search_t = 0
        self.checks = 0
        self.chal_loop = False
        self.next_chal = 40
        self.angel = False
        self.rage = False
        self.growl_t = 0
        self.nav = None
        self.surv = 0
        self.speed = 3.1

    def setup(self):
        self.nav = Nav(self.g)

    def unlock(self):
        self.unlocked = True

    # -------------------------------------------------------------- видимость
    def in_view(self, p=None, cone=.78, maxd=40):
        g = self.g
        eye = g.player.eye()
        pos = (p or self.pos) + Vec3(0, 0, 1.2)
        d = pos - eye
        dist = d.length()
        if dist > maxd or dist < .01:
            return False
        d /= dist
        fwd = g.player.forward()
        if d.dot(fwd) < cone:
            return False
        return g.los(eye, pos)

    def lit(self):
        g = self.g
        fl = g.flash_state
        if not fl['on']:
            return False
        eye = g.player.eye()
        pos = self.pos + Vec3(0, 0, 1.2)
        d = pos - eye
        dist = d.length()
        if dist > 14:
            return False
        return d.normalized().dot(g.flash_dir) > .9

    # -------------------------------------------------------------- охота
    def start_hunt(self, reason='', force=False):
        g = self.g
        if g.mode == 'free' or not self.unlocked:
            if not force:
                return
        if self.state in ('hunt', 'search', 'angel'):
            return
        if g.player.in_room7:
            return
        pp = g.player.pos
        best = None
        for _ in range(60):
            c = self.nav.random_node(self.rng, 0 if pp.z < 1.7 else self.rng.choice((0, 1)))
            if c.z > 1.7 and pp.z < 1.7 and self.rng.random() < .6:
                continue
            if (c - pp).length() < 11:
                continue
            if g.los(g.player.eye(), c + Vec3(0, 0, 1.2)):
                continue
            best = c
            break
        if best is None:
            return
        self.pos = Vec3(best)
        self.state = 'hunt'
        self.hunt_t = 0
        self.nolos_t = 0
        self.known = Vec3(pp)
        self.path = []
        self.rage = False
        self.root.show()
        self.root.setPos(self.pos)
        g.sound('growl', self.pos, 1.0, near=5, far=40)
        g.sound('door_slam', self.pos, .8, near=5, far=45)
        g.director.cooldown(25)
        g.net_event('entity', 'hunt', (self.pos.x, self.pos.y, self.pos.z))
        g.ui.hint('', 0)

    def end_hunt(self, quiet=False):
        g = self.g
        if self.state in ('hunt', 'search'):
            self.state = 'off'
            self.root.hide()
            self.surv += 1
            g.sound('growl', g.player.pos + g.player.forward() * -6, .5, near=3, far=25)
            if getattr(g.story, 'chal', None) and g.story.chal['mode'] == 'chal_hunt':
                g.story.chal_progress('hunt')
            g.director.cooldown(60)
            if self.chal_loop:
                self.next_chal = self.rng.uniform(25, 45)

    def leave_house(self):
        self.state = 'off'
        self.root.hide()

    def force_kill(self):
        self.g.caught(self)

    def spawn_angel(self, pos):
        self.state = 'angel'
        self.pos = Vec3(pos)
        self.start = Vec3(pos)
        self.rage = False
        self.root.show()
        self.root.setPos(self.pos)
        self.angel = True

    def angel_rage(self):
        self.rage = True
        self.g.sound('stinger', None, 1.0, variants=2)

    # -------------------------------------------------------------- видения
    def apparition(self, pos, face=True, vanish_look=1.0, life=10, scare=True, vanish_dist=2.6):
        g = self.g
        if self.state in ('hunt', 'search', 'angel'):
            return
        self.state = 'apparition'
        self.pos = Vec3(pos)
        self.app_cfg = dict(look=vanish_look, life=life, scare=scare, seen=0.0, t=0, vd=vanish_dist, face=face, scared=False)
        self.root.show()
        self.root.setPos(pos)
        self.face_player()

    def face_player(self):
        pp = self.g.player.pos
        d = pp - self.pos
        self.root.setH(math.degrees(math.atan2(-d.x, d.y)) + 0)

    def vanish(self):
        self.state = 'off'
        self.root.hide()

    # -------------------------------------------------------------- обновление
    def update(self, dt):
        g = self.g
        if g.mode == 'free':
            return
        s = self.state
        if s == 'off':
            if self.chal_loop and self.unlocked and g.state == 'play':
                self.next_chal -= dt
                if self.next_chal <= 0:
                    self.start_hunt('chal')
                    self.next_chal = 40
            return
        self._anim(dt)
        if s == 'apparition':
            self._apparition(dt)
        elif s in ('hunt', 'search'):
            self._hunt(dt)
        elif s == 'angel':
            self._angel(dt)

    def _anim(self, dt):
        sp = self.cur_speed if hasattr(self, 'cur_speed') else 0
        self.gait += dt * (2.0 + sp * 1.6)
        sw = math.sin(self.gait * 2) * min(1.0, sp * .5) * 32
        p = self.parts
        p['legL'].setP(sw); p['legR'].setP(-sw)
        p['armL'].setP(-sw * .5 + 4); p['armR'].setP(sw * .5 + 4)
        p['head'].setH(math.sin(self.g.t * .7) * 8)
        p['torso'].setR(math.sin(self.gait * 2) * 3)

    def _apparition(self, dt):
        g = self.g
        c = self.app_cfg
        c['t'] += dt
        self.cur_speed = 0
        if c['face']:
            self.face_player()
        seen = self.in_view(cone=.82)
        dist = (g.player.pos - self.pos).length()
        if seen:
            if c['scare'] and not c['scared']:
                c['scared'] = True
                g.sound('stinger', None, .75, variants=2, cat='fx')
                g.add_fear(.55)
            c['seen'] += dt
        if self.lit() and seen:
            c['seen'] += dt * 2
        if c['seen'] > c['look'] or dist < c['vd'] or c['t'] > c['life']:
            if seen and c['seen'] > 0:
                g.sound('whisper', self.pos, .4, variants=3)
            self.vanish()

    def _hunt(self, dt):
        g = self.g
        p = g.player
        self.hunt_t += dt
        pp = p.pos
        eye = p.eye()
        epos = self.pos + Vec3(0, 0, 1.4)
        dist = (pp - self.pos).length()
        los = g.los(eye, epos) and dist < 22
        base = [3.0, 3.35, 3.8][g.difficulty]
        self.speed = base * (1.15 if self.rage else 1.0)
        if self.state == 'hunt':
            if los and not p.hidden:
                self.known = Vec3(pp)
                self.nolos_t = 0
            else:
                self.nolos_t += dt
                if self.hunt_t < 22 and int(self.hunt_t * 1) % 5 == 0 and not p.hidden:
                    self.known = pp + Vec3(self.rng.uniform(-3, 3), self.rng.uniform(-3, 3), 0)
            if p.hidden:
                self.known = Vec3(p.hide_pos)
            self.repath_t -= dt
            if self.repath_t <= 0:
                self.repath_t = .45
                self.path = self.nav.path(self.pos, self.known) or []
                self.path_i = 0
            # убийство
            if dist < 1.05 and los and not p.hidden and abs(pp.z - self.pos.z) < 1.5:
                g.caught(self)
                return
            if p.hidden and dist < 1.8:
                self.state = 'search'
                self.search_t = 0
                self.checks = 0
                self.path = []
            # потеряла игрока
            lim = [30, 40, 55][g.difficulty]
            if self.nolos_t > lim and not self.in_view():
                self.end_hunt()
                return
        else:   # search около укрытия
            self.search_t += dt
            self.cur_speed = 0
            if not p.hidden:
                self.state = 'hunt'
                return
            if self.search_t > 2.6 * (self.checks + 1):
                self.checks += 1
                hb = p.holding_breath
                chance = (.55 if p.hide_kind == 'closet' else .45) * (.3 if hb else 1.0) * (.8 + .2 * g.difficulty)
                g.sound('scrape', self.pos, .5, near=2, far=14)
                if self.rng.random() < chance and dist < 2.4:
                    g.caught(self, from_hide=True)
                    return
                if self.checks >= 3:
                    self.end_hunt()
                    return
            # шарит рядом
            ang = self.search_t * .8
            tgt = Vec3(p.hide_pos.x + math.cos(ang) * 1.2, p.hide_pos.y + math.sin(ang) * 1.2, self.pos.z)
            self._move_to(tgt, dt, speed=.9)
            return
        self._follow(dt)
        # шаги / рычание
        self.growl_t -= dt
        if self.growl_t <= 0:
            self.growl_t = self.rng.uniform(8, 16)
            g.sound('growl', self.pos, .7, near=4, far=30)

    def _follow(self, dt):
        if not self.path:
            self.cur_speed = 0
            return
        i = getattr(self, 'path_i', 0)
        while i < len(self.path) - 1 and (self.path[i] - self.pos).length() < .3:
            i += 1
        self.path_i = i
        tgt = self.path[min(i + 1, len(self.path) - 1)] if (self.path[i] - self.pos).length() < .3 else self.path[i]
        self._move_to(tgt, dt, self.speed)

    def _move_to(self, tgt, dt, speed):
        g = self.g
        d = Vec3(tgt.x - self.pos.x, tgt.y - self.pos.y, 0)
        dl = d.length()
        if dl < .02:
            self.cur_speed = 0
            return
        step = min(dl, speed * dt)
        self.pos += d / dl * step
        # высота: по лестнице — рампа
        self.pos.z += (tgt.z - self.pos.z) * min(1.0, dt * 8)
        self.cur_speed = speed
        self.root.setPos(self.pos)
        self.root.setH(math.degrees(math.atan2(-d.x, d.y)))
        # двери
        for door in g.doors.values():
            if door.target == 0 and abs(door.pos.z - 1.0 - self.pos.z) < 1.5 and (Vec3(door.pos.x, door.pos.y, 0) - Vec3(self.pos.x, self.pos.y, 0)).length() < 1.3:
                door.locked = None
                door.stuck = False
                door.open(g)
        self.step_t -= dt
        if self.step_t <= 0:
            self.step_t = max(.25, .62 - speed * .09)
            kind = 'stairs' if self.nav.in_stairs(self.pos.x, self.pos.y) else 'wood'
            g.sound('step_' + kind, self.pos, 1.1, variants=4, near=3, far=26)

    def _angel(self, dt):
        g = self.g
        p = g.player
        d = Vec3(p.pos.x - self.pos.x, p.pos.y - self.pos.y, 0)
        dist = d.length()
        seen = self.in_view(cone=.6, maxd=30) or (self.lit() and False)
        self.cur_speed = 0
        if dist < 1.0:
            g.caught(self)
            return
        if self.rage:
            spd = 3.4
            self.cur_speed = spd
        elif not seen:
            spd = 1.1 + .35 * g.difficulty - min(.5, g.story.room7_caught * .15)
            self.cur_speed = spd
        else:
            spd = 0
        if spd > 0:
            self.pos += d / dist * spd * dt
            self.root.setPos(self.pos)
            self.root.setH(math.degrees(math.atan2(-d.x, d.y)))
            self.step_t -= dt
            if self.step_t <= 0:
                self.step_t = .5
                g.sound('step_wood', self.pos, 1.2, variants=4, near=3, far=20)
        else:
            self.root.setH(math.degrees(math.atan2(-d.x, d.y)))


class Director:
    EVENTS = ['flicker', 'door_creak', 'door_slam_far', 'steps_above', 'knock', 'whisper', 'thing_falls', 'tv_static', 'light_out',
              'breath', 'musicbox', 'phone', 'scrape', 'prop_moved', 'apparition_far', 'window_figure', 'behind', 'whispers_bed']

    def __init__(self, g):
        self.g = g
        self.rng = random.Random()
        self.t_small = 50.0
        self.t_big = 180.0
        self.hist = []
        self.cd = 0.0
        self.queue = []
        self.tv_nodes = []
        self.tv_on = 0.0
        self.enabled = True

    def setup(self):
        g = self.g
        for tv in g.house.tv:
            x, y, z = tv['pos']
            w, hh = tv['size']
            mb = MeshBuilder()
            face = tv.get('face', '-y')
            if face == '+y':
                mb.bounds(-w / 2, 0, -hh / 2, w / 2, .01, hh / 2, (.55, .6, .7), M_EMISSIVE)
            else:
                mb.bounds(-w / 2, -.01, -hh / 2, w / 2, 0, hh / 2, (.55, .6, .7), M_EMISSIVE)
            n = mb.build('tv')
            n.reparentTo(g.scene.root)
            n.setPos(x, y, z)
            n.setColorScale(0, 0, 0, 1)
            n.hide(g.SHADOW_BIT)
            self.tv_nodes.append(n)

    def cooldown(self, t):
        self.cd = max(self.cd, t)

    def queue_apparition(self, kind, delay):
        self.queue.append((delay, 'app_' + kind))

    def queue_event(self, name, delay=3):
        self.queue.append((delay, name))

    # ---- помощники
    def behind_pos(self, dist=3.0):
        g = self.g
        p = g.player
        for k in range(8):
            a = math.radians(180 + self.rng.uniform(-40, 40))
            f = p.forward()
            ang = math.atan2(f.y, f.x) + a
            q = p.pos + Vec3(math.cos(ang) * dist, math.sin(ang) * dist, 0)
            if not g.point_blocked(q.x, q.y, p.pos.z) and g.los(p.eye(), q + Vec3(0, 0, 1.2)):
                return q
        return None

    def far_spot(self, mind=8, maxd=16, same_floor=True):
        g = self.g
        pp = g.player.pos
        for _ in range(40):
            c = g.entity.nav.random_node(self.rng, 0 if pp.z < 1.7 else 1) if same_floor else g.entity.nav.random_node(self.rng)
            d = (c - pp).length()
            if mind < d < maxd:
                return c
        return None

    def update(self, dt):
        g = self.g
        if not self.enabled or g.mode == 'free' or g.state != 'play' or g.player.in_room7:
            if g.mode == 'free' and g.state == 'play':
                pass
            return
        # TV
        if self.tv_on > 0:
            self.tv_on -= dt
            s = self.rng.uniform(.2, .9)
            for n in self.tv_nodes:
                n.setColorScale(s, s, s * 1.1, 1)
            if self.tv_on <= 0:
                for n in self.tv_nodes:
                    n.setColorScale(0, 0, 0, 1)
                g.set_loop_target('tv_static', 0)
        # очередь сюжетных событий
        for i, (t, name) in enumerate(list(self.queue)):
            t -= dt
            if t <= 0:
                self.queue.remove((self.queue[i][0], name)) if (self.queue[i][0], name) in self.queue else None
                self.run(name)
                break
            self.queue[i] = (t, name)
        self.cd -= dt
        if self.cd > 0 or g.entity.state in ('hunt', 'search', 'angel'):
            return
        if g.story.stage in ('arrive', 'explore') and g.mode == 'story':
            return
        tension = g.tension
        scale = [1.3, 1.0, .7][g.difficulty]
        self.t_small -= dt * (.8 + tension * .8) / scale
        self.t_big -= dt / scale
        if self.t_big <= 0 and g.entity.unlocked:
            self.t_big = self.rng.uniform(150, 260)
            self.run(self.rng.choice(['behind', 'window_figure', 'apparition_far']))
            self.t_small = max(self.t_small, 25)
            return
        if self.t_small <= 0:
            self.t_small = self.rng.uniform(28, 70)
            cands = [e for e in self.EVENTS if e not in self.hist[-4:] and e not in ('behind', 'window_figure', 'whispers_bed', 'apparition_far')]
            if cands:
                self.run(self.rng.choice(cands))

    def run(self, name):
        g = self.g
        p = g.player
        self.hist.append(name)
        rng = self.rng
        try:
            getattr(self, 'ev_' + name)()
        except Exception as e:
            import traceback
            traceback.print_exc()

    # ------- события
    def ev_flicker(self):
        g = self.g
        ls = sorted([l for l in g.lights if l.intensity() > 0 and l.style != 'none'], key=lambda l: (l.pos - g.player.pos).length())
        if ls:
            l = ls[0]
            l.flicker = self.rng.uniform(.8, 2.0)
            g.sound('buzz_h', l.pos, .4) if False else None
            g.sound('crackle', l.pos, .6, near=2, far=14)

    def ev_light_out(self):
        g = self.g
        ls = sorted([l for l in g.lights if l.intensity() > 0 and l.style == 'ceiling'], key=lambda l: (l.pos - g.player.pos).length())
        if ls:
            l = ls[0]
            if (l.pos - g.player.pos).length() < 6:
                l.flicker = 1.0
                g.after(1.1, lambda: setattr(l, 'on', False))
                g.sound('switch', l.pos, .5)

    def ev_door_creak(self):
        g = self.g
        cs = [d for d in g.doors.values() if d.target == 0 and not d.locked and not d.stuck and 4 < (d.pos - g.player.pos).length() < 12 and abs(d.pos.z - g.player.pos.z - 1) < 2 and not g.entity.in_view(Vec3(d.pos.x, d.pos.y, d.pos.z - 1))]
        if cs:
            d = self.rng.choice(cs)
            d.open(g, ang=self.rng.uniform(25, 50))
            g.after(self.rng.uniform(1.5, 3.0), lambda: g.sound('whisper', d.pos, .5, variants=3))

    def ev_door_slam_far(self):
        g = self.g
        cs = [d for d in g.doors.values() if d.target > 0 and 7 < (d.pos - g.player.pos).length() < 20]
        if cs:
            self.rng.choice(cs).close(g, slam=True)
        else:
            g.sound('door_slam', g.player.pos + Vec3(self.rng.choice((-12, 12)), self.rng.choice((-6, 6)), 0), .7, near=5, far=45)

    def ev_steps_above(self):
        g = self.g
        p = g.player.pos
        dz = 3.0 if p.z < 1.7 else -3.0
        pos = Vec3(p.x + self.rng.uniform(-3, 3), p.y + self.rng.uniform(-3, 3), p.z + dz + 1)
        g.sound('footsteps_far', pos, .9, near=3, far=22)
        if self.rng.random() < .5:
            g.after(5.5, lambda: g.sound('creak', pos + Vec3(1, 1, 0), .7, variants=3))

    def ev_knock(self):
        g = self.g
        p = g.player.pos
        a = self.rng.uniform(0, 6.28)
        pos = p + Vec3(math.cos(a) * 4, math.sin(a) * 4, 1.2)
        g.sound('knock3', pos, 1.0, near=3, far=25)

    def ev_whisper(self):
        g = self.g
        q = self.behind_pos(1.8) or (g.player.pos + Vec3(1.5, 1.5, 1.0))
        g.sound('whisper', Vec3(q.x, q.y, g.player.pos.z + 1.4), .9, variants=3, near=1.0, far=12)
        g.add_fear(.15)

    def ev_whispers_bed(self):
        g = self.g
        pos = g.player.pos + Vec3(0, 0, 1.2)
        g.sound('whisper', pos + g.player.forward() * -2 + Vec3(.8, 0, 0), 1.0, variants=3)
        g.after(2.5, lambda: g.sound('whisper', pos + g.player.forward() * 2 + Vec3(-.8, .5, 0), .9, variants=3))
        self.ev_flicker()

    def ev_thing_falls(self):
        g = self.g
        ps = [pr for pr in g.phys.props if pr.alive and not pr.held and not pr.frozen and 5 < (pr.np.getPos() - g.player.pos).length() < 14
              and not g.entity.in_view(pr.np.getPos() - Vec3(0, 0, 1.2), cone=.7)]
        if ps:
            pr = self.rng.choice(ps)
            pr.body.setActive(True)
            pr.body.applyCentralImpulse(Vec3(self.rng.uniform(-1, 1), self.rng.uniform(-1, 1), .5) * pr.mass * 2.2)
        else:
            g.sound('hit_wood', g.player.pos + Vec3(6, 3, 0), .8, variants=2)

    def ev_tv_static(self):
        g = self.g
        if not self.tv_nodes or (self.tv_nodes[0].getPos() - g.player.pos).length() > 14:
            return
        self.tv_on = self.rng.uniform(4, 7)
        node = self.tv_nodes[0]
        g.start_loop3d('tv_static', 'static', node, .9)
        g.set_loop_target('tv_static', .9)
        g.after(self.tv_on, lambda: g.sound('bang', node.getPos(), .3))

    def ev_breath(self):
        g = self.g
        pos = g.player.pos + Vec3(0, 0, 1.5) + g.player.forward() * -.5
        g.sound('breath_loop', pos, .9, near=.5, far=6)
        g.add_fear(.2)

    def ev_musicbox(self):
        g = self.g
        c = g.entity.nav.random_node(self.rng, 1 if g.player.pos.z > 1.7 else 0)
        g.sound('musicbox', c + Vec3(0, 0, 1), .9, near=3, far=22)

    def ev_phone(self):
        g = self.g
        c = self.far_spot(8, 16) or (g.player.pos + Vec3(8, 0, 0))
        g.sound('phone_ring', c + Vec3(0, 0, 1), .9, near=3, far=28)

    def ev_scrape(self):
        g = self.g
        c = self.far_spot(6, 14) or (g.player.pos + Vec3(6, 0, 0))
        g.sound('scrape', c + Vec3(0, 0, .3), .9, near=3, far=24)

    def ev_prop_moved(self):
        g = self.g
        ps = [pr for pr in g.phys.props if pr.alive and not pr.held and not pr.frozen and pr.kind in ('chair', 'stool', 'box', 'toy', 'doll', 'pillow', 'sidetable', 'bucket')
              and 4 < (pr.np.getPos() - g.player.pos).length() < 12 and not g.entity.in_view(pr.np.getPos() - Vec3(0, 0, 1.2), cone=.6)]
        if ps:
            pr = self.rng.choice(ps)
            p0 = pr.np.getPos()
            pr.np.setPos(p0 + Vec3(self.rng.uniform(-.6, .6), self.rng.uniform(-.6, .6), .05))
            pr.np.setH(self.rng.uniform(0, 360))
            pr.body.setLinearVelocity(Vec3(0, 0, 0))

    def ev_apparition_far(self):
        g = self.g
        if not g.entity.unlocked:
            return
        c = self.far_spot(9, 15)
        if c is None:
            return
        # должна стоять в зоне видимости
        g.entity.apparition(c, vanish_look=1.1, life=9, scare=False, vanish_dist=4)

    def ev_app_hall_far(self):
        g = self.g
        c = self.far_spot(9, 15)
        if c:
            g.entity.apparition(c, vanish_look=1.2, life=12, scare=True)
            g.sound('growl', c, .4, near=4, far=30)

    def ev_app_behind(self):
        self.ev_behind(short=True)

    def ev_behind(self, short=False):
        g = self.g
        if not g.entity.unlocked:
            return
        q = self.behind_pos(2.4)
        if q is None:
            return
        g.sound('breath_out', q + Vec3(0, 0, 1.5), .9, near=.7, far=8)
        g.entity.apparition(q, vanish_look=.5, life=14, scare=True, vanish_dist=1.2)

    def ev_window_figure(self):
        g = self.g
        if not g.entity.unlocked:
            return
        p = g.player
        best = None
        for (wx, wy, wz, nx, ny) in g.house.windows:
            if abs(wz - p.pos.z - 1.0) > 2.5:
                continue
            wp = Vec3(wx, wy, wz)
            d = (wp - p.eye())
            if 2.5 < d.length() < 8 and d.normalized().dot(p.forward()) > .6:
                out = Vec3(wx - nx * .5 if nx else wx, wy - ny * .5 if ny else wy, wz - 1.2)
                # окно ведёт наружу (сторона дальше от центра дома)
                cx, cy = W / 2, D / 2
                if (wp.x - cx) * (out.x - cx) + (wp.y - cy) * (out.y - cy) < 0:
                    out = Vec3(wx + nx * .5 if nx else wx, wy + ny * .5 if ny else wy, wz - 1.2)
                best = out
                break
        if best is None:
            return
        g.weather.force_flash(1)
        g.entity.apparition(best, vanish_look=.9, life=1.2, scare=True, vanish_dist=.5)
        g.after(.4, lambda: g.sound('knock1', best + Vec3(0, 0, 1.2), .8))

    def set_loop_target(self, key, v):
        self.g.set_loop_target(key, v)
