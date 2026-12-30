"""Физика предметов (Bullet): статические коллайдеры дома, динамические предметы, захват/бросок."""
import math
import random
from panda3d.core import Vec3, NodePath, BitMask32, TransformState
from panda3d.bullet import BulletWorld, BulletRigidBodyNode, BulletBoxShape, BulletPlaneShape
from meshbuilder import *
from objects import Inter, ray_aabb

# kind: half-extents, mass, hit-sound class, builder
KINDS = {
    'cup': ((.04, .04, .05), .2, 'glass'), 'bottle': ((.04, .04, .14), .5, 'glass'), 'vase': ((.08, .08, .15), 1.0, 'glass'),
    'book': ((.1, .07, .02), .4, 'wood'), 'can': ((.04, .04, .06), .3, 'metal'), 'tin': ((.07, .07, .05), .4, 'metal'),
    'key': ((.03, .015, .005), .05, 'metal'), 'fuse': ((.04, .015, .015), .05, 'glass'), 'battery': ((.03, .015, .015), .08, 'metal'),
    'flashlight': ((.09, .025, .025), .4, 'metal'), 'page': ((.1, .07, .003), .02, 'soft'), 'note': ((.1, .07, .003), .02, 'soft'),
    'pillow': ((.25, .18, .08), .6, 'soft'), 'toy': ((.08, .08, .08), .3, 'wood'), 'box': ((.18, .14, .1), 1.0, 'wood'),
    'chair': ((.2, .2, .45), 4.0, 'wood'), 'stool': ((.17, .17, .3), 2.5, 'wood'), 'sidetable': ((.25, .25, .25), 5.0, 'wood'),
    'pot': ((.12, .12, .2), 2.0, 'soft'), 'matches': ((.03, .02, .01), .02, 'wood'), 'pen': ((.07, .01, .01), .02, 'metal'),
    'musicbox': ((.09, .07, .06), .5, 'wood'), 'lantern': ((.06, .06, .1), .6, 'metal'), 'doll': ((.06, .04, .13), .3, 'soft'),
    'radio': ((.1, .04, .07), .6, 'metal'), 'bucket': ((.15, .15, .15), 1.0, 'metal'), 'photo': ((.07, .05, .004), .03, 'soft'),
}
COLORS = {'cup': (.7, .7, .65), 'bottle': (.1, .25, .12), 'vase': (.35, .4, .5), 'book': (.3, .12, .1), 'can': (.5, .5, .45),
          'tin': (.55, .15, .12), 'key': (.7, .6, .25), 'fuse': (.75, .7, .6), 'battery': (.15, .3, .5), 'flashlight': (.12, .12, .13),
          'page': (.75, .7, .55), 'note': (.78, .75, .62), 'pillow': (.6, .58, .5), 'toy': (.6, .2, .2), 'box': (.45, .33, .2),
          'chair': (.42, .27, .15), 'stool': (.4, .28, .16), 'sidetable': (.35, .22, .12), 'pot': (.35, .18, .1), 'matches': (.6, .15, .1),
          'pen': (.1, .1, .3), 'musicbox': (.35, .2, .12), 'lantern': (.3, .3, .3), 'doll': (.7, .6, .55), 'radio': (.2, .2, .22),
          'bucket': (.4, .42, .45), 'photo': (.55, .5, .45)}
MATS = {'glass': M_MATTE, 'metal': M_METAL, 'wood': M_WOOD, 'soft': M_FABRIC}


def build_prop_mesh(kind, color=None):
    hx, hy, hz = KINDS[kind][0]
    mb = MeshBuilder()
    col = color or COLORS[kind]
    cls = KINDS[kind][2]
    mat = MATS[cls]
    if kind in ('cup', 'can', 'bottle', 'vase', 'pot', 'bucket', 'lantern'):
        mb.cyl(0, 0, -hz, hx, hz * 2, col, mat, 9)
        if kind == 'bottle':
            mb.cyl(0, 0, hz * .55, hx * .4, hz * .45, col, mat, 8)
    elif kind == 'chair':
        mb.bounds(-.2, -.2, -.03, .2, .2, .01, col, M_WOOD)
        for dx in (-.17, .17):
            for dy in (-.17, .17):
                mb.bounds(dx - .02, dy - .02, -.45, dx + .02, dy + .02, -.03, col, M_WOOD)
        mb.bounds(-.2, .16, 0, .2, .2, .45, col, M_WOOD)
    elif kind == 'stool':
        mb.bounds(-.17, -.17, .24, .17, .17, .3, col, M_WOOD)
        for dx in (-.13, .13):
            for dy in (-.13, .13):
                mb.bounds(dx - .02, dy - .02, -.3, dx + .02, dy + .02, .24, col, M_WOOD)
    elif kind == 'sidetable':
        mb.bounds(-.25, -.25, .2, .25, .25, .25, col, M_WOOD)
        for dx in (-.2, .2):
            for dy in (-.2, .2):
                mb.bounds(dx - .025, dy - .025, -.25, dx + .025, dy + .025, .2, col, M_WOOD)
    elif kind == 'flashlight':
        mb.bounds(-.09, -.02, -.02, .04, .02, .02, col, M_RUBBER)
        mb.bounds(.04, -.03, -.03, .09, .03, .03, (.6, .6, .6), M_METAL)
    elif kind == 'doll':
        mb.bounds(-.05, -.03, -.13, .05, .03, .03, (.5, .25, .3), M_FABRIC)
        mb.blob(0, 0, .08, .05, col, M_PAPER, 7, 4)
    elif kind in ('page', 'note', 'photo'):
        mb.bounds(-hx, -hy, -hz, hx, hy, hz, col, M_PAPER)
    else:
        mb.bounds(-hx, -hy, -hz, hx, hy, hz, col, mat)
    return mb


class Prop(Inter):
    def __init__(self, g, spec, frozen=False):
        kind = spec['kind']
        self.kind = kind
        self.spec = spec
        self.item_id = spec.get('item')
        self.store = spec.get('store', bool(self.item_id))
        self.half_ext = KINDS[kind][0]
        self.mass = KINDS[kind][1]
        self.cls = KINDS[kind][2]
        title = spec.get('title') or {'cup': 'Чашка', 'bottle': 'Бутылка', 'vase': 'Ваза', 'book': 'Книга', 'can': 'Банка', 'tin': 'Жестяная банка',
                                       'key': 'Ключ', 'fuse': 'Предохранитель', 'battery': 'Батарейки', 'flashlight': 'Фонарик', 'page': 'Вырванная страница',
                                       'note': 'Записка', 'pillow': 'Подушка', 'toy': 'Игрушка', 'box': 'Коробка', 'chair': 'Стул', 'stool': 'Табурет',
                                       'sidetable': 'Столик', 'pot': 'Горшок', 'matches': 'Спички', 'pen': 'Ручка', 'musicbox': 'Музыкальная шкатулка',
                                       'lantern': 'Фонарь', 'doll': 'Кукла', 'radio': 'Рация', 'bucket': 'Ведро', 'photo': 'Фотография'}[kind]
        self.title = title
        hx, hy, hz = self.half_ext
        super().__init__(g, spec['pos'], (max(hx, .09), max(hy, .09), max(hz, .09)), title)
        self.node_visual = build_prop_mesh(kind, spec.get('color')).build('prop_' + kind)
        self.container = None
        self.held = False
        self.frozen = frozen
        self.alive = True
        self.last_v = Vec3(0, 0, 0)
        self.last_hit = 0
        self.body = BulletRigidBodyNode('prop')
        self.body.addShape(BulletBoxShape(Vec3(*self.half_ext)))
        self.body.setMass(0 if frozen else self.mass)
        self.body.setFriction(.8)
        self.body.setRestitution(.2)
        self.body.setLinearDamping(.05)
        self.body.setAngularDamping(.3)
        self.body.setCcdMotionThreshold(1e-7)
        self.body.setCcdSweptSphereRadius(min(self.half_ext) * .8)
        self.np = g.scene.root.attachNewNode(self.body)
        self.np.setPos(*spec['pos'])
        if 'h' in spec:
            self.np.setH(spec['h'])
        self.node_visual.reparentTo(self.np)
        g.phys.world.attachRigidBody(self.body)
        self.np.setPythonTag('prop', self)

    def label(self, g):
        if self.held:
            return None
        return ('Взять: ' if self.store else 'Взять: ') + self.title

    def sync_inter(self):
        p = self.np.getPos()
        self.pos = Vec3(p)

    def use(self, g, who=None):
        g.pick_prop(self)

    def freeze(self, f):
        self.frozen = f
        self.body.setMass(0 if f else self.mass)
        if not f:
            self.body.setActive(True)

    def destroy(self):
        self.alive = False
        self.enabled = False
        try:
            self.g.phys.world.removeRigidBody(self.body)
        except Exception:
            pass
        self.np.removeNode()
        if self in self.g.inters:
            self.g.inters.remove(self)


class Phys:
    def __init__(self, g):
        self.g = g
        self.world = BulletWorld()
        self.world.setGravity(Vec3(0, 0, -9.81))
        self.props = []
        self.statics = []
        self.door_bodies = {}
        self._build_static()
        self.held = None

    def _box(self, x0, y0, z0, x1, y1, z1, tag='static'):
        n = BulletRigidBodyNode(tag)
        sx, sy, sz = max(x1 - x0, .05), max(y1 - y0, .05), max(z1 - z0, .05)
        n.addShape(BulletBoxShape(Vec3(sx / 2, sy / 2, sz / 2)))
        n.setFriction(.8)
        n.setRestitution(.2)
        np = self.g.base.render.attachNewNode(n)
        np.setPos((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)
        self.world.attachRigidBody(n)
        return np, n

    def _build_static(self):
        g = self.g
        pl = BulletRigidBodyNode('ground')
        pl.addShape(BulletPlaneShape(Vec3(0, 0, 1), 0))
        pl.setFriction(.8)
        np = g.base.render.attachNewNode(pl)
        self.world.attachRigidBody(pl)
        self.statics.append(np)
        for c in g.colliders:
            if c['tag'] in ('door', 'void'):
                continue
            z0 = c['z0']; z1 = c['z1']
            if z1 - z0 < .02:
                continue
            self.statics.append(self._box(c['x0'], c['y0'], z0, c['x1'], c['y1'], z1)[0])
        # перекрытие этажа
        W, D = 13.5, 11.5
        self.statics.append(self._box(1.2, 0, 2.7, W, D, 3.0)[0])
        self.statics.append(self._box(0, 5.2, 2.7, 1.2, D, 3.0)[0])
        self.statics.append(self._box(0, 0, 2.7, 1.2, .8, 3.0)[0])
        self.statics.append(self._box(0, 0, 5.7, W, D, 6.0)[0])
        # лестница (наклонная плита)
        np2, n2 = self._box(-.6, -3, -.05, .6, 3, .05)
        np2.setPos(.6, 3.0, 1.5)
        np2.setP(math.degrees(math.atan2(3.0, 4.4)))
        self.statics.append(np2)
        # терраса второго этажа (пол)
        self.statics.append(self._box(9.4, D, 2.7, W + .2, 14.6, 3.0)[0])

    def door_changed(self, door):
        closed = door.ang < 24
        has = door in self.door_bodies
        if closed and not has:
            c = door.collider
            np, n = self._box(c['x0'], c['y0'], c['z0'], c['x1'], c['y1'], c['z1'], 'door')
            self.door_bodies[door] = np
        elif not closed and has:
            np = self.door_bodies.pop(door)
            self.world.removeRigidBody(np.node())
            np.removeNode()

    def spawn_prop(self, spec, frozen=False):
        p = Prop(self.g, spec, frozen)
        self.props.append(p)
        return p

    def remove_prop(self, p):
        if p in self.props:
            self.props.remove(p)
        p.destroy()

    def update(self, dt):
        g = self.g
        self.world.doPhysics(dt, 6, 1.0 / 120)
        pp = g.player.pos
        now = g.t
        for p in list(self.props):
            if not p.alive:
                continue
            p.sync_inter()
            if p.frozen:
                continue
            v = p.body.getLinearVelocity()
            dv = (v - p.last_v).length()
            p.last_v = Vec3(v)
            if dv > 2.2 and now - p.last_hit > .15 and not p.held:
                p.last_hit = now
                vol = min(1.3, dv / 6.0)
                g.sound('hit_' + p.cls, p.np.getPos(), vol, variants=2)
                g.noise(p.np.getPos(), min(16, 3 + dv * 2.2))
                if p.cls == 'glass' and dv > 5.5 and p.kind in ('cup', 'bottle', 'vase'):
                    g.sound('shatter', p.np.getPos(), .9)
                    self.remove_prop(p)
                    continue
            # игрок толкает предметы
            dx, dy = p.np.getX() - pp.x, p.np.getY() - pp.y
            d = math.hypot(dx, dy)
            if d < .62 and abs(p.np.getZ() - (pp.z + .6)) < 1.1 and not p.held:
                sp = g.player.speed_now
                if sp > .2:
                    imp = Vec3(dx / (d + 1e-3), dy / (d + 1e-3), .02) * (sp * p.mass * .7)
                    p.body.setActive(True)
                    p.body.applyCentralImpulse(imp * min(1.0, dt * 60) * .12)
            if p.np.getZ() < -3:
                p.np.setPos(p.spec['pos'])
                p.body.setLinearVelocity(Vec3(0, 0, 0))
        # удерживаемый предмет
        h = self.held
        if h:
            if not h.alive:
                self.held = None
            else:
                cam = g.base.camera
                eye = cam.getPos(g.base.render)
                fwd = g.base.render.getRelativeVector(cam, Vec3(0, 1, 0))
                dist = 1.15
                wd = g.ray_wall(eye, fwd, 1.5)
                if wd is not None:
                    dist = max(.45, wd - .25)
                target = eye + fwd * dist + Vec3(0, 0, -.12)
                pos = h.np.getPos()
                delta = target - pos
                if delta.length() > 2.6:
                    self.drop()
                else:
                    vmax = 9.0 / (1 + h.mass * .25)
                    vel = delta * 14
                    if vel.length() > vmax:
                        vel = vel / vel.length() * vmax
                    h.body.setLinearVelocity(vel)
                    av = h.body.getAngularVelocity()
                    h.body.setAngularVelocity(av * .8)
                    h.body.setActive(True)

    def grab(self, p):
        if self.held:
            return
        self.held = p
        p.held = True
        if p.frozen:
            p.freeze(False)
        p.body.setLinearDamping(.6)
        p.body.setAngularDamping(.9)
        c = p.container
        if c:
            c[0].taken_item(c[1])
            p.container = None
        self.g.sound('pickup', p.np.getPos(), .5)

    def drop(self, throw=False):
        h = self.held
        if not h:
            return
        self.held = None
        h.held = False
        h.body.setLinearDamping(.05)
        h.body.setAngularDamping(.3)
        if throw:
            cam = self.g.base.camera
            fwd = self.g.base.render.getRelativeVector(cam, Vec3(0, 1, 0))
            v = fwd * (11.0 / (1 + h.mass * .35))
            h.body.setLinearVelocity(v + Vec3(0, 0, 1.0))
            h.body.setAngularVelocity(Vec3(random.uniform(-6, 6), random.uniform(-6, 6), random.uniform(-6, 6)))
            self.g.noise(h.np.getPos(), 4)
        else:
            h.body.setLinearVelocity(h.body.getLinearVelocity() * .3)
