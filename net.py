"""Кооператив через интернет-лобби: игроки находят друг друга по КОДУ комнаты, общая сеть не нужна.
Передача идёт через публичные бесплатные MQTT-брокеры (paho-mqtt). Игра никому не открывает порты.
Синхронизируется: позиции игроков, двери/ящики/выключатели (state), флаги, питание, этап сюжета, записки.
Голосовой чат и рации НЕ реализованы."""
import json
import os
import random
import threading
import time
from collections import deque
from panda3d.core import Vec3
from meshbuilder import MeshBuilder, M_FABRIC, M_PAPER

BROKERS = [('broker.hivemq.com', 1883), ('broker.emqx.io', 1883), ('test.mosquitto.org', 1883)]
if os.environ.get('HORROR_BROKER'):
    h, p = os.environ['HORROR_BROKER'].split(':')
    BROKERS = [(h, int(p))]
ALPHA = 'ABCDEFGHJKLMNPQRSTUVWXYZ23456789'
MAXP = 4

class Remote:
    def __init__(self, g, pid):
        mb = MeshBuilder()
        mb.cyl(0, 0, 0, .25, 1.55, (.25, .3, .4), M_FABRIC, 8)
        mb.blob(0, 0, 1.65, .13, (.75, .6, .5), M_PAPER)
        self.np = mb.build('remote%s' % pid)
        self.np.reparentTo(g.scene.root)
        self.np.setLightOff() if False else None
        self.tgt = Vec3(0, 0, 0)
        self.yaw = 0

    def update(self, dt):
        p = self.np.getPos()
        self.np.setPos(p + (self.tgt - p) * min(1, dt * 10))
        self.np.setH(self.yaw)

    def remove(self):
        self.np.removeNode()


class NetBase:
    is_host = False

    def __init__(self, g, bidx, room):
        import paho.mqtt.client as mqtt
        self.g = g
        self.remotes = {}
        self.applying = False
        self.pos_t = 0
        self.me = '%08x' % random.getrandbits(32)
        self.my_id = self.me
        self.room = room
        self.topic = 'horror251/v1/' + room
        self.q = deque()
        self.names = {}
        self.connected = False
        self.err = None
        host, port = BROKERS[bidx]
        try:
            cl = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id='h251' + self.me)
        except Exception:
            cl = mqtt.Client(client_id='h251' + self.me)
        self.cl = cl
        cl.on_connect = self._on_connect
        cl.on_message = self._on_message
        cl.on_disconnect = lambda *a, **k: setattr(self, 'connected', False)
        cl.connect_async(host, port, keepalive=30)
        cl.loop_start()

    def _on_connect(self, cl, ud, *a):
        cl.subscribe(self.topic, qos=0)
        self.connected = True
        self.on_ready()

    def _on_message(self, cl, ud, msg):
        try:
            m = json.loads(msg.payload.decode())
        except Exception:
            return
        if m.get('s') != self.me:
            self.q.append(m)

    def on_ready(self):
        pass

    def pub(self, m):
        m['s'] = self.me
        try:
            self.cl.publish(self.topic, json.dumps(m, ensure_ascii=False), qos=0)
        except Exception:
            pass

    broadcast = pub

    def apply(self, m):
        g = self.g
        k = m.get('k')
        self.applying = True
        try:
            if k == 'pos':
                pid = m['s']
                r = self.remotes.get(pid)
                if r is None and g.state == 'play':
                    r = self.remotes[pid] = Remote(g, pid)
                if r:
                    r.tgt = Vec3(*m['p'])
                    r.yaw = m['y']
            elif k == 'state':
                it = g.by_id.get(m['a'])
                if it is not None and hasattr(it, 'set_state'):
                    it.set_state(m['b'])
            elif k == 'flag':
                g.flags.add(m['a'])
            elif k == 'power':
                g.power[m['a']] = bool(m['b'])
                if m['a'] == 'main' and m['b']:
                    g.power_restored()
            elif k == 'stage':
                if g.story and g.story.stage != m['a']:
                    g.story.stage = m['a']
                    g.objective_changed()
            elif k == 'note':
                if m['a'] not in g.notes_found:
                    g.notes_found.append(m['a'])
            elif k == 'start' and not self.is_host and g.state == 'menu':
                g.start_game('story', coop=True)
        finally:
            self.applying = False

    def send_event(self, kind, a, b):
        if self.applying or kind in ('hide', 'entity'):
            return
        self.pub({'k': kind, 'a': a, 'b': b})

    def status(self, text):
        try:
            if self.g.state == 'menu':
                self.g.ui.coop_status.setText(text)
        except Exception:
            pass

    def update_common(self, dt):
        g = self.g
        while self.q:
            self.handle(self.q.popleft())
        self.pos_t -= dt
        if self.pos_t <= 0 and g.state == 'play':
            self.pos_t = .12
            p = g.player
            self.pub({'k': 'pos', 'p': [round(p.pos.x, 2), round(p.pos.y, 2), round(p.pos.z, 2)], 'y': round(p.yaw, 1)})
        for r in self.remotes.values():
            r.update(dt)

    def handle(self, m):
        self.apply(m)

    def update(self, dt):
        self.update_common(dt)

    def close(self):
        try:
            self.cl.loop_stop()
            self.cl.disconnect()
        except Exception:
            pass


class NetHost(NetBase):
    is_host = True

    def __init__(self, g):
        bidx = 0
        self.bidx = bidx
        room = ''.join(random.choice(ALPHA) for _ in range(5))
        self.code = str(bidx) + room
        self.ip = ''
        self.players = {}
        self.name = g.S.get('name', 'Игрок')
        super().__init__(g, bidx, room)
        self.t_roster = 0

    def on_ready(self):
        self.status('Комната создана. Код для друзей:  %s\nИгроков: %d/4. Когда все зайдут — «Начать игру».' % (self.code, 1 + len(self.players)))

    def handle(self, m):
        k = m.get('k')
        if k == 'join':
            s = m['s']
            if s not in self.players and len(self.players) >= MAXP - 1:
                self.pub({'k': 'full', 'to': s})
                return
            self.players[s] = m.get('name', 'Игрок')
            self.pub({'k': 'welcome', 'to': s})
            self.status('Комната: %s\nИгроков: %d/4: %s' % (self.code, 1 + len(self.players), ', '.join([self.name] + list(self.players.values()))))
        elif k == 'leave':
            self.players.pop(m['s'], None)
            r = self.remotes.pop(m['s'], None)
            if r:
                r.remove()
        else:
            self.apply(m)

    def update(self, dt):
        self.t_roster -= dt
        if self.t_roster <= 0:
            self.t_roster = 2.0
            self.pub({'k': 'roster', 'n': 1 + len(self.players)})
        self.update_common(dt)

    def close(self):
        self.pub({'k': 'close'})
        super().close()


class NetClient(NetBase):
    def __init__(self, g, code):
        code = code.strip().upper().replace(' ', '').replace('-', '')
        if len(code) != 6 or not code[0].isdigit() or int(code[0]) >= len(BROKERS):
            raise ValueError('Неверный код. Он состоит из 6 символов, например 0AB7KQ.')
        self.joined = False
        self.sent_join = False
        self.t_join = 0
        self.t_wait = 0
        self.name = g.S.get('name', 'Игрок')
        super().__init__(g, int(code[0]), code[1:])

    def on_ready(self):
        self.pub({'k': 'join', 'name': self.name})
        self.status('Подключаемся к комнате…')

    def handle(self, m):
        k = m.get('k')
        if k == 'welcome' and m.get('to') == self.me:
            self.joined = True
            self.status('Вы в комнате. Ждём, пока хост начнёт игру…')
        elif k == 'full' and m.get('to') == self.me:
            self.status('Комната заполнена (4/4).')
        elif k == 'close':
            self.g.think('Хост закрыл комнату.', 4)
        elif k in ('roster',):
            pass
        else:
            self.apply(m)

    def update(self, dt):
        if not self.joined and self.connected:
            self.t_join -= dt
            self.t_wait += dt
            if self.t_join <= 0:
                self.t_join = 2.0
                self.pub({'k': 'join', 'name': self.name})
            if self.t_wait > 12:
                self.status('Комната не найдена. Проверьте код и что хост уже создал комнату.')
        elif not self.connected:
            self.t_wait += dt
            if self.t_wait > 8:
                self.status('Нет связи с сервером лобби. Проверьте интернет.')
        self.update_common(dt)

    def close(self):
        self.pub({'k': 'leave'})
        super().close()
