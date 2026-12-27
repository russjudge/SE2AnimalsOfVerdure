"""The Simiwisp from a model made elsewhere (see meshy.py). It came with a walk, a run, flying, landing and looking
around; idle, hovering, its attack and death are made here. Used by animals.py when the file is there; without it the
first, generated Simiwisp is built."""
import os
import numpy as np
from kit import v3, pulse, smoothstep
from meshy import wave

NAME = 'Simiwisp'
SOURCE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'Alien Monkey.glb')
SIZE = 0.95          # metres to one of the model's units: it stands 0.9 m high
TEX = 2048
LODS = (9000, 2500)
ROOT = 'Pelvis'; BODY = ('Pelvis', 'Spine', 'Chest'); MIDDLE = ('Pelvis', 'Pelvis'); FEET = 'Foot'; YAW = 0
RENAMES = (('Head', 'head'), ('Neck', 'neck'))
NECK = ['neck']
TAIL = ['Tail1', 'Tail2', 'Tail3', 'Tail4', 'Tail5', 'Tail6']
LEGS = (['Thigh', 'Shin', 'Foot'],)
SHOTS = [('idle', .3, 60, 10, 1), ('walk', .2, 85, 6, 1), ('run', .3, 80, 8, 1), ('fly', .2, 80, 8, 1), ('fly', .7, 80, 8, 1), ('hover', .3, 60, 8, 1), ('land', .3, 80, 8, 1), ('land', .7, 80, 8, 1), ('greet', .4, 40, 8, 1),
         ('bite', .5, 70, 8, 1), ('death', 1, 60, 25, 1), ('idle', .1, 30, 8, 2.2), ('idle', 0, 0, 5, 1), ('fly', .4, 0, 5, 1), ('fly', 0, 90, 5, 1)]


def glow(r, g, b):
    return np.zeros_like(r)


def clips(c):
    a, H, half, straight, neck, tail, stand = c.a, c.H, c.half, c.straight, c.neck, c.tail, c.stand
    def attack(p, t):      # leans in and strikes with its upper hands, then its lower ones
        k, k2 = pulse(t, .05, .3, .45, .8), pulse(t, .3, .5, .62, .95)
        stand(p); p.shift = v3(0, .14 * H * k, -.04 * H * k); p.set('Spine', -8 * k); p.set('Chest', -12 * k); neck(p, 12 * k)
        p.both('UpperArm1', 0, 0, 50 * k); p.both('Forearm1', 0, 0, 25 * k); p.both('UpperArm2', 0, 0, 45 * k2); p.both('Forearm2', 0, 0, 20 * k2); p.both('Wing1', 0, 0, -18 * k); tail(p, t, 10)
    def death(p, t):
        k = pulse(t, 0, .5, 2, 3)
        p.shift = v3(H * .5 * k, 0, -(H - half) * k); p.set('Pelvis', 0, 84 * k, 0); neck(p, -10 * k, -18 * k); p.both('Wing1', 0, 0, -20 * k); tail(p, t, 0, -8 * k)

    look = c.theirs['curious look around']
    c.taken('idle', look, still=True, seconds=7.0)      # standing, it looks about slowly
    c.taken('walk', c.theirs['walk'], stride=(1.4, 1.2)); c.taken('run', c.theirs['run'], stride=(2.1, 1.4))      # their steps are short for its speed
    c.taken('fly', c.theirs['fly'], speed=12); c.taken('hover', c.theirs['fly'], still=True)
    c.taken('land', c.theirs['land'], False); c.taken('greet', look, False); c.taken('call', look, False)
    c.made('bite', .7, True, 0, attack)
    c.made('death', 1.0, False, 0, death)
