import json
import os

HERE = os.path.dirname(os.path.abspath(__file__))
PATH = os.path.join(HERE, 'settings.json')
SAVE_PATH = os.path.join(HERE, 'savegame.json')

DEFAULTS = {
    # графика
    'res': '1920x1080', 'fullscreen': True, 'textures': 2, 'shadows': 2, 'lighting': 2, 'post': 2,
    'aa': True, 'effects': 2, 'fps_limit': 144, 'vsync': True,
    # звук
    'vol_master': 1.0, 'vol_amb': 0.9, 'vol_fx': 1.0, 'vol_music': 0.7, 'vol_voice': 1.0, 'vol_radio': 1.0,
    # управление
    'sens': 1.0, 'invert': False, 'fov': 80,
    'keys': {'forward': 'w', 'back': 's', 'left': 'a', 'right': 'd', 'run': 'lshift', 'crouch': 'lcontrol',
             'use': 'e', 'flash': 'f', 'inv': 'tab', 'menu': 'escape', 'breath': 'space', 'battery': 'r',
             'ptt': 'v', 'radio': 'x', 'hint': 'h'},
    # геймплей
    'hints': True, 'dot': 3, 'difficulty': 1, 'bob': 1.0, 'mic_on': True, 'name': 'Игрок',
}

QUALITY_PRESETS = {
    'Низкое': dict(textures=0, shadows=0, lighting=0, post=0, aa=False, effects=0),
    'Среднее': dict(textures=1, shadows=1, lighting=1, post=1, aa=False, effects=1),
    'Высокое': dict(textures=2, shadows=2, lighting=2, post=2, aa=True, effects=2),
    'Ультра': dict(textures=3, shadows=3, lighting=3, post=2, aa=True, effects=2),
}


def load():
    s = json.loads(json.dumps(DEFAULTS))
    try:
        with open(PATH, 'r', encoding='utf-8') as f:
            d = json.load(f)
        for k, v in d.items():
            if k == 'keys':
                s['keys'].update(v)
            elif k in s:
                s[k] = v
    except Exception:
        pass
    return s


def save(s):
    try:
        with open(PATH, 'w', encoding='utf-8') as f:
            json.dump(s, f, ensure_ascii=False, indent=1)
    except Exception:
        pass
