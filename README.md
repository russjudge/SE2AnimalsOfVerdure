# SE2AnimalsOfVerdure

Space Engineers 2 prototype plugin: animals for the planet Verdure. Two predators, two grazers, a hare of the snow, and
a very rare friend.

## Before you run it

This is a prototype plugin, not part of the game. A plugin is code that runs inside Space
Engineers 2 with the same access to your PC as any program you start, and it is not signed or
checked by anyone. Only run it if you trust the person who gave you this zip, and back up any
save you care about first.

## Try it

1. Unzip anywhere.
2. Double-click `launch.cmd`. It finds Space Engineers 2 through Steam and starts it with the plugin.
   If it can't find Steam, run `.\find-game.ps1 -SteamDir "<folder containing steam.exe>"` once in PowerShell.
3. Load a world and go to the ground of Verdure. Within a few seconds the first herds turn up 130 to 330 m away; walk
   around to find them. In the snow there are Glacilops.
4. To see an animal at once, stand on the ground and press **Numpad 7**: each press puts the next kind before you.

Prefer starting from Steam? Add this to the game's Launch Options instead:
`-plugins:"C:\full\path\to\SE2AnimalsOfVerdure.dll"`

## The animals

"Run" is your own running speed on foot, which the plugin measures while you run.

| Animal | Like a | Size | Health | Speed | Where |
|---|---|---|---|---|---|
| **Lupraxi** | wolf, dark hide, spines along the back, glowing blue streaks | 1.1 m high | 30 | 1.45 x run | not in the arctic |
| **Tigrathul** | tiger, brown with glowing green stripes, a bladed tail curled over its back | 2.4 m long | 60 | 1.75 x run | not in the arctic |
| **Bovahex** | cow, six legs, spotted, plated back, glowing blue patches and stalks on its head | 4.4 m long | 120 | 0.7 x run | not in the arctic |
| **Gazelith** | gazelle, blue-striped, wide feathered horns, glowing eyes | half a Bovahex | 55 | 4 x run | not in the arctic |
| **Simiwisp** | red monkey, four arms, two feathered wings, long tail | 0.9 m high | 40 | flies 20 m/s | anywhere |
| **Glacilop** | white long-legged rabbit, big dark eyes | 0.45 m to the ear tips | 10 | 1.1 x run | arctic only |

The game's own fighting NPCs have 125 health, and no animal has more.

- Both predators **stalk** first: low and slow, freezing when you look their way from afar. Within about 15 m, or when their
  prey notices them (you, by looking at them for a moment within 30 to 40 m), they break cover and attack at full speed.
- **Lupraxi** hunt in packs of 3 or 4, from several sides. One that is hurt runs off. When only one is left it runs off too.
  5 damage a bite. A pack comes for you about every half hour on foot, only now and then sooner than 15 minutes.
- **Tigrathul** hunts alone and bites, claws and leaps at its prey, spinning to strike with its bladed tail. 10 damage a hit. Hurt, it goes on
  until it is below half its health.
- Both also hunt grazing animals and the game's NPCs on foot. After a kill of any kind they run off, and that species doesn't attack
  again for 62 to 95 minutes.
- **Bovahex** and **Gazelith** wander and graze, alone or in herds of up to 10. Gunfire, an explosion or a predator's attack
  makes them run.
- **Simiwisp**: one every few hours at most, never two. It follows you about, on its feet or in the air, watches what you do and stays out of your
  way. When it stays somewhere it lands. Shoot at it, even past it, and it attacks you, 20 damage a strike, until one of you is dead; after that it is
  friendly again. Whoever hurts you (animal or NPC) gets the same.
- **Glacilops** are common wherever the ground is snow or ice, and harmless.

Bullets do to them what they do to the game's NPCs, headshots included; explosions, welder, grinder and drill hurt them too. There is blood.
Animals appear while you are within 250 m of the ground and are gone beyond 500 m from you.

## Keys

Both are for testing.

- **Numpad 7** (`summon`): the next kind of animal, in the order of the table. Predators appear 65 m ahead and stalk you.
- **Numpad 8** (`clear`): all animals gone, and predators may attack again at once.

To rebind, create `keys.json` next to `SE2AnimalsOfVerdure.dll`, e.g. `{"summon": "Keyboard::F6"}`.

## Tuning

Create `tuning.json` next to the DLL; changes apply while the game runs. Every number and its default is in `Tuning.cs`, e.g.
`{"LupraxiMinutes": 5, "SimiwispHours": 0.5, "GrazingHerds": 5, "SoundVolume": 0.7, "Blood": false}`.

## Known limits

- Prototype, single player only.
- Animals are not saved with the world. Loading it starts anew, also the time predators stay away after a kill.
- They keep out of the ground, trees, rocks and buildings, but have no solid body themselves: you can walk into them (they
  step aside) and vehicles drive through them. Beyond about 90 m from you they only avoid steep ground and water.
- The Simiwisp can't hurt a turret or a ship that shoots at you, only animals and people.
- In creative mode the game protects you, so attacks don't hurt.
- The game's NPCs don't notice the animals and don't fight back.
- Built against Space Engineers 2 4.1.1.97 (Steam). A game update can break it.

## Logs

- Plugin: `%APPDATA%\SpaceEngineers2\AnimalsOfVerdure\`
- Game: `%APPDATA%\SpaceEngineers2\Temp\Logs\` (search for "Plugin NOT loaded" if nothing happens)

## Third-party

Uses [Harmony](https://github.com/pardeike/Harmony) (`0Harmony.dll`), MIT licence - see
`0Harmony-LICENSE.txt`.

## Build from source

`run-game.ps1` builds, deploys a copy to `bin\Deploy` and launches the game.
`package.ps1` makes the shareable zip in `dist\`.

- `Art\build.ps1` rebuilds the models, movements, textures and sounds in `Content\Animals` (Blender 5.2). The Blender files are
  in `Art\`; the shapes and movements are written in `animals.py`. All six animals are models made elsewhere (the `.glb`
  files in `Art\`), most with movements of their own: walk and run, the Tigrathul its leap, Bovahex and Gazelith their
  eating, the Simiwisp flying, landing and looking around. `Art\meshy.py` fits them in; `wolf.py`, `tiger.py`, `cow.py`,
  `gazelle.py`, `monkey.py` and `rabbit.py` there say how and make the movements a model lacks. The Glacilop's file is a
  shape only: `rabbit.py` lists its bones and makes all its movements. Without its file the first, generated animal is built.
- Sounds are made by `Art\sounds.py`, except recordings lying next to it (its `GIVEN` list says which file becomes which
  sound): the Lupraxi's two howls and paws, the Tigrathul's voice and paws, the Bovahex's call and step, the Gazelith's
  call, the Simiwisp's voice, attack cries and wing beat. They are made mono
  and equally loud. The paws of the two predators are one recording of several steps, repeated while the animal moves;
  Simiwisp and Glacilop walk and run to the Lupraxi's.
- `Tests\run.sh` runs the animals' behaviour without the game and checks the rules above.
