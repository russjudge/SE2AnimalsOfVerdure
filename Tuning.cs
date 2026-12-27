using System.Text.Json;

namespace SE2AnimalsOfVerdure;

/// <summary>Numbers to play with while the game runs: tuning.json beside the DLL, read again when it changes.</summary>
public sealed record Tuning
{
    /// <summary>m/s. What the animals take the player's running speed to be until a faster one is measured.</summary>
    public double PlayerRunSpeed { get; init; } = 6.5;
    /// <summary>Metres from the player: animals appear between the first two and are gone beyond the last.</summary>
    public double AppearFrom { get; init; } = 130;
    public double AppearTo { get; init; } = 330;
    public double GoneBeyond { get; init; } = 500;
    /// <summary>How far above the ground the player may be for animals to appear.</summary>
    public double MaxAltitude { get; init; } = 250;
    public int GrazingHerds { get; init; } = 3;
    public int Glacilops { get; init; } = 16;
    /// <summary>Minutes between attacks on the player by Lupraxi packs: at least the first, plus a random part averaging the second.</summary>
    public double LupraxiMinutes { get; init; } = 16;
    public double LupraxiExtraMinutes { get; init; } = 14;
    /// <summary>One gap in this many is a short one (5 to 15 minutes).</summary>
    public int LupraxiShortGapOneIn { get; init; } = 15;
    public double TigrathulMinutes { get; init; } = 22;
    public double TigrathulExtraMinutes { get; init; } = 20;
    /// <summary>Minutes a predator species stays away after a kill, from and to.</summary>
    public double FedMinutesFrom { get; init; } = 62;
    public double FedMinutesTo { get; init; } = 95;
    /// <summary>Hours on Verdure until a Simiwisp turns up, on average.</summary>
    public double SimiwispHours { get; init; } = 3;
    /// <summary>Health taken per hit of a Lupraxi. A Tigrathul takes twice, a Simiwisp four times as much.</summary>
    public double LupraxiDamage { get; init; } = 5;
    public double SoundVolume { get; init; } = 1;
    public bool Blood { get; init; } = true;
    public bool Animals { get; init; } = true;

    public static volatile Tuning Current = new();
    private static DateTime _read;

    /// <summary>What to log, if the file changed.</summary>
    public static string? Refresh(string file)
    {
        try
        {
            var at = File.Exists(file) ? File.GetLastWriteTimeUtc(file) : default;
            if (at == _read)
                return null;
            _read = at;
            if (at == default)
            {
                Current = new Tuning();
                return "tuning.json is gone; back to the built-in numbers.";
            }
            var t = JsonSerializer.Deserialize<Tuning>(File.ReadAllText(file), new JsonSerializerOptions { PropertyNameCaseInsensitive = true, ReadCommentHandling = JsonCommentHandling.Skip, AllowTrailingCommas = true }) ?? new Tuning();
            if (!(t.PlayerRunSpeed > 0 && t.AppearFrom > 0 && t.AppearTo > t.AppearFrom && t.GoneBeyond > t.AppearTo && t.LupraxiMinutes >= 0 && t.TigrathulMinutes >= 0 && t.LupraxiExtraMinutes >= 0
                  && t.TigrathulExtraMinutes >= 0 && t.LupraxiShortGapOneIn > 0 && t.FedMinutesFrom >= 0 && t.FedMinutesTo >= t.FedMinutesFrom && t.SimiwispHours > 0 && t.LupraxiDamage >= 0 && t.SoundVolume >= 0 && t.GrazingHerds is >= 0 and <= 8 && t.Glacilops is >= 0 and <= 60))
                return "tuning.json holds a number that makes no sense; keeping the previous ones.";
            Current = t;
            return $"Tuning: {t}";
        }
        catch (Exception e) when (e is IOException or JsonException or UnauthorizedAccessException)
        {
            return $"tuning.json can't be read, keeping the previous numbers: {e.Message}";
        }
    }
}
