// The behaviour without the game: a round planet of soft hills, half of it snow, and a player who wanders, shoots or dies.
//   dotnet Tests.dll <Content\Animals> <test> [seed]      one test
//   dotnet Tests.dll <Content\Animals>                    prints the names of the tests
// The board between the threads is static, so every test is a process of its own: run them side by side.
using System.Diagnostics;
using Keen.VRage.Library.Mathematics;
using SE2AnimalsOfVerdure;

int seed = args.Length > 2 ? int.Parse(args[2]) : 1, bad = 0;
var tests = new Dictionary<string, Action>
{
    ["maths"] = Maths, ["clips"] = Clips, ["grazers"] = Grazers, ["arctic"] = Arctic, ["gunfire"] = Shooting, ["wolves"] = Wolves, ["wolfhurt"] = WolfHurt, ["tiger"] = Tiger,
    ["huntherd"] = HuntHerd, ["friend"] = Friend, ["traitor"] = Traitor, ["defender"] = Defender, ["rarity"] = Rarity, ["npc"] = Npc, ["cost"] = Cost, ["stalk"] = Stalking, ["walls"] = Walls, ["feet"] = Feet, ["wisp"] = Wisp, ["sound"] = Sounds, ["caught"] = Caught,
};
if (args.Length < 2) { Console.WriteLine(string.Join(' ', tests.Keys)); return 0; }
var watch = Stopwatch.StartNew();
tests[args[1]]();
Console.WriteLine($"{(bad == 0 ? "PASS" : "FAIL")} {args[1]} (seed {seed}, {watch.Elapsed.TotalSeconds:0.0} s)");
return bad;

void Check(bool ok, string what) { if (!ok) bad++; Console.WriteLine($"  {(ok ? "ok  " : "BAD ")} {what}"); }

void Maths()
{
    var r = new Random(seed); float R() => (float)(r.NextDouble() * 2 - 1); double turn = 0, two = 0, face = 0, scale = 0;
    for (int i = 0; i < 2000; i++)
    {
        var a = Quaternion.Normalize(new Quaternion(R(), R(), R(), R())); var b = Quaternion.Normalize(new Quaternion(R(), R(), R(), R())); var v = new Vector3(R(), R(), R());
        turn = Math.Max(turn, Math.Max((Rig.Turn(a, v) - Vector3.Transform(v, a)).Length(), (Rig.Turn(a, v) - Vector3.Transform(v, Matrix.CreateFromQuaternion(a))).Length()));
        two = Math.Max(two, (Rig.Turn(Rig.Times(a, b), v) - Rig.Turn(a, Rig.Turn(b, v))).Length());
        var up = Vector3.Normalize(new Vector3(R(), R(), R())); var f = Vector3.Normalize(Vector3.Cross(up, v)); var q = Rig.Facing(f, up);
        face = Math.Max(face, Math.Max((Vector3.Transform(Vector3.Forward, q) - f).Length(), (Vector3.Transform(Vector3.Up, q) - up).Length()));
        var m = Matrix.CreateScale(new Vector3(1, 3, 1)) * Matrix.CreateFromQuaternion(a); m.Translation = b.X * v; scale = Math.Max(scale, (Vector3.Transform(Vector3.Up, m) - (Rig.Turn(a, Vector3.Up) * 3 + b.X * v)).Length());
    }
    Check(turn < 1e-4, $"turns as the game's own maths do ({turn:0.0e0})"); Check(two < 1e-4, "two turns in the right order"); Check(face < 2e-3, $"faces forward with its back up ({face:0.0e0})"); Check(scale < 1e-4, "stretched first, then turned, then moved");
}

void Clips()
{
    foreach (var t in Traits.All)
    {
        var rig = Rig.Read(Path.Combine(args[0], t.Kind + ".anim"));
        int n = rig.Bones.Length;
        var turns = new Quaternion[n]; var whole = new Quaternion[n]; var places = new Vector3[n]; Vector3 shift = default;
        rig.Sample(rig.Get("idle"), 0, 1, turns, ref shift); rig.Solve(turns, shift, places, whole);
        // Feet: the lowest bones. At rest they are near the ground, and no bone goes far below it in any living movement.
        float idle = places.Min(p => p.Y), low = 0, jump = 0;
        foreach (var c in rig.Clips.Values.Where(c => c.Name != "death"))
        {
            Vector3[]? last = null;
            for (float s = 0; s <= c.Seconds * (c.Loops ? 2 : 1); s += 1 / 60f)
            {
                rig.Sample(c, s, 1, turns, ref shift); rig.Solve(turns, shift, places, whole);
                low = Math.Min(low, places.Min(p => p.Y));
                if (last != null) for (int i = 0; i < n; i++) jump = Math.Max(jump, (places[i] - last[i]).Length());
                last = places.ToArray();
            }
        }
        var wanted = t.Kind == Species.Simiwisp ? new[] { "idle", "walk", "run", "hover", "fly", "greet", "call", "bite", "death" } : t.Predator ? ["idle", "walk", "run", "stalk", "bite", "call", "death"] : ["idle", "walk", "run", "graze", "call", "death"];
        Check(idle > -.02 * t.Height && idle < t.Height * .35 && low > -.12 * Math.Max(t.Height, .4) && wanted.All(rig.Clips.ContainsKey), $"{t.Kind}: {n} bones, lowest at rest {idle:0.00} m, lowest ever {low:0.00} m, most a bone moves in a frame {jump:0.00} m");
    }
}

void Grazers()
{
    var w = new World(seed, arctic: false);
    double far = 0, fastest = 0, off = 0; var kinds = new HashSet<Species>(); int most = 0; bool alone = false; var fled = new Dictionary<int, double>();
    int frozen = 0;
    w.Run(1200, () =>
    {
        foreach (var s in w.Zoo.Snapshot()) if (s.Clip == "call" && w.Zoo.Now > w.Zoo.Animals.First(a => a.Id == s.Id).ClipEnds) frozen++;
        foreach (var a in w.Zoo.Animals)
        {
            kinds.Add(a.Kind); far = Math.Max(far, w.Far(a)); if (a.Act == Act.Flee) fled[a.Id] = w.Zoo.Now; if (!a.Traits.Predator && w.Zoo.Now - fled.GetValueOrDefault(a.Id, -9) > 2) fastest = Math.Max(fastest, a.Speed);
            if (!a.Airborne && a.Tick > 60) off = Math.Max(off, Math.Abs(Vector3D.Dot(a.At - w.Surface(a.At), a.Up)));
            most = Math.Max(most, a.Group.Members.Count); alone |= a.Group.Members.Count == 1 && !a.Traits.Predator;
        }
    });
    Check(kinds.Contains(Species.Bovahex) && kinds.Contains(Species.Gazelith), $"both grazers appear: {string.Join(", ", kinds)}");
    Check(!kinds.Contains(Species.Glacilop), "no Glacilop outside the arctic");
    Check(frozen == 0, "nobody freezes at the end of a call");
    Check(most <= 10, $"largest herd {most}, some alone: {alone}");
    Check(far <= 520, $"none further than {far:0} m"); Check(off < .45, $"feet at most {off:0.00} m off the ground"); Check(fastest < 4.5, $"undisturbed they walk, at most {fastest:0.0} m/s");
}

void Arctic()
{
    var w = new World(seed, arctic: true); var kinds = new HashSet<Species>(); int count = 0;
    w.Zoo.Tuning = new Tuning { SimiwispHours = 1e6 };
    w.Run(900, () => { foreach (var a in w.Zoo.Animals) kinds.Add(a.Kind); count = Math.Max(count, w.Zoo.Animals.Count); });
    Check(kinds.SetEquals([Species.Glacilop]), $"only Glacilops in the arctic: {string.Join(", ", kinds)}"); Check(count >= 14, $"very common: {count} at once");
}

void Shooting()
{
    var w = new World(seed, false); w.Zoo.Tuning = Quiet(); w.Summon(Species.Gazelith); w.Summon(Species.Bovahex); w.Run(60);
    var herd = w.Zoo.Animals.Where(a => !a.Traits.Predator).ToList(); var start = herd.ToDictionary(a => a, a => w.Far(a)); var top = new Dictionary<Species, double>();
    Board.Gunfire.Enqueue(w.Player.Feet);
    int ran = 0; w.Run(8, () => { foreach (var a in herd) top[a.Kind] = Math.Max(top.GetValueOrDefault(a.Kind), a.Speed); });
    foreach (var a in herd) if (start[a] < 240 && w.Far(a) > start[a] + 4) ran++;
    Check(ran >= herd.Count(a => start[a] < 240) * .9, $"{ran} of {herd.Count(a => start[a] < 240)} within earshot ran away");
    foreach (var (k, v) in top) Check(k == Species.Bovahex ? v < 6.5 : v > 6.5 * 3.4 && v < 6.5 * 4.2, $"{k} at most {v:0.0} m/s, the player runs 6.5");
    // A bullet at one of them
    var one = herd.Where(a => a.Alive).OrderBy(w.Far).First(); var from = one.Middle + one.Up * .3 + Vector3D.Cross(one.Up, one.Facing) * 30; int blood = 0;
    Board.Events.Clear(); Board.Shots.Enqueue(new Shot(from, (Vector3)Vector3D.Normalize(one.Middle - from), 100, 33, 100, w.Player.Body, false)); w.Zoo.Step(w.People, false);
    while (Board.Events.TryDequeue(out var e)) if (e.What != Happening.Sound) blood++;
    Check(one.Health < one.Traits.Health && blood > 0, $"a bullet hurts it ({one.Traits.Health} -> {one.Health}) and draws blood");
}

void Wolves()
{
    var w = new World(seed, false); w.Zoo.Tuning = Quiet(); w.Summon(Species.Lupraxi); int pack = w.Zoo.Animals.Count; double fast = 0, dead = 0; int alone = 0;
    w.Run(120, () => { foreach (var a in w.Zoo.Animals) fast = Math.Max(fast, a.Speed); if (!w.Player.Alive && dead == 0) dead = w.Zoo.Now; alone = Math.Max(alone, w.Zoo.Animals.Count(a => a.Act == Act.Hunt)); });
    Check(pack is 3 or 4 && alone >= 3, $"a pack of {pack}, {alone} attack together"); Check(fast > 6.5 * 1.2, $"faster than the player: {fast:0.0} m/s");
    Check(w.PlayerHits > 5 && !w.Player.Alive, $"{w.PlayerHits} bites, the player dies after {dead:0} s; {w.Biggest} per bite"); Check(w.Zoo.Animals.Where(a => a.Traits.Predator).All(a => a.Act == Act.Flee), "after the kill they all run off");
    w.Player.Alive = true; w.PlayerHealth = 100; w.PlayerHits = 0; w.Zoo.Tuning = new Tuning { TigrathulMinutes = 9999, SimiwispHours = 1e6, LupraxiMinutes = 1, LupraxiExtraMinutes = 1 };
    double again = 0, t0 = w.Zoo.Now; w.Run(60 * 125, () => { if (again == 0 && w.Zoo.Animals.Any(a => a.Kind == Species.Lupraxi && a.Act == Act.Hunt)) again = w.Zoo.Now; });
    Check(again == 0 || again - t0 > 3600 - 130, $"no attack by them for more than an hour (next after {(again == 0 ? "more than 125" : ((again - dead) / 60).ToString("0"))} min)");
}

void WolfHurt()
{
    var w = new World(seed, false); w.Zoo.Tuning = Quiet(); w.Summon(Species.Lupraxi); w.Run(4);
    var one = w.Zoo.Animals[0]; w.Shoot(one, 5); w.Run(.1); Check(one.Act == Act.Flee && one.Alive, "an injured one runs off"); Check(w.Zoo.Animals.Count(a => a.Act is Act.Hunt or Act.Stalk) >= 2, "the others go on");
    foreach (var a in w.Zoo.Animals.Where(a => a != one).Skip(1).ToList()) w.Shoot(a, 100); w.Run(.2);
    Check(w.Zoo.Animals.Where(a => a.Alive).All(a => a.Act == Act.Flee), "the last one, unhurt, runs off too"); w.PlayerHits = 0; w.Run(60); Check(w.PlayerHits == 0, "and doesn't come back");
}

void Tiger()
{
    var w = new World(seed, false); w.Zoo.Tuning = Quiet(); w.Summon(Species.Tigrathul); var t = w.Zoo.Animals.Single(); var clips = new HashSet<string>(); double fast = 0;
    w.Run(3); w.Shoot(t, 20); w.Run(.1); Check(t.Act == Act.Hunt, "goes on attacking when hurt");
    w.PlayerHealth = 1e9; w.Run(40, () => { clips.Add(t.Clip); fast = Math.Max(fast, t.Speed); }); Check(w.Biggest == 10, $"twice a Lupraxi's damage: {w.Biggest}"); Check(clips.IsSupersetOf(["bite", "swipe", "strike"]), $"bites, claws and lashes: {string.Join(", ", clips)}");
    Check(fast > 6.5 * 1.5, $"faster than a Lupraxi: {fast:0.0} m/s"); w.Shoot(t, 15); w.Run(.1); Check(t.Act == Act.Flee, $"runs off below half ({t.Health} of {t.Traits.Health})");
}

void HuntHerd()
{
    int kills = 0, tries = 0, onPlayer = 0;
    for (int s = 0; s < 8; s++)
    {
        var w = new World(seed * 100 + s, false); w.Zoo.Tuning = Quiet(); w.Player.OnFoot = false; w.Run(40); w.Summon(s % 2 == 0 ? Species.Lupraxi : Species.Tigrathul); tries++;
        var hunter = w.Zoo.Animals[^1].Group; hunter.ForPlayer = false; w.Move(w.Player.Feet + Vector3D.Normalize(new Vector3D(1, 0, 0)) * 120);
        w.Run(240); onPlayer += w.PlayerHits; if (w.Zoo.Animals.Any(a => !a.Alive && a.Attacker is Animal) || w.Log.Any(l => l.Contains("made a kill"))) { kills++; var killer = w.Zoo.Animals.Where(a => !a.Alive).Select(a => a.Attacker).OfType<Animal>().FirstOrDefault()?.Group ?? hunter; Check(killer.Leaving, "ran off after its kill"); }
    }
    Check(kills >= 3, $"{kills} of {tries} hunts end in a kill of another animal"); Check(onPlayer == 0, "nobody bites a player in a vehicle");
}

void Npc()
{
    var w = new World(seed, false); w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.Player.OnFoot = false; w.Summon(Species.Lupraxi); var up = Vector3D.Normalize(w.Player.Feet);
    var npc = new Person { Body = "npc", Feet = w.Surface(w.Player.Feet + new Vector3D(40, 0, 20)) }; npc.Middle = npc.Feet + up; npc.Eyes = npc.Feet + up * 1.6; w.People.Add(npc); w.Run(120);
    Check(!npc.Alive && w.PlayerHits == 0, $"a pack kills one of the game's NPCs ({w.OtherHits} bites)"); Check(w.Log.Any(l => l.Contains("made a kill")), "and leaves");
}

void Friend()
{
    var w = new World(seed, false); w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.Summon(Species.Simiwisp); w.Summon(Species.Simiwisp); var a = w.Zoo.Animals.Single(); double near = 0, view = 0, n = 0, closest = 99, landed = 0; w.Walks = true;
    w.Run(600, () => { if (w.Zoo.Now < 5) return; n++; double d = Vector3D.Distance(a.At, w.Player.Feet); closest = Math.Min(closest, Vector3D.Distance(a.Middle, w.Player.Eyes)); if (d < 14) near++; if (!a.Airborne) landed++; var s = a.Middle - w.Player.Eyes; if (s.Length() < 3 && Vector3D.Dot(Vector3D.Normalize(s), (Vector3D)w.Player.Look) > .9) view++; });
    Check(near / n > .9, $"stays with the player {near / n:P0} of the time, never closer than {closest:0.0} m"); Check(closest > .9, "gives the player room"); Check(view / n < .02, $"in the way of the view {view / n:P1}"); Check(w.PlayerHits == 0, "harmless"); Console.WriteLine($"       on the ground {landed / n:P0}");
    a.At += a.Up * 5; a.Until = 0; w.Walks = false; w.Move(w.Player.Feet + Vector3D.Normalize(Vector3D.Cross(a.Up, new Vector3D(0, 0, 1))) * 200); double fast = 0; w.Run(15, () => fast = Math.Max(fast, a.Speed)); Check(fast is > 15 and <= 21, $"catches up at {fast:0.0} m/s"); Check(w.Far(a) < 14, "and is back");
}

void Traitor()
{
    var w = new World(seed, false); w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.Summon(Species.Simiwisp); w.Run(5); var a = w.Zoo.Animals.Single();
    var way = (Vector3)Vector3D.Normalize(a.Middle + a.Up * 1.0 - w.Player.Eyes); Board.Shots.Enqueue(new Shot(w.Player.Eyes, way, 100, 33, 100, w.Player.Body, false)); double died = 0; double t = w.Zoo.Now; w.Run(.1); Check(a.Act == Act.Rage && !a.Injured, "a near miss is enough to enrage it");
    w.Run(60, () => { if (died == 0 && !w.Player.Alive) died = w.Zoo.Now - t; }); Check(died > 0 && w.Biggest == 20, $"kills the player in {died:0.0} s, {w.Biggest} a strike (twice a Tigrathul's)");
    w.Player.Alive = true; w.PlayerHealth = 100; w.PlayerHits = 0; w.Run(60); Check(a.Act == Act.Follow && w.PlayerHits == 0, "friendly again afterwards");
}

void Defender()
{
    var w = new World(seed, false); w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.PlayerHealth = 1e9; w.Summon(Species.Simiwisp); w.Run(3); var friend = w.Zoo.Animals.Single(); w.Summon(Species.Tigrathul); bool rage = false; w.Run(60, () => rage |= friend.Act == Act.Rage);
    var t = w.Zoo.Animals.FirstOrDefault(x => x.Kind == Species.Tigrathul); Check(rage && (t == null || t.Injured), $"goes for the Tigrathul that attacks the player (its health: {t?.Health.ToString() ?? "gone"})"); w.Run(120); Check(friend.Act == Act.Follow, "then calms down");
    var npc = new Person { Body = "npc", Feet = w.Surface(w.Player.Feet + new Vector3D(25, 0, 0)) }; npc.Middle = npc.Feet + friend.Up; npc.Eyes = npc.Feet + friend.Up * 1.6; w.People.Add(npc); Board.PlayerAttackers.Enqueue(npc.Body); w.Run(30); Check(!npc.Alive, "kills the NPC that shot the player");
}

void Rarity()
{
    // Many days on foot by a player who can't be killed: how often do they come?
    var gaps = new List<double>(); double last = -1, wisps = 0, hours = 0; bool pair = false;
    for (int s = 0; s < 2; s++)
    {
        var w = new World(seed * 10 + s, false) { Coarse = true }; w.Zoo.Tuning = new Tuning { GrazingHerds = 0 }; w.PlayerHealth = 1e12; last = -1; bool was = false, wisp = false;
        w.Run(3600 * 20, () =>
        {
            bool on = false, here = false; int count = 0; foreach (var a in w.Zoo.Animals) { on |= a.Kind == Species.Lupraxi && a.Act == Act.Hunt; if (a.Kind == Species.Simiwisp) { here = true; count++; } }
            pair |= count > 1; if (here && !wisp) wisps++; wisp = here;
            if (on && !was) { if (last >= 0 && w.Zoo.Now - last > 200) gaps.Add((w.Zoo.Now - last) / 60); if (last < 0 || w.Zoo.Now - last > 200) last = w.Zoo.Now; } was = on;
        }); hours += 20;
    }
    gaps.Sort(); double under = gaps.Count(g => g < 15) / (double)Math.Max(1, gaps.Count);
    Check(gaps.Count > 20 && gaps.Average() > 15 && under < .2, $"{gaps.Count} gaps between Lupraxi attacks in {hours:0} h: shortest {gaps.First():0} min, middle {gaps[gaps.Count / 2]:0}, average {gaps.Average():0}; under 15 min: {under:P0}"); Check(wisps < hours * .8 && !pair, $"{wisps} Simiwisps in {hours:0} h, never two at once");
}

void Cost()
{
    var w = new World(seed, false); w.Zoo.Tuning = Quiet() with { GrazingHerds = 8 }; w.Run(60); int n = w.Zoo.Animals.Count; w.Asked = 0; var t = Stopwatch.StartNew(); w.Run(60); double ms = t.Elapsed.TotalMilliseconds / 3600;
    Check(ms < .5, $"{n} animals cost {ms:0.000} ms a tick here, and ask the game about the ground {w.Asked / 3600.0:0.0} times a tick");
}

void Stalking()
{
    foreach (var kind in new[] { Species.Lupraxi, Species.Tigrathul }) foreach (bool looks in new[] { false, true })
    {
        var w = new World(seed, false); w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.Clutter(60, 80); w.Summon(kind);
        // Put them behind the player, or leave them before their eyes.
        if (!looks) w.Player.Look = -w.Player.Look;
        double crept = 0, fastest = 0, brokeAt = 0, top = 0, hit = 0; bool low = false; double t0 = w.Zoo.Now;
        w.Run(150, () => {
            var near = w.Zoo.Animals.Where(a => a.Alive).OrderBy(w.Far).FirstOrDefault(); if (near == null) return;
            if (near.Act == Act.Stalk) { crept = w.Zoo.Now - t0; low |= w.Zoo.Snapshot().Any(s => s.Crouches); if (w.Far(near) < 40) fastest = Math.Max(fastest, near.Speed); }
            if (near.Act == Act.Hunt) { if (brokeAt == 0) brokeAt = w.Far(near); top = Math.Max(top, near.Speed); }
            if (hit == 0 && w.PlayerHits > 0) hit = w.Zoo.Now - t0; });
        Check(crept > 5 && low && fastest < 3, $"{kind}, player {(looks ? "looking at them" : "looking away")}: creeps up for {crept:0} s, at most {fastest:0.0} m/s when near");
        Check(looks ? brokeAt > 15 && brokeAt < 42 : brokeAt is > 5 and < 16, $"   breaks cover {brokeAt:0} m away, then runs {top:0.0} m/s"); Check(hit > 0, $"   first hit after {hit:0} s, {w.PlayerHits} hits");
    }
}

void Walls()
{
    // A dense wood: nobody's body goes through a trunk, and the hunters still get there.
    double worst = 0; string who = ""; int reached = 0, hunts = 0, flew = 0;
    for (int s = 0; s < 4; s++)
    {
        var w = new World(seed * 50 + s, false) { Walks = s == 3 }; w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.PlayerHealth = 1e9; w.Clutter(260, 85); 
        foreach (var k in s == 3 ? new[] { Species.Simiwisp } : s == 2 ? [Species.Bovahex, Species.Gazelith, Species.Simiwisp] : new[] { s == 0 ? Species.Lupraxi : Species.Tigrathul }) w.Summon(k);
        foreach (var a in w.Zoo.Animals) for (int i = 0; i < 60 && (w.Inside(a.Middle + a.Facing * .8) > -.8 && w.Things.Any(o => Vector3D.Distance(o.At, a.At) < o.Thick + 2.5)); i++) w.Things.RemoveAll(o => Vector3D.Distance(o.At, a.At) < o.Thick + 2.5);
        double before = w.Zoo.Now; w.Run(90, () => { if (w.Zoo.Now > before + 30 && s == 2) Board.Gunfire.Enqueue(w.Player.Feet); foreach (var a in w.Zoo.Animals) { if (!a.Alive || w.Far(a) > 80) continue; if (a.Airborne) flew++; foreach (double x in a.Kind == Species.Simiwisp ? new[] { 0.0 } : new[] { -.7, 0, .7 }) { double d = w.Inside(a.Middle + a.Facing * (a.Traits.HalfLength * x)); if (d > worst) (worst, who) = (d, $"{a.Kind} {a.Act} at {a.Speed:0.0} m/s"); } } });
        if (s < 2) { hunts++; if (w.PlayerHits > 0) reached++; }
    }
    Check(worst < .12, $"deepest inside a tree or rock: {worst:0.00} m ({who})"); Check(reached == hunts, $"{reached} of {hunts} hunts reach the player through the wood");
}

void Feet()
{
    // Nose, middle and tail against the real ground, on hills, for everyone near the player.
    var gaps = new List<double>(); var tilt = 0.0; var w = new World(seed, false); w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.PlayerHealth = 1e9;
    foreach (var k in new[] { Species.Bovahex, Species.Gazelith, Species.Glacilop, Species.Tigrathul }) w.Summon(k);
    w.Run(60, () => { var shown = w.Zoo.Snapshot(); for (int i = 0; i < shown.Count; i++) { var a = w.Zoo.Animals[i]; if (a.Tick < 90 || w.Far(a) > 85 || !a.Alive) continue; var q = Rig.Facing(shown[i].Facing, shown[i].Up); var nose = (Vector3D)Vector3.Transform(Vector3.Forward, q); foreach (double x in new[] { -1.0, 0, 1 }) { var p = a.At + nose * (a.Traits.HalfLength * x); gaps.Add(Vector3D.Dot(p - w.Surface(p), a.Up)); } tilt = Math.Max(tilt, Math.Acos(Math.Clamp(Vector3D.Dot((Vector3D)shown[i].Up, a.Up), -1, 1)) * 57.3); } });
    gaps.Sort(); Check(gaps[0] > -.25 && gaps[^1] < .3, $"feet between {gaps[0]:0.00} and {gaps[^1]:0.00} m of the ground, 98% between {gaps[gaps.Count / 100]:0.00} and {gaps[gaps.Count * 99 / 100]:0.00}; steepest lean {tilt:0} degrees");
}

void Wisp()
{
    var w = new World(seed, false) { }; w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.PlayerHealth = 1e9; w.Clutter(40, 60); w.Summon(Species.Simiwisp); var a = w.Zoo.Animals.Single(); double still = 0, hangs = 0, walks = 0, runs = 0, flies = 0, stands = 0, n = 0;
    int flaps = 0; void Look() { n++; if (w.Zoo.Animals.Count == 0) throw new Exception($"gone at {w.Zoo.Now:0} s: {a.Act}, {w.Far(a):0} m away, height {a.Height:0.0}, airborne {a.Airborne}, speed {a.Speed:0.0}, landing {a.Landing}, inside {w.Inside(a.Middle):0.0}"); var s = w.Zoo.Snapshot()[0]; if (!s.Airborne && s.Clip is "call" or "hover" or "fly" && !s.Airborne) flaps++; if (s.Airborne) { flies++; still = a.Speed < .25 ? still + 1 / 60.0 : 0; hangs = Math.Max(hangs, still); } else { still = 0; if (a.Speed < .1) stands++; else if (a.Speed < 1.4) walks++; else runs++; } }
    w.Run(200, Look); Check(stands / n > .4, $"player standing: on its feet, still {stands / n:P0}, walking {walks / n:P0}, running {runs / n:P0}, flying {flies / n:P0}"); double resting = flies / n; n = stands = walks = runs = flies = 0;
    w.Walks = true; w.Run(400, Look); Check(runs > 0 && walks > 0 && flies > 0 && stands > 0, $"player walking about: still {stands / n:P0}, walking {walks / n:P0}, running {runs / n:P0}, flying {flies / n:P0}"); Check(flaps == 0, "never flaps while on its feet"); Check(hangs < 1, $"longest it hangs in the air without moving: {hangs:0.0} s");
    w.Walks = false; w.Player.OnFoot = false; w.Player.Velocity = new Vector3D(0, 0, 0); w.Run(20); Check(a.Airborne, $"in the air when the player is ({a.Act}, {w.Far(a):0} m away, detour {a.Detour - w.Zoo.Now:0.0}; {w.Log.LastOrDefault()})"); w.Player.OnFoot = true; w.Run(12); Check(!a.Airborne, "comes down again with the player");
    w.Player.Alive = false; w.Run(15); Check(!a.Airborne, "on the ground when the player is dead");
}

void Sounds()
{
    var steps = new[] { "step_heavy1", "step_light2", "simiwisp_flap" };
    Check(steps.All(s => Hearing.Volume(s, 1, 20) == 0 && Hearing.Volume(s, 1, 35) == 0), "steps and wings are silent from 20 m on"); Check(steps.All(s => Hearing.Volume(s, .88, 0) < .4 && Hearing.Volume(s, .88, 10) < .1), $"soft before that: a running Bovahex {Hearing.Volume(steps[0], .88, 2):0.00} at 2 m, {Hearing.Volume(steps[0], .88, 10):0.00} at 10 m, {Hearing.Volume(steps[0], .88, 18):0.000} at 18 m");
    Check(Hearing.Volume("lupraxi_call1", 2.2, 100) > .1, "a howl still carries");
}

void Caught()
{
    // A rock turns solid around an animal, its top at chest height: it must get out by itself.
    foreach (var k in new[] { Species.Lupraxi, Species.Tigrathul, Species.Bovahex, Species.Gazelith, Species.Simiwisp, Species.Glacilop })
    {
        var w = new World(seed, k == Species.Glacilop); w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.PlayerHealth = 1e9; w.Summon(k); w.Run(3); var a = w.Zoo.Animals[0];
        var rock = (w.Surface(a.At), 1.5, 1.0); w.Things.Add(rock); bool Out() => Vector3D.Distance(a.At, rock.Item1) > 1.5; double t0 = w.Zoo.Now, at = -1;
        w.Run(120, () => { if (at < 0 && Out()) at = w.Zoo.Now - t0; }); Check(at >= 0, $"{k} gets out of a rock that turned solid around it, after {at:0} s");
    }
    // The player has a rock face behind them.
    foreach (var k in new[] { Species.Lupraxi, Species.Tigrathul })
    {
        var w = new World(seed, false); w.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; w.PlayerHealth = 1e9; w.Summon(k); var to = Vector3D.Normalize(w.Zoo.Animals[0].At - w.Player.Feet);
        w.Things.Add((w.Surface(w.Player.Feet - to * 4.2), 3.5, 8)); w.Run(150); Check(w.PlayerHits > 0, $"{k} reaches a player with their back to a rock: {w.PlayerHits} hits");
    }
    // The pack's first member is dead; the others still notice being seen.
    var p = new World(seed, false); p.Zoo.Tuning = Quiet() with { GrazingHerds = 0 }; p.PlayerHealth = 1e9; p.Summon(Species.Lupraxi); p.Run(1); p.Zoo.Animals[0].Health = 0; double broke = 0;
    p.Run(60, () => { if (broke == 0 && p.Zoo.Animals.FirstOrDefault(a => a.Alive && a.Act == Act.Hunt) is { } h) broke = p.Far(h); }); Check(broke > 16, $"a pack without its first member notices the player's look at {broke:0} m");
}

static Tuning Quiet() => new() { LupraxiMinutes = 9999, TigrathulMinutes = 9999, SimiwispHours = 1e6 };

sealed class World : ISurroundings
{
    public readonly Zoo Zoo; public readonly Person Player; public readonly List<Person> People = new(); public readonly List<string> Log = new();
    public double PlayerHealth = 100, Biggest; public int PlayerHits, OtherHits; public long Asked; public bool Walks, Coarse;
    private readonly bool _arctic; private readonly Dictionary<Person, double> _health = new(); private readonly Random _r;
    const double R = 60000;
    public World(int seed, bool arctic)
    {
        Board.Clear(); _arctic = arctic; _r = new Random(seed); Zoo = new Zoo(this, seed, Log.Add) { PlayerRun = 6.5 };
        Player = new Person { Body = "player", IsPlayer = true }; People.Add(Player); Move(new Vector3D(R * .3, R * .9, R * .31));
    }
    static double Hill(Vector3D d) => 6 * Math.Sin(d.X * R / 90) * Math.Sin(d.Z * R / 70) + 1.2 * Math.Sin(d.X * R / 17 + 1) * Math.Sin(d.Z * R / 13);
    public Vector3D Surface(Vector3D at) { var d = Vector3D.Normalize(at); return d * (R + Hill(d)); }
    public void Move(Vector3D to) { Player.Feet = Surface(to); var up = Vector3D.Normalize(Player.Feet); Player.Middle = Player.Feet + up * .9; Player.Eyes = Player.Feet + up * 1.6; if (!Walks) Player.Look = (Vector3)Vector3D.Normalize(Vector3D.Cross(up, new Vector3D(1, 0, 0))); }
    public double Far(Animal a) => Vector3D.Distance(a.At, Player.Feet);
    double _turn; Vector3D _way = new(1, 0, 0);
    public void Run(double seconds, Action? each = null)
    {
        for (int i = 0, n = (int)Math.Ceiling(seconds * 60); i < n; i++)
        {
            if (Walks) { if (i % 300 == 0) { var up = Vector3D.Normalize(Player.Feet); var x = Vector3D.Normalize(Vector3D.Cross(up, new Vector3D(0, 0, 1))); var z = Vector3D.Cross(x, up); _turn += (_r.NextDouble() - .5) * 2; _way = x * Math.Cos(_turn) + z * Math.Sin(_turn); } bool go = i / 600 % 2 == 0; Player.Velocity = go ? _way * 4 : new Vector3D(0, 0, 0); Player.Look = (Vector3)_way; if (go) Move(Player.Feet + _way * (4 / 60.0)); }
            Zoo.Step(People, true); if (!Coarse || i % 30 == 0) { each?.Invoke(); Board.Events.Clear(); }
        }
    }
    public void Summon(Species kind) { Board.Orders.Enqueue(new Order(false, kind)); Zoo.Step(People, false); }
    public void Shoot(Animal a, double harm) { var from = a.Middle + a.Up * 20; Board.Shots.Enqueue(new Shot(from, -(Vector3)a.Up, 30, harm, harm, Player.Body, false)); Zoo.Step(People, false); }
    public Vector3D PlanetCentre => new(0, 0, 0);
    public bool Ground(Vector3D at, bool kind, out GroundPoint g) { Asked++; var p = Surface(at); var up = Vector3D.Normalize(at); var x = Vector3D.Normalize(Vector3D.Cross(up, new Vector3D(0, 0, 1))); var z = Vector3D.Cross(x, up); var nrm = Vector3D.Normalize(Vector3D.Cross(Surface(at + z) - Surface(at - z), Surface(at + x) - Surface(at - x))); if (Vector3D.Dot(nrm, up) < 0) nrm = -nrm; g = new GroundPoint(p, (Vector3)nrm, _arctic, false); return true; }
    public Vector3D? Floor(Vector3D from, Vector3 down, double length)
    {
        Asked++; var g = Surface(from); double best = Vector3D.Distance(from, g); if (from.Length() < g.Length()) return null;
        foreach (var (at, thick, high) in Things) { var up = Vector3D.Normalize(at); var v = from - at; double h = Vector3D.Dot(v, up), l = (v - up * h).Length(); if (l < thick && h >= high && h - high < best) { best = h - high; g = from - up * best; } }
        return best <= length ? g : null;
    }
    /// <summary>Tree trunks and boulders: upright, round, this thick and high.</summary>
    public readonly List<(Vector3D At, double Thick, double High)> Things = new();
    public void Clutter(int count, double reach)
    {
        var up = Vector3D.Normalize(Player.Feet); var x = Vector3D.Normalize(Vector3D.Cross(up, new Vector3D(0, 0, 1))); var z = Vector3D.Cross(x, up);
        while (Things.Count < count) { double a = _r.NextDouble() * 6.283, d = 4 + Math.Sqrt(_r.NextDouble()) * reach; Things.Add((Surface(Player.Feet + (x * Math.Cos(a) + z * Math.Sin(a)) * d), .25 + _r.NextDouble() * (Things.Count % 4 == 0 ? 2.2 : .4), 1.5 + _r.NextDouble() * 6)); }
    }
    /// <summary>How deep a point is inside something.</summary>
    public double Inside(Vector3D p) { double worst = 0; foreach (var (at, thick, high) in Things) { var up = Vector3D.Normalize(at); var v = p - at; double h = Vector3D.Dot(v, up), l = (v - up * h).Length(); if (h > 0 && h < high) worst = Math.Max(worst, thick - l); } return worst; }
    public (double Far, Vector3 Normal)? Wall(Vector3D from, Vector3 way, double length)
    {
        Asked++; double best = length; Vector3D? n = null; var w = (Vector3D)way;
        foreach (var (at, thick, high) in Things)
        {
            var v = from - at; if (v.Length() > length + thick + high) continue;
            var up = Vector3D.Normalize(at); var o = v - up * Vector3D.Dot(v, up); var d = w - up * Vector3D.Dot(w, up);
            double A = Vector3D.Dot(d, d), B = Vector3D.Dot(o, d), C = Vector3D.Dot(o, o) - thick * thick, D = B * B - A * C; if (D < 0 || Vector3D.Dot(v, up) < high && C < 0) continue; A = Math.Max(A, 1e-9);
            double s = (-B - Math.Sqrt(D)) / A, h = Vector3D.Dot(v + w * s, up); if (s >= 0 && s < best && h > 0 && h < high) (best, n) = (s, Vector3D.Normalize(o + d * s));
            double fall = Vector3D.Dot(w, up), above = Vector3D.Dot(v, up) - high; if (fall < 0 && above >= 0 && above / -fall < best && (o + d * (above / -fall)).Length() < thick) (best, n) = (above / -fall, up);
        }
        for (double s = .25; s < best; s += .25) { var p = from + w * s; var g = Surface(p); if (p.Length() < g.Length()) { Ground(p, false, out var gp); (best, n) = (s, (Vector3D)gp.Normal); break; } }
        return n is { } normal ? (best, (Vector3)normal) : null;
    }
    public void Hurt(Person who, double damage, Vector3D at, Vector3 way)
    {
        if (who.IsPlayer) { PlayerHits++; Biggest = Math.Max(Biggest, damage); PlayerHealth -= damage; if (PlayerHealth <= 0) who.Alive = false; }
        else { OtherHits++; _health[who] = _health.GetValueOrDefault(who, 125) - damage; if (_health[who] <= 0) who.Alive = false; }
    }
}
