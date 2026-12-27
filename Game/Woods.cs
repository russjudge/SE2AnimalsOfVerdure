using Keen.VRage.Core;
using Keen.VRage.Core.Game.Data;
using Keen.VRage.Core.Game.GameSystems.Queries;
using Keen.VRage.Core.Game.Systems;
using Keen.VRage.DCS.Accessors;
using Keen.VRage.DCS.Components;
using Keen.VRage.Game.Models;
using Keen.VRage.Library.Mathematics;
using Keen.VRage.Library.Memory;
using Keen.VRage.Physics;
using Keen.VRage.Physics.Colliders;
using Keen.VRage.Physics.Queries;
using Keen.VRage.Voxels.Components.Flora;
using Keen.VRage.Voxels.Storage.Planet.PlanetEnvironment;
using Keen.VRage.Voxels.Utilities;
using Keen.VRage.Voxels.Definitions.Flora;
using SE2Core;
using System.Reflection;

namespace SE2AnimalsOfVerdure.Game;

/// <summary>
/// Where the trees and rocks are. The game makes them solid only within some 16 m of a moving body, so its rays don't find
/// them where the animals are. It does know them all: this reads its list and tests rays against each one's own solid shape.
/// Server's tick only.
/// </summary>
internal sealed class Woods(Session session)
{
    private const double Cell = 8, Reach = 130;
    private const int PerTick = 400;

    private readonly record struct Thing(WorldTransform Pose, IPhysicsCollider Shape, float Scale, Vector3D Middle, double Radius, short Index);

    private sealed class Sector(Entity entity, LogicalFloraSectorObjectBuilder list)
    {
        public readonly Entity Entity = entity;
        public readonly LogicalFloraSectorObjectBuilder List = list;
        public readonly List<Thing> Things = new();
        public readonly Dictionary<(int, int, int), List<int>> Cells = new();
        public Vector3D Origin;
        public int Read;
        public bool Done;
        /// <summary>The game frees the list before it removes the entity; reading it after that would crash.</summary>
        public bool Alive => Entity.CompositionData != null && !_freed!(List);
    }

    // Internal to the game, so read by name.
    private static FieldInfo? _kinds;
    private static Func<LogicalFloraSectorObjectBuilder, bool>? _freed;

    public static void Declare(Feature f)
    {
        _kinds = f.NeedField(typeof(PlanetFloraComponent), "FloraItemDefinitionPostProcessor");
        _freed = f.NeedProperty(typeof(LogicalFloraSectorObjectBuilder), "Disposed")?.GetGetMethod(true)?.CreateDelegate<Func<LogicalFloraSectorObjectBuilder, bool>>();
    }

    private readonly Dictionary<Entity, Sector> _sectors = new();
    private readonly List<Entity> _gone = new();
    private int _tick;
    private bool _said;

    public void Tick(Vector3D player)
    {
        if (_tick++ % 30 == 0)
        {
            foreach (var (e, s) in _sectors)
                if (!s.Alive)
                    _gone.Add(e);
            foreach (var e in _gone)
                _sectors.Remove(e);
            _gone.Clear();
            foreach (var e in session.GetEntitiesOfType<PlanetFloraSectorPhysicsComponent>())
                if (!_sectors.ContainsKey(e) && e.TryGet<PlanetFloraSectorPhysicsComponent>()?.Builder is { } list && !_freed!(list) && !list.WorldBounds.IsEmptyOrInvalid() && list.WorldBounds.Distance(player) < Reach)
                    _sectors[e] = new Sector(e, list) { Origin = e.Data.GetWorldTransform().Position };
        }
        foreach (var s in _sectors.Values)
            if (!s.Done && s.Alive)
            {
                Load(s);
                break;
            }
    }

    /// <summary>Some of a sector's list each tick.</summary>
    private void Load(Sector s)
    {
        var all = s.List.Instances;
        var planet = s.List.Flora.Entity.Data.GetWorldTransform();
        var kinds = (FloraItemDefinitionPostProcessor)_kinds!.GetValue(s.List.Flora)!;
        int end = Math.Min(all.Count, s.Read + PerTick);
        for (; s.Read < end; s.Read++)
        {
            var i = all[s.Read];
            var kind = kinds.GetDefinitionForIndex(i.DefinitionIndex);
            if (!kind.HasCollider || s.List.RemovedInstances.Contains(i.Index))
                continue;
            var shape = kind.GetModelDefinition().GetNonBreakableCollider(useBreakableIfNotFound: true);
            if (shape == null)
                continue;
            var at = WorldTransform.Transform((Vector3D)i.Transform.Position, planet);
            // Some lean with the ground; the orientation has that in old and new planets alike.
            var pose = FloraHelper.ComputeWorldTransform(at, FloraHelper.GetInstanceUpNormal(in i, useVs41: true), i.Angle);
            var box = shape.GetBoundingBox(pose.Orientation);
            var thing = new Thing(pose, shape, i.Scale, at + (Vector3D)(box.Center * i.Scale), box.Size.Length() * .5 * i.Scale, i.Index);
            int n = s.Things.Count;
            s.Things.Add(thing);
            Vector3D low = at + (Vector3D)(box.Min * i.Scale) - s.Origin, high = at + (Vector3D)(box.Max * i.Scale) - s.Origin;
            for (int x = At(low.X); x <= At(high.X); x++)
                for (int y = At(low.Y); y <= At(high.Y); y++)
                    for (int z = At(low.Z); z <= At(high.Z); z++)
                    {
                        if (!s.Cells.TryGetValue((x, y, z), out var cell))
                            s.Cells[(x, y, z)] = cell = new List<int>();
                        cell.Add(n);
                    }
        }
        s.Done = s.Read >= all.Count;
        if (s.Done && !_said && s.Things.Count > 0)
        {
            _said = true;
            Log.Write($"Trees and rocks known: {s.Things.Count} solid ones of {all.Count} plants in the first sector.");
        }
    }

    private static int At(double metres) => (int)Math.Floor(metres / Cell);

    /// <summary>The first tree or rock on a short way: how far, and which way its surface faces.</summary>
    public (double Far, Vector3 Normal)? Cast(Vector3D from, Vector3 way, double length)
    {
        (double Far, Vector3 Normal)? best = null;
        var to = from + (Vector3D)way * length;
        foreach (var s in _sectors.Values)
        {
            if (s.Things.Count == 0 || !s.Alive)
                continue;
            Vector3D a = from - s.Origin, b = to - s.Origin;
            for (int x = At(Math.Min(a.X, b.X)); x <= At(Math.Max(a.X, b.X)); x++)
                for (int y = At(Math.Min(a.Y, b.Y)); y <= At(Math.Max(a.Y, b.Y)); y++)
                    for (int z = At(Math.Min(a.Z, b.Z)); z <= At(Math.Max(a.Z, b.Z)); z++)
                        if (s.Cells.TryGetValue((x, y, z), out var cell))
                            foreach (int i in cell)
                                if (Hit(s, s.Things[i], from, way, best?.Far ?? length) is { } hit)
                                    best = hit;
        }
        return best;
    }

    private static (double, Vector3)? Hit(Sector s, in Thing t, Vector3D from, Vector3 way, double length)
    {
        var off = t.Middle - from;
        double along = Math.Clamp(Vector3D.Dot(off, (Vector3D)way), 0, length);
        if ((off - (Vector3D)way * along).Length() > t.Radius || s.List.RemovedInstances.Contains(t.Index))
            return null;
        // Into the thing's own space, where it is as large as its model.
        var start = WorldTransform.TransformInv(from, t.Pose) / t.Scale;
        var back = new Quaternion(-t.Pose.Orientation.X, -t.Pose.Orientation.Y, -t.Pose.Orientation.Z, t.Pose.Orientation.W);
        var direction = Vector3.Transform(way, back) * (float)(length / t.Scale);
        using Buffer<ColliderSweepQueryHit, Inline4<ColliderSweepQueryHit>> hits = default;
        t.Shape.CastRay(hits, new RayCastArgs(in start, in direction), Quaternion.Identity, CollisionPreset.Closest);
        if (hits.Count == 0)
            return null;
        double far = hits[0].Fraction * length;
        return far > length ? null : (far, Vector3.Transform(hits[0].Normal, t.Pose.Orientation));
    }
}
