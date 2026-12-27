using Keen.VRage.Core;
using Keen.VRage.Core.Input;
using Keen.VRage.DCS.Scenes;
using Keen.VRage.Input;
using Keen.VRage.Library.Utils;
using SE2Core;

namespace SE2AnimalsOfVerdure.Game;

/// <summary>
/// The plugin's features and every game hook/member each one needs. SE2Core checks everything exists before
/// patching, then patches only complete features (one ON/OFF log line each).
///
///   Models  - the animals' models and materials, added to the game's world definitions as they load.
///   Life    - the server tick that runs the animals.
///   Shots   - bullets that hit animals and scare them. Blasts - the same for explosions.
///   Trees   - where trees and rocks are, for the animals to go around.
///   View    - the client tick that draws them.
///   Sounds  - their voices.
///   Keys    - two keys for testing.
/// </summary>
[FeatureDeclarations]
internal static class Hooks
{
    public static Feature Models = null!, Life = null!, Shots = null!, Blasts = null!, View = null!, Trees = null!, Sounds = null!, Keys = null!;

    public static void Declare()
    {
        Models = Feature.Define("Animal models", Content.Declare);
        Life = Feature.Define("Animals", f => f.Prefix(typeof(Scene), "Tick", typeof(Hooks), nameof(SceneTickPrefix)), Models);
        Trees = Feature.Define("Animals go around trees", Woods.Declare, Life);
        Shots = Feature.Define("Animals can be shot", Gunfire.Declare, Life);
        Blasts = Feature.Define("Animals feel explosions", Gunfire.DeclareBlasts, Life);
        Sounds = Feature.Define("Animal sounds", Voices.Declare, Life);
        View = Feature.Define("Animals are drawn", f => f.Postfix(typeof(Scene), "Tick", typeof(Hooks), nameof(SceneTickPostfix)), Life);
        Keys = Feature.Define("Test keys", _ => { }, Life);
    }

    private const string SummonDefault = "Keyboard::Numpad7", ClearDefault = "Keyboard::Numpad8";
    private static readonly DigitalInput SummonKey = PluginKeys.Get("summon", SummonDefault), ClearKey = PluginKeys.Get("clear", ClearDefault);
    private static bool _watchingExit, _watchingKeys, _summonDown, _clearDown;

    /// <summary>Engine thread, 1 Hz (called by the plugin's pump).</summary>
    public static void Tick()
    {
        if (!_watchingExit)
        {
            _watchingExit = true;
            Singleton<VRageCore>.Instance.OnApplicationExiting += OnExit;
        }
        if (Tuning.Refresh(Path.Combine(Path.GetDirectoryName(typeof(Hooks).Assembly.Location) ?? AppContext.BaseDirectory, "tuning.json")) is { } news)
            Log.Write(news);
        // The main window exists: the game's input is up.
        if (!_watchingKeys && Keys.On && Sessions.Client != null)
        {
            _watchingKeys = true;
            Singleton<InputDeviceManager>.Instance.OnBeforeProcessInput += OnInput;
            Log.Write($"Test keys: {PluginKeys.Label("summon", SummonDefault)} = the next animal, {PluginKeys.Label("clear", ClearDefault)} = all gone.");
        }
        if (Sessions.Server == null || !Life.On)
            ServerSide.Leave();
        if (Sessions.Client == null || !View.On)
            ClientView.Leave();
    }

    private static void OnInput(InputDeviceManager devices) => Keys.Run(() =>
    {
        if (devices.Keyboard is not { } kb)
            return;
        bool summon = kb.GetDigitalState(SummonKey), clear = kb.GetDigitalState(ClearKey);
        if (summon && !_summonDown)
            Board.Orders.Enqueue(new Order(false));
        if (clear && !_clearDown)
            Board.Orders.Enqueue(new Order(true));
        (_summonDown, _clearDown) = (summon, clear);
    });

    /// <summary>The game's own announcement that it quits, before it takes anything apart. Must never stop it from quitting.</summary>
    private static void OnExit()
    {
        try { ClientView.Exit(); }
        catch (Exception e) { Log.Write($"Cleaning up at exit failed: {e.Message}"); }
    }

    /// <summary>Every scene tick (client, server and others). Must stay cheap for scenes that aren't ours.</summary>
    private static void SceneTickPrefix(Scene __instance)
    {
        var server = Sessions.Server;
        if (server != null && ReferenceEquals(__instance, server.Scene))
            ServerSide.Tick(server);
    }

    private static void SceneTickPostfix(Scene __instance)
    {
        var client = Sessions.Client;
        if (client != null && ReferenceEquals(__instance, client.Scene))
            ClientView.Tick(client);
    }
}
