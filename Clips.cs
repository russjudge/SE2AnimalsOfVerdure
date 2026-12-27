using System.Text;
using Keen.VRage.Library.Mathematics;

namespace SE2AnimalsOfVerdure;

/// <summary>An animal's bones and movements, as written by Art\kit.py: every frame a turn of each bone about its own joint.</summary>
public sealed class Rig
{
    public sealed record Clip(string Name, int Frames, bool Loops, float Fps, float Speed, Vector3[] Shift, Quaternion[] Turns)
    {
        public float Seconds => (Frames - 1) / Fps;
    }

    public required string[] Bones { get; init; }
    public required int[] Parents { get; init; }
    public required Vector3[] Heads { get; init; }
    public Dictionary<string, Clip> Clips { get; } = new();
    public int Head { get; private set; } = -1;
    public int Neck { get; private set; } = -1;

    public static Rig Read(string file)
    {
        using var f = new BinaryReader(File.OpenRead(file));
        int bones = f.ReadInt32(), clips = f.ReadInt32();
        if (bones is < 1 or > 255 || clips is < 1 or > 100)
            throw new InvalidDataException($"{Path.GetFileName(file)} is not an animation file.");
        string Text() => Encoding.UTF8.GetString(f.ReadBytes(f.ReadInt32()));
        Vector3 Vector() => new(f.ReadSingle(), f.ReadSingle(), f.ReadSingle());
        var rig = new Rig { Bones = new string[bones], Parents = new int[bones], Heads = new Vector3[bones] };
        for (int i = 0; i < bones; i++)
        {
            rig.Bones[i] = Text();
            rig.Parents[i] = f.ReadInt32();
            rig.Heads[i] = Vector();
        }
        rig.Head = Array.IndexOf(rig.Bones, "head");
        rig.Neck = Array.IndexOf(rig.Bones, "neck");
        for (int c = 0; c < clips; c++)
        {
            var name = Text();
            int frames = f.ReadInt32();
            bool loops = f.ReadInt32() != 0;
            float fps = f.ReadSingle(), speed = f.ReadSingle();
            var shift = new Vector3[frames];
            var turns = new Quaternion[frames * bones];
            for (int i = 0; i < frames; i++)
            {
                shift[i] = Vector();
                for (int b = 0; b < bones; b++)
                    turns[i * bones + b] = new Quaternion(f.ReadSingle(), f.ReadSingle(), f.ReadSingle(), f.ReadSingle());
            }
            rig.Clips[name] = new Clip(name, frames, loops, fps, speed, shift, turns);
        }
        return rig;
    }

    /// <summary>The clip, or the nearest thing this animal has.</summary>
    public Clip Get(string name) => Clips.TryGetValue(name, out var c) ? c : Clips["idle"];

    /// <summary>The local pose at a time in seconds, mixed into the one already there (weight 1 replaces it).</summary>
    public void Sample(Clip clip, float seconds, float weight, Quaternion[] turns, ref Vector3 shift)
    {
        float at = seconds * clip.Fps;
        int last = clip.Frames - 1;
        if (last < 1)
            at = 0;
        else if (clip.Loops)
            at = (at % last + last) % last;
        else
            at = Math.Clamp(at, 0, last);
        int a = (int)at, b = Math.Min(a + 1, last);
        float k = at - a;
        int n = Bones.Length;
        for (int i = 0; i < n; i++)
        {
            var q = Mix(clip.Turns[a * n + i], clip.Turns[b * n + i], k);
            turns[i] = weight >= 1 ? q : Mix(turns[i], q, weight);
        }
        var s = clip.Shift[a] + (clip.Shift[b] - clip.Shift[a]) * k;
        shift = weight >= 1 ? s : shift + (s - shift) * weight;
    }

    /// <summary>Every bone's place and turn in the animal's own space.</summary>
    public void Solve(Quaternion[] turns, Vector3 shift, Vector3[] places, Quaternion[] whole)
    {
        for (int i = 0; i < Bones.Length; i++)
        {
            int p = Parents[i];
            whole[i] = p < 0 ? turns[i] : Times(whole[p], turns[i]);
            places[i] = p < 0 ? Heads[i] + shift : places[p] + Turn(whole[p], Heads[i] - Heads[p]);
        }
    }

    /// <summary>First b, then a.</summary>
    public static Quaternion Times(Quaternion a, Quaternion b) => new(
        a.W * b.X + a.X * b.W + a.Y * b.Z - a.Z * b.Y,
        a.W * b.Y - a.X * b.Z + a.Y * b.W + a.Z * b.X,
        a.W * b.Z + a.X * b.Y - a.Y * b.X + a.Z * b.W,
        a.W * b.W - a.X * b.X - a.Y * b.Y - a.Z * b.Z);

    public static Vector3 Turn(Quaternion q, Vector3 v)
    {
        var u = new Vector3(q.X, q.Y, q.Z);
        var t = Vector3.Cross(u, v) * 2;
        return v + t * q.W + Vector3.Cross(u, t);
    }

    /// <summary>Forward is -z, up is y.</summary>
    public static Quaternion Facing(Vector3 forward, Vector3 up)
    {
        var x = Vector3.Cross(forward, up);
        if (x.Length() < 1e-3f)
            x = Vector3.Cross(MathF.Abs(up.X) < .9f ? Vector3.Right : Vector3.Up, up);
        x = Vector3.Normalize(x);
        var y = Vector3.Normalize(up);
        var z = Vector3.Cross(x, y);
        float t = x.X + y.Y + z.Z;
        Quaternion q;
        if (t > 0)
        {
            float s = MathF.Sqrt(t + 1) * 2;
            q = new Quaternion((y.Z - z.Y) / s, (z.X - x.Z) / s, (x.Y - y.X) / s, s / 4);
        }
        else if (x.X > y.Y && x.X > z.Z)
        {
            float s = MathF.Sqrt(1 + x.X - y.Y - z.Z) * 2;
            q = new Quaternion(s / 4, (y.X + x.Y) / s, (z.X + x.Z) / s, (y.Z - z.Y) / s);
        }
        else if (y.Y > z.Z)
        {
            float s = MathF.Sqrt(1 + y.Y - x.X - z.Z) * 2;
            q = new Quaternion((y.X + x.Y) / s, s / 4, (z.Y + y.Z) / s, (z.X - x.Z) / s);
        }
        else
        {
            float s = MathF.Sqrt(1 + z.Z - x.X - y.Y) * 2;
            q = new Quaternion((z.X + x.Z) / s, (z.Y + y.Z) / s, s / 4, (x.Y - y.X) / s);
        }
        return Quaternion.Normalize(q);
    }

    private static Quaternion Mix(Quaternion a, Quaternion b, float k)
    {
        float s = a.X * b.X + a.Y * b.Y + a.Z * b.Z + a.W * b.W < 0 ? -k : k, r = 1 - k;
        float x = a.X * r + b.X * s, y = a.Y * r + b.Y * s, z = a.Z * r + b.Z * s, w = a.W * r + b.W * s;
        float l = MathF.Sqrt(x * x + y * y + z * z + w * w);
        return l < 1e-6f ? a : new Quaternion(x / l, y / l, z / l, w / l);
    }
}
