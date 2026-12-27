using Keen.VRage.Core.Model;
using Keen.VRage.Core.Model.Data;
using Keen.VRage.Core.Model.Serialization;
using Keen.VRage.Core.Render;
using Keen.VRage.Library.Mathematics;
using Keen.VRage.Library.Memory;
using Keen.VRage.Library.Utils;

static class Vrm
{
    public static int Run(string[] a)
    {
        if (!BumpAllocator.Instance.Initialized) BumpAllocator.Instance.Initialize();
        return a[0] == "inspect" ? Inspect(a[1]) : Build(a[1], a[2], Guid.Parse(a[3]));
    }

    /// <summary>Writes a skinned model from what kit.py exported. The material is named after the animal.</summary>
    static int Build(string source, string output, Guid material)
    {
        using var f = new BinaryReader(File.OpenRead(source));
        var name = Path.GetFileNameWithoutExtension(source);
        int bones = f.ReadInt32(), lods = f.ReadInt32();
        var heads = new Vector3[bones];
        var skeleton = new SkinnedModelData.Bone[bones];
        for (int i = 0; i < bones; i++)
        {
            var bone = System.Text.Encoding.UTF8.GetString(f.ReadBytes(f.ReadInt32()));
            int parent = f.ReadInt32();
            heads[i] = new Vector3(f.ReadSingle(), f.ReadSingle(), f.ReadSingle());
            skeleton[i] = new SkinnedModelData.Bone { Name = StringId.Get(bone), Parent = parent, Transform = Matrix.CreateTranslation(parent < 0 ? heads[i] : heads[i] - heads[parent]) };
        }
        var id = StringId.Get(name);
        var data = new (VertexData V, SkinnedMeshData S)[lods];
        Vector3 min = new(float.MaxValue), max = new(float.MinValue);
        for (int l = 0; l < lods; l++)
        {
            int n = f.ReadInt32(), ni = f.ReadInt32();
            var v = new VertexData { Vertices = new Vector3[n], Normals = new Byte4[n], Tangents = new Byte4[n], TexCoords = new HalfVector2[n], TriangleIndices = new int[ni] };
            var s = new SkinnedMeshData { BoneIndices = new Vector4I[n], BoneWeights = new Vector4[n] };
            for (int i = 0; i < n; i++)
            {
                var r = new float[20];
                for (int k = 0; k < 20; k++) r[k] = f.ReadSingle();
                v.Vertices[i] = new Vector3(r[0], r[1], r[2]);
                (min, max) = (Vector3.Min(min, v.Vertices[i]), Vector3.Max(max, v.Vertices[i]));
                v.Normals[i] = VertexFormatHelper.PackNormalB4(Vector3.Normalize(new Vector3(r[3], r[4], r[5])));
                var t = Vector3.Normalize(new Vector3(r[6], r[7], r[8]));
                v.Tangents[i] = VertexFormatHelper.PackTangentSignB4(new Vector4(t.X, t.Y, t.Z, r[9]));
                v.TexCoords[i] = new HalfVector2(new Vector2(r[10], r[11]));
                s.BoneIndices[i] = new Vector4I((int)r[12], (int)r[13], (int)r[14], (int)r[15]);
                s.BoneWeights[i] = new Vector4(r[16], r[17], r[18], r[19]);
            }
            for (int i = 0; i < ni; i++) v.TriangleIndices[i] = f.ReadInt32();
            data[l] = (v, s);
        }
        // Room for the poses: the box decides whether the renderer draws the animal at all.
        var size = max - min; float reach = name == "Blood" ? 5 : size.Length() * 0.35f;
        var box = new BoundingBox(min - new Vector3(reach), max + new Vector3(reach));
        float far = Math.Max(size.Length(), 0.8f);
        using var stream = File.Create(output);
        using (var w = ModelSerializationHelper.GetModelWriter(stream, output))
        {
            w.WriteModelData(new ModelData
            {
                BoundingBox = box, BoundingSphere = new BoundingSphere((box.Min + box.Max) * 0.5f, (box.Max - box.Min).Length() * 0.5f),
                MaterialAssignments = new() { [new MeshMaterialId(name)] = material }, MaterialStateOverrides = new(),
                LODs = Enumerable.Range(0, lods).Select(l => new ModelData.LOD { Distance = l == 0 ? 0 : l == 1 ? far * 7 : far * 22 }).ToArray(),
            });
            w.WriteSkinnedModelData(new SkinnedModelData { Bones = skeleton, LODs = Enumerable.Range(0, lods).Select(_ => new SkinnedModelData.LOD { BonesCount = bones }).ToArray() });
            using (w.WriteColliders()) { }
            for (int l = 0; l < lods; l++)
            {
                using var o = w.WriteLOD(l);
                o.WriteVertexData(data[l].V);
                o.WriteMeshData(new MeshData { Parts = [new MeshData.Part { PartId = new MeshPartId(name), Material = new MeshMaterialId(name), IndicesCount = data[l].V.TriangleIndices.Length }], Sections = [] });
                o.WriteSkinnedMeshData(data[l].S);
            }
        }
        Console.WriteLine($"{name}.vrm {bones} bones, {string.Join(" / ", data.Select(d => d.V.TriangleIndices.Length / 3))} triangles");
        return 0;
    }

    static int Inspect(string file)
    {
        using var stream = File.OpenRead(file);
        using var r = ModelSerializationHelper.GetModelReader(Path.GetExtension(file), stream, file);
        var m = r.ReadModelData();
        Console.WriteLine($"box {m.BoundingBox.Min} {m.BoundingBox.Max} sphere {m.BoundingSphere} lods {string.Join(" ", m.LODs.Select(l => l.Distance))}");
        Console.WriteLine($"materials {string.Join(", ", m.MaterialAssignments.Select(k => k.Key.Id + "=" + k.Value))} overrides {m.MaterialStateOverrides?.Count}");
        if (r.ReadSkinnedModelData() is { } sk)
        {
            Console.WriteLine($"bones {sk.Bones.Length}, per lod {string.Join(" ", sk.LODs.Select(l => l.BonesCount))}");
            foreach (var b in sk.Bones.Take(6)) Console.WriteLine($"  {b.Name} parent {b.Parent} T {b.Transform.Translation}");
        }
        for (int i = 0; i < m.LODs.Length; i++)
        {
            using var lod = r.ReadLOD(i);
            var v = lod.ReadVertexData(); var mesh = lod.ReadMeshData(); 
            int agree = 0, n = v.TriangleIndices.Length / 3; float wsum = 0;
            for (int t = 0; t < n; t++)
            {
                int a = v.TriangleIndices[t * 3], b = v.TriangleIndices[t * 3 + 1], c = v.TriangleIndices[t * 3 + 2];
                var face = Vector3.Cross(v.Vertices[b] - v.Vertices[a], v.Vertices[c] - v.Vertices[a]);
                if (Vector3.Dot(face, VertexFormatHelper.UnpackNormal(v.Normals[a])) > 0) agree++;
            }
            Console.WriteLine($"lod {i}: {v.Vertices.Length} vertices, {n} triangles, {agree} wound counter-clockwise seen from outside");
            Console.WriteLine($"  parts {string.Join(", ", mesh.Parts.Select(p => p.PartId + "/" + p.Material.Id + ":" + p.IndicesCount))}; sections {mesh.Sections?.Length}: {string.Join(", ", (mesh.Sections ?? []).Take(4).Select(s => s.Name + "(" + s.Parts.Length + ")"))}");
            if (lod.ReadSkinnedMeshData() is { } sm)
                Console.WriteLine($"  weights {sm.BoneWeights[0]} idx {sm.BoneIndices[0]}; sums {sm.BoneWeights.Min(w => w.X + w.Y + w.Z + w.W)}..{sm.BoneWeights.Max(w => w.X + w.Y + w.Z + w.W)}");
        }
        return 0;
    }
}
