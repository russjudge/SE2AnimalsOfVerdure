"""The six animals: shape, coat and movement. Run by build.ps1, one Blender per animal:
   blender -b --factory-startup --python animals.py -- <name> <output folder> [sheet only name]"""
import sys, os, math
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kit import *
import meshy, wolf, tiger, cow, gazelle, monkey, rabbit

sin, cos, pi = math.sin, math.cos, math.pi
wave = lambda t, ph=0.0: sin(2 * pi * (t + ph))


# ================================================================ four- and six-legged bodies
def frame(a, hip, shoulder, back=None, neck=None, head=None, tail=None, tailn=3):
    """Spine bones. hip/shoulder: (y, z) of the joints' height on the spine."""
    hy, hz = hip; sy, sz = shoulder
    a.bone('root', None, (0, hy, hz))
    a.bone('spine', 'root', (0, hy + (sy - hy) * 0.36, hz + (sz - hz) * 0.36))
    a.bone('chest', 'spine', (0, hy + (sy - hy) * 0.72, hz + (sz - hz) * 0.72))
    a.bone('neck', 'chest', neck[0]); a.bone('neck2', 'neck', neck[1])
    a.bone('head', 'neck2', head); 
    prev = 'root'
    for i in range(tailn):
        t = np.array(tail[0]) + (np.array(tail[1]) - np.array(tail[0])) * (i / tailn)
        t = t + np.array([0, 0, tail[2] * sin(pi * i / tailn)])
        a.bone(f'tail{i + 1}', prev, t); prev = f'tail{i + 1}'
    a.tail_end = np.array(tail[1], float)


def leg(a, kind, parent, x, pts, radii, blend=None, flat=1.0):
    """pts: joint (y, z) x 5 - hip, knee, hock, ball, tip. kind: names of the bones."""
    names = {'hind': ('thigh', 'shin', 'foot', 'toe'), 'fore': ('arm', 'fore', 'hand', 'claw'), 'mid': ('thighM', 'shinM', 'footM', 'toeM')}[kind]
    for side, sg in (('.R', 1), ('.L', -1)):
        prev = parent
        for n, (y, z) in zip(names, pts[:4]):
            a.bone(n + side, prev, (sg * x, y, z)); prev = n + side
        a.legs.append([n + side for n in names])
    P = [(x, y, z) for y, z in pts]
    for i, n in enumerate(names):
        a.limb(n + '.R', P[i], P[i + 1], radii[i], radii[i + 1], blend, flat, both=True)


def gait(pose, t, phases, duty, stride, lift, flex=45, toeoff=22, squeeze=0.0):
    for name, ph in phases.items():
        dy, dz, pitch = step(t + ph, duty, stride, lift, flex, toeoff)
        pose.foot(name, dy, dz, pitch, squeeze)


def feet_down(pose, dy=0.0):
    for c in pose.a.legs:
        pose.foot(c[0], dy)


def sway_tail(p, t, amp, n, lift=0, speed=1, lag=0.12):
    for i in range(n):
        p.set(f'tail{i + 1}', lift / n, 0, amp * wave(t * speed, -lag * i))


WALK4 = {'thigh.L': 0.0, 'arm.L': 0.75, 'thigh.R': 0.5, 'arm.R': 0.25}
GALLOP = {'thigh.L': 0.0, 'thigh.R': 0.1, 'arm.L': 0.5, 'arm.R': 0.62}
TROT = {'thigh.L': 0.0, 'arm.R': 0.0, 'thigh.R': 0.5, 'arm.L': 0.5}


def quad_clips(a, H, walk, run, tailn=3, jaw=True, ears=True, bound=1.0, taillift=0):
    """Clips every four-legged animal has. H: hip height; walk, run: (seconds, stride, speed)."""
    def idle(p, t):
        feet_down(p)
        p.shift = v3(0.012 * H * wave(t), 0, 0.008 * H * wave(t * 2) - 0.012 * H)
        p.set('chest', 1.0 * wave(t * 2)); p.set('neck', 3 * wave(t, 0.1), 0, 12 * wave(t, 0.25) * pulse(t, 0, .2, .8, 1))
        p.set('head', -2 * wave(t, 0.1), 6 * wave(t, 0.6), 10 * wave(t, 0.2))
        sway_tail(p, t, 10, tailn, taillift)
        if ears: p.both('ear', 0, 0, 14 * pulse(t, .3, .34, .38, .45) + 10 * pulse(t, .7, .74, .76, .82))
    def walkf(p, t):
        gait(p, t, WALK4, 0.62, walk[1], 0.13 * H, 38)
        p.shift = v3(0.015 * H * wave(t), 0, 0.015 * H * wave(2 * t, 0.1) - 0.03 * H)
        p.set('root', 0, 2.5 * wave(t), 3 * wave(t, .2)); p.set('spine', 0, 0, -4 * wave(t, .2)); p.set('chest', 0, -2.5 * wave(t), -2 * wave(t, .2))
        p.set('neck', 4 * wave(2 * t, .2)); p.set('head', -3 * wave(2 * t, .1), 0, 2 * wave(t))
        sway_tail(p, t, 9, tailn, taillift)
    def runf(p, t):
        gait(p, t, GALLOP, 0.30, run[1], 0.30 * H, 70, 35)
        b = wave(t, 0.10)
        p.shift = v3(0, 0, H * (0.07 * bound * wave(t, -0.32) - 0.035))
        p.set('root', -9 * bound * b); p.set('spine', 10 * bound * b); p.set('chest', 9 * bound * b)
        p.set('neck', -12 - 7 * b); p.set('neck2', -4 - 3 * b); p.set('head', 14 + 7 * b)
        for i in range(tailn): p.set(f'tail{i + 1}', 12 / tailn + 9 * wave(t, -.15 * i), 0, 3 * wave(t))
        if ears: p.both('ear', -25)
        if jaw: p.set('jaw', -10 - 5 * b)
    def death(p, t):
        k = pulse(t, 0, .45, 2, 3); buckle = pulse(t, 0, .3, 2, 3)
        thick = getattr(a, 'halfwidth', 0.2 * H)
        p.shift = v3(H * 0.45 * k, 0, -(H - thick) * k + 0.03 * H * pulse(t, .45, .52, .52, .62))
        p.set('root', 0, 86 * k, 0)
        p.set('neck', -10 * k, 0, -18 * k); p.set('neck2', -8 * k, 0, -10 * k); p.set('head', 6 * buckle, 0, -8 * k)
        if jaw: p.set('jaw', -16 * k)
        for s, m in (('.L', .6), ('.R', 1.0)):
            p.set('thigh' + s, 20 * buckle * m); p.set('shin' + s, -38 * buckle * m); p.set('foot' + s, 30 * buckle * m)
            p.set('arm' + s, -22 * buckle * m); p.set('fore' + s, 44 * buckle * m); p.set('hand' + s, -50 * buckle * m)
            p.set('thighM' + s, 14 * buckle * m); p.set('shinM' + s, -30 * buckle * m)
        for i in range(tailn): p.set(f'tail{i + 1}', -18 * k / tailn * 2)
    a.clips += [('idle', 4.0, True, 0, idle), ('walk', walk[0], True, walk[2], walkf), ('run', run[0], True, run[2], runf), ('death', 1.3, False, 0, death)]


def bite_clip(a, H, seconds=0.8, tailn=3):
    def bite(p, t):
        back, go, snap = pulse(t, 0, .2, .25, .4), pulse(t, .25, .45, .55, 1), pulse(t, .1, .32, .42, .5)
        feet_down(p); p.shift = v3(0, H * (0.22 * go - 0.12 * back), H * (0.03 * go - 0.10 * back))
        for s in ('.L', '.R'):
            p.foot('arm' + s, H * 0.35 * go, H * 0.14 * pulse(t, .25, .36, .4, .52), -25 * go)
        p.set('spine', 6 * go - 6 * back); p.set('neck', -14 * go + 16 * back); p.set('neck2', -10 * go + 10 * back)
        p.set('head', 16 * go, 14 * wave(t * 2) * pulse(t, .48, .55, .75, .9), 12 * wave(t * 3) * pulse(t, .48, .55, .75, .9))
        p.set('jaw', -38 * snap); p.both('ear', -30 * go); sway_tail(p, t, 6, tailn, 25 * go)
    a.clips.append(('bite', seconds, False, 0, bite))


def stalk_clip(a, H, seconds, stride, tailn=3, low=.24):
    """Creeping up on something: belly low, head level and still, one slow paw after the other."""
    duty = .68
    def stalk(p, t):
        gait(p, t, WALK4, duty, stride, .15 * H, 34, 16)
        p.shift = v3(.012 * H * wave(t), 0, -low * H + .008 * H * wave(2 * t, .1))
        p.set('root', 3, 2 * wave(t), 3 * wave(t, .2)); p.set('spine', -3, 0, -4 * wave(t, .2)); p.set('chest', -4, -4 * wave(t), -2 * wave(t, .2))
        p.set('neck', -24 + 1.5 * wave(2 * t, .2)); p.set('neck2', -8); p.set('head', 28 - 1.5 * wave(2 * t, .2)); p.both('ear', -14)
        sway_tail(p, t, 5, tailn, -14)
    a.clips.append(('stalk', seconds, True, stride / (duty * seconds), stalk))


def graze_clip(a, H, neck, seconds=5.0, tailn=3, splay=0.0, lean=-4, drop=0.03):
    n1, n2, hd = neck
    def graze(p, t):
        k = pulse(t, 0, .12, .88, 1); chew = wave(t * 9)
        feet_down(p); p.shift = v3(0, H * .02 * k, -H * drop * k)
        for s, q in (('.L', 1), ('.R', -1)): p.foot('arm' + s, H * splay * q * k)
        p.set('root', lean * .5 * k); p.set('chest', lean * k); p.set('neck', n1 * k + 2 * wave(t * 3), 0, 9 * wave(t * 1) * k); p.set('neck2', n2 * k)
        p.set('head', hd * k + 2.5 * chew * k, 0, 6 * wave(t * 2) * k); p.set('jaw', -5 * k * (1 + chew))
        sway_tail(p, t, 16, tailn, 0, 2); p.both('ear', 0, 0, 12 * pulse(t, .4, .42, .45, .5))
    a.clips.append(('graze', seconds, True, 0, graze))


# ================================================================ 1. Lupraxi, the pack hunter
def lupraxi():
    a = Animal('Lupraxi', 0.24); a.halfwidth = 0.12
    frame(a, (-0.36, 0.64), (0.30, 0.66), neck=((0, 0.37, 0.69), (0, 0.47, 0.78)), head=(0, 0.55, 0.86), tail=((0, -0.47, 0.64), (0, -0.98, 0.46), 0.03), tailn=4)
    a.bone('jaw', 'head', (0, 0.60, 0.825))
    for s, g in (('.R', 1), ('.L', -1)): a.bone('ear' + s, 'head', (g * 0.055, 0.565, 0.925))
    leg(a, 'hind', 'root', 0.085, [(-0.36, 0.58), (-0.27, 0.36), (-0.47, 0.21), (-0.43, 0.035), (-0.355, 0.024)], [0.085, 0.05, 0.026, 0.026, 0.022], 0.045)
    leg(a, 'fore', 'chest', 0.082, [(0.27, 0.55), (0.18, 0.37), (0.235, 0.15), (0.265, 0.035), (0.335, 0.024)], [0.07, 0.046, 0.027, 0.028, 0.023], 0.04)
    a.egg('thigh.R', (0.085, -0.35, 0.51), (0.062, 0.11, 0.15), 0.05, (-14, 0, 0), both=True)
    a.egg('arm.R', (0.088, 0.27, 0.52), (0.052, 0.085, 0.15), 0.05, (14, 0, 0), both=True)
    a.egg('root', (0, -0.34, 0.615), (0.115, 0.17, 0.115)); a.egg('spine', (0, -0.09, 0.61), (0.105, 0.24, 0.115)); a.egg('chest', (0, 0.17, 0.575), (0.125, 0.23, 0.175))
    a.egg('chest', (0, 0.33, 0.63), (0.10, 0.12, 0.13)); a.limb('neck', (0, 0.32, 0.68), (0, 0.47, 0.78), 0.115, 0.092); a.limb('neck2', (0, 0.45, 0.77), (0, 0.55, 0.855), 0.095, 0.078)
    # head: broad skull, long wedge of a muzzle
    a.egg('head', (0, 0.585, 0.875), (0.082, 0.105, 0.078), 0.03); a.limb('head', (0, 0.62, 0.868), (0, 0.80, 0.835), 0.056, 0.032, 0.035)
    a.egg('head', (0.047, 0.60, 0.855), (0.035, 0.06, 0.045), 0.03, both=True); a.egg('head', (0, 0.655, 0.905), (0.05, 0.05, 0.025), 0.03)
    a.egg('head', (0.044, 0.673, 0.895), (0.016, 0.02, 0.014), 0.014, cut=True, both=True)
    a.limb('jaw', (0, 0.60, 0.825), (0, 0.775, 0.795), 0.035, 0.018, 0.012); a.egg('head', (0, 0.815, 0.848), (0.021, 0.016, 0.015), 0.012)
    a.limb('ear.R', (0.055, 0.565, 0.925), (0.082, 0.535, 1.045), 0.034, 0.006, 0.02, 0.75, both=True)
    for i in range(4):
        h = a.head(f'tail{i + 1}'); e = a.head(f'tail{i + 2}') if i < 3 else a.tail_end
        a.limb(f'tail{i + 1}', h, e, [0.035, 0.052, 0.058, 0.042][i], [0.052, 0.058, 0.042, 0.006][i], 0.03)
    # alien: a crest of dark quills, a second pair of eyes
    for i in range(17):
        u = i / 16; y = 0.52 - u * 0.86
        z = float(np.interp(y, [-0.35, -0.1, 0.17, 0.33, 0.47, 0.56], [0.725, 0.722, 0.742, 0.765, 0.865, 0.94]))
        b = 'neck2' if y > 0.42 else 'neck' if y > 0.31 else 'chest' if y > 0.05 else 'spine' if y > -0.2 else 'root'
        L = 0.05 + 0.085 * sin(pi * min(1, (1 - u) * 1.05)) 
        for x in (-0.014, 0.014) if i % 2 else (0,):
            a.spike(b, (x, y, z - 0.035), (x * 2.6, y - L * 1.05, z + L * 0.62), 0.011, 'quill', (0, 0, 0.012), 5)
    a.ball('head', (0.046, 0.668, 0.892), 0.0135, 'eye', both=True); a.ball('head', (0.062, 0.628, 0.914), 0.009, 'eye', both=True)
    for x, y, L in ((0.021, 0.785, 0.040), (0.026, 0.755, 0.018), (0.029, 0.73, 0.017), (0.031, 0.705, 0.015), (0.009, 0.80, 0.013)):
        z = 0.838 - 0.03 + (0.785 - y) * 0.05
        a.spike('head', (x, y, z + 0.012), (x * 1.02, y - 0.004, z - L * 0.72), 0.0055, 'tooth', both=True)
    a.spike('jaw', (0.019, 0.772, 0.80), (0.022, 0.776, 0.832), 0.005, 'tooth', both=True)
    for c, pts in (('toe', (-0.355, 0.03)), ('claw', (0.335, 0.03))):
        for dx in (-0.017, 0, 0.017):
            a.spike(c + '.R', (dx + (0.085 if c == 'toe' else 0.082), pts[0] + 0.004, pts[1]), (dx * 1.2 + (0.085 if c == 'toe' else 0.082), pts[0] + 0.040, 0.004), 0.006, 'claw', (0, 0, 0.005), 5, both=True)
    a.face = (0, 0.62, 0.86)
    def coat(p, n, r, fur, R):
        back = smoothstep(0.42, 0.80, p[:, 2] + 0.10 * n[:, 2] + 0.09 * (fbm(p * 9) - .5) - 0.22 * smoothstep(0.3, 0.7, p[:, 1]))
        c = mix(rgb('b9b6a4'), rgb('4b5660'), back); c = mix(c, rgb('1f262d'), smoothstep(0.62, 0.95, back) * smoothstep(0.35, 0.75, fbm(p * 14 + 3)) * .85)
        c = mix(c, rgb('6d5a44'), 0.35 * smoothstep(0.45, 0.7, fbm(p * 6 + 11)))
        legs = smoothstep(0.30, 0.10, p[:, 2]); c = mix(c, rgb('2a2f35'), legs * .75)
        muzzle = smoothstep(0.70, 0.80, p[:, 1]) * (p[:, 2] > 0.6); c = mix(c, rgb('23262a'), muzzle * .8)
        c = c * (0.62 + 0.62 * fur)[:, None]
        # faint blue-green spots along the flanks that shine at night
        q = p.copy(); cell = np.stack([q[:, 1] * 11, q[:, 2] * 11], 1); ci = np.floor(cell); f = cell - ci - .5
        jx, jz = hash2(ci, 1) - .5, hash2(ci, 2) - .5; d = np.hypot(f[:, 0] - jx * .5, f[:, 1] - jz * .5)
        band = smoothstep(.10, .0, np.abs(p[:, 2] - 0.665 - 0.02 * np.sin(p[:, 1] * 9))) * (np.abs(n[:, 0]) > .35) * (p[:, 1] < .42) * (p[:, 1] > -.46)
        spot = smoothstep(0.24, 0.12, d) * band * (hash2(ci, 3) > .35); c = mix(c, rgb('3fd6c0'), spot * .8)
        rough = 0.72 + 0.12 * fur; glow = spot * .30; tint = (r == 0) * (1 - spot) * .0
        c, rough, glow = parts(c, rough, glow, r, R, {'quill': ('14191e', .35, 0), 'eye': ('ffb52e', .1, .8), 'tooth': ('e9e2cf', .3, 0), 'claw': ('1a1a1c', .3, 0)})
        quill = (r == R.get('quill', -1)); c[quill] = mix(c[quill], rgb('2f8f86'), smoothstep(.75, .9, p[quill, 2]) * .4)
        return pupils(c, p, r, R, a), rough, glow, tint
    a.paint = coat
    H = 0.6
    quad_clips(a, H, (0.95, 0.42, 0.71), (0.46, 0.80, 5.8), 4, taillift=0)
    bite_clip(a, H, 0.75, 4); stalk_clip(a, H, .95, .50, 4, .20)
    def howl(p, t):
        k = pulse(t, 0, .18, .82, 1); feet_down(p); p.shift = v3(0, -0.03 * k, -0.02 * k)
        p.set('chest', 8 * k); p.set('neck', 24 * k); p.set('neck2', 20 * k); p.set('head', 14 * k, 0, 5 * wave(t * 2) * k)
        p.set('jaw', -24 * k * (0.85 + .15 * wave(t * 5))); p.both('ear', -30 * k); sway_tail(p, t, 5, 4, -20 * k)
    a.clips.append(('call', 2.8, False, 0, howl))
    a.shots = [('stalk', .1, 80, 8, 1), ('stalk', .6, 40, 10, 1), ('idle', .3, 60, 12, 1), ('run', .15, 80, 8, 1), ('run', .6, 80, 8, 1), ('bite', .36, 50, 10, 1.1), ('call', .5, 70, 6, 1), ('idle', .1, 38, 8, 2.6), ('walk', .3, 180, 25, 1), ('death', 1, 60, 25, 1), ('walk', .6, 90, 5, 1.1)]
    return a


def hash2(c, seed):
    n = (c[:, 0].astype(np.int64) * 374761393 + c[:, 1].astype(np.int64) * 668265263 + seed * 982451653) & 0x7FFFFFFF
    n = ((n ^ (n >> 13)) * 1274126177) & 0x7FFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF).astype(F) / 65535.0


def parts(c, rough, glow, r, R, table):
    rough = np.broadcast_to(rough, (len(c),)).copy().astype(F); glow = np.broadcast_to(glow, (len(c),)).copy().astype(F)
    for k, (hx, ro, gl) in table.items():
        if k in R:
            m = r == R[k]; c[m] = rgb(hx); rough[m] = ro; glow[m] = gl
    return c, rough, glow


def pupils(c, p, r, R, a, slit=0.28, dark='0a0806'):
    """Dark pupils on the outward and forward side of every eyeball."""
    if 'eye' not in R: return c
    for hv, hf, reg, bone in a.hard:
        if reg != 'eye': continue
        mid = (hv.min(0) + hv.max(0)) / 2; rad_ = np.ptp(hv, axis=0).max() / 2
        m = (r == R['eye']) & (np.linalg.norm(p - mid, axis=1) < rad_ * 1.2)
        look = np.array([np.sign(mid[0]) * getattr(a, 'eyeout', .8), getattr(a, 'eyefwd', .6), .08]); look /= np.linalg.norm(look)
        d = (p[m] - mid) / rad_; side = np.cross(look, [0, 0, 1]); side /= np.linalg.norm(side)
        up = np.cross(side, look); e = np.hypot((d @ side) / slit, (d @ up) / .62)
        front = (d @ look) > 0
        cc = c[m]; cc = mix(cc, cc * .45, np.where(front, smoothstep(1.5, 2.2, e) * .8, .8)); c[m] = mix(cc, rgb(dark), np.where(front, smoothstep(1.1, .9, e), 0))
    return c


# ================================================================ 2. Tigrathul, the lone stalker
def tigrathul():
    a = Animal('Tigrathul', 0.38); a.halfwidth = 0.2; a.tex = 2048; a.tris = (17000, 5000, 1300)
    frame(a, (-0.62, 0.94), (0.48, 0.96), neck=((0, 0.60, 0.98), (0, 0.72, 1.05)), head=(0, 0.83, 1.10), tail=((0, -0.80, 0.94), (0, -1.72, 0.62), -0.10), tailn=5)
    a.bone('jaw', 'head', (0, 0.87, 1.045))
    for s, g in (('.R', 1), ('.L', -1)): a.bone('ear' + s, 'head', (g * 0.105, 0.86, 1.20))
    leg(a, 'hind', 'root', 0.15, [(-0.60, 0.84), (-0.45, 0.53), (-0.74, 0.30), (-0.68, 0.055), (-0.55, 0.042)], [0.135, 0.085, 0.05, 0.058, 0.045], 0.07)
    leg(a, 'fore', 'chest', 0.15, [(0.46, 0.80), (0.33, 0.52), (0.41, 0.21), (0.445, 0.058), (0.58, 0.044)], [0.12, 0.08, 0.056, 0.064, 0.050], 0.065)
    a.egg('thigh.R', (0.15, -0.58, 0.74), (0.10, 0.18, 0.23), 0.07, (-14, 0, 0), both=True); a.egg('arm.R', (0.155, 0.45, 0.76), (0.088, 0.14, 0.23), 0.07, (12, 0, 0), both=True)
    a.egg('root', (0, -0.58, 0.89), (0.185, 0.28, 0.18)); a.egg('spine', (0, -0.18, 0.86), (0.175, 0.38, 0.185)); a.egg('chest', (0, 0.26, 0.84), (0.20, 0.36, 0.245))
    a.egg('chest', (0, 0.42, 1.0), (0.13, 0.2, 0.12)); a.limb('neck', (0, 0.52, 0.94), (0, 0.72, 1.04), 0.185, 0.155); a.limb('neck2', (0, 0.70, 1.03), (0, 0.84, 1.10), 0.155, 0.13)
    a.egg('head', (0, 0.90, 1.12), (0.14, 0.15, 0.125), 0.05); a.limb('head', (0, 0.96, 1.085), (0, 1.075, 1.065), 0.082, 0.062, 0.05)
    a.egg('head', (0.045, 1.09, 1.055), (0.042, 0.04, 0.036), 0.025, both=True); a.egg('head', (0.09, 0.93, 1.07), (0.055, 0.08, 0.065), 0.04, both=True); a.egg('head', (0, 0.985, 1.165), (0.055, 0.10, 0.03), 0.04, (-24, 0, 0))
    a.egg('head', (0.071, 1.018, 1.142), (0.024, 0.03, 0.02), 0.02, cut=True, both=True); a.egg('head', (0, 1.125, 1.088), (0.027, 0.018, 0.018), 0.015)
    a.limb('jaw', (0, 0.88, 1.03), (0, 1.075, 0.992), 0.062, 0.036, 0.018)
    a.limb('ear.R', (0.105, 0.86, 1.19), (0.135, 0.85, 1.275), 0.045, 0.026, 0.025, both=True); a.egg('ear.R', (0.127, 0.885, 1.255), (0.022, 0.022, 0.035), 0.015, cut=True, both=True)
    for i in range(5):
        h = a.head(f'tail{i + 1}'); e = a.head(f'tail{i + 2}') if i < 4 else a.tail_end
        a.limb(f'tail{i + 1}', h, e, 0.052 - .005 * i, 0.047 - .005 * i, 0.04)
    # alien: a jointed lash growing from the shoulders, arching over the head and ending in a blade
    arc = [(0, 0.20, 1.06), (0, 0.04, 1.32), (0, 0.06, 1.58), (0, 0.26, 1.77), (0, 0.52, 1.80), (0, 0.74, 1.70), (0, 0.90, 1.52)]
    prev = 'chest'
    for i in range(6): a.bone(f'lash{i + 1}', prev, arc[i]); prev = f'lash{i + 1}'
    lr = [0.082, 0.060, 0.052, 0.046, 0.041, 0.036, 0.026]
    for i in range(6): a.limb(f'lash{i + 1}', arc[i], arc[i + 1], lr[i], lr[i + 1] * .92, 0.022)
    for i in range(1, 6): a.egg(f'lash{i + 1}', arc[i], (lr[i] * 1.25,) * 3, 0.02)
    for i in range(1, 6):     # armour rings and barbs along its back
        A, B = np.array(arc[i]), np.array(arc[i + 1]); d = (B - A) / np.linalg.norm(B - A); out = np.cross([1, 0, 0], d)
        if out @ (A - v3(0, 0.45, 1.35)) < 0: out = -out
        for u in (.25, .7): c = A + (B - A) * u; a.spike(f'lash{i + 1}', c + out * lr[i] * .5, c + out * (lr[i] + 0.055) - d * 0.03, 0.017, 'horn', (0, 0, 0), 5)
    tip = np.array(arc[6]); a.spike('lash6', tip + v3(0, -0.05, 0.05), tip + v3(0, 0.10, -0.30), 0.042, 'blade', (0, 0.055, 0.0), 8, n=9)
    a.spike('lash6', tip + v3(0.02, -0.02, 0.02), tip + v3(0.085, 0.05, -0.13), 0.018, 'blade', (0.02, 0, 0), 6, both=True)
    a.ball('head', (0.073, 1.012, 1.140), 0.0205, 'eye', both=True)
    for x, y, L in ((0.048, 1.088, 0.125), (0.030, 1.105, 0.025), (0.011, 1.112, 0.022), (0.060, 1.045, 0.034), (0.064, 1.01, 0.03)):
        a.spike('head', (x, y, 1.045), (x * .98, y - L * .22, 1.035 - L), 0.0135 if L > .1 else 0.0085, 'tooth', (0, 0.008 if L > .1 else 0, 0), both=True)
    a.spike('jaw', (0.034, 1.075, 1.01), (0.036, 1.082, 1.055), 0.009, 'tooth', both=True)
    for c, y in (('toe', -0.55), ('claw', 0.58)):
        for dx in (-0.045, -0.015, 0.015, 0.045):
            a.egg(c + '.R', (0.15 + dx, y - 0.01, 0.035), (0.019, 0.042, 0.03), 0.014, both=True)
            a.spike(c + '.R', (0.15 + dx, y + 0.018, 0.045), (0.15 + dx * 1.1, y + 0.088, 0.006), 0.0105, 'claw', (0, 0.006, 0.014), 6, both=True)
    a.face = (0, 0.98, 1.10)
    def coat(p, n, r, fur, R):
        x, y, z = p.T
        belly = smoothstep(-.15, -.75, n[:, 2]) * (z > .45)
        c = mix(rgb('c8571d'), rgb('8f2f16'), smoothstep(.8, 1.08, z) * .8); c = mix(c, rgb('e3cfa8'), belly)
        warp = 1.6 * (fbm(p * 3.2 + 5) - .5)
        lg = smoothstep(.62, .5, z)
        s = np.sin(y * 27 + np.abs(x) * 7 + warp * 7) * (1 - lg) + np.sin(z * 38 + warp * 3) * lg
        s2 = np.sin(y * 9 + warp * 9 + z * 5)
        stripe = smoothstep(.35 + .25 * (s2 < 0), .72, s) * (1 - belly * .7) * smoothstep(.10, .25, np.abs(x) + (z > .8) * .2 + lg)
        face = (y > .84) & (z < 1.35) & (z > .95); stripe = np.where(face, stripe * smoothstep(1.02, .92, y), stripe)
        c = mix(c, rgb('16110f'), stripe * .95); edge = smoothstep(.12, .35, s) * (1 - stripe) * (1 - belly) * (z > .55)
        c = mix(c, rgb('e8a13c'), edge * .35); chin = face * smoothstep(1.08, 1.04, z); c = mix(c, rgb('eadfc6'), chin * .8)
        c = c * (0.66 + 0.58 * fur)[:, None]
        lash = (z > 1.12) & (y < .33) | (z > 1.36); hide = lash & (r == 0)
        ring = .5 + .5 * np.sin((y * .6 + z) * 70); c = np.where(hide[:, None], mix(rgb('3a1a26'), rgb('6d2a3a'), ring), c)
        vein = hide * smoothstep(.72, .8, noise(p * 26)); c = mix(c, rgb('ff5a3c'), vein * .7)
        nose = (y > 1.122) & (z > 1.068) & (r == 0); c[nose] = rgb('4a2226')
        glow = vein * .35; rough = np.where(hide, .42, .70 + .12 * fur)
        c, rough, glow = parts(c, rough, glow, r, R, {'horn': ('241318', .35, 0), 'blade': ('d9cdb0', .22, 0), 'eye': ('9dff4a', .1, .7), 'tooth': ('efe6d0', .25, 0), 'claw': ('1c1614', .25, 0)})
        b = r == R.get('blade', -1); c[b] = mix(rgb('5b1f28'), rgb('e6dcc2'), smoothstep(1.52, 1.36, z[b]))
        return pupils(c, p, r, R, a), rough, glow, np.zeros(len(p), F)
    a.paint = coat; a.eyefwd = 1.0; a.eyeout = .55
    H = 0.9
    def lash_idle(p, t, k=1.0):
        for i in range(6): p.set(f'lash{i + 1}', 5 * k * wave(t, -.1 * i), 0, 7 * k * wave(t, .3 - .12 * i))
    quad_clips(a, H, (1.15, 0.62, 0.87), (0.50, 1.30, 8.7), 5, bound=1.15)
    def with_lash(fn, lean):
        def g(p, t):
            fn(p, t); lash_idle(p, t, .6)
            for i in range(1, 6): p.set(f'lash{i + 1}', lean / 5)
        return g
    a.clips = [(n, s, l, v, with_lash(f, {'run': 40, 'death': -60}.get(n, 0) if n != 'death' else 0) if n != 'death' else f) for n, s, l, v, f in a.clips]
    bite_clip(a, H, 0.8, 5); stalk_clip(a, H, 1.2, .80, 5)
    def swipe(p, t):
        up, hit = pulse(t, 0, .28, .36, .5), pulse(t, .34, .5, .62, 1); k = max(up, hit)
        feet_down(p); p.shift = v3(-.04 * k, H * .16 * hit, -H * .03 * k)
        p.foot('arm.R', H * (.28 * up + .62 * hit), H * (.70 * up + .34 * hit), 60 * up - 20 * hit, -.10 * up + .42 * hit)
        p.set('spine', 5 * k, 6 * up - 8 * hit, -9 * up + 12 * hit); p.set('chest', 6 * k, 8 * up - 8 * hit, -8 * up + 12 * hit)
        p.set('neck', 6 * k); p.set('head', -4 * k, 0, 8 * up - 14 * hit); p.set('jaw', -26 * k); p.both('ear', -35 * k); sway_tail(p, t, 12, 5); lash_idle(p, t)
    a.clips.append(('swipe', 0.85, False, 0, swipe))
    def strike(p, t):
        load, hit = pulse(t, 0, .35, .42, .54), pulse(t, .42, .56, .64, 1)
        feet_down(p); p.shift = v3(0, H * (.05 * load + .08 * hit) - .05 * load, -H * (.10 * load + .06 * hit))
        p.set('chest', -4 * hit); p.set('neck', -18 * max(load, hit)); p.set('head', 14 * max(load, hit)); p.set('jaw', -18 * load); p.both('ear', -35 * max(load, hit))
        for i, (l, h) in enumerate(((16, -34), (12, -20), (8, -4), (6, 14), (4, 26), (0, 40))): p.set(f'lash{i + 1}', l * load + h * hit)
        sway_tail(p, t, 10, 5)
    a.clips.append(('strike', 1.0, False, 0, strike))
    def roar(p, t):
        k = pulse(t, 0, .2, .75, 1); feet_down(p); p.shift = v3(0, 0, -.03 * k)
        p.set('neck', 12 * k); p.set('neck2', 8 * k); p.set('head', 6 * k, 5 * wave(t * 3) * k); p.set('jaw', -36 * k); p.both('ear', -35 * k); lash_idle(p, t, 2); sway_tail(p, t, 14, 5)
    a.clips.append(('call', 2.0, False, 0, roar))
    a.shots = [('stalk', .1, 80, 8, 1), ('stalk', .6, 40, 10, 1), ('idle', .3, 60, 10, 1), ('run', .15, 80, 8, 1), ('run', .6, 80, 8, 1), ('swipe', .3, 40, 10, 1), ('strike', .6, 75, 8, 1), ('call', .5, 34, 4, 2.2), ('walk', .3, 150, 25, 1), ('death', 1, 60, 25, 1), ('bite', .36, 60, 8, 1.1)]
    return a


# ================================================================ 3. Bovahex, the six-legged grazer
def bovahex():
    a = Animal('Bovahex', 0.85); a.halfwidth = 0.52; a.tex = 2048; a.tris = (15000, 4500, 1200); a.voxel = 0.034; a.fur = .8
    frame(a, (-1.25, 1.92), (1.05, 2.02), neck=((0, 1.35, 1.95), (0, 1.68, 1.98)), head=(0, 1.98, 2.0), tail=((0, -1.62, 2.0), (0, -1.86, 0.85), 0.0), tailn=4)
    a.bone('jaw', 'head', (0, 2.06, 1.84))
    for s, g in (('.R', 1), ('.L', -1)): a.bone('ear' + s, 'head', (g * 0.24, 1.98, 2.06))
    leg(a, 'hind', 'root', 0.36, [(-1.22, 1.62), (-1.04, 1.02), (-1.38, 0.56), (-1.30, 0.13), (-1.18, 0.09)], [0.33, 0.20, 0.12, 0.125, 0.11], 0.16)
    leg(a, 'mid', 'spine', 0.40, [(-0.12, 1.50), (0.00, 0.98), (-0.20, 0.54), (-0.14, 0.13), (-0.02, 0.09)], [0.27, 0.17, 0.11, 0.12, 0.105], 0.16)
    leg(a, 'fore', 'chest', 0.38, [(1.02, 1.55), (0.86, 1.02), (0.98, 0.52), (1.03, 0.13), (1.15, 0.09)], [0.31, 0.19, 0.12, 0.125, 0.11], 0.16)
    a.egg('thigh.R', (0.34, -1.18, 1.42), (0.23, 0.38, 0.45), 0.16, both=True); a.egg('arm.R', (0.36, 0.98, 1.42), (0.21, 0.33, 0.45), 0.16, both=True)
    a.egg('root', (0, -1.15, 1.72), (0.52, 0.56, 0.46)); a.egg('spine', (0, -0.30, 1.58), (0.60, 0.95, 0.58)); a.egg('chest', (0, 0.62, 1.62), (0.56, 0.72, 0.60)); a.egg('chest', (0, 0.72, 2.12), (0.30, 0.52, 0.34), 0.25)
    a.limb('neck', (0, 1.15, 1.88), (0, 1.68, 1.94), 0.42, 0.31); a.limb('neck2', (0, 1.62, 1.93), (0, 2.0, 1.98), 0.32, 0.25); a.egg('neck', (0, 1.45, 1.52), (0.09, 0.32, 0.26), 0.16)
    a.egg('head', (0, 2.06, 1.98), (0.235, 0.26, 0.22), 0.09); a.limb('head', (0, 2.18, 1.92), (0, 2.52, 1.74), 0.175, 0.145, 0.09); a.egg('head', (0, 2.57, 1.72), (0.17, 0.12, 0.12), 0.06)
    a.egg('head', (0.075, 2.67, 1.755), (0.028, 0.03, 0.022), 0.03, cut=True, both=True); a.limb('jaw', (0, 2.08, 1.80), (0, 2.50, 1.615), 0.115, 0.085, 0.04)
    a.limb('ear.R', (0.23, 1.98, 2.05), (0.52, 1.90, 2.0), 0.055, 0.03, 0.05, both=True); a.egg('ear.R', (0.40, 1.935, 2.02), (0.15, 0.03, 0.075), 0.05, both=True)
    for i in range(4):
        h = a.head(f'tail{i + 1}'); e = a.head(f'tail{i + 2}') if i < 3 else a.tail_end
        a.limb(f'tail{i + 1}', h, e, 0.075 - .012 * i, 0.063 - .012 * i, 0.08)
    a.egg('tail4', a.tail_end + v3(0, 0, 0.02), (0.075, 0.075, 0.2), 0.06)
    a.ball('head', (0.205, 2.16, 2.03), 0.042, 'eye', both=True)
    # broad horns sweeping out and up, and a row of weathered plates down the back
    ts = np.linspace(0, 1, 22)
    a.tube('head', [(0.15 + 0.62 * sin(t * 1.9), 2.02 + 0.30 * t * t, 2.14 + 0.05 * sin(t * 3) + 0.52 * t ** 2.4) for t in ts], [0.088 * (1 - t) ** .7 + .004 for t in ts], 'horn', 10, True, 0.10, 9)
    a.tube('head', [(0.13 + 0.13 * t, 2.16 + 0.16 * t, 2.13 + 0.22 * t) for t in np.linspace(0, 1, 7)], [0.045 * (1 - t) ** .8 + .003 for t in np.linspace(0, 1, 7)], 'horn', 8, True, 0.1, 4)
    for i in range(9):
        y = 1.05 - i * 0.29; z = float(np.interp(y, [-1.6, -1.2, -.3, .3, .72, 1.1, 1.5], [2.03, 2.15, 2.13, 2.27, 2.44, 2.31, 2.22])); b = 'chest' if y > .4 else 'spine' if y > -.7 else 'root'
        w = .17 - .012 * abs(i - 3); h = .15 - .013 * abs(i - 2)
        vs = [(-w, y + .14, z - .07), (w, y + .14, z - .07), (w * .85, y - .15, z - .05), (-w * .85, y - .15, z - .05), (0, y + .02, z + h * .62), (0, y - .21, z + h)]
        a.add(b, vs, [(0, 1, 4), (1, 2, 5, 4), (2, 3, 5), (3, 0, 4, 5), (3, 2, 1, 0)], 'plate')
    for c, y, x in (('toe', -1.18, .36), ('toeM', -.02, .40), ('claw', 1.15, .38)):
        for dx in (-.052, .052): a.ball(c + '.R', (x + dx * 1.15, y - .045, .078), .105, 'hoof', True, 12, 8, (.80, 1.75, .95))
    a.face = (0, 2.2, 1.95); a.eyefwd = .35
    def coat(p, n, r, fur, R):
        x, y, z = p.T
        q = p * np.array([1.0, .9, 1.0], F); m1 = fbm(q * 1.7 + 2, 4); patch = smoothstep(.50, .56, m1)
        c = mix(rgb('7a5136'), rgb('d9ccb0'), patch); c = mix(c, rgb('3c2a22'), smoothstep(.55, .62, fbm(q * 2.6 + 30, 4)) * (1 - patch) * .8)
        c = mix(c, rgb('5f7a4a'), smoothstep(1.75, 2.35, z) * smoothstep(.4, .65, fbm(p * 5 + 8)) * .55)      # moss on its back
        c = mix(c, rgb('3a2c26'), smoothstep(.65, .25, z) * .7); c = mix(c, rgb('b98f7d'), smoothstep(2.50, 2.62, y) * .9)
        c = mix(c, rgb('c9a58e'), smoothstep(-.5, -.95, n[:, 2]) * (z > .8) * (z < 1.5) * .6)
        c = mix(c, rgb('33261f'), (y < -1.7) * smoothstep(1.15, 1.0, z)); c = c * (0.72 + 0.5 * fur)[:, None]
        c, rough, glow = parts(c, .76 + .1 * fur, 0, r, R, {'horn': ('b9ab8c', .45, 0), 'plate': ('6f6a58', .7, 0), 'hoof': ('2b2522', .5, 0), 'eye': ('4a2c12', .08, 0)})
        h = r == R['horn']; c[h] = mix(rgb('4a4034'), rgb('d8cba8'), smoothstep(.2, .8, np.abs(x[h])) * .9) * (.75 + .5 * noise(p[h] * 40))[:, None]
        k = r == R['plate']; c[k] = mix(rgb('57604a'), rgb('8b856c'), fbm(p[k] * 12)) * (.7 + .6 * noise(p[k] * 50))[:, None]
        return pupils(c, p, r, R, a, .5), rough, glow, (r == 0) * .0
    a.paint = coat
    H = 1.75; W6 = {'thigh.L': 0.0, 'thighM.L': .33, 'arm.L': .66, 'thigh.R': .5, 'thighM.R': .83, 'arm.R': .16}
    quad_clips(a, H, (1.9, .80, .68), (.82, 1.55, 4.7), 4)
    def walk(p, t):
        gait(p, t, W6, .62, .80, .16, 30); p.shift = v3(.02 * wave(t), 0, .014 * wave(2 * t) - .04)
        p.set('root', 0, 1.6 * wave(t), 2 * wave(t, .2)); p.set('chest', 0, -1.6 * wave(t), -2 * wave(t, .2)); p.set('neck', -6 + 3 * wave(2 * t, .2)); p.set('head', 4 - 2 * wave(2 * t, .1), 0, 2 * wave(t)); sway_tail(p, t, 9, 4)
    def run(p, t):
        gait(p, t, {'thigh.L': 0, 'thigh.R': .12, 'thighM.L': .33, 'thighM.R': .45, 'arm.L': .62, 'arm.R': .74}, .42, 1.55, .32, 50, 28)
        b = wave(t, .1); p.shift = v3(0, 0, .055 * wave(t, -.3) - .07); p.set('root', -4 * b); p.set('spine', 4 * b); p.set('chest', 4 * b); p.set('neck', -10 - 6 * b); p.set('head', 8 + 5 * b)
        for i in range(4): p.set(f'tail{i + 1}', -14 + 6 * wave(t, -.12 * i), 0, 7 * wave(t)); 
        p.both('ear', 0, 0, -20)
    a.clips = [(n, s, l, v, {'walk': walk, 'run': run}.get(n, f)) for n, s, l, v, f in a.clips]
    graze_clip(a, H, (-56, -30, 14), 6.0, 4, .12, -11, .15)
    def call(p, t):
        k = pulse(t, 0, .25, .7, 1); feet_down(p); p.shift = v3(0, 0, -.03); p.set('neck', 10 * k); p.set('neck2', 8 * k); p.set('head', 14 * k); p.set('jaw', -16 * k); sway_tail(p, t, 9, 4)
    a.clips.append(('call', 2.6, False, 0, call))
    a.shots = [('idle', .3, 60, 10, 1), ('walk', .2, 85, 6, 1), ('run', .5, 80, 8, 1), ('graze', .5, 65, 8, 1), ('idle', .1, 40, 8, 2.4), ('walk', .6, 160, 28, 1), ('call', .5, 30, 5, 1), ('death', 1, 60, 25, 1), ('graze', .4, 20, 12, 1.1)]
    return a


# ================================================================ 4. Gazelith, the swift one with the horns
def gazelith():
    a = Animal('Gazelith', 0.32); a.halfwidth = 0.2; a.tris = (17000, 5000, 1300); a.voxel = .0125
    frame(a, (-0.55, 1.20), (0.42, 1.18), neck=((0, 0.54, 1.24), (0, 0.69, 1.44)), head=(0, 0.80, 1.66), tail=((0, -0.74, 1.20), (0, -0.90, 0.92), 0.0), tailn=2)
    a.bone('jaw', 'head', (0, 0.84, 1.625))
    for s, g in (('.R', 1), ('.L', -1)): a.bone('ear' + s, 'head', (g * 0.06, 0.78, 1.72))
    leg(a, 'hind', 'root', 0.115, [(-0.54, 1.08), (-0.41, 0.76), (-0.67, 0.46), (-0.60, 0.075), (-0.545, 0.03)], [0.115, 0.058, 0.03, 0.026, 0.022], 0.05)
    leg(a, 'fore', 'chest', 0.105, [(0.40, 0.98), (0.31, 0.74), (0.365, 0.40), (0.385, 0.075), (0.44, 0.03)], [0.085, 0.045, 0.027, 0.025, 0.022], 0.045)
    a.egg('thigh.R', (0.112, -0.53, 0.99), (0.075, 0.155, 0.21), 0.06, (-14, 0, 0), both=True); a.egg('arm.R', (0.105, 0.40, 0.95), (0.06, 0.115, 0.19), 0.055, (12, 0, 0), both=True)
    a.egg('root', (0, -0.50, 1.12), (0.155, 0.27, 0.165)); a.egg('spine', (0, -0.12, 1.08), (0.15, 0.36, 0.165)); a.egg('chest', (0, 0.27, 1.04), (0.155, 0.31, 0.21))
    a.limb('neck', (0, 0.44, 1.15), (0, 0.69, 1.44), 0.125, 0.075); a.limb('neck2', (0, 0.67, 1.41), (0, 0.79, 1.65), 0.076, 0.062)
    a.egg('head', (0, 0.83, 1.685), (0.065, 0.095, 0.066), 0.03); a.limb('head', (0, 0.88, 1.67), (0, 1.045, 1.59), 0.048, 0.026, 0.03); a.egg('head', (0, 1.06, 1.585), (0.024, 0.02, 0.02), 0.012)
    a.limb('jaw', (0, 0.86, 1.63), (0, 1.03, 1.562), 0.028, 0.015, 0.012); a.egg('head', (0.052, 0.895, 1.697), (0.016, 0.022, 0.017), 0.014, cut=True, both=True)
    a.limb('ear.R', (0.06, 0.78, 1.72), (0.19, 0.735, 1.80), 0.022, 0.006, 0.02, both=True); a.egg('ear.R', (0.125, 0.76, 1.762), (0.06, 0.013, 0.027), 0.02, (0, -30, 0), both=True)
    a.limb('tail1', (0, -0.74, 1.20), (0, -0.84, 1.06), 0.032, 0.036, 0.03); a.limb('tail2', (0, -0.84, 1.06), (0, -0.90, 0.92), 0.038, 0.008, 0.03)
    a.ball('head', (0.050, 0.890, 1.695), 0.0195, 'eye', both=True)
    # the horns: a lyre-shaped main stem with ridges, a second strand coiling round it, and tines that branch again
    ts = np.linspace(0, 1, 40)
    stem = lambda t: v3(0.035 + 0.24 * sin(pi * t * .95) * (1 - .25 * t) + .06 * t, 0.80 - 0.30 * sin(pi * t * .8) + .10 * t * t, 1.735 + 0.88 * t)
    a.tube('head', [stem(t) for t in ts], [0.026 * (1 - t) ** .6 + .002 for t in ts], 'horn', 8, True, 0.30, 20)
    tc = np.linspace(0, .93, 84); co = []
    for t in tc:
        c = stem(t); d = stem(t + .01) - c; d /= np.linalg.norm(d); u = np.cross(d, [0, 1, 0]); u /= np.linalg.norm(u); w = np.cross(d, u); ang = 2 * pi * 5 * t
        co.append(c + (u * cos(ang) + w * sin(ang)) * (0.036 * (1 - t) ** .5 + .006))
    a.tube('head', co, [0.0085 * (1 - t) + .0022 for t in tc], 'crystal', 5, True)
    for t, L, out in ((.26, .23, 1), (.44, .21, .8), (.60, .17, .9), (.75, .12, .7)):
        c = stem(t); e = c + v3(.55 * out, .50 - t * .5, .62) * L; bend = v3(.03, .03, -.02)
        a.spike('head', c, e, .0125 * (1.15 - t * .5), 'horn', bend, 6, True, 7)
        m = c + (e - c) * .5 + bend; a.spike('head', m, m + v3(-.10, .75, .55) * L * .48, .007, 'crystal', (0, 0, 0), 5, True, 4); a.spike('head', m, m + v3(.75, -.25, .45) * L * .42, .0065, 'crystal', (0, 0, 0), 5, True, 4)
    for c, y, x in (('toe', -.545, .115), ('claw', .44, .105)):
        for dx in (-.013, .013): a.ball(c + '.R', (x + dx, y - .014, .024), .017, 'hoof', True, 8, 5, (.8, 2.0, 1.35))
    a.face = (0, .85, 1.85); a.eyefwd = .3
    def coat(p, n, r, fur, R):
        x, y, z = p.T
        c = mix(rgb('b9743a'), rgb('8d4f28'), smoothstep(1.1, 1.27, z)); white = smoothstep(1.02, .94, z + .02 * np.sin(y * 20) + .25 * np.maximum(0, y - .45)) * (z > .72)
        c = mix(c, rgb('efe6d3'), white); band = smoothstep(.0, -.012, np.abs(z - 1.045 - .018 * np.sin(y * 7)) - .042 * np.sqrt(np.clip(1 - ((y + .08) / .50) ** 2, 0, 1))) * smoothstep(.2, .4, np.abs(n[:, 0])) * (np.abs(y + .08) < .5); c = mix(c, rgb('1f3f45'), band)
        st = smoothstep(.55, .8, np.sin(y * 34 + 4 * fbm(p * 6))) * smoothstep(1.06, 1.12, z) * smoothstep(.0, -.25, y) * (z < 1.36); c = mix(c, rgb('f1e4c8'), st * .75)
        c = mix(c, rgb('e8dcc6'), smoothstep(-.60, -.74, y) * (z > .8) * .9); head = (y > .74) & (z > 1.5); cheek = head * smoothstep(.012, .004, np.abs(z - 1.66 + (y - .9) * .55)) * (np.abs(x) > .02); c = mix(c, rgb('1f2a2c'), cheek * .8)
        c = mix(c, rgb('2a2322'), smoothstep(1.035, 1.055, y) * .9); c = mix(c, rgb('3b2a22'), smoothstep(.45, .15, z) * .55); c = c * (0.70 + 0.52 * fur)[:, None]
        c, rough, glow = parts(c, .70 + .1 * fur, 0, r, R, {'horn': ('2c2a30', .35, 0), 'crystal': ('58e0d2', .12, .28), 'hoof': ('1f1b1a', .4, 0), 'eye': ('120c0a', .05, 0)})
        h = r == R['horn']; c[h] = mix(rgb('3a3036'), rgb('cbb694'), smoothstep(1.75, 2.5, z[h])) * (.75 + .5 * noise(p[h] * 90))[:, None]
        k = r == R['crystal']; c[k] = mix(rgb('2c8f9a'), rgb('9df5e2'), smoothstep(1.75, 2.45, z[k]))
        return c, rough, glow, np.zeros(len(p), F)
    a.paint = coat
    H = 1.1
    quad_clips(a, H, (1.05, .62, .95), (.44, 1.75, 13.2), 2, bound=1.25)
    graze_clip(a, H, (-82, -40, 34), 5.0, 2, .10, -11, .10)
    def alert(p, t):
        k = pulse(t, 0, .08, .92, 1); feet_down(p); p.shift = v3(0, 0, -.01); p.set('neck', 8 * k); p.set('neck2', 6 * k); p.set('head', -8 * k, 0, 24 * pulse(t, .2, .3, .5, .6) * k - 24 * pulse(t, .6, .7, .85, .95)); p.both('ear', 20 * k, 0, 16 * wave(t * 3)); sway_tail(p, t, 25, 2, 0, 4)
    a.clips.append(('call', 2.4, False, 0, alert))
    a.shots = [('idle', .3, 60, 8, 1), ('walk', .2, 85, 6, 1), ('run', .12, 80, 8, 1), ('run', .55, 80, 8, 1), ('graze', .5, 70, 8, 1), ('idle', .1, 30, 5, 2.2), ('walk', .6, 160, 25, 1), ('death', 1, 60, 25, 1), ('call', .4, 8, 5, 1.5)]
    return a


# ================================================================ 5. Simiwisp, the winged friend
def simiwisp():
    a = Animal('Simiwisp', 0.24); a.lip = .12; a.halfwidth = .11; a.tris = (15000, 4500, 1200); a.voxel = .0085
    a.bone('root', None, (0, 0, .37)); a.bone('spine', 'root', (0, .005, .45)); a.bone('chest', 'spine', (0, .01, .54)); a.bone('neck', 'chest', (0, .015, .64)); a.bone('head', 'neck', (0, .02, .68)); a.bone('jaw', 'head', (0, .07, .70))
    T = [(0, -.07, .34), (0, -.17, .27), (0, -.29, .25), (0, -.40, .31), (0, -.46, .43), (0, -.41, .54)]; prev = 'root'
    for i in range(5): a.bone(f'tail{i + 1}', prev, T[i]); prev = f'tail{i + 1}'
    for s, g in (('.R', 1), ('.L', -1)):
        a.bone('ear' + s, 'head', (g * .105, .02, .80))
        leg_ = [(.055, .005, .35), (.075, .055, .20), (.07, .005, .045), (.075, .055, .022)]; prev = 'root'
        for n, q in zip(('thigh', 'shin', 'foot', 'toe'), leg_): a.bone(n + s, prev, (g * q[0], q[1], q[2])); prev = n + s
        up = [(.10, .015, .60), (.20, .02, .49), (.245, .09, .385)]; lo = [(.09, .02, .50), (.165, .045, .40), (.17, .12, .315)]
        for pre, pts in (('arm', up), ('low', lo)):
            prev = 'chest'
            for n, q in zip((pre, pre + 'fore', pre + 'hand'), pts): a.bone(n + s, prev, (g * q[0], q[1], q[2])); prev = n + s
        a.bone('wing' + s, 'chest', (g * .055, -.075, .60)); a.bone('wingm' + s, 'wing' + s, (g * .30, -.13, .74)); a.bone('wingt' + s, 'wingm' + s, (g * .56, -.17, .70))
        a.legs.append([n + s for n in ('thigh', 'shin', 'foot', 'toe')])
    R = '.R'
    a.egg('root', (0, 0, .37), (.092, .082, .085)); a.egg('spine', (0, .012, .455), (.095, .088, .095)); a.egg('chest', (0, .005, .56), (.098, .08, .09)); a.limb('neck', (0, .01, .62), (0, .02, .70), .058, .06)
    a.egg('head', (0, .015, .775), (.125, .108, .108), .03); a.egg('head', (0, .092, .735), (.052, .036, .036), .025); a.egg('head', (.055, .07, .735), (.045, .035, .04), .03, both=True)
    a.egg('head', (.05, .108, .792), (.036, .025, .038), .018, cut=True, both=True); a.egg('jaw', (0, .092, .706), (.034, .026, .013), .008); a.egg('head', (0, .128, .748), (.013, .009, .009), .008)
    a.egg('ear' + R, (.148, .01, .825), (.058, .018, .066), .02, (0, 25, 0), both=True); a.egg('ear' + R, (.15, .032, .826), (.038, .018, .046), .01, (0, 25, 0), cut=True, both=True)
    a.limb('head', (0, .03, .87), (0, -.02, .96), .026, .004, .03); a.limb('head', (.02, .03, .87), (.045, .0, .94), .018, .003, .02, both=True)
    for n, i, r0, r1 in (('thigh', 0, .05, .036), ('shin', 1, .034, .024), ('foot', 2, .026, .024)): a.limb(n + R, leg_[i], leg_[i + 1], r0, r1, .022, both=True)
    a.limb('toe' + R, leg_[3], (.08, .10, .018), .024, .018, .015, both=True)
    for dx in (-.018, 0, .018): a.limb('toe' + R, (.08 + dx * .6, .085, .018), (.08 + dx * 1.5, .128, .013), .012, .009, .008, both=True)
    for pre, pts, rr in (('arm', up, .034), ('low', lo, .029)):
        a.limb(pre + R, pts[0], pts[1], rr, rr * .75, .022, both=True); a.limb(pre + 'fore' + R, pts[1], pts[2], rr * .78, rr * .58, .015, both=True)
        h = np.array(pts[2]); d = h - np.array(pts[1]); d /= np.linalg.norm(d); a.egg(pre + 'hand' + R, h + d * .018, (.02, .024, .022), .012, both=True)
        for k in (-1, 0, 1): a.limb(pre + 'hand' + R, h + d * .028 + v3(.010 * k, 0, 0), h + d * .068 + v3(.019 * k, .006, 0), .0085, .006, .006, both=True)
        a.limb(pre + 'hand' + R, h + d * .012 + v3(-.012, .008, 0), h + d * .038 + v3(-.032, .016, 0), .008, .006, .006, both=True)
    for i in range(5): a.limb(f'tail{i + 1}', T[i], T[i + 1], .021 - .0015 * i, .0195 - .0015 * i, .018)
    a.egg('tail5', T[5], (.036, .036, .045), .02)
    a.limb('wing' + R, (.055, -.07, .60), (.30, -.13, .74), .026, .015, .02, both=True); a.limb('wingm' + R, (.30, -.13, .74), (.56, -.17, .70), .0145, .009, .01, both=True); a.limb('wingt' + R, (.56, -.17, .70), (.84, -.21, .54), .009, .003, .008, both=True)
    # wing skin: a thin two-sided sheet between the arm of the wing and its trailing edge
    lead = [(.06, -.075, .60), (.18, -.105, .675), (.30, -.13, .74), (.43, -.15, .725), (.56, -.17, .70), (.70, -.19, .63), (.84, -.21, .54)]
    trail = [(.055, -.09, .42), (.14, -.125, .375), (.24, -.15, .345), (.37, -.17, .37), (.50, -.185, .36), (.68, -.20, .435), (.845, -.212, .535)]
    N = 5; vs, fs = [], []
    for side in (.0022, -.0022):
        for A, B in zip(lead, trail):
            for j in range(N): u = j / (N - 1); q = np.array(A) + (np.array(B) - np.array(A)) * u; q[1] += side - .035 * sin(pi * u); vs.append(q)
    W = len(lead)
    for i in range(W - 1):
        for j in range(N - 1):
            q = (i * N + j, (i + 1) * N + j, (i + 1) * N + j + 1, i * N + j + 1); fs.append(q); fs.append(tuple(reversed([k + W * N for k in q])))
    a.add('wing' + R, vs, fs, 'wing', True)
    def hw(reg, bone, hv, w):
        if reg != 'wing': return w
        s = bone[-2:]; x = np.abs(hv[:, 0]); w[:] = 0
        k1 = smoothstep(.24, .36, x); k2 = smoothstep(.50, .62, x); c = smoothstep(.11, .05, x) * .5
        w[:, a.index['wing' + s]] = (1 - k1) * (1 - c); w[:, a.index['chest']] = (1 - k1) * c; w[:, a.index['wingm' + s]] = k1 * (1 - k2); w[:, a.index['wingt' + s]] = k2
        return w
    a.hard_weights = hw
    a.ball('head', (.050, .086, .792), .033, 'eye', both=True, seg=18, rings=12); 
    for x in (.012, .022): a.spike('head', (x, .112, .722), (x, .114, .708), .004, 'tooth', both=True)
    a.face = (0, .05, .76); a.eyefwd = 1.0; a.eyeout = .06
    def coat(p, n, r, fur, RR):
        x, y, z = p.T
        c = mix(rgb('2f8d92'), rgb('6a4fb0'), smoothstep(.45, .85, z + .10 * fbm(p * 12))); c = mix(c, rgb('8fd8cf'), smoothstep(.55, .75, fbm(p * 15 + 4)) * .35)
        cream = smoothstep(.0, .035, y) * smoothstep(1.08, .82, np.hypot(x / .070, (z - .47) / .145)) * (np.abs(x) < .09); c = mix(c, rgb('f6e6c4'), cream)
        heart = np.minimum(np.hypot((np.abs(x) - .043) / .062, (z - .790) / .058), np.hypot(x / .070, (z - .735) / .052)); f = smoothstep(.0, .04, y) * smoothstep(1.12, .92, heart); c = mix(c, rgb('fbeed4'), f)
        inner = (np.abs(x) > .11) & (y > .012) & (z > .76); c[inner] = rgb('f3a9a0'); hands = (np.abs(x) > .15) & (z < .42) & (y > .07) | (z < .05); c = mix(c, rgb('4a3a5c'), hands * .8)
        tuft = (y < -.33) & (z > .47) | (z > .885); c = mix(c, rgb('ffc861'), tuft * .9); c = c * (.74 + .46 * fur)[:, None]; c[(y > .126) & (z > .738) & (z < .76)] = rgb('3b2a3a'); smile = (y > .07) & (np.abs(z - (.715 + 7 * x * x)) < .0022) & (np.abs(x) < .036) & (r == 0); c[smile] = rgb('5a2f3c')
        glow = tuft * .22
        c, rough, glow = parts(c, .74 + .1 * fur, glow, r, RR, {'wing': ('7f6fd0', .35, .05), 'eye': ('ffb52a', .06, .15), 'tooth': ('fbf5e6', .3, 0)})
        w = r == RR['wing']; u = np.abs(x[w]); vein = smoothstep(.78, .95, np.abs(np.sin(u * 23 + z[w] * 5))) + smoothstep(.8, .97, noise(p[w] * 34)); c[w] = mix(mix(rgb('5a48b8'), rgb('5fe0d6'), smoothstep(.1, .8, u)), rgb('ffd98a'), np.clip(vein, 0, 1) * .6); glow[w] = .04 + .16 * np.clip(vein, 0, 1)
        c = pupils(c, p, r, RR, a, .60); e = r == RR['eye']
        for s in (-1, 1):
            hl = e & (np.linalg.norm(p - np.array([s * .050 + .012, .114, .806]), axis=1) < .0075); c[hl] = 1; glow[hl] = .5
        return c, rough, glow, np.zeros(len(p), F)
    a.paint = coat
    def wings(p, up, fold=0.0, sweep=0.0):
        """up: degrees above straight out; fold 0 open .. 1 tucked on the back."""
        for s, g in (('.R', 1), ('.L', -1)):
            p.set('wing' + s, 0, -g * (up * (1 - fold) + 22 * fold), g * (-sweep - 50 * fold)); p.set('wingm' + s, 0, -g * up * .45 * (1 - fold) + g * 95 * fold, -g * 18 * fold); p.set('wingt' + s, 0, -g * up * .35 * (1 - fold) + g * 28 * fold, 0)
    def tail(p, t, amp=8, lift=0):
        for i in range(5): p.set(f'tail{i + 1}', lift / 5 + amp * .5 * wave(t, -.1 * i), 0, amp * wave(t, .2 - .1 * i))
    def arms(p, u, l, uf=0, lf=0, spread=0):
        p.both('arm', u, -spread, 0); p.both('low', l, -spread, 0); p.both('armfore', uf); p.both('lowfore', lf)
    def idle(p, t):
        feet_down(p); p.shift = v3(.004 * wave(t), 0, .004 * wave(2 * t) - .01); wings(p, 4 * wave(t), 1); tail(p, t, 10); arms(p, 4 * wave(2 * t), -4 * wave(2 * t), 10, 25)
        p.set('head', 4 * wave(t, .1), 16 * pulse(t, .1, .2, .4, .5) - 14 * pulse(t, .6, .68, .85, .95), 14 * wave(t)); p.both('ear', 0, 0, 14 * pulse(t, .3, .33, .36, .42))
    def walk(p, t):
        for s, ph in (('.L', 0), ('.R', .5)): p.foot('thigh' + s, *step(t + ph, .58, .20, .045, 40))
        p.shift = v3(.012 * wave(t), 0, .012 * wave(2 * t) - .02); wings(p, 0, 1); tail(p, t, 12); p.set('root', -6, 6 * wave(t)); p.set('head', 6, -5 * wave(t))
        for s, g in (('.R', 1), ('.L', -1)): p.set('arm' + s, 28 * g * wave(t)); p.set('low' + s, -24 * g * wave(t)); p.set('armfore' + s, 18); p.set('lowfore' + s, 24)
    def run(p, t):      # leaning forward, in bounds from leg to leg, the lower arms swinging along
        for s, ph in (('.L', 0), ('.R', .5)): p.foot('thigh' + s, *step(t + ph, .38, .38, .10, 60, 30))
        p.shift = v3(.008 * wave(t), 0, .022 * wave(2 * t, .55) - .015); wings(p, 5 * wave(2 * t), .85); tail(p, t, 14, 24); p.set('root', -20, 5 * wave(t)); p.set('neck', 6); p.set('head', 13, -4 * wave(t)); p.both('ear', -20)
        for s, g in (('.R', 1), ('.L', -1)): p.set('arm' + s, 46 * g * wave(t)); p.set('low' + s, -40 * g * wave(t)); p.set('armfore' + s, 42); p.set('lowfore' + s, 46)
    def dangle(p, t, k=1.0):
        for s, g in (('.R', 1), ('.L', -1)): p.set('thigh' + s, (24 + 5 * wave(t, .2 * g)) * k); p.set('shin' + s, -48 * k + 5 * wave(t, .1)); p.set('foot' + s, -30 * k)
    def hover(p, t):
        f = wave(t * 4); p.shift = v3(.01 * wave(t), 0, .018 * wave(t * 4, .27) + .02 * wave(t)); wings(p, 34 * f + 8, 0, 8 * wave(t * 4, .25)); dangle(p, t); tail(p, t, 14, -20); arms(p, 14 + 5 * wave(t), 22 - 5 * wave(t), 34, 40)
        p.set('head', 3 * wave(t), 10 * wave(t, .3), 10 * wave(t, .1))
    def fly(p, t):
        f = wave(t * 2); p.shift = v3(0, 0, .035 * wave(t * 2, .27)); p.set('root', -58); wings(p, 46 * f + 6, 0, 10 * wave(t * 2, .25)); dangle(p, t, -.3); p.both('thigh', -26); tail(p, t, 8, 26); arms(p, -34, -40, 16, 16); p.set('neck', 22); p.set('head', 30)
    def curious(p, t):
        k = pulse(t, 0, .12, .88, 1); f = wave(t * 8); p.shift = v3(.02 * wave(t * 2), .04 * k, .016 * wave(t * 8, .27)); wings(p, 34 * f + 8, 0, 8 * wave(t * 8, .25)); dangle(p, t); tail(p, t * 2, 18, -10)
        p.set('arm.R', 95 * k + 6 * wave(t * 6), 0, 0); p.set('armfore.R', 34 * k, 0, 24 * wave(t * 6) * k); p.set('arm.L', 30 * k); p.set('armfore.L', 40 * k); p.both('low', 40 * k); p.both('lowfore', 50 * k)
        p.set('head', 6 * k, 26 * wave(t * 1.0) * k, 8 * wave(t * 2)); p.set('jaw', -9 * k); p.both('ear', 0, 0, 12 * wave(t * 4))
    def greet(p, t):      # on its feet: head to one side, waving
        k = pulse(t, 0, .12, .88, 1); feet_down(p); p.shift = v3(.008 * wave(t * 2), 0, .006 * wave(t * 4) - .012); wings(p, 4 * wave(t * 2), 1 - .12 * k); tail(p, t * 2, 16)
        p.set('arm.R', 95 * k + 6 * wave(t * 6) * k, 0, 0); p.set('armfore.R', 34 * k + 10, 0, 24 * wave(t * 6) * k); p.set('arm.L', 16 * k); p.set('armfore.L', 10 + 26 * k); p.both('low', 18 * k); p.both('lowfore', 25 + 20 * k)
        p.set('head', 5 * k, 24 * wave(t) * k, 8 * wave(t * 2) * k); p.set('jaw', -8 * k); p.both('ear', 0, 0, 12 * wave(t * 4) * k)
    def attack(p, t):
        f = wave(t * 5); p.shift = v3(0, .10 * pulse(t, .1, .3, .7, 1), .02 * wave(t * 5, .27)); p.set('root', -26); wings(p, 50 * f + 10); dangle(p, t, .5); tail(p, t * 3, 10, 30)
        for s, g in (('.R', 0), ('.L', .5)): p.set('arm' + s, 60 + 55 * wave(t * 2, g)); p.set('armfore' + s, 22 - 22 * wave(t * 2, g + .1)); p.set('low' + s, 52 + 50 * wave(t * 2, g + .25)); p.set('lowfore' + s, 22 - 22 * wave(t * 2, g + .35))
        p.set('neck', 14); p.set('head', 14, 0, 6 * wave(t * 3)); p.set('jaw', -34 * (.7 + .3 * wave(t * 4))); p.both('ear', -40)
    def death(p, t):
        k = pulse(t, 0, .45, 2, 3); p.shift = v3(0, -.10 * k, -.265 * k); p.set('root', 84 * k); wings(p, -8 * k - 2, 0, 10 * k); dangle(p, 0, .5 * k); arms(p, 40 * k, 25 * k, 20 * k, 20 * k, 25 * k); p.set('head', 6 * k, 0, 34 * k); p.set('jaw', -14 * k)
        for i in range(5): p.set(f'tail{i + 1}', [-70, 0, 0, -16, -16][i] * k)
    a.clips = [('idle', 4.0, True, 0, idle), ('walk', .6, True, .57, walk), ('run', .40, True, 2.5, run), ('hover', 1.2, True, 0, hover), ('fly', .56, True, 12, fly), ('call', 2.6, False, 0, curious), ('greet', 2.6, False, 0, greet), ('bite', .7, True, 0, attack), ('death', 1.0, False, 0, death)]
    a.shots = [('greet', .4, 20, 6, 1.3), ('greet', .4, 80, 6, 1.3), ('run', .1, 80, 6, 1.3), ('run', .35, 80, 6, 1.3), ('idle', .15, 20, 6, 1.6), ('hover', .06, 30, 8, 1), ('hover', .19, 60, 8, 1), ('fly', .1, 75, 8, 1), ('call', .4, 15, 4, 1.2), ('bite', .3, 45, 6, 1.1), ('idle', .1, 14, 4, 3.2), ('walk', .2, 90, 6, 1.3), ('death', 1, 60, 30, 1)]
    return a


# ================================================================ 6. Glacilop, the arctic hopper
def glacilop():
    a = Animal('Glacilop', 0.15); a.halfwidth = .075; a.tris = (9000, 2800, 700); a.voxel = .0058; a.fur = 1.3
    frame(a, (-.12, .20), (.07, .19), neck=((0, .10, .21), (0, .125, .235)), head=(0, .145, .26), tail=((0, -.21, .17), (0, -.27, .20), 0.0), tailn=1)
    a.bone('jaw', 'head', (0, .175, .245))
    for s, g in (('.R', 1), ('.L', -1)): a.bone('ear' + s, 'head', (g * .022, .135, .31)); a.bone('eart' + s, 'ear' + s, (g * .042, .095, .40))
    leg(a, 'hind', 'root', .062, [(-.11, .15), (-.035, .095), (-.155, .05), (-.085, .014), (-.02, .012)], [.055, .034, .018, .017, .013], .022)
    leg(a, 'fore', 'chest', .035, [(.085, .13), (.06, .085), (.085, .04), (.095, .014), (.125, .011)], [.028, .019, .013, .013, .011], .018)
    a.egg('thigh.R', (.062, -.095, .125), (.038, .075, .068), .03, both=True); a.egg('root', (0, -.115, .16), (.082, .105, .092)); a.egg('spine', (0, -.03, .16), (.075, .10, .082)); a.egg('chest', (0, .06, .155), (.062, .08, .072))
    a.limb('neck', (0, .09, .19), (0, .13, .235), .055, .045); a.egg('neck', (0, .115, .185), (.045, .035, .045), .03)
    a.egg('head', (0, .165, .27), (.046, .062, .046), .015); a.egg('head', (0, .213, .255), (.027, .025, .022), .015); a.egg('head', (.025, .195, .25), (.02, .025, .02), .012, both=True); a.egg('jaw', (0, .20, .237), (.016, .02, .009), .006)
    a.egg('head', (.040, .185, .285), (.012, .015, .014), .008, cut=True, both=True)
    a.limb('ear.R', (.022, .135, .305), (.042, .095, .40), .014, .017, .01, both=True); a.limb('eart.R', (.042, .095, .40), (.052, .055, .485), .017, .004, .01, both=True); a.limb('ear.R', (.034, .128, .33), (.058, .098, .43), .007, .006, .008, cut=True, both=True)
    a.egg('tail1', (0, -.225, .185), (.032, .032, .034), .015)
    a.ball('head', (.0335, .186, .285), .0125, 'eye', both=True, seg=14, rings=10); a.spike('head', (.0035, .226, .246), (.0035, .228, .2355), .0032, 'tooth', both=True)
    # alien: a little fan of ice-blue crystals on the brow and down the back
    for x, L in ((0, .055), (.011, .040), (.021, .026)): a.spike('head', (x, .165, .308), (x * 2.2, .140, .31 + L), .0055, 'ice', (0, 0, 0), 5, both=x > 0)
    for i in range(6): y = .03 - i * .042; a.spike('chest' if i < 1 else 'spine' if i < 3 else 'root', (0, y, .225 + .012 * sin(i)), (0, y - .022, .272 + .008 * sin(i * 2)), .0065, 'ice', (0, 0, 0), 5)
    a.face = (0, .16, .29); a.eyefwd = .55
    def coat(p, n, r, fur, R):
        x, y, z = p.T
        c = mix(rgb('eef4f8'), rgb('b9cfde'), smoothstep(.45, .7, fbm(p * 16)) * .7); c = mix(c, rgb('7fa9c6'), smoothstep(.40, .47, z) * .9); c = mix(c, rgb('8fb4cc'), smoothstep(.19, .25, z) * (y < .08) * .35)
        c = mix(c, rgb('e9b9bf'), smoothstep(.232, .238, y) * .8); inner = (z > .33) & (n[:, 1] > .55); c = mix(c, rgb('d9b4c4'), inner * .6); c = c * (.80 + .32 * fur)[:, None]
        c, rough, glow = parts(c, .8, 0, r, R, {'ice': ('8fe3ff', .08, .22), 'eye': ('1c4fa8', .05, .12), 'tooth': ('f7f3e8', .3, 0)})
        return pupils(c, p, r, R, a, .55), rough, glow, np.zeros(len(p), F)
    a.paint = coat
    H = .16
    def idle(p, t):
        feet_down(p); p.shift = v3(0, 0, .002 * wave(t * 6)); p.set('head', 3 * wave(t * 8) * pulse(t, .1, .2, .5, .6), 0, 18 * pulse(t, .55, .6, .8, .88)); p.set('ear.R', 0, 0, 16 * pulse(t, .3, .33, .4, .46)); p.set('ear.L', -14 * pulse(t, .7, .73, .8, .86)); p.set('tail1', 0, 0, 20 * wave(t * 4) * pulse(t, .4, .45, .5, .55))
    def hop(reach, high):
        def f(p, t):
            air = max(0, sin(pi * min(1, max(0, (t - .18) / .64)))); push = pulse(t, 0, .1, .16, .34); land = pulse(t, .62, .82, .86, 1)
            p.shift = v3(0, 0, high * air - .012 * (push + land)); p.set('root', 16 * push - 14 * land); p.set('spine', -8 * air + 6 * land); p.set('chest', 8 * push); p.set('neck', -8 * air); p.both('ear', -28 * air); p.both('eart', -18 * air)
            for s in ('.L', '.R'):
                h = step(t + .82, .34, reach * .85, high * .8, 35, 30); fr = step(t + .20 + (.05 if s == '.L' else 0), .30, reach * .7, high * 1.0, 60, 20); p.foot('thigh' + s, *h); p.foot('arm' + s, *fr)
        return f
    def nibble(p, t):
        k = pulse(t, 0, .1, .9, 1); feet_down(p); p.shift = v3(0, .006 * k, -.012 * k); p.set('neck', -28 * k); p.set('head', -14 * k + 3 * wave(t * 12) * k); p.set('jaw', -8 * k * (1 + wave(t * 12))); p.both('ear', -20 * k)
    def look(p, t):      # up on its hind legs
        k = pulse(t, 0, .15, .85, 1); feet_down(p); p.shift = v3(0, -.02 * k, .015 * k); p.set('root', 38 * k); p.set('spine', 12 * k); p.set('neck', -14 * k); p.set('head', -30 * k, 0, 28 * wave(t * 1.5) * k)
        for s in ('.L', '.R'): p.feet.pop('arm' + s); p.set('arm' + s, 10 * k); p.set('fore' + s, 50 * k); p.set('hand' + s, -70 * k)
        p.both('ear', 16 * k)
    def death(p, t):
        k = pulse(t, 0, .4, 2, 3); p.shift = v3(.04 * k, 0, -(.16 - .078) * k); p.set('root', 0, 86 * k); p.both('thigh', 22 * k); p.both('shin', -30 * k); p.both('arm', 20 * k); p.set('neck', -8 * k); p.both('ear', -30 * k)
    a.clips = [('idle', 3.6, True, 0, idle), ('walk', .5, True, .9, hop(.16, .055)), ('run', .34, True, 2.6, hop(.30, .10)), ('graze', 3.0, True, 0, nibble), ('call', 2.6, False, 0, look), ('death', .7, False, 0, death)]
    a.shots = [('idle', .3, 60, 12, 1), ('run', .3, 85, 6, 1), ('run', .5, 85, 6, 1), ('graze', .5, 60, 10, 1), ('call', .4, 50, 8, 1), ('idle', .1, 35, 8, 2.2), ('run', .9, 85, 6, 1), ('death', 1, 60, 30, 1), ('walk', .4, 160, 25, 1)]
    return a


if __name__ == '__main__':
    args = sys.argv[sys.argv.index('--') + 1:]
    name, out = args[0], os.path.abspath(args[1])
    os.makedirs(out, exist_ok=True)
    import time; t0 = time.time()
    table = {'Lupraxi': lupraxi, 'Tigrathul': tigrathul, 'Bovahex': bovahex, 'Gazelith': gazelith, 'Simiwisp': simiwisp, 'Glacilop': glacilop}
    given = {'Lupraxi': wolf, 'Tigrathul': tiger, 'Bovahex': cow, 'Gazelith': gazelle, 'Simiwisp': monkey, 'Glacilop': rabbit}.get(name)
    if given and os.path.exists(given.SOURCE):
        a, ob, arm, actions = meshy.build(given, out)      # a model made elsewhere replaces the generated one
    else:
        a = table[name](); ob, arm, actions = build(a, out)
    print(f'{name}: {len(a.bones)} bones, {len(ob.data.polygons)} faces, built in {time.time() - t0:.0f} s')
    arm.animation_data.action = actions[0][1]
    bpy.context.scene.frame_set(0)
    bpy.ops.wm.save_as_mainfile(filepath=os.path.join(os.path.dirname(os.path.abspath(__file__)), name + '.blend'), compress=True)
    if len(args) > 2:
        sheet(a, ob, arm, actions, os.path.join(os.path.abspath(args[2]), name), a.shots)
    print(f'{name}: done in {time.time() - t0:.0f} s')
