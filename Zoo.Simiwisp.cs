using Keen.VRage.Library.Mathematics;

namespace SE2AnimalsOfVerdure;

/// <summary>The Simiwisp: the player's shadow, until someone shoots at one of them.</summary>
public sealed partial class Zoo
{
    private object? _foe; // there is only ever one Simiwisp
    private double _foeUntil;
    private Vector3D _drift; // how it moves through the air

    private void ReadAttackers()
    {
        while (Board.PlayerAttackers.TryDequeue(out var body))
            foreach (var a in _animals)
                if (a.Kind == Species.Simiwisp && a.Alive && a.Act == Act.Follow && !(_player != null && ReferenceEquals(body, _player.Body)))
                    Enrage(a, body);
    }

    /// <param name="who">A person's body or an animal.</param>
    private void Enrage(Animal a, object who)
    {
        bool player = _player != null && ReferenceEquals(who, _player.Body);
        // Being shot at by the player comes before everything else, and it is not forgotten.
        if (a.Act == Act.Rage && _foe is Person { IsPlayer: true })
            return;
        object? foe = who is Animal ? who : _people.FirstOrDefault(p => ReferenceEquals(p.Body, who));
        if (foe == null || !AliveOf(foe))
            return;
        _foe = foe;
        _foeUntil = player ? double.MaxValue : Now + 75;
        a.Act = Act.Rage;
        a.NextAttack = Now + .3;
        Say(a, "attack1", 1.6);
        log($"The Simiwisp attacks {(foe is Animal x ? $"a {x.Kind}" : player ? "the player, who shot at it" : "whoever hurt the player")}.");
    }

    private void Fly(Animal a)
    {
        a.Up = UpAt(a.At);
        a.Facing = Direction(a.Facing, a.Up, AnyWay(a.Up));
        if (a.Act == Act.Rage)
        {
            if (_foe is Person old)
                _foe = _people.FirstOrDefault(p => ReferenceEquals(p.Body, old.Body));
            if (_foe == null || !AliveOf(_foe) || Now > _foeUntil || _foe is not Person { IsPlayer: true } && (Distance(PlaceOf(_foe), a.At) > 150 || _player != null && Distance(_player.Feet, a.At) > 120))
            {
                log("The Simiwisp is friendly again.");
                _foe = null;
                a.Act = Act.Follow;
                a.StrikeAt = double.MaxValue;
                a.ClipEnds = Now;
                a.Until = 0;
                a.Landing = false;
            }
            else
            {
                Rage(a, _foe);
                return;
            }
        }
        a.Act = Act.Follow;
        if (_player is not { Alive: true } p)
        {
            if (a.Airborne)
                Land(a, a.At, 3);
            else
                Stop(a);
            return;
        }
        double far = Distance(p.Feet, a.At), pace = Level(p.Velocity, a.Up).Length();
        // Behind a vehicle or a jetpack there is only flying.
        bool aloft = !p.OnFoot || Math.Abs(Vector3D.Dot(p.Feet - a.At, a.Up)) > 5 && far < 40;
        if (a.Airborne)
            Aloft(a, p, far, pace, aloft);
        else
            Afoot(a, p, far, pace, aloft);
        GiveRoom(a, p);
    }

    /// <summary>A place near the player, not in the way of their eyes: beside or behind them, now and then further ahead.</summary>
    private void PickSpot(Animal a, Person p, double close, double wide)
    {
        var look = Direction((Vector3D)p.Look, a.Up, a.Facing);
        for (int i = 0; i < 6; i++)
        {
            double turn = Chance(.25) ? Rnd(.65, 1.0) : Rnd(1.1, 2.7);
            double hand = Vector3D.Dot(Vector3D.Cross(a.Up, look), a.At - p.Feet) < 0 ^ Chance(.3) ? -1 : 1;
            a.Goal = Turned(look, a.Up, turn * hand) * (turn < 1.05 ? Rnd(5, 7) : Rnd(close, wide));
            if (world.Ground(p.Feet + a.Goal, true, out var g) && !g.Water && Vector3.Dot(g.Normal, (Vector3)a.Up) > .7f)
                return;
        }
    }

    private bool InView(Animal a, Person p)
    {
        var seen = a.Middle - p.Eyes;
        double l = seen.Length();
        return l < 4.5 && l > .01 && Vector3D.Dot(seen / l, (Vector3D)p.Look) > .8;
    }

    /// <summary>On its feet: it stands, walks or runs, and takes off when that won't do.</summary>
    private void Afoot(Animal a, Person p, double far, double pace, bool aloft)
    {
        double run = PlayerRun * 1.1;
        if (aloft || far > 22 || pace > run || Now < a.Detour && Now > a.StuckSince + 3)
        {
            TakeOff(a);
            return;
        }
        if (Now > a.Until || InView(a, p) && Now > a.NextLook || far > 9 && !a.OnWay)
        {
            a.NextLook = Now + 1.5;
            a.Until = Now + Rnd(7, 18);
            a.OnWay = true;
            PickSpot(a, p, 2.4, 5);
            // Sometimes it would rather fly there.
            if (Chance(pace > 2 ? .25 : .12))
            {
                TakeOff(a);
                return;
            }
        }
        var way = Level(p.Feet + a.Goal - a.At, a.Up);
        double left = way.Length();
        if (a.OnWay && left > (pace > .5 ? .8 : .45))
        {
            Move(a, way, Math.Clamp(pace * .9 + left * .7, a.Traits.Walk, run), left);
            return;
        }
        a.OnWay = false;
        if (Now >= a.ClipEnds)
            Face(a, p.Eyes - a.At);
        Stop(a);
    }

    private void TakeOff(Animal a)
    {
        a.Airborne = true;
        a.Landing = false;
        a.Until = Now + Rnd(4, 10);
        a.NextLook = Now + 1.5;
        a.ClipEnds = Math.Min(a.ClipEnds, Now);
        _drift = a.Facing * a.Speed + a.Up * 3;
    }

    /// <summary>In the air it is always on its way somewhere; where it wants to stay it comes down.</summary>
    private void Aloft(Animal a, Person p, double far, double pace, bool aloft)
    {
        if (a.Goal == default || Now > a.Until || InView(a, p) && Now > a.NextLook)
        {
            a.NextLook = Now + 1;
            a.Until = Now + Rnd(3, 8);
            PickSpot(a, p, 2.6, 5);
            a.Hover = Rnd(.7, 2.0);
            a.Landing = false;
            if (!aloft && far < 25)
                a.Landing = pace < 1.5 || pace < PlayerRun && Chance(.6);
        }
        var goal = p.Feet + a.Goal;
        if (!aloft && far < 25 && pace < .5)
            a.Landing = true; // the player stands still: so will it
        if (a.Landing && !aloft && far < 30)
        {
            Land(a, goal, Math.Min(20, Math.Max(6, far * 1.5)));
            if (Distance(goal, a.At) > 3)
                Face(a, _drift);
            else
                Face(a, p.Eyes - a.At);
            return;
        }
        goal += a.Up * (a.Hover + Math.Sin(Now * 1.7) * .22);
        double gap = Distance(goal, a.At);
        // With a bit of a swerve, for the joy of it.
        if (gap > 6)
            goal += Vector3D.Cross(a.Up, Vector3D.Normalize(goal - a.At)) * (Math.Sin(Now * 2.3) * Math.Min(gap * .15, 4));
        Glide(a, goal, Math.Min(20, gap * 1.8 + p.Velocity.Length()));
        Face(a, gap > 5 ? _drift : p.Eyes - a.At);
    }

    /// <summary>Down to the ground at a place, and onto its feet.</summary>
    private void Land(Animal a, Vector3D place, double fastest)
    {
        if (world.Ground(place, true, out var g) && g.Water)
        {
            a.Landing = false;
            a.Until = 0;
            Glide(a, place + a.Up * 2, fastest);
            return;
        }
        var flat = Level(place - a.At, a.Up);
        double left = flat.Length();
        // It comes in from above, and straight down at the end.
        var goal = a.At + flat - a.Up * (a.Height - Math.Clamp((left - .4) * .6, -.15, 2.5));
        Glide(a, goal, fastest, land: true);
        if (a.Height > .1 || Level(_drift, a.Up).Length() > 2.5 || left > 2)
            return;
        a.At -= a.Up * a.Height;
        (a.Airborne, a.Landing, a.Height, a.OnWay, a.Detour) = (false, false, 0, false, 0);
        a.Speed = Math.Min(a.Speed, 1);
        Play(a, "land", 1.4); // the wings fold as it settles
        a.Until = Now + Rnd(8, 20);
        a.Goal = _player == null ? default : Level(a.At - _player.Feet, a.Up);
        _drift = new Vector3D(0, 0, 0);
    }

    /// <summary>It flies around the player, never through or against them.</summary>
    private void GiveRoom(Animal a, Person p)
    {
        const double room = 1.6;
        var off = Level(a.At - p.Feet, a.Up);
        double l = off.Length(), high = Vector3D.Dot(a.At - p.Feet, a.Up);
        if (l >= room || high is > 3 or < -1.5)
            return;
        var out_ = l < .01 ? Turned(a.Facing, a.Up, 1.5) : off / l;
        Shove(a, out_ * Math.Min(room - l, .1));
        double into = Vector3D.Dot(_drift, out_);
        if (into < 0)
            _drift += (Vector3D.Cross(a.Up, out_) * .7 - out_) * into; // the speed carries on around
    }

    private static void Face(Animal a, Vector3D way)
    {
        double off = Angle(a.Facing, Direction(way, a.Up, a.Facing), a.Up);
        a.Facing = Turned(a.Facing, a.Up, Math.Clamp(off, -.09, .09));
    }

    private void Glide(Animal a, Vector3D goal, double fastest, bool land = false)
    {
        var way = goal - a.At;
        double l = way.Length();
        var want = l < .02 ? new Vector3D(0, 0, 0) : way / l * Math.Min(fastest, l * 2.5);
        var change = want - _drift;
        double c = change.Length(), most = 26 * Dt;
        _drift += c > most ? change / c * most : change;
        double pace = _drift.Length();
        if (l > 3 && a.Tick % 6 == 0 && pace > 1 && world.Wall(a.Middle, (Vector3)(_drift / pace), 1.5 + pace * .5) != null)
            _drift += a.Up * 3; // over it
        pace = _drift.Length();
        // Whatever it wants, its body stays out of walls, rocks and the ground.
        for (int i = 0; i < 3 && pace > .05 && world.Wall(a.Middle, (Vector3)(_drift / pace), a.Traits.Girth + .15 + pace * Dt * 2) is { } wall; i++)
        {
            var n = (Vector3D)wall.Normal;
            if (Vector3D.Dot(n, _drift) > 0)
                n = -n;
            _drift -= n * (Vector3D.Dot(_drift, n) - .2);
            if (i == 2)
                _drift = a.Up * Math.Max(Vector3D.Dot(_drift, a.Up), 1); // in a corner: up and out
            pace = _drift.Length();
        }
        a.At += _drift * Dt;
        if (a.Tick % (land ? 2 : 6) == 0 || a.GroundAt == default)
        {
            if (world.Ground(a.At, false, out var g))
                a.GroundAt = world.Floor(a.At + a.Up * 1.2, -(Vector3)a.Up, 6) ?? g.Point;
        }
        a.Height = Vector3D.Dot(a.At - a.GroundAt, a.Up);
        double least = land ? 0 : .35;
        if (a.Height < least)
        {
            a.At += a.Up * ((least - a.Height) * (a.Height < -1 ? 1 : .25));
            if (Vector3D.Dot(_drift, a.Up) is < 0 and var down)
                _drift -= a.Up * down;
        }
        a.Airborne = true;
        a.Speed = _drift.Length();
        if (a.Tick % 24 == 0)
            Noise(a.At, "simiwisp_flap", .22);
    }

    private void Rage(Animal a, object foe)
    {
        var there = foe is Animal other ? other.Middle : ((Person)foe).Eyes - a.Up * .5;
        var from = there - a.Middle;
        double gap = from.Length() - (foe is Animal o2 ? o2.Traits.Girth : .3);
        // It weaves about the head, then goes in.
        var weave = Turned(Direction(-from, a.Up, a.Facing), a.Up, Math.Sin(Now * 3) * .8) * .55;
        Glide(a, there + weave - a.Up * a.Traits.Height, 20);
        Face(a, from);
        if (Now >= a.StrikeAt)
        {
            a.StrikeAt = double.MaxValue;
            if (gap < a.Traits.Reach + .8)
                Strike(a, foe, 1);
        }
        if (gap < a.Traits.Reach && Now > a.NextAttack)
        {
            a.NextAttack = Now + a.Traits.AttackEvery * Rnd(.9, 1.15);
            a.StrikeAt = Now + .22;
            Play(a, "bite", .7);
            Say(a, Chance(.5) ? "attack1" : "attack2", 1);
        }
    }
}
