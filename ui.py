"""Интерфейс: HUD, меню, настройки, чтение записок, инвентарь, кодовый замок."""
import os
import sys
from panda3d.core import (TextNode, Vec3, Vec4, WindowProperties, TransparencyAttrib, LColor, Filename)
from direct.gui.DirectGui import (DirectFrame, DirectButton, DirectSlider, DirectLabel, DirectEntry, DGG)
from direct.gui.OnscreenText import OnscreenText
import settings as ST


def find_font():
    cands = []
    if sys.platform.startswith('win'):
        wd = 'C:/Windows'
        cands += [os.path.join(wd, 'Fonts', n) for n in ('segoeui.ttf', 'arial.ttf', 'tahoma.ttf', 'calibri.ttf')]
    cands += ['/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf', '/usr/share/fonts/TTF/DejaVuSans.ttf',
              '/System/Library/Fonts/Supplemental/Arial.ttf', '/Library/Fonts/Arial.ttf']
    for c in cands:
        if os.path.exists(c):
            return c
    return None


def find_serif():
    cands = []
    if sys.platform.startswith('win'):
        wd = 'C:/Windows'
        cands += [os.path.join(wd, 'Fonts', n) for n in ('georgia.ttf', 'times.ttf', 'cambria.ttc')]
    cands += ['/usr/share/fonts/truetype/dejavu/DejaVuSerif.ttf', '/System/Library/Fonts/Supplemental/Times New Roman.ttf']
    for c in cands:
        if os.path.exists(c):
            return c
    return find_font()


RES_LIST = ['1280x720', '1366x768', '1600x900', '1920x1080', '2560x1440']
LVL = ['Низкое', 'Среднее', 'Высокое', 'Ультра']
KEY_NAMES = {'forward': 'Вперёд', 'back': 'Назад', 'left': 'Влево', 'right': 'Вправо', 'run': 'Бег', 'crouch': 'Приседание',
             'use': 'Взаимодействие', 'flash': 'Фонарик', 'inv': 'Инвентарь', 'menu': 'Меню', 'breath': 'Задержать дыхание',
             'battery': 'Сменить батарейки', 'ptt': 'Говорить (голос)', 'radio': 'Рация (говорить)', 'hint': 'Подсказка'}


class UI:
    @staticmethod
    def _load_font(b, path):
        cands = [path] if path else []
        if sys.platform.startswith('win'):
            cands += ['C:/Windows/Fonts/segoeui.ttf', 'C:/Windows/Fonts/arial.ttf', 'C:/Windows/Fonts/tahoma.ttf']
        for c in cands:
            if not c:
                continue
            for fn in (Filename.fromOsSpecific(c), Filename(c.replace('\\', '/'))):
                try:
                    f = b.loader.loadFont(fn)
                    if f:
                        return f
                except Exception:
                    pass
        return None

    def __init__(self, g):
        self.g = g
        b = g.base
        fp = find_font()
        sp = find_serif()
        self.font = self._load_font(b, fp)
        self.serif = self._load_font(b, sp) or self.font
        for f in (self.font, self.serif):
            if f:
                f.setPixelsPerUnit(70)
                f.setPageSize(1024, 1024)
        self.root = b.aspect2d
        self.hud = self.root.attachNewNode('hud')
        self.menu_np = None
        self.overlay = None
        self.prompt_t = OnscreenText('', pos=(0, -.22), scale=.052, fg=(.92, .92, .9, .95), shadow=(0, 0, 0, .9), font=self.font, parent=self.hud, mayChange=True)
        self.think_t = OnscreenText('', pos=(0, -.7), scale=.056, fg=(.85, .85, .8, 1), shadow=(0, 0, 0, 1), font=self.serif, parent=self.hud, mayChange=True, wordwrap=30)
        self.obj_t = OnscreenText('', pos=(-1.72, .92), scale=.045, fg=(.85, .8, .6, .9), shadow=(0, 0, 0, 1), font=self.font, parent=self.hud, align=TextNode.ALeft, mayChange=True, wordwrap=22)
        self.status_t = OnscreenText('', pos=(1.72, -.94), scale=.04, fg=(.8, .8, .75, .8), shadow=(0, 0, 0, 1), font=self.font, parent=self.hud, align=TextNode.ARight, mayChange=True)
        self.hint_t = OnscreenText('', pos=(0, .8), scale=.048, fg=(.75, .85, .95, .95), shadow=(0, 0, 0, 1), font=self.font, parent=self.hud, mayChange=True, wordwrap=34)
        self.net_t = OnscreenText('', pos=(1.72, .92), scale=.04, fg=(.7, .9, .7, .9), shadow=(0, 0, 0, 1), font=self.font, parent=self.hud, align=TextNode.ARight, mayChange=True)
        self.dot = DirectFrame(parent=self.hud, frameColor=(1, 1, 1, .9), frameSize=(-.003, .003, -.003, .003), pos=(0, 0, 0))
        self.stam = DirectFrame(parent=self.hud, frameColor=(.9, .9, .9, .0), frameSize=(-.2, .2, -.004, .004), pos=(0, 0, -.9))
        self.think_until = 0
        self.hint_until = 0
        self.fade = DirectFrame(parent=b.render2d, frameColor=(0, 0, 0, 0), frameSize=(-1, 1, -1, 1))
        self.fade.setTransparency(TransparencyAttrib.M_alpha)
        self.fade.setBin('fixed', 100)
        self.fade_a = 0.0
        self.fade_target = 0.0
        self.hide_ov = None
        self.hud.hide()
        self.set_dot(g.S['dot'])

    # ---------- утилиты ----------
    def txt(self, text, pos, scale=.05, fg=(.9, .9, .88, 1), parent=None, align=TextNode.ACenter, font=None, wrap=None, shadow=(0, 0, 0, 1)):
        return OnscreenText(text=text, pos=pos, scale=scale, fg=fg, shadow=shadow, font=font or self.font, parent=parent or self.root, align=align, wordwrap=wrap, mayChange=True)

    def btn(self, parent, text, pos, cmd, w=7.5, scale=.052, color=(.12, .12, .12, .85), args=()):
        return DirectButton(parent=parent, text=text, text_font=self.font, text_fg=(.9, .88, .8, 1), text_scale=1, scale=scale,
                            pos=pos, command=cmd, extraArgs=list(args), frameColor=(color, (.3, .1, .1, .95), (.35, .12, .12, .95), color),
                            frameSize=(-w / 2, w / 2, -.6, .85), relief=DGG.FLAT, pressEffect=0, rolloverSound=None, clickSound=None,
                            text_pos=(0, -.2))

    def panel(self, alpha=.92):
        f = DirectFrame(parent=self.root, frameColor=(.02, .02, .025, alpha), frameSize=(-2.6, 2.6, -1.1, 1.1))
        f.setBin('fixed', 50)
        return f

    def set_dot(self, size):
        s = .0012 * (1 + size)
        self.dot['frameSize'] = (-s, s, -s, s)

    def fade_to(self, a, speed=1.0):
        self.fade_target = a
        self.fade_speed = speed

    fade_speed = 1.0

    def think(self, text, dur=3.5):
        self.think_t.setText(text)
        self.think_until = self.g.t + dur

    def prompt(self, text):
        self.prompt_t.setText('' if self.overlay else (text or ''))

    def objective(self, text):
        self.obj_t.setText(('▪ ' + text) if text and self.g.S['hints'] and self.g.mode != 'nohints' else '')

    def hint(self, text, dur=7):
        self.hint_t.setText(text)
        self.hint_until = self.g.t + dur

    def update(self, dt):
        g = self.g
        if self.think_t.getText() and g.t > self.think_until:
            self.think_t.setText('')
        if self.hint_t.getText() and g.t > self.hint_until:
            self.hint_t.setText('')
        if abs(self.fade_a - self.fade_target) > .001:
            self.fade_a += max(-dt * self.fade_speed, min(dt * self.fade_speed, self.fade_target - self.fade_a))
            self.fade['frameColor'] = (0, 0, 0, self.fade_a)
        p = g.player
        a = max(0.0, 1.0 - p.stamina) * .8
        self.stam['frameColor'] = (.9, .9, .9, a if p.stamina < .98 else 0)
        self.stam['frameSize'] = (-.2 * p.stamina, .2 * p.stamina, -.004, .004)
        fl = g.flash_state
        bat = int(fl['battery'] * 100)
        self.status_t.setText(('Фонарик: %d%%' % bat) if fl['have'] else '')

    # ---------- меню ----------
    def clear_menu(self):
        if self.menu_np:
            self.menu_np.destroy() if hasattr(self.menu_np, 'destroy') else self.menu_np.removeNode()
            self.menu_np = None

    def main_menu(self):
        g = self.g
        self.clear_menu()
        self.hud.hide()
        g.set_cursor(True)
        f = self.panel(.96)
        self.menu_np = f
        self.txt('251', (0, .55), .34, (.75, .12, .1, 1), f, font=self.serif)
        self.txt('ГОСТЕВАЯ КНИГА', (0, .42), .09, (.85, .82, .72, 1), f, font=self.serif)
        self.txt('психологический хоррор', (0, .35), .04, (.55, .55, .55, 1), f)
        y = .2
        items = []
        if os.path.exists(ST.SAVE_PATH):
            items.append(('Продолжить', lambda: g.start_game('story', cont=True)))
        items += [('Сюжетный режим', lambda: g.start_game('story')),
                  ('Кооператив (до 4 игроков)', self.coop_menu),
                  ('Свободное исследование', lambda: g.start_game('free')),
                  ('Режим испытаний', self.challenge_menu),
                  ('Режим без подсказок', lambda: g.start_game('nohints')),
                  ('Настройки', lambda: self.settings_menu(back=self.main_menu)),
                  ('Выход', g.quit)]
        for t, c in items:
            self.btn(f, t, (0, 0, y), c)
            y -= .13

    def challenge_menu(self):
        g = self.g
        self.clear_menu()
        f = self.panel(.96)
        self.menu_np = f
        self.txt('ИСПЫТАНИЯ', (0, .6), .09, (.85, .82, .72, 1), f, font=self.serif)
        self.btn(f, 'Ночные батарейки — собери 5 батареек, пока тебя ищут', (0, 0, .3), lambda: g.start_game('chal_bat'), w=18)
        self.btn(f, 'Охота — переживи три появления Смотрителя', (0, 0, .17), lambda: g.start_game('chal_hunt'), w=18)
        self.btn(f, 'Тишина — найди 3 ключа, ни разу не побежав', (0, 0, .04), lambda: g.start_game('chal_quiet'), w=18)
        self.btn(f, 'Назад', (0, 0, -.25), self.main_menu)

    def coop_menu(self):
        g = self.g
        self.clear_menu()
        f = self.panel(.96)
        self.menu_np = f
        self.txt('КООПЕРАТИВ', (0, .6), .09, (.85, .82, .72, 1), f, font=self.serif)
        self.txt('Через интернет по коду комнаты, общая сеть не нужна. Хост создаёт комнату и говорит друзьям код.', (0, .5), .035, (.6, .6, .55, 1), f, wrap=60)
        self.btn(f, 'Создать комнату (хост)', (0, 0, .3), lambda: g.host_game(), w=11)
        self.code_entry = DirectEntry(parent=f, scale=.06, pos=(-.55, 0, .1), width=18, initialText='', numLines=1, focus=0, text_font=self.font,
                                      frameColor=(.1, .1, .1, 1), text_fg=(1, 1, 1, 1))
        self.txt('Код комнаты (6 символов):', (0, .17), .04, (.7, .7, .65, 1), f)
        self.btn(f, 'Подключиться', (0, 0, -.05), lambda: g.join_game(self.code_entry.get()), w=11)
        self.coop_status = self.txt('', (0, -.3), .045, (.9, .8, .5, 1), f, wrap=40)
        self.btn(f, 'Назад', (0, 0, -.6), self.main_menu)

    # ---------- настройки ----------
    def settings_menu(self, back=None, tab='graphics'):
        g = self.g
        S = g.S
        self.clear_menu()
        f = self.panel(.97)
        self.menu_np = f
        self.set_back = back
        self.txt('НАСТРОЙКИ', (0, .92), .075, (.85, .82, .72, 1), f, font=self.serif)
        tabs = [('graphics', 'Графика'), ('sound', 'Звук'), ('controls', 'Управление'), ('gameplay', 'Геймплей')]
        x = -1.2
        for key, name in tabs:
            self.btn(f, name, (x, 0, .78), lambda k=key: self.settings_menu(back, k), w=4.5, scale=.05,
                     color=(.35, .1, .1, .95) if key == tab else (.12, .12, .12, .85))
            x += .8
        y = [.6]
        step = .105

        def row_cycle(label, key, options, fmt=None, post=None):
            self.txt(label, (-.85, y[0] - .015), .045, (.85, .85, .8, 1), f, align=TextNode.ALeft)
            fmtf = fmt or (lambda v: str(v))
            t = self.txt(fmtf(S[key]), (.55, y[0] - .015), .045, (.95, .9, .7, 1), f)

            def step_(d):
                i = options.index(S[key]) if S[key] in options else 0
                S[key] = options[(i + d) % len(options)]
                t.setText(fmtf(S[key]))
                g.apply_settings(key)
            self.btn(f, '◀', (.25, 0, y[0]), lambda: step_(-1), w=1.2, scale=.05)
            self.btn(f, '▶', (.85, 0, y[0]), lambda: step_(1), w=1.2, scale=.05)
            y[0] -= step

        def row_toggle(label, key):
            self.txt(label, (-.85, y[0] - .015), .045, (.85, .85, .8, 1), f, align=TextNode.ALeft)
            b = self.btn(f, 'Вкл' if S[key] else 'Выкл', (.55, 0, y[0]), None, w=3, scale=.05)

            def tg():
                S[key] = not S[key]
                b['text'] = 'Вкл' if S[key] else 'Выкл'
                g.apply_settings(key)
            b['command'] = tg
            y[0] -= step

        def row_slider(label, key, lo=0.0, hi=1.0, fmt=lambda v: '%d%%' % int(v * 100)):
            self.txt(label, (-.85, y[0] - .015), .045, (.85, .85, .8, 1), f, align=TextNode.ALeft)
            t = self.txt(fmt(S[key]), (1.05, y[0] - .015), .04, (.95, .9, .7, 1), f)

            def ch():
                S[key] = round(sl['value'], 3)
                t.setText(fmt(S[key]))
                g.apply_settings(key)
            sl = DirectSlider(parent=f, range=(lo, hi), value=S[key], pageSize=(hi - lo) / 10, command=ch, scale=.45, pos=(.55, 0, y[0]),
                              frameColor=(.2, .2, .2, 1), thumb_frameColor=(.7, .2, .2, 1), thumb_relief=DGG.FLAT, thumb_frameSize=(-.05, .05, -.09, .09))
            y[0] -= step

        if tab == 'graphics':
            row_cycle('Разрешение', 'res', RES_LIST)
            row_toggle('Полноэкранный режим', 'fullscreen')
            row_cycle('Качество текстур', 'textures', [0, 1, 2, 3], lambda v: LVL[v])
            row_cycle('Качество теней фонарика', 'shadows', [0, 1, 2, 3], lambda v: 'Выкл' if v == 0 else LVL[v])
            row_cycle('Качество освещения', 'lighting', [0, 1, 2, 3], lambda v: LVL[v])
            row_cycle('Постобработка', 'post', [0, 1, 2], lambda v: ['Выкл', 'Базовая', 'Полная'][v])
            row_toggle('Сглаживание (FXAA)', 'aa')
            row_cycle('Качество эффектов (дождь, пыль)', 'effects', [0, 1, 2], lambda v: ['Низкое', 'Среднее', 'Высокое'][v])
            row_cycle('Ограничение FPS', 'fps_limit', [30, 60, 90, 120, 144, 165, 240, 0], lambda v: 'Без лимита' if v == 0 else str(v))
            row_toggle('Вертикальная синхронизация (после перезапуска)', 'vsync')
            self.btn(f, 'Пресет: Низкое', (-1.0, 0, y[0] - .02), lambda: self.preset('Низкое', back, tab), w=5, scale=.042)
            self.btn(f, 'Среднее', (-.35, 0, y[0] - .02), lambda: self.preset('Среднее', back, tab), w=4, scale=.042)
            self.btn(f, 'Высокое', (.2, 0, y[0] - .02), lambda: self.preset('Высокое', back, tab), w=4, scale=.042)
            self.btn(f, 'Ультра', (.75, 0, y[0] - .02), lambda: self.preset('Ультра', back, tab), w=4, scale=.042)
        elif tab == 'sound':
            row_slider('Общая громкость', 'vol_master')
            row_slider('Окружение (дождь, ветер, дом)', 'vol_amb')
            row_slider('Эффекты', 'vol_fx')
            row_slider('Музыка', 'vol_music')
            row_slider('Голос (голосовой чат)', 'vol_voice')
            row_slider('Рация', 'vol_radio')
            row_toggle('Микрофон включён', 'mic_on')
        elif tab == 'controls':
            row_slider('Чувствительность мыши', 'sens', .2, 3.0, lambda v: '%.2f' % v)
            row_toggle('Инверсия мыши (по вертикали)', 'invert')
            row_slider('Поле зрения (FOV)', 'fov', 60, 110, lambda v: '%d°' % int(v))
            yy = y[0] - .02
            names = list(KEY_NAMES.items())
            for i, (k, nm) in enumerate(names):
                col, rw = divmod(i, 7)
                x0 = -1.55 + col * 1.6
                yy2 = yy - rw * .085
                self.txt(nm, (x0, yy2 - .012), .036, (.85, .85, .8, 1), f, align=TextNode.ALeft)
                bt = self.btn(f, S['keys'][k].upper(), (x0 + 1.25, 0, yy2), None, w=3.2, scale=.04)
                bt['command'] = lambda kk=k, b_=bt: self.rebind(kk, b_)
        else:
            row_toggle('Подсказки', 'hints')
            row_cycle('Размер центральной точки', 'dot', [0, 1, 2, 3, 4, 5], lambda v: str(v + 1), None)
            row_cycle('Сложность', 'difficulty', [0, 1, 2], lambda v: ['Лёгкая', 'Обычная', 'Кошмар'][v])
            row_slider('Покачивание камеры', 'bob', 0.0, 1.5, lambda v: '%d%%' % int(v * 100))
            self.txt('Имя в кооперативе:', (-.85, y[0] - .015), .045, (.85, .85, .8, 1), f, align=TextNode.ALeft)
            self.name_entry = DirectEntry(parent=f, scale=.05, pos=(.1, 0, y[0]), width=14, initialText=S['name'], numLines=1, focus=0,
                                          text_font=self.font, frameColor=(.1, .1, .1, 1), text_fg=(1, 1, 1, 1),
                                          command=lambda t: S.update(name=t[:16]))
        self.btn(f, 'Назад', (0, 0, -.97), self.close_settings, w=6)

    def preset(self, name, back, tab):
        self.g.S.update(ST.QUALITY_PRESETS[name])
        self.g.apply_settings('all')
        self.settings_menu(back, tab)

    def close_settings(self):
        try:
            if hasattr(self, 'name_entry'):
                self.g.S['name'] = self.name_entry.get()[:16] or 'Игрок'
        except Exception:
            pass
        ST.save(self.g.S)
        self.clear_menu()
        if self.set_back:
            self.set_back()

    def rebind(self, key, btn):
        g = self.g
        btn['text'] = '...'
        bt = g.base.buttonThrowers[0].node()
        bt.setButtonDownEvent('rebind')

        def got(name):
            if name in ('escape',):
                btn['text'] = g.S['keys'][key].upper()
            else:
                g.S['keys'][key] = name
                btn['text'] = name.upper()
            bt.setButtonDownEvent('')
            g.ignore('rebind')
        g.accept('rebind', got)

    # ---------- пауза ----------
    def pause_menu(self):
        g = self.g
        self.clear_menu()
        g.set_cursor(True)
        f = DirectFrame(parent=self.root, frameColor=(0, 0, 0, .75), frameSize=(-2.6, 2.6, -1.1, 1.1))
        f.setBin('fixed', 50)
        self.menu_np = f
        self.txt('ПАУЗА', (0, .45), .09, (.85, .82, .72, 1), f, font=self.serif)
        self.btn(f, 'Продолжить', (0, 0, .2), g.resume)
        self.btn(f, 'Настройки', (0, 0, .07), lambda: self.settings_menu(back=self.pause_menu))
        self.btn(f, 'Сохранить и выйти в меню', (0, 0, -.06), g.save_and_menu)
        self.btn(f, 'Выйти из игры', (0, 0, -.19), g.quit)

    # ---------- записки / инвентарь ----------
    def show_note(self, title, text):
        g = self.g
        self.close_overlay()
        g.paused_for_ui = True
        g.set_cursor(True)
        f = DirectFrame(parent=self.root, frameColor=(0, 0, 0, .6), frameSize=(-2.6, 2.6, -1.1, 1.1))
        f.setBin('fixed', 60)
        paper = DirectFrame(parent=f, frameColor=(.78, .72, .56, .98), frameSize=(-.8, .8, -.85, .85))
        self.txt(title, (0, .72), .06, (.18, .1, .06, 1), paper, font=self.serif, shadow=None)
        self.txt(text, (0, .6), .05, (.15, .1, .07, 1), paper, font=self.serif, wrap=29, align=TextNode.ACenter, shadow=None)
        self.btn(paper, 'Закрыть', (0, 0, -.78), self.close_overlay, w=5, color=(.3, .2, .12, .9))
        self.overlay = f
        g.sound('page', None, .7, cat='ui')

    def show_inventory(self):
        g = self.g
        self.close_overlay()
        g.paused_for_ui = True
        g.set_cursor(True)
        f = DirectFrame(parent=self.root, frameColor=(0, 0, 0, .82), frameSize=(-2.6, 2.6, -1.1, 1.1))
        f.setBin('fixed', 60)
        self.txt('ИНВЕНТАРЬ', (0, .9), .07, (.85, .82, .72, 1), f, font=self.serif)
        from story import ITEMS, NOTES
        y = .72
        self.txt('Предметы', (-1.4, y), .05, (.9, .7, .4, 1), f, align=TextNode.ALeft)
        y -= .08
        for iid, cnt in g.inventory.items():
            if iid.startswith('page_'):
                continue
            t = ITEMS.get(iid, (iid, ''))[0] + (' ×%d' % cnt if cnt > 1 else '')
            self.txt('• ' + t, (-1.4, y), .042, align=TextNode.ALeft, parent=f)
            y -= .06
        pages = sorted(k for k in g.inventory if k.startswith('page_'))
        if pages:
            self.txt('• Вырванные страницы: %d/6' % len(pages), (-1.4, y), .042, align=TextNode.ALeft, parent=f)
        self.txt('Заметки (нажми, чтобы перечитать)', (-.3, .72), .05, (.9, .7, .4, 1), f, align=TextNode.ALeft)
        y = .62
        for nid in g.notes_found:
            if y < -.8:
                break
            title = NOTES[nid][0]
            self.btn(f, title, (.55, 0, y), lambda n=nid: self.show_note(NOTES[n][0], NOTES[n][1]), w=14, scale=.04)
            y -= .07
        self.txt('Задача: ' + (g.story.objective_text() if g.story else ''), (0, -.9), .045, (.85, .8, .6, 1), f)
        self.btn(f, 'Закрыть (Tab)', (1.6, 0, -.95), self.close_overlay, w=6, scale=.04)
        self.overlay = f

    def close_overlay(self):
        if self.overlay:
            self.overlay.destroy()
            self.overlay = None
            self.g.paused_for_ui = False
            if self.g.state == 'play':
                self.g.set_cursor(False)

    def code_lock(self, cont):
        g = self.g
        self.close_overlay()
        g.paused_for_ui = True
        g.set_cursor(True)
        f = DirectFrame(parent=self.root, frameColor=(0, 0, 0, .7), frameSize=(-2.6, 2.6, -1.1, 1.1))
        f.setBin('fixed', 60)
        self.txt('КОДОВЫЙ ЗАМОК', (0, .45), .07, (.85, .82, .72, 1), f, font=self.serif)
        digs = [0, 0, 0]
        labels = []
        for i in range(3):
            x = -.3 + i * .3
            t = self.txt('0', (x, -.03), .16, (1, .9, .6, 1), f, font=self.serif)
            labels.append(t)

            def chg(i=i, d=1):
                digs[i] = (digs[i] + d) % 10
                labels[i].setText(str(digs[i]))
            self.btn(f, '▲', (x, 0, .22), lambda i=i: chg(i, 1), w=2.2, scale=.06)
            self.btn(f, '▼', (x, 0, -.25), lambda i=i: chg(i, -1), w=2.2, scale=.06)

        def ok():
            if ''.join(map(str, digs)) == '672':
                self.close_overlay()
                cont.unlock()
                g.set_flag('code_solved')
            else:
                g.sound('lock_click', None, .8, cat='ui')
                g.think('Щёлк. Не подошло.')
        self.btn(f, 'Открыть', (0, 0, -.45), ok, w=5)
        self.btn(f, 'Отмена', (0, 0, -.58), self.close_overlay, w=5)
        self.overlay = f

    def set_hide_overlay(self, kind):
        if self.hide_ov:
            self.hide_ov.destroy()
            self.hide_ov = None
        if not kind:
            return
        f = DirectFrame(parent=self.g.base.render2d, frameColor=(0, 0, 0, 0), frameSize=(-1, 1, -1, 1))
        f.setBin('fixed', 80)
        if kind == 'closet':
            for i in range(-6, 7):
                if i == 0:
                    continue
                pass
            for i in range(12):
                x0 = -1 + i * (2.0 / 12)
                DirectFrame(parent=f, frameColor=(0, 0, 0, 1), frameSize=(x0 + .035, x0 + (2.0 / 12) - .005, -1, 1))
        else:
            DirectFrame(parent=f, frameColor=(0, 0, 0, 1), frameSize=(-1, 1, .05, 1))
            DirectFrame(parent=f, frameColor=(0, 0, 0, 1), frameSize=(-1, 1, -1, -.12))
        self.hide_ov = f

    def end_card(self, title, text, final=True):
        g = self.g
        self.clear_menu()
        f = DirectFrame(parent=self.root, frameColor=(0, 0, 0, 1), frameSize=(-2.6, 2.6, -1.1, 1.1))
        f.setBin('fixed', 90)
        self.menu_np = f
        self.txt(title, (0, .45), .09, (.8, .12, .1, 1), f, font=self.serif)
        self.txt(text, (0, .25), .05, (.85, .83, .75, 1), f, font=self.serif, wrap=34)
        if final:
            self.btn(f, 'В главное меню', (0, 0, -.7), lambda: g.to_menu(), w=7)
        g.set_cursor(True)

    def loading(self, text, p=None):
        if not hasattr(self, 'load_f') or not self.load_f:
            self.load_f = DirectFrame(parent=self.root, frameColor=(0, 0, 0, 1), frameSize=(-2.6, 2.6, -1.1, 1.1))
            self.load_f.setBin('fixed', 99)
            self.load_t = self.txt('', (0, 0), .06, (.8, .8, .75, 1), self.load_f, font=self.serif)
        self.load_t.setText(text + ('' if p is None else '  %d%%' % int(p * 100)))
        self.g.base.graphicsEngine.renderFrame()

    def loading_done(self):
        if getattr(self, 'load_f', None):
            self.load_f.destroy()
            self.load_f = None
