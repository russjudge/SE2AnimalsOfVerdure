# Change log

What changed with each commit, newest first. Changes that are not in a commit yet are under "Not committed yet".

## Not committed yet



- Fixed a crash report when quitting the game: after the world closed, the plugin stopped listening for the player's
  injuries on a body the game had already taken apart (`ServerSide.Watch`). It now asks the game first whether the body
  still exists.
- Simiwisp and Glacilop walk and run to the Lupraxi's step recording (`LupraxiPatter.wav`), a little softer.
- The Gazelith, the Simiwisp and the Glacilop are models made elsewhere (`Art\wide-alien-gazelle.glb`, `Art\Alien Monkey.glb`,
  `Art\alien-rabbit.glb`). Gazelith and Simiwisp keep their own movements, with longer strides for their speed; the Simiwisp
  now folds its wings in a landing movement and looks around while it stands. The Glacilop's file had no bones or
  movements: both are made in `Art\rabbit.py`.
- The Gazelith's call is `gazelith1.wav`; the Simiwisp's voice `simiwisp1.wav`, its attack cries the two parts of
  `simiwispattack.wav`, its wing beat the first beat of `wingflap.wav`.
- The Bovahex is a model made elsewhere (`Art\alien-six-legged-cow-animated-v2.glb`), with its own walk, run, eating and
  coarser versions. Its steps were short for its size, so walk and run take longer strides. Idle, call and death are made
  on its bones (`Art\cow.py`).
- The Bovahex's call is `Bovahex1.wav` and its step `BovahexPatter.wav`.
- The Tigrathul's calls are the recordings `Tigrathul1.wav` and `Tigrathul2.wav` (18 s each); its growl and its two attack
  cries are cut from them. Its steps are `TigrathulPatter.wav`. It calls less often.
- What an animal says goes along with it, and ends when it says something else.
- The Tigrathul is a model made elsewhere (`Art\Meshy_AI_Alien_Predator_Tiger_...glb`), with its own walk, run and leaping
  attack. The leap is its tail strike, shortened to 2 s and 1.1 m forward. Idle, stalk, bite, swipe, roar and death are made
  on its bones (`Art\tiger.py`). `Art\meshy.py` now fits in both given models.
- The Lupraxi's howls are the recordings `Lupraxi1.wav` (7.3 s, with a howling movement of that length) and `Lupraxi2.wav`
  (1.2 s, a short lift of the head; also its call when the pack charges).
- The Lupraxi's steps are the recording `LupraxiPatter.wav`: it goes along with the animal and ends when it stands.

Changes after the first try in the game (2026-12-25). These are not tried in the game yet.

- Fixed: predators never attacked and ran about without getting anywhere. The plugin misread the game's ground slope, so
  flat ground looked like a cliff to them. The same fault tilted animals into the ground and kept herds from appearing.
- Predators stalk first, with a new crouching movement, and attack at full speed when close or noticed.
- Steps and wing beats are soft and silent from 20 m on.
- Animals stay out of trees, rocks, buildings and the ground, and stand along the slope. If a rock turns solid around one,
  it walks out again.
- The Simiwisp lands whenever it stays somewhere, and also walks and runs (new running and standing greeting movements).
- It gives up a chase that leads it more than 120 m from the player.
- With several herds about, both kinds of grazers are among them.
- The Lupraxi is now the user's own model (`Art\Meshy_AI_alien_wolf_rigged_20261226_animate.glb`) with its own walk and
  run. Its idle, stalk, bite, howl and death movements are made for it by `Art\wolf.py`. Not tried in the game yet.
- The log tells what hunting predators do every 5 seconds, and how much time the animals take.

First version of the plugin.

- Six animals for Verdure with their own models, movements, textures and sounds: Lupraxi, Tigrathul, Bovahex, Gazelith,
  Simiwisp and Glacilop. What each does is in the README.
- Blood when they are hit and when they bite.
- Animals can be shot, blown up, and hurt with hand tools.
- `tuning.json` for how often, how many and how strong. Changes apply while the game runs.
- Test keys: Numpad 7 summons the next kind, Numpad 8 removes all.
- `Art\` with everything that makes the models and sounds, `Tests\` with the checks of their behaviour.
