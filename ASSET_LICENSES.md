# Black Site 13: asset sources

Everything here allows commercial use. Most files are CC0 (public domain, no credit needed). **Seven models need a credit in the game: see the next section.**

## Credits you must show in the game

Copy these into the credits screen:

- "Thin Zombie" by Rosswet Mobile, CC BY 3.0, https://opengameart.org/content/thin-zombie-awake-zombie-asset (rescaled, converted) - `enemies/thin_zombie`
- "Zombie" by pixelhouse, CC BY 3.0, https://opengameart.org/content/zombie (rescaled, animations merged) - `enemies/pixelhouse_zombie`
- "Security Locker" by bobjh, CC BY 4.0, https://opengameart.org/content/security-locker (textures resized) - `props/facility/security_locker`
- "Hospital Screen" by Ouren, CC BY 3.0, https://opengameart.org/content/hospital-screen (rescaled, converted) - `props/medical_lab/hospital_screen`
- "letto" by TiZiana (http://www.unbruco.it/offcircle/index_en.html), edits by qubodup, CC BY 3.0, https://opengameart.org/content/small-hospital-bed (rescaled, converted) - `props/medical_lab/hospital_bed`
- "Retro Computer Terminal" by Mophs, CC BY 4.0, https://opengameart.org/content/retro-computer-terminal (converted) - `props/facility/crt_terminal`
- Hand from "LibHand" by Marin Saric, CC BY 3.0, https://github.com/agijsberts/libhand (reposed, simplified, new nails and skin detail) - `player/arms/fps_hands`, `player/arms/player_arms`, `player/operative`

Licence texts: https://creativecommons.org/licenses/by/3.0/ and https://creativecommons.org/licenses/by/4.0/

## Sources

| Folder | Source |
|---|---|
| `environment`, `pickups`, `player`, `props` | Poly Haven, `https://polyhaven.com/a/<folder name>` |
| `materials/*` except `metal` and `overlays` | Poly Haven, `https://polyhaven.com/a/<folder name>` |
| `materials/metal`, `materials/overlays`, `decals/leaks`, `decals/signs` | ambientCG, `https://ambientcg.com/view?id=<folder name>` |
| `decals/splatter_white` | Dino0040, https://opengameart.org/content/100-grunge-brushstrokes-and-splatters-set |
| `decals/signs_flat` | Savino, https://opengameart.org/content/environment-decals |
| `decals/paper` | Q_x, https://opengameart.org/content/various-old-paper-stains-drops-and-other |
| `decals/bullet` | musdasch, https://opengameart.org/content/bullet-decal |
| `animations` | Quaternius, https://quaternius.com (Universal Animation Library 1 and 2, free tier) |
| `vfx/particles`, `ui`, `audio/ui` | Kenney, https://kenney.nl (copies from opengameart.org) |
| `audio/pistol/shot_indoor_*`, `shot_outdoor_*` | The Free Firearm Sound Library (CC0), Walther PPQ takes, https://opengameart.org/content/the-free-firearm-sound-library . Echo added by `tools/make_shot_sounds.py` |
| `audio/player/ear_ringing` | Made for this project by `tools/make_shot_sounds.py`: no credit needed |
| `audio/pistol/m1911_shot_*` (not used by the game now) | The Free Firearm Sound Library, https://opengameart.org/content/the-free-firearm-sound-library (cut into single shots) |
| `audio/pistol/pistol_reload_layer.wav` (not used by the game now) | zer0_sol, https://opengameart.org/content/handgun-reload-sound-effect |
| `audio/pistol/load_round`, `reload_mag_in`, `reload_mag_out`, `reload_slide`, `dry_fire` | The owner's own recordings, cut by `tools/cut_pistol_sounds.py`: no credit needed |
| `audio/ghoul/creature`, `audio/ambience/loops` | rubberduck, https://opengameart.org/content/80-cc0-creature-sfx and https://opengameart.org/content/30-cc0-sfx-loops |
| `audio/ghoul/zombie` | artisticdude, https://opengameart.org/content/zombies-sound-pack |
| `audio/ghoul/female_scream.ogg` | https://opengameart.org/content/female-scream-1 |
| `audio/facility/metal` | qubodup, https://opengameart.org/content/metal-interactions |
| `audio/facility/static` | bretbernhoft, https://opengameart.org/content/frequency-static-sound-effects (first 30 seconds of three files) |
| `audio/ambience/abandoned_passages_loop.ogg` | congusbongus, https://opengameart.org/content/abandoned-passages-horror-ambience-loop |
| `audio/ambience/*.mp3` | Joth, https://opengameart.org/content/ambience-pack-1-sci-fi-horror |
| `environment/facility_kit` | Quaternius, https://opengameart.org/content/modular-sci-fi-megakit |
| `environment/corridor_kit`; `props/facility/` gas_cylinder, medical_trolley, metal_shelving, electric_box, electric_panel, barracks_bed | Jhan Gutierrez, https://opengameart.org/content/free3dasylum (shipped without textures; Poly Haven and ambientCG materials added; floor and ceiling tiles are simple slabs made for this project) |
| `environment/industrial/industrial_*` | a52 and rubberduck, https://opengameart.org/content/pbr-industrial-asset-pack |
| `environment/industrial/storage_tank_*` | rubberduck, https://opengameart.org/content/industrial-extension-pack-1-tanks |
| `environment/industrial/pressure_tank_*` | rubberduck, https://opengameart.org/content/industrial-extension-pack-4-more-tanks |
| `environment/doors, player/flashlight` | Poly Haven (torch recoloured black) |
| `player/pistol/duty_pistol` | Made for this project from the owner's reference picture: no credit needed |
| `player/arms/fps_hands`, `player/arms/player_arms` | LibHand hands (credit above) with this project's own gloves, sleeves, `duty_pistol` and light |
| `player/operative` | This project's own clothes, gear and gloves, fitted over the MakeHuman base body (CC0, http://www.makehumancommunity.org; the body itself is not in the model). Bare fingers and wrists from LibHand (credit above). Skeleton and clips from Quaternius Universal Animation Library 1 (CC0) |
| `player/arms/fps_arms*` | para, https://opengameart.org/content/fps-arms-rigged-only . `fps_arms_gloved` and `fps_arms_bare` are edited from it and also contain the loafbrr_1 pistol and the Poly Haven torch; the sleeve cloth is Poly Haven `denim_fabric` (recoloured) |
| `player/pistol/animatable_pistol` | loafbrr_1, https://opengameart.org/content/pistol-5 (darkened) |
| `pickups/keycard` | codeinfernogames, https://opengameart.org/content/3d-keycard |
| `pickups/first_aid_kit` | GGBotNet, https://opengameart.org/content/first-aid-kit-3d |
| `audio/**/owlish_*`, and `audio/pickups/loose_rounds.ogg` cut from `owlish_pill_bottle.ogg` | OwlishMedia, https://opengameart.org/content/sound-effects-pack |
| `audio/**/sfx100v2_*, a_*, b_*` | rubberduck, https://opengameart.org/content/100-cc0-sfx-2 , https://opengameart.org/content/100-cc0-sfx , https://opengameart.org/content/100-cc0-metal-and-wood-sfx |
| `audio/player/footsteps/metal_steps_*` | Thimras, https://opengameart.org/content/metal-footsteps-on-concrete |
| `audio/player/breathing_tired.wav` | mikeask, https://opengameart.org/content/breathing-tired |
| `audio/player/flashlight_click_*, audio/facility/impacts_misc/clank1.wav` | BMacZero, https://opengameart.org/content/mechanical-sounds |
| `audio/facility/doors/qubodup_*, audio/ghoul/ghostbreath.ogg` | qubodup, https://opengameart.org/content/door-open-door-close-set , https://opengameart.org/content/ghost-breath |
| `audio/facility/doors/*elevator*` | sinny, PagDev and fvcalderan, https://opengameart.org/content/old-elevator-door , https://opengameart.org/content/elevatordoor , https://opengameart.org/content/elevator-ding |
| `audio/facility/alarms` | TinyWorlds, aquinn and Frenchyboy, https://opengameart.org/content/storm-siren , https://opengameart.org/content/sirens-and-alarm-noise , https://opengameart.org/content/alarm-2 |
| `audio/ghoul/horrorbreathing.ogg` | primbal, https://opengameart.org/content/horror-breathing |
| `audio/ghoul/feeding/squish_*` | EZduzziteh, https://opengameart.org/content/squish-sounds-effects |
| `audio/announcements` | TheStaticTurtle, https://opengameart.org/content/countdown-voiceover-robotic |

## Known fixes needed

- `steel_frame_shelves_01` is 10 times too large: set its scale to 0.1.
- `service_pistol` contains two pistols, spare magazines and a round in one file. It has no rig.
- Kits such as `modular_airduct_*`, `modular_electric_cables` and `modular_industrial_pipes_01` hold many pieces in one file: split them into scenes.
- `decals/splatter_white` is white on transparent: tint it with the Decal node's modulate colour.
- `animatable_pistol` has separate slide, hammer, trigger and magazine parts. The animated copy is inside `fps_arms_gloved`. Its spare magazine sits beside it as its own object.
- `duty_pistol` has separate `Slide`, `Barrel`, `Trigger`, `Controls`, `Light` and `Magazine` parts, plus `Muzzle`, `Beam` and `Eject` marker points. The magazine holds `Round1` (top) to `Round7` and a `Follower`; hide rounds from the bottom up and lower the follower by 9.8 mm for each one left. The magazine and a single cartridge also come as their own files. The game uses it through `fps_hands`; run `tools/build_hands.py` after changing it.
- `fps_hands` is the one the game uses: fingerless gloves and sleeves, with the light mounted on the pistol. `player_arms` is the same pair of arms without the pistol, with the clips `pose_relaxed`, `pose_partly_closed`, `pose_grasp`, `pose_reach`, `pose_push`, `pose_fist` and `pose_point`.
- `operative` is the whole player character: about 81,000 triangles with the holstered pistol, 1.83 m tall in boots, every piece of gear its own mesh so it can be hidden or swapped. It has two pistols, `Pistol_Holstered` and `Pistol_Hand`: show one at a time (`scenes/operative.tscn` does this). Its skeleton uses the Universal Animation Library's bone names, so other clips from `animations/` fit it.
- `fps_arms_gloved` / `fps_arms_bare` (earlier versions, not used) hold the pistol and torch and have `idle`, `walk`, `sprint`, `draw`, `fire`, `reload_tactical`, `reload_speed` and `reload_slide_stop` clips. `fps_arms` is the unedited original.
- `facility_kit` walls carry a small "A" logo in `T_Decals.png`: edit that one image to put your own logo everywhere.
- `rollershutter_door` contains two shutters, one with graffiti: hide that one.
- `keycard` is a very simple placeholder.
- Doors are separate pieces with no opening animation: slide or rotate them with a Tween.
- Models listed above that came without normal, occlusion, roughness or metalness maps had them made or connected by `tools/build_pbr.py`. The Thin Zombie's colour map was also edited (painted highlights removed). `environment/reflections` is a picture of this project's own level.
