"""Export only what the game uses, not the whole asset library.

Run after a scene or script starts using new assets:  python3 tools/set_export_filter.py
Lists every scene, script and referenced asset. Godot adds what those depend on (model textures and so on),
but it does not follow preload() in scripts by itself, which is why the list is written out.
"""
import pathlib, re
ROOT = pathlib.Path(__file__).resolve().parent.parent
NOT_YET = {'operative.tscn', 'operative.gd'}              # ready to use, but nothing in the level shows it: take it off this list once something does
src = [f for f in (*ROOT.glob('scenes/*.tscn'), *ROOT.glob('scripts/*.gd')) if f.name not in NOT_YET]
used = {f.relative_to(ROOT).as_posix() for f in src}
for f in [ROOT / 'project.godot', *src]:
    used |= set(re.findall(r'res://(assets/[^"\n]+)', f.read_text(encoding='utf-8')))
used |= {'default_bus_layout.tres', 'scripts/shot_smear.gdshader'}
missing = [u for u in sorted(used) if not (ROOT / u).is_file()]
assert not missing, f'referenced but not a file: {missing}'
files = ', '.join(f'"res://{u}"' for u in sorted(used))
p = ROOT / 'export_presets.cfg'
s = re.sub(r'\nexport_files=.*', '', p.read_text())
s = re.sub(r'export_filter=".*"', lambda _: f'export_filter="resources"\nexport_files=PackedStringArray({files})', s)
s = re.sub(r'exclude_filter=".*"', 'exclude_filter=""', s)
p.write_text(s)
print(len(used), 'files listed')
