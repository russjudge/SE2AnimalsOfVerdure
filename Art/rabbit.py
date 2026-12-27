"""The Glacilop from a model made elsewhere (see meshy.py). Its file is a shape only, so its bones are listed here
and all its movements are made here. Used by animals.py when the file is there; without it the first, generated
Glacilop is built."""
import os, math
import numpy as np
from kit import v3, step, pulse, smoothstep
from meshy import wave

NAME = 'Glacilop'
SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'alien-rabbit.glb')
SIZE = 0.45          # metres to one of the model's units: 0.3 m to the top of its head, 0.45 m to the tips of its ears
TEX = 1024
LODS = (5000, 1400)
FORWARD = (1, 0)     # the model looks along its x
ROOT = 'hips'; BODY = ('hips', 'spine', 'chest'); MIDDLE = ('hips', 'chest'); FEET = 'toe'; YAW = 0
RENAMES = ()
NECK = ['neck']
TAIL = ['tail1', 'tail2']
LEGS = (['thigh', 'shin', 'foot', 'toe'], ['arm', 'forearm', 'hand', 'paw'])
# name, parent, head, tail, thickness, side (the model's own axes: x forward, y to its left, z up; it is 1 long)
BONES = [('hips', None, (-.15, 0, -.03), (0, 0, -.02), .13, 0), ('spine', 'hips', (0, 0, -.02), (.17, 0, -.04), .13, 0), ('chest', 'spine', (.17, 0, -.04), (.25, 0, -.03), .13, 0),
         ('neck', 'chest', (.22, 0, .04), (.29, 0, .15), .085, 0), ('head', 'neck', (.29, 0, .15), (.45, 0, .13), .10, 0),
         ('tail1', 'hips', (-.25, 0, -.01), (-.38, 0, -.08), .07, 0), ('tail2', 'tail1', (-.38, 0, -.08), (-.5, 0, -.09), .07, 0)]
for s, g, ear in (('.L', 1, ((.27, .07, .22), (.14, .18, .36), (.005, .285, .49))), ('.R', -1, ((.24, -.06, .22), (.08, -.14, .36), (-.09, -.21, .475)))):
    BONES += [('ear' + s, 'head', ear[0], ear[1], .04, g), ('eart' + s, 'ear' + s, ear[1], ear[2], .04, g),
              ('thigh' + s, 'hips', (-.15, g * .11, -.06), (-.09, g * .15, -.23), .085, g), ('shin' + s, 'thigh' + s, (-.09, g * .15, -.23), (-.275, g * .2, -.28), .05, g),
              ('foot' + s, 'shin' + s, (-.275, g * .2, -.28), (-.24, g * .22, -.455), .035, g), ('toe' + s, 'foot' + s, (-.24, g * .22, -.455), (-.08, g * .24, -.48), .035, g),
              ('arm' + s, 'chest', (.25, g * .09, -.09), (.20, g * .11, -.22), .06, g), ('forearm' + s, 'arm' + s, (.20, g * .11, -.22), (.27, g * .14, -.38), .04, g),
              ('hand' + s, 'forearm' + s, (.27, g * .14, -.38), (.31, g * .16, -.455), .032, g), ('paw' + s, 'hand' + s, (.31, g * .16, -.455), (.46, g * .17, -.485), .035, g)]
SHOTS = [('idle', .3, 60, 12, 1), ('run', .3, 85, 6, 1.5), ('run', .5, 85, 6, 1.5), ('graze', .5, 60, 10, 1), ('call', .4, 50, 8, 1), ('idle', .1, 35, 8, 2.2), ('run', .9, 85, 6, 1.5), ('death', 1, 60, 30, 1), ('run', .7, 200, 15, 1.5),
         ('idle', 0, 0, 5, 1), ('idle', 0, 90, 5, 1), ('idle', 0, 0, 89, 1)]


def glow(r, g, b):
    return np.zeros_like(r)


def clips(c):
    a, H, half, straight, neck, tail, stand = c.a, c.H, c.half, c.straight, c.neck, c.tail, c.stand
    def ears(p, lean=0.0, twitch=0.0):
        p.both('ear', lean, 0, 0); p.both('eart', lean * .6, 0, 0); p.set('ear.R', 0, 0, twitch)
    def idle(p, t):
        stand(p); p.shift = v3(0, 0, .012 * H * wave(t * 6))
        neck(p, 2 * wave(t * 2)); p.set('head', 3 * wave(t * 8) * pulse(t, .1, .2, .5, .6), 0, 18 * pulse(t, .55, .6, .8, .88))
        ears(p, -10 * pulse(t, .7, .73, .8, .86), 16 * pulse(t, .3, .33, .4, .46)); p.set('tail1', 0, 0, 16 * wave(t * 4) * pulse(t, .4, .45, .5, .55))
    def hop(reach, high):
        def f(p, t):
            air = max(0, math.sin(math.pi * min(1, max(0, (t - .18) / .64)))); push = pulse(t, 0, .1, .16, .34); land = pulse(t, .62, .82, .86, 1)
            p.shift = v3(0, 0, high * air - .07 * H * (push + land)); p.set('hips', 14 * push - 12 * land); p.set('spine', -8 * air + 6 * land); p.set('chest', 8 * push)
            neck(p, -8 * air); ears(p, -24 * air); p.set('tail1', 14 * air)
            for s in ('.L', '.R'):
                h = step(t + .82, .34, reach * .85, high * .45, 12, 10); fr = step(t + .20 + (.05 if s == '.L' else 0), .30, reach * .7, high * 1.0, 18, 8)      # its long paws hardly bend; p.foot('thigh' + s, *h); p.foot('arm' + s, *fr)
        return f
    def nibble(p, t):
        k = pulse(t, 0, .1, .9, 1); stand(p); p.shift = v3(0, .10 * H * k, -.24 * H * k)
        p.set('hips', -6 * k); p.set('spine', -8 * k); p.set('chest', -14 * k); neck(p, -34 * k); p.set('head', -18 * k + 3 * wave(t * 12) * k); ears(p, -14 * k)
    def look(p, t):      # up on its hind legs
        k = pulse(t, 0, .15, .85, 1); stand(p); p.shift = v3(0, -.12 * H * k, .08 * H * k); p.set('hips', 40 * k); p.set('spine', 12 * k); neck(p, -16 * k); p.set('head', -30 * k, 0, 28 * wave(t * 1.5) * k)
        for s in ('.L', '.R'): p.feet.pop('arm' + s); p.set('arm' + s, 10 * k); p.set('forearm' + s, 40 * k); p.set('hand' + s, -50 * k)
        ears(p, 12 * k)
    def death(p, t):
        k = pulse(t, 0, .4, 2, 3); p.shift = v3(.25 * H * k, 0, -(H - half) * k); p.set('hips', 0, 86 * k)
        p.both('thigh', 18 * k); p.both('shin', -24 * k); p.both('arm', 16 * k); neck(p, -8 * k); ears(p, -26 * k)

    L = H / .16      # the hops of the first Glacilop, at this one's size
    c.made('idle', 3.6, True, 0, idle); c.made('walk', .5, True, .9 * L, hop(.16 * L, .055 * L)); c.made('run', .34, True, 2.6 * L, hop(.30 * L, .10 * L))
    c.made('graze', 3.0, True, 0, nibble); c.made('call', 2.6, False, 0, look); c.made('death', .7, False, 0, death)
