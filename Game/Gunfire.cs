using Keen.Game2.Simulation.GameSystems.ProjectileSystems;
using Keen.VRage.Core;
using Keen.VRage.Core.Game.Data;
using Keen.VRage.DCS.Components;
using Keen.VRage.Library.Mathematics;
using Keen.VRage.Library.Memory;
using Keen.VRage.Physics.Queries;
using SE2Core;

namespace SE2AnimalsOfVerdure.Game;

/// <summary>
/// Hears every shot and explosion. The animals have no body in the game's physics, so the path of each bullet is
/// handed to them, up to the first thing the game says it hits. A bullet does to them what it does to the game's NPCs.
/// </summary>
internal static class Gunfire
{
    /// <summary>The kinds of damage the game's NPCs take: body, head.</summary>
    private static readonly Guid Body = new("798fe06a-94c8-4b50-9732-c7e957941646"), Head = new("b10eb750-79e5-4393-84d7-55a535184fa2");

    /// <summary>A bullet is being worked out on this thread. Rockets are not: they hurt with their explosion.</summary>
    [ThreadStatic] private static bool _firing;
    [ThreadStatic] private static bool _onlyAsking;
    [ThreadStatic] private static Entity? _shooter;
    [ThreadStatic] private static ProjectileDefinition? _bullet;
    private static bool _said;

    public static void Declare(Feature f)
    {
        f.Prefix(typeof(ProjectileSystemSessionComponent), "SpawnHitscanProjectile", typeof(Gunfire), nameof(BulletPrefix));
        f.Postfix(typeof(ProjectileSystemSessionComponent), "SpawnHitscanProjectile", typeof(Gunfire), nameof(BulletPostfix));
        f.Postfix(typeof(ProjectileSystemSessionComponent), "FireGunshotAudioStimulus", typeof(Gunfire), nameof(ShotPostfix));
        f.Postfix(typeof(ProjectileSystemSessionComponent), "FillAllHits", typeof(Gunfire), nameof(PathPostfix));
        f.Prefix(typeof(ProjectileSystemSessionComponent), "TryGetShotHit", typeof(Gunfire), nameof(AskPrefix));
        f.Postfix(typeof(ProjectileSystemSessionComponent), "TryGetShotHit", typeof(Gunfire), nameof(AskPostfix));
    }

    public static void DeclareBlasts(Feature f) =>
        f.Postfix("Keen.Game2.Simulation.GameSystems.Explosions.ExplosionsServerSessionComponent", "CreateExplosionAsync", typeof(Gunfire), nameof(BlastPostfix), allOverloads: true);

    private static void ShotPostfix(Vector3D shooterPosition, ProjectileDefinition projectileDefinition, Entity shooter)
    {
        if (_firing)
            (_shooter, _bullet) = (shooter, projectileDefinition);
        if (Board.Animals.Count == 0)
            return;
        if (!_said)
        {
            _said = true;
            Log.Write($"First shot heard: {Damage(projectileDefinition, Body):0} to a body, {Damage(projectileDefinition, Head):0} to a head.");
        }
        Board.Gunfire.Enqueue(shooterPosition);
    }

    private static void BulletPrefix()
    {
        _firing = true;
        (_shooter, _bullet) = (null, null);
    }

    private static void BulletPostfix()
    {
        _firing = false;
        (_shooter, _bullet) = (null, null);
    }

    private static void AskPrefix() => _onlyAsking = true;
    private static void AskPostfix() => _onlyAsking = false;

    private static void PathPostfix(WorldTransform transform, Vector3 projectileDirection, ref Buffer<SweepQueryHit, Inline8<SweepQueryHit>> allHits, float projectileRange)
    {
        if (_onlyAsking || Board.Animals.Count == 0 || _bullet == null)
            return;
        double length = projectileRange;
        for (int i = 0; i < allHits.Count; i++)
        {
            double d = Vector3D.Distance(allHits[i].Position, transform.Position);
            if (d > 1.5 && d < length)
            {
                length = d;
                break;
            }
        }
        var who = _shooter?.CompositionData == null ? null : ServerSide.Holder(_shooter);
        Board.Shots.Enqueue(new Shot(transform.Position, projectileDirection, length, Damage(_bullet, Body), Damage(_bullet, Head), who, false));
    }

    private static void BlastPostfix(ExplosionHit explosion)
    {
        if (Board.Animals.Count == 0)
            return;
        var kind = explosion.Definition.DamageTypeToDamage.Keys.FirstOrDefault(k => k.Guid == Body);
        Board.Blasts.Enqueue(new Blast(explosion.Center, explosion.Definition.ExplosionRadius * explosion.Definition.BlastWaveCoefficient, d => kind == null ? 0 : explosion.GetDamageFromDamageType(kind, (float)d)));
    }

    private static double Damage(ProjectileDefinition bullet, Guid kind)
    {
        foreach (var (k, v) in bullet.DamageTypeToDamage)
            if (k.Guid == kind)
                return v;
        return 25;
    }
}
