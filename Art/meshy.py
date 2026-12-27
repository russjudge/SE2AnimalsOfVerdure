"""Animals from models made elsewhere: a rigged .glb with a walk and a run of its own (wolf.py, tiger.py say which).

The model is turned to face the way it walks, set on the ground and sized; its textures become the game's three; its
own movements are taken over, and the ones it lacks are made on its own bones by the animal's file."""
import bpy, os, math, types
import numpy as np
from mathutils import Matrix
import kit
from kit import Pose, rot, v3, step, pulse, smoothstep, F

wave = lambda t, ph=0.0: math.sin(2 * math.pi * (t + ph))


class Model:
    def __init__(self, name):
        self.name = name; self.bones, self.index, self.legs, self.clips, self.regions = [], {}, [], [], {'skin': 0}


def use(arm, act):
    arm.animation_data.action = act
    if act is not None and act.slots:
        arm.animation_data.action_slot = act.slots[0]


def skeleton(ob, bones):
    """Bones for a model that came without: (name, parent, head, tail, thickness, side). Every point of the skin goes
    with the bones it is nearest to, measured in their thickness; side +1 or -1 keeps a bone to its half of the body."""
    sc = bpy.context.scene; data = bpy.data.armatures.new('rig'); arm = bpy.data.objects.new('rig', data); sc.collection.objects.link(arm)
    bpy.context.view_layer.objects.active = arm; bpy.ops.object.mode_set(mode='EDIT')
    for name, parent, head, tail, _, _ in bones:
        b = data.edit_bones.new(name); b.head, b.tail = head, tail
        if parent: b.parent = data.edit_bones[parent]
    bpy.ops.object.mode_set(mode='OBJECT'); arm.animation_data_create()
    me = ob.data; every = np.array([v.co for v in me.vertices], float)
    # Such a skin is many loose pieces that only touch: points at the same place count as one, or it tears there.
    _, first, weld = np.unique(np.round(every / 2e-4).astype(np.int64), axis=0, return_index=True, return_inverse=True); weld = weld.ravel()
    co = every[first]; score = np.zeros((len(co), len(bones)))
    for i, (name, parent, head, tail, r, side) in enumerate(bones):
        a, b = np.array(head, float), np.array(tail, float); ab = b - a
        u = np.clip((co - a) @ ab / (ab @ ab), 0, 1); d = np.linalg.norm(co - (a + u[:, None] * ab), axis=1) / r
        if side: d = np.where(co[:, 1] * side > .015, d, 1e3)
        score[:, i] = d
    w = 1 / (score ** 4 + 1e-3); w[w < w.max(1, keepdims=True) * .04] = 0
    edges = weld[np.array([e.vertices[:] for e in me.edges])]; n = np.bincount(edges.ravel(), minlength=len(co))[:, None]
    for _ in range(3):      # softer at the joints
        t = np.zeros_like(w); np.add.at(t, edges[:, 0], w[edges[:, 1]]); np.add.at(t, edges[:, 1], w[edges[:, 0]]); w = (w + t / np.maximum(n, 1)) / 2
    keep = np.argsort(w, 1)[:, -4:]; top = np.zeros_like(w); np.put_along_axis(top, keep, np.take_along_axis(w, keep, 1), 1); top /= top.sum(1, keepdims=True); top = top[weld]
    for i, b in enumerate(bones):
        g = ob.vertex_groups.new(name=b[0])
        for v in np.nonzero(top[:, i] > .01)[0]: g.add([int(v)], float(top[v, i]), 'REPLACE')
    return arm


def build(spec, outdir):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    bpy.ops.import_scene.gltf(filepath=spec.SOURCE)
    arm = next((o for o in bpy.data.objects if o.type == 'ARMATURE'), None)
    if arm is None:      # only a shape: it gets the bones its file lists
        arm = skeleton(max((o for o in bpy.data.objects if o.type == 'MESH'), key=lambda o: len(o.data.vertices)), spec.BONES)
    skins = sorted((o for o in bpy.data.objects if o.type == 'MESH' and o.vertex_groups), key=lambda o: o.name)
    ob, coarser = skins[0], skins[1:3]      # a model may bring its own coarser versions
    for o in [o for o in bpy.data.objects if o not in (arm, *skins[:3])]:
        bpy.data.objects.remove(o)
    ROOT = getattr(spec, 'ROOT', 'hips'); BODY = getattr(spec, 'BODY', ('hips', 'spine2', 'chest')); MIDDLE = getattr(spec, 'MIDDLE', ('hips', 'chest'))
    theirs = {{'running': 'run', 'walking': 'walk'}.get(x.name.lower(), x.name.lower()): x for x in bpy.data.actions}
    fps = sc.render.fps
    # The plugin turns "neck" and "head" towards what the animal looks at. Their last neck bone carries the head.
    for was, now in spec.RENAMES:
        arm.data.bones[was].name = now
    a = Model(spec.NAME); SIZE, NECK = spec.SIZE, spec.NECK

    # ---- which way it walks: its feet go backwards while they are down
    def cycle(act, sub=4):
        use(arm, act); f0, f1 = act.frame_range; n = int(round((f1 - f0) * sub))
        toes = [b.name for b in arm.pose.bones if getattr(spec, 'FEET', 'Toe') in b.name]; P = np.zeros((n + 1, len(toes), 3))
        for k in range(n + 1):
            fr = f0 + k / sub; sc.frame_set(int(fr), subframe=fr - int(fr))
            for j, t in enumerate(toes): P[k, j] = arm.pose.bones[t].matrix.translation
        V = (P[1:] - P[:-1]) * fps * sub
        down = (P[:-1, :, 2] < P[:, :, 2].min(0) + .025) & (P[:, :, 2].min(0) < P[:, :, 2].min() + .05)
        return V[down], (f1 - f0) / fps
    if hasattr(spec, 'FORWARD'):
        f = np.array(spec.FORWARD, float)
    else:
        v, _ = cycle(theirs['walk'])
        back = np.median(v[:, :2], 0); f = -back / np.linalg.norm(back)
    Rz = rot(0, 0, math.degrees(math.atan2(f[0], f[1])))
    use(arm, None)
    for pb in arm.pose.bones:
        pb.location, pb.rotation_quaternion, pb.scale = (0, 0, 0), (1, 0, 0, 0), (1, 1, 1)
    me = ob.data
    co = np.empty(len(me.vertices) * 3, F); me.vertices.foreach_get('co', co); co = co.reshape(-1, 3)
    hb = lambda n: np.array(arm.data.bones[n].head_local)
    o = (hb(MIDDLE[0]) + hb(MIDDLE[1])) / 2; o[2] = co[:, 2].min()
    X = np.eye(4); X[:3, :3] = SIZE * Rz; X[:3, 3] = -SIZE * Rz @ o
    a.world, a.turn, a.size = X, Rz, SIZE
    to = lambda p: X[:3, :3] @ np.asarray(p, float) + X[:3, 3]

    def add(b, parent):
        a.index[b.name] = len(a.bones); a.bones.append((b.name, a.index[parent] if parent else -1, to(b.head_local)))
        for c in b.children: add(c, b.name)
    add(arm.data.bones[ROOT], None)      # their "root" holds nothing and never moves
    for s in ('.L', '.R'):
        a.legs += [[b.replace('*', s[1]) if '*' in b else b + s for b in chain] for chain in spec.LEGS]
    a.tips = {c[2]: to(arm.data.bones[c[2]].tail_local) for c in a.legs if len(c) == 3}      # a leg of three bones ends where its foot does

    # ---- the skin, in the animal's own space; the rig is moved as a whole
    ob.parent = None; ob.matrix_world = Matrix(); me.transform(Matrix(X)); arm.matrix_world = Matrix(X)
    ob.name = me.name = a.name; arm.name = a.name + ' rig'
    me.uv_layers[0].name = 'UV'; me.attributes.new('region', 'INT', 'FACE')
    mods = [m.object for m in ob.modifiers if m.type == 'ARMATURE']; ob.modifiers.clear()
    lods = [ob]
    tris = sum(len(p.vertices) - 2 for p in me.polygons)
    for i, t in enumerate(spec.LODS, 1):
        if coarser:
            c = coarser[i - 1]; c.parent = None; c.matrix_world = Matrix(); c.data.transform(Matrix(X)); c.modifiers.clear()
            c.name = c.data.name = f'{a.name}_LOD{i}'; c.data.uv_layers[0].name = 'UV'; c.data.attributes.new('region', 'INT', 'FACE')
        else:
            c = ob.copy(); c.data = me.copy(); c.name = f'{a.name}_LOD{i}'; sc.collection.objects.link(c)
            kit.apply_decimate(c, t / tris)
        c.hide_viewport = c.hide_render = True; lods.append(c)
    for x in lods:
        x.modifiers.new('Armature', 'ARMATURE').object = arm
    co = co @ X[:3, :3].T + X[:3, 3]
    W = np.zeros((len(co), len(a.bones)), F)
    for vx in me.vertices:
        for g in vx.groups:
            n = ob.vertex_groups[g.group].name
            if n in a.index: W[vx.index, a.index[n]] = g.weight
    head = co[W[:, a.index['head']] > .5]; body = co[W[:, [a.index[n] for n in BODY]].sum(1) > .6]
    low = head[head[:, 2] < np.percentile(head[:, 2], 40)].mean(0) - a.bones[a.index['head']][2]
    a.yaw = getattr(spec, 'YAW', math.degrees(math.atan2(-low[0], low[1])))
    a.face = tuple(head.mean(0))
    hip = a.bones[0][2]; chest = a.bones[a.index[MIDDLE[1]]][2]
    print(f'{a.name}: forward was {np.round(f, 3)}; {len(a.bones)} bones, {tris} triangles; nose to tail {co[:, 1].max():.2f} .. {co[:, 1].min():.2f}, top {co[:, 2].max():.2f}, wide {np.ptp(co[:, 0]):.2f}')
    print(f'   body: y {np.percentile(body[:, 1], 2):.2f} .. {np.percentile(body[:, 1], 98):.2f}, z {np.percentile(body[:, 2], 2):.2f} .. {np.percentile(body[:, 2], 98):.2f}, x +-{np.percentile(np.abs(body[:, 0]), 95):.2f}; hip {np.round(hip, 2)}, chest {np.round(chest, 2)}')
    print(f'   head: middle {np.round(head.mean(0), 2)}, y {head[:, 1].min():.2f} .. {head[:, 1].max():.2f}, z {head[:, 2].min():.2f} .. {head[:, 2].max():.2f}; it looks {a.yaw:.0f} degrees to its left')

    maps = textures(spec, outdir); kit.material(a, lods, [m[::2, ::2] for m in maps])      # the Blender file gets them at half size
    for m in [m for m in bpy.data.materials if m.users == 0]:
        bpy.data.materials.remove(m)
    for im in [i for i in bpy.data.images if i.users == 0]:
        bpy.data.images.remove(im)

    # ---- movements
    sc.render.fps = 30
    rest = {n: np.array(arm.data.bones[n].matrix_local.to_3x3()) for n, _, _ in a.bones}
    H = hip[2]; half = float(np.percentile(np.abs(body[:, 0]), 95))
    straight = -a.yaw * .6 if abs(a.yaw) > 8 else 0      # most of the way to straight ahead
    actions = []

    def write(name, frames, loop, speed):
        """frames: for every moment, a turn of each bone (in the animal's axes, within its parent) and the shift of the hips."""
        act = bpy.data.actions.new(f'{a.name} {name}'); act.use_fake_user = True; arm.animation_data.action = act
        last = {}
        for fr, (L, shift) in enumerate(frames):
            for i, (b, par, _) in enumerate(a.bones):
                pb = arm.pose.bones[b]; R = rest[b]
                q = Matrix(R.T @ Rz.T @ L[i] @ Rz @ R).to_quaternion()
                if b in last and last[b].dot(q) < 0: q.negate()
                last[b] = q; pb.rotation_quaternion = q; pb.keyframe_insert('rotation_quaternion', frame=fr)
                if par < 0:
                    pb.location = R.T @ (Rz.T @ shift / SIZE); pb.keyframe_insert('location', frame=fr)
        actions.append((name, act, len(frames) - 1, loop, speed))

    def made(name, seconds, loop, speed, fn):
        n = max(2, round(seconds * 30)); frames = []
        for k in range(n + 1):
            p = Pose(a); fn(p, k / n); L, _, _ = p.solve(); frames.append((L, p.shift))
        write(name, frames, loop, speed)

    def taken(name, act, loop=True, seconds=None, travel=1.0, still=False, stride=None, speed=None):
        """Their movement at 30 frames a second. A gait: its end joined to its beginning. Played once: as long as asked,
        and going only so much of the way forward.
        stride: (longer, higher), for steps too short for the animal's speed; the legs are then bent anew to reach."""
        f0, f1 = act.frame_range
        if loop and not still and speed is None:
            v, seconds = cycle(act); n = max(2, round(seconds * 30))
            speed = float(np.median(-(v @ X[:3, :3].T)[:, 1])) * seconds / (n / 30)
        else:
            use(arm, act); seconds = seconds or (f1 - f0) / fps; n = max(2, round(seconds * 30)); speed = speed or 0
        raw = []; hoofs = np.zeros((n + 1, len(a.legs), 3))
        for k in range(n + 1):
            fr = f0 + (f1 - f0) * k / n; fr = min(fr, f1); sc.frame_set(int(fr), subframe=fr - int(fr))
            D = {b: np.array(arm.pose.bones[b].matrix) @ np.linalg.inv(np.array(arm.data.bones[b].matrix_local)) for b, _, _ in a.bones}
            L = [Rz @ (D[b][:3, :3] if p < 0 else D[a.bones[p][0]][:3, :3].T @ D[b][:3, :3]) @ Rz.T for b, p, _ in a.bones]
            h = np.array(arm.data.bones[ROOT].head_local)
            raw.append((L, SIZE * Rz @ ((D[ROOT] @ np.append(h, 1))[:3] - h)))
            for j, c in enumerate(a.legs):
                e = np.array(arm.data.bones[c[-1]].head_local); hoofs[k, j] = SIZE * Rz @ ((D[c[-1]] @ np.append(e, 1))[:3] - e)
        if stride:
            hoofs[:, :, 2] -= hoofs[:, :, 2].min(0); mid = hoofs[:, :, 1].mean(0); speed *= stride[0]
            inleg = {b for c in a.legs for b in c}
        frames = []
        for k, (L, shift) in enumerate(raw):
            u = k / n; out = []
            for i, (b, _, _) in enumerate(a.bones):
                m = L[i]
                if loop:
                    gap = Matrix(raw[n][0][i].T @ raw[0][0][i]).to_quaternion()      # what is missing at the end
                    m = np.array((Matrix(L[i]).to_quaternion() @ Matrix().to_quaternion().slerp(gap, u)).to_matrix())
                if straight and b in NECK: m = rot(0, 0, straight / len(NECK)) @ m
                out.append(m)
            shift = shift + u * (raw[0][1] - raw[n][1]) if loop else shift * (1, travel, 1)
            if stride:
                p = Pose(a); p.shift = shift
                for i, (b, _, _) in enumerate(a.bones):
                    if b not in inleg: p.turn[b] = out[i]
                for j, c in enumerate(a.legs):
                    rest = a.bones[a.index[c[-1]]][2][2] - min(a.bones[a.index[x[-1]]][2][2] for x in a.legs)      # a hoof that is up in the model's own stance
                    p.foot(c[0], (hoofs[k, j, 1] - mid[j]) * stride[0], hoofs[k, j, 2] * stride[1] - rest)
                out, _, _ = p.solve()
            frames.append((out, shift))
        write(name, frames, loop, speed)
        print(f'   {name}: {seconds:.3f} s, {speed:.2f} m/s; its end was {max(np.degrees(Matrix(raw[n][0][i].T @ raw[0][0][i]).to_quaternion().angle) for i in range(len(a.bones))):.0f} degrees off its beginning')

    def neck(p, rx=0.0, rz=0.0):
        for b in NECK: p.set(b, rx / len(NECK), 0, (rz + straight) / len(NECK))
    def tail(p, t, amp, lift=0.0, speed=1.0):
        for i, b in enumerate(spec.TAIL): p.set(b, lift / len(spec.TAIL), 0, amp * wave(t * speed, -.12 * i))
    low = min(a.bones[a.index[c[-1]]][2][2] for c in a.legs)
    def stand(p):
        for c in a.legs: p.foot(c[0], 0, low - a.bones[a.index[c[-1]]][2][2] if getattr(spec, 'LEVEL', False) else 0)
    spec.clips(types.SimpleNamespace(a=a, H=H, half=half, straight=straight, theirs=theirs, made=made, taken=taken, neck=neck, tail=tail, stand=stand))
    for x in theirs.values():
        bpy.data.actions.remove(x)
    kit.export(a, lods, arm, actions, outdir)
    a.shots = spec.SHOTS
    return a, ob, arm, actions


def textures(spec, outdir):
    """Their colour, normal and roughness pictures as the game's three."""
    nt = next(m for m in bpy.data.materials if m.node_tree and any(n.type == 'TEX_IMAGE' for n in m.node_tree.nodes)).node_tree
    def source(socket):
        n = next((l.from_node for l in nt.links if l.to_socket.name == socket and l.to_node.type == 'BSDF_PRINCIPLED'), None)
        while n is not None and n.type != 'TEX_IMAGE':
            n = next((l.from_node for l in nt.links if l.to_node == n), None)
        return n.image if n is not None else None
    def read(im, size):
        w, h = im.size; px = np.empty(w * h * 4, F); im.pixels.foreach_get(px); px = px.reshape(h, w, 4)[::-1]      # top row first
        while px.shape[0] > size: px = (px[::2, ::2] + px[1::2, ::2] + px[::2, 1::2] + px[1::2, 1::2]) / 4
        while px.shape[0] < size: px = px.repeat(2, 0).repeat(2, 1)
        return px
    S = spec.TEX
    col = read(source('Base Color'), S); nrm = source('Normal'); mr = source('Roughness')
    cm = np.zeros((S, S, 4), F); nr = np.zeros((S, S, 4), F); ex = np.zeros((S, S, 4), F)
    cm[..., :3] = col[..., :3]
    nr[..., :3] = (.498, .498, 1.0); nr[..., 3] = .6
    if nrm is not None:
        n = read(nrm, S); nr[..., 0] = n[..., 0]; nr[..., 1] = 1 - n[..., 1]; nr[..., 2] = n[..., 2]      # the game's green runs the other way
    if mr is not None:
        m = read(mr, S); nr[..., 3] = np.clip(m[..., 1], .05, 1); cm[..., 3] = m[..., 2]
    r, g, b = col[..., 0], col[..., 1], col[..., 2]
    ex[..., 0] = 1
    ex[..., 1] = spec.glow(r, g, b)
    kit.write_dds(os.path.join(outdir, spec.NAME + '_cm.dds'), cm, True)
    kit.write_dds(os.path.join(outdir, spec.NAME + '_nr.dds'), nr, False)
    kit.write_dds(os.path.join(outdir, spec.NAME + '_add.dds'), ex[::2, ::2], False)
    return cm, nr, ex
