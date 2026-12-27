using System.Reflection;
using System.Runtime.InteropServices;
using FMOD;
using Keen.VRage.Library.Mathematics;
using SE2Core;

namespace SE2AnimalsOfVerdure.Game;

/// <summary>
/// Plays our own sound files through the game's sound engine (FMOD), at the game's master volume. How loud and from which
/// side is worked out here from the camera.
/// </summary>
internal static class Voices
{
    private static PropertyInfo? _instance;
    private static FieldInfo? _core, _options;
    private static nint _made;
    private static readonly Dictionary<string, Sound> Sounds = new();
    private static readonly List<(Channel Channel, Vector3D At, double Loud, string Name, int Who)> Playing = new();
    private static readonly Random Chance = new();
    private static bool _failed;

    public static void Declare(Feature f)
    {
        var manager = typeof(FMOD.System).Assembly.GetType("Keen.VRage.Audio.AudioManager");
        _instance = manager?.GetProperty("Instance", BindingFlags.Static | BindingFlags.Public | BindingFlags.NonPublic | BindingFlags.FlattenHierarchy);
        f.Need("AudioManager.Instance", () => _instance != null);
        _core = f.NeedField("Keen.VRage.Audio.AudioManager", "_coreSystem");
        _options = f.NeedField("Keen.VRage.Audio.AudioManager", "_audioOptionsPart");
    }

    private static FMOD.System? Engine(out float volume)
    {
        volume = 1;
        if (_instance!.GetValue(null) is not { } manager || _core!.GetValue(manager) is not FMOD.System system || system.handle == 0)
            return null;
        if (_options!.GetValue(manager) is { } options && Bind.ReadAs<float>(options, "MasterBusVolume") is var v and >= 0 and <= 1)
            volume = v;
        return system;
    }

    public static void Play(string name, Vector3D at, double loud, Vector3D ear, Quaternion head, int who = 0)
    {
        if (_failed || Vector3D.Distance(at, ear) > Hearing.Reach(name, loud) || Playing.Count > 28 || Engine(out float master) is not { } system)
            return;
        if (system.handle != _made)
        {
            // The game started its sound engine anew: what was made in the old one is gone with it.
            Sounds.Clear();
            Playing.Clear();
            _made = system.handle;
            Load(system);
        }
        if (who < 0)
            Hush(who); // one voice: what it was saying ends
        if (!Sounds.TryGetValue(name, out var sound) || system.playSound(sound, default, true, out var channel) != RESULT.OK)
            return;
        float pitch = (float)(.94 + Chance.NextDouble() * .12);
        channel.setPitch(pitch);
        Place(channel, name, at, loud, ear, head, master);
        channel.setPaused(false);
        Playing.Add((channel, at, loud, name, who));
    }

    /// <summary>What this animal's own lasting sound comes from has moved.</summary>
    public static void Move(int who, Vector3D at)
    {
        if (Playing.Count == 0)
            return;
        for (int i = 0; i < Playing.Count; i++)
            if (Playing[i].Who == who)
                Playing[i] = Playing[i] with { At = at };
    }

    /// <summary>Its lasting sound ends now.</summary>
    public static void Hush(int who)
    {
        if (_instance == null || Engine(out _) is not { } system || system.handle != _made)
            return;
        for (int i = Playing.Count - 1; i >= 0; i--)
            if (Playing[i].Who == who)
            {
                Playing[i].Channel.stop();
                Playing.RemoveAt(i);
            }
    }

    public static void Update(Vector3D ear, Quaternion head)
    {
        if (Playing.Count == 0)
            return;
        if (Engine(out float master) is not { } system || system.handle != _made)
        {
            Playing.Clear();
            return;
        }
        for (int i = Playing.Count - 1; i >= 0; i--)
        {
            var (channel, at, loud, name, _) = Playing[i];
            if (channel.isPlaying(out bool on) != RESULT.OK || !on)
                Playing.RemoveAt(i);
            else
                Place(channel, name, at, loud, ear, head, master);
        }
    }

    private static void Place(Channel channel, string name, Vector3D at, double loud, Vector3D ear, Quaternion head, float master)
    {
        var way = at - ear;
        double d = way.Length(), volume = Hearing.Volume(name, loud, d);
        var right = Vector3.Transform(Vector3.Right, head);
        double side = d < .5 ? 0 : Vector3D.Dot(way / d, (Vector3D)right) * Math.Min(1, d / 3);
        channel.setVolume((float)(volume * master * Tuning.Current.SoundVolume));
        channel.setPan((float)(side * .85));
        channel.setLowPassGain((float)Math.Clamp(1.15 - d / 260, .25, 1)); // far away sounds dull
    }

    private static void Load(FMOD.System system)
    {
        var folder = Path.Combine(Content.Folder, "Sounds");
        if (!Directory.Exists(folder))
        {
            _failed = true;
            Log.Write("No sounds: Content\\Animals\\Sounds is missing.");
            return;
        }
        RESULT last = RESULT.OK;
        foreach (var file in Directory.GetFiles(folder, "*.wav"))
        {
            var data = File.ReadAllBytes(file);
            var info = new CREATESOUNDEXINFO { cbsize = Marshal.SizeOf<CREATESOUNDEXINFO>(), length = (uint)data.Length };
            var result = system.createSound(data, MODE.OPENMEMORY | MODE.CREATESAMPLE | MODE._2D | MODE.LOOP_OFF, ref info, out var sound);
            if (result == RESULT.OK)
                Sounds[Path.GetFileNameWithoutExtension(file)] = sound;
            else
                last = result;
        }
        _failed = Sounds.Count == 0;
        Log.Write($"{Sounds.Count} sounds loaded{(last == RESULT.OK ? "" : $", some failed: {last}")}.");
    }

    public static void Quiet()
    {
        if (Playing.Count > 0 && _instance != null && Engine(out _) is { } system && system.handle == _made)
            foreach (var p in Playing)
                p.Channel.stop();
        Playing.Clear();
    }

    /// <summary>The game is about to quit.</summary>
    public static void Exit()
    {
        Quiet();
        if (_instance != null && Engine(out _) is { } system && system.handle == _made)
            foreach (var s in Sounds.Values)
                s.release();
        Sounds.Clear();
        _failed = true;
    }
}
