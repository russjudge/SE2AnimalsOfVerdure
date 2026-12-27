using Keen.VRage.Library.Mathematics;

namespace SE2AnimalsOfVerdure;

/// <summary>Lupraxi in packs and Tigrathul alone: whom they go for, how they attack, when they give up.</summary>
public sealed partial class Zoo
{
    /// <summary>Until when a species has had enough after a kill, and when it may next come for the player.</summary>
    private readonly double[] _fedUntil = new double[6];

    private static bool AliveOf(object? prey) => prey switch { Animal a => a.Alive, Person p => p.Alive, _ => false };
    private static Vector3D PlaceOf(object prey) => prey is Animal a ? a.At : ((Person)prey).Feet;
    private static double GirthOf(object prey) => prey is Animal a ? a.Traits.Girth + a.Traits.HalfLength * .4 : .35;

    /// <summary>Once per step for the whole pack.</summary>
    private void Lead(Group g)
    {
        if (g.Leaving || g.Members.Count == 0)
            return;
        if (g.Members.All(a => !a.Alive))
        {
            g.Leaving = true;
            return;
        }
        // A lone Lupraxi never attacks: when only one is left in the fight it goes too.
        if (g.Kind == Species.Lupraxi && g.Members.Count(a => a.Alive && a.Act != Act.Flee) <= 1)
        {
            RunOff(g, "only one left");
            return;
        }
        // The people list is made anew now and then: follow the person, not the old entry.
        if (g.Prey is Person old)
            g.Prey = _people.FirstOrDefault(p => ReferenceEquals(p.Body, old.Body));
        if (g.Prey != null || g.HuntUntil > 0)
        {
            if (g.Prey == null || !AliveOf(g.Prey))
            {
                if (g.HasHit)
                    Fed(g);
                else
                    LoseInterest(g, Rnd(5, 15));
                return;
            }
            double d = Distance(PlaceOf(g.Prey), Middle(g));
            if (Now > g.HuntUntil || d > 170 || g.Prey is Person { OnFoot: false })
            {
                bool person = g.Prey is Person, late = Now > g.HuntUntil;
                log($"{g.Kind} let {Name(g.Prey)} go: {(late ? "it took too long" : d > 170 ? "too far away" : "not on foot")}, {d:0} m away.");
                LoseInterest(g, Rnd(12, 30));
                if (person && late && Now > g.Born + 240)
                    RunOff(g, "gave up");
                return;
            }
            if (!g.Charging)
                Watch(g, g.Prey);
            if (Now > g.NextWord)
            {
                g.NextWord = Now + 5;
                var nearest = g.Members.Where(a => a.Alive).OrderBy(a => Distance(a.At, PlaceOf(g.Prey))).First();
                log($"{g.Kind} {(g.Charging ? "charge" : "stalk")} {Name(g.Prey)}: {Distance(nearest.At, PlaceOf(g.Prey)):0.0} m away at {nearest.Speed:0.0} m/s{(Now < nearest.Detour ? ", going around something" : "")}.");
            }
            return;
        }
        if ((_tick + g.Members[0].Id) % 30 != 0)
            return;
        var at = Middle(g);
        if (Now > g.Born + (g.ForPlayer ? 420 : 600))
        {
            RunOff(g, "found nothing");
            return;
        }
        double toPlayer = _player is { Alive: true } p1 ? Distance(p1.Feet, at) : double.MaxValue;
        if (!g.ForPlayer && toPlayer < 55)
        {
            RunOff(g, "keeps away from the player");
            return;
        }
        if (g.ForPlayer && _player is { Alive: true, OnFoot: true } p2 && toPlayer < 110 && g.Members.Any(a => a.Alive && Sees(a, p2.Eyes)))
        {
            Stalk(g, p2);
            return;
        }
        if (Now > g.HuntFrom)
        {
            object? best = null;
            double nearest = g.ForPlayer ? 45 : 140;
            foreach (var other in _people)
                if (!other.IsPlayer && other.Alive && other.OnFoot && Distance(other.Feet, at) is var d && d < Math.Min(nearest, 80))
                    (best, nearest) = (other, d);
            foreach (var a in _animals)
                // Gazelith outrun everything; one is only worth a try from close by.
                if (a.Alive && !a.Traits.Predator && !a.Airborne && a.Kind != Species.Simiwisp && Distance(a.At, at) * (a.Kind == Species.Gazelith ? 1.6 : 1) is var d && d < nearest)
                    (best, nearest) = (a, d);
            if (best != null)
            {
                Stalk(g, best);
                return;
            }
        }
        if (Now > g.NextMove)
        {
            g.NextMove = Now + Rnd(10, 25);
            // Those who came for the player drift his way; others look for a herd.
            var goal = g.ForPlayer && _player != null ? _player.Feet : _animals.Where(a => a.Alive && !a.Traits.Predator && a.Kind != Species.Simiwisp).OrderBy(a => Distance(a.At, at)).Select(a => (Vector3D?)a.At).FirstOrDefault();
            var up = UpAt(at);
            var way = goal is { } there ? Turned(Direction(there - at, up, AnyWay(up)), up, Rnd(-.5, .5)) : AnyWay(up);
            g.Centre = at + way * Rnd(30, 60);
        }
    }

    private bool Sees(Animal a, Vector3D what)
    {
        var from = a.Mouth + a.Up * .4;
        var way = what - from;
        double l = way.Length();
        return l < 3 || world.Wall(from, (Vector3)(way / l), l - 1.2) == null;
    }

    private static string Name(object prey) => prey is Animal a ? $"a {a.Kind}" : prey is Person { IsPlayer: true } ? "the player" : "an NPC";

    private void LoseInterest(Group g, double seconds)
    {
        (g.Prey, g.HuntUntil, g.HuntFrom, g.Charging) = (null, 0, Now + seconds, false);
        foreach (var a in g.Members)
            if (a.Act is Act.Hunt or Act.Stalk)
                a.Act = Act.Roam;
    }

    /// <summary>They have seen something to eat: low and quiet, closer and closer.</summary>
    private void Stalk(Group g, object prey)
    {
        (g.Prey, g.HuntUntil, g.HasHit, g.Charging, g.NextWord) = (prey, Now + 150, false, false, Now + 5);
        foreach (var a in g.Members)
            if (a.Alive && a.Act != Act.Flee)
                (a.Act, a.Seen, a.Still) = (Act.Stalk, 0, 0);
        log($"{g.Kind} ({g.Members.Count(a => a.Alive)}) stalk {Name(prey)}, {Distance(PlaceOf(prey), Middle(g)):0} m away.");
    }

    /// <summary>Out of cover and at the prey, as fast as they can.</summary>
    private void Charge(Group g, object prey, string why)
    {
        (g.Prey, g.HuntUntil, g.Charging, g.NextWord) = (prey, Now + 60, true, Now + 3);
        foreach (var a in g.Members)
            if (a.Alive && a.Act != Act.Flee)
                a.Act = Act.Hunt;
        var first = g.Members.First(a => a.Alive);
        Say(first, g.Kind == Species.Tigrathul ? "growl" : "call2", 1.5);
        log($"{g.Kind} ({g.Members.Count(a => a.Alive)}) attack {Name(prey)}, {Distance(PlaceOf(prey), first.At):0} m away: {why}.");
        // Whoever grazes nearby sees it too. The prey itself is the last to understand.
        foreach (var a in _animals)
            if (Distance(a.At, first.At) < 45)
            {
                bool startled = a.Act != Act.Flee;
                Scare(a, first.At, Rnd(11, 19));
                if (startled && a.Act == Act.Flee)
                    a.NextLook = Now + (ReferenceEquals(a, prey) ? Rnd(.7, 1.6) : Rnd(.2, .9));
            }
    }

    /// <summary>Is any of them close enough, or found out?</summary>
    private void Watch(Group g, object prey)
    {
        double leap = g.Kind == Species.Tigrathul ? 13 : 15;
        foreach (var a in g.Members)
        {
            if (!a.Alive || a.Act != Act.Stalk)
                continue;
            double d = Distance(PlaceOf(prey), a.At);
            if (d < leap)
            {
                Charge(g, prey, "close enough");
                return;
            }
            bool noticed;
            if (prey is Person p)
            {
                // A Tigrathul in the grass is harder to make out than a pack.
                double far = g.Kind == Species.Tigrathul ? 32 : 40, looks = Vector3D.Dot(Vector3D.Normalize(a.Middle - p.Eyes), (Vector3D)p.Look);
                bool stared = looks > .985;
                if ((_tick + a.Id) % 10 == 0)
                {
                    bool seen = d < far && looks > .8 && Sees(a, p.Eyes);
                    a.Seen = seen ? a.Seen + (stared ? 10 : 3.5) * Dt * (d < far * .6 ? 2 : 1) : Math.Max(0, a.Seen - 5 * Dt);
                    // Looked at from afar it freezes for a moment, one paw in the air.
                    if (!seen && stared && d < 90 && Now > a.Still + 6)
                        a.Still = Now + Rnd(1, 2.5);
                }
                noticed = a.Seen > 1;
            }
            else
            {
                var other = (Animal)prey;
                noticed = d < 26 && Vector3D.Dot(other.Facing, Direction(a.At - other.At, other.Up, other.Facing)) > .2 && Chance(.22 * Dt);
            }
            if (noticed)
            {
                Charge(g, prey, "found out");
                return;
            }
        }
    }

    private void Creep(Animal a, object prey)
    {
        var there = PlaceOf(prey);
        var from = Direction(a.At - there, a.Up, a.Facing);
        double gap = Level(there - a.At, a.Up).Length(), run = PlayerRun;
        if (Now < a.Still)
        {
            Stop(a);
            return;
        }
        // A pack spreads out as it closes in.
        double spread = a.Group.Members.Count > 1 && gap > 18 ? (a.Id % 3 - 1) * .5 : 0;
        var goal = there + Turned(from, a.Up, spread) * Math.Max(gap - 8, 0);
        double going = prey is Animal other ? other.Speed : ((Person)prey).Velocity.Length();
        // Far off it trots to catch up; then only as fast as a crouching animal can go, unless the prey walks away.
        double speed = gap > 60 ? run * .75 : gap > 40 ? Math.Max(2.1, going * 1.15) : Math.Max(gap > 25 ? 2.0 : 1.7, going * 1.1);
        Move(a, goal - a.At, Math.Min(speed, run * 1.1), gap);
    }

    private void RunOff(Group g, string why)
    {
        g.Leaving = true;
        g.Prey = null;
        log($"{g.Kind} run off: {why}.");
        foreach (var a in g.Members)
            FleeForGood(a);
    }

    private void FleeForGood(Animal a)
    {
        if (!a.Alive)
            return;
        a.Act = Act.Flee;
        a.StrikeAt = double.MaxValue;
        a.ClipEnds = Math.Min(a.ClipEnds, Now);
        a.From = _player?.Feet ?? a.At - a.Facing * 10;
        a.Until = double.MaxValue;
        a.NextLook = Now + Rnd(0, .4);
    }

    private void Fed(Group g)
    {
        _fedUntil[(int)g.Kind] = Now + Rnd(Tuning.FedMinutesFrom, Tuning.FedMinutesTo) * 60;
        RunOff(g, $"made a kill, no attack by any of them for {(_fedUntil[(int)g.Kind] - Now) / 60:0} minutes");
    }

    /// <summary>A predator was hurt.</summary>
    private void Flinch(Animal a)
    {
        if (!a.Alive)
            return;
        if (a.Kind == Species.Lupraxi || a.Health < a.Traits.Health * .5)
            FleeForGood(a);
        // Hit from out of nowhere, a pack doesn't stay to find out.
        if (a.Kind == Species.Lupraxi && a.Group.Prey == null && !a.Group.Leaving)
            RunOff(a.Group, "shot at");
        else if (a.Kind == Species.Tigrathul && a.Act == Act.Flee && !a.Group.Leaving)
            RunOff(a.Group, "badly hurt");
        else if (a.Kind == Species.Tigrathul && a.Group.Prey == null && a.Attacker is { } who && _people.FirstOrDefault(p => ReferenceEquals(p.Body, who)) is { Alive: true, OnFoot: true } shooter)
            Charge(a.Group, shooter, "it was shot at");
        else if (a.Group is { Prey: { } prey, Charging: false, Leaving: false })
            Charge(a.Group, prey, "it was hurt");
    }

    private void Prowl(Animal a)
    {
        if (a.Act == Act.Flee)
        {
            if (_player != null && a.Tick % 60 == 0)
                a.From = _player.Feet;
            RunFrom(a);
            return;
        }
        if (a.Act == Act.Stalk && a.Group.Prey is { } victim)
        {
            Creep(a, victim);
            return;
        }
        if (a.Act != Act.Hunt || a.Group.Prey is not { } prey)
        {
            var to = a.Group.Centre + Turned(a.Facing, a.Up, a.Id * 2.1) * 3;
            if (Now < a.ClipEnds || Level(to - a.At, a.Up).Length() < 3)
                Stop(a);
            else
                Move(a, to - a.At, a.Traits.Walk * (Level(to - a.At, a.Up).Length() > 20 ? 1.9 : 1));
            return;
        }
        Hunt(a, prey);
    }

    private void Hunt(Animal a, object prey)
    {
        var there = PlaceOf(prey);
        var flat = Level(there - a.At, a.Up);
        double gap = flat.Length() - GirthOf(prey), high = Vector3D.Dot(there - a.At, a.Up), run = a.Traits.RunSpeed(PlayerRun);
        if (Now >= a.StrikeAt)
        {
            a.StrikeAt = double.MaxValue;
            if (a.Clip == "strike")
                Say(a, "lash", .8);
            if (gap < a.Traits.Reach + .7 && Math.Abs(high) < 2.6)
                Strike(a, prey, 1);
        }
        if (gap < a.Traits.Reach && Math.Abs(high) < 2.4)
        {
            a.Detour = 0; // nothing between them any more
            Move(a, flat, gap < a.Traits.Reach * .55 ? 0 : 1.2, 0);
            if (Now < a.NextAttack || Vector3D.Dot(a.Facing, Direction(flat, a.Up, a.Facing)) < .6)
                return;
            a.NextAttack = Now + a.Traits.AttackEvery * Rnd(.85, 1.3);
            string clip = a.Kind == Species.Tigrathul ? _random.Next(3) switch { 0 => "swipe", 1 => "strike", _ => "bite" } : "bite";
            double seconds = clip switch { "swipe" => .87, "strike" => StrikeSeconds, _ => a.Kind == Species.Tigrathul ? .8 : .73 };
            a.NextAttack = Math.Max(a.NextAttack, Now + seconds + .1); // the leap is not cut short
            Play(a, clip, seconds);
            a.StrikeAt = Now + seconds * .42;
            Say(a, Chance(.5) ? "attack1" : "attack2", 1);
            return;
        }
        // From several sides, and to where the prey will be.
        var ring = Turned(Direction(a.At - there, a.Up, a.Facing), a.Up, a.Group.Members.Count > 1 && gap < 14 ? (a.Id % 3 - 1) * .9 : 0) * (GirthOf(prey) + .5);
        var lead = (prey is Animal other ? other.Facing * other.Speed : ((Person)prey).Velocity) * Math.Min(gap / run, 1.2);
        Move(a, there + ring + lead - a.At, run, Math.Max(gap - .3, 0));
    }

    /// <summary>The bite, the claws or the lash lands.</summary>
    private void Strike(Animal a, object prey, double factor)
    {
        double harm = Tuning.LupraxiDamage * a.Traits.DamageFactor * factor;
        a.Group.HasHit = true;
        if (prey is Animal other)
        {
            var at = other.Middle + (a.Mouth - other.Middle) * .4;
            var way = (Vector3)Direction(other.At - a.At, a.Up, a.Facing);
            Noise(at, a.Clip is "swipe" or "strike" ? "claw" : "bite", .7);
            Wound(other, harm * (a.Traits.Predator ? 2.5 : 1), at, way, a, false);
            ScareAll(other.At, 70);
        }
        else if (prey is Person person)
        {
            var at = person.Middle + Direction(a.At - person.Feet, a.Up, a.Facing) * .25;
            var way = (Vector3)Direction(person.Feet - a.At, a.Up, a.Facing);
            Noise(at, a.Clip is "swipe" or "strike" ? "claw" : "bite", .8);
            Bleed(at, way, a.Up, Math.Max(.1, Vector3D.Dot(at - person.Feet, a.Up)), false);
            world.Hurt(person, harm, at, way);
            ScareAll(person.Feet, 70);
            if (person.IsPlayer)
                foreach (var friend in _animals)
                    if (friend.Kind == Species.Simiwisp && friend.Alive && friend.Act == Act.Follow && !ReferenceEquals(friend, a))
                        Enrage(friend, a);
        }
    }
}
