"""Главное приложение: игровой цикл, игрок, взаимодействие, погода, страх, сохранения."""
import math
import os
import sys
import json
import random
from panda3d.core import (loadPrcFileData, Vec3, Vec4, Point3, WindowProperties, ClockObject, BitMask32, NodePath,
                          AmbientLight, TextNode, KeyboardButton, ButtonRegistry, LVecBase4f)
from direct.showbase.ShowBase import ShowBase
from direct.showbase.DirectObject import DirectObject

import settings as ST
import audio as AU
from house import House, LZ, W, D, STAIR
from furnish import furnish
from meshbuilder import *
from objects import *
import story as SY


def prc_setup(S):
    w, h = S['res'].split('x')
    loadPrcFileData('', 'window-title 251: Гостевая книга\n'
                        'win-size %s %s\n' % (w, h) +
                    ('fullscreen %d\n' % (1 if S['fullscreen'] else 0)) +
                    'sync-video %d\n' % (1 if S['vsync'] else 0) +
                    'textures-power-2 none\naudio-library-name p3openal_audio\n'
                    'framebuffer-multisample 0\nnotify-level warning\ndefault-directnotify-level warning\n'
                    'show-frame-rate-meter 0\nbullet-filter-algorithm groups-mask\n')


class Player:
    R = .28

    def __init__(self, g):
        self.g = g
        self.pos = Vec3(2.1, -3.2, 0)
        self.yaw = 0.0
        self.pitch = 0.0
        self.vel = Vec3(0, 0, 0)
        self.crouch = 0.0
        self.stamina = 1.0
        self.bob = 0.0
        self.step_t = 0.0
        self.speed_now = 0.0
        self.hidden = False
        self.hide_pos = Vec3(0, 0, 0)
        self.hide_kind = None
        self.hide_spec = None
        self.holding_breath = False
        self.breath = 1.0
        self.in_room7 = False
        self.eye_z = 1.65
        self.running = False
        self.landed = 0.0
        self.shake = 0.0

    def eye(self):
        return Vec3(self.pos.x, self.pos.y, self.pos.z + self.eye_z)

    def forward(self):
        h, p = math.radians(self.yaw), math.radians(self.pitch)
        return Vec3(-math.sin(h) * math.cos(p), math.cos(h) * math.cos(p), math.sin(p))

    def teleport(self, pos, yaw):
        self.pos = Vec3(pos)
        self.yaw = yaw
        self.vel = Vec3(0, 0, 0)


class Weather:
    def __init__(self, g):
        self.g = g
        self.rain = .7
        self.rain_t = 0
        self.phase = 'normal'
        self.phase_t = 40.0
        self.wind = .5
        self.gust = 0
        self.flash = 0.0
        self.flash_seq = []
        self.next_flash = random.uniform(14, 28)
        self.thunder_q = []
        self.muted = False

    def force_flash(self, n=1):
        for i in range(n):
            self.flash_seq.append((i * .35, 1.0 - .2 * i))
        self.flash_t = 0
        self._schedule_thunder(random.uniform(.6, 3.0))

    def set_muted(self, m):
        self.muted = m

    def _schedule_thunder(self, delay):
        self.thunder_q.append(delay)

    def update(self, dt):
        g = self.g
        self.phase_t -= dt
        if self.phase_t <= 0:
            self.phase = random.choice(['normal', 'normal', 'lull', 'downpour', 'downpour'])
            self.phase_t = random.uniform(40, 110)
        tr = {'normal': .65, 'lull': .28, 'downpour': 1.0}[self.phase]
        self.rain += (tr - self.rain) * min(1, dt * .12)
        self.gust -= dt
        if self.gust < 0 and random.random() < dt * .06:
            self.gust = random.uniform(2, 5)
        tw = .35 + .25 * math.sin(g.t * .09) + (.45 if self.gust > 0 else 0) + (.25 if self.phase == 'downpour' else 0)
        self.wind += (tw - self.wind) * min(1, dt * .8)
        # молнии
        self.next_flash -= dt * (1.6 if self.phase == 'downpour' else 1.0)
        if self.next_flash <= 0 and not self.muted:
            n = random.choice((1, 1, 2, 2, 3))
            self.force_flash(n)
            self.next_flash = random.uniform(18, 55)
        # огибающая вспышки
        if self.flash_seq:
            self.flash_t = getattr(self, 'flash_t', 0) + dt
        f = 0.0
        keep = []
        for (t0, peak) in self.flash_seq:
            tt = self.flash_t - t0
            if tt < 0:
                keep.append((t0, peak))
                f = max(f, 0)
                continue
            if tt < .5:
                f = max(f, peak * math.exp(-tt * 8) * (.7 + .3 * math.sin(tt * 90)))
                keep.append((t0, peak))
        self.flash_seq = keep
        if not keep:
            self.flash_t = 0
        self.flash = f
        # гром
        q = []
        for d in self.thunder_q:
            d -= dt
            if d <= 0:
                g.sound('thunder', None, random.uniform(.55, 1.0), variants=3, cat='amb', muffle=False)
            else:
                q.append(d)
        self.thunder_q = q


class Game(ShowBase):
    LZ = LZ
    SHADOW_BIT = BitMask32.bit(2)

    def __init__(self, selftest=False):
        self.S = ST.load()
        prc_setup(self.S)
        ShowBase.__init__(self)
        self.base = self
        self.selftest = selftest
        self.disableMouse()
        self.t = 0.0
        self.state = 'loading'
        self.mode = 'story'
        self.paused_for_ui = False
        self.timers = []
        self.player = Player(self)
        self.net = None
        self.story = None
        self.inventory = {}
        self.notes_found = []
        self.flags = set()
        self.power = {'main': True, 'up': True, 'none': False}
        self.fear = 0.0
        self.fear_spike = 0.0
        self.tension = 0.0
        self.difficulty = self.S['difficulty']
        self.flash_state = dict(have=False, on=False, battery=1.0, flick=0.0)
        self.flash_dir = Vec3(0, 1, 0)
        self.held_prev = False
        self.picked = set()
        self.keys_prev = {}
        self.mouse_ready = False
        self.hint_cd = 0
        self.ui = None
        self.dead_t = 0
        self.checkpoint = (Vec3(2.1, -3.2, 0), 0)
        self.hide_prev = None
        self.camera_shake = 0.0
        self.bob_t = 0.0
        self.loop_nodes = {}
        self.accept('window-event', self.on_window)
        self.setBackgroundColor(0, 0, 0)
        self.ui = None
        self._boot()

    # ------------------------------------------------------------------ запуск
    def _boot(self):
        from ui import UI
        self.ui = UI(self)
        self.ui.loading('Загрузка звуков…', 0)
        AU.generate_if_needed(lambda p: self.ui.loading('Подготовка звуков…', p))
        self.ui.loading('Строим дом 251 N Main St…', .3)
        self.house = House()
        furnish(self.house)
        SY.build_room7(self.house)
        self.colliders = self.house.colliders
        self.colliders.append(dict(x0=0, y0=5.2, x1=1.2, y1=5.35, z0=0, z1=2.2, tag='rail'))
        self.ui.loading('Материалы и свет…', .6)
        from scene import Scene
        self.scene = Scene(self, self.house, self.S)
        self.scene.init_post()
        self.apply_settings('all')
        self.inters = []
        self.by_id = {}
        from physics import Phys
        self.phys = Phys(self)
        self.audio = AU.AudioSys(self, self.S)
        self.audio.occlusion = self.occlusion
        self.audio.room_kind = self.room_kind
        self.ui.loading('Расставляем мебель…', .8)
        self.doors = {}
        for sp in self.house.doors:
            d = Door(self, sp)
            self.doors[sp['name']] = d
            self.phys.door_changed(d)
        self.lights = [Light(self, s) for s in self.house.lights]
        self.switches = [Switch(self, s, 'sw%d' % i) for i, s in enumerate(self.house.switches)]
        self.containers = {}
        for s in self.house.containers:
            self.containers[s['id']] = Container(self, s)
        self.hides = [HideSpot(self, s) for s in self.house.hides]
        self.weather = Weather(self)
        from entity import Entity, Director
        self.entity = Entity(self)
        self.entity.setup()
        self.director = Director(self)
        self.director.setup()
        self._viewmodel()
        self._init_audio_loops()
        self.root_np = self.scene.root
        self.ui.loading_done()
        self.state = 'menu'
        self.ui.main_menu()
        self.taskMgr.add(self.update, 'update')
        self.keymap_build()
        self.accept('escape', self.on_escape)
        self.accept('mouse1', self.on_mouse1)

    def _viewmodel(self):
        mb = MeshBuilder()
        # фонарик и руки
        mb.cyl(0, 0, 0, .028, .2, (.1, .1, .11), M_RUBBER, 8)
        self.vm = self.camera.attachNewNode('vm')
        self.vm_fl = self.vm.attachNewNode('fl')
        n = mb.build('fl')
        n.reparentTo(self.vm_fl)
        n.setP(-90)
        n.setPos(0, 0, 0)
        head = MeshBuilder()
        head.cyl(0, 0, .0, .04, .05, (.55, .55, .5), M_METAL, 8)
        hn = head.build('flhead')
        hn.reparentTo(self.vm_fl)
        hn.setP(-90)
        hn.setPos(0, .2, 0)
        for sd in (-1, 1):
            arm = MeshBuilder()
            arm.bounds(-.035, -.35, -.035, .035, .0, .035, (.07, .06, .06), M_FABRIC)
            arm.bounds(-.03, -.0, -.03, .03, .1, .03, (.6, .5, .45), M_PAPER)
            an = arm.build('arm')
            an.reparentTo(self.vm)
            an.setPos(sd * .22, .26, -.26)
            an.setH(-sd * 8)
            an.setP(14)
            if sd < 0:
                self.arm_l = an
            else:
                self.arm_r = an
        self.vm_fl.setPos(.2, .32, -.2)
        self.vm.setPos(0, 0, 0)
        self.vm.setLightOff()
        self.vm.setColorScale(.5, .5, .55, 1)
        self.vm_base = Vec3(0, 0, 0)
        self.vm_off = 0.0
        self.vm.hide(self.SHADOW_BIT)

    def _init_audio_loops(self):
        a = self.audio
        a.start_loop('rain_out', 'rain_out', 0.0)
        a.start_loop('rain_in', 'rain_in', 0.0)
        a.start_loop('wind', 'wind', 0.0)
        a.start_loop('heart', 'heartbeat', 0.0, 'fx')
        a.start_loop('drone', 'drone', 0.0, 'music')
        self.fridge_node = self.scene.root.attachNewNode('fridge')
        self.fridge_node.setPos(8.6, 10.4, 1.0)
        a.loop3d('fridge', 'fridge', self.fridge_node, .35, 1.5, 9)
        self.a_loops3d = {}

    def keymap_build(self):
        self.reg = ButtonRegistry.ptr()

    # ------------------------------------------------------------------ служебное
    def quit(self):
        ST.save(self.S)
        if self.net:
            self.net.close()
        sys.exit(0)

    def after(self, sec, fn):
        self.timers.append([sec, fn])

    def set_cursor(self, visible):
        wp = WindowProperties()
        wp.setCursorHidden(not visible)
        wp.setMouseMode(WindowProperties.M_absolute)
        self.win.requestProperties(wp)
        self.mouse_ready = False
        if not visible:
            self.center_mouse()

    def center_mouse(self):
        if self.win.getXSize() > 0:
            self.win.movePointer(0, self.win.getXSize() // 2, self.win.getYSize() // 2)

    def on_window(self, win):
        pass

    def sound(self, name, pos=None, vol=1.0, **kw):
        if self.state in ('loading',):
            return None
        if pos is not None and not isinstance(pos, Vec3):
            pos = Vec3(*pos)
        return self.audio.play(name, pos, vol, **kw)

    def noise(self, pos, radius):
        e = self.entity
        if e.state == 'hunt' and not self.player.hidden:
            if (Vec3(pos.x, pos.y, 0) - Vec3(e.pos.x, e.pos.y, 0)).length() < radius * 1.6:
                e.known = Vec3(pos) + Vec3(random.uniform(-1, 1), random.uniform(-1, 1), 0)
                e.repath_t = 0
                e.nolos_t = max(0, e.nolos_t - 8)

    def think(self, text, dur=3.5):
        self.ui.think(text, dur)

    def flag(self, f):
        return f in self.flags

    def set_flag(self, f):
        self.flags.add(f)

    def sync_flag(self, f):
        self.net_event('flag', f, True)

    def after_now(self):
        pass

    # ------------------------------------------------------------------ инвентарь
    def has_item(self, i):
        return self.inventory.get(i, 0) > 0

    def add_item(self, i, n=1):
        self.inventory[i] = self.inventory.get(i, 0) + n
        if i == 'flashlight':
            self.flash_state['have'] = True

    def remove_item(self, i, n=1):
        if self.inventory.get(i, 0) > 0:
            self.inventory[i] -= n
            if self.inventory[i] <= 0:
                del self.inventory[i]

    def read_note(self, nid):
        title, text = SY.NOTES[nid]
        if nid not in self.notes_found:
            self.notes_found.append(nid)
        self.ui.show_note(title, text)
        self.net_event('note', nid, None)

    def pick_prop(self, p):
        sp = p.spec
        if sp.get('note'):
            self.read_note(sp['note'])
            self.phys.remove_prop(p)
            return
        if p.item_id == 'chal':
            self.sound('pickup', p.np.getPos(), .7)
            self.picked.add(tuple(sp['pos']))
            self.phys.remove_prop(p)
            self.story.chal_progress('item')
            return
        if p.item_id:
            iid = p.item_id
            if iid.startswith('page_') and self.has_item(iid):
                return
            self.add_item(iid)
            self.sound('pickup', p.np.getPos(), .7)
            title = SY.ITEMS.get(iid, (p.title,))[0] if not iid.startswith('page_') else p.title
            self.think('Взял: ' + title, 3)
            if p.container:
                p.container[0].taken_item(p.container[1])
                self.net_event('state', p.container[0].nid, p.container[0].get_state())
            self.picked.add(tuple(sp['pos']))
            self.phys.remove_prop(p)
            if iid == 'flashlight':
                self.flash_state['on'] = False
                self.think('Фонарик. Включается на F.', 4)
            if iid.startswith('page_'):
                self.story.on_page(int(iid.split('_')[1]))
            if iid == 'musicbox':
                self.sound('musicbox', p.np.getPos(), 1.0)
                self.think('Шкатулка заиграла сама.', 4)
                self.director.cooldown(12)
            self.story.progress_t = 0
            return
        self.phys.grab(p)

    # ------------------------------------------------------------------ состояние
    def objective_changed(self):
        self.ui.objective(self.story.objective_text() if self.story else '')

    def set_objective_text(self, t):
        self.ui.obj_t.setText(('▪ ' + t) if t else '')

    def set_objective_hint(self, k):
        pass

    def set_stage_end(self):
        self.story.stage = 'end'

    def set_stage_flag_entered(self):
        self.story.entered = True

    def circuit_on(self, c):
        return self.power.get(c, False)

    def set_circuit_flicker(self, c, t):
        for l in self.lights:
            if l.circuit == c:
                l.flicker = t

    def power_restored(self):
        for l in self.lights:
            l.flicker = random.uniform(1.0, 2.2)
        self.sound('crackle', None, .8)
        self.weather.force_flash(1)
        self.story.on_power_restored()

    def on_door_unlocked(self, d):
        pass

    def on_door_event(self, d, opening):
        if opening:
            self.noise(d.pos, 5)

    def player_in_door_way(self, d):
        p = self.player.pos
        dd = d.dir_at(d.ang)
        for k in range(5):
            f = k / 4.0
            x, y = d.hx + dd[0] * d.w * f, d.hy + dd[1] * d.w * f
            if (p.x - x) ** 2 + (p.y - y) ** 2 < .45 ** 2 and abs(p.z - d.z0) < 1.5:
                return True
        return False

    def objective_hint_dummy(self):
        pass

    def add_fear(self, v):
        self.fear_spike = min(1.0, self.fear_spike + v)

    def music_start(self, name):
        self.audio.set_loop(name, .6)

    def start_loop3d(self, key, name, node, vol):
        self.audio.loop3d(key, name, node, vol, 1.5, 14, 'fx')

    def set_loop_target(self, key, v):
        self.audio.set_loop(key, v)

    # ------------------------------------------------------------------ геометрия / столкновения
    def point_blocked(self, x, y, z):
        for c in self.colliders:
            if c.get('off'):
                continue
            if c['z0'] < z + 1.5 and c['z1'] > z + .3 and c['x0'] < x < c['x1'] and c['y0'] < y < c['y1']:
                return True
        return False

    def los(self, a, b):
        d = b - a
        L = d.length()
        if L < 1e-3:
            return True
        d /= L
        for c in self.colliders:
            if c.get('off') or c['tag'] == 'window':
                continue
            if c['z1'] - c['z0'] < .05:
                continue
            t = ray_aabb(a, d, (c['x0'], c['y0'], c['z0']), (c['x1'], c['y1'], c['z1']))
            if t is not None and t < L - .05:
                return False
        return True

    def ray_wall(self, o, d, maxd):
        best = None
        for c in self.colliders:
            if c.get('off') or c['z1'] - c['z0'] < .05:
                continue
            t = ray_aabb(o, d, (c['x0'], c['y0'], c['z0']), (c['x1'], c['y1'], c['z1']))
            if t is not None and t < maxd and (best is None or t < best):
                best = t
        return best

    def occlusion(self, pos):
        cam = self.camera.getPos(self.render)
        d = pos - cam
        L = d.length()
        if L < 1:
            return 0
        d /= L
        n = 0
        for c in self.colliders:
            if c.get('off') or c['tag'] in ('window', 'furn', 'tree', 'fence') or c['z1'] - c['z0'] < 1.5:
                continue
            t = ray_aabb(cam, d, (c['x0'], c['y0'], c['z0']), (c['x1'], c['y1'], c['z1']))
            if t is not None and t < L:
                n += 1
        return n

    def indoors(self, pos):
        return 0 <= pos.x <= W and 0 <= pos.y <= D

    def room_kind(self):
        p = self.player.pos
        if not self.indoors(p):
            return 'outside'
        r = self.house.room_at(0 if p.z < 1.7 else 1, p.x, p.y)
        if r and r.name in ('foyer', 'great', 'dining', 'loft', 'hall2', 'kitchen', 'landing'):
            return 'large'
        return 'small'

    def surface_at(self, p):
        if STAIR['x0'] <= p.x <= STAIR['x1'] and STAIR['y0'] <= p.y <= STAIR['y1']:
            return 'stairs'
        if self.player.in_room7:
            return 'wood'
        if not self.indoors(p):
            if p.y < -2.4 or p.y > 14.6 or p.x > 33:
                return 'gravel'
            if -2.4 <= p.y <= 0 and -.5 <= p.x <= 8.2:
                return 'wood'
            if 8.9 <= p.x <= 13.7 and D <= p.y <= 14.6:
                return 'wood'
            return 'grass'
        r = self.house.room_at(0 if p.z < 1.7 else 1, p.x, p.y)
        if r:
            return {M_CARPET: 'carpet', M_TILE: 'tile'}.get(r.fmat, 'wood')
        return 'wood'

    def floor_z(self, x, y, cur):
        if STAIR['x0'] - .02 <= x <= STAIR['x1'] + .02 and STAIR['y0'] <= y <= STAIR['y1']:
            return (y - STAIR['y0']) / (STAIR['y1'] - STAIR['y0']) * LZ[1]
        if cur > 1.7:
            if 0 <= x <= W and 0 <= y <= D or (9.4 <= x <= W + .2 and D <= y <= 14.6):
                return LZ[1]
            return 0.0
        return 0.0

    def move_player(self, pos, dx, dy):
        R = Player.R
        for axis in (0, 1):
            if axis == 0:
                pos.x += dx
            else:
                pos.y += dy
            for _ in range(2):
                for c in self.colliders:
                    if c.get('off'):
                        continue
                    if c['z0'] >= pos.z + 1.7 or c['z1'] <= pos.z + .35:
                        continue
                    cx = min(max(pos.x, c['x0']), c['x1'])
                    cy = min(max(pos.y, c['y0']), c['y1'])
                    ddx, ddy = pos.x - cx, pos.y - cy
                    d2 = ddx * ddx + ddy * ddy
                    if d2 < R * R:
                        if d2 > 1e-8:
                            d = math.sqrt(d2)
                            pos.x += ddx / d * (R - d)
                            pos.y += ddy / d * (R - d)
                        else:
                            # центр внутри прямоугольника — выталкиваем по кратчайшей оси
                            opts = [(pos.x - c['x0'], -1, 0), (c['x1'] - pos.x, 1, 0), (pos.y - c['y0'], 0, -1), (c['y1'] - pos.y, 0, 1)]
                            m = min(opts)
                            pos.x += m[1] * (m[0] + R)
                            pos.y += m[2] * (m[0] + R)
        pos.x = min(max(pos.x, -13), 32.5)
        pos.y = min(max(pos.y, -3.8), 25.5) if not self.player.in_room7 else pos.y

    # ------------------------------------------------------------------ ввод
    def key_down(self, name):
        k = self.S['keys'][name]
        try:
            h = self.reg.findButton(k)
            return self.mouseWatcherNode.isButtonDown(h)
        except Exception:
            return False

    def key_pressed(self, name):
        cur = self.key_down(name)
        prev = self.keys_prev.get(name, False)
        self.keys_prev[name] = cur
        return cur and not prev

    def on_escape(self):
        if self.state == 'play':
            if self.paused_for_ui or self.ui.overlay:
                self.ui.close_overlay()
            else:
                self.pause()
        elif self.state == 'paused':
            self.resume()

    def on_mouse1(self):
        if self.state == 'play' and not self.paused_for_ui and self.phys.held:
            self.phys.drop(throw=True)

    def pause(self):
        if self.net is None:
            self.state = 'paused'
        else:
            self.state = 'paused'
        self.ui.pause_menu()

    def resume(self):
        self.ui.clear_menu()
        self.state = 'play'
        self.set_cursor(False)

    # ------------------------------------------------------------------ старт игры
    def start_game(self, mode, cont=False, coop=False):
        self.ui.clear_menu()
        self.ui.loading('Готовим ночь…')
        self.mode = mode
        self.difficulty = self.S['difficulty']
        self.clear_world_state()
        self.story = SY.Story(self)
        self.story.setup('coop' if coop else mode)
        self.entity.state = 'off'
        self.entity.root.hide()
        self.entity.unlocked = mode == 'free' and False
        if mode == 'free':
            self.entity.unlocked = False
        for l in self.lights:
            l.on = l.power > 0
        # свободное исследование: стартуем внутри
        p = self.player
        p.in_room7 = False
        if mode == 'free':
            p.teleport(Vec3(2.0, 2.0, 0), 0)
        else:
            p.teleport(Vec3(2.1, -3.0, 0), 0)
        self.checkpoint = (Vec3(p.pos), p.yaw)
        self.flash_state = dict(have=False, on=False, battery=1.0, flick=0.0)
        if mode in ('free',) or mode.startswith('chal'):
            self.add_item('flashlight')
        if cont:
            self.load_save()
        self.ui.loading_done()
        self.ui.hud.show()
        self.ui.set_dot(self.S['dot'])
        self.objective_changed()
        self.state = 'play'
        self.set_cursor(False)
        self.weather.muted = False
        self.audio.set_loop('drone', 0)
        self.ui.fade_a = 1.0
        self.ui.fade_to(0.0, .5)
        if mode == 'story' or mode == 'nohints' or coop:
            self.after(3.0, lambda: self.think('Жалоба: «в доме на одну спальню больше, чем в договоре». Надо проверить.', 6))

    def clear_world_state(self):
        for p in list(self.phys.props):
            self.phys.remove_prop(p)
        self.inventory = {}
        self.notes_found = []
        self.flags = set()
        self.picked = set()
        self.power = {'main': True, 'up': True, 'none': False}
        self.timers = []
        for d in self.doors.values():
            d.ang = d.target = 0
            d.stuck = False
            d.locked = d.spec.get('key')
            d._apply()
            self.phys.door_changed(d)
        for c in self.containers.values():
            c.target = c.open_amt = 0
            c.taken = set()
            c.spawned = []
            c.locked = c.spec.get('locked')
            if c.kind == 'drawer':
                c.node.setPos(c.base)
            else:
                c.pivot.setH(c.spec['h'])
        for i in list(self.inters):
            if i.nid and (i.nid.startswith('note_') or i.nid in ('breaker', 'subbreaker', 'guestbook', 'door7') or i.nid.startswith('r7_')):
                self.inters.remove(i)
                self.by_id.pop(i.nid, None)
        self.phys.held = None
        self.fear = self.fear_spike = self.tension = 0
        self.ui.close_overlay()

    # ------------------------------------------------------------------ укрытия
    def enter_hide(self, h):
        p = self.player
        if self.entity.state == 'hunt' and self.entity.in_view() and (self.entity.pos - p.pos).length() < 5:
            self.think('Оно смотрит прямо на тебя!', 2)
        spec = h.spec
        p.hidden = True
        p.hide_spec = spec
        p.hide_kind = h.kind
        p.hide_pos = Vec3(*spec['pos'])
        p.pre_hide = Vec3(p.pos)
        e = spec['enter']
        p.pos = Vec3(e[0], e[1], e[2])
        p.yaw = spec['h']
        p.pitch = 0
        self.sound('door_close', p.pos, .5)
        self.ui.set_hide_overlay(h.kind)
        self.ui.prompt('')
        self.think('Тихо. Пробел — задержать дыхание. E — выйти.', 4)
        self.net_event('hide', spec['id'], True)

    def exit_hide(self):
        p = self.player
        if not p.hidden:
            return
        p.hidden = False
        p.holding_breath = False
        p.pos = Vec3(p.pre_hide)
        self.ui.set_hide_overlay(None)
        self.sound('door_open', p.pos, .5, variants=2)

    # ------------------------------------------------------------------ смерть
    def caught(self, ent, from_hide=False):
        if self.state != 'play':
            return
        self.state = 'dead'
        self.dead_t = 0
        p = self.player
        self.sound('stinger', None, 1.0, variants=2)
        self.sound('growl', None, .9)
        if self.phys.held:
            self.phys.drop()
        if from_hide:
            self.exit_hide()
        self.ui.fade_to(1.0, .9)
        self.camera_shake = 1.0
        self.ui_dead = self.ui.txt('Вас нашли.', (0, 0), .12, (.8, .1, .1, 1), self.ui.root, font=self.ui.serif)
        self.look_at_ent = Vec3(ent.pos.x, ent.pos.y, ent.pos.z + 1.6)
        self.after(3.2, self.respawn)

    def respawn(self):
        p = self.player
        self.ui_dead.destroy()
        e = self.entity
        e.state = 'off' if not p.in_room7 else 'angel'
        e.root.hide() if not p.in_room7 else None
        self.director.cooldown(90)
        if p.in_room7:
            ox, oy = self.house.room7_origin
            p.teleport(Vec3(ox + 2.5, oy + .9, 0), 0)
            e.spawn_angel(Vec3(ox + 2.5, oy + 5.2, 0))
            self.story.room7_caught += 1
            if self.story.fire:
                self.story.timer += 12
        else:
            pos, yaw = self.checkpoint
            p.teleport(pos, yaw)
        p.hidden = False
        self.ui.set_hide_overlay(None)
        self.state = 'play'
        self.ui.fade_to(0.0, .8)
        self.camera_shake = 0

    def ending(self, key, title, text):
        self.state = 'ending'
        self.ui.hud.hide()
        self.ui.set_hide_overlay(None)
        self.ui.end_card(title, text)
        self.ui.fade_a = 0
        self.ui.fade['frameColor'] = (0, 0, 0, 0)
        try:
            os.remove(ST.SAVE_PATH)
        except Exception:
            pass

    def to_menu(self):
        self.state = 'menu'
        self.clear_world_state()
        self.entity.state = 'off'
        self.entity.root.hide()
        self.player.in_room7 = False
        self.ui.main_menu()
        self.audio.set_loop('drone', 0)
        self.audio.set_loop('fire', 0)
        self.weather.muted = False

    # ------------------------------------------------------------------ сохранение
    def autosave(self):
        if self.mode not in ('story', 'nohints') or not self.story or self.story.ended:
            return
        try:
            d = self.story.autosave_data()
            d['picked'] = [list(x) for x in self.picked]
            d['taken'] = {k: list(c.taken) for k, c in self.containers.items()}
            d['pos'] = [self.player.pos.x, self.player.pos.y, self.player.pos.z]
            d['flash'] = dict(self.flash_state)
            d['locks'] = {k: d_.locked for k, d_ in self.doors.items()}
            d['stuck'] = {k: d_.stuck for k, d_ in self.doors.items()}
            with open(ST.SAVE_PATH, 'w', encoding='utf-8') as f:
                json.dump(d, f)
        except Exception:
            pass

    def load_save(self):
        try:
            with open(ST.SAVE_PATH, 'r', encoding='utf-8') as f:
                d = json.load(f)
        except Exception:
            return
        s = self.story
        s.stage = d['stage']
        s.pages = d['pages']
        self.inventory = d['inventory']
        self.notes_found = d['notes']
        self.flags = set(d['flags'])
        self.power = d['power']
        self.picked = set(tuple(x) for x in d.get('picked', []))
        for k, t in d.get('taken', {}).items():
            if k in self.containers:
                self.containers[k].taken = set(t)
        for k, v in d.get('locks', {}).items():
            self.doors[k].locked = v
        for k, v in d.get('stuck', {}).items():
            self.doors[k].stuck = v
        for p in list(self.phys.props):
            if tuple(p.spec['pos']) in self.picked:
                self.phys.remove_prop(p)
        self.flash_state = d.get('flash', self.flash_state)
        if 'flashlight' in self.inventory:
            self.flash_state['have'] = True
        if s.stage in ('book', 'pages', 'insert', 'room7', 'room7b'):
            s.guestbook_obj.enabled = True
            s.guestbook_node.show()
        if s.stage in ('room7', 'room7b') or self.flag('book_full'):
            s._reveal_door() if s.stage == 'room7' else None
        if s.stage in ('pages', 'insert', 'room7'):
            self.entity.unlock()
        pos = d.get('pos')
        if pos and s.stage != 'room7b':
            self.player.teleport(Vec3(*pos), 0)
        self.checkpoint = (Vec3(self.player.pos), self.player.yaw)
        self.objective_changed()

    def save_and_menu(self):
        self.autosave()
        self.ST_save()
        self.to_menu()

    def ST_save(self):
        ST.save(self.S)

    # ------------------------------------------------------------------ сеть
    def net_event(self, kind, a=None, b=None):
        if self.net:
            self.net.send_event(kind, a, b)

    def host_game(self):
        try:
            import net
            if self.net:
                self.net.close()
            self.net = net.NetHost(self)
            self.ui.coop_status.setText('Создаём комнату…')
            self.ui.btn(self.ui.menu_np, 'Начать игру', (0, 0, -.45), lambda: self.begin_coop(), w=8)
        except ImportError:
            self.ui.coop_status.setText('Не установлена библиотека paho-mqtt. Запустите игру через run.bat.')
        except Exception as e:
            self.ui.coop_status.setText('Не удалось создать комнату: %s' % e)

    def join_game(self, code):
        try:
            import net
            if self.net:
                self.net.close()
            self.net = net.NetClient(self, code)
            self.ui.coop_status.setText('Подключение…')
        except ImportError:
            self.ui.coop_status.setText('Не установлена библиотека paho-mqtt. Запустите игру через run.bat.')
        except Exception as e:
            self.net = None
            self.ui.coop_status.setText('Ошибка: %s' % e)

    def begin_coop(self):
        if self.net and self.net.is_host:
            self.net.send_event('start', None, None)
        self.start_game('story', coop=True)

    # ------------------------------------------------------------------ настройки
    def apply_settings(self, key):
        S = self.S
        if key in ('res', 'fullscreen', 'all'):
            try:
                w, h = map(int, S['res'].split('x'))
                wp = WindowProperties()
                wp.setSize(w, h)
                wp.setFullscreen(bool(S['fullscreen']))
                self.win.requestProperties(wp)
            except Exception:
                pass
        if key in ('fov', 'all'):
            self.camLens.setFov(S['fov'])
        if key in ('textures', 'shadows', 'lighting', 'all'):
            try:
                self.scene.apply_quality(S)
            except Exception:
                pass
        if key in ('post', 'all'):
            self.scene.set_post(S['post'])
        if key in ('fps_limit', 'all'):
            gc = ClockObject.getGlobalClock()
            if S['fps_limit'] > 0:
                gc.setMode(ClockObject.MLimited)
                gc.setFrameRate(S['fps_limit'])
            else:
                gc.setMode(ClockObject.MNormal)
        if key in ('dot', 'all') and self.ui:
            self.ui.set_dot(S['dot'])
        if key in ('difficulty', 'all'):
            self.difficulty = S['difficulty']
        if key in ('vol_master', 'vol_amb', 'vol_fx', 'vol_music', 'vol_voice', 'vol_radio'):
            pass

    # ------------------------------------------------------------------ главный цикл
    def update(self, task):
        dt = min(globalClock.getDt(), .05)
        self.t += dt
        # таймеры
        if self.timers:
            nt = []
            for tm in self.timers:
                tm[0] -= dt
                if tm[0] <= 0:
                    try:
                        tm[1]()
                    except Exception:
                        import traceback
                        traceback.print_exc()
                else:
                    nt.append(tm)
            self.timers = nt + [x for x in self.timers if x not in nt and x[0] > 0 and x not in nt]
            self.timers = list({id(x): x for x in self.timers}.values())
        st = self.state
        if st in ('menu', 'loading'):
            if self.net:
                self.net.update(dt)
            self.menu_scene(dt)
            self.audio.update(dt)
            self.ui.update(dt)
            return task.cont
        if st == 'paused':
            self.audio.update(dt)
            self.ui.update(dt)
            return task.cont
        if st in ('play', 'dead', 'ending'):
            self.play_update(dt)
        return task.cont

    def menu_scene(self, dt):
        # медленный облёт дома под дождём в меню
        a = self.t * .06
        cx, cy = 6.7, 5.7
        self.camera.setPos(cx + math.cos(a) * 24, cy - 8 + math.sin(a) * 16, 3.2)
        self.camera.lookAt(Point3(cx, cy, 3))
        self.weather.update(dt)
        self.frame_uniforms(dt, self.camera.getPos())
        self.audio_mix(dt)

    def play_update(self, dt):
        p = self.player
        S = self.S
        dead = self.state == 'dead'
        busy = self.paused_for_ui or self.state != 'play'
        if self.state == 'play':
            if self.key_pressed('menu'):
                pass
            self.handle_input(dt, busy)
        self.phys.update(dt)
        for d in self.doors.values():
            d.update(dt)
        for c in self.containers.values():
            c.update(dt)
        for l in self.lights:
            l.update(dt)
        self.weather.update(dt)
        if self.state == 'play' or dead:
            self.entity.update(dt)
            self.director.update(dt)
            self.story.update(dt)
        self.compute_fear(dt)
        self.camera_update(dt)
        self.flashlight_update(dt)
        self.frame_uniforms(dt, self.camera.getPos(self.render))
        self.audio_mix(dt)
        self.audio.update(dt)
        self.ui.update(dt)
        if self.net:
            self.net.update(dt)
        if dead:
            self.dead_t += dt
            # камера смотрит на монстра
            ce = self.camera.getPos(self.render)
            d = self.look_at_ent - ce
            h = math.degrees(math.atan2(-d.x, d.y))
            p.yaw += ((h - p.yaw + 180) % 360 - 180) * min(1, dt * 6)

    def handle_input(self, dt, busy):
        p = self.player
        S = self.S
        # мышь
        md = self.win.getPointer(0)
        cx, cy = self.win.getXSize() // 2, self.win.getYSize() // 2
        if not busy and self.win.getProperties().getForeground():
            if self.mouse_ready and md.getInWindow():
                dx, dy = md.getX() - cx, md.getY() - cy
                sens = .09 * S['sens']
                p.yaw -= dx * sens
                p.pitch -= dy * sens * (-1 if S['invert'] else 1)
                p.pitch = max(-85, min(85, p.pitch))
            self.center_mouse()
            self.mouse_ready = True
        # клавиши
        use = self.key_pressed('use')
        flash = self.key_pressed('flash')
        inv = self.key_pressed('inv')
        bat = self.key_pressed('battery')
        hint = self.key_pressed('hint')
        if inv:
            if self.ui.overlay:
                self.ui.close_overlay()
            elif not busy:
                self.ui.show_inventory()
        if busy:
            for k in ('forward',):
                pass
            return
        if flash:
            self.toggle_flash()
        if bat:
            self.swap_battery()
        if hint and self.S['hints'] and self.mode not in ('nohints',) and self.t - self.hint_cd > 6:
            self.hint_cd = self.t
            h = self.story.current_hint() if self.story and self.mode != 'free' else None
            self.ui.hint('Подсказка: ' + (h or 'Исследуй дом.'), 8)
        # укрытие
        if p.hidden:
            p.holding_breath = self.key_down('breath') and p.breath > 0
            if p.holding_breath:
                p.breath = max(0, p.breath - dt / 7)
            else:
                p.breath = min(1, p.breath + dt / 5)
            if use:
                self.exit_hide()
            return
        # движение
        fwd = (1 if self.key_down('forward') else 0) - (1 if self.key_down('back') else 0)
        strafe = (1 if self.key_down('right') else 0) - (1 if self.key_down('left') else 0)
        want_crouch = self.key_down('crouch')
        p.crouch += ((1.0 if want_crouch else 0.0) - p.crouch) * min(1, dt * 9)
        wish_run = self.key_down('run') and fwd > 0 and not want_crouch
        if wish_run and p.stamina > .05:
            p.running = True
        elif p.stamina < .25 or not self.key_down('run'):
            p.running = False
        if p.running and (fwd or strafe):
            p.stamina = max(0.0, p.stamina - dt / (6.5 if self.difficulty < 2 else 5.0))
            if p.stamina <= 0:
                p.running = False
            if self.mode == 'chal_quiet' and self.story:
                c = self.story.chal
                if c['count'] > 0:
                    c['count'] = 0
                    self.set_objective_text('Ты побежал! Счёт сброшен: 0/3')
        else:
            p.stamina = min(1.0, p.stamina + dt / (4.5 if not (fwd or strafe) else 7.0))
        speed = 2.1
        if p.running:
            speed = 4.3
        if p.crouch > .5:
            speed = 1.15
        speed *= (1 - .1 * (self.phys.held.mass / 6 if self.phys.held and self.phys.held.mass < 6 else 0))
        h = math.radians(p.yaw)
        fx, fy = -math.sin(h), math.cos(h)
        rx, ry = math.cos(h), math.sin(h)
        wish = Vec3(fx * fwd + rx * strafe, fy * fwd + ry * strafe, 0)
        if wish.length() > 0:
            wish.normalize()
        target = wish * speed
        acc = 13 if wish.length() > 0 else 10
        p.vel += (target - p.vel) * min(1, dt * acc)
        dx, dy = p.vel.x * dt, p.vel.y * dt
        pz0 = p.pos.z
        self.move_player(p.pos, dx, dy)
        tz = self.floor_z(p.pos.x, p.pos.y, p.pos.z)
        if STAIR['x0'] <= p.pos.x <= STAIR['x1'] and STAIR['y0'] <= p.pos.y <= STAIR['y1']:
            p.pos.z = tz
        else:
            p.pos.z += (tz - p.pos.z) * min(1, dt * 14)
            if abs(tz - p.pos.z) < .01:
                p.pos.z = tz
        sp = math.hypot(p.vel.x, p.vel.y)
        p.speed_now = sp
        p.eye_z = 1.65 - .55 * p.crouch
        # шаги
        if sp > .3:
            p.bob += dt * sp * (1.9 if not p.running else 1.6)
            p.step_t -= dt * sp
            stride = 1.55 if p.running else 1.15
            if p.step_t <= 0:
                p.step_t = stride
                surf = self.surface_at(p.pos)
                vol = (1.0 if p.running else .6) * (.55 if p.crouch > .5 else 1.0)
                self.sound('step_' + surf, p.pos, vol * .9 if surf != 'gravel' else vol, variants=4, near=2, far=22)
                if surf == 'wood' and random.random() < .06:
                    self.sound('creak', p.pos, .6, variants=3)
                self.noise(p.pos, 11 if p.running else (3.5 if p.crouch > .5 else 6))
        else:
            p.bob *= .9
        # взаимодействие
        self.interact(use)

    def interact(self, use):
        p = self.player
        eye = p.eye()
        fwd = p.forward()
        held = self.phys.held
        if held:
            self.ui.prompt('E — положить, ЛКМ — бросить')
            if use:
                self.phys.drop()
            return
        best, bt = None, 9
        for it in self.inters:
            if not it.enabled:
                continue
            d = it.pos - eye
            if d.length() > 4:
                continue
            lo, hi = it.bounds()
            t = ray_aabb(eye, fwd, lo, hi)
            if t is None or t > it.reach:
                continue
            if t < bt:
                best, bt = it, t
        if best is not None:
            wt = self.ray_wall(eye, fwd, bt + .01)
            if wt is not None and wt < bt - .05:
                best = None
        if best is not None:
            lab = best.label(self)
            if lab:
                if self.mode == 'nohints' and False:
                    lab = ''
                self.ui.prompt(('[%s] ' % self.S['keys']['use'].upper()) + lab)
                if use:
                    best.use(self, p)
            else:
                self.ui.prompt('')
        else:
            self.ui.prompt('')

    # ------------------------------------------------------------------ фонарик
    def toggle_flash(self):
        fl = self.flash_state
        if not fl['have']:
            self.think('У меня нет фонарика.', 2)
            return
        if fl['battery'] <= 0 and not fl['on']:
            self.think('Батарейки сели. (R — заменить)', 3)
            self.sound('flashlight', None, .5)
            return
        fl['on'] = not fl['on']
        self.sound('flashlight', None, .7)

    def swap_battery(self):
        fl = self.flash_state
        if self.has_item('battery') and fl['battery'] < .9:
            self.remove_item('battery')
            fl['battery'] = 1.0
            self.sound('pickup', None, .6)
            self.think('Заменил батарейки.', 2)
        elif not self.has_item('battery'):
            self.think('Запасных батареек нет.', 2)

    def flashlight_update(self, dt):
        fl = self.flash_state
        if fl['on']:
            rate = 1.0 / [900, 700, 520][self.difficulty]
            fl['battery'] = max(0.0, fl['battery'] - dt * rate)
            if fl['battery'] <= 0:
                fl['on'] = False
                self.sound('flashlight', None, .5)
                self.think('Фонарик погас.', 3)
        fl['flick'] = max(0, fl['flick'] - dt)
        if fl['battery'] < .15 and fl['on'] and random.random() < dt * .8:
            fl['flick'] = .25

    # ------------------------------------------------------------------ страх
    def compute_fear(self, dt):
        p = self.player
        e = self.entity
        tgt = 0.0
        if e.state in ('hunt', 'search'):
            dist = (e.pos - p.pos).length()
            tgt = max(tgt, min(1.0, 1.3 - dist / 12.0))
            if e.in_view():
                tgt = max(tgt, .6)
        elif e.state in ('apparition', 'angel'):
            tgt = max(tgt, .45)
        lit = self.flash_state['on'] or any(l.intensity() > .3 and (l.pos - p.pos).length() < 6 for l in self.lights)
        dark = 0.0 if lit else .15
        tgt = max(tgt, dark)
        self.fear_spike = max(0.0, self.fear_spike - dt * .25)
        tgt = max(tgt, self.fear_spike)
        self.fear += (tgt - self.fear) * min(1, dt * (2.5 if tgt > self.fear else .6))
        # напряжение: растёт в темноте и одиночестве
        if self.mode != 'free':
            self.tension += dt * (.012 if not lit else .006)
            if e.state != 'off':
                self.tension += dt * .02
            self.tension = min(1.0, self.tension)
        # сердцебиение
        a = self.audio
        a.set_loop('heart', max(0.0, (self.fear - .25)) * 1.4)
        l = a.loops.get('heart')
        if l:
            try:
                l['snd'].setPlayRate(.8 + self.fear * .9)
            except Exception:
                pass

    # ------------------------------------------------------------------ камера и сцена
    def camera_update(self, dt):
        p = self.player
        S = self.S
        bob = S['bob']
        e = p.eye()
        sway = math.sin(p.bob * 2.0) * .028 * bob * min(1.0, p.speed_now / 2) * (1 + p.running * .6)
        bobz = abs(math.sin(p.bob)) * .045 * bob * min(1.0, p.speed_now / 2) * (1 + p.running * .5)
        hh = math.radians(p.yaw)
        rx, ry = math.cos(hh), math.sin(hh)
        shake = self.camera_shake + self.fear * .012 + (self.fear_spike * .02)
        j = Vec3(random.uniform(-1, 1), random.uniform(-1, 1), random.uniform(-1, 1)) * shake * .08
        self.camera.setPos(e.x + rx * sway + j.x, e.y + ry * sway + j.y, e.z - bobz + j.z)
        strafe_roll = 0.0
        if not self.paused_for_ui:
            strafe_roll = -(p.vel.x * rx + p.vel.y * ry) * 0.5 * bob
        self.camera.setHpr(p.yaw, p.pitch, strafe_roll + math.sin(self.t * 1.7) * self.fear * .6)
        self.camLens.setFov(S['fov'] + (5 if p.running and p.speed_now > 3 else 0) * 1.0)
        self.camLens.setNearFar(.05, 300)
        # viewmodel: ближе к стене — прячем руки
        wd = self.ray_wall(e, p.forward(), .9)
        retract = 0.0 if wd is None else (1.0 - wd / .9)
        sw = math.sin(p.bob * 2) * .012 * bob
        self.vm_off += (retract - self.vm_off) * min(1, dt * 12)
        self.vm.setPos(sw, -self.vm_off * .5, -self.vm_off * .15 - abs(math.sin(p.bob)) * .01 * bob)
        if self.phys.held or p.hidden:
            self.vm.hide()
        else:
            self.vm.show()
        # прицел только если не в меню
        self.ui.dot.show() if self.state == 'play' and not p.hidden else self.ui.dot.hide()
        # fade при смерти
        # постобработка
        S = self.S
        lvl = S['post']
        if lvl > 0:
            self.scene.post_params(min(1.0, self.fear), lvl >= 2, S['aa'], 1.0 if lvl >= 2 else .3, 1.0 if self.state == 'dead' and self.dead_t < .4 else 0.0, 1.0, .35 if lvl >= 2 else .15)

    def frame_uniforms(self, dt, campos):
        sc = self.scene
        S = self.S
        sc.per_frame(self.t, campos)
        w = self.weather
        eff = {0: .35, 1: .65, 2: 1.0}[S['effects']]
        sc.root.setShaderInput('flash', w.flash)
        sc.root.setShaderInput('wetp', Vec4(w.rain, 0, 0, 0))
        sc.root.setShaderInput('wind', Vec4(.4 + w.wind * 2.0, 0, 0, 0))
        sc.rain_np.setShaderInput('rainp', Vec4(w.rain * eff, w.wind * 4.0, w.wind * 1.4, 0))
        sc.rain_np.setShaderInput('flash', w.flash)
        self.setBackgroundColor(.006 + w.flash * .35, .008 + w.flash * .4, .014 + w.flash * .55)
        # огни: выбираем ближайшие
        pl = []
        for l in self.lights:
            i = l.intensity()
            if i <= .01:
                continue
            d = (l.pos - campos).length()
            pl.append((d, l, i))
        pl.sort(key=lambda x: x[0])
        for k in range(6):
            if k < len(pl):
                d, l, i = pl[k]
                sc.plights[k] = LVecBase4f(l.pos.x, l.pos.y, l.pos.z, l.radius)
                c = l.color
                sc.pcols[k] = LVecBase4f(c[0], c[1], c[2], l.power * i * 2.2)
                b = l.bounds
                sc.pbmin[k] = LVecBase4f(b[0], b[1], b[2], 0)
                sc.pbmax[k] = LVecBase4f(b[3], b[4], b[5], 0)
            else:
                sc.plights[k] = LVecBase4f(0, 0, 0, 0)
        # окна для молний
        ws = sorted(self.house.windows, key=lambda w_: (w_[0] - campos.x) ** 2 + (w_[1] - campos.y) ** 2 + (w_[2] - campos.z) ** 2)
        for k in range(3):
            if k < len(ws):
                x, y, z, nx, ny = ws[k]
                sc.wlights[k] = LVecBase4f(x, y, z, 7.0)
            else:
                sc.wlights[k] = LVecBase4f(0, 0, 0, 0)
        # фонарик
        fl = self.flash_state
        p = self.player
        cam = self.camera
        if self.state in ('play', 'dead', 'ending'):
            fwd = self.render.getRelativeVector(cam, Vec3(0, 1, 0))
            self.flash_dir += (fwd - self.flash_dir) * min(1, dt * 14)
            self.flash_dir.normalize()
            right = self.render.getRelativeVector(cam, Vec3(1, 0, 0))
            up = self.render.getRelativeVector(cam, Vec3(0, 0, 1))
            orig = campos + right * .2 - up * .16 + fwd * .25
            on = fl['on'] and fl['battery'] > 0 and not self.player.hidden
            if self.phys.held:
                pass
            inten = 2.2 * (.55 + .45 * min(1.0, fl['battery'] / .25)) * (0.0 if fl['flick'] > 0 and random.random() < .6 else 1.0)
            if on:
                sc.root.setShaderInput('fl_pos', Vec4(orig.x, orig.y, orig.z, 1))
                sc.root.setShaderInput('fl_dir', Vec4(self.flash_dir.x, self.flash_dir.y, self.flash_dir.z, .87))
                sc.root.setShaderInput('fl_par', Vec4(inten, .965, 1.0, 0))
                sc.dust_np.setShaderInput('fl_pos', Vec4(orig.x, orig.y, orig.z, 1))
                sc.dust_np.setShaderInput('fl_dir', Vec4(self.flash_dir.x, self.flash_dir.y, self.flash_dir.z, .87))
                sc.dust_np.setShaderInput('fl_par', Vec4(inten * (1.0 if S['effects'] > 0 else 0.0), .965, 1.0, 0))
                sc.lcam_np.setPos(orig)
                sc.lcam_np.lookAt(Point3(orig + self.flash_dir))
                sc.update_shadow(orig, sc.lcam_np.getHpr())
            else:
                sc.root.setShaderInput('fl_par', Vec4(0, .965, 0, 0))
                sc.dust_np.setShaderInput('fl_par', Vec4(0, .965, 0, 0))
        else:
            sc.root.setShaderInput('fl_par', Vec4(0, .965, 0, 0))
            sc.dust_np.setShaderInput('fl_par', Vec4(0, .965, 0, 0))
        if self.state == 'menu' or self.state == 'loading':
            self.camera.setR(0)
        sc.dust_np.show() if S['effects'] > 0 else sc.dust_np.hide()
        sc.shadow_on = fl['on'] and sc.shadow_res > 0
        sc.sdr.setActive(sc.shadow_on)

    def audio_mix(self, dt):
        w = self.weather
        a = self.audio
        p = self.player
        pos = self.camera.getPos(self.render)
        inside = self.indoors(pos) and not (8.9 < pos.x < 13.6 and pos.y > D) and not (pos.y < 0 and pos.y > -2.5)
        if self.player.in_room7:
            a.set_loop('rain_out', 0); a.set_loop('rain_in', 0); a.set_loop('wind', 0)
            a.set_loop('fridge', 0)
            return
        if w.muted:
            return
        r = w.rain
        a.set_loop('rain_out', r * (.2 if inside else 1.0) * (.9))
        a.set_loop('rain_in', r * (.7 if inside else .0))
        a.set_loop('wind', w.wind * (.35 if inside else .85))
        fr = (self.fridge_node.getPos() - pos).length()
        a.set_loop('fridge', .35 if (inside and fr < 9) else 0)
        # музыка/дрон по ситуации
        if self.entity.state in ('hunt', 'search') and self.mode != 'free':
            a.set_loop('drone', .45)
        elif self.story and self.story.stage != 'room7b':
            a.set_loop('drone', 0)

    def on_ui_change(self):
        pass

    def ui_code_lock(self, cont):
        self.ui.code_lock(cont)


def run(selftest=False):
    g = Game(selftest)
    g.run()
