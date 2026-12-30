"""Звук: процедурный синтез (numpy) + пространственный 3D-звук Panda3D.
Если положить свои настоящие записи (wav/ogg/mp3) в папку sounds/ с теми же именами — они заменят синтез."""
import os
import wave
import random
import math
import numpy as np

SR = 22050
HERE = os.path.dirname(os.path.abspath(__file__))
GEN_DIR = os.path.join(HERE, 'sounds_generated')
USER_DIR = os.path.join(HERE, 'sounds')


# ---------------------------------------------------------------- синтез
def _t(d):
    return np.arange(int(SR * d)) / SR


def _noise(d, rng):
    return rng.standard_normal(int(SR * d))


def _band(x, lo, hi, order=2.0):
    X = np.fft.rfft(x)
    f = np.fft.rfftfreq(len(x), 1.0 / SR)
    m = np.ones_like(f)
    if lo > 0:
        m *= 1.0 / (1.0 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    if hi < SR / 2:
        m *= 1.0 / (1.0 + (f / hi) ** (2 * order))
    return np.fft.irfft(X * m, len(x))


def _env(n, a, d, curve=2.0):
    t = np.arange(n) / SR
    e = np.minimum(t / max(a, 1e-4), 1.0) * np.exp(-t / max(d, 1e-4)) ** (1.0)
    return e


def _norm(x, peak=0.8):
    m = np.max(np.abs(x)) + 1e-9
    return x / m * peak


def _reverb(x, decay, rng, wet=0.5):
    n = int(SR * decay * 1.5)
    ir = rng.standard_normal(n) * np.exp(-np.arange(n) / (SR * decay / 4.0))
    ir = _band(ir, 150, 5000)
    ir[0] = 0
    L = len(x) + n
    y = np.fft.irfft(np.fft.rfft(x, L) * np.fft.rfft(ir, L), L)
    y = _norm(y, np.max(np.abs(x)))
    out = np.zeros(L)
    out[:len(x)] += x * (1 - wet)
    out += y * wet
    return out


def _pad(x, d=None):
    return x


def _fade(x, ms=8):
    n = int(SR * ms / 1000)
    if len(x) > 2 * n:
        x[:n] *= np.linspace(0, 1, n)
        x[-n:] *= np.linspace(1, 0, n)
    return x


def _loop_noise(d, lo, hi, rng, order=2.0):
    # периодический шум: шумовой спектр -> irfft бесшовно зацикливается
    n = int(SR * d)
    spec = np.exp(2j * np.pi * rng.random(n // 2 + 1))
    f = np.fft.rfftfreq(n, 1.0 / SR)
    m = np.ones_like(f)
    if lo > 0:
        m *= 1.0 / (1.0 + (lo / np.maximum(f, 1e-3)) ** (2 * order))
    m *= 1.0 / (1.0 + (f / hi) ** (2 * order))
    m[0] = 0
    return np.fft.irfft(spec * m, n)


def synth_all():
    """Возвращает dict name -> (samples, loop?)."""
    rng = np.random.default_rng(251)
    S = {}

    def add(name, x, loop=False):
        S[name] = (np.asarray(x, dtype=np.float64), loop)

    # --- окружение
    add('rain_out', _norm(_loop_noise(8, 600, 7500, rng) * (1 + 0.25 * np.sin(2 * np.pi * _t(8) / 8 * 3)) + _loop_noise(8, 2500, 9000, rng) * 0.5, .55), True)
    r_in = _loop_noise(8, 120, 1100, rng) * 1.0
    add('rain_in', _norm(r_in, .4), True)
    wind = _loop_noise(12, 60, 600, rng) * (0.6 + 0.4 * np.sin(2 * np.pi * _t(12) / 12 * 2)) + _loop_noise(12, 400, 1800, rng) * 0.35 * (0.5 + 0.5 * np.sin(2 * np.pi * _t(12) / 12 * 5 + 1))
    add('wind', _norm(wind, .6), True)
    add('fridge', _norm(sum(np.sin(2 * np.pi * f * _t(4)) * a for f, a in ((100, 1), (200, .4), (300, .2), (50, .3))) + _loop_noise(4, 40, 300, rng) * 0.2, .25), True)
    add('buzz', _norm(sum(np.sign(np.sin(2 * np.pi * 120 * _t(2))) * 0.15 + np.sin(2 * np.pi * 120 * k * _t(2)) / k for k in range(1, 6)) + _loop_noise(2, 2000, 6000, rng) * 0.1, .2), True)
    add('static', _norm(_loop_noise(3, 80, 9000, rng), .5), True)
    add('faucet', _norm(_loop_noise(4, 1500, 7000, rng), .4), True)
    add('fire', _norm(_loop_noise(4, 200, 3000, rng) * (rng.random(int(SR * 4)) < 0.9) + (rng.random(int(SR * 4)) > 0.9985) * rng.standard_normal(int(SR * 4)) * 4, .5), True)
    # дрон (бесшовный: частоты кратны 1/12 Гц)
    T = 12
    tt = _t(T)
    dr = np.zeros_like(tt)
    for f, a in ((55, 1.0), (58.25, .8), (82.5, .5), (110.25, .35), (164.5, .15), (41.0, .6)):
        f = round(f * T) / T
        dr += a * np.sin(2 * np.pi * f * tt + a) * (0.7 + 0.3 * np.sin(2 * np.pi * tt / T * 2 + f))
    dr += _loop_noise(T, 60, 400, rng) * 0.4
    add('drone', _norm(dr, .5), True)
    add('drone2', _norm(_loop_noise(10, 30, 180, rng) * (0.5 + 0.5 * np.sin(2 * np.pi * _t(10) / 10)) + np.sin(2 * np.pi * 73.6 * _t(10)) * .4, .5), True)

    # --- гром
    for i in range(3):
        d = 5.5 + i
        n = int(SR * d)
        t = np.arange(n) / SR
        rum = _band(rng.standard_normal(n), 25, 140 + i * 40)
        e = np.minimum(t / (0.2 + .15 * i), 1) * np.exp(-t / (1.8 + .6 * i))
        rolls = 1 + 0.5 * np.sin(2 * np.pi * t * (1.3 + i * .4) + i)
        x = rum * e * rolls
        crack = _band(rng.standard_normal(n), 800, 6000) * np.exp(-t / 0.07) * (t < 0.4)
        x = _norm(x, .85) + crack * (.5 if i != 2 else .15)
        add('thunder%d' % (i + 1), _norm(x, .9))
    # --- шаги
    def step(kind, i):
        d = .32
        n = int(SR * d)
        t = np.arange(n) / SR
        if kind == 'wood':
            x = np.sin(2 * np.pi * (85 - 40 * t / d) * t) * np.exp(-t / .05) * .9 + _band(rng.standard_normal(n), 250, 1800) * np.exp(-t / .022) * 1.1
            if rng.random() < .35:
                x += _band(rng.standard_normal(n), 400, 900) * np.exp(-t / .12) * .15 * np.sin(2 * np.pi * (180 + 80 * rng.random()) * t)
        elif kind == 'carpet':
            x = _band(rng.standard_normal(n), 80, 700) * np.exp(-t / .045) * 1.0 + np.sin(2 * np.pi * 60 * t) * np.exp(-t / .05) * .5
        elif kind == 'tile':
            x = _band(rng.standard_normal(n), 800, 5500) * np.exp(-t / .012) * 1.0 + np.sin(2 * np.pi * 110 * t) * np.exp(-t / .03) * .4 + _band(rng.standard_normal(n), 2500, 7000) * np.exp(-t / .05) * .15
        elif kind == 'grass':
            x = _band(rng.standard_normal(n), 400, 3500) * np.exp(-t / .07) * (.4 + .4 * np.sin(np.pi * np.minimum(t / .12, 1))) + np.sin(2 * np.pi * 70 * t) * np.exp(-t / .04) * .4
        elif kind == 'gravel':
            x = _band(rng.standard_normal(n), 1200, 8000) * np.exp(-t / .09) * (rng.random(n) > .4) * 1.0 + np.sin(2 * np.pi * 70 * t) * np.exp(-t / .04) * .3
        else:  # stairs
            x = np.sin(2 * np.pi * (95 - 40 * t / d) * t) * np.exp(-t / .045) * 1.0 + _band(rng.standard_normal(n), 200, 1500) * np.exp(-t / .02) * 1.0 + _band(rng.standard_normal(n), 120, 400) * np.exp(-t / .1) * .25
        return _fade(_norm(x, .7))
    for kind in ('wood', 'carpet', 'tile', 'grass', 'gravel', 'stairs'):
        for i in range(4):
            add('step_%s%d' % (kind, i + 1), step(kind, i))
    # --- скрипы пола
    for i in range(3):
        d = .7 + .4 * i
        t = _t(d)
        f = 140 + 90 * rng.random() + 160 * np.sin(np.pi * t / d) + 30 * np.sin(2 * np.pi * 14 * t)
        ph = 2 * np.pi * np.cumsum(f) / SR
        x = (np.sign(np.sin(ph)) * .3 + np.sin(ph) + .4 * np.sin(2 * ph)) * np.sin(np.pi * t / d) ** 1.5
        x = _band(x + _band(rng.standard_normal(len(t)), 500, 3000) * .15, 200, 2400)
        add('creak%d' % (i + 1), _fade(_norm(x, .55), 30))
    # --- двери
    def creak_long(d, lo, hi, seed):
        r = np.random.default_rng(seed)
        t = _t(d)
        f = lo + (hi - lo) * (0.5 + 0.5 * np.sin(2 * np.pi * (1.1 + r.random()) * t / d * 1.5 + r.random() * 6)) + 25 * np.sin(2 * np.pi * 31 * t) * r.random()
        ph = 2 * np.pi * np.cumsum(f) / SR
        x = np.sign(np.sin(ph)) * .35 + np.sin(ph) + .5 * np.sin(3 * ph)
        x *= (0.5 + 0.5 * np.sin(2 * np.pi * (3 + 4 * r.random()) * t)) ** .5 * np.sin(np.pi * t / d) ** 1.2
        return _band(x + _band(r.standard_normal(len(t)), 600, 3000) * .2, 250, 3000)
    for i in range(2):
        d = 1.6 + i * .6
        x = creak_long(d, 260 + 80 * i, 520 + 100 * i, 10 + i)
        click = np.zeros(len(x)); n = int(SR * .02)
        click[:n] = _band(rng.standard_normal(n), 500, 5000) * np.exp(-np.arange(n) / (SR * .004))
        add('door_open%d' % (i + 1), _fade(_norm(x, .6) + click * .4 * 0.5, 20))
    for i in range(2):
        n = int(SR * .5); t = np.arange(n) / SR
        x = np.sin(2 * np.pi * (70 - 25 * t) * t) * np.exp(-t / .07) * 1.0 + _band(rng.standard_normal(n), 150, 2500) * np.exp(-t / .03) * .8
        x[int(SR * .09):] += (_band(rng.standard_normal(n), 1000, 6000) * np.exp(-t / .006))[:n - int(SR * .09)] * .3
        add('door_close%d' % (i + 1), _norm(x, .75))
    n = int(SR * 1.6); t = np.arange(n) / SR
    x = np.sin(2 * np.pi * (60 - 20 * np.minimum(t, .3)) * t) * np.exp(-t / .22) * 1.0 + _band(rng.standard_normal(n), 100, 3000) * np.exp(-t / .06) * 1.2 + _band(rng.standard_normal(n), 60, 400) * np.exp(-t / .5) * .5
    add('door_slam', _norm(x, .95))
    # --- мелкие
    def click(n_ms=30, lo=800, hi=6000, tau=.004, gain=1.0):
        n = int(SR * n_ms / 1000)
        return _band(rng.standard_normal(n), lo, hi) * np.exp(-np.arange(n) / (SR * tau)) * gain
    x = np.concatenate([click(), np.zeros(int(SR * .07)), click(gain=.8)])
    add('lock_click', _norm(x, .6))
    x = np.concatenate([click(40, 500, 3000, .006), np.zeros(int(SR * .09)), click(30, 800, 5000, .004), np.zeros(int(SR * .05)), click(60, 300, 2500, .01)])
    add('unlock', _norm(x, .65))
    add('flashlight', _norm(np.concatenate([click(20, 600, 4000, .003), np.zeros(int(SR * .02))]), .5))
    n = int(SR * .5); t = np.arange(n) / SR
    add('drawer_open', _norm(_band(rng.standard_normal(n), 120, 1500) * np.sin(np.pi * np.minimum(t / .4, 1)) ** .6 * (0.7 + .3 * np.sin(2 * np.pi * 40 * t)) + click(30, 300, 2500, .01)[:1].sum() * 0, .5))
    add('drawer_close', _norm(np.concatenate([_band(rng.standard_normal(int(SR * .25)), 100, 1200) * np.linspace(.3, 1, int(SR * .25)), click(50, 100, 2000, .012, 3)]), .55))
    add('pickup', _norm(click(60, 200, 2500, .015), .4))
    add('page', _norm(_band(rng.standard_normal(int(SR * .35)), 1500, 8000) * np.sin(np.pi * np.linspace(0, 1, int(SR * .35))) ** 2, .4))
    add('switch', _norm(np.concatenate([click(25, 700, 5000, .003), np.zeros(int(SR * .15)), click(15, 500, 3000, .002, .6)]), .6))
    add('breaker', _norm(np.concatenate([click(40, 200, 4000, .01, 2), np.zeros(int(SR * .08)), np.sin(2 * np.pi * 60 * _t(.5)) * np.linspace(.4, 0, int(SR * .5)) + _band(rng.standard_normal(int(SR * .5)), 100, 800) * .2]), .8))
    add('match', _norm(_band(rng.standard_normal(int(SR * .5)), 1500, 8000) * np.exp(-_t(.5) / .15), .4))
    # удары предметов
    def impact(kind, i):
        n = int(SR * .6); t = np.arange(n) / SR
        if kind == 'soft':
            x = _band(rng.standard_normal(n), 60, 600) * np.exp(-t / .05) + np.sin(2 * np.pi * 70 * t) * np.exp(-t / .05) * .6
        elif kind == 'wood':
            f = 180 + 120 * rng.random()
            x = np.sin(2 * np.pi * f * t) * np.exp(-t / .05) * .8 + _band(rng.standard_normal(n), 200, 3000) * np.exp(-t / .02) + np.sin(2 * np.pi * f * 2.3 * t) * np.exp(-t / .03) * .3
        elif kind == 'metal':
            x = sum(np.sin(2 * np.pi * f * (1 + .02 * rng.random()) * t) * np.exp(-t / tau) * a for f, tau, a in ((520, .22, 1), (1170, .15, .7), (2140, .1, .5), (3900, .06, .3))) * .5 + _band(rng.standard_normal(n), 1500, 8000) * np.exp(-t / .008)
        else:  # glass
            x = sum(np.sin(2 * np.pi * f * (1 + .03 * rng.random()) * t) * np.exp(-t / tau) * a for f, tau, a in ((2800, .12, 1), (4300, .09, .8), (6100, .05, .6), (7700, .03, .4))) * .5 + _band(rng.standard_normal(n), 2500, 9000) * np.exp(-t / .006)
        return _fade(_norm(x, .8))
    for kind in ('soft', 'wood', 'metal', 'glass'):
        for i in range(2):
            add('hit_%s%d' % (kind, i + 1), impact(kind, i))
    # --- присутствие
    t = _t(.9)
    hb = np.zeros(len(t))
    for off, a in ((0.0, 1.0), (0.22, .7)):
        i0 = int(off * SR); m = int(SR * .18)
        tt = np.arange(m) / SR
        hb[i0:i0 + m] += (np.sin(2 * np.pi * 52 * tt) * np.exp(-tt / .05) + _band(rng.standard_normal(m), 30, 140) * np.exp(-tt / .04) * .5) * a
    add('heartbeat', _norm(hb, .8))
    def breath(inh, d):
        n = int(SR * d); t = np.arange(n) / SR
        e = np.sin(np.pi * t / d) ** 2
        return _norm(_band(rng.standard_normal(n), 400 if inh else 250, 3500 if inh else 2200) * e, .5)
    add('breath_in', breath(True, 1.2)); add('breath_out', breath(False, 1.5))
    add('breath_loop', _norm(np.concatenate([breath(True, 1.3), np.zeros(int(SR * .3)), breath(False, 1.7), np.zeros(int(SR * .5))]), .4), True)
    for i in range(3):
        d = 2.2 + .4 * i
        t = _t(d)
        n = len(t)
        syl = np.zeros(n)
        k = 4 + i
        for s in range(k):
            c = (s + .5) / k * d
            syl += np.exp(-((t - c) / (.12 + .04 * rng.random())) ** 2) * (.4 + .6 * rng.random())
        voice = _band(rng.standard_normal(n), 500, 4500)
        form = _band(rng.standard_normal(n), 700 + 100 * i, 900 + 100 * i) * 2 + _band(rng.standard_normal(n), 2200, 2600) * 1.5
        x = (voice + form * 1.4) * syl * np.sin(np.pi * t / d) ** .5
        add('whisper%d' % (i + 1), _fade(_norm(_reverb(x, .8, rng, .3), .7), 40))
    def knock(k, gap=.28):
        n = int(SR * (k * gap + .4)); out = np.zeros(n)
        for j in range(k):
            m = int(SR * .25); tt = np.arange(m) / SR
            hit = np.sin(2 * np.pi * 150 * tt) * np.exp(-tt / .035) + _band(rng.standard_normal(m), 200, 2500) * np.exp(-tt / .012) * 1.3
            i0 = int(j * gap * SR + rng.random() * 800)
            out[i0:i0 + m] += hit
        return _norm(out, .9)
    add('knock3', knock(3)); add('knock1', knock(1)); add('knock2', knock(2, .35))
    n = int(SR * 1.2); t = np.arange(n) / SR
    add('bang', _norm(_band(rng.standard_normal(n), 60, 4000) * np.exp(-t / .12) * 1.4 + np.sin(2 * np.pi * (80 - 30 * t) * t) * np.exp(-t / .2), 1.0))
    # стингеры (скример)
    for i in range(2):
        d = 2.6; t = _t(d); n = len(t)
        f1 = 1400 + 900 * i + 600 * np.sin(2 * np.pi * (5 + i * 3) * t)
        ph = 2 * np.pi * np.cumsum(f1) / SR
        scr = (np.sign(np.sin(ph)) * .5 + np.sin(ph * 1.51) * .6 + np.sin(ph * .73) * .5) * np.exp(-t / 1.0)
        scr += _band(rng.standard_normal(n), 1200, 9000) * np.exp(-t / .5) * .8
        low = np.sin(2 * np.pi * (45 + 10 * np.exp(-t * 6)) * t) * np.exp(-t / .6) * 1.5 + _band(rng.standard_normal(n), 40, 300) * np.exp(-t / .3)
        att = np.minimum(t / .005, 1)
        add('stinger%d' % (i + 1), _norm((scr * .7 + low) * att, 1.0))
    # музыкальная шкатулка (минор)
    notes = [659.3, 587.3, 523.3, 493.9, 440.0, 493.9, 523.3, 587.3, 659.3, 659.3, 659.3, 587.3, 587.3, 587.3, 659.3, 783.99, 783.99]
    d = len(notes) * .42 + 1.5; mb = np.zeros(int(SR * d))
    for k, f in enumerate(notes):
        f *= (1 + .004 * (rng.random() - .5))
        m = int(SR * 1.4); tt = np.arange(m) / SR
        v = sum(np.sin(2 * np.pi * f * h * tt) * np.exp(-tt / (.5 / h)) * (1.0 / h ** 1.2) for h in (1, 2.76, 5.4))
        i0 = int(k * .42 * SR)
        mb[i0:i0 + m] += v[:len(mb) - i0]
    add('musicbox', _norm(mb, .5))
    add('radio_beep', _norm(np.sin(2 * np.pi * 1000 * _t(.12)) * np.sin(np.pi * np.linspace(0, 1, int(SR * .12))), .35))
    add('phone_ring', _norm(np.concatenate([(np.sin(2 * np.pi * 440 * _t(.4)) + np.sin(2 * np.pi * 480 * _t(.4))) * (np.sin(2 * np.pi * 20 * _t(.4)) > -.2), np.zeros(int(SR * .2))] * 3), .5))
    add('crackle', _norm(_band(rng.standard_normal(int(SR * 1.0)), 800, 9000) * (rng.random(int(SR * 1.0)) > .96), .5))
    add('shatter', _norm(sum(_band(rng.standard_normal(int(SR * 1.5)), 2000, 10000) * np.exp(-_t(1.5) / (.05 + .1 * k)) * (_t(1.5) > k * .04) for k in range(6)), .9))
    add('footsteps_far', _norm(np.concatenate([step('wood', 0)[:int(SR * .3)], np.zeros(int(SR * .45)), step('wood', 1)[:int(SR * .3)], np.zeros(int(SR * .5)), step('wood', 2)[:int(SR * .3)], np.zeros(int(SR * .4)), step('wood', 3)[:int(SR * .3)]]), .7))
    add('scrape', _norm(_band(rng.standard_normal(int(SR * 1.6)), 100, 1200) * (0.5 + .5 * np.sin(2 * np.pi * 7 * _t(1.6))) * np.sin(np.pi * np.linspace(0, 1, int(SR * 1.6))), .6))
    add('growl', _norm(_band(rng.standard_normal(int(SR * 3)) * (.5 + .5 * np.sign(np.sin(2 * np.pi * 28 * _t(3)))), 70, 700) * np.sin(np.pi * np.linspace(0, 1, int(SR * 3))) ** 1.2, .7))
    add('fadeout', _norm(_band(rng.standard_normal(int(SR * 4)), 40, 300) * np.linspace(1, 0, int(SR * 4)) ** 2, .6))
    return S


def write_wav(path, x):
    x = np.clip(x, -1, 1)
    data = (x * 32767).astype('<i2')
    with wave.open(path, 'wb') as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes(data.tobytes())


def generate_if_needed(progress=None, force=False):
    """Создаёт wav-файлы (один раз). Для каждого звука есть версия _m (приглушённая, за стеной) и _r (эхо большого помещения)."""
    os.makedirs(GEN_DIR, exist_ok=True)
    marker = os.path.join(GEN_DIR, '.v3')
    if os.path.exists(marker) and not force:
        return
    S = synth_all()
    rng = np.random.default_rng(99)
    total = len(S)
    for i, (name, (x, loop)) in enumerate(S.items()):
        write_wav(os.path.join(GEN_DIR, name + '.wav'), _norm(x, .95) if np.max(np.abs(x)) > .95 else x)
        if not loop:
            m = _band(x, 0, 520, 2.0) * 0.8
            write_wav(os.path.join(GEN_DIR, name + '_m.wav'), m)
            if len(x) < SR * 3.2 and not name.startswith(('whisper', 'stinger', 'musicbox', 'thunder')):
                write_wav(os.path.join(GEN_DIR, name + '_r.wav'), _reverb(x, 1.1, rng, .45))
        elif name in ('rain_out',):
            write_wav(os.path.join(GEN_DIR, name + '_m.wav'), _band(x, 0, 900) * .7)
        if progress:
            progress(i / total)
    open(marker, 'w').write('ok')


def sound_path(name):
    for ext in ('.ogg', '.wav', '.mp3'):
        p = os.path.join(USER_DIR, name + ext)
        if os.path.exists(p):
            return p
    p = os.path.join(GEN_DIR, name + '.wav')
    return p if os.path.exists(p) else None


# ---------------------------------------------------------------- менеджер
class AudioSys:
    def __init__(self, base, settings):
        from direct.showbase import Audio3DManager
        self.base = base
        self.s = settings
        self.mgr = base.sfxManagerList[0]
        self.a3d = Audio3DManager.Audio3DManager(self.mgr, base.camera)
        self.a3d.setDropOffFactor(0.9)
        self.a3d.setDistanceFactor(1.0)
        self.playing = []    # (sound, node, base_vol, cat)
        self.loops = {}
        self.occlusion = lambda pos: 0
        self.room_kind = lambda: 'small'     # 'small'|'large'|'outside'
        self.rng = random.Random()
        self.music = None
        self.music_name = None

    def cat_vol(self, cat):
        s = self.s
        base = s.get('vol_master', 1.0)
        c = {'fx': s.get('vol_fx', 1.0), 'amb': s.get('vol_amb', 1.0), 'music': s.get('vol_music', .8),
             'voice': s.get('vol_voice', 1.0), 'radio': s.get('vol_radio', 1.0), 'ui': 1.0}.get(cat, 1.0)
        return base * c

    def _load(self, name, node=None):
        p = sound_path(name)
        if not p:
            return None
        from panda3d.core import Filename
        fn = Filename.fromOsSpecific(p)
        if node is not None:
            return self.a3d.loadSfx(fn.getFullpath())
        return self.mgr.getSound(fn.getFullpath())

    def play(self, name, pos=None, vol=1.0, cat='fx', variants=1, near=3.0, far=30.0, rate=1.0, muffle=None, reverb=None, loop=False):
        """pos: Vec3 мировая позиция (3D) или None (2D)."""
        try:
            if variants > 1:
                name = '%s%d' % (name, self.rng.randint(1, variants))
            occ = 0
            if pos is not None:
                occ = self.occlusion(pos) if muffle is None else (1 if muffle else 0)
            suffix = ''
            if occ > 0:
                suffix = '_m'
            elif reverb or (reverb is None and pos is not None and self.room_kind() == 'large'):
                suffix = '_r'
            snd = None
            node = None
            if pos is not None:
                from panda3d.core import NodePath
                node = self.base.render.attachNewNode('snd')
                node.setPos(pos)
                snd = self._load(name + suffix, node) or self._load(name, node)
                if snd:
                    self.a3d.attachSoundToObject(snd, node)
                    self.a3d.setSoundMinDistance(snd, near)
                    self.a3d.setSoundMaxDistance(snd, far)
            else:
                snd = self._load(name) or None
            if not snd:
                if node is not None:
                    node.removeNode()
                return None
            v = vol * self.cat_vol(cat) * (0.55 if occ > 1 else 1.0)
            snd.setVolume(max(0.0, min(v, 4.0)))
            if rate != 1.0:
                snd.setPlayRate(rate)
            snd.setLoop(loop)
            snd.play()
            self.playing.append((snd, node, vol, cat))
            return snd
        except Exception as e:      # звук не должен ронять игру
            return None

    def start_loop(self, key, name, vol=0.0, cat='amb'):
        if key in self.loops:
            return self.loops[key]
        try:
            snd = self._load(name)
            if not snd:
                return None
            snd.setLoop(True)
            snd.setVolume(0.0)
            snd.play()
            self.loops[key] = dict(snd=snd, vol=vol, target=vol, cat=cat, cur=0.0)
            return self.loops[key]
        except Exception:
            return None

    def loop3d(self, key, name, node, vol=1.0, near=2.0, far=14.0, cat='amb'):
        if key in self.loops:
            return self.loops[key]
        try:
            snd = self._load(name, node)
            if not snd:
                return None
            self.a3d.attachSoundToObject(snd, node)
            self.a3d.setSoundMinDistance(snd, near)
            self.a3d.setSoundMaxDistance(snd, far)
            snd.setLoop(True)
            snd.setVolume(0.0)
            snd.play()
            self.loops[key] = dict(snd=snd, vol=vol, target=vol, cat=cat, cur=0.0)
            return self.loops[key]
        except Exception:
            return None

    def set_loop(self, key, target):
        l = self.loops.get(key)
        if l:
            l['target'] = target

    def music_play(self, name, vol=.7, fade=3.0):
        self.music_target = (name, vol, fade)

    def music_stop(self, fade=3.0):
        self.music_target = (None, 0, fade)

    music_target = (None, 0, 3.0)

    def update(self, dt):
        # цикл звуков
        self.playing = [p for p in self.playing if self._alive(p)]
        for key, l in self.loops.items():
            l['cur'] += (l['target'] - l['cur']) * min(1.0, dt * 2.5)
            try:
                l['snd'].setVolume(max(0.0, l['cur'] * self.cat_vol(l['cat'])))
            except Exception:
                pass
        # музыка (кроссфейд)
        name, vol, fade = self.music_target
        try:
            if self.music and self.music_name != name:
                self.music_vol = getattr(self, 'music_vol', 1.0) - dt / max(fade, .1)
                self.music.setVolume(max(self.music_vol, 0) * self.cat_vol('music') * self._mvol)
                if self.music_vol <= 0:
                    self.music.stop(); self.music = None; self.music_name = None
            if not self.music and name:
                snd = self._load(name)
                if snd:
                    snd.setLoop(True); snd.setVolume(0); snd.play()
                    self.music = snd; self.music_name = name; self.music_vol = 0.0; self._mvol = vol
            elif self.music and self.music_name == name:
                self.music_vol = min(1.0, getattr(self, 'music_vol', 0) + dt / max(fade, .1))
                self._mvol = vol
                self.music.setVolume(self.music_vol * self.cat_vol('music') * vol)
        except Exception:
            pass

    _mvol = 1.0

    def _alive(self, p):
        snd, node, _, _ = p
        try:
            if snd.status() == snd.PLAYING:
                return True
        except Exception:
            pass
        if node is not None:
            try:
                self.a3d.detachSound(snd)
            except Exception:
                pass
            node.removeNode()
        return False
