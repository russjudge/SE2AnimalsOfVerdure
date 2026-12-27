using Keen.VRage.Library.Mathematics;

namespace SE2AnimalsOfVerdure;

/// <summary>
/// All living animals near the player and what they do: 60 steps a second on the server's thread. It knows nothing of
/// the game but what <see cref="ISurroundings"/> tells it, so it also runs in a test without the game.
/// The walking and herds are here; Zoo.Hunters.cs has the predators, Zoo.Simiwisp.cs the flying one, Zoo.Arrivals.cs who appears when.
/// </summary>
public sealed partial class Zoo(ISurroundings world, int seed, Action<string> log)
{
    public const double Dt = 1 / 60.0;
    private const double MaxSlope = .64; // cosine

    private readonly Random _random = new(seed);
    private readonly List<Animal> _animals = new();
    private readonly List<Group> _groups = new();
    private IReadOnlyList<Person> _people = [];
    private Person? _player;
    private int _nextId = 1;
    private long _tick;

    public double Now { get; private set; }
    public IReadOnlyList<Animal> Animals => _animals;
    public Tuning Tuning { get; set; } = new();
    /// <summary>The fastest the player has been seen running, or the tuned guess if that is more.</summary>
    public double PlayerRun { get; set; } = 6.5;

    private double Rnd(double a, double b) => a + (b - a) * _random.NextDouble();
    private bool Chance(double p) => _random.NextDouble() < p;

    public void Clear()
    {
        _animals.Clear();
        _groups.Clear();
    }

    /// <param name="roam">False: nobody new appears (the player is not near Verdure's ground).</param>
    public void Step(IReadOnlyList<Person> people, bool roam)
    {
        Now += Dt;
        _tick++;
        _people = people;
        _player = null;
        foreach (var p in people)
            if (p.IsPlayer)
                _player = p;
        ReadOrders();
        if (roam && Tuning.Animals)
            Arrivals();
        ReadShots();
        ReadAttackers();
        foreach (var g in _groups)
            if (g.Kind is Species.Lupraxi or Species.Tigrathul)
                Lead(g);
            else if (g.Kind != Species.Simiwisp)
                Graze(g);
        foreach (var a in _animals)
        {
            a.Tick++;
            if (!a.Alive)
            {
                a.Speed = 0;
                if (a.Airborne || a.Height > 0)
                    Fall(a);
                continue;
            }
            if (a.Kind == Species.Simiwisp)
                Fly(a);
            else if (a.Traits.Predator)
                Prowl(a);
            else
                Browse(a);
            Voice(a);
        }
        if (_tick % 3 == 0)
            KeepApart();
        Leave();
    }

    public IReadOnlyList<Shown> Snapshot()
    {
        var list = new Shown[_animals.Count];
        for (int i = 0; i < list.Length; i++)
        {
            var a = _animals[i];
            string clip = !a.Alive ? "death" : Now < a.ClipEnds ? a.Clip : a.Act == Act.Graze && a.Speed < .1 ? a.Pose : "";
            bool curious = a.Alive && (a.Kind == Species.Simiwisp || a.Speed < .1) && _player is { } p && Distance(p.Eyes, a.At) < 14;
            list[i] = new Shown(a.Id, a.Kind, a.At, Lean(a), (Vector3)a.Facing, a.Speed, a.Airborne, !a.Alive, clip, a.ClipCount, a.Act == Act.Stalk && a.Speed < 2.4, curious ? _player!.Eyes : null);
        }
        return list;
    }

    // ------------------------------------------------------------------ geometry

    private static double Distance(Vector3D a, Vector3D b) => (a - b).Length();
    private Vector3D UpAt(Vector3D at) => Vector3D.Normalize(at - world.PlanetCentre);
    private static Vector3D Level(Vector3D v, Vector3D up) => v - up * Vector3D.Dot(v, up);

    /// <summary>Level and length 1, or the other one if there is no direction in it.</summary>
    private static Vector3D Direction(Vector3D v, Vector3D up, Vector3D otherwise)
    {
        v = Level(v, up);
        double l = v.Length();
        return l < 1e-3 ? otherwise : v / l;
    }

    private static Vector3D Turned(Vector3D level, Vector3D up, double angle) => level * Math.Cos(angle) + Vector3D.Cross(up, level) * Math.Sin(angle);
    private Vector3D AnyWay(Vector3D up)
    {
        var side = Math.Abs(up.Y) < .9 ? new Vector3D(0, 1, 0) : new Vector3D(1, 0, 0);
        return Turned(Vector3D.Normalize(Vector3D.Cross(up, side)), up, Rnd(0, Math.PI * 2));
    }

    /// <summary>Signed, about up.</summary>
    private static double Angle(Vector3D from, Vector3D to, Vector3D up) => Math.Atan2(Vector3D.Dot(Vector3D.Cross(from, to), up), Vector3D.Dot(from, to));

    // ------------------------------------------------------------------ walking

    /// <summary>One step towards a direction at a speed, around what is in the way, on the ground.</summary>
    /// <param name="left">How far there is to go: what lies beyond is not in the way.</param>
    private void Move(Animal a, Vector3D way, double speed, double left = double.MaxValue)
    {
        a.Up = UpAt(a.At);
        a.Facing = Direction(a.Facing, a.Up, AnyWay(a.Up));
        bool near = _player != null && Distance(_player.Feet, a.At) < 90;
        if (speed > .05 && (a.Tick + a.Id) % (speed > 3 ? 8 : 24) == 0)
        {
            var look = Now < a.Detour ? a.Facing : Direction(way, a.Up, a.Facing);
            if (InTheWay(a, look, near, left))
            {
                if (Now > a.Detour + 1.5)
                {
                    a.Side = InTheWay(a, Turned(look, a.Up, 1.1), near, left) ? -1 : 1;
                    a.StuckSince = Now;
                }
                else if (Now > a.StuckSince + 4)
                {
                    a.Side = -a.Side;
                    a.StuckSince = Now;
                }
                a.Detour = Now + .9;
            }
        }
        var want = Direction(way, a.Up, a.Facing);
        if (Now < a.Detour)
            want = Turned(want, a.Up, a.Side * (Now > a.StuckSince + 2 ? 2.2 : 1.25));
        double off = Angle(a.Facing, want, a.Up), turn = (speed > 3 ? 4.5 : 2.2) * Dt;
        a.Facing = Turned(a.Facing, a.Up, Math.Clamp(off, -turn, turn));
        if (Math.Abs(off) > 1.2)
            speed *= .45;
        double change = (speed > a.Speed ? 9 : 14) * Dt * (a.Kind == Species.Gazelith ? 2 : 1);
        a.Speed += Math.Clamp(speed - a.Speed, -change, change);
        var before = a.At;
        var step = a.Facing * (a.Speed * Dt);
        if (near && a.Speed > .05)
            step = PastWalls(a, step);
        a.At += step;
        if (!Stand(a, near))
        {
            a.At = before; // a step too high
            a.Speed *= .5;
            Aside(a);
            // Trees and rocks turn solid when the player comes near, also around an animal. It may walk out again.
            if (++a.Stuck > 40)
                (a.Stuck, a.Through) = (0, Now + 1.5);
        }
        else if (a.Stuck > 0)
            a.Stuck--;
    }

    private void Aside(Animal a)
    {
        if (Now > a.Detour)
            (a.Side, a.StuckSince) = (Chance(.5) ? 1 : -1, Now);
        a.Detour = Now + .8;
    }

    /// <summary>Its body doesn't go into anything solid: it stops short of it and slides along.</summary>
    private Vector3D PastWalls(Animal a, Vector3D step)
    {
        double length = step.Length();
        if (length < 1e-6)
            return step;
        var way = step / length;
        double front = Math.Max(a.Traits.HalfLength, a.Traits.HeadForward) + a.Traits.Girth * .5, room = front + .1;
        // The middle always, and in turn one flank or the height of the knees.
        var side = Vector3D.Cross(way, a.Up) * (a.Traits.Girth * .9);
        double high = Math.Max(a.Traits.Height, .3);
        for (int i = 0; i < (a.Speed > 7 ? 4 : 2); i++)
        {
            var from = a.At + a.Up * high + (i == 0 ? new Vector3D(0, 0, 0) : ((a.Tick + i) % 3) switch { 0 => side, 1 => -side, _ => a.Up * (Math.Max(high * .5, .25) - high) });
            if (world.Wall(from, (Vector3)way, room + length) is not { } wall)
                continue;
            var n = Level((Vector3D)wall.Normal, a.Up);
            // A slope can be walked on; its feet deal with it.
            if (n.Length() < .75)
                continue;
            n = Vector3D.Normalize(n);
            if (Vector3D.Dot(n, way) > 0)
                n = -n;
            double into = -Vector3D.Dot(step, n), left = Math.Max(0, (wall.Far - room) * -Vector3D.Dot(way, n));
            if (into > left)
                step += n * (into - left);
            if (wall.Far < room - .02)
                step += n * Math.Min(room - wall.Far, .04); // it stands too close already
            Aside(a);
        }
        // Sliding along one thing must not take it into the next.
        double slid = step.Length();
        if (slid > 1e-4 && Vector3D.Dot(step / slid, way) < .97 && world.Wall(a.At + a.Up * high, (Vector3)(step / slid), slid + a.Traits.Girth + .1) != null)
        {
            step = new Vector3D(0, 0, 0);
            a.Speed *= .6;
        }
        // In a turn the hindquarters swing out: they are pushed off what they would swing into.
        double back = a.Traits.HalfLength;
        if (back > .3 && world.Wall(a.At + a.Up * high, (Vector3)(-a.Facing), back) is { } behind && Level((Vector3D)behind.Normal, a.Up) is var off && off.Length() > .75)
            step += Vector3D.Normalize(off) * Math.Min(back - behind.Far + .05, .08);
        return step;
    }

    private bool InTheWay(Animal a, Vector3D way, bool near, double left)
    {
        double ahead = Math.Min(1.5 + a.Traits.HeadForward + a.Speed * .55, left);
        if (ahead < .3)
            return false;
        if (!world.Ground(a.At + way * ahead, true, out var g))
            return true;
        if (g.Water || g.Arctic != a.Arctic && a.Kind != Species.Simiwisp || Vector3.Dot(g.Normal, (Vector3)a.Up) < MaxSlope)
            return true;
        return near && world.Wall(a.At + a.Up * Math.Max(a.Traits.Height, .45), (Vector3)Direction(g.Point - a.At, new Vector3D(0, 0, 0), way), ahead) is { } wall
            && Level((Vector3D)wall.Normal, a.Up).Length() > .75;
    }

    /// <summary>Puts the feet on the ground. False if that would be a climb.</summary>
    private bool Stand(Animal a, bool near)
    {
        if (Distance(a.At, a.GroundAt) > .35 + a.Speed * .04 || (a.Tick + a.Id) % 40 == 0)
        {
            if (!world.Ground(a.At, false, out var g))
                return false;
            if (!near && a.Tick > 5 && Vector3D.Dot(g.Point - a.At, a.Up) > 1.1 + a.Speed * .06)
                return false;
            a.GroundAt = g.Point;
            a.Slope = Vector3.Normalize(a.Slope + (g.Normal - a.Slope) * .5f);
            if (Vector3.Dot(a.Slope, (Vector3)a.Up) < .4f)
                a.Slope = (Vector3)a.Up;
        }
        // Between looks the planet is taken to be flat with its slope.
        Vector3D n = (Vector3D)a.Slope;
        double steep = Vector3D.Dot(n, a.Up), height = Vector3D.Dot(a.At - a.GroundAt, n) / Math.Max(steep, .4);
        a.Height = 0;
        if (near)
        {
            // What is really there to stand on: dug ground, rocks and floors aren't in the planet's own shape.
            if (Now < a.Through)
                a.Before = a.Behind = null;
            else if (Distance(a.At, a.SolidAt) > .04 || (a.Tick + a.Id) % 20 == 0)
            {
                var top = a.At + a.Up * (Math.Max(-height, 0) + 1.3);
                double down = 4.3 + Math.Max(-height, 0);
                if (world.Floor(top, -(Vector3)a.Up, down) is { } floor)
                {
                    double rise = Vector3D.Dot(floor - a.At, a.Up);
                    // Higher than the planet's ground here, so an object, and too high to step onto.
                    if (rise > .75 && rise > -height + .3 && a.Tick > 5)
                        return false;
                    a.At += a.Up * (Math.Abs(rise) > 2 ? rise : rise > 0 ? rise * .5 : rise * .3);
                    a.SolidAt = a.At;
                    a.NoFloor = false;
                    double half = Math.Max(a.Traits.HalfLength, .15);
                    bool front = (a.Tick & 1) == 0;
                    double? end = world.Floor(a.At + a.Facing * (front ? half : -half) + a.Up * 1.1, -(Vector3)a.Up, 2.4) is { } there ? Vector3D.Dot(there - a.At, a.Up) : null;
                    if (front)
                        a.Before = end;
                    else
                        a.Behind = end;
                    return true;
                }
                a.Before = a.Behind = null;
                a.SolidAt = a.At;
                a.NoFloor = true;
            }
            else if (!a.NoFloor)
                return true;
        }
        else
            a.Before = a.Behind = null;
        a.At -= a.Up * (Math.Abs(height) > 2.5 ? height : height * .28);
        return true;
    }

    /// <summary>Which way its back points: nose and tail follow the ground, sideways it leans a little less.</summary>
    private static Vector3 Lean(Animal a)
    {
        if (a.Kind == Species.Simiwisp)
            return (Vector3)a.Up;
        var n = (Vector3D)a.Slope;
        double steep = Math.Max(Vector3D.Dot(n, a.Up), .4);
        var right = Vector3D.Cross(a.Facing, a.Up);
        double climb = -Vector3D.Dot(n, a.Facing) / steep;
        if (a.Before is { } front && a.Behind is { } back)
            climb = (front - back) / (2 * Math.Max(a.Traits.HalfLength, .15));
        return (Vector3)Vector3D.Normalize(a.Up - a.Facing * Math.Clamp(climb, -.9, .9) + right * (Vector3D.Dot(n, right) / steep * .7));
    }

    private void Stop(Animal a) => Move(a, a.Facing, 0);

    private void Fall(Animal a)
    {
        if (!world.Ground(a.At, false, out var g))
            return;
        double h = Vector3D.Dot(a.At - g.Point, a.Up);
        a.StuckSince += 9.8 * Dt; // falling speed, for want of a better place
        if (h <= a.StuckSince * Dt)
        {
            a.At = g.Point;
            a.Airborne = false;
            a.Height = 0;
        }
        else
            a.At -= a.Up * (a.StuckSince * Dt);
    }

    /// <summary>Nobody stands inside another, nor inside the player.</summary>
    private void KeepApart()
    {
        for (int i = 0; i < _animals.Count; i++)
        {
            var a = _animals[i];
            if (!a.Alive || a.Airborne)
                continue;
            double own = a.Traits.Girth + a.Traits.HalfLength * .6;
            for (int k = i + 1; k < _animals.Count; k++)
            {
                var b = _animals[k];
                if (!b.Alive || b.Airborne)
                    continue;
                double room = own + b.Traits.Girth + b.Traits.HalfLength * .6;
                var d = Level(a.At - b.At, a.Up);
                double l = d.Length();
                if (l >= room || l < 1e-4)
                    continue;
                var push = d / l * Math.Min((room - l) * .12, .05);
                Shove(a, push);
                Shove(b, push * -1);
            }
            if (_player is { OnFoot: true } p && a.Act != Act.Hunt)
            {
                var d = Level(a.At - p.Feet, a.Up);
                double l = d.Length(), room = a.Traits.Girth + a.Traits.HalfLength * .5 + .35;
                if (l < room && l > 1e-4)
                    Shove(a, d / l * Math.Min((room - l) * .3, .12));
            }
        }
    }

    /// <summary>Aside by a little, unless something solid is there.</summary>
    private void Shove(Animal a, Vector3D by)
    {
        double l = by.Length();
        if (l < 1e-6)
            return;
        bool near = _player != null && Distance(_player.Feet, a.At) < 90;
        if (!near || world.Wall(a.At + a.Up * Math.Max(a.Traits.Height, .3), (Vector3)(by / l), a.Traits.Girth + .1 + l) == null)
            a.At += by;
    }

    // ------------------------------------------------------------------ grazers

    private void Graze(Group g)
    {
        if (g.Members.Count == 0 || Now < g.NextMove)
            return;
        g.NextMove = Now + Rnd(18, 55);
        var middle = Middle(g);
        var up = UpAt(middle);
        for (int i = 0; i < 6; i++)
        {
            var to = middle + AnyWay(up) * Rnd(g.Kind == Species.Glacilop ? 4 : 12, g.Kind == Species.Glacilop ? 16 : 45);
            if (world.Ground(to, true, out var spot) && !spot.Water && spot.Arctic == g.Members[0].Arctic && Vector3.Dot(spot.Normal, (Vector3)up) > .75f)
            {
                g.Centre = spot.Point;
                return;
            }
        }
    }

    private static Vector3D Middle(Group g)
    {
        Vector3D sum = new(0, 0, 0);
        int n = 0;
        foreach (var a in g.Members)
            if (a.Alive)
                (sum, n) = (sum + (a.At - g.Members[0].At), n + 1);
        return g.Members[0].At + (n == 0 ? sum : sum / n);
    }

    private void Browse(Animal a)
    {
        if (a.Act == Act.Flee)
        {
            if (Now < a.Until)
            {
                RunFrom(a);
                return;
            }
            a.Act = Act.Graze;
            a.Until = Now + Rnd(1, 4);
            a.Pose = "idle";
            a.Group.Centre = a.At;
            a.Group.NextMove = Now + Rnd(10, 25);
        }
        if (a.Kind == Species.Glacilop && _player is { OnFoot: true } p && Distance(p.Feet, a.At) < 5)
        {
            Scare(a, p.Feet, Rnd(1.2, 2.5));
            return;
        }
        if (a.Act == Act.Roam)
        {
            double left = Level(a.Goal - a.At, a.Up).Length();
            if (left < .8 || Now > a.Until)
            {
                a.Act = Act.Graze;
                a.Pose = Chance(.75) ? "graze" : "idle";
                a.Until = Now + Rnd(6, 26);
            }
            else
                Move(a, a.Goal - a.At, left > 25 ? Math.Min(a.Traits.Walk * 2.6, PlayerRun * a.Traits.Run) : a.Traits.Walk, left);
            return;
        }
        Stop(a);
        if (Now < a.Until)
            return;
        if (Chance(.3))
        {
            a.Pose = a.Pose == "graze" ? "idle" : "graze";
            a.Until = Now + Rnd(4, 14);
            return;
        }
        a.Act = Act.Roam;
        a.Until = Now + 45;
        double spread = 2.5 + a.Group.Members.Count * (a.Kind == Species.Bovahex ? 1.7 : 1.1);
        a.Goal = a.Group.Centre + AnyWay(a.Up) * Rnd(0, spread);
    }

    private void RunFrom(Animal a)
    {
        // Somewhat apart from each other, not in one line.
        var away = Turned(Direction(a.At - a.From, a.Up, a.Facing), a.Up, ((a.Id * 37 % 11) - 5) * .07);
        if (Now < a.NextLook)
            Stop(a); // it takes a moment to notice
        else
            Move(a, away, a.Traits.RunSpeed(PlayerRun) * (.93 + a.Id % 5 * .017));
    }

    private void Scare(Animal a, Vector3D from, double seconds)
    {
        if (!a.Alive || a.Traits.Predator || a.Kind == Species.Simiwisp)
            return;
        if (a.Act != Act.Flee)
            a.NextLook = Now + Rnd(.05, .55);
        a.Act = Act.Flee;
        a.From = from;
        a.ClipEnds = 0;
        a.Until = Now + seconds;
    }

    /// <summary>Gunfire or a predator's attack: everyone who hears it runs.</summary>
    public void ScareAll(Vector3D from, double reach)
    {
        bool one = false;
        foreach (var a in _animals)
        {
            if (Distance(a.At, from) > reach || !a.Alive || a.Traits.Predator || a.Kind == Species.Simiwisp)
                continue;
            if (!one && a.Act != Act.Flee && a.Kind == Species.Gazelith)
            {
                one = true;
                Say(a, "alarm", 1);
            }
            Scare(a, from, Rnd(11, 19));
        }
    }

    // ------------------------------------------------------------------ hits

    private void ReadShots()
    {
        Vector3D? last = null;
        while (Board.Gunfire.TryDequeue(out var at))
        {
            if (last is { } l && Distance(l, at) < 20)
                continue;
            last = at;
            ScareAll(at, 260);
        }
        while (Board.Shots.TryDequeue(out var s))
            Take(s);
        while (Board.Blasts.TryDequeue(out var b))
        {
            ScareAll(b.At, 350);
            foreach (var a in _animals)
            {
                double d = Distance(a.Middle, b.At);
                if (a.Alive && d < b.Radius && b.Damage(d) is > 0 and var harm)
                    Wound(a, harm, a.Middle, (Vector3)Vector3D.Normalize(a.Middle - b.At), null, true);
            }
        }
    }

    private void Take(in Shot s)
    {
        Animal? hit = null;
        double nearest = s.Length;
        bool head = false;
        var way = (Vector3D)s.Way;
        double thick = s.Tool ? .25 : .03;
        foreach (var a in _animals)
        {
            if (!a.Alive || Distance(a.Middle, s.From) > s.Length + 6)
                continue;
            var centre = a.At + a.Up * a.Traits.HeadHeight + a.Facing * a.Traits.HeadForward;
            double along = Vector3D.Dot(centre - s.From, way);
            if (along > 0 && along < nearest + a.Traits.HeadGirth && Distance(s.From + way * along, centre) < a.Traits.HeadGirth + thick)
                (hit, nearest, head) = (a, along, true);
            var axis = a.Kind == Species.Simiwisp ? a.Up : a.Facing;
            double t = Closest(s.From, way, nearest, a.Middle - axis * a.Traits.HalfLength, axis * (a.Traits.HalfLength * 2), out double gap);
            if (gap < a.Traits.Girth + thick && (t < nearest || !ReferenceEquals(hit, a)) && t < nearest + .01)
                (hit, nearest, head) = (a, t, false);
            // The Simiwisp knows when it is being shot at.
            if (a.Kind == Species.Simiwisp && gap < 1.6 && !s.Tool && s.Shooter is { } who)
                Enrage(a, who);
        }
        if (hit != null)
            Wound(hit, head ? s.Head : s.Body, s.From + way * nearest, s.Way, s.Shooter, true);
    }

    /// <summary>How far along the ray it comes closest to the line piece, and how close.</summary>
    private static double Closest(Vector3D from, Vector3D way, double length, Vector3D start, Vector3D piece, out double gap)
    {
        double best = 0;
        gap = double.MaxValue;
        const int parts = 6;
        for (int i = 0; i <= parts; i++)
        {
            var p = start + piece * (i / (double)parts);
            double t = Math.Clamp(Vector3D.Dot(p - from, way), 0, length), d = Distance(from + way * t, p);
            if (d < gap)
                (gap, best) = (d, t);
        }
        return best;
    }

    /// <param name="by">Who did it: a person's body or an animal.</param>
    private void Wound(Animal a, double harm, Vector3D at, Vector3 way, object? by, bool shot)
    {
        if (!a.Alive || harm <= 0)
            return;
        a.Health -= (float)harm;
        a.Attacker = by;
        a.AttackedAt = Now;
        Bleed(at, way, a.Up, Math.Max(.05, Vector3D.Dot(at - a.At, a.Up) + a.Height), !a.Alive);
        if (!a.Alive)
        {
            a.Health = 0;
            a.Act = Act.Dead;
            a.DiedAt = Now;
            a.StuckSince = 0;
            a.StrikeAt = double.MaxValue;
            a.ClipCount++;
            Say(a, "death", 1.2);
        }
        else if (harm > 4 || Chance(.3))
            Say(a, "hurt", 1);
        if (a.Traits.Predator)
            Flinch(a);
        else if (a.Kind == Species.Simiwisp)
        {
            if (by != null && a.Alive)
                Enrage(a, by);
        }
        else
        {
            var from = by is Animal hunter ? hunter.At : shot ? at - (Vector3D)way * 40 : at;
            foreach (var m in a.Group.Members)
                Scare(m, from, Rnd(12, 20));
        }
    }

    private void Bleed(Vector3D at, Vector3 way, Vector3D up, double aboveGround, bool much)
    {
        if (Tuning.Blood)
            Board.Events.Enqueue(new Event(much ? Happening.BigBlood : Happening.Blood, at, way, (Vector3)up, aboveGround, "splat", .5));
    }

    // ------------------------------------------------------------------ sounds

    private void Say(Animal a, string what, double loud) => Board.Events.Enqueue(new Event(Happening.Sound, a.Mouth, default, default, 0, $"{a.Kind.ToString().ToLowerInvariant()}_{what}", loud * a.Kind switch
    {
        Species.Bovahex or Species.Tigrathul => 1.6, Species.Glacilop => .45, Species.Simiwisp => .7, _ => 1,
    }, -(a.Id + 1)));

    private void Noise(Vector3D at, string what, double loud) => Board.Events.Enqueue(new Event(Happening.Sound, at, default, default, 0, what, loud));

    /// <summary>What they have to say when nothing happens.</summary>
    private void Voice(Animal a)
    {
        if (Now < a.NextSound)
            return;
        bool first = a.NextSound == 0;
        a.NextSound = Now + a.Kind switch { Species.Simiwisp => Rnd(6, 16), Species.Glacilop => Rnd(12, 50), Species.Lupraxi => Rnd(25, 70), Species.Tigrathul => Rnd(35, 90), _ => Rnd(14, 60) };
        if (first || a.Act is Act.Flee or Act.Stalk or Act.Hunt or Act.Rage || Now < a.ClipEnds)
            return;
        if (a.Act == Act.Graze && a.Pose == "graze" && Chance(.65))
        {
            Noise(a.Mouth, Chance(.5) ? "munch1" : "munch2", a.Kind == Species.Bovahex ? .5 : .25);
            a.NextSound = Now + Rnd(2, 9);
            return;
        }
        if (a.Kind == Species.Bovahex && Chance(.35))
        {
            Say(a, "snort", .6);
            return;
        }
        if (a.Kind == Species.Simiwisp && Chance(.4))
        {
            Say(a, "coo", .8);
            return;
        }
        string call = Chance(.5) ? "call1" : "call2";
        Say(a, call, a.Kind == Species.Lupraxi ? 2.2 : 1);
        if (a.Kind == Species.Simiwisp && !a.Airborne)
        {
            if (a.Speed < .1)
                Play(a, "greet", 3.6);
        }
        else if (a.Speed < .3 && a.Kind != Species.Simiwisp) // in the air it only calls
        {
            // The Lupraxi's two calls are recordings of their own length: a long howl and a short one.
            if (a.Kind == Species.Lupraxi)
                Play(a, call == "call1" ? "call" : "call2", call == "call1" ? HowlSeconds : ShortHowlSeconds);
            else
                Play(a, "call", a.Kind switch { Species.Tigrathul => 2, Species.Gazelith => 2, Species.Bovahex => 1.2, _ => 2.6 });
        }
    }

    /// <summary>Seconds: the Lupraxi's howls (Art\Lupraxi1.wav, Lupraxi2.wav) and the Tigrathul's leap (Art\tiger.py).</summary>
    public const double HowlSeconds = 7.3, ShortHowlSeconds = 1.2, StrikeSeconds = 2.0;

    private void Play(Animal a, string clip, double seconds)
    {
        a.Clip = clip;
        a.ClipCount++;
        a.ClipEnds = Now + seconds;
    }
}
