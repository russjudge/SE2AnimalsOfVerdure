"""The Bovahex from a model made elsewhere (see meshy.py). It came with a walk, a run and eating, and with its own two
coarser versions; idle, call and death are made here. Used by animals.py when the file is there; without it the first,
generated Bovahex is built."""
import os
import numpy as np
from kit import v3, pulse, smoothstep
from meshy import wave

NAME = 'Bovahex'
SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'alien-six-legged-cow-animated-v2.glb')
SIZE = 2.3           # metres to one of the model's units
TEX = 1024
LODS = (8000, 2700)  # its own
ROOT = 'Body'; BODY = ('Body',); MIDDLE = ('Body', 'Body'); FEET = 'Hoof'; YAW = 0      # it looks straight ahead
LEVEL = True         # its own stance has a hoof in the air: standing, all six are down
# The plugin turns "neck" and "head" towards what the animal looks at.
RENAMES = (('Head', 'head'), ('Neck_Upper', 'neck'))
NECK = ['Neck_Base', 'neck']
TAIL = ['Tail_Base', 'Tail_Tip']
LEGS = tuple([f'{w}_*_{part}' for part in ('Upper', 'Lower', 'Pastern', 'Hoof')] for w in ('Hind', 'Mid', 'Fore'))
CALL = 1.2           # seconds: a little longer than Bovahex1.wav without its silence
SHOTS = [('idle', .3, 60, 10, 1), ('walk', .2, 85, 6, 1), ('run', .5, 80, 8, 1), ('graze', .5, 65, 8, 1), ('idle', .1, 40, 8, 2.4), ('walk', .6, 160, 28, 1), ('call', .5, 30, 5, 1), ('death', 1, 60, 25, 1),
         ('graze', .4, 20, 12, 1.1), ('run', .1, 80, 8, 1), ('idle', 0, 0, 89, 1), ('idle', 0, 0, 5, 1)]


def glow(r, g, b):      # its light blue patches and the tips of its stalks shine a little
    return smoothstep(.12, .35, b - r) * smoothstep(.45, .75, np.maximum(g, b)) * .5


def clips(c):
    a, H, half, straight, neck, tail, stand = c.a, c.H, c.half, c.straight, c.neck, c.tail, c.stand
    def idle(p, t):
        stand(p); p.shift = v3(.006 * H * wave(t), 0, .005 * H * wave(2 * t) - .008 * H)
        neck(p, 2 * wave(t, .1), 9 * wave(t, .25) * pulse(t, 0, .2, .8, 1)); p.set('head', -2 * wave(t, .1), 3 * wave(t, .6), 5 * wave(t, .2))
        p.set('Jaw', -3 * pulse(t, .5, .54, .6, .66)); tail(p, t, 14, 0, 2)
    def call(p, t):
        k = pulse(t, 0, .25, .72, 1); stand(p); p.shift = v3(0, 0, -.01 * H * k)
        neck(p, 16 * k); p.set('head', 14 * k, 0, 3 * wave(t * 2) * k); p.set('Jaw', -18 * k); tail(p, t, 9, 0, 2)
    def death(p, t):
        k, buckle = pulse(t, 0, .5, 2, 3), pulse(t, 0, .35, 2, 3)
        p.shift = v3(H * .5 * k, 0, -(H - half) * k + .02 * H * pulse(t, .5, .56, .56, .66)); p.set(ROOT, 0, 88 * k, 0)
        neck(p, -10 * k, -14 * k - straight * k); p.set('head', 6 * buckle, 0, -6 * k); p.set('Jaw', -8 * k)
        for w, f in (('Hind', 1), ('Mid', .4), ('Fore', -1)):
            for s, m in (('L', .6), ('R', 1.0)):
                p.set(f'{w}_{s}_Upper', 16 * f * buckle * m); p.set(f'{w}_{s}_Lower', -30 * f * buckle * m); p.set(f'{w}_{s}_Pastern', 24 * f * buckle * m)
        for b in TAIL: p.set(b, -10 * k)

    c.made('idle', 4.0, True, 0, idle)
    c.taken('walk', c.theirs['walk'], stride=(1.9, 1.3)); c.taken('run', c.theirs['run'], stride=(2.8, 1.5));      # their steps are short for its size
    c.taken('graze', c.theirs['eat'], still=True)
    c.made('call', CALL, False, 0, call); c.made('death', 1.6, False, 0, death)
