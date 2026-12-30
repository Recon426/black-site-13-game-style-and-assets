extends SceneTree
## Photographs the corridor in every direction and saves the picture that metal and wet surfaces reflect.
## Needs a screen:  godot --script tools/capture_reflections.gd
## Run it again after changing the lamps or walls, then let Godot re-import the picture.

const OUT := "res://assets/environment/reflections/corridor.exr"
const EYE := Vector3(0.0, 1.5, -7.0)
const SIZE := Vector2i(512, 256)
# Looking direction and up for each face.
const FACES := [
	[Vector3.RIGHT, Vector3.UP], [Vector3.LEFT, Vector3.UP], [Vector3.UP, Vector3.BACK],
	[Vector3.DOWN, Vector3.FORWARD], [Vector3.BACK, Vector3.UP], [Vector3.FORWARD, Vector3.UP],
]


func _initialize() -> void:
	var level: Node = load("res://scenes/test_corridor.tscn").instantiate()
	for lamp: Node in level.find_children("Light*", "OmniLight3D", true, false):
		lamp.set_script(null) # no flicker
	var view := SubViewport.new()
	view.size = Vector2i(256, 256)
	view.use_hdr_2d = true
	view.render_target_update_mode = SubViewport.UPDATE_ALWAYS
	root.add_child(view)
	view.add_child(level)
	await process_frame
	level.process_mode = Node.PROCESS_MODE_DISABLED
	level.find_child("Flashlight", true, false).visible = false
	level.find_child("Player", true, false).visible = false
	for canvas: Node in level.find_children("*", "CanvasLayer", true, false):
		canvas.set("visible", false)
	for ghoul: Node in level.find_children("Ghoul*", "CharacterBody3D", true, false):
		ghoul.set("visible", false)
	var env: Environment = (level.find_child("Environment", true, false) as WorldEnvironment).environment
	env.volumetric_fog_enabled = false
	env.glow_enabled = false
	env.tonemap_mode = Environment.TONE_MAPPER_LINEAR
	var camera := Camera3D.new()
	camera.fov = 90.0
	view.add_child(camera)
	camera.make_current()
	var shots: Array[Image] = []
	var bases: Array[Basis] = []
	for face: Array in FACES:
		camera.look_at_from_position(EYE, EYE + (face[0] as Vector3), face[1])
		for i in 6:
			await process_frame
		await RenderingServer.frame_post_draw
		shots.append(view.get_texture().get_image())
		bases.append(camera.global_basis)
	var out := Image.create_empty(SIZE.x, SIZE.y, false, Image.FORMAT_RGBH)
	for y in SIZE.y:
		for x in SIZE.x:
			# The same layout PanoramaSkyMaterial reads: the left edge is -Z, then +X.
			var a := (x + 0.5) / SIZE.x * TAU
			var b := (y + 0.5) / SIZE.y * PI
			var dir := Vector3(sin(a) * sin(b), cos(b), -cos(a) * sin(b))
			var best := 0
			for i in 6:
				if dir.dot(-bases[i].z) > dir.dot(-bases[best].z):
					best = i
			var p := dir * bases[best] # into the camera's own axes
			var px := Vector2i(((Vector2(p.x, -p.y) / -p.z) * 0.5 + Vector2(0.5, 0.5)) * 256.0)
			var c := shots[best].get_pixelv(px.clamp(Vector2i.ZERO, Vector2i(255, 255)))
			out.set_pixel(x, y, Color(minf(c.r, 12.0), minf(c.g, 12.0), minf(c.b, 12.0)))
	print("saved ", out.save_exr(ProjectSettings.globalize_path(OUT)), " format ", shots[0].get_format())
	quit()
