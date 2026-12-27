"""Building blocks for the animals. Runs inside Blender (background). Axes: x right, y forward, z up, metres.

A body is a list of soft shapes blended into one skin (a signed distance field), each owned by a bone, so the skin
weights come from the same shapes. Hard parts (teeth, horns, eyes, wings) are separate meshes fixed to a bone.
"""
import bpy, math, struct, os, json, zlib
import numpy as np
import openvdb

F = np.float32
rad = math.radians


def v3(*a):
    return np.array(a, dtype=np.float64)


def rot(rx=0.0, ry=0.0, rz=0.0):
    """Rotation from degrees: first about x (nose up), then y (roll), then z (turn left)."""
    a, b, c = rad(rx), rad(ry), rad(rz)
    X = np.array([[1, 0, 0], [0, math.cos(a), -math.sin(a)], [0, math.sin(a), math.cos(a)]])
    Y = np.array([[math.cos(b), 0, math.sin(b)], [0, 1, 0], [-math.sin(b), 0, math.cos(b)]])
    Z = np.array([[math.cos(c), -math.sin(c), 0], [math.sin(c), math.cos(c), 0], [0, 0, 1]])
    return Z @ Y @ X


# ---------------------------------------------------------------- noise
def _hash(ix, iy, iz):
    n = (ix.astype(np.int64) * 73856093) ^ (iy.astype(np.int64) * 19349663) ^ (iz.astype(np.int64) * 83492791)
    n = (n ^ (n >> 13)) * 1274126177 & 0x7FFFFFFF
    return ((n ^ (n >> 16)) & 0xFFFF).astype(F) / 65535.0


def noise(p):
    i = np.floor(p).astype(np.int64)
    f = (p - i).astype(F)
    f = f * f * (3 - 2 * f)
    x, y, z = i[..., 0], i[..., 1], i[..., 2]
    fx, fy, fz = f[..., 0], f[..., 1], f[..., 2]
    def lx(a, b): return a + (b - a) * fx
    a = lx(_hash(x, y, z), _hash(x + 1, y, z))
    b = lx(_hash(x, y + 1, z), _hash(x + 1, y + 1, z))
    c = lx(_hash(x, y, z + 1), _hash(x + 1, y, z + 1))
    d = lx(_hash(x, y + 1, z + 1), _hash(x + 1, y + 1, z + 1))
    e = a + (b - a) * fy
    g = c + (d - c) * fy
    return e + (g - e) * fz


def fbm(p, octaves=3):
    r, amp, tot = 0.0, 1.0, 0.0
    for o in range(octaves):
        r = r + noise(p * (2 ** o) + o * 17.3) * amp
        tot += amp
        amp *= 0.5
    return r / tot


def smoothstep(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def mix(a, b, t):
    """Blend colours; t is one number or one per point."""
    t = np.asarray(t, dtype=F)
    return a + (b - a) * (t[:, None] if t.ndim == 1 else t)


def rgb(h):
    h = h.lstrip('#')
    return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)], dtype=F)


# ---------------------------------------------------------------- the soft body
class Animal:
    def __init__(self, name, scale_hint):
        self.name = name
        self.size = scale_hint          # roughly the body's thickness, sets blending widths
        self.bones = []                 # (name, parent index, head)
        self.index = {}
        self.prims = []                 # (kind, bone, params, blend, subtract)
        self.hard = []                  # (verts, faces, region, bone)
        self.legs = []                  # chains for the walking code
        self.clips = []
        self.tris = (14000, 4000, 1100)
        self.voxel = 0.012 * scale_hint / 0.3
        self.tex = 1024
        self.paint = None
        self.regions = {}

    def bone(self, name, parent, head):
        self.index[name] = len(self.bones)
        self.bones.append((name, self.index[parent] if parent else -1, np.array(head, dtype=np.float64)))

    def head(self, name):
        return self.bones[self.index[name]][2]

    # shapes: a tapered limb, an egg; both=True also makes the mirrored one on the other side's bone
    def limb(self, bone, a, b, ra, rb, k=None, flat=1.0, cut=False, both=False):
        self.prims.append(('limb', bone, (np.array(a, float), np.array(b, float), ra, rb, flat), k, cut))
        if both:
            m = np.array([-1, 1, 1.0])
            self.prims.append(('limb', other(bone), (np.array(a, float) * m, np.array(b, float) * m, ra, rb, flat), k, cut))

    def egg(self, bone, c, r, k=None, turn=(0, 0, 0), cut=False, both=False):
        self.prims.append(('egg', bone, (np.array(c, float), np.array(r, float), rot(*turn)), k, cut))
        if both:
            c2 = np.array(c, float) * np.array([-1, 1, 1.0])
            self.prims.append(('egg', other(bone), (c2, np.array(r, float), rot(turn[0], -turn[1], -turn[2])), k, cut))

    def _dist(self, prim, p):
        kind, _, a, _, _ = prim
        if kind == 'egg':
            c, r, R = a
            q = (p - c.astype(F)) @ R.astype(F)
            k0 = np.sqrt(((q / r.astype(F)) ** 2).sum(-1))
            k1 = np.sqrt(((q / (r * r).astype(F)) ** 2).sum(-1))
            return k0 * (k0 - 1.0) / np.maximum(k1, 1e-6)
        A, B, r1, r2, flat = a
        q = p - A.astype(F)
        ba = (B - A).astype(F)
        if flat != 1.0:       # squash sideways
            q = q / np.array([flat, 1, 1], dtype=F)
        l2 = float(ba @ ba) + 1e-9
        h = np.clip((q @ ba) / l2, 0, 1)
        d = np.sqrt(((q - h[..., None] * ba) ** 2).sum(-1)) - (r1 + (r2 - r1) * h)
        return d * min(flat, 1.0) if flat < 1 else d

    def field(self, p, part=None):
        """part: None for everything, False without the jaw, True for the jaw alone (so that the mouth can open)."""
        d = None
        for pr in self.prims:
            if part is not None and (pr[1] == 'jaw') != part:
                continue
            k = pr[3] if pr[3] is not None else self.size * 0.16
            e = self._dist(pr, p)
            if d is None:
                d = e
            elif pr[4]:
                h = np.clip(0.5 - 0.5 * (d + e) / k, 0, 1)
                d = d + (-e - d) * h + k * h * (1 - h)
            else:
                h = np.clip(0.5 + 0.5 * (d - e) / k, 0, 1)
                d = d + (e - d) * h - k * h * (1 - h)
        return d

    def grad(self, p, e, part=None):
        k = np.array([[1, -1, -1], [-1, -1, 1], [-1, 1, -1], [1, 1, 1]], dtype=F)
        g = sum(k[i] * self.field(p + k[i] * e, part)[..., None] for i in range(4))
        return g / np.maximum(np.linalg.norm(g, axis=-1, keepdims=True), 1e-9)

    def bounds(self, part):
        lo, hi = np.full(3, 1e9), np.full(3, -1e9)
        for kind, bone, a, _, cut in self.prims:
            if cut or (bone == 'jaw') != part:
                continue
            if kind == 'egg':
                r = np.full(3, a[1].max()); pts = [(a[0], r)]
            else:
                pts = [(a[0], np.full(3, a[2] * max(a[4], 1))), (a[1], np.full(3, a[3] * max(a[4], 1)))]
            for c, r in pts:
                lo, hi = np.minimum(lo, c - r), np.maximum(hi, c + r)
        return lo - 4 * self.voxel, hi + 4 * self.voxel

    def skin(self, part=False):
        """The blended surface as vertices and faces."""
        lo, hi = self.bounds(part)
        n = np.ceil((hi - lo) / self.voxel).astype(int) + 1
        out = np.empty(tuple(n), dtype=F)
        ys = lo[1] + np.arange(n[1]) * self.voxel
        zs = lo[2] + np.arange(n[2]) * self.voxel
        Y, Z = np.meshgrid(ys, zs, indexing='ij')
        step = 16
        for i in range(0, n[0], step):
            xs = lo[0] + np.arange(i, min(i + step, n[0])) * self.voxel
            p = np.empty((len(xs),) + Y.shape + (3,), dtype=F)
            p[..., 0] = xs[:, None, None]; p[..., 1] = Y; p[..., 2] = Z
            out[i:i + step] = self.field(p, part)
        band = 3 * self.voxel
        g = openvdb.FloatGrid(band)
        g.copyFromArray(np.clip(out, -band, band))
        pts, tris, quads = g.convertToPolygons(isovalue=0.0, adaptivity=0.0)
        return pts * self.voxel + lo, [tuple(t) for t in tris] + [tuple(q) for q in quads]

    def weights(self, p):
        """Which bones pull each point, from how near their shapes are."""
        n = len(self.bones)
        best = np.full((len(p), n), 1e9, dtype=F)
        for pr in self.prims:
            if pr[4] or pr[1] == 'jaw':
                continue
            b = self.index[pr[1]]
            best[:, b] = np.minimum(best[:, b], self._dist(pr, p))
        s = self.size * 0.075
        w = np.exp(-(best - best.min(1, keepdims=True)) / s)
        w[w < 0.02] = 0
        return w / w.sum(1, keepdims=True)

    # ------------------------------------------------ hard parts
    def add(self, bone, verts, faces, region, both=False):
        verts = np.asarray(verts, float)
        self.hard.append((verts, faces, region, bone))
        if both:
            self.hard.append((verts * [-1, 1, 1], [tuple(reversed(f)) for f in faces], region, other(bone)))

    def tube(self, bone, path, radii, region, sides=8, both=False, ridge=0.0, ridges=0, squash=None):
        """A tube along a path. ridge/ridges: rings standing out, for horns."""
        path = np.asarray(path, float)
        n = len(path)
        t = np.gradient(path, axis=0)
        t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-12
        up = v3(0, 0, 1) if abs(t[0][2]) < 0.9 else v3(1, 0, 0)
        vs, fs = [], []
        u = np.cross(t[0], up); u /= np.linalg.norm(u)
        for i in range(n):
            u = u - t[i] * (u @ t[i]); u /= np.linalg.norm(u) + 1e-12
            w = np.cross(t[i], u)
            r = radii[i] * (1 + ridge * (0.5 + 0.5 * math.sin(2 * math.pi * ridges * i / max(n - 1, 1))) if ridges else 1)
            for s in range(sides):
                a = 2 * math.pi * s / sides
                vs.append(path[i] + r * (math.cos(a) * u * (squash or 1) + math.sin(a) * w))
        for i in range(n - 1):
            for s in range(sides):
                a, b = i * sides + s, i * sides + (s + 1) % sides
                fs.append((a, b, b + sides, a + sides))
        vs += [path[0], path[-1]]
        c0, c1 = len(vs) - 2, len(vs) - 1
        for s in range(sides):
            fs.append((c0, (s + 1) % sides, s))
            e = (n - 1) * sides
            fs.append((c1, e + s, e + (s + 1) % sides))
        self.add(bone, vs, fs, region, both)

    def spike(self, bone, a, b, r, region, bend=(0, 0, 0), sides=6, both=False, n=5):
        a, b, bend = np.array(a, float), np.array(b, float), np.array(bend, float)
        ts = np.linspace(0, 1, n)
        self.tube(bone, [a + (b - a) * t + bend * math.sin(math.pi * t) for t in ts], [max(r * (1 - t) ** 0.8, r * 0.04) for t in ts], region, sides, both)

    def ball(self, bone, c, r, region, both=False, seg=12, rings=8, scale=(1, 1, 1)):
        c = np.array(c, float); s = np.array(scale, float)
        vs, fs = [c + v3(0, 0, r) * s], []
        for i in range(1, rings):
            a = math.pi * i / rings
            for j in range(seg):
                b = 2 * math.pi * j / seg
                vs.append(c + r * s * v3(math.sin(a) * math.cos(b), math.sin(a) * math.sin(b), math.cos(a)))
        vs.append(c - v3(0, 0, r) * s)
        for j in range(seg):
            fs.append((0, 1 + j, 1 + (j + 1) % seg))
            e = 1 + (rings - 2) * seg
            fs.append((len(vs) - 1, e + (j + 1) % seg, e + j))
        for i in range(rings - 2):
            for j in range(seg):
                p, q = 1 + i * seg + j, 1 + i * seg + (j + 1) % seg
                fs.append((p, p + seg, q + seg, q))
        self.add(bone, vs, fs, region, both)


def other(b):
    return b[:-2] + ('.R' if b.endswith('.L') else '.L') if b.endswith(('.L', '.R')) else b


# ---------------------------------------------------------------- poses
class Pose:
    """One moment of an animation: turns of bones (degrees), a shift of the root, and where the feet stand."""
    def __init__(self, animal):
        self.a = animal
        self.shift = np.zeros(3)
        self.turn = {}
        self.feet = {}

    def set(self, bone, rx=0, ry=0, rz=0):
        if bone in self.a.index:
            self.turn[bone] = rot(rx, ry, rz) @ self.turn.get(bone, np.eye(3))
        return self

    def both(self, bone, rx=0, ry=0, rz=0):
        self.set(bone + '.R', rx, ry, rz)
        return self.set(bone + '.L', rx, -ry, -rz)

    def foot(self, leg, dy=0, dz=0, pitch=0, dx=0):
        self.feet[leg] = (dy, dz, pitch, dx)

    def solve(self):
        """Local turns for every bone, with legs bent so that feet reach their marks."""
        a = self.a
        G, P, L = [None] * len(a.bones), [None] * len(a.bones), [np.eye(3)] * len(a.bones)
        chains = {a.index[c[0]]: c for c in a.legs}
        done = set()
        for i, (name, par, hd) in enumerate(a.bones):
            if i in done:
                continue
            pg = G[par] if par >= 0 else np.eye(3)
            P[i] = P[par] + pg @ (hd - a.bones[par][2]) if par >= 0 else hd + self.shift
            if i in chains and chains[i][0] in self.feet:
                self._leg(chains[i], pg, P[i], G, P, L, done)
                continue
            L[i] = self.turn.get(name, np.eye(3))
            G[i] = pg @ L[i]
        return L, G, P

    def _leg(self, chain, pg, hip, G, P, L, done):
        a = self.a
        ids = [a.index[c] for c in chain[:3]]
        toe = a.index[chain[3]] if len(chain) > 3 and chain[3] in a.index else None
        h, k, c = (a.bones[i][2] for i in ids)
        ball = a.bones[toe][2] if toe is not None else a.tips[chain[2]]
        dy, dz, pitch, dx = self.feet[chain[0]]
        yz = lambda v: np.array([v[1], v[2]])
        def R2(t): return np.array([[math.cos(t), -math.sin(t)], [math.sin(t), math.cos(t)]])
        low = R2(rad(pitch)) @ yz(ball - c)
        ankle = yz(ball) + [dy, dz] - low
        H = yz(hip)
        u, w = yz(k - h), yz(c - k)
        l1, l2 = np.linalg.norm(u), np.linalg.norm(w)
        D = ankle - H
        d = min(max(np.linalg.norm(D), abs(l1 - l2) + 1e-3), (l1 + l2) * 0.999)
        dirD = D / max(np.linalg.norm(D), 1e-9)
        rest = u + w
        s = 1.0 if rest[0] * u[1] - rest[1] * u[0] >= 0 else -1.0
        ang = math.acos(max(-1, min(1, (l1 * l1 + d * d - l2 * l2) / (2 * l1 * d))))
        t = R2(s * ang) @ dirD
        knee = H + t * l1
        sh = (H + dirD * d - knee) / l2
        ga = lambda v0, v1: math.degrees(math.atan2(v0[0] * v1[1] - v0[1] * v1[0], v0 @ v1))
        side = math.degrees(math.atan2(dx, max(l1 + l2, 1e-6)))
        turns = [rot(ga(u, t), side), rot(ga(w, sh), side), rot(pitch, side)]
        par, at = pg, hip
        prev = None
        for j, i in enumerate(ids):
            P[i] = at if j == 0 else P[prev] + G[prev] @ (a.bones[i][2] - a.bones[prev][2])
            G[i] = turns[j]
            L[i] = par.T @ G[i]
            par, prev = G[i], i
            done.add(i)
        if toe is not None:
            P[toe] = P[prev] + G[prev] @ (a.bones[toe][2] - a.bones[prev][2])
            G[toe] = rot(min(0, -pitch * 0.2) if dz <= 0.001 else pitch * 0.6)
            L[toe] = par.T @ G[toe]
            done.add(toe)


def step(p, duty, stride, lift, flex=45, toeoff=22):
    """Where a foot is at phase p of a gait: (forward, up, pitch)."""
    p %= 1.0
    if p < duty:
        s = p / duty
        return stride * (0.5 - s), 0.0, -toeoff * max(0, (s - 0.65) / 0.35) ** 2
    s = (p - duty) / (1 - duty)
    e = s * s * (3 - 2 * s)
    return stride * (-0.5 + e), lift * math.sin(math.pi * s) ** 0.9, -toeoff * (1 - s) ** 2 - flex * math.sin(math.pi * s)


def pulse(t, a, b, c, d):
    """0 before a, 1 between b and c, 0 after d, eased."""
    def e(x): x = max(0, min(1, x)); return x * x * (3 - 2 * x)
    return e((t - a) / max(b - a, 1e-6)) * (1 - e((t - c) / max(d - c, 1e-6)))


# ---------------------------------------------------------------- into Blender
def build(a, outdir):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    scene.render.fps = 30
    hardtri = sum(len(f) - 2 for h in a.hard for f in h[1])
    verts, polys, region, wrows, base = [], [], [], [], 0
    jaws = any(p[1] == 'jaw' for p in a.prims)
    for part, share in ((False, 0.94 if jaws else 1), (True, 0.06))[:2 if jaws else 1]:
        pts, faces = a.skin(part)
        me = bpy.data.meshes.new('skin'); me.from_pydata([tuple(p) for p in pts], [], faces); me.update()
        skin = bpy.data.objects.new('skin', me); scene.collection.objects.link(skin)
        ntri = sum(len(f) - 2 for f in faces)
        target = max(a.tris[0] - hardtri, 5000) * share
        if ntri > target:
            apply_decimate(skin, target / ntri)
        me = skin.data
        co = np.empty(len(me.vertices) * 3, F); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
        g = a.grad(co, a.voxel * 0.5, part)
        co = co - np.clip(a.field(co, part), -a.voxel, a.voxel)[:, None] * g      # back onto the true surface
        if part:
            w = np.zeros((len(co), len(a.bones)), F); w[:, a.index['jaw']] = 1
        else:
            w = a.weights(co)
        verts.append(co); wrows.append(w)
        polys += [tuple(i + base for i in p.vertices) for p in me.polygons]
        region += [-1 if part else 0] * len(me.polygons)      # -1: the jaw's skin
        base += len(co)
        bpy.data.objects.remove(skin)
    names = ['skin'] + sorted({h[2] for h in a.hard})
    a.regions = {n: i for i, n in enumerate(names)}
    for hv, hf, reg, bone in a.hard:
        w = np.zeros((len(hv), len(a.bones)), F); w[:, a.index[bone]] = 1
        if callable(getattr(a, 'hard_weights', None)):
            w = a.hard_weights(reg, bone, hv, w)
        verts.append(hv.astype(F)); wrows.append(w)
        polys += [tuple(i + base for i in f) for f in hf]
        region += [a.regions[reg]] * len(hf)
        base += len(hv)
    co, W = np.concatenate(verts), np.concatenate(wrows)
    me = bpy.data.meshes.new(a.name); me.from_pydata([tuple(p) for p in co], [], polys); me.update()
    ob = bpy.data.objects.new(a.name, me); scene.collection.objects.link(ob)
    me.attributes.new('region', 'INT', 'FACE').data.foreach_set('value', np.array(region, np.int32))
    for i, (n, _, _) in enumerate(a.bones):
        vg = ob.vertex_groups.new(name=n)
        for j in np.nonzero(W[:, i] > 0.01)[0]:
            vg.add([int(j)], float(W[j, i]), 'REPLACE')
    me.shade_smooth()
    bpy.context.view_layer.objects.active = ob
    ob.select_set(True)
    me.uv_layers.new(name='UV')
    bpy.ops.object.mode_set(mode='EDIT'); bpy.ops.mesh.select_all(action='SELECT')
    bpy.ops.mesh.normals_make_consistent(inside=False)
    bpy.ops.uv.smart_project(angle_limit=rad(66), island_margin=0.0015)
    bpy.ops.object.mode_set(mode='OBJECT')
    lods = [ob]
    for i, t in enumerate(a.tris[1:], 1):
        c = ob.copy(); c.data = ob.data.copy(); c.name = f'{a.name}_LOD{i}'; scene.collection.objects.link(c)
        apply_decimate(c, t / sum(len(p.vertices) - 2 for p in ob.data.polygons))
        lods.append(c)
    maps = paint(a, ob, outdir)
    arm = armature(a)
    for o in lods:
        o.parent = arm
        m = o.modifiers.new('Armature', 'ARMATURE'); m.object = arm
        if o is not ob:
            o.hide_viewport = o.hide_render = True
    ob.modifiers['Armature'].show_viewport = False
    actions = animate(a, arm)
    export(a, lods, arm, actions, outdir)
    ob.modifiers['Armature'].show_viewport = True
    material(a, lods, maps)
    return ob, arm, actions


def apply_decimate(ob, ratio):
    m = ob.modifiers.new('d', 'DECIMATE'); m.ratio = min(1, ratio)
    dg = bpy.context.evaluated_depsgraph_get()
    new = bpy.data.meshes.new_from_object(ob.evaluated_get(dg), preserve_all_data_layers=True, depsgraph=dg)
    ob.modifiers.clear(); ob.data = new


def armature(a):
    arm = bpy.data.objects.new(a.name + ' rig', bpy.data.armatures.new(a.name + ' rig'))
    bpy.context.scene.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode='EDIT')
    kids = {}
    for n, p, h in a.bones:
        kids.setdefault(p, []).append(h)
    for i, (n, p, h) in enumerate(a.bones):
        b = arm.data.edit_bones.new(n)
        b.head = h
        c = kids.get(i)
        t = c[0] if c else h + v3(0, 0.12 * a.size / 0.3, 0)
        b.tail = t if np.linalg.norm(np.array(t) - h) > 1e-3 else h + v3(0, 0.05, 0)
        if p >= 0:
            b.parent = arm.data.edit_bones[a.bones[p][0]]
    bpy.ops.object.mode_set(mode='POSE')
    for b in arm.pose.bones:
        b.rotation_mode = 'QUATERNION'
    return arm


def animate(a, arm):
    from mathutils import Matrix
    rest = {n: np.array(arm.data.bones[n].matrix_local.to_3x3()) for n, _, _ in a.bones}
    arm.animation_data_create()
    out = []
    for name, seconds, loop, speed, fn in a.clips:
        act = bpy.data.actions.new(f'{a.name} {name}'); act.use_fake_user = True
        arm.animation_data.action = act
        n = max(2, round(seconds * 30))
        last = {}
        for f in range(n + 1):
            pose = Pose(a); fn(pose, f / n)
            L, _, _ = pose.solve()
            for i, (b, par, _) in enumerate(a.bones):
                pb = arm.pose.bones[b]
                R = rest[b]
                q = Matrix(R.T @ L[i] @ R).to_quaternion()
                if b in last and last[b].dot(q) < 0:
                    q.negate()
                last[b] = q
                pb.rotation_quaternion = q
                pb.keyframe_insert('rotation_quaternion', frame=f)
                if par < 0:
                    pb.location = R.T @ pose.shift
                    pb.keyframe_insert('location', frame=f)
        out.append((name, act, n, loop, speed))
    return out


# ---------------------------------------------------------------- texture
def corner_data(me):
    me.calc_loop_triangles(); me.calc_tangents(uvmap='UV')
    nl = len(me.loops)
    def get(col, attr, n, dt=F):
        x = np.empty(len(col) * n, dt); col.foreach_get(attr, x); return x.reshape(-1, n) if n > 1 else x
    co = get(me.vertices, 'co', 3)
    li = get(me.loops, 'vertex_index', 1, np.int32)
    nrm = get(me.corner_normals, 'vector', 3)
    tan = get(me.loops, 'tangent', 3)
    uv = get(me.uv_layers['UV'].uv, 'vector', 2)
    tris = get(me.loop_triangles, 'loops', 3, np.int32)
    poly = get(me.loop_triangles, 'polygon_index', 1, np.int32)
    reg = np.empty(len(me.polygons), np.int32); me.attributes['region'].data.foreach_get('value', reg)
    bad = np.linalg.norm(tan, axis=1) < 1e-4
    if bad.any():
        alt = np.cross(nrm[bad], [0.3, 0.5, 0.81]); tan[bad] = alt / np.linalg.norm(alt, axis=1, keepdims=True)
    return co, li, nrm, tan, uv, tris, reg[poly]


def paint(a, ob, outdir):
    S = a.tex
    co, li, nrm, tan, uv, tris, reg = corner_data(ob.data)
    ao = np.ones(len(co), F)
    for h in (0.12, 0.3, 0.6):
        n = np.zeros_like(co); n[li] = nrm
        d = h * a.size
        ao -= np.clip((d - a.field(co + n * d)) / d, 0, 1.4) * 0.22
    ao = np.clip(ao, 0.25, 1)
    leg = np.zeros(len(co), F)
    for pre in ('thigh', 'shin', 'foot', 'arm', 'fore', 'hand'):
        for g in ob.vertex_groups:
            if g.name.startswith(pre):
                idx = g.index
                for v in ob.data.vertices:
                    for e in v.groups:
                        if e.group == idx:
                            leg[v.index] += e.weight
    P = np.zeros((S, S, 3), F); N = np.zeros((S, S, 3), F); T = np.zeros((S, S, 3), F)
    A = np.ones((S, S), F); LG = np.zeros((S, S), F); R = np.full((S, S), -9, np.int32)
    px = np.empty_like(uv); px[:, 0] = uv[:, 0] * S - 0.5; px[:, 1] = (1 - uv[:, 1]) * S - 0.5
    for t, r in zip(tris, reg):
        q = px[t]
        x0, y0 = np.floor(q.min(0)).astype(int); x1, y1 = np.ceil(q.max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, S - 1), min(y1, S - 1)
        det = (q[1, 0] - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (q[1, 1] - q[0, 1])
        if abs(det) < 1e-9 or x1 < x0 or y1 < y0:
            continue
        X, Y = np.meshgrid(np.arange(x0, x1 + 1), np.arange(y0, y1 + 1))
        b1 = ((X - q[0, 0]) * (q[2, 1] - q[0, 1]) - (q[2, 0] - q[0, 0]) * (Y - q[0, 1])) / det
        b2 = ((q[1, 0] - q[0, 0]) * (Y - q[0, 1]) - (X - q[0, 0]) * (q[1, 1] - q[0, 1])) / det
        b0 = 1 - b1 - b2
        e = -0.6 / max(1.0, abs(det) ** 0.5)
        m = (b0 >= e) & (b1 >= e) & (b2 >= e)
        if not m.any():
            continue
        B = np.stack([b0[m], b1[m], b2[m]], 1).astype(F)
        ys, xs = Y[m], X[m]
        P[ys, xs] = B @ co[li[t]]; N[ys, xs] = B @ nrm[t]; T[ys, xs] = B @ tan[t]
        A[ys, xs] = B @ ao[li[t]]; LG[ys, xs] = B @ leg[li[t]]
        R[ys, xs] = r
    m = R > -9
    p, n, t, r, lg = P[m], N[m], T[m], R[m], np.clip(LG[m], 0, 1)
    n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-9
    t -= n * (t * n).sum(1, keepdims=True); t /= np.linalg.norm(t, axis=1, keepdims=True) + 1e-9
    b = np.cross(n, t)     # turned into the game's own direction when written, see below
    s = 1.0 / a.size * 0.3
    jaw = r == -1; r = np.where(jaw, 0, r)
    furlen = getattr(a, 'fur', 1.0)
    skinny = r == 0
    def height(q):
        body = noise(q * np.array([150, 22, 95], F) * s) * 0.6 + noise(q * np.array([290, 40, 190], F) * s + 9) * 0.4
        legs = noise(q * np.array([170, 170, 26], F) * s) * 0.6 + noise(q * np.array([300, 300, 44], F) * s + 5) * 0.4
        return (body + (legs - body) * lg + 0.5 * noise(q * 30 * s)) * furlen
    h0 = height(p)
    e = 0.0025 / s
    depth = 0.0032 / s
    du, dv = (height(p + t * e) - h0) / e * depth, (height(p + b * e) - h0) / e * depth
    du, dv = np.where(skinny, du, du * 0.12), np.where(skinny, dv, dv * 0.12)
    col, rough, glow, tint = a.paint(p, n, r, h0 / 1.5, a.regions)
    if any(q[1] == 'jaw' for q in a.prims):      # inside of the mouth
        near = np.zeros(len(p), F); body = skinny & ~jaw
        lip = getattr(a, 'lip', 1.0)
        near[body] = smoothstep(.10 * lip * a.size, .02 * lip * a.size, a.field(p[body], True)) * smoothstep(-.25, -.6, n[body, 2])
        near[jaw] = smoothstep(.35, .7, n[jaw, 2])
        col = mix(col, rgb('4a1418'), near); rough = np.where(near > .5, .35, rough); glow = glow * (1 - near)
    nt = np.stack([-du, -dv, np.ones_like(du)], 1); nt /= np.linalg.norm(nt, axis=1, keepdims=True)
    cm = np.zeros((S, S, 4), F); nr = np.zeros((S, S, 4), F); ex = np.zeros((S, S, 4), F)
    nr[..., :3] = (0.498, 0.498, 1.0)
    cm[m, :3] = np.clip(col, 0, 1)
    nr[m, 0] = nt[:, 0] * 0.498 + 0.498
    nr[m, 1] = -nt[:, 1] * 0.498 + 0.498   # the game's sideways axis is cross(T, N), the opposite of cross(N, T)
    nr[m, 2] = nt[:, 2] * 0.5 + 0.5; nr[m, 3] = np.clip(rough, 0.05, 1)
    ex[m, 0] = A[m]; ex[m, 1] = np.clip(glow, 0, 1); ex[m, 2] = np.clip(tint, 0, 1)
    have = m.copy()
    for _ in range(10):      # bleed colours past the edges of the islands
        for ax, sh in ((0, 1), (0, -1), (1, 1), (1, -1)):
            nb = np.roll(have, sh, ax) & ~have
            for im in (cm, nr, ex):
                im[nb] = np.roll(im, sh, ax)[nb]
            have |= nb
    for im in (cm, ex):
        im[~have] = im[m].mean(0)
    write_dds(os.path.join(outdir, a.name + '_cm.dds'), cm, True)
    write_dds(os.path.join(outdir, a.name + '_nr.dds'), nr, False)
    write_dds(os.path.join(outdir, a.name + '_add.dds'), ex[::2, ::2], False)
    return cm, nr, ex


def bc7(img):
    """BC7 mode 6: one line of colours per 4 x 4 block, 16 steps, alpha included."""
    H, W = img.shape[:2]
    px = np.clip(np.round(img * 255), 0, 255).astype(F)
    if H < 4 or W < 4:
        px = np.pad(px, ((0, max(0, 4 - H)), (0, max(0, 4 - W)), (0, 0)), 'edge'); H, W = px.shape[:2]
    bl = px.reshape(H // 4, 4, W // 4, 4, 4).transpose(0, 2, 1, 3, 4).reshape(-1, 16, 4)
    mean = bl.mean(1, keepdims=True); d = bl - mean
    ax = np.ptp(bl, axis=1) + 1e-3
    cov = np.einsum('nij,nik->njk', d, d)
    for _ in range(5):
        ax = np.einsum('njk,nk->nj', cov, ax) + 1e-6 * ax
        ax /= np.linalg.norm(ax, axis=1, keepdims=True) + 1e-9
    pr = np.einsum('nij,nj->ni', d, ax)
    e = np.stack([mean[:, 0] + ax * pr.min(1)[:, None], mean[:, 0] + ax * pr.max(1)[:, None]], 1)
    e = np.clip(e, 0, 255)
    best, bp, be = None, None, None
    for P in (0, 1):
        q = np.clip(np.round((e - P) / 2), 0, 127)
        err = ((q * 2 + P - e) ** 2).sum(2)
        if best is None:
            best, bp, be = err, np.full(err.shape, P), q
        else:
            c = err < best; bp = np.where(c, P, bp); be = np.where(c[..., None], q, be)
    ends = be * 2 + bp[..., None]
    w = np.array([0, 4, 9, 13, 17, 21, 26, 30, 34, 38, 43, 47, 51, 55, 60, 64], F) / 64
    dv = ends[:, 1] - ends[:, 0]
    t = np.einsum('nij,nj->ni', bl - ends[:, :1], dv) / ((dv ** 2).sum(1)[:, None] + 1e-6)
    ix = np.abs(np.clip(t, 0, 1)[..., None] - w).argmin(-1).astype(np.uint64)
    sw = ix[:, 0] > 7
    ix[sw] = 15 - ix[sw]; be[sw] = be[sw][:, ::-1]; bp[sw] = bp[sw][:, ::-1]
    be = be.astype(np.uint64); bp = bp.astype(np.uint64)
    lo = np.full(len(bl), 64, np.uint64); hi = np.zeros(len(bl), np.uint64)
    pos = 7
    for c in range(4):
        for k in range(2):
            lo |= be[:, k, c] << np.uint64(pos)
            pos += 7
    lo |= bp[:, 0] << np.uint64(63)
    hi |= bp[:, 1]
    pos = 1
    for i in range(16):
        hi |= ix[:, i] << np.uint64(pos)
        pos += 3 if i == 0 else 4
    return np.stack([lo, hi], 1).astype('<u8').tobytes()


def write_dds(path, img, srgb):
    H, W = img.shape[:2]
    data, n, im = b'', 0, img.astype(F)
    while True:
        data += bc7(im); n += 1
        if min(im.shape[:2]) <= 1:
            break
        im = (im[::2, ::2] + im[1::2, ::2] + im[::2, 1::2] + im[1::2, 1::2]) / 4
    hd = struct.pack('<4s7I44x', b'DDS ', 124, 0xA1007, H, W, H * W, 1, n)
    hd += struct.pack('<2I4s5I', 32, 4, b'DX10', 0, 0, 0, 0, 0) + struct.pack('<5I', 0x401008, 0, 0, 0, 0)
    hd += struct.pack('<5I', 99 if srgb else 98, 3, 0, 1, 0)
    open(path, 'wb').write(hd + data)


# ---------------------------------------------------------------- files for the game
def G(v):     # Blender axes -> the game's (y up, forward is -z)
    v = np.asarray(v)
    return np.stack([v[..., 0], v[..., 2], -v[..., 1]], -1)


def export(a, lods, arm, actions, outdir):
    with open(os.path.join(outdir, a.name + '.mesh'), 'wb') as f:
        f.write(struct.pack('<2i', len(a.bones), len(lods)))
        for n, p, h in a.bones:
            s = n.encode(); f.write(struct.pack('<i', len(s)) + s + struct.pack('<i3f', p, *G(h)))
        for o in lods:
            me = o.data
            co, li, nrm, tan, uv, tris, _ = corner_data(me)
            sign = np.empty(len(me.loops), F); me.loops.foreach_get('bitangent_sign', sign)
            W = np.zeros((len(co), len(a.bones)), F)
            bone = {g.index: a.index[g.name] for g in o.vertex_groups if g.name in a.index}
            for v in me.vertices:
                for g in v.groups:
                    if g.group in bone:
                        W[v.index, bone[g.group]] = g.weight
            order = np.argsort(-W, 1)[:, :4]
            w4 = np.take_along_axis(W, order, 1); w4 /= w4.sum(1, keepdims=True)
            uv = np.stack([uv[:, 0], 1 - uv[:, 1]], 1)
            row = np.concatenate([G(co[li]), G(nrm), G(tan), np.ones((len(li), 1), F), uv, order[li].astype(F), w4[li]], 1).astype('<f4')
            key = np.concatenate([li[:, None], np.round(row[:, 3:12] * 200).astype(np.int32)], 1)
            _, first, inv = np.unique(key, axis=0, return_index=True, return_inverse=True)
            idx = inv.reshape(-1)[tris][:, [0, 2, 1]].astype('<i4')      # the game winds its triangles clockwise
            f.write(struct.pack('<2i', len(first), idx.size)); f.write(row[first].tobytes()); f.write(idx.tobytes())
    scene = bpy.context.scene
    rest = [np.array(arm.data.bones[n].matrix_local) for n, _, _ in a.bones]
    inv = [np.linalg.inv(r) for r in rest]
    X = getattr(a, 'world', np.eye(4)); Xi = np.linalg.inv(X)      # a rig that stands in the scene turned or sized
    from mathutils import Matrix
    with open(os.path.join(outdir, a.name + '.anim'), 'wb') as f:
        f.write(struct.pack('<2i', len(a.bones), len(actions)))
        for n, p, h in a.bones:
            s = n.encode(); f.write(struct.pack('<i', len(s)) + s + struct.pack('<i3f', p, *G(h)))
        for name, act, n, loop, speed in actions:
            arm.animation_data.action = act
            s = name.encode(); f.write(struct.pack('<i', len(s)) + s + struct.pack('<2i2f', n + 1, int(loop), 30.0, speed))
            for fr in range(n + 1):
                scene.frame_set(fr)
                D = [X @ np.array(arm.pose.bones[b].matrix) @ inv[i] @ Xi for i, (b, _, _) in enumerate(a.bones)]
                h = a.bones[0][2]
                f.write(struct.pack('<3f', *G((D[0] @ np.append(h, 1))[:3] - h)))
                for i, (_, p, _) in enumerate(a.bones):
                    R = D[i][:3, :3] if p < 0 else D[p][:3, :3].T @ D[i][:3, :3]
                    q = Matrix(R).to_quaternion()
                    f.write(struct.pack('<4f', q.x, q.z, -q.y, q.w))


def material(a, lods, maps):
    cm, nr, ex = maps
    m = bpy.data.materials.new(a.name); m.use_nodes = True
    nt = m.node_tree; bsdf = next(n for n in nt.nodes if n.type == 'BSDF_PRINCIPLED')
    def image(name, arr, data):
        im = bpy.data.images.new(name, arr.shape[1], arr.shape[0], alpha=False, is_data=data)
        px = np.ones(arr.shape[:2] + (4,), F); px[..., :3] = arr[..., :3]
        im.pixels.foreach_set(px[::-1].reshape(-1)); im.pack()
        n = nt.nodes.new('ShaderNodeTexImage'); n.image = im; return n
    c = image(a.name + ' colour', cm, False); nt.links.new(c.outputs[0], bsdf.inputs['Base Color'])
    n = image(a.name + ' normal', np.concatenate([nr[..., :1], nr[..., 1:2], nr[..., 2:3]], -1), True)
    nm = nt.nodes.new('ShaderNodeNormalMap'); nm.inputs['Strength'].default_value = 0.8
    nt.links.new(n.outputs[0], nm.inputs['Color']); nt.links.new(nm.outputs[0], bsdf.inputs['Normal'])
    bsdf.inputs['Roughness'].default_value = 0.75
    if ex[..., 1].max() > 0.05:
        g = image(a.name + ' glow', ex[..., 1:2].repeat(3, -1) * cm[..., :3], False)
        nt.links.new(g.outputs[0], bsdf.inputs['Emission Color']); bsdf.inputs['Emission Strength'].default_value = 4
    for o in lods:
        o.data.materials.clear(); o.data.materials.append(m)


def sheet(a, ob, arm, actions, path, shots):
    """A contact sheet: the animal at moments of its animations."""
    sc = bpy.context.scene
    sc.render.engine = 'BLENDER_EEVEE'
    sc.render.resolution_x, sc.render.resolution_y = 560, 420
    w = bpy.data.worlds.new('w'); sc.world = w; w.use_nodes = True
    w.node_tree.nodes['Background'].inputs[0].default_value = (0.42, 0.52, 0.62, 1)
    sun = bpy.data.objects.new('sun', bpy.data.lights.new('sun', 'SUN')); sun.data.energy = 3.2
    sun.rotation_euler = (rad(48), rad(10), rad(150)); sc.collection.objects.link(sun)
    gm = bpy.data.meshes.new('ground'); s = 30; gm.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    go = bpy.data.objects.new('ground', gm); sc.collection.objects.link(go)
    gmat = bpy.data.materials.new('g'); gmat.use_nodes = True
    next(n for n in gmat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED').inputs['Base Color'].default_value = (0.16, 0.2, 0.09, 1); gm.materials.append(gmat)
    cam = bpy.data.objects.new('cam', bpy.data.cameras.new('cam')); sc.collection.objects.link(cam); sc.camera = cam
    from mathutils import Vector
    acts = {n: (act, k) for n, act, k, _, _ in actions}
    co = np.array([v.co for v in ob.data.vertices]); mid = (co.min(0) + co.max(0)) / 2; size = np.linalg.norm(np.ptp(co, axis=0))
    files = []
    for i, (clip, t, az, el, zoom) in enumerate(shots):
        act, k = acts[clip]; arm.animation_data.action = act; sc.frame_set(round(t * k))
        d = size * 1.35 / zoom
        aim = Vector(mid) if zoom < 1.8 else Vector(getattr(a, 'face', mid))
        cam.location = aim + Vector((math.sin(rad(az)) * math.cos(rad(el)), math.cos(rad(az)) * math.cos(rad(el)), math.sin(rad(el)))) * d
        cam.rotation_euler = (aim - cam.location).to_track_quat('-Z', 'Y').to_euler()
        cam.data.lens = 42
        fn = f'{path}_{i}.png'; sc.render.filepath = fn; bpy.ops.render.render(write_still=True); files.append(fn)
    ims = []
    for fn in files:
        im = bpy.data.images.load(fn); px = np.empty(len(im.pixels), F); im.pixels.foreach_get(px)
        ims.append(px.reshape(im.size[1], im.size[0], 4)); bpy.data.images.remove(im); os.remove(fn)
    cols = 3
    while len(ims) % cols:
        ims.append(np.zeros_like(ims[0]))
    rows = [np.concatenate(ims[i:i + cols], 1) for i in range(0, len(ims), cols)]
    full = np.concatenate(rows[::-1], 0)
    im = bpy.data.images.new('sheet', full.shape[1], full.shape[0]); im.pixels.foreach_set(full.reshape(-1))
    im.filepath_raw = path + '.png'; im.file_format = 'PNG'; im.save()
    bpy.data.images.remove(im)
