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
| R / F / E | Reload / flashlight / use |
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
- `python3 tools/build_hands.py` rebuilds the realistic hands the game uses. Its animations are in `tools/hand_clips.py`. Needs `bpy`, `numpy` and `scikit-image`. Put `FIT=1` in front to work out the grips again (needs `scipy`, about 2 minutes): `tools/fit_grips.py` holds the rules of a proper two-handed grip and saves the result in `tools/hands_source/grips.npz`.
- `python3 tools/build_pistol.py` rebuilds the duty pistol, light, magazine and cartridge in `assets/player/pistol/duty_pistol`. Shapes are in `tools/pistol_shapes.py`, colours and wear in `tools/pistol_paint.py`. Needs `bpy`, `numpy`, `scipy`, `pillow`, `scikit-image` and `fast-simplification`.
- `python3 tools/build_pbr.py` gives every model and decal the game uses a full PBR set (colour, normal, occlusion, roughness, metalness). Run it after putting a new model in the game; finished ones are skipped. Needs `bpy`, `numpy`, `scipy` and `pillow`.
- `godot --script tools/capture_reflections.gd` retakes the picture of the corridor that metal and wet surfaces reflect. Run it after changing lamps or walls. Needs a screen.
- `python3 tools/cut_pistol_sounds.py <folder>` cuts the pistol handling sounds from the phone recordings (not stored here). Their timing is `RELOAD_CUES` in `scripts/player.gd`.
- `python3 tools/check_glb.py <file.glb>` lists broken triangles in a model.
- `python3 tools/build_arms.py gloved` (or `bare`) rebuilds the earlier arms (hand-held flashlight), which are kept but not used. Needs `bpy`.
- `godot --headless --fixed-fps 60 --script tools/playtest.gd -- fight` plays the level. Also try `door`, `fuzz` and `reload`.
- `python3 tools/set_export_filter.py` updates which assets go into exported builds. Run it after a scene or script starts using a new asset, or the exported game will miss it.
- `cd web_version && npm install && npm run build` writes `build/black_site_13_play.html`. Needs `ffmpeg`.

## Licences

All assets allow commercial use, but **some need a credit in the game**. See [ASSET_LICENSES.md](ASSET_LICENSES.md).
The code has no licence yet.
