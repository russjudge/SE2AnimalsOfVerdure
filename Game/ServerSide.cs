using Keen.VRage.Core.Game.Components;
using Keen.Game2.Simulation.GameSystems.ProjectileSystems;
using Keen.Game2.Simulation.WorldObjects.Characters;
using Keen.Game2.Simulation.WorldObjects.Characters.Damage;
using Keen.Game2.Simulation.WorldObjects.Tools;
using Keen.Game2.Simulation.WorldObjects.Tools.ToolDamage;
using Keen.VRage.Core;
using Keen.VRage.Core.Game.Data;
using Keen.VRage.Core.Game.GameSystems.Queries;
using Keen.VRage.Core.Game.Systems;
using Keen.VRage.DCS.Accessors;
using Keen.VRage.DCS.Components;
using Keen.VRage.Library.Definitions;
using Keen.VRage.Library.Mathematics;
using Keen.VRage.Library.Memory;
using Keen.VRage.Library.Utils;
using Keen.VRage.Physics;
using Keen.VRage.Physics.Character;
using Keen.VRage.Physics.Queries;
using Keen.VRage.Voxels.Components;
using Keen.VRage.Voxels.Storage.Planet;
using Keen.VRage.Water.Components;
using SE2Core;

namespace SE2AnimalsOfVerdure.Game;

/// <summary>Runs the animals on the server's own tick and gives them ground, people and the means to bite.</summary>
internal sealed class ServerSide : ISurroundings
{
    private static readonly Guid[] Verdure = [new("564479bd-a276-4d90-abe4-01e480da828a"), new("5997ac20-6dae-4587-b7d0-bf9919ca0ad8")];
    private static readonly Guid WeaponDamage = new("19b07230-a7eb-400d-aa70-1a4eea2428e5");
    private static readonly string[] ColdNames = ["snow", "ice", "frost", "frozen", "tundra", "glacier"];

    private static ServerSide? _current;

    private readonly Session _session;
    private readonly Zoo _zoo;
    private readonly PlanetTrackerSessionComponent? _planets;
    private readonly IPhysics? _physics;
    private readonly Woods _woods;
    private readonly DamageSourceDefinition? _harm;
    private readonly Dictionary<Entity, Person> _known = new();
    private readonly Dictionary<Entity, double> _grounded = new();
    private readonly Dictionary<Guid, bool> _cold = new();
    private List<Person> _people = new();
    private VoxelPlanetComponent? _planet;
    private WorldTransform _planetAt;
    private PlanetaryWaterComponent? _water;
    private Entity? _player, _watched;
    private bool _verdure, _wasNear, _stopped;
    private int _tick, _errors, _steady;
    private double _measured, _steadySpeed;
    private PlayerView? _view;
    private int _viewTick;
    private double _cost, _worst;

    private ServerSide(Session server)
    {
        _session = server;
        _woods = new Woods(server);
        _zoo = new Zoo(this, Environment.TickCount, Log.Write);
        _planets = server.SessionComponents.Components.OfType<PlanetTrackerSessionComponent>().FirstOrDefault();
        _physics = server.Get<IPhysics>();
        if (!Singleton<DefinitionManager>.Instance.TryGetDefinition(WeaponDamage, out _harm))
            Log.Write("The game's damage kind 'Weapon' is gone: animals can't hurt anyone.");
        Log.Write($"World running, planets {(_planets == null ? "NOT tracked: no animals" : "tracked")}.");
    }

    public static void Tick(Session server)
    {
        if (_current == null || !ReferenceEquals(_current._session, server))
        {
            Leave();
            _current = new ServerSide(server);
        }
        _current.Step();
    }

    public static void Leave()
    {
        if (_current == null)
            return;
        _current.Watch(null);
        _current = null;
        Board.Clear();
    }

    private void Step()
    {
        if (_stopped || _planets == null)
            return;
        try
        {
            _tick++;
            if (_tick % 30 == 1)
                FindPlanet();
            // On the death screen the client has nobody to look from for a while. The animals stay where they are.
            if (Board.Player is { } seen)
                (_view, _viewTick) = (seen, _tick);
            else if (_tick - _viewTick > 20 * 60)
                _view = null;
            if (_planet == null || _view is not { } view)
            {
                if (_zoo.Animals.Count > 0)
                {
                    _zoo.Clear();
                    Board.Animals = _zoo.Snapshot();
                }
                Board.Shots.Clear();
                Board.Gunfire.Clear();
                Board.Blasts.Clear();
                Board.Orders.Clear();
                return;
            }
            LookAround(view);
            _zoo.Tuning = Tuning.Current;
            _zoo.PlayerRun = Math.Max(Tuning.Current.PlayerRunSpeed, _measured);
            double height = 1e9;
            if (_tick % 30 == 2 && Ground(view.At, false, out var g))
            {
                height = Vector3D.Distance(view.At, g.Point);
                bool near = _verdure && height < Tuning.Current.MaxAltitude;
                if (near != _wasNear)
                    Log.Write(near ? $"Near the ground of Verdure: animals may appear. Running speed taken as {_zoo.PlayerRun:0.0} m/s." : "Away from the ground of Verdure.");
                _wasNear = near;
            }
            if (_tick % 6 == 0)
                UseTool(view);
            if (_wasNear)
                Hooks.Trees.Run(() => _woods.Tick(view.At));
            long start = System.Diagnostics.Stopwatch.GetTimestamp();
            _zoo.Step(_people, _wasNear);
            double ms = System.Diagnostics.Stopwatch.GetElapsedTime(start).TotalMilliseconds;
            (_cost, _worst) = (_cost + ms, Math.Max(_worst, ms));
            if (_tick % 3600 == 0)
            {
                if (_zoo.Animals.Count > 0)
                    Log.Write($"{_zoo.Animals.Count} animals; they take {_cost / 3600:0.00} ms of each tick, {_worst:0.0} ms at most.");
                _cost = _worst = 0;
            }
            Board.Animals = _zoo.Snapshot();
        }
        catch (Exception e)
        {
            // The feature would be switched off after a few errors; the animals stop instead, and the game goes on.
            Log.Write($"Animals stumbled: {e}");
            if (++_errors >= 10)
            {
                _stopped = true;
                _zoo.Clear();
                Board.Clear();
                Log.Write("Too many errors: no animals until the world is loaded again.");
            }
        }
    }

    private void FindPlanet()
    {
        VoxelPlanetComponent? found = null;
        if ((Board.Player ?? _view) is { } view)
            if (_planets!.TryGetClosestPlanet(view.At) is { } closest && closest.Distance < closest.Planet.Component.MaxAltimeterRadius + 2000)
                found = closest.Planet.Component;
        if (ReferenceEquals(found, _planet) && found != null)
        {
            _planetAt = found.Data.GetWorldTransform();
            return;
        }
        if (_zoo.Animals.Count > 0)
            _zoo.Clear();
        _planet = found;
        _water = null;
        _verdure = _wasNear = false;
        if (found == null)
            return;
        _planetAt = found.Data.GetWorldTransform();
        _verdure = Verdure.Contains(found.Generator.Guid) || string.Equals(found.Name, "Verdure", StringComparison.OrdinalIgnoreCase);
        double nearest = found.Radius;
        foreach (var e in _session.GetEntitiesOfType<PlanetaryWaterComponent>())
            if (e.TryGet<PlanetaryWaterComponent>() is { } water && Vector3D.Distance(water.PlanetCenter, _planetAt.Position) is var d && d < nearest)
                (_water, nearest) = (water, d);
        Log.Write($"Planet '{found.Name}' ({found.Generator.Guid}): {(_verdure ? "Verdure" : "no animals here")}{(_water == null ? "" : ", with water")}.");
    }

    // ------------------------------------------------------------------ people

    private void LookAround(PlayerView view)
    {
        if (_player?.CompositionData == null || Vector3D.Distance(_player.Data.GetWorldTransform().Position, view.At) > 60)
            _player = null;
        if (_tick % 20 == 0 || _player == null && _tick % 5 == 0)
        {
            var here = new HashSet<Entity>();
            Entity? nearest = null;
            double best = 6;
            foreach (var e in _session.GetEntitiesOfType<CharacterComponent>())
            {
                var at = e.Data.GetWorldTransform().Position;
                double d = Vector3D.Distance(at, view.At);
                if (d > 600)
                    continue;
                here.Add(e);
                if (!_known.ContainsKey(e))
                    _known[e] = new Person { Body = e, Feet = at };
                if (d < best && Living(e))
                    (nearest, best) = (e, d);
            }
            foreach (var gone in _known.Keys.Where(k => !here.Contains(k)).ToList())
            {
                _known.Remove(gone);
                _grounded.Remove(gone);
            }
            if (nearest != null && !ReferenceEquals(nearest, _player) && (_player == null || IsNewBody(best, view)))
            {
                _player = nearest;
                Watch(nearest);
            }
        }
        var people = new List<Person>(_known.Count + 1);
        foreach (var (e, p) in _known)
        {
            if (e.CompositionData == null)
                continue;
            var pose = e.Data.GetWorldTransform();
            var up = Vector3D.Normalize(pose.Position - _planetAt.Position);
            var moved = (pose.Position - p.Feet) * 60;
            p.Velocity = moved.Length() > 400 ? new Vector3D(0, 0, 0) : p.Velocity + (moved - p.Velocity) * .2;
            p.Feet = pose.Position;
            p.Middle = BoundingBoxData.TryGetWorldAABB(e.Data) is { } box ? box.Center : p.Feet + up * .9;
            p.Eyes = p.Feet + up * 1.6;
            p.Alive = Living(e);
            p.IsPlayer = ReferenceEquals(e, _player);
            if (e.Data.TryGet<CharacterPhysicsState>(out var state) && state.Supported)
                _grounded[e] = _tick;
            p.OnFoot = _grounded.TryGetValue(e, out double when) && _tick - when < 120;
            if (p.IsPlayer)
            {
                p.Look = view.Look;
                p.OnFoot &= view.OnFoot;
                Measure(p, up);
            }
            people.Add(p);
        }
        // Without a body of their own (in a vehicle, or respawning) the player is still somewhere.
        if (_player == null || !_known.ContainsKey(_player))
            people.Add(new Person { Body = this, Feet = view.At, Middle = view.At, Eyes = view.Eyes, Look = view.Look, IsPlayer = true, Alive = true, OnFoot = false });
        _people = people;
    }

    private static bool Living(Entity e) => e.TryGet<CharacterLifeComponent>()?.IsAlive != false;

    /// <summary>The player respawned near their old body: somebody living stands exactly where the player is, and the old body doesn't.</summary>
    private bool IsNewBody(double distance, PlayerView view)
    {
        double old = Vector3D.Distance(_player!.Data.GetWorldTransform().Position, view.At);
        return view.OnFoot && (distance < 2 && old > distance + 3 || distance < .5 && !Living(_player));
    }

    /// <summary>The player's real running speed is in the game's movements, not in any number, so it is watched.</summary>
    private void Measure(Person p, Vector3D up)
    {
        double speed = (p.Velocity - up * Vector3D.Dot(p.Velocity, up)).Length();
        bool steady = p.OnFoot && _grounded.TryGetValue(_player!, out double when) && _tick - when < 2 && speed is > 3 and < 13 && Math.Abs(speed - _steadySpeed) < .5;
        _steady = steady ? _steady + 1 : 0;
        if (!steady)
            _steadySpeed = speed;
        if (_steady < 90 || speed < _measured + .25)
            return;
        _measured = speed;
        _steady = 0;
        Log.Write($"The player runs {speed:0.0} m/s on foot.");
    }

    private void Watch(Entity? player)
    {
        if (ReferenceEquals(player, _watched))
            return;
        // A body the game has taken apart (the world closing, the game quitting) has dropped its listeners itself,
        // and the game takes asking it again for an error that ends in a crash report.
        if (_watched != null && Keen.VRage.DCS.Signals.EntityInternalSignalsApi.Constructed(_watched))
            CharacterHitReceiverComponent.OnDamageFromSourceSignal.Unsubscribe(_watched, OnPlayerHurt);
        _watched = player;
        if (player != null && Keen.VRage.DCS.Signals.EntityInternalSignalsApi.Constructed(player))
            CharacterHitReceiverComponent.OnDamageFromSourceSignal.Subscribe(player, OnPlayerHurt);
    }

    private static void OnPlayerHurt(Entity entity, float damageDealt, Vector3 incomingDirection, Keen.VRage.Multiplayer.Replications.FailureStrategies.NullOnReplicationFail<Entity> attacker, HitResultFlags hitResult)
    {
        Entity? who = attacker;
        if (who != null && damageDealt > 0)
            Board.PlayerAttackers.Enqueue(Holder(who));
    }

    /// <summary>The character who holds a gun, or the ship a gun is on.</summary>
    public static Entity Holder(Entity weapon) => weapon.TryGet<ToolComponent>()?.Holder ?? weapon.GetTopLevelParent() ?? weapon;

    /// <summary>Welder, grinder and drill reach the animals too, though these have no body the game's tools could find.</summary>
    private void UseTool(PlayerView view)
    {
        if (_player?.CompositionData == null || !view.OnFoot || _zoo.Animals.Count == 0 || _player.TryGet<ToolsComponent>()?.CurrentTool is not { } tool)
            return;
        if (tool.TryGet<ToolComponent>() is { IsActive: true } && tool.TryGet<ToolDamageComponent>() != null)
        {
            var up = Vector3D.Normalize(_planetAt.Position - _player.Data.GetWorldTransform().Position) * -1;
            Board.Shots.Enqueue(new Shot(_player.Data.GetWorldTransform().Position + up * 1.5, view.Look, 3, 4, 6, _player, true));
        }
    }

    // ------------------------------------------------------------------ what the animals ask for

    public Vector3D PlanetCentre => _planetAt.Position;

    public bool Ground(Vector3D at, bool kind, out GroundPoint ground)
    {
        ground = default;
        if (_planet?.Entity.CompositionData == null)
            return false;
        var local = (Vector3)WorldTransform.TransformInv(at, _planetAt);
        if (!_planet.QuerySurfacePosition(local, out SampledPlanetPosition p))
            return false;
        var point = WorldTransform.Transform((Vector3D)p.SurfacePosition, in _planetAt);
        bool cold = false, wet = false;
        if (kind)
        {
            p.MoveToSurface();
            var material = _planet.QueryVoxelMaterial(in p);
            if (material != null && !_cold.TryGetValue(material.Guid, out cold))
            {
                _cold[material.Guid] = cold = ColdNames.Any(n => material.Name.ToString().Contains(n, StringComparison.OrdinalIgnoreCase));
                Log.Write($"Ground '{material.Name}': {(cold ? "arctic" : "not arctic")}.");
            }
            wet = _water?.Entity.CompositionData != null && Vector3D.Distance(point, _water.PlanetCenter) < _water.OceanLevelRadius + .1;
        }
        // The game's own slope (p.Normal) is relative to the face of the cube its maps are on. Heights can't be misread.
        var normal = Slope(local, p.SurfacePosition);
        ground = new GroundPoint(point, Vector3.Transform(normal, _planetAt.Orientation), cold, wet);
        return true;
    }

    /// <summary>The slope from the heights of two places a metre away.</summary>
    private Vector3 Slope(Vector3 local, Vector3 here)
    {
        var up = Vector3.Normalize(local);
        var x = Vector3.Normalize(Vector3.Cross(up, MathF.Abs(up.Y) < .9f ? Vector3.Up : Vector3.Right));
        var z = Vector3.Cross(x, up);
        if (!_planet!.QuerySurfacePosition(here + x, out SampledPlanetPosition a) || !_planet.QuerySurfacePosition(here + z, out SampledPlanetPosition b))
            return up;
        var n = Vector3.Normalize(Vector3.Cross(a.SurfacePosition - here, b.SurfacePosition - here));
        return Vector3.Dot(n, up) < 0 ? -n : n;
    }

    public Vector3D? Floor(Vector3D from, Vector3 down, double length)
    {
        Vector3D? floor = Ray(from, down, length) is { } hit && !IsPerson(hit) ? hit.Position : null;
        double far = floor is { } f ? Vector3D.Distance(f, from) : length;
        return Tree(from, down, far) is { } tree ? from + (Vector3D)down * tree.Far : floor;
    }

    public (double Far, Vector3 Normal)? Wall(Vector3D from, Vector3 way, double length)
    {
        (double Far, Vector3 Normal)? wall = Ray(from, way, length) is { } hit && !IsPerson(hit) ? (Vector3D.Distance(hit.Position, from), hit.Normal) : null;
        // Over a long distance this is about what can be seen: single trees don't matter.
        return length > 25 ? wall : Tree(from, way, wall?.Far ?? length) ?? wall;
    }

    private (double Far, Vector3 Normal)? Tree(Vector3D from, Vector3 way, double length)
    {
        (double, Vector3)? tree = null;
        Hooks.Trees.Run(() => tree = _woods.Cast(from, way, length));
        return tree;
    }

    private SweepQueryHit? Ray(Vector3D from, Vector3 way, double length)
    {
        if (_physics == null)
            return null;
        using Buffer<SweepQueryHit, Inline4<SweepQueryHit>> hits = default;
        var ray = new RayCastArgs(in from, way * (float)length);
        _physics.CastRay(hits, in ray, CollisionPreset.Closest);
        return hits.Count == 0 ? null : hits[0];
    }

    private bool IsPerson(in SweepQueryHit hit) => Entity.TryGetFromDataEntity(new DEntityContext(_session.Scene, hit.Body)) is { } e && e.TryGet<CharacterComponent>() != null;

    public void Hurt(Person who, double damage, Vector3D at, Vector3 way)
    {
        if (_harm != null && who.Body is Entity { CompositionData: not null } e)
            e.TryGet<CharacterHitReceiverComponent>()?.ReceiveToolDamage((float)damage, _harm, at, way, 0, null);
    }
}
