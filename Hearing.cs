namespace SE2AnimalsOfVerdure;

/// <summary>How loud something is from how far away.</summary>
public static class Hearing
{
    /// <summary>Metres. Steps and wings can't be heard from further away.</summary>
    public const double StepReach = 20;

    /// <summary>Seconds. The paws of these are one recording of several steps, played again as long as it moves. 0: single steps.</summary>
    public static double PatterSeconds(Species kind) => kind switch { Species.Lupraxi or Species.Simiwisp or Species.Glacilop => 1.29, Species.Tigrathul => 1.4, _ => 0 };

    /// <summary>The recording of its steps. Simiwisp and Glacilop walk and run to the Lupraxi's.</summary>
    public static string Patter(Species kind) => kind == Species.Tigrathul ? "step_tigrathul" : "step_lupraxi";

    /// <summary>How loud its steps are next to a Lupraxi's.</summary>
    public static double PatterLoud(Species kind) => kind switch { Species.Tigrathul => 1.3, Species.Simiwisp => .8, Species.Glacilop => .6, _ => 1 };

    public static bool IsMovement(string sound) => sound.StartsWith("step_") || sound == "simiwisp_flap";
    public static double Reach(string sound, double loud) => IsMovement(sound) ? StepReach : 220 * Math.Max(loud, .3);

    /// <summary>0 to 1. Voices: as loud as recorded up to 6 m times their loudness. Movements: soft even close by.</summary>
    public static double Volume(string sound, double loud, double metres)
    {
        if (IsMovement(sound))
        {
            double near = Math.Clamp(1 - metres / StepReach, 0, 1);
            return Math.Min(loud, 1) * .4 * near * near;
        }
        return Math.Min(1, 6 * loud / Math.Max(metres, 1)) * Math.Clamp((Reach(sound, loud) - metres) / 60, 0, 1);
    }
}
