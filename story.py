"""Сюжет, предметы, заметки, этапы, подсказки, концовки.
ВНИМАНИЕ: этот файл содержит спойлеры. Если хотите пройти игру вслепую — не открывайте его."""
import math
import random
from panda3d.core import Vec3
from meshbuilder import *
from house import C, LZ, W, D

ITEMS = {
    'key_front': ('Ключ от входной двери', ''), 'key_back': ('Ключ от задней двери', ''), 'fuse': ('Предохранитель', ''),
    'flashlight': ('Фонарик', ''), 'battery': ('Батарейки', ''), 'key_bed6': ('Ключ: спальня 6', ''),
    'key_bed2': ('Ключ: спальня 2', ''), 'key_bed4': ('Ключ: спальня 4', ''), 'key_bed5': ('Ключ: спальня 5', ''),
    'matches': ('Спички', ''), 'pen': ('Ручка', ''), 'musicbox': ('Музыкальная шкатулка', ''),
}

NOTES = {
    'memo': ('Служебная записка', 'Дом 251. Жалоба от гостей: «в доме на одну спальню больше, чем в договоре».\n\nПроверь и вернись до утра. Фонарик — в ящике консоли. Если вырубит свет — щиток снаружи, на задней террасе; предохранитель держали на столе под навесом.\n\nНе задерживайся.\n— Р.'),
    'contract': ('Договор аренды', 'ДОМ 251 N MAIN ST\nСпален: 6\nСанузлов: 4\nЭтажей: 2\nГостей: до 14\n\nПримечание: гостевая книга не покидает столовую.'),
    'riddle': ('Листок на столе', 'Код от ящика — то, что в этом доме не сходится. Три цифры:\n\nсколько спален в договоре,\nсколько дверей наверху (смотри записку),\nсколько этажей.'),
    'n_seven': ('Клочок бумаги', 'Я считал двери наверху двенадцать раз.\nКаждый раз — семь.\n\nСемь.'),
    'guestbook': ('Гостевая книга', 'Дом 251. Записи гостей.\n\n«Чудесный дом! Спали плохо: кто-то всю ночь ходил по второму этажу.»\n\n«Нас было шестеро. Утром в списке значилось семь подписей.»\n\n(другим почерком, нервно) «Не подписывайте последнюю страницу».\n\nСтраницы с седьмой по двенадцатую вырваны. Последняя пуста. Вверху — ваше имя, выведенное вашим почерком.\n\nВ каждой спальне должна быть своя страница.'),
    'd1': ('Открытка из гостиной', 'Мы вернулись из города — дверь была открыта, хотя мы запирали. На диване вмятина, как будто кто-то сидел и ждал.'),
    'd2': ('Записка на столе', 'За ужином нас оказалось на одного больше. Никто не мог вспомнить, кто принёс лишнюю тарелку.'),
    'd3': ('Список на кухне', 'Холодильник пел всю ночь. Не гудел — пел. Низко, на два голоса.'),
    'd4': ('Дневник гостьи', 'Мне снилось, что кто-то садится на край кровати и аккуратно поправляет одеяло. Утром одеяло действительно было поправлено.'),
    'd5': ('Из блокнота', 'В комнате наверху всегда пахнет дождём. Даже когда окна заклеены.'),
    'd6': ('Листок в прачечной', 'Бельё, которое я сложил вечером, утром лежало на полу. Вся стопка. Ровным кругом.'),
    'd7': ('Страница из лофта', 'Он стоял на террасе под дождём и смотрел на нас сквозь стекло. Дети решили, что это игра, и помахали ему.'),
    'd8': ('Последний дневник', 'Если вы читаете это, значит, дверь вас пропустила. Это ничего не значит. Она пропускает всех.'),
    'p1': ('Страница 7', 'Ночь первая. Я приехал по жалобе. Свет погас в гостиной, и я спустился к щитку. Всё как обычно. Только книга на столе — её раньше не было.'),
    'p2': ('Страница 8', 'Ночь третья? Я записываю, чтобы не забыть. Дверь закрылась за мной сама. Ключ лежал там, где я его оставил. Откуда я знал, где он лежит?'),
    'p3': ('Страница 9', 'Ночью я видел себя в окне второго этажа. Он стоял и смотрел вниз. Когда я поднялся — на кровати вмятина, ещё тёплая.'),
    'p4': ('Страница 10', 'Я пересчитал двери. Семь. Седьмая — в конце коридора, где стена. Она открывается только тому, кто собрал страницы.'),
    'p5': ('Страница 11', 'Предыдущий смотритель уходит домой, когда новый подписывает книгу. Поэтому он так хочет, чтобы подписали. Он не злой. Он просто очень устал ждать.'),
    'p6': ('Страница 12', 'Если не подписывать и сжечь книгу — дом отпустит, но не сразу. Он пойдёт за тем, кто держит спички. Я пишу в последний раз. Я не помню своего имени.'),
}
DIARIES = ['d1', 'd2', 'd3', 'd4', 'd5', 'd6', 'd7', 'd8']

ENDINGS = {
    'sign': ('ПОДПИСЬ', 'Ручка шла сама. Дом выдохнул.\n\nВы вышли на крыльцо — рассвет, птицы, мокрая трава. Вы не смогли спуститься со ступеней. За спиной, в окне, кто-то помахал вам рукой. Это был предыдущий смотритель. Он наконец уходил домой.\n\nЖалоба в агентство придёт на следующей неделе.'),
    'burn': ('ОГОНЬ', 'Огонь пошёл по страницам. Дом кричал голосами всех гостей.\n\nВы выбежали под дождь и не оглядывались. Утром от дома остался фундамент и обугленная печать. В кармане — ключ от комнаты, которой не было.'),
    'leave': ('ВЫЕЗД', 'Вы закрыли за собой дверь и уехали, не оглядываясь.\n\nНа следующую ночь в агентство пришла новая жалоба. Подпись под ней была вашей.'),
    'truth': ('ШЕСТЬ СПАЛЕН', 'Вы дописали последнюю строку: «Выезд оформлен». Книга закрылась сама.\n\nСвет вернулся. Дождь стих. В доме было шесть спален — ровно шесть, как в договоре.\n\nВ тишине кто-то сказал за вашей спиной: «Спасибо». И больше никого не было.'),
}

# контейнеры: что лежит внутри
CONTENTS = {
    'foyer_console': [dict(kind='flashlight', item='flashlight')],
    'sideboard': [dict(kind='battery', item='battery')],
    'kitchen_drawer': [dict(kind='key', item='key_back', title='Ключ от задней двери')],
    'kitchen_cab': [dict(kind='battery', item='battery'), dict(kind='can', off=(.1, .15, -.2))],
    'island_drawer': [dict(kind='pen', off=(-.1, .2, -.05)), dict(kind='photo', off=(.1, .2, -.05))],
    'primary_night': [dict(kind='page', item='page_1', title='Страница 7', off=(-.05, .2, -.04)), dict(kind='key', item='key_bed6', title='Ключ: спальня 6', off=(.08, .22, -.04))],
    'desk_drawer': [dict(kind='page', item='page_2', title='Страница 8', off=(-.05, .2, -.05)), dict(kind='battery', item='battery', off=(.15, .2, -.05))],
    'bed2_night': [dict(kind='key', item='key_bed4', title='Ключ: спальня 4')],
    'bed2_dresser': [dict(kind='battery', item='battery'), dict(kind='doll', off=(-.2, .25, -.05))],
    'bed3_dresser': [dict(kind='page', item='page_4', title='Страница 10', off=(-.1, .2, -.05))],
    'bed4_dresser': [dict(kind='page', item='page_5', title='Страница 11', off=(-.1, .2, -.05)), dict(kind='toy', off=(.2, .2, -.05))],
    'bed5_night': [dict(kind='page', item='page_6', title='Страница 12', off=(0, .2, -.04))],
    'bed5_dresser': [dict(kind='musicbox', item='musicbox', off=(0, .25, -.05))],
    'jj_cab': [dict(kind='key', item='key_bed5', title='Ключ: спальня 5', off=(0, .08, -.15))],
    'pbath_cab': [dict(kind='note', note='n_seven', title='Клочок бумаги', off=(0, .06, -.1))],
}

HINTS = {
    'arrive': ['Дом ждёт.', 'Входная дверь — на крыльце, E.', 'Подойди к двери и нажми E — ключ у тебя.'],
    'explore': ['Осмотри первый этаж. Гостиная и столовая — слева и справа от прихожей.', 'Фонарик лежит в ящике консоли в прихожей.', 'Зайди в гостиную — там что-то случится.'],
    'blackout': ['Щиток не в доме.', 'Выход на заднюю террасу — через кухню. Нужен ключ.', 'Ключ — в одном из кухонных ящиков (ящик с мелочами у окна).'],
    'fuse': ['Предохранитель оставляли под навесом на террасе.', 'Он лежит на столе справа от двери, на террасе.', 'Щиток — на стене у задней двери. Сначала предохранитель, потом включатель.'],
    'return': ['Возвращайся в дом.', 'Столовая — справа от прихожей.', 'Что-то лежит на столе в столовой.'],
    'pages': ['В каждой спальне — своя страница.', 'Начни с главной спальни: тумбочка у кровати.', 'Ящик стола в спальне 6 закрыт на код. Цифры — в договоре, в записке из ванной и ... посчитай этажи.'],
    'pages_up': ['Наверху темно. Автомат второго этажа — в прачечной.', 'Ключ от спальни 2 висит в прачечной на крючке.', 'Спальня 3 соединена со второй через общую ванную. Ключ от 4 — в тумбочке спальни 2, от 5 — в шкафчике общей ванной.'],
    'insert': ['Страницы пора вернуть.', 'Книга — в столовой, на столе.', 'Нажми E у книги в столовой.'],
    'room7': ['Что-то изменилось наверху.', 'В конце верхнего коридора, справа.', 'Дверь на восточной стене верхнего коридора.'],
    'room7b': ['Выбор — за тобой.', 'На столе: книга, ручка и спички. И дверь.', 'Не смотри на него слишком долго. И не стой спиной.'],
}


def build_room7(h):
    """Седьмая комната — за пределами дома (смещение X=40)."""
    ox, oy = 40.0, 0.0
    b = h.b('room7')
    wood, wall = C(.28, .16, .09), C(.38, .30, .26)
    b.bounds(ox, oy, -.1, ox + 5, oy + 6, 0, wood, M_WOODFLOOR)
    b.bounds(ox, oy, 2.6, ox + 5, oy + 6, 2.7, C(.55, .52, .48), M_CEILING)
    for (x0, y0, x1, y1) in ((ox - .2, oy - .2, ox + 5.2, oy), (ox - .2, oy + 6, ox + 5.2, oy + 6.2), (ox - .2, oy, ox, oy + 6), (ox + 5, oy, ox + 5.2, oy + 6)):
        b.bounds(x0, y0, 0, x1, y1, 2.7, wall, M_WALLPAPER)
        h.collide(x0, y0, x1, y1, 0, 2.7, 'wall')
    # стол с книгой
    b.bounds(ox + 1.5, oy + 4.6, 0, ox + 3.5, oy + 5.5, .76, C(.25, .14, .08), M_WOOD)
    h.collide(ox + 1.5, oy + 4.6, ox + 3.5, oy + 5.5, 0, .76, 'furn')
    # стопки гостевых книг
    for i in range(7):
        sx = ox + .3 + (i % 2) * .5
        sy = oy + .4 + (i // 2) * .9
        for k in range(6 + i):
            b.bounds(sx, sy, k * .05, sx + .35, sy + .3, k * .05 + .045, (.15 + .05 * (k % 3), .08, .07), M_LEATHER)
        h.collide(sx, sy, sx + .35, sy + .3, 0, .6, 'furn')
    # кровать
    b.bounds(ox + 3.8, oy + .4, 0, ox + 4.9, oy + 2.4, .5, C(.4, .35, .3), M_FABRIC)
    h.collide(ox + 3.8, oy + .4, ox + 4.9, oy + 2.4, 0, .5, 'furn')
    # пишущая машинка
    b.bounds(ox + 4.2, oy + 4.8, 0, ox + 4.9, oy + 5.5, .7, C(.2, .15, .1), M_WOOD)
    h.collide(ox + 4.2, oy + 4.8, ox + 4.9, oy + 5.5, 0, .7, 'furn')
    b.bounds(ox + 4.3, oy + 4.9, .7, ox + 4.8, oy + 5.4, .85, C(.08, .08, .09), M_METAL)
    # дверь-выход (декор)
    b.bounds(ox + 2.0, oy - .05, 0, ox + 3.0, oy + .05, 2.1, C(.12, .07, .05), M_PAINT)
    h.lamp_light('L_room7', ox + 2.5, oy + 3.0, 2.5, 0, (ox - .5, oy - .5, -.2, ox + 5.5, oy + 6.5, 2.8), (1.0, .6, .35), .55, 7.5, 'none')
    h.lights[-1]['style'] = 'ceiling'
    h.room7_origin = (ox, oy)


class Story:
    def __init__(self, g):
        self.g = g
        self.stage = 'arrive'
        self.stage_t = 0.0
        self.progress_t = 0.0
        self.hint_level = 0
        self.pages = 0
        self.timer = 0.0
        self.last_hint_press = -99
        self.room7 = False
        self.room7_caught = 0
        self.fire = False
        self.mystery = None
        self.guestbook_obj = None
        self.ended = False
        self.entered = False
        self.blackout_t = None
        self.beat = set()

    # ------------------------------------------------------------------ размещение
    def setup(self, mode):
        g = self.g
        h = g.house
        from objects import Callback
        story = mode in ('story', 'nohints', 'coop')
        self.mode = mode
        # содержимое ящиков
        for c in g.containers.values():
            c.contents = [dict(x) for x in CONTENTS.get(c.cid, [])]
        # свободные предметы
        loose = [
            dict(kind='battery', item='battery', pos=(13.0, 6.0, .96)), dict(kind='battery', item='battery', pos=(5.6, 3.4, .5)),
            dict(kind='battery', item='battery', pos=(.35, 6.3, .5)), dict(kind='battery', item='battery', pos=(1.3, 11.1, .78)),
            dict(kind='battery', item='battery', pos=(11.1, 8.6, LZ[1] + .5)),
            dict(kind='cup', pos=(10.4, 7.8, .96)), dict(kind='cup', pos=(4.9, 3.2, .5)), dict(kind='bottle', pos=(11.5, 7.9, .96)),
            dict(kind='book', pos=(5.4, 3.5, .5), h=30), dict(kind='vase', pos=(5.3, 5.1, .6)), dict(kind='pillow', pos=(4.0, 1.1, .58)),
            dict(kind='toy', pos=(11.5, 8.5, LZ[1] + .1)), dict(kind='stool', pos=(2.4, 7.2, .3)), dict(kind='box', pos=(10.0, 6.5, .1)),
            dict(kind='sidetable', pos=(2.2, 3.0, LZ[1] + .25)), dict(kind='bucket', pos=(7.2, 4.2, LZ[1] + .2)), dict(kind='lantern', pos=(12.5, 12.6, 1.0)),
            dict(kind='fuse', item='fuse', pos=(9.9, 12.7, .78), title='Предохранитель'),
            dict(kind='tin', pos=(10.2, 12.9, .77), color=(.5, .45, .3)),
            dict(kind='key', item='key_bed2', pos=(8.33, 4.55, LZ[1] + 1.35), title='Ключ: спальня 2', frozen=True),
            dict(kind='pot', pos=(.4, 1.0, .25)), dict(kind='doll', pos=(10.5, 3.9, LZ[1] + .85)),
        ]
        if mode == 'free':
            loose = [p for p in loose if p['kind'] not in ('key', 'fuse')]
        if mode.startswith('chal'):
            loose = [p for p in loose if p.get('item') not in ('key_bed2',)]
        for spec in loose:
            fr = spec.pop('frozen', False)
            g.phys.spawn_prop(dict(spec), frozen=fr)
        # заметки
        notes = [
            ('memo', (2.75, 5.15, .88), 'Прочитать записку'), ('contract', (13.0, 6.5, .96), 'Прочитать договор'),
            ('riddle', (.9, 11.0, .8), 'Прочитать листок'),
            ('d1', (4.0, 1.1, .56), 'Прочитать открытку'), ('d2', (10.0, 2.5, .8), 'Прочитать записку'), ('d3', (11.0, 7.9, .96), 'Прочитать список'),
            ('d4', (6.85, 11.2, .62), 'Прочитать дневник'), ('d5', (3.3, 4.3, LZ[1] + .62), 'Прочитать блокнот'), ('d6', (8.2, 4.9, LZ[1] + 1.2), 'Прочитать листок'),
            ('d7', (11.1, 8.6, LZ[1] + .5), 'Прочитать страницу'), ('d8', (.7, 11.0, LZ[1] + .95), 'Прочитать дневник'),
        ]
        for nid, pos, label in notes:
            Callback(g, pos, (.14, .14, .08), label, (lambda n=nid: g.read_note(n)), nid='note_' + nid)
        # щиток
        Callback(g, (13.0, 11.7, 1.5), (.35, .2, .45), lambda: self._breaker_label(), self._breaker, nid='breaker')
        Callback(g, (8.3, 4.7, LZ[1] + 1.55), (.2, .3, .3), lambda: 'Щиток второго этажа' + ('' if not g.power['up'] else ' (включён)'), self._sub_breaker, nid='subbreaker')
        # книга
        self.guestbook_obj = Callback(g, (11.0, 2.5, .83), (.3, .25, .1), lambda: self._book_label(), self._book_use, nid='guestbook')
        self.guestbook_node = self._make_book_node()
        self.guestbook_obj.enabled = False
        self.guestbook_node.hide()
        if mode == 'free':
            g.power['main'] = g.power['up'] = True
            for d in g.doors.values():
                d.locked = None
            self.guestbook_obj.enabled = True
            self.guestbook_node.show()
            self.stage = 'free'
        elif story:
            g.add_item('key_front')
            g.power['main'] = g.power['up'] = True
        else:
            g.power['main'] = g.power['up'] = True
            for d in g.doors.values():
                d.locked = None
        # комната 7
        self._setup_room7()
        g.objective_changed()
        if mode.startswith('chal'):
            self._setup_challenge(mode)
        if mode == 'story' or mode in ('nohints', 'coop'):
            g.doors['front'].locked = 'front'

    def _make_book_node(self):
        mb = MeshBuilder()
        mb.bounds(-.18, -.13, 0, .18, .13, .04, C(.25, .08, .07), M_LEATHER)
        mb.bounds(-.17, -.12, .04, .17, .12, .06, C(.7, .66, .5), M_PAPER)
        n = mb.build('guestbook')
        n.reparentTo(self.g.scene.root)
        n.setPos(11.0, 2.5, .76)
        n.setH(15)
        return n

    # ------------------------------------------------------------------ щитки / книга
    def _breaker_label(self):
        g = self.g
        if g.power['main']:
            return 'Щиток (включён)'
        if not self.g.flag('fuse_in'):
            return 'Щиток: нет предохранителя' if not g.has_item('fuse') else 'Вставить предохранитель'
        return 'Включить рубильник'

    def _breaker(self, who=None):
        g = self.g
        if g.power['main']:
            g.think('Всё включено.')
            return
        if not g.flag('fuse_in'):
            if g.has_item('fuse'):
                g.remove_item('fuse')
                g.set_flag('fuse_in')
                g.sound('pickup', Vec3(13.0, 11.7, 1.5), .8)
                g.think('Предохранитель встал на место.')
                g.set_objective_hint('breaker')
                g.sync_flag('fuse_in')
            else:
                g.think('В щитке пусто. Предохранителя нет.')
            return
        g.sound('breaker', Vec3(13.0, 11.7, 1.5), 1.0)
        g.power['main'] = True
        g.power_restored()
        if self.stage in ('blackout', 'fuse'):
            self.set_stage('return')
        g.net_event('power', 'main', True)

    def _sub_breaker(self, who=None):
        g = self.g
        if g.power['up']:
            g.think('Уже включён.')
            return
        g.sound('breaker', Vec3(8.3, 4.7, 4.5), .9)
        g.power['up'] = True
        g.think('Наверху зажёгся свет.')
        for l in g.lights:
            if l.circuit == 'up':
                l.flicker = 1.5
        g.net_event('power', 'up', True)

    def _book_label(self):
        g = self.g
        if self.stage in ('insert',) and self.pages >= 6:
            return 'Вклеить вырванные страницы'
        return 'Гостевая книга'

    def _book_use(self, who=None):
        g = self.g
        if self.stage == 'insert' and self.pages >= 6:
            self.insert_pages()
            return
        first = not g.flag('book_read')
        g.read_note('guestbook')
        if first and self.stage == 'book':
            g.set_flag('book_read')
            self.set_stage('pages')
            g.think('Шесть страниц. По одной в каждой спальне.', 5)
            g.entity.unlock()

    def on_power_restored(self):
        g = self.g
        if self.stage in ('return',):
            pass

    # ------------------------------------------------------------------ этапы
    def set_stage(self, st):
        g = self.g
        self.stage = st
        self.stage_t = 0
        self.progress_t = 0
        self.hint_level = 0
        g.objective_changed()
        g.net_event('stage', st, None)
        g.autosave()

    def objective_text(self):
        s = self.stage
        return {'arrive': 'Войти в дом.', 'explore': 'Осмотреть первый этаж.', 'blackout': 'Найти щиток. Он снаружи, у задней террасы.',
                'fuse': 'Включить электричество.', 'return': 'Вернуться в дом.', 'book': 'Осмотреть столовую.',
                'pages': 'Найти вырванные страницы: %d/6' % self.pages, 'insert': 'Вернуть страницы в гостевую книгу (столовая).',
                'room7': 'Найти дверь в конце верхнего коридора.', 'room7b': 'Сделать выбор.', 'free': 'Свободное исследование.',
                'end': ''}.get(s, '') or ''

    def hint_key(self):
        s = self.stage
        if s == 'blackout' and self.g.has_item('key_back'):
            return 'fuse'
        if s == 'pages' and (not self.g.power['up'] or self.pages >= 3):
            return 'pages_up'
        return s

    def current_hint(self):
        k = self.hint_key()
        arr = HINTS.get(k)
        if not arr:
            return None
        return arr[min(self.hint_level, len(arr) - 1)]

    def on_page(self, idx):
        g = self.g
        self.pages += 1
        self.progress_t = 0
        self.hint_level = 0
        g.objective_changed()
        n = self.pages
        g.think('Страница %d из 6.' % n, 4)
        if n == 1:
            g.director.queue_apparition('hall_far', 6)
        elif n == 2:
            g.entity.start_hunt('page2')
        elif n == 3:
            g.director.queue_event('whispers_bed')
        elif n == 4:
            door = g.doors['jj3']
            door.close(g, slam=True)
            g.set_circuit_flicker('up', 6.0)
            g.director.queue_apparition('behind', 2.0)
        elif n == 5:
            g.entity.start_hunt('page5')
        elif n == 6:
            g.sound('page', None, 1.0)
            g.think('Внизу, в столовой, что-то перелистнулось.', 6)
            self.set_stage('insert')
            g.entity.start_hunt('page6')

    def insert_pages(self):
        g = self.g
        for i in range(1, 7):
            g.remove_item('page_%d' % i)
        g.sound('page', None, 1.0)
        g.ui.show_note('Страницы встали на место', '\n\n'.join(NOTES['p%d' % i][1] for i in range(1, 7)))
        g.set_flag('book_full')
        for i in range(1, 7):
            if 'p%d' % i not in g.notes_found:
                g.notes_found.append('p%d' % i)
        g.after(1.0, lambda: g.weather.force_flash(2))
        g.after(2.5, self._reveal_door)

    def _reveal_door(self):
        g = self.g
        g.sound('knock3', Vec3(13.2, 6.0, 4.3), 1.2, near=4, far=40)
        g.sound('door_slam', Vec3(2, 6, 4.3), .6)
        self.set_stage('room7')
        g.think('Наверху стукнула дверь, которой не было.', 6)
        mb = MeshBuilder()
        mb.bounds(0, -.03, 0, .9, .03, 2.05, (.05, .03, .03), M_PAINT)
        mb.bounds(.7, -.05, .95, .78, .05, 1.0, (.7, .55, .25), M_METAL)
        mb.bounds(-.06, -.04, 0, 0, .04, 2.12, (.5, .45, .38), M_PAINT)
        mb.bounds(.9, -.04, 0, .96, .04, 2.12, (.5, .45, .38), M_PAINT)
        mb.bounds(-.06, -.04, 2.05, .96, .04, 2.12, (.5, .45, .38), M_PAINT)
        n = mb.build('door7')
        n.reparentTo(g.scene.root)
        n.setPos(W - .3, 6.45, LZ[1])
        n.setH(90)
        from objects import Callback
        self.mystery = Callback(g, (W - .35, 6.0, LZ[1] + 1.0), (.3, .5, 1.0), 'Открыть дверь', self.enter_room7, nid='door7')
        g.entity.start_hunt('door7')

    def enter_room7(self, who=None):
        g = self.g
        if self.room7:
            return
        self.room7 = True
        g.sound('door_open', None, 1.0)
        g.ui.fade_to(1.0, 1.4)
        def go():
            ox, oy = g.house.room7_origin
            g.player.teleport(Vec3(ox + 2.5, oy + .9, 0), 0)
            g.entity.leave_house()
            g.ui.fade_to(0.0, .8)
            self.set_stage('room7b')
            g.entity.spawn_angel(Vec3(ox + 2.5, oy + 5.2, 0))
            g.music_start('drone')
            g.weather.set_muted(True)
        g.after(1.6, go)

    def _setup_room7(self):
        g = self.g
        from objects import Callback
        ox, oy = g.house.room7_origin
        self.r7 = {}
        def book():
            if g.flag('chose'):
                return
            g.read_note('guestbook_final') if False else g.ui.show_note('Последняя страница', 'Внизу — пустая строка и ваше имя.\n\nВыбор:\n— подписать (ручка на столе),\n— сжечь (спички рядом),\n— или просто уйти через дверь.')
        Callback(g, (ox + 2.5, oy + 5.05, .8), (.4, .4, .2), 'Гостевая книга', book, nid='r7_book')
        Callback(g, (ox + 2.0, oy + 4.85, .8), (.15, .15, .1), 'Взять ручку и подписать', lambda: self.choose('sign'), nid='r7_pen',
                 cond=lambda: self.room7 and not g.flag('chose'))
        Callback(g, (ox + 3.0, oy + 4.85, .8), (.15, .15, .1), 'Поджечь книгу спичкой', lambda: self.choose('burn'), nid='r7_match',
                 cond=lambda: self.room7 and not g.flag('chose'))
        Callback(g, (ox + 2.5, oy + .2, 1.0), (.5, .3, 1.0), 'Выйти', lambda: self.choose('leave'), nid='r7_exit',
                 cond=lambda: self.room7)
        Callback(g, (ox + 4.55, oy + 5.1, .85), (.35, .3, .2), 'Пишущая машинка', lambda: self.choose('truth'), nid='r7_type',
                 cond=lambda: self.room7 and len([d for d in DIARIES if d in g.notes_found]) >= 8 and not g.flag('chose'))

    def choose(self, what):
        g = self.g
        if g.flag('chose') and what != 'leave':
            return
        if what == 'burn':
            g.set_flag('chose')
            g.sound('match', None, 1.0)
            self.fire = True
            g.think('Огонь пошёл по страницам. Беги к двери!', 6)
            g.entity.angel_rage()
            self.timer = 28.0
            g.set_objective_text('Добежать до двери!')
            g.ui.objective('Добежать до двери!')
            self.r7_fire_start()
            return
        if what == 'leave' and self.fire:
            self.finish('burn')
            return
        if what == 'leave':
            self.finish('leave')
            return
        g.set_flag('chose')
        self.finish(what)

    def r7_fire_start(self):
        g = self.g
        ox, oy = g.house.room7_origin
        g.audio.start_loop('fire', 'fire', .9)
        for l in g.lights:
            if l.name == 'L_room7':
                l.power = 1.2
                l.color = (1.0, .35, .1)
        g.weather.force_flash(1)

    def finish(self, key):
        g = self.g
        if self.ended:
            return
        self.ended = True
        g.set_stage_end()
        t, txt = ENDINGS[key]
        g.ui.fade_to(1.0, .9)
        g.after(1.5, lambda: g.ending(key, t, txt))

    # ------------------------------------------------------------------ испытания
    def _setup_challenge(self, mode):
        g = self.g
        spots = [(13.0, 6.0, .96), (5.6, 3.4, .5), (.35, 6.3, .5), (1.3, 11.1, .78), (11.1, 8.6, LZ[1] + .5), (4.2, 10.4, LZ[1] + .6),
                 (7.5, 9.0, LZ[1] + .1), (10.5, 3.5, LZ[1] + .1), (5.0, 9.8, .1), (2.4, 1.0, .1), (11.0, 11.0, .1), (7.5, 1.5, LZ[1] + .1)]
        self.chal = dict(mode=mode, count=0, need=5, fails=0)
        random.shuffle(spots)
        if mode == 'chal_bat':
            for p in spots[:5]:
                g.phys.spawn_prop(dict(kind='battery', item='chal', pos=p, store=False, title='Батарейки'))
            g.set_objective_text('Собери батарейки: 0/5')
            g.entity.unlock()
            g.entity.chal_loop = True
        elif mode == 'chal_hunt':
            self.chal['need'] = 3
            g.set_objective_text('Переживи охоту: 0/3. Прячься в шкафах и под кроватями.')
            g.entity.unlock()
            g.entity.chal_loop = True
        elif mode == 'chal_quiet':
            self.chal['need'] = 3
            for p in spots[:3]:
                g.phys.spawn_prop(dict(kind='key', item='chal', pos=p, store=False, title='Ключ'))
            g.set_objective_text('Найди 3 ключа. Не бегай: 0/3')
            g.entity.unlock()
            g.entity.chal_loop = False

    def chal_progress(self, what):
        g = self.g
        c = getattr(self, 'chal', None)
        if not c:
            return
        c['count'] += 1
        n = c['count']
        g.set_objective_text({'chal_bat': 'Собери батарейки: %d/%d', 'chal_hunt': 'Переживи охоту: %d/%d', 'chal_quiet': 'Найди 3 ключа. Не бегай: %d/%d'}[c['mode']] % (n, c['need']))
        if n >= c['need']:
            g.after(1.0, lambda: g.ending('chal', 'ИСПЫТАНИЕ ПРОЙДЕНО', 'Ты справился. Дом тебя запомнил.'))

    # ------------------------------------------------------------------ обновление
    def update(self, dt):
        g = self.g
        p = g.player
        self.stage_t += dt
        self.progress_t += dt
        st = self.stage
        pos = p.pos
        mode = self.mode
        if mode == 'story' or mode in ('nohints', 'coop'):
            if st == 'arrive' and pos.y > 1.6 and pos.x < 3.0 and pos.z < 1:
                d = g.doors['front']
                d.close(g, slam=True)
                d.stuck = True
                g.set_stage_flag_entered()
                self.set_stage('explore')
                g.think('Дверь захлопнулась. Ключ больше не поворачивается.', 5)
            elif st == 'explore':
                if (pos.x > 3.5 and pos.y < 5.0 and pos.z < 1) or self.stage_t > 180:
                    self.start_blackout()
            elif st == 'blackout' and self.blackout_t is not None:
                self.blackout_t -= dt
            elif st == 'return':
                if self.stage_t > 1.0 and pos.y < 11.3 and pos.z < 1 and 3 < pos.x < 13.3 or (pos.y < 8 and pos.x < 3):
                    self.set_stage('book')
                    self.guestbook_obj.enabled = True
                    self.guestbook_node.show()
                    g.after(2.0, self._book_appears)
            elif st == 'room7b' and self.fire:
                self.timer -= dt
                g.ui.hint('Огонь! Беги к двери!  %d' % max(0, int(self.timer)), 1)
                if self.timer <= 0 and not self.ended:
                    g.entity.force_kill()
            # подсказки
            if g.S['hints'] and mode != 'nohints' and not g.paused_for_ui:
                lim = 90 if g.difficulty == 0 else 140 if g.difficulty == 1 else 220
                if self.progress_t > lim * (self.hint_level + 1) and self.hint_level < 2:
                    self.hint_level += 1
                    h = self.current_hint()
                    if h:
                        g.ui.hint('Подсказка: ' + h, 9)
                elif self.progress_t > lim and self.hint_level == 0:
                    self.hint_level = 0
                    h = self.current_hint()
                    if h and not getattr(self, '_h0', None) == (st, self.hint_level):
                        self._h0 = (st, self.hint_level)
                        g.ui.hint('Подсказка: ' + h, 9)

    def start_blackout(self):
        g = self.g
        if self.blackout_t is not None:
            return
        self.blackout_t = 3.0
        for l in g.lights:
            l.flicker = 1.6
        g.after(1.7, self._cut_power)

    def _cut_power(self):
        g = self.g
        g.power['main'] = g.power['up'] = False
        g.sound('bang', Vec3(13.2, 11.8, 1.5), 1.0)
        g.weather.force_flash(3)
        g.sound('breaker', None, .8)
        self.set_stage('blackout')
        g.think('Свет погас. Надо найти щиток.', 5)
        g.director.cooldown(30)

    def _book_appears(self):
        g = self.g
        g.weather.force_flash(2)
        g.think('Лампы вернулись. На столе в столовой лежит книга, которой раньше не было.', 7)
        g.sound('page', Vec3(11, 2.5, .8), .8)

    def autosave_data(self):
        g = self.g
        return dict(stage=self.stage, pages=self.pages, inventory=g.inventory, notes=g.notes_found, flags=list(g.flags),
                    power=g.power, mode=self.mode)
