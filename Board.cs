using System.Collections.Concurrent;
using Keen.VRage.Library.Mathematics;

namespace SE2AnimalsOfVerdure;

/// <summary>A bullet's path, or a tool's. Damage: to the body, to the head.</summary>
public readonly record struct Shot(Vector3D From, Vector3 Way, double Length, double Body, double Head, object? Shooter, bool Tool);
public readonly record struct Blast(Vector3D At, double Radius, Func<double, double> Damage);
/// <summary>From the test keys: everyone gone, or an animal here (no kind: the next one in turn).</summary>
public readonly record struct Order(bool Clear, Species? Kind = null);
public sealed record PlayerView(Vector3D At, Vector3D Eyes, Vector3 Look, bool OnFoot);

/// <summary>The only thing the server's thread and the client's thread share.</summary>
public static class Board
{
    public static volatile IReadOnlyList<Shown> Animals = Array.Empty<Shown>();
    public static volatile PlayerView? Player;
    public static readonly ConcurrentQueue<Event> Events = new();
    public static readonly ConcurrentQueue<Shot> Shots = new();
    public static readonly ConcurrentQueue<Vector3D> Gunfire = new();
    public static readonly ConcurrentQueue<Blast> Blasts = new();
    /// <summary>The player was hurt by this one (the game's object).</summary>
    public static readonly ConcurrentQueue<object> PlayerAttackers = new();
    public static readonly ConcurrentQueue<Order> Orders = new();

    /// <summary>The world is gone.</summary>
    public static void Clear()
    {
        Animals = Array.Empty<Shown>();
        Player = null;
        Events.Clear();
        Shots.Clear();
        Gunfire.Clear();
        Blasts.Clear();
        PlayerAttackers.Clear();
        Orders.Clear();
    }
}
