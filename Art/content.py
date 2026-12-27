"""Blood (one skinned model, a bone for every drop and splat), material definitions and the manifest.
Run by build.ps1 after the animals: blender -b --factory-startup --python content.py"""
import os, sys, json, struct, shutil
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np
from kit import write_dds
HERE = os.path.dirname(os.path.abspath(__file__)); B = os.path.join(HERE, 'build'); OUT = os.path.join(HERE, '..', 'Content', 'Animals')
DROPS, SPLATS = 40, 10
rng = np.random.default_rng(3)

def blood():
    rows, idx = [], []
    def add(p, n, uv, tris, bone):
        base = len(rows)
        for i in range(len(p)):
            t = np.cross([0, 1, 0], n[i]); t = t / np.linalg.norm(t) if np.linalg.norm(t) > 1e-3 else np.array([1., 0, 0])
            rows.append([*p[i], *n[i], *t, 1, *uv[i], bone, 0, 0, 0, 1, 0, 0, 0])
        for a, b, c in tris:      # clockwise seen from outside
            f = np.cross(p[b] - p[a], p[c] - p[a])
            idx.extend([base + a, base + c, base + b] if np.dot(f, n[a] + n[b] + n[c]) > 0 else [base + a, base + b, base + c])
    for d in range(DROPS):
        p, uv, tris = [], [], []
        for r in range(5):
            for s in range(7):
                a, b = np.pi * r / 4, 2 * np.pi * s / 6; p.append([np.sin(a) * np.cos(b), np.cos(a), np.sin(a) * np.sin(b)]); uv.append([s / 6, r / 4])
        for r in range(4):
            for s in range(6):
                q = r * 7 + s
                if r > 0: tris.append((q, q + 1, q + 7))
                if r < 3: tris.append((q + 1, q + 8, q + 7))
        p = np.array(p); add(p * .02, p / np.linalg.norm(p, axis=1, keepdims=True), uv, tris, 1 + d)
    for d in range(SPLATS):
        N = 28; a = np.arange(N) * 2 * np.pi / N; r = .075 + .03 * np.sin(a * 3 + rng.random() * 6) + .05 * rng.random(N) ** 4
        ring = np.stack([np.cos(a) * r, np.zeros(N), np.sin(a) * r], 1); mid = ring * .8 + [0, .006, 0]
        p = np.concatenate([[[0, .007, 0]], mid, ring]); n = np.concatenate([[[0, 1, 0]], np.tile([0, 1, 0], (N, 1)), ring / np.linalg.norm(ring, axis=1, keepdims=True) * .7 + [0, .7, 0]])
        tris = [(0, 1 + i, 1 + (i + 1) % N) for i in range(N)] + [t for i in range(N) for t in ((1 + i, 1 + N + i, 1 + (i + 1) % N), (1 + (i + 1) % N, 1 + N + i, 1 + N + (i + 1) % N))]
        add(p, n / np.linalg.norm(n, axis=1, keepdims=True), p[:, [0, 2]] * 3 + .5, tris, 1 + DROPS + d)
    names = ['root'] + [f'drop{i}' for i in range(DROPS)] + [f'splat{i}' for i in range(SPLATS)]
    with open(os.path.join(B, 'Blood.mesh'), 'wb') as f:
        f.write(struct.pack('<2i', len(names), 1))
        for i, n in enumerate(names): s = n.encode(); f.write(struct.pack('<i', len(s)) + s + struct.pack('<i3f', -1 if i == 0 else 0, 0, 0, 0))
        f.write(struct.pack('<2i', len(rows), len(idx))); f.write(np.array(rows, '<f4').tobytes()); f.write(np.array(idx, '<i4').tobytes())
    one = np.ones((64, 64, 1)); v = rng.random((64, 64, 1)) * .06
    write_dds(os.path.join(B, 'Blood_cm.dds'), np.concatenate([one * .30 + v, one * .012, one * .012, one * 0], 2), True)
    write_dds(os.path.join(B, 'Blood_nr.dds'), np.concatenate([one * 127 / 255, one * 127 / 255, one, one * .16], 2), False)
    write_dds(os.path.join(B, 'Blood_add.dds'), np.concatenate([one, one * 0, one * 0, one * 0], 2), False)

def guid(animal, what): return f'a7c41e90-3b52-4d68-9f0e-2c85d6b1{animal:02d}{what:02d}'

if __name__ == '__main__':
    blood(); os.makedirs(OUT, exist_ok=True); lines = ['# GUID | file | kind. Written by Art/content.py.']
    for i, n in enumerate(['Lupraxi', 'Tigrathul', 'Bovahex', 'Gazelith', 'Simiwisp', 'Glacilop', 'Blood'], 1):
        g = [guid(i, k) for k in range(6)]
        d = {'$Bundles': {'System.Runtime': '1.0.0.0', 'VRage': '2.0.1.2878'}, '$Type': 'VRage:Keen.VRage.Core.Render.Materials.Templates.PBRMaterialDefinitionObjectBuilder',
             '$Value': {'Guid': g[1], 'DefaultState': '4e212478-f98f-4486-9c0f-2dbed6dd6cb4', 'PinTextures': False, 'ColorMetalTexture': '{G}' + g[2], 'NormalRoughnessTexture': '{G}' + g[3], 'ExtensionsTexture': '{G}' + g[4], 'EmissivityMultiplier': 5}}
        json.dump(d, open(os.path.join(OUT, n + '.def'), 'w', newline='\n'), indent=2)
        lines += [f'{g[1]} | {n}.def | material', f'{g[2]} | {n}_cm.dds | file', f'{g[3]} | {n}_nr.dds | file', f'{g[4]} | {n}_add.dds | file', f'{g[5]} | {n}.vrm | file']
        for s in ('_cm.dds', '_nr.dds', '_add.dds') + (() if n == 'Blood' else ('.anim',)): shutil.copyfile(os.path.join(B, n + s), os.path.join(OUT, n + s))
    open(os.path.join(OUT, 'manifest.txt'), 'w', newline='\n').write('\n'.join(lines) + '\n')
    print('content done')
