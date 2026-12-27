"""Makes every animal's voice and the noises around them. Hardly any recordings (see GIVEN): throats are pulses shaped by the resonances
of a mouth, everything else is shaped noise. Usage: python sounds.py <output folder>"""
import sys, os, wave
import numpy as np
SR = 32000
rng = np.random.default_rng(7)


def curve(points, n):
    t, v = zip(*points); return np.interp(np.linspace(0, 1, n), t, v)


def wander(n, step, draw):
    k = n // step + 2; return np.interp(np.arange(n), np.arange(k) * step, draw(0, 1, k))


def shape(x, bands, tilt=0.0, frame=1024):
    """Filter with resonances that move over time. bands: [(freq points, width, gain)]."""
    hop = frame // 4; w = np.hanning(frame); y = np.zeros(len(x) + frame); f = np.fft.rfftfreq(frame, 1 / SR); pad = np.concatenate([x, np.zeros(frame)])
    n = len(x) // hop + 1
    tracks = [(curve(c, n) if isinstance(c, list) else np.full(n, c), b, g) for c, b, g in bands]
    for i in range(n):
        s = np.fft.rfft(pad[i * hop:i * hop + frame] * w); H = np.full(len(f), 0.02)
        for c, b, g in tracks: H = H + g / (1 + ((f - c[i]) / b) ** 2)
        y[i * hop:i * hop + frame] += np.fft.irfft(s * H * (1 + f / 400) ** -tilt) * w
    return y[:len(x)] / 1.5


def voice(sec, f0, formants, breath=.15, rough=0.0, jitter=.012, tilt=.6, growl=0, env=None, bright=1.2):
    n = int(sec * SR); t = np.arange(n) / SR; p = curve(f0, n)
    wob = wander(n, 400, rng.normal); p = p * (1 + jitter * wob)
    ph = np.cumsum(p) / SR; x = np.zeros(n); top = int(min(60, 9000 / p.min()))
    for k in range(1, top + 1): x += np.sin(2 * np.pi * k * ph + k * k * .3) * k ** -bright * (p * k < SR * .45)
    if rough: # rattling cords: every other pulse weaker, plus uneven loudness
        r = wander(n, 260, lambda a, b, k: rng.random(k)); x *= 1 - rough * (.5 + .5 * np.sin(np.pi * ph * (growl or 1))) * (.4 + r)
    x += breath * rng.normal(0, 1, n) * (.6 + .4 * np.sin(2 * np.pi * ph))
    y = shape(x, formants, tilt); e = curve(env or [(0, 0), (.06, 1), (.75, .85), (1, 0)], n); return y * e


def puff(sec, bands, env, tilt=0): n = int(sec * SR); return shape(rng.normal(0, 1, n), bands, tilt, 512) * curve(env, n)
def join(*parts):
    n = max(int(o * SR) + len(x) for o, x in parts); y = np.zeros(n)
    for o, x in parts: i = int(o * SR); y[i:i + len(x)] += x
    return y
def loud(x, g=1.0): return x / (np.abs(x).max() + 1e-9) * g
def room(x, amount=.25, size=.35):
    n = int(size * 3 * SR); ir = rng.normal(0, 1, n) * np.exp(-np.arange(n) / (size * SR * .45)); ir[:200] = 0
    m = len(x) + n; w = np.fft.irfft(np.fft.rfft(x, m) * np.fft.rfft(ir, m), m); return np.concatenate([x, np.zeros(n)]) + loud(w) * np.abs(x).max() * amount
def click(sec, f, dec): n = int(sec * SR); t = np.arange(n) / SR; return np.sin(2 * np.pi * f * t * np.exp(-t * 3)) * np.exp(-t / dec)

S = {}
E1 = [(0, 0), (.04, 1), (.6, .8), (1, 0)]
# Lupraxi: wolf, with a second thin voice a fifth above
def howl(b, s): return room(join((0, voice(s, [(0, b * .55), (.12, b), (.3, b * 1.12), (.7, b * 1.06), (1, b * .62)], [([(0, 420), (.2, 700), (1, 480)], 120, 1), (1150, 200, .35), (2600, 400, .12)], .05, 0, .006, .5, env=[(0, 0), (.1, .8), (.35, 1), (.75, .8), (1, 0)], bright=1.9)), (.12, .22 * voice(s - .3, [(0, b * .9), (.2, b * 1.5), (.8, b * 1.52), (1, b * 1.1)], [(1300, 300, 1), (2900, 500, .5)], .02, 0, .01, .2, env=[(0, 0), (.3, 1), (.7, .7), (1, 0)], bright=2.4))), .45, .8)
S['lupraxi_call1'] = howl(390, 2.7); S['lupraxi_call2'] = howl(330, 2.4)
S['lupraxi_growl'] = voice(1.6, [(0, 62), (.5, 74), (1, 58)], [(420, 160, 1), (1100, 260, .6), (2500, 600, .3)], .35, .8, .05, .2, bright=.9)
S['lupraxi_attack1'] = voice(.55, [(0, 120), (.2, 190), (1, 95)], [([(0, 500), (.3, 950), (1, 500)], 200, 1), (1700, 350, .7), (3300, 700, .4)], .5, .7, .05, .1, env=E1, bright=.8)
S['lupraxi_attack2'] = join((0, voice(.24, [(0, 210), (.3, 330), (1, 170)], [(900, 260, 1), (1900, 400, .6)], .4, .5, .03, .2, env=E1, bright=.9)), (.27, voice(.3, [(0, 150), (.3, 230), (1, 110)], [(800, 260, 1), (1700, 400, .6)], .5, .7, .04, .2, env=E1, bright=.9)))
S['lupraxi_hurt'] = join((0, voice(.26, [(0, 620), (.3, 980), (1, 540)], [(1200, 300, 1), (2600, 500, .5)], .08, .1, .02, .3, env=E1, bright=1.4)), (.3, .7 * voice(.32, [(0, 760), (.3, 860), (1, 420)], [(1100, 300, 1), (2500, 500, .4)], .08, .1, .02, .3, env=E1, bright=1.5)))
S['lupraxi_death'] = voice(1.3, [(0, 520), (.15, 700), (.5, 380), (1, 150)], [(950, 280, 1), (2100, 500, .4)], .25, .35, .03, .4, env=[(0, 0), (.05, 1), (.4, .6), (1, 0)], bright=1.4)
# Tigrathul: huge chest, double throat
def roar(b, s): return room(join((0, voice(s, [(0, b * .8), (.18, b * 1.35), (.55, b * 1.1), (1, b * .6)], [([(0, 300), (.25, 620), (.7, 520), (1, 300)], 170, 1), (1050, 260, .7), (2400, 700, .35)], .55, .9, .06, .25, env=[(0, 0), (.14, .9), (.4, 1), (.7, .6), (1, 0)], bright=.7)), (0, .6 * voice(s, [(0, b * .4), (.3, b * .6), (1, b * .33)], [(180, 90, 1), (420, 120, .5)], .2, .5, .05, .6, bright=.8))), .3, .7)
S['tigrathul_call1'] = roar(88, 2.1); S['tigrathul_call2'] = roar(74, 2.5)
S['tigrathul_growl'] = voice(2.0, [(0, 34), (.4, 42), (1, 31)], [(260, 110, 1), (720, 200, .6), (1700, 500, .25)], .3, .9, .06, .3, bright=.7)
S['tigrathul_attack1'] = voice(.7, [(0, 90), (.2, 160), (1, 70)], [([(0, 420), (.3, 860), (1, 420)], 220, 1), (1500, 380, .8), (3100, 800, .5)], .8, .85, .06, 0, env=E1, bright=.6); S['tigrathul_attack2'] = voice(.85, [(0, 110), (.25, 135), (1, 60)], [([(0, 700), (.3, 720), (1, 380)], 220, 1), (1350, 350, .7), (3500, 900, .6)], 1.1, .8, .06, 0, env=E1, bright=.6)
S['tigrathul_hurt'] = voice(.6, [(0, 180), (.15, 290), (1, 120)], [(760, 240, 1), (1600, 400, .6)], .5, .6, .05, .2, env=E1, bright=.8)
S['tigrathul_death'] = room(voice(2.0, [(0, 170), (.1, 210), (.45, 100), (1, 36)], [([(0, 700), (1, 280)], 220, 1), (1200, 350, .5)], .6, .8, .06, .3, env=[(0, 0), (.05, 1), (.4, .6), (.8, .35), (1, 0)], bright=.8), .25)
n = int(.45 * SR); S['tigrathul_lash'] = join((0, puff(.32, [([(0, 500), (.7, 3800), (1, 1500)], 500, 1)], [(0, 0), (.6, 1), (1, 0)])), (.21, .9 * puff(.05, [(4200, 2500, 1)], [(0, 1), (.2, .6), (1, 0)])))
# Bovahex: a moo from a chest the size of a barrel, with an odd hollow whistle on top
def moo(b, s): return room(join((0, voice(s, [(0, b * .8), (.2, b * 1.02), (.65, b * 1.12), (1, b * .82)], [([(0, 230), (.25, 360), (.6, 520), (1, 300)], 90, 1), (820, 160, .4), (2100, 400, .08)], .06, .25, .012, .6, env=[(0, 0), (.12, .8), (.6, 1), (.85, .7), (1, 0)], bright=1.0)), (.3, .10 * voice(s - .5, [(0, b * 6), (.5, b * 6.7), (1, b * 6)], [(700, 300, 1)], .02, 0, .004, 0, env=[(0, 0), (.4, 1), (1, 0)], bright=3))), .3, .7)
S['bovahex_call1'] = moo(84, 2.6); S['bovahex_call2'] = moo(70, 2.1)
S['bovahex_snort'] = puff(.6, [([(0, 700), (1, 380)], 260, 1), (1700, 500, .3)], [(0, 0), (.08, 1), (.4, .5), (1, 0)]) * (1 + .5 * np.sin(np.arange(int(.6 * SR)) / SR * 2 * np.pi * 31))
S['bovahex_hurt'] = voice(1.0, [(0, 120), (.25, 175), (1, 100)], [([(0, 400), (.3, 720), (1, 420)], 140, 1), (1200, 240, .5)], .2, .55, .03, .3, bright=.8)
S['bovahex_death'] = room(voice(2.2, [(0, 130), (.2, 150), (1, 42)], [([(0, 650), (1, 260)], 140, 1), (1000, 240, .4)], .25, .6, .03, .4, env=[(0, 0), (.06, 1), (.5, .6), (1, 0)], bright=.9), .25)
# Gazelith: flute-like bleats that shimmer
def bleat(b, s): t = np.arange(int(s * SR)) / SR; return voice(s, [(0, b * .9), (.15, b * 1.15), (.7, b), (1, b * .8)], [(1300, 350, 1), (2700, 500, .5)], .05, 0, .01, .1, env=E1, bright=1.7) * (1 + .55 * np.sin(2 * np.pi * 17 * t))
S['gazelith_call1'] = room(bleat(520, .8), .3); S['gazelith_call2'] = room(join((0, bleat(610, .35)), (.42, bleat(680, .5))), .3)
S['gazelith_alarm'] = join((0, puff(.22, [([(0, 1500), (1, 2600)], 350, 1)], [(0, 0), (.1, 1), (1, 0)])), (.0, .7 * voice(.24, [(0, 900), (.4, 1500), (1, 1100)], [(1800, 500, 1)], .1, 0, .01, 0, env=E1, bright=1.8)))
S['gazelith_hurt'] = bleat(820, .5); S['gazelith_death'] = voice(1.2, [(0, 780), (.2, 900), (1, 260)], [(1300, 350, 1), (2700, 500, .4)], .15, .3, .03, .2, env=[(0, 0), (.05, 1), (.5, .5), (1, 0)], bright=1.5)
# Simiwisp: chirps, coos and giggles; and one very angry screech
def chirp(a, b, s, g=1): return g * voice(s, [(0, a), (.6, b), (1, b * .92)], [(1700, 600, 1), (3400, 800, .5)], .03, 0, .006, 0, env=[(0, 0), (.12, 1), (.6, .7), (1, 0)], bright=2.0)
S['simiwisp_call1'] = room(join(*[(i * .13, chirp(780 + 90 * (i % 3), 1150 + 130 * (i % 2), .11, .7 + .3 * (i % 2))) for i in range(6)]), .2, .2); S['simiwisp_call2'] = room(join((0, chirp(620, 980, .3)), (.34, chirp(820, 1300, .22)), (.62, chirp(1200, 900, .4))), .2, .2)
S['simiwisp_coo'] = voice(.9, [(0, 420), (.3, 560), (.6, 500), (1, 640)], [(800, 260, 1), (2200, 500, .2)], .04, 0, .01, .4, env=[(0, 0), (.2, 1), (.7, .8), (1, 0)], bright=2.0) * (1 + .35 * np.sin(np.arange(int(.9 * SR)) / SR * 2 * np.pi * 24))
def screech(b, s): return voice(s, [(0, b), (.2, b * 1.7), (.7, b * 1.45), (1, b * .9)], [(1900, 500, 1), (3300, 700, .9), (5200, 1200, .5)], .5, .6, .07, 0, env=E1, bright=.7)
S['simiwisp_attack1'] = screech(640, .7); S['simiwisp_attack2'] = join((0, screech(760, .25)), (.27, screech(820, .25)), (.54, screech(700, .4)))
S['simiwisp_hurt'] = join((0, chirp(1500, 900, .18)), (.2, chirp(1350, 620, .3, .8))); S['simiwisp_death'] = voice(1.3, [(0, 1100), (.3, 800), (1, 300)], [(1500, 500, 1), (3000, 700, .3)], .08, .05, .02, .2, env=[(0, 0), (.08, 1), (.5, .5), (1, 0)], bright=1.9)
S['simiwisp_flap'] = puff(.2, [([(0, 260), (.5, 650), (1, 240)], 260, 1)], [(0, 0), (.35, 1), (1, 0)], .5)
# Glacilop
S['glacilop_call1'] = join((0, chirp(1500, 1900, .07)), (.11, chirp(1600, 2100, .07)), (.3, chirp(1400, 1750, .08, .7))); S['glacilop_call2'] = join(*[(i * .055, puff(.03, [(2600, 700, 1)], [(0, 1), (1, 0)])) for i in range(7)])
S['glacilop_alarm'] = join((0, click(.18, 95, .05)), (.2, .8 * click(.18, 90, .05)))
S['glacilop_hurt'] = voice(.4, [(0, 1500), (.2, 2300), (1, 1500)], [(2300, 700, 1), (4200, 900, .4)], .15, .2, .03, 0, env=E1, bright=1.4); S['glacilop_death'] = voice(.6, [(0, 2000), (.3, 1700), (1, 700)], [(2000, 700, 1)], .15, .2, .03, 0, env=E1, bright=1.5)
# around them
S['bite'] = join((0, .9 * click(.12, 120, .03)), (.0, puff(.09, [(1400, 700, 1), (3600, 1200, .6)], [(0, 1), (.3, .5), (1, 0)])), (.05, .7 * puff(.16, [([(0, 900), (1, 420)], 260, 1)], [(0, 0), (.2, 1), (1, 0)])))
S['claw'] = join((0, puff(.22, [([(0, 900), (.6, 3000), (1, 1400)], 600, 1)], [(0, 0), (.5, 1), (1, 0)])), (.14, .9 * puff(.16, [(1100, 500, 1), (4200, 1500, .5)], [(0, 1), (.4, .4), (1, 0)])))
S['splat'] = join((0, puff(.14, [([(0, 1200), (1, 500)], 400, 1)], [(0, 1), (.3, .6), (1, 0)])), *[(.05 + .045 * i, .4 * puff(.05, [(900 + 350 * (i % 3), 200, 1)], [(0, 1), (1, 0)])) for i in range(4)])
S['munch1'] = join(*[(o, puff(.12, [(2400, 1300, 1), (900, 400, .6)], [(0, 0), (.15, 1), (.5, .4), (1, 0)]) * (.4 + .6 * rng.random(int(.12 * SR)))) for o in (0, .34, .7)]); S['munch2'] = join(*[(o, puff(.14, [(1900, 1100, 1), (700, 300, .6)], [(0, 0), (.15, 1), (.5, .4), (1, 0)])) for o in (0, .4)])
for i in (1, 2):
    S[f'step_heavy{i}'] = join((0, click(.25, 62 + 8 * i, .055)), (0, .35 * puff(.14, [(500 + 120 * i, 300, 1)], [(0, 1), (.3, .4), (1, 0)]))); S[f'step_light{i}'] = join((0, .5 * click(.1, 130 + 20 * i, .02)), (0, .5 * puff(.07, [(1300 + 300 * i, 700, 1)], [(0, 1), (.3, .4), (1, 0)])))
S['step_lupraxi'] = join(*[(.3 * i, S[f'step_light{1 + i % 2}']) for i in range(4)], (1.28, np.zeros(1)))
S['step_tigrathul'] = join(*[(.4 * i, S[f'step_light{1 + i % 2}']) for i in range(4)], (1.73, np.zeros(1)))
# Recordings that take the place of made sounds, when they lie next to this file.
# name: (file, rumble below this many Hz taken out, from second, to second)
GIVEN = {'lupraxi_call1': ('Lupraxi1.wav', 0, 0, 0), 'lupraxi_call2': ('Lupraxi2.wav', 0, 0, 0), 'step_lupraxi': ('LupraxiPatter.wav', 110, 0, 0),
         # The Tigrathul's two recordings are long: whole they are its calls; its growl and attack cries are cut from them.
         'tigrathul_call1': ('Tigrathul1.wav', 0, 0, 0), 'tigrathul_call2': ('Tigrathul2.wav', 0, 0, 0), 'tigrathul_growl': ('Tigrathul1.wav', 0, 15.15, 18.2),
         'tigrathul_attack1': ('Tigrathul1.wav', 0, 0, 1.5), 'tigrathul_attack2': ('Tigrathul2.wav', 0, 10.3, 11.7), 'step_tigrathul': ('TigrathulPatter.wav', 0, 0, 0),
         'bovahex_call1': ('Bovahex1.wav', 0, 0, 0), 'bovahex_call2': ('Bovahex1.wav', 0, 0, 0), 'step_heavy1': ('BovahexPatter.wav', 0, 0, .45), 'step_heavy2': ('BovahexPatter.wav', 0, 0, .45),
         'gazelith_call1': ('gazelith1.wav', 0, 0, 0), 'gazelith_call2': ('gazelith1.wav', 0, 0, 0),
         'simiwisp_call1': ('simiwisp1.wav', 0, 0, 0), 'simiwisp_call2': ('simiwisp1.wav', 0, 0, 0), 'simiwisp_coo': ('simiwisp1.wav', 0, 0, 0),
         # its attack recording is two screeches, one after the other; the wings' recording is three beats, of which the first is taken
         'simiwisp_attack1': ('simiwispattack.wav', 0, .2, 2.1), 'simiwisp_attack2': ('simiwispattack.wav', 0, 2.2, 3.25), 'simiwisp_flap': ('wingflap.wav', 0, .55, 1.0)}      # one step; the rest of its second is silence
def given(path, highpass, start, end):
    """One channel at our rate, without rumble or the silence around it, and as loud as the rest."""
    with wave.open(path, 'rb') as w: ch, sr, width = w.getnchannels(), w.getframerate(), w.getsampwidth(); raw = w.readframes(w.getnframes())
    if width not in (2, 3): raise SystemExit(f'{path}: {width * 8} bit is not read here; save it as 16 or 24 bit')
    x = np.frombuffer(raw, '<i2').astype(float) if width == 2 else (np.frombuffer(raw, 'u1').reshape(-1, 3).astype(np.int32) @ [1, 256, 65536] + 2 ** 23) % 2 ** 24 - 2 ** 23
    x = x.reshape(-1, ch).mean(1)
    if end:      # a part of it, faded in and out
        x = x[int(start * sr):int(end * sr)].copy(); i, o = int(.03 * sr), int(.2 * sr); x[:i] *= np.linspace(0, 1, i); x[-o:] *= np.linspace(1, 0, o) ** 2
    X = np.fft.rfft(x); f = np.fft.rfftfreq(len(x), 1 / sr)
    X *= (f > max(highpass, 25)) * (f < SR * .47); m = int(round(len(x) * SR / sr)); k = min(len(X), m // 2 + 1)
    y = np.fft.irfft(np.concatenate([X[:k], np.zeros(m // 2 + 1 - k)]), m) * m / len(x)
    hop = SR // 100; e = np.sqrt(np.convolve(y * y, np.ones(hop) / hop, 'same')); on = np.nonzero(e > e.max() * .03)[0]
    return y[max(on[0] - SR // 25, 0):on[-1] + SR // 8]
here = os.path.dirname(os.path.abspath(__file__)); plain = set()
for name, (file, hp, start, end) in GIVEN.items():
    if os.path.exists(os.path.join(here, file)):
        S[name] = given(os.path.join(here, file), hp, start, end); plain.add(name); print(f'{name}: {file}, {len(S[name]) / SR:.2f} s')
out = sys.argv[1]; os.makedirs(out, exist_ok=True)
for name, x in S.items():
    x = loud(x, .92) if name in plain else loud(np.tanh(loud(x, 1.25)), .92); f = min(200, len(x) // 8); x[:f] *= np.linspace(0, 1, f); x[-f:] *= np.linspace(1, 0, f)
    with wave.open(os.path.join(out, name + '.wav'), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR); w.writeframes((x * 32767).astype('<i2').tobytes())
print(len(S), 'sounds,', round(sum(len(x) for x in S.values()) / SR, 1), 's')
