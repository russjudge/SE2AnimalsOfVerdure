using Keen.VRage.Library.Utils;
using Keen.VRage.Library.Definitions;
using Keen.VRage.Core;
using Keen.VRage.Library.Filesystem;
using Keen.VRage.Library.Mathematics;
using Keen.VRage.Library.Memory;
using Keen.VRage.Render.Contracts;
using Keen.VRage.Render.Data;
using Keen.VRage.Render.EngineComponents;

namespace SE2AnimalsOfVerdure.Game;

/// <summary>Blood: one model with a bone for each of its 40 drops and 10 splats, so that every drop flies by itself.</summary>
internal static class BloodView
{
    private const int Drops = 40, Splats = 10, Most = 14;
    private const float Lasts = 16;

    private sealed class Burst
    {
        public RootEntity Root;
        public ModelEntity Model;
        public float Age;
        public readonly Vector3[] At = new Vector3[Drops], Speed = new Vector3[Drops], Spot = new Vector3[Splats];
        public readonly float[] Size = new float[Drops], SpotSize = new float[Splats], Grown = new float[Splats];
        public readonly bool[] Down = new bool[Drops];
        public int Spots;
        public bool Still;
    }

    private static readonly List<Burst> Bursts = new();
    private static readonly Random Chance = new();
    private static float Rnd(float a, float b) => a + (b - a) * (float)Chance.NextDouble();

    public static void Add(in Event e)
    {
        if (Bursts.Count >= Most)
        {
            Remove(Bursts[0]);
            Bursts.RemoveAt(0);
        }
        bool big = e.What == Happening.BigBlood;
        var up = e.Up.Length() < .5f ? Vector3.Up : Vector3.Normalize(e.Up);
        var side = Vector3.Cross(up, MathF.Abs(up.Y) < .9f ? Vector3.Up : Vector3.Right);
        side = Vector3.Normalize(side);
        var turn = Rig.Facing(side, up);
        float high = (float)Math.Clamp(e.AboveGround, .02, 30);
        var pose = new WorldTransform(e.At - (Vector3D)up * high, turn);
        var contracts = RenderEngineComponent.Instance.RenderContracts;
        Guid model = Content.Model("Blood");
        var b = new Burst { Root = contracts.CreateRootEntity("Blood", in pose) };
        b.Model = contracts.CreateModelEntity("Blood", new ResourceHandle(in model), RelativeTransform.Identity, b.Root, RenderFlags.Visible);
        // The way the blow went, in the burst's own space.
        var back = new Quaternion(-turn.X, -turn.Y, -turn.Z, turn.W);
        var way = Rig.Turn(back, e.Way);
        for (int i = 0; i < Drops; i++)
        {
            b.At[i] = new Vector3(Rnd(-.05f, .05f), high + Rnd(-.05f, .05f), Rnd(-.05f, .05f));
            var spray = new Vector3(Rnd(-1, 1), Rnd(-.4f, 1.3f), Rnd(-1, 1));
            b.Speed[i] = way * Rnd(.4f, big ? 3.4f : 2.6f) + spray * Rnd(.5f, big ? 2.6f : 1.9f);
            b.Size[i] = (big ? 1.35f : 1) * (Chance.NextDouble() < .2 ? Rnd(1.1f, 1.8f) : Rnd(.3f, .9f));
        }
        Bursts.Add(b);
        Show(b);
    }

    public static void Tick(float dt)
    {
        for (int i = Bursts.Count - 1; i >= 0; i--)
        {
            var b = Bursts[i];
            b.Age += dt;
            if (b.Age > Lasts)
            {
                Remove(b);
                Bursts.RemoveAt(i);
                continue;
            }
            bool still = true;
            for (int d = 0; d < Drops; d++)
            {
                if (b.Down[d])
                    continue;
                still = false;
                b.Speed[d] += new Vector3(0, -9.8f, 0) * dt;
                b.At[d] += b.Speed[d] * dt;
                if (b.At[d].Y > .01f)
                    continue;
                b.Down[d] = true;
                if (b.Spots < Splats && Chance.NextDouble() < .55)
                {
                    b.Spot[b.Spots] = new Vector3(b.At[d].X, .012f + b.Spots * .001f, b.At[d].Z);
                    b.SpotSize[b.Spots++] = b.Size[d] * Rnd(.7f, 1.5f);
                }
            }
            for (int s = 0; s < b.Spots; s++)
                if (b.Grown[s] < 1)
                    (b.Grown[s], still) = (Math.Min(1, b.Grown[s] + dt * 5), false);
            if (still && b.Still && b.Age < Lasts - 2)
                continue;
            b.Still = still;
            Show(b);
        }
    }

    private static void Show(Burst b)
    {
        var bones = Keen.VRage.Library.Memory.Buffer.CreateCleared<Matrix>(1 + Drops + Splats, Allocator.Pool);
        bones[0] = Matrix.Identity;
        float fade = Math.Clamp((Lasts - b.Age) / 2, .001f, 1);
        for (int i = 0; i < Drops; i++)
        {
            float size = b.Down[i] ? .001f : b.Size[i];
            // A drop is drawn out along its flight.
            float speed = b.Speed[i].Length(), longer = b.Down[i] ? 1 : 1 + Math.Min(speed * .35f, 2.2f);
            var along = speed < .1f ? Vector3.Up : b.Speed[i] / speed;
            var m = Matrix.CreateScale(new Vector3(size, size * longer, size)) * Matrix.CreateFromQuaternion(Rise(along));
            m.Translation = b.At[i];
            bones[1 + i] = m;
        }
        for (int i = 0; i < Splats; i++)
        {
            float size = i < b.Spots ? Math.Max(.001f, b.SpotSize[i] * MathF.Sqrt(b.Grown[i]) * fade) : .001f;
            var m = Matrix.CreateScale(new Vector3(size, 1, size));
            m.Translation = i < b.Spots ? b.Spot[i] : Vector3.Zero;
            bones[1 + Drops + i] = m;
        }
        b.Model.SetBoneTransformations(bones);
    }

    /// <summary>The shortest turn from straight up to this direction.</summary>
    private static Quaternion Rise(Vector3 d) => d.Y < -.999f ? new Quaternion(1, 0, 0, 0) : Quaternion.Normalize(new Quaternion(d.Z, 0, -d.X, 1 + d.Y));

    private static void Remove(Burst b)
    {
        if (b.Model.IsValid)
            b.Model.Dispose();
        if (b.Root.IsValid)
            b.Root.Dispose();
    }

    public static void Leave()
    {
        foreach (var b in Bursts)
            Remove(b);
        Bursts.Clear();
    }
}
