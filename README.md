# Black Site 13

First-person action survival horror in Godot 4: a pistol, a flashlight and a military facility full of ghouls.
This repository holds the asset library and one playable level, the test corridor.

![Test corridor running in Godot](docs/godot_screenshots.png)

## Play it

1. Install [Godot 4.4](https://godotengine.org/download) or newer.
2. In Godot, choose Import and pick `project.godot`. The first import takes a few minutes.
3. Press F5.

| Control | Action |
|---|---|
| WASD, mouse | Move, look |
| Left click | Fire |
| Shift / Ctrl | Sprint / crouch |
| R | Change to the fullest magazine, or pull the slide to chamber a round |
| Q | Take the magazine out and count the rounds |
| T | Press loose rounds into your spare magazines (T, fire or sprint stops) |
| F / E | Flashlight / use |
| Esc | Free the mouse |

To make a Windows build, use Project > Export > Windows. Godot offers to download its export templates the first time.

## Folders

| Folder | Contents |
|---|---|
| `scenes`, `scripts` | The level, player, ghoul, door and pickups |
| `assets` | Models, textures, decals, animations and sounds |
| `docs` | Asset list, optional download checklist, screenshots |
| `tools` | Scripts that generate the scenes and arms, plus an automated playtest |
| `web_version` | A separate browser copy of the level. Changes made in Godot do not reach its game rules |

## Tools

- `python3 tools/build_scenes.py` rewrites **every** file in `scenes`, including changes made by hand. Needs `numpy`.
- `python3 tools/build_hands.py` rebuilds the realistic hands the game uses. Its animations are in `tools/hand_clips.py`. Needs `bpy`, `numpy` and `scikit-image`. Put `FIT=1` in front to work out the grips again (needs `scipy`, about 5 minutes): `tools/fit_grips.py` holds the rules of a proper two-handed grip and saves the result in `tools/hands_source/grips.npz`.
- The player's clothes and gear are built by script, in this order: `build_gloves.py`; `build_sleeves.py L` and `R`; `operative_body.py` (needs MakeHuman's free base files, see the top of the script); `build_trousers.py`; `build_gear.py`; then `build_operative.py` (the full body) and `build_hands.py` (first person). `ARMS=1 OUT=assets/player/arms/player_arms.glb python3 tools/build_hands.py` makes the arms without the pistol. Gear shapes are in `tools/operative_gear.py`, hand poses in `tools/hand_poses.py`. Needs `bpy`, `numpy`, `scipy`, `scikit-image`, `pillow` and `fast-simplification`.
- `scenes/operative.tscn` is the full-body player character, ready to drop into a level. Call `play("Walk")` on it, and set `pistol_drawn` to move the pistol from the holster to the hand. No level uses it yet, so `tools/set_export_filter.py` leaves it out of the build; take it off the `NOT_YET` list there once one does.
- `python3 tools/build_pistol.py` rebuilds the duty pistol, light, magazine and cartridge in `assets/player/pistol/duty_pistol`. Shapes are in `tools/pistol_shapes.py`, colours and wear in `tools/pistol_paint.py`. Needs `bpy`, `numpy`, `scipy`, `pillow`, `scikit-image` and `fast-simplification`.
- `python3 tools/build_pbr.py` gives every model and decal the game uses a full PBR set (colour, normal, occlusion, roughness, metalness). Run it after putting a new model in the game; finished ones are skipped. Needs `bpy`, `numpy`, `scipy` and `pillow`.
- `godot --script tools/capture_reflections.gd` retakes the picture of the corridor that metal and wet surfaces reflect. Run it after changing lamps or walls. Needs a screen.
- `python3 tools/cut_pistol_sounds.py <folder>` cuts the pistol handling sounds from the phone recordings (not stored here). Their timing is `CUES` in `scripts/player.gd`.
- `python3 tools/check_glb.py <file.glb>` lists broken triangles in a model.
- `python3 tools/build_arms.py gloved` (or `bare`) rebuilds the earlier arms (hand-held flashlight), which are kept but not used. Needs `bpy`.
- `python3 tools/make_shot_sounds.py <folder>` makes the indoor and outdoor shots from CC0 recordings (not stored here).
- `godot --headless --fixed-fps 60 --script tools/playtest.gd -- fight` plays the level. Also try `door`, `fuzz` and `ammo` (the rules of the pistol, below).
- `python3 tools/set_export_filter.py` updates which assets go into exported builds. Run it after a scene or script starts using a new asset, or the exported game will miss it.
- `cd web_version && npm install && npm run build` writes `build/black_site_13_play.html`. Needs `ffmpeg`.

## How the pistol works

There is no ammunition on screen. Rounds live in magazines of seven, and one more sits in the chamber.

- The player starts with one round chambered, six in the pistol and two full magazines.
- Brass in a numbered hole on the back of the magazine means that round is there. The orange block under the last round is the follower.
- After the last shot the slide stays back, and the trigger does nothing. In a reload the left hand takes the empty magazine out and puts it away on the belt, then brings up the fresh one. No magazine is ever lost.
- If the fresh magazine is empty too, the slide closes on an empty chamber. The trigger then clicks once, and is dead until the slide moves again.
- Shots sound different under a roof and in the open. The game looks for a ceiling above the player. Under a roof a shot is far louder, muffles everything else, leaves a faint ringing and smears the picture for a moment. That is `scripts/hearing.gd`; it never changes aim, health or speed.
- Ammunition found in the level is loose, and has to be pressed into the spare magazines. The one in the pistol is never touched: reload to swap it out first. The pistol is put away and its light points down while that happens.

The rules are in `scripts/player.gd`; the browser copy has its own in `web_version/game.js`.

## Licences

All assets allow commercial use, but **some need a credit in the game**. See [ASSET_LICENSES.md](ASSET_LICENSES.md).
The code has no licence yet.
