using Keen.VRage.Library.Mathematics;

namespace SE2AnimalsOfVerdure;

/// <summary>Who appears around the player, when, and who disappears.</summary>
public sealed partial class Zoo
{
    private const int MostAnimals = 48;
    private double _nextArrival, _nextWisp = -1, _nextPassers = -1;
    private readonly double[] _nextForPlayer = [-1, -1];
    private int _testKind;

    private double Gap(Species kind) => 60 * (kind == Species.Lupraxi
        ? _random.Next(Tuning.LupraxiShortGapOneIn) == 0 ? Rnd(5, 15) : Tuning.LupraxiMinutes + Spread(Tuning.LupraxiExtraMinutes)
        : Tuning.TigrathulMinutes + Spread(Tuning.TigrathulExtraMinutes));

    /// <summary>Random with this average: mostly less, sometimes a lot more.</summary>
    private double Spread(double average) => -average * Math.Log(1 - _random.NextDouble() * .98);

    private void Arrivals()
    {
        if (_nextWisp < 0)
        {
            _nextWisp = Now + Spread(Tuning.SimiwispHours * 3600);
            _nextPassers = Now + Rnd(120, 500);
            // The first visit is not due the moment the world loads.
            _nextForPlayer[0] = Now + Rnd(.4, 1) * Gap(Species.Lupraxi);
            _nextForPlayer[1] = Now + Rnd(.4, 1) * Gap(Species.Tigrathul);
        }
        if (Now < _nextArrival || _player is not { } p || p.Velocity.Length() > 60)
            return;
        _nextArrival = Now + 1.2;
        if (_animals.Count >= MostAnimals || Spot(p, Tuning.AppearFrom, Tuning.AppearTo) is not { } spot)
            return;
        if (spot.Arctic)
        {
            int rabbits = 0;
            foreach (var a in _animals)
                if (a.Alive && a.Kind == Species.Glacilop)
                    rabbits++;
            // They are small: close enough to be seen, and many.
            if (rabbits < Tuning.Glacilops && Spot(p, 45, 170) is { Arctic: true } close)
                Add(Species.Glacilop, close, _random.Next(1, 5));
            return;
        }
        bool hunters = _groups.Any(g => Traits.Of(g.Kind).Predator && !g.Leaving);
        for (int i = 0; i < 2; i++)
        {
            var kind = (Species)i;
            if (hunters || Now < _nextForPlayer[i] || Now < _fedUntil[i] || !p.Alive || !p.OnFoot)
                continue;
            _nextForPlayer[i] = Now + Gap(kind);
            _nextForPlayer[1 - i] = Math.Max(_nextForPlayer[1 - i], Now + 300); // not both at once
            Pack(kind, spot).ForPlayer = true;
            log($"{kind} have picked up the player's scent. The next ones not before {(_nextForPlayer[i] - Now) / 60:0} minutes.");
            return;
        }
        if (!hunters && Now > _nextPassers && _groups.Any(g => !Traits.Of(g.Kind).Predator))
        {
            _nextPassers = Now + Rnd(420, 1500);
            var kind = Chance(.6) ? Species.Lupraxi : Species.Tigrathul;
            if (Now > _fedUntil[(int)kind])
            {
                Pack(kind, spot);
                return;
            }
        }
        if (Now > _nextWisp && _animals.All(a => a.Kind != Species.Simiwisp))
        {
            _nextWisp = Now + Spread(Tuning.SimiwispHours * 3600);
            Add(Species.Simiwisp, spot, 1);
            log("A Simiwisp is about.");
            return;
        }
        if (_groups.Count(g => g.Kind is Species.Bovahex or Species.Gazelith) < Tuning.GrazingHerds)
        {
            // Both kinds, if there is more than one herd.
            bool cows = _groups.Any(g => g.Kind == Species.Bovahex), deer = _groups.Any(g => g.Kind == Species.Gazelith);
            var kind = (cows == deer ? Chance(.5) : deer) ? Species.Bovahex : Species.Gazelith;
            Add(kind, spot, Chance(.22) ? 1 : _random.Next(2, 11));
        }
    }

    private Group Pack(Species kind, GroundPoint spot)
    {
        var g = Add(kind, spot, kind == Species.Lupraxi ? _random.Next(3, 5) : 1);
        g.HuntFrom = Now + Rnd(8, 40);
        return g;
    }

    private GroundPoint? Spot(Person p, double from, double to)
    {
        var up = UpAt(p.Feet);
        var look = Direction((Vector3D)p.Look, up, AnyWay(up));
        for (int i = 0; i < 4; i++)
        {
            var way = AnyWay(up);
            double far = Rnd(from, to);
            // Nobody appears out of thin air before the player's eyes.
            if (far < 230 && p.IsPlayer && Vector3D.Dot(way, look) > .35)
                continue;
            if (world.Ground(p.Feet + way * far, true, out var g) && !g.Water && Vector3.Dot(g.Normal, (Vector3)up) > .8f)
                return g;
        }
        return null;
    }

    private Group Add(Species kind, GroundPoint spot, int count, bool anywhere = false)
    {
        var group = new Group(kind) { Centre = spot.Point, Born = Now, NextMove = Now + Rnd(5, 30) };
        var up = UpAt(spot.Point);
        for (int i = 0; i < count; i++)
        {
            var at = i == 0 ? spot.Point : spot.Point + AnyWay(up) * Rnd(2, 3 + count * (kind == Species.Bovahex ? 2.2 : 1.4));
            if (!world.Ground(at, true, out var g) || g.Water || g.Arctic != (anywhere ? spot.Arctic : Traits.Of(kind).Arctic) && kind != Species.Simiwisp)
                continue;
            var a = new Animal(_nextId++, kind, group) { At = g.Point, GroundAt = g.Point, Up = up, Facing = AnyWay(up), Slope = g.Normal, Goal = g.Point, Arctic = g.Arctic };
            if (!Traits.Of(kind).Predator)
                (a.Act, a.Clip, a.Until) = (Act.Graze, "graze", Now + Rnd(2, 15));
            if (kind == Species.Simiwisp)
                (a.Act, a.Airborne, a.At, a.Until, _drift) = (Act.Follow, true, g.Point + up * 2, 0, new Vector3D(0, 0, 0));
            group.Members.Add(a);
            _animals.Add(a);
        }
        if (group.Members.Count > 0)
            _groups.Add(group);
        return group;
    }

    private void Leave()
    {
        if (_tick % 15 != 0)
            return;
        double beyond = Tuning.GoneBeyond;
        for (int i = _animals.Count - 1; i >= 0; i--)
        {
            var a = _animals[i];
            double far = _player == null ? double.MaxValue : Distance(_player.Feet, a.At);
            bool gone = far > beyond || a.Alive && a.Traits.Predator && a.Group.Leaving && far > 320
                || !a.Alive && (Now > a.DiedAt + 300 || Now > a.DiedAt + 90 && far > 60);
            // A dead herd member doesn't hold a place for ever; the last of a pack that runs is forgotten out of sight.
            if (!gone)
                continue;
            _animals.RemoveAt(i);
            a.Group.Members.Remove(a);
        }
        for (int i = _groups.Count - 1; i >= 0; i--)
            if (_groups[i].Members.All(a => !a.Alive))
            {
                if (_groups[i].Members.Count == 0 || _groups[i].Kind is Species.Bovahex or Species.Gazelith)
                    _groups.RemoveAt(i);
            }
    }

    /// <summary>The test keys: the next kind right in front of the player, or everyone gone.</summary>
    private void ReadOrders()
    {
        while (Board.Orders.TryDequeue(out var o))
        {
            if (o.Clear)
            {
                Clear();
                Array.Clear(_fedUntil);
                log("Test: all animals removed.");
                continue;
            }
            if (_player is not { } p)
                continue;
            var kind = o.Kind ?? (Species)_testKind;
            var up = UpAt(p.Feet);
            var at = p.Feet + Direction((Vector3D)p.Look, up, AnyWay(up)) * (Traits.Of(kind).Predator ? 65 : 14);
            if (!world.Ground(at, true, out var g))
                continue;
            _testKind = ((int)kind + 1) % 6;
            if (kind == Species.Simiwisp && _animals.Any(a => a.Kind == kind))
            {
                log("Test: there is a Simiwisp already, and there are never two.");
                continue;
            }
            // Tests work anywhere: the animals take the ground they are put on for their own.
            var group = Add(kind, g, kind switch { Species.Lupraxi => 4, Species.Bovahex or Species.Gazelith => 4, Species.Glacilop => 3, _ => 1 }, true);
            group.ForPlayer = true;
            log($"Test: {group.Members.Count} {kind} placed.");
        }
    }
}
