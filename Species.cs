namespace SE2AnimalsOfVerdure;

public enum Species { Lupraxi, Tigrathul, Bovahex, Gazelith, Simiwisp, Glacilop }

/// <summary>What one kind of animal is like. Lengths in metres, speeds as multiples of the player's running speed.</summary>
public sealed record Traits(Species Kind, float Health, double Run, double Walk, bool Predator, bool Arctic,
    // the body as a capsule for bullets: height of its axis, half its length, its thickness; then the head
    double Height, double HalfLength, double Girth, double HeadHeight, double HeadForward, double HeadGirth,
    double Reach, double AttackEvery, double DamageFactor)
{
    /// <summary>
    /// Health: the game's own fighting NPCs of the player's size have 125. An animal of that size gets half; the largest
    /// just under all of it.
    /// </summary>
    public static readonly Traits[] All =
    [
        new(Species.Lupraxi, 30, 1.45, 1.3, true, false, .68, .5, .24, .8, .62, .2, 1.5, 2.0, 1),
        new(Species.Tigrathul, 60, 1.75, 1.5, true, false, 1.08, .7, .3, 1.02, 1.0, .27, 2.1, 1.7, 2),
        new(Species.Bovahex, 120, .7, .8, false, false, 1.85, 1.3, .65, 2.4, 1.8, .4, 0, 9, 0),
        new(Species.Gazelith, 55, 4, 1.0, false, false, 1.15, .75, .35, 1.75, .95, .2, 0, 9, 0),
        new(Species.Simiwisp, 40, 0, .6, false, false, .48, .05, .2, .77, .1, .17, 1.3, 1.1, 4),
        new(Species.Glacilop, 10, 1.1, .8, false, true, .19, .13, .11, .28, .17, .09, 0, 9, 0),
    ];

    public static Traits Of(Species s) => All[(int)s];
    public double RunSpeed(double player) => Kind == Species.Simiwisp ? 20 : Run * player;
}
