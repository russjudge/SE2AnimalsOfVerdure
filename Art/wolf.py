"""The Lupraxi from a model made elsewhere (see meshy.py). It came with a walk and a run; idle, stalk, bite, call and
death are made here. Used by animals.py when the file is there; without it the first, generated Lupraxi is built."""
import os
import numpy as np
from kit import v3, step, pulse, smoothstep
from meshy import wave

NAME = 'Lupraxi'
SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Meshy_AI_alien_wolf_rigged_20261226_animate.glb')
SIZE = 0.68          # metres to one of the model's units: its back comes to about 0.75 m
TEX = 2048
LODS = (4000, 1100)
# The plugin turns "neck" and "head" towards what the animal looks at. Their last neck bone carries the head.
RENAMES = (('head', 'crown'), ('neck_05', 'head'), ('neck2', 'neck'))
NECK = ['neck_01', 'neck1', 'neck', 'neck_04']
TAIL = ['tail_01', 'tail1', 'tail2', 'tail3', 'tail4', 'tail_06']
LEGS = (['rearUpr', 'rearLwr', 'rearHorselink', 'rearFoot'], ['frontUpr', 'frontLwr', 'frontHorselink', 'frontToe'])
WALK = {'rearUpr.L': 0.0, 'frontUpr.L': 0.75, 'rearUpr.R': 0.5, 'frontUpr.R': 0.25}
SHOTS = [('stalk', .1, 80, 8, 1), ('stalk', .6, 40, 10, 1), ('idle', .3, 60, 12, 1), ('run', .15, 80, 8, 1), ('run', .6, 80, 8, 1), ('bite', .36, 50, 10, 1.1), ('call', .62, 70, 6, 1), ('call2', .55, 70, 6, 1), ('idle', .1, 38, 8, 2.6), ('walk', .3, 180, 25, 1), ('death', 1, 60, 25, 1), ('walk', .6, 90, 5, 1.1), ('idle', 0, 0, 89, 1)]


def glow(r, g, b):      # its blue streaks and eyes shine a little
    return smoothstep(.10, .32, b - r) * smoothstep(.35, .6, np.maximum(g, b)) * .5


def clips(c):
    a, H, half, straight, neck, tail, stand = c.a, c.H, c.half, c.straight, c.neck, c.tail, c.stand
    def idle(p, t):
        stand(p); p.shift = v3(.012 * H * wave(t), 0, .008 * H * wave(2 * t) - .012 * H)
        p.set('chest', 1.0 * wave(2 * t)); neck(p, 3 * wave(t, .1), 14 * wave(t, .25) * pulse(t, 0, .2, .8, 1))
        p.set('head', -2 * wave(t, .1), 5 * wave(t, .6), 8 * wave(t, .2)); tail(p, t, 7)
    duty, stride, secs = .68, .52, 1.05
    def stalk(p, t):      # belly low, head level and still, one slow paw after the other
        for leg, ph in WALK.items():
            dy, dz, pitch = step(t + ph, duty, stride, .15 * H, 34, 16); p.foot(leg, dy, dz, pitch)
        p.shift = v3(.012 * H * wave(t), 0, -.22 * H + .008 * H * wave(2 * t, .1))
        p.set('hips', 3, 2 * wave(t), 3 * wave(t, .2)); p.set('spine2', -3, 0, -4 * wave(t, .2)); p.set('chest', -4, -4 * wave(t), -2 * wave(t, .2))
        neck(p, -26 + 1.5 * wave(2 * t, .2)); p.set('head', 24 - 1.5 * wave(2 * t, .2)); tail(p, t, 5, -16)
    def bite(p, t):
        back, go = pulse(t, 0, .2, .25, .4), pulse(t, .25, .45, .55, 1); shake = pulse(t, .48, .55, .75, .9)
        stand(p); p.shift = v3(0, H * (.22 * go - .12 * back), H * (.02 * go - .10 * back))
        for s in ('.L', '.R'): p.foot('frontUpr' + s, H * .35 * go, H * .14 * pulse(t, .25, .36, .4, .52), -25 * go)
        p.set('spine2', 6 * go - 6 * back); neck(p, -22 * go + 24 * back, 10 * wave(t * 3) * shake)
        p.set('head', 18 * go - 10 * back, 16 * wave(t * 2) * shake, 8 * wave(t * 3) * shake); tail(p, t, 6, 25 * go)
    def lifted(p, t, k, sway):
        stand(p); p.shift = v3(0, -.03 * k, -.02 * k)
        p.set('chest', 8 * k); neck(p, 46 * k); p.set('head', 16 * k, 0, 5 * wave(t * sway) * k); tail(p, t, 5, -20 * k)
    def howl(p, t):       # as Lupraxi1.wav goes: a first few sounds with the head half up, then the long howl
        lifted(p, t, min(1, .4 * pulse(t, .1, .16, .28, .36) + pulse(t, .34, .5, .75, .9)), 5)
    def short(p, t):      # Lupraxi2.wav
        lifted(p, t, .75 * pulse(t, .05, .4, .72, 1), 1)
    def death(p, t):
        k, buckle = pulse(t, 0, .45, 2, 3), pulse(t, 0, .3, 2, 3)
        p.shift = v3(H * .45 * k, 0, -(H - half) * k + .03 * H * pulse(t, .45, .52, .52, .62)); p.set('hips', 0, 86 * k, 0)
        neck(p, -18 * k, -28 * k - straight * k); p.set('head', 6 * buckle, 0, -8 * k)
        for s, m in (('.L', .6), ('.R', 1.0)):
            p.set('rearUpr' + s, 20 * buckle * m); p.set('rearLwr' + s, -38 * buckle * m); p.set('rearHorselink' + s, 30 * buckle * m)
            p.set('frontUpr' + s, -22 * buckle * m); p.set('frontLwr' + s, 44 * buckle * m); p.set('frontHorselink' + s, -50 * buckle * m)
        for b in TAIL: p.set(b, -6 * k)

    c.made('idle', 4.0, True, 0, idle)
    c.taken('walk', c.theirs['walk']); c.taken('run', c.theirs['run'])
    c.made('stalk', secs, True, stride / (duty * secs), stalk); c.made('bite', .75, False, 0, bite); c.made('call', 7.3, False, 0, howl); c.made('call2', 1.2, False, 0, short); c.made('death', 1.3, False, 0, death)
