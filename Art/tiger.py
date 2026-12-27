"""The Tigrathul from a model made elsewhere (see meshy.py). It came with a walk, a run and a leaping attack, which is
its strike with the tail; idle, stalk, bite, swipe, call and death are made here. Used by animals.py when the file is
there; without it the first, generated Tigrathul is built."""
import os
import numpy as np
from kit import v3, step, pulse, smoothstep
from meshy import wave

NAME = 'Tigrathul'
SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Meshy_AI_Alien_Predator_Tiger_Quadruped_Rig_20261226_animated_All_animation.glb')
SIZE = 1.1           # metres to one of the model's units: its back comes to about 0.95 m
TEX = 2048
LODS = (4000, 1100)
# The plugin turns "neck" and "head" towards what the animal looks at. Their last neck bone carries the head.
RENAMES = (('head', 'crown'), ('neck_03', 'head'), ('neck2', 'neck'))
NECK = ['neck1', 'neck']
TAIL = ['tail_01', 'tail1', 'tail_03', 'tail2', 'tail3', 'tail4', 'tail_07', 'tail_08']
LEGS = (['rearUpr', 'rearLwr', 'rearHorselink', 'rearToe'], ['frontUpr', 'frontLwr', 'frontHorselink', 'frontToe'])
WALK = {'rearUpr.L': 0.0, 'frontUpr.L': 0.75, 'rearUpr.R': 0.5, 'frontUpr.R': 0.25}
STRIKE = 2.0         # seconds; their leap takes 3.3
SHOTS = [('stalk', .1, 80, 8, 1), ('stalk', .6, 40, 10, 1), ('idle', .3, 60, 12, 1), ('run', .15, 80, 8, 1), ('run', .6, 80, 8, 1), ('bite', .42, 50, 10, 1.1), ('swipe', .42, 60, 10, 1.1), ('strike', .3, 80, 8, .6),
         ('strike', .4, 80, 8, .6), ('strike', .45, 80, 8, .6), ('strike', .5, 80, 8, .6), ('strike', .55, 80, 8, .6), ('call', .5, 70, 6, 1), ('death', 1, 60, 25, 1), ('walk', .3, 180, 25, 1), ('walk', .6, 90, 5, 1.1), ('idle', .1, 38, 8, 2.6), ('idle', 0, 0, 89, 1)]


def glow(r, g, b):      # its green stripes and eyes shine a little
    return smoothstep(.06, .28, g - np.maximum(r, b)) * smoothstep(.3, .6, g) * .5


def clips(c):
    a, H, half, straight, neck, tail, stand = c.a, c.H, c.half, c.straight, c.neck, c.tail, c.stand
    def idle(p, t):
        stand(p); p.shift = v3(.012 * H * wave(t), 0, .008 * H * wave(2 * t) - .012 * H)
        p.set('chest', 1.0 * wave(2 * t)); neck(p, 3 * wave(t, .1), 12 * wave(t, .25) * pulse(t, 0, .2, .8, 1))
        p.set('head', -2 * wave(t, .1), 4 * wave(t, .6), 6 * wave(t, .2)); tail(p, t, 4, 3 * wave(2 * t))
    duty, stride, secs = .68, .66, 1.25
    def stalk(p, t):      # belly low, head level and still, one slow paw after the other
        for leg, ph in WALK.items():
            dy, dz, pitch = step(t + ph, duty, stride, .13 * H, 34, 16); p.foot(leg, dy, dz, pitch)
        p.shift = v3(.012 * H * wave(t), 0, -.24 * H + .008 * H * wave(2 * t, .1))
        p.set('hips', 3, 2 * wave(t), 3 * wave(t, .2)); p.set('spine2', -2, 0, -3 * wave(t, .2)); p.set('chest', -4, -4 * wave(t), -2 * wave(t, .2))
        neck(p, -20 + 1.5 * wave(2 * t, .2)); p.set('head', 18 - 1.5 * wave(2 * t, .2)); tail(p, t, 2.5, -14)
    def bite(p, t):
        back, go = pulse(t, 0, .2, .25, .4), pulse(t, .25, .45, .55, 1); shake = pulse(t, .48, .55, .75, .9)
        stand(p); p.shift = v3(0, H * (.2 * go - .1 * back), H * (.02 * go - .09 * back))
        for s in ('.L', '.R'): p.foot('frontUpr' + s, H * .3 * go, H * .12 * pulse(t, .25, .36, .4, .52), -25 * go)
        p.set('spine2', 5 * go - 5 * back); neck(p, -18 * go + 20 * back, 10 * wave(t * 3) * shake)
        p.set('head', 16 * go - 10 * back, 14 * wave(t * 2) * shake, 8 * wave(t * 3) * shake); tail(p, t, 3, 14 * go)
    def swipe(p, t):      # up on three legs, one forepaw high, then down and across
        up, hit = pulse(t, 0, .26, .34, .46), pulse(t, .34, .46, .6, 1); k = max(up, hit)
        stand(p); p.shift = v3(-.05 * k, H * (.14 * hit - .05 * up), H * (.05 * up - .04 * hit))
        p.foot('frontUpr.R', H * (.10 * up + .55 * hit), H * (.62 * up + .16 * hit), -70 * up - 20 * hit, -H * .30 * hit)
        p.set('hips', 0, 0, 0); p.set('spine2', 7 * up - 3 * hit, 0, 6 * hit); p.set('chest', 9 * up - 5 * hit, -10 * up + 12 * hit, 8 * hit - 5 * up)
        neck(p, -8 * up + 6 * hit, -10 * hit); p.set('head', 6 * hit, 0, -6 * hit); tail(p, t, 3, 10 * up)
    def roar(p, t):
        k = pulse(t, 0, .2, .78, 1); stand(p); p.shift = v3(0, .05 * H * k, -.05 * H * k)
        p.set('spine2', -3 * k); p.set('chest', -5 * k); neck(p, 22 * k, 0); p.set('head', 16 * k, 0, 6 * wave(t * 3) * k); tail(p, t, 6, 12 * k, 2)
    def death(p, t):
        k, buckle = pulse(t, 0, .45, 2, 3), pulse(t, 0, .3, 2, 3)
        p.shift = v3(H * .45 * k, 0, -(H - half) * k + .03 * H * pulse(t, .45, .52, .52, .62)); p.set('hips', 0, 86 * k, 0)
        neck(p, -14 * k, -22 * k - straight * k); p.set('head', 6 * buckle, 0, -8 * k)
        for s, m in (('.L', .6), ('.R', 1.0)):
            p.set('rearUpr' + s, 20 * buckle * m); p.set('rearLwr' + s, -38 * buckle * m); p.set('rearHorselink' + s, 30 * buckle * m)
            p.set('frontUpr' + s, -22 * buckle * m); p.set('frontLwr' + s, 44 * buckle * m); p.set('frontHorselink' + s, -50 * buckle * m)
        for b in TAIL: p.set(b, -9 * k)

    c.made('idle', 4.0, True, 0, idle)
    c.taken('walk', c.theirs['walk']); c.taken('run', c.theirs['run'])
    c.made('stalk', secs, True, stride / (duty * secs), stalk); c.made('bite', .8, False, 0, bite); c.made('swipe', .87, False, 0, swipe)
    c.taken('strike', c.theirs['leopard_skill2'], False, STRIKE, .42)
    c.made('call', 2.0, False, 0, roar); c.made('death', 1.5, False, 0, death)
