using Keen.VRage.Library.Mathematics;

namespace SE2AnimalsOfVerdure;

/// <summary>The player or one of the game's own NPCs, as the animals see them this tick.</summary>
public sealed class Person
{
    /// <summary>The game's object, for whoever has to hurt them.</summary>
    public required object Body { get; init; }
    public Vector3D Feet, Middle, Eyes;
    public Vector3 Look = Vector3.Forward;
    public Vector3D Velocity;
    public bool IsPlayer, Alive = true, Hostile;
    /// <summary>Within reach of something on the ground: not in a vehicle, not flying.</summary>
    public bool OnFoot = true;
}

/// <summary>The ground under a point.</summary>
public readonly record struct GroundPoint(Vector3D Point, Vector3 Normal, bool Arctic, bool Water);

/// <summary>What the animals need from the game. Server thread only.</summary>
public interface ISurroundings
{
    Vector3D PlanetCentre { get; }
    /// <summary>The planet's surface below (or above) a point; kind: also look up snow and water, which costs more.</summary>
    bool Ground(Vector3D at, bool kind, out GroundPoint ground);
    /// <summary>What is really there to stand on between a point and one below it: rock, dug ground, a floor.</summary>
    Vector3D? Floor(Vector3D from, Vector3 down, double length);
    /// <summary>The first solid thing on the way that is not a person (null: none): how far, and which way its surface faces.</summary>
    (double Far, Vector3 Normal)? Wall(Vector3D from, Vector3 way, double length);
    void Hurt(Person who, double damage, Vector3D at, Vector3 way);
}

public enum Act { Roam, Graze, Flee, Stalk, Hunt, Follow, Rage, Dead }

public sealed class Animal(int id, Species kind, Group group)
{
    public readonly int Id = id;
    public readonly Species Kind = kind;
    public readonly Traits Traits = Traits.Of(kind);
    public readonly Group Group = group;
    public float Health = Traits.Of(kind).Health;
    public Vector3D At;
    public Vector3D Up;
    /// <summary>Level, length 1.</summary>
    public Vector3D Facing;
    public Vector3 Slope = Vector3.Up;
    public double Speed;
    public Act Act = Act.Roam;
    public double Until, NextAttack, NextLook, NextSound, DiedAt, StuckSince;
    public Vector3D Goal, From, GroundAt;
    public double Detour, Side;
    /// <summary>How long it has not been able to take a step, and until when it may then walk out of whatever it is in.</summary>
    public int Stuck;
    public double Through;
    /// <summary>The Simiwisp: on its way to a place, and how high it likes to fly.</summary>
    public bool OnWay, NoFloor;
    public double Hover;
    /// <summary>The movement to play once, and a number that changes with each.</summary>
    public string Clip = "idle";
    public int ClipCount;
    /// <summary>What it does between its one-off movements while it grazes: "graze" or "idle".</summary>
    public string Pose = "idle";
    public double ClipEnds;
    /// <summary>A hit that lands a moment after its movement began.</summary>
    public double StrikeAt = double.MaxValue;
    public object? Attacker;
    public double AttackedAt = double.NegativeInfinity;
    public int Tick;
    public bool Airborne;
    public double Height;
    /// <summary>The Simiwisp is on its way down to a place to stand.</summary>
    public bool Landing;
    /// <summary>Predators: how long the prey has been looking at it, and until when it keeps still.</summary>
    public double Seen, Still;
    /// <summary>What it stands on just before and behind it, above or below its own height (null: not looked).</summary>
    public double? Before, Behind;
    public Vector3D SolidAt;
    /// <summary>The kind of country it keeps to.</summary>
    public bool Arctic;
    public bool Alive => Health > 0;
    public bool Injured => Health < Traits.Health;
    public Vector3D Middle => At + Up * Traits.Height;
    public Vector3D Mouth => At + Up * Traits.HeadHeight + Facing * Traits.HeadForward;
}

/// <summary>A pack, a herd, or one animal alone.</summary>
public sealed class Group(Species kind)
{
    public readonly Species Kind = kind;
    public readonly List<Animal> Members = new();
    public Vector3D Centre;
    public double NextMove, Born, HuntFrom, HuntUntil, NextWord;
    /// <summary>They have broken cover and run at the prey.</summary>
    public bool Charging;
    /// <summary>A person or an animal.</summary>
    public object? Prey;
    /// <summary>These came for the player; other packs keep out of the player's way.</summary>
    public bool ForPlayer;
    public bool Leaving;
    public bool HasHit;
}

/// <summary>One animal as the client draws it.</summary>
public readonly record struct Shown(int Id, Species Kind, Vector3D At, Vector3 Up, Vector3 Facing, double Speed, bool Airborne, bool Dead, string Clip, int ClipCount, bool Crouches, Vector3D? LookAt);

public enum Happening { Blood, BigBlood, Sound }

/// <summary>Something to see or hear once.</summary>
public readonly record struct Event(Happening What, Vector3D At, Vector3 Way, Vector3 Up, double AboveGround, string Sound, double Loud, int Who = 0);
