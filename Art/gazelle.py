"""The Gazelith from a model made elsewhere (see meshy.py). It came with a walk, a run and eating; idle, call and death
are made here. Used by animals.py when the file is there; without it the first, generated Gazelith is built."""
import os
import numpy as np
from kit import v3, pulse, smoothstep
from meshy import wave

NAME = 'Gazelith'
SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wide-alien-gazelle.glb')
SIZE = 1.2           # metres to one of the model's units
TEX = 2048
LODS = (9000, 2500)
ROOT = 'hips'; BODY = ('hips', 'spine', 'chest'); MIDDLE = ('hips', 'chest'); FEET = 'toe'; YAW = 0
RENAMES = ()
NECK = ['neck']
TAIL = []
LEGS = (['hind_upper', 'hind_lower', 'hind_foot', 'hind_toe'], ['front_upper', 'front_lower', 'front_foot', 'front_toe'])
CALL = 2.0           # seconds: a little longer than gazelith1.wav
SHOTS = [('idle', .3, 60, 10, 1), ('walk', .2, 85, 6, 1), ('run', .2, 80, 8, 1), ('run', .6, 80, 8, 1), ('graze', .5, 65, 8, 1), ('idle', .1, 40, 8, 2.2), ('call', .5, 30, 5, 1), ('death', 1, 60, 25, 1), ('idle', 0, 0, 5, 1)]


def glow(r, g, b):      # its eyes and the lightest of its blue shine a little
    return smoothstep(.15, .4, b - r) * smoothstep(.55, .85, np.maximum(g, b)) * .5


def clips(c):
    a, H, half, straight, neck, tail, stand = c.a, c.H, c.half, c.straight, c.neck, c.tail, c.stand
    def idle(p, t):
        stand(p); p.shift = v3(.008 * H * wave(t), 0, .005 * H * wave(2 * t) - .01 * H)
        p.set('chest', .8 * wave(2 * t)); neck(p, 3 * wave(t, .1), 16 * wave(t, .25) * pulse(t, 0, .2, .8, 1)); p.set('head', -2 * wave(t, .1), 4 * wave(t, .6), 7 * wave(t, .2))
    def call(p, t):
        k = pulse(t, 0, .22, .75, 1); stand(p); p.shift = v3(0, 0, -.01 * H * k)
        p.set('chest', 3 * k); neck(p, 14 * k); p.set('head', 12 * k, 0, 4 * wave(t * 2) * k)
    def death(p, t):
        k, buckle = pulse(t, 0, .45, 2, 3), pulse(t, 0, .3, 2, 3)
        p.shift = v3(H * .45 * k, 0, -(H - half) * k + .03 * H * pulse(t, .45, .52, .52, .62)); p.set('hips', 0, 86 * k, 0)
        neck(p, -16 * k, -20 * k); p.set('head', 6 * buckle, 0, -8 * k)
        for s, m in (('.L', .6), ('.R', 1.0)):
            p.set('hind_upper' + s, 18 * buckle * m); p.set('hind_lower' + s, -34 * buckle * m); p.set('hind_foot' + s, 26 * buckle * m)
            p.set('front_upper' + s, -20 * buckle * m); p.set('front_lower' + s, 40 * buckle * m); p.set('front_foot' + s, -40 * buckle * m)

    c.made('idle', 4.0, True, 0, idle)
    c.taken('walk', c.theirs['walk'], stride=(1.9, 1.3)); c.taken('run', c.theirs['run'], stride=(3.2, 1.6))      # their steps are short for its speed
    c.taken('graze', c.theirs['eat'], still=True)
    c.made('call', CALL, False, 0, call); c.made('death', 1.3, False, 0, death)
