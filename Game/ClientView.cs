using Keen.VRage.Library.Utils;
using Keen.VRage.Library.Definitions;
using System.Diagnostics;
using Keen.Game2.Client.GameSystems.PlayerControl;
using Keen.Game2.Simulation.WorldObjects.Characters;
using Keen.VRage.Core;
using Keen.VRage.Core.Game.Data;
using Keen.VRage.Core.Game.Systems;
using Keen.VRage.Library.Filesystem;
using Keen.VRage.Library.Mathematics;
using Keen.VRage.Library.Memory;
using Keen.VRage.Render.Contracts;
using Keen.VRage.Render.Data;
using Keen.VRage.Render.EngineComponents;
using SE2Core;

namespace SE2AnimalsOfVerdure.Game;

/// <summary>Draws and moves what the server's animals do: models, movements, blood and sounds. Client thread only.</summary>
internal static class ClientView
{
    private sealed class Look
    {
        public Species Kind;
        public required Rig Rig;
        public RootEntity Root;
        public ModelEntity Model;
        public Vector3D At, Last;
        public Vector3D Velocity;
        public Vector3 Up, Facing;
        public Rig.Clip? Now, Before;
        public float Time, TimeBefore, Mix = 1;
        public int Count = -1;
        public float Yaw;
        public bool Seen;
        public Quaternion[] Turns = [], Whole = [];
        public Vector3[] Places = [];
        public Vector3 Shift;
        public int Step;
        public float Patter;
    }

    private static readonly Dictionary<int, Look> Looks = new();
    private static readonly Rig?[] Rigs = new Rig?[6];
    private static readonly Stopwatch Clock = Stopwatch.StartNew();
    private static readonly Random Chance = new();
    private static Session? _client;
    private static ClientPlayersSessionComponent? _players;
    private static double _last;
    private static bool _exiting, _said;
    private static int _errors;

    public static void Tick(Session client)
    {
        if (_exiting || _errors >= 10)
            return;
        try
        {
            if (!ReferenceEquals(client, _client))
            {
                Leave();
                _client = client;
                _players = client.SessionComponents.Components.OfType<ClientPlayersSessionComponent>().FirstOrDefault();
            }
            double now = Clock.Elapsed.TotalSeconds;
            float dt = (float)Math.Clamp(now - _last, 0, .1);
            _last = now;
            var camera = See();
            Draw(dt);
            BloodView.Tick(dt);
            if (camera is not { } c)
                return;
            while (Board.Events.TryDequeue(out var e))
            {
                if (e.What != Happening.Sound && Content.Ready && Vector3D.Distance(e.At, c.Position) < 150)
                    BloodView.Add(e);
                Hooks.Sounds.Run(() => Voices.Play(e.Sound, e.At, e.Loud, c.Position, c.Orientation, e.Who));
            }
            Hooks.Sounds.Run(() => Voices.Update(c.Position, c.Orientation));
        }
        catch (Exception e)
        {
            Log.Write($"Drawing the animals failed: {e}");
            if (++_errors == 10)
            {
                Leave();
                Log.Write("Too many errors: animals are no longer drawn.");
            }
        }
    }

    /// <summary>Tells the server's side where the player is and looks, and returns the camera.</summary>
    private static WorldTransform? See()
    {
        var player = _players?.LocalPlayerController;
        var body = player?.GetTopObservableEntity();
        var eye = player?.CameraSystem?.RenderCameraEntity;
        if (body?.CompositionData == null || eye?.CompositionData == null)
        {
            Board.Player = null;
            return null;
        }
        var camera = eye.Data.GetWorldTransform();
        Board.Player = new PlayerView(body.Data.GetWorldTransform().Position, camera.Position, Vector3.Transform(Vector3.Forward, camera.Orientation), body.TryGet<CharacterComponent>() != null);
        return camera;
    }

    private static void Draw(float dt)
    {
        var animals = Board.Animals;
        if (!Content.Ready || animals.Count == 0 && Looks.Count == 0)
            return;
        foreach (var l in Looks.Values)
            l.Seen = false;
        int made = 0;
        for (int i = 0; i < animals.Count; i++)
        {
            var s = animals[i];
            if (!Looks.TryGetValue(s.Id, out var l))
            {
                if (made++ >= 2)
                    continue; // a herd appears over a few frames
                l = Make(s);
                Looks[s.Id] = l;
            }
            l.Seen = true;
            Follow(l, s, dt);
            int voice = -(s.Id + 1);
            var mouth = l.At;
            Hooks.Sounds.Run(() => Voices.Move(voice, mouth)); // what it is saying goes along with it
            Animate(l, s, dt);
            Show(l);
        }
        List<int>? gone = null;
        foreach (var (id, l) in Looks)
            if (!l.Seen)
                (gone ??= new()).Add(id);
        if (gone != null)
            foreach (int id in gone)
            {
                Remove(Looks[id]);
                Looks.Remove(id);
            }
    }

    private static Look Make(in Shown s)
    {
        var rig = Rigs[(int)s.Kind] ??= Rig.Read(Path.Combine(Content.Folder, s.Kind + ".anim"));
        int n = rig.Bones.Length;
        var l = new Look { Kind = s.Kind, Rig = rig, At = s.At, Last = s.At, Up = s.Up, Facing = s.Facing, Turns = new Quaternion[n], Whole = new Quaternion[n], Places = new Vector3[n] };
        Array.Fill(l.Turns, new Quaternion(0, 0, 0, 1));
        var pose = new WorldTransform(s.At, Rig.Facing(s.Facing, s.Up));
        var contracts = RenderEngineComponent.Instance.RenderContracts;
        l.Root = contracts.CreateRootEntity("Animal " + s.Kind, in pose);
        Guid model = Content.Model(s.Kind.ToString());
        l.Model = contracts.CreateModelEntity("Animal " + s.Kind, new ResourceHandle(in model), RelativeTransform.Identity, l.Root, RenderFlags.Visible);
        l.Time = (float)Chance.NextDouble() * 3;
        if (!_said)
        {
            _said = true;
            Log.Write($"First animal drawn: {s.Kind}, {n} bones.");
        }
        return l;
    }

    /// <summary>The server ticks at its own pace; between its reports the animal keeps moving as it did.</summary>
    private static void Follow(Look l, in Shown s, float dt)
    {
        if (dt <= 0)
            return;
        var velocity = s.Speed < .02 ? new Vector3D(0, 0, 0) : (s.At - l.Last) / dt;
        l.Last = s.At;
        if (velocity.Length() < 45)
            l.Velocity += (velocity - l.Velocity) * Math.Min(1, dt * 8);
        l.At += l.Velocity * dt;
        var off = s.At - l.At;
        l.At = off.Length() > 6 ? s.At : l.At + off * (1 - Math.Exp(-14 * dt));
        float k = 1 - MathF.Exp(-10 * dt);
        l.Up = Vector3.Normalize(l.Up + (s.Up - l.Up) * k);
        var facing = l.Facing + (s.Facing - l.Facing) * k;
        l.Facing = facing.Length() < .05f ? s.Facing : Vector3.Normalize(facing);
    }

    private static void Animate(Look l, in Shown s, float dt)
    {
        var rig = l.Rig;
        string name;
        float rate = 1;
        if (s.Clip != "")
            name = s.Clip;
        else if (s.Airborne)
            name = s.Speed > 5 ? "fly" : "hover";
        else if (s.Crouches)
        {
            // Standing still it holds the pose, a paw in the air.
            name = "stalk";
            rate = Math.Min((float)s.Speed / Math.Max(rig.Get("stalk").Speed, .1f), 2.4f);
        }
        else if (s.Speed < .12)
            name = "idle";
        else
        {
            // Walk up to where the two gaits meet, then run; the steps keep pace with the ground.
            float walk = rig.Get("walk").Speed, run = rig.Get("run").Speed;
            bool runs = rig.Clips.ContainsKey("run") && s.Speed > (l.Now?.Name == "run" ? .85 : 1) * Math.Sqrt(walk * run) * 1.15;
            name = runs ? "run" : "walk";
            rate = Math.Clamp((float)s.Speed / Math.Max(runs ? run : walk, .1f), .4f, 2.6f);
        }
        var clip = rig.Get(name);
        bool again = !clip.Loops && s.ClipCount != l.Count && s.Clip != "";
        if (!ReferenceEquals(clip, l.Now) || again)
        {
            if (l.Now != null)
                (l.Before, l.TimeBefore, l.Mix) = (l.Now, l.Time, 0);
            bool gait = clip.Name is "walk" or "run" or "stalk" && l.Now?.Name is "walk" or "run" or "stalk";
            l.Time = gait ? l.Time / l.Now!.Seconds * clip.Seconds : clip.Loops && l.Now == null ? l.Time : 0;
            l.Now = clip;
            l.Count = s.ClipCount;
        }
        l.Time += dt * rate;
        l.TimeBefore += dt;
        l.Mix = Math.Min(1, l.Mix + dt / (clip.Name is "bite" or "swipe" or "strike" ? .09f : .22f));
        float ease = l.Mix * l.Mix * (3 - 2 * l.Mix);
        if (l.Mix < 1 && l.Before != null)
        {
            rig.Sample(l.Before, l.TimeBefore, 1, l.Turns, ref l.Shift);
            rig.Sample(clip, l.Time, ease, l.Turns, ref l.Shift);
        }
        else
            rig.Sample(clip, l.Time, 1, l.Turns, ref l.Shift);
        // It watches the player from the corner of its eye.
        float yaw = 0;
        if (s.LookAt is { } what && clip.Name is "idle" or "hover" or "walk")
        {
            var way = (Vector3)(s.LookAt!.Value - l.At);
            var right = Vector3.Cross(l.Facing, l.Up);
            yaw = MathF.Atan2(-Vector3.Dot(way, right), Vector3.Dot(way, l.Facing));
            yaw = MathF.Abs(yaw) > 2.3f ? 0 : Math.Clamp(yaw, -1.15f, 1.15f);
        }
        l.Yaw += (yaw - l.Yaw) * (1 - MathF.Exp(-4 * dt));
        if (MathF.Abs(l.Yaw) > .01f)
            foreach (int b in new[] { rig.Neck, rig.Head })
                if (b >= 0)
                    l.Turns[b] = Rig.Times(l.Turns[b], new Quaternion(0, MathF.Sin(l.Yaw / 4), 0, MathF.Cos(l.Yaw / 4)));
        rig.Solve(l.Turns, l.Shift, l.Places, l.Whole);
        bool moves = clip.Name is "walk" or "run" or "stalk" && s.Speed > .3;
        if (Hearing.PatterSeconds(s.Kind) is var patter and > 0)
        {
            // Its paws: a recording of several steps that goes along with it, and ends when it stands.
            int who = s.Id + 1;
            var at = l.At;
            if (!moves)
            {
                if (l.Patter > 0)
                    Hooks.Sounds.Run(() => Voices.Hush(who));
                l.Patter = 0;
                return;
            }
            Hooks.Sounds.Run(() => Voices.Move(who, at));
            float pace = clip.Name == "run" ? 1.3f : 1;
            if ((l.Patter -= dt * pace) > 0)
                return;
            l.Patter = (float)patter;
            Board.Events.Enqueue(new Event(Happening.Sound, at, default, default, 0, Hearing.Patter(s.Kind), Hearing.PatterLoud(s.Kind) * clip.Name switch { "run" => .3, "stalk" => .07, _ => .18 }, who));
            return;
        }
        if (clip.Name is not ("walk" or "run" or "stalk") || s.Kind == Species.Glacilop && s.Speed < 1)
            return;
        int step = (int)(l.Time / clip.Seconds * (s.Kind == Species.Bovahex ? 3 : 2));
        if (step == l.Step)
            return;
        l.Step = step;
        bool heavy = s.Kind == Species.Bovahex;
        double loud = (heavy ? .55 : s.Kind == Species.Tigrathul ? .2 : .13) * (clip.Name switch { "run" => 1.6, "stalk" => .3, _ => 1 });
        Board.Events.Enqueue(new Event(Happening.Sound, l.At, default, default, 0, $"step_{(heavy ? "heavy" : "light")}{1 + step % 2}", loud));
    }

    private static void Show(Look l)
    {
        var pose = new WorldTransform(l.At, Rig.Facing(l.Facing, l.Up));
        l.Root.UpdateTransform(in pose);
        int n = l.Places.Length;
        // The renderer takes the buffer over and gives it back to the pool itself.
        var bones = Keen.VRage.Library.Memory.Buffer.CreateCleared<Matrix>(n, Allocator.Pool);
        for (int i = 0; i < n; i++)
        {
            var m = Matrix.CreateFromQuaternion(l.Whole[i]);
            m.Translation = l.Places[i];
            bones[i] = m;
        }
        l.Model.SetBoneTransformations(bones);
    }

    private static void Remove(Look l)
    {
        if (l.Model.IsValid)
            l.Model.Dispose();
        if (l.Root.IsValid)
            l.Root.Dispose();
    }

    public static void Leave()
    {
        foreach (var l in Looks.Values)
            Remove(l);
        Looks.Clear();
        BloodView.Leave();
        Hooks.Sounds.Run(Voices.Quiet);
        _client = null;
        _players = null;
        Board.Player = null;
    }

    /// <summary>The game is about to quit: the renderer still listens now, soon it doesn't. Nothing is made after this.</summary>
    public static void Exit()
    {
        _exiting = true;
        Leave();
        Hooks.Sounds.Run(Voices.Exit);
    }
}
