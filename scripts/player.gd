extends CharacterBody3D
## First-person player: movement, flashlight, pistol, interaction and health.

const WALK_SPEED := 3.0
const SPRINT_SPEED := 5.2
const CROUCH_SPEED := 1.6
const ACCELERATION := 12.0
const MOUSE_SENSITIVITY := 0.0022
const STAND_HEIGHT := 1.8
const CROUCH_HEIGHT := 1.1
const REACH := 2.4

const MAG_SIZE := 7
const BODY_DAMAGE := 34
const HEAD_DAMAGE := 100
const FIRE_DELAY := 0.22
const SLIDE_LOCK := 0.032
const MAX_BULLET_HOLES := 30

const LAYER_WORLD := 1
const LAYER_GHOUL := 4

const SHOTS: Array[AudioStream] = [
	preload("res://assets/audio/pistol/m1911_shot_01.wav"),
	preload("res://assets/audio/pistol/m1911_shot_02.wav"),
	preload("res://assets/audio/pistol/m1911_shot_05.wav"),
]
const STEPS: Array[AudioStream] = [
	preload("res://assets/audio/player/footsteps/owlish_hard_footstep1.ogg"),
	preload("res://assets/audio/player/footsteps/owlish_hard_footstep2.ogg"),
	preload("res://assets/audio/player/footsteps/owlish_hard_footstep3.ogg"),
	preload("res://assets/audio/player/footsteps/owlish_hard_footstep4.ogg"),
]
const LOAD_ROUND: AudioStream = preload("res://assets/audio/pistol/load_round.wav")
const DRY_FIRE: AudioStream = preload("res://assets/audio/pistol/dry_fire.wav")
const MAG_OUT: AudioStream = preload("res://assets/audio/pistol/reload_mag_out.wav")
const MAG_IN: AudioStream = preload("res://assets/audio/pistol/reload_mag_in.wav")
const SLIDE_SOUND: AudioStream = preload("res://assets/audio/pistol/reload_slide.wav")
# Seconds into each reload clip at which its sounds play.
const RELOAD_CUES := {
	&"reload_tactical": [[0.585, MAG_OUT], [1.48, MAG_IN]],
	&"reload_speed": [[0.295, MAG_OUT], [0.7, MAG_IN], [0.965, SLIDE_SOUND]],
	&"reload_slide_stop": [[0.225, MAG_OUT], [0.76, MAG_IN], [1.155, SLIDE_SOUND]],
}
const CLICK_SOUND: AudioStream = preload("res://assets/audio/player/flashlight_click_1.wav")
const HURT_SOUND: AudioStream = preload("res://assets/audio/player/voice/owlish_gasp1.ogg")
const BULLET_HOLE: Texture2D = preload("res://assets/decals/bullet/bullet_hole.png")
const BULLET_HOLE_NORMAL: Texture2D = preload("res://assets/decals/bullet/bullet_hole_normal.png")
const BULLET_HOLE_ORM: Texture2D = preload("res://assets/decals/bullet/bullet_hole_orm.png")

var health := 100
var ammo := MAG_SIZE
var reserve := 14
var dead := false

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _can_fire := true
var _reloading := false
var _crouched := false
var _step_distance := 0.0
var _anim: AnimationPlayer
var _skeleton: Skeleton3D
var _lens: BaseMaterial3D
var _muzzle_bone := -1
var _slide_bone := -1
var _slide_locked := false
var _empty_reloads := 0
var _reload_id := 0
var _bullet_holes: Array[Node] = []

@onready var _collision: CollisionShape3D = $Collision
@onready var _head: Node3D = $Head
@onready var _camera: Camera3D = $Head/Camera
@onready var _flashlight: SpotLight3D = $Head/Camera/Flashlight
@onready var _weapon: Node3D = $Head/Camera/Weapon
@onready var _muzzle: Node3D = $Head/Camera/Weapon/Muzzle
@onready var _muzzle_light: OmniLight3D = $Head/Camera/Weapon/Muzzle/Light
@onready var _muzzle_sprite: Sprite3D = $Head/Camera/Weapon/Muzzle/Sprite
@onready var _shot_audio: AudioStreamPlayer = $ShotAudio
@onready var _step_audio: AudioStreamPlayer = $StepAudio
@onready var _misc_audio: AudioStreamPlayer = $MiscAudio
@onready var _pistol_audio: AudioStreamPlayer = $PistolAudio
@onready var _hud: CanvasLayer = $HUD


func _enter_tree() -> void:
	_add_key("move_forward", KEY_W)
	_add_key("move_back", KEY_S)
	_add_key("move_left", KEY_A)
	_add_key("move_right", KEY_D)
	_add_key("sprint", KEY_SHIFT)
	_add_key("crouch", KEY_CTRL)
	_add_key("flashlight", KEY_F)
	_add_key("reload", KEY_R)
	_add_key("interact", KEY_E)
	if not InputMap.has_action("fire"):
		InputMap.add_action("fire")
		var click := InputEventMouseButton.new()
		click.button_index = MOUSE_BUTTON_LEFT
		InputMap.action_add_event("fire", click)


func _ready() -> void:
	add_to_group("player")
	Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	_muzzle_light.visible = false
	_muzzle_sprite.visible = false
	_setup_arms()
	_isolate_view_model()
	_update_hud()


func _unhandled_input(event: InputEvent) -> void:
	if dead:
		if event.is_action_pressed("reload"):
			get_tree().reload_current_scene()
		return
	if event is InputEventMouseMotion and Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
		var motion := event as InputEventMouseMotion
		rotate_y(-motion.relative.x * MOUSE_SENSITIVITY)
		_head.rotation.x = clampf(
			_head.rotation.x - motion.relative.y * MOUSE_SENSITIVITY, -1.45, 1.45
		)
	elif event.is_action_pressed("ui_cancel"):
		Input.mouse_mode = Input.MOUSE_MODE_VISIBLE
	elif event.is_action_pressed("fire"):
		if Input.mouse_mode == Input.MOUSE_MODE_CAPTURED:
			_fire()
		else:
			Input.mouse_mode = Input.MOUSE_MODE_CAPTURED
	elif event.is_action_pressed("reload"):
		_reload()
	elif event.is_action_pressed("flashlight"):
		_flashlight.visible = not _flashlight.visible
		if _lens:
			_lens.emission_enabled = _flashlight.visible
		_play(_misc_audio, CLICK_SOUND)
	elif event.is_action_pressed("interact"):
		var target := _interact_target()
		if target != null:
			target.call("interact", self)


func _physics_process(delta: float) -> void:
	if not is_on_floor():
		velocity.y -= _gravity * delta
	var direction := Vector3.ZERO
	if not dead:
		_update_crouch(delta)
		var input := Input.get_vector("move_left", "move_right", "move_forward", "move_back")
		direction = global_basis * Vector3(input.x, 0.0, input.y)
	var speed := WALK_SPEED
	if _crouched:
		speed = CROUCH_SPEED
	elif Input.is_action_pressed("sprint"):
		speed = SPRINT_SPEED
	var target := direction * speed
	velocity.x = move_toward(velocity.x, target.x, ACCELERATION * speed * delta)
	velocity.z = move_toward(velocity.z, target.z, ACCELERATION * speed * delta)
	move_and_slide()
	_update_steps(delta)


func _process(_delta: float) -> void:
	if dead:
		return
	_update_arms()
	var target := _interact_target()
	_hud.call("set_prompt", "" if target == null else "[E] " + str(target.call("get_prompt")))


func take_damage(amount: int) -> void:
	if dead:
		return
	health = maxi(0, health - amount)
	_play(_misc_audio, HURT_SOUND)
	_hud.call("flash_damage")
	_update_hud()
	if health == 0:
		_die()


func add_ammo(amount: int) -> void:
	reserve += amount
	_play_pistol(LOAD_ROUND)
	_update_hud()


func heal(amount: int) -> void:
	health = mini(100, health + amount)
	_update_hud()


func _die() -> void:
	dead = true
	_weapon.visible = false
	_hud.call("set_prompt", "")
	_hud.call("show_message", "YOU DIED\nPress R to restart", 0.0)
	var tween := create_tween().set_parallel()
	tween.tween_property(_head, "position:y", 0.25, 0.7).set_ease(Tween.EASE_IN)
	tween.tween_property(_head, "rotation:z", 1.2, 0.7)


func _fire() -> void:
	if not _can_fire or _reloading:
		return
	if ammo <= 0:
		_play_pistol(DRY_FIRE)
		return
	_can_fire = false
	ammo -= 1
	_slide_locked = ammo == 0
	_shot_audio.pitch_scale = randf_range(0.96, 1.04)
	_play(_shot_audio, SHOTS[randi() % SHOTS.size()])
	_head.rotation.x = minf(1.45, _head.rotation.x + 0.018)
	_update_hud()
	_play_clip(&"fire", 0.0)
	_muzzle_flash()
	_hit_scan()
	get_tree().call_group("ghouls", "hear_noise", global_position, 30.0)
	await get_tree().create_timer(FIRE_DELAY).timeout
	_can_fire = true


func _hit_scan() -> void:
	var from := _camera.global_position
	var to := from - _camera.global_basis.z * 60.0
	var query := PhysicsRayQueryParameters3D.create(from, to, LAYER_WORLD | LAYER_GHOUL)
	query.exclude = [get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return
	var collider: Node3D = hit["collider"]
	var point: Vector3 = hit["position"]
	var normal: Vector3 = hit["normal"]
	if collider.has_method("take_hit"):
		var headshot := point.y - collider.global_position.y > 1.5
		collider.call("take_hit", HEAD_DAMAGE if headshot else BODY_DAMAGE)
	else:
		_add_bullet_hole(collider, point, normal)


func _add_bullet_hole(parent: Node3D, point: Vector3, normal: Vector3) -> void:
	var decal := Decal.new()
	decal.texture_albedo = BULLET_HOLE
	decal.texture_normal = BULLET_HOLE_NORMAL
	decal.texture_orm = BULLET_HOLE_ORM
	# Deep enough to reach the wall itself, which can sit a few centimetres off its collision box.
	decal.size = Vector3(0.09, 0.25, 0.09)
	parent.add_child(decal)
	var side := Vector3.UP if absf(normal.y) < 0.9 else Vector3.RIGHT
	var x_axis := side.cross(normal).normalized()
	decal.global_transform = Transform3D(Basis(x_axis, normal, x_axis.cross(normal)), point)
	_bullet_holes.append(decal)
	if _bullet_holes.size() > MAX_BULLET_HOLES:
		var oldest: Node = _bullet_holes.pop_front()
		if is_instance_valid(oldest):
			oldest.queue_free()


func _muzzle_flash() -> void:
	_muzzle_light.visible = true
	_muzzle_sprite.visible = true
	_muzzle_sprite.rotation.z = randf() * TAU
	await get_tree().create_timer(0.05).timeout
	_muzzle_light.visible = false
	_muzzle_sprite.visible = false


func _reload() -> void:
	if _reloading or ammo == MAG_SIZE or reserve <= 0:
		return
	_reloading = true
	var clip := &"reload_tactical"
	if ammo == 0:
		# The two empty reloads take turns.
		clip = &"reload_speed" if _empty_reloads % 2 == 0 else &"reload_slide_stop"
		_empty_reloads += 1
	_reload_id += 1
	_play_clip(clip, 0.08)
	for cue: Array in RELOAD_CUES[clip]:
		_reload_cue(cue[0], cue[1], _reload_id)
	await get_tree().create_timer(_anim.get_animation(clip).length).timeout
	_reloading = false
	if dead:
		return
	# The clip ends in the idle pose with the magazines swapped, so blending would show it.
	_play_clip(&"idle", 0.0)
	var needed := mini(MAG_SIZE - ammo, reserve)
	ammo += needed
	reserve -= needed
	_slide_locked = false
	_update_hud()


func _reload_cue(seconds: float, sound: AudioStream, id: int) -> void:
	await get_tree().create_timer(seconds).timeout
	if id == _reload_id and not dead:
		_play_pistol(sound)


func _hold_slide_open() -> void:
	# After the last shot the slide stays back until a reload clip releases it.
	if not _slide_locked or _reloading:
		return
	var rest := _skeleton.get_bone_rest(_slide_bone).origin
	_skeleton.set_bone_pose_position(_slide_bone, rest + Vector3.DOWN * SLIDE_LOCK)


func _setup_arms() -> void:
	# The hands, pistol and its light share one skeleton, so each clip moves them all.
	_anim = _weapon.find_children("*", "AnimationPlayer", true, false)[0]
	_skeleton = _weapon.find_children("*", "Skeleton3D", true, false)[0]
	_muzzle_bone = _skeleton.find_bone("muzzle")
	_slide_bone = _skeleton.find_bone("slide")
	_anim.mixer_applied.connect(_hold_slide_open)
	for clip: StringName in [&"idle", &"walk", &"sprint"]:
		_anim.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	_play_clip(&"draw", 0.0)


func _update_arms() -> void:
	var tip := _skeleton.get_bone_global_pose(_muzzle_bone).origin
	_muzzle.global_position = _skeleton.global_transform * tip
	var playing := StringName(_anim.current_animation)
	if _anim.is_playing() and (playing in [&"draw", &"fire"] or RELOAD_CUES.has(playing)):
		return
	var speed := Vector2(velocity.x, velocity.z).length()
	var clip := &"idle"
	if speed > WALK_SPEED + 0.5:
		clip = &"sprint"
	elif speed > 0.4:
		clip = &"walk"
	if _anim.current_animation != clip:
		_play_clip(clip, 0.18)


func _play_clip(clip: StringName, blend: float) -> void:
	if _anim.current_animation == clip:
		_anim.stop()
	_anim.play(clip, blend)


func _isolate_view_model() -> void:
	# Keep the flashlight beam from lighting, or being blocked by, the held items.
	_flashlight.light_cull_mask = 1
	for node: Node in _weapon.find_children("*", "MeshInstance3D", true, false):
		var mesh := node as MeshInstance3D
		mesh.layers = 2
		mesh.extra_cull_margin = 1.0
		mesh.cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
		for surface in mesh.mesh.get_surface_count():
			var material := mesh.mesh.surface_get_material(surface) as BaseMaterial3D
			if material.resource_name == "Skin":
				# Light bleeding through the skin is what stops it looking like plastic.
				material.subsurf_scatter_enabled = true
				material.subsurf_scatter_skin_mode = true
				material.subsurf_scatter_strength = 0.35
			elif material.resource_name == "LightLens":
				_lens = material
				_lens.emission_enabled = true
				_lens.emission_energy_multiplier = 3.0


func _interact_target() -> Node3D:
	var from := _camera.global_position
	var to := from - _camera.global_basis.z * REACH
	var query := PhysicsRayQueryParameters3D.create(from, to, LAYER_WORLD)
	query.exclude = [get_rid()]
	var hit := get_world_3d().direct_space_state.intersect_ray(query)
	if hit.is_empty():
		return null
	var collider: Node3D = hit["collider"]
	return collider if collider.has_method("interact") else null


func _update_crouch(delta: float) -> void:
	var wants := Input.is_action_pressed("crouch")
	if _crouched and not wants:
		# Stay down while something is overhead.
		wants = test_move(global_transform, Vector3.UP * (STAND_HEIGHT - CROUCH_HEIGHT))
	if wants != _crouched:
		_crouched = wants
		var height := CROUCH_HEIGHT if _crouched else STAND_HEIGHT
		(_collision.shape as CapsuleShape3D).height = height
		_collision.position.y = height * 0.5
	var eye := 0.95 if _crouched else 1.65
	_head.position.y = lerpf(_head.position.y, eye, minf(1.0, delta * 10.0))


func _update_steps(delta: float) -> void:
	var moved := Vector2(velocity.x, velocity.z).length() * delta
	if not is_on_floor() or moved < 0.001:
		return
	_step_distance += moved
	if _step_distance > 1.7:
		_step_distance = 0.0
		_step_audio.volume_db = -22.0 if _crouched else -12.0
		_step_audio.pitch_scale = randf_range(0.92, 1.08)
		_play(_step_audio, STEPS[randi() % STEPS.size()])
		if Input.is_action_pressed("sprint") and not _crouched:
			get_tree().call_group("ghouls", "hear_noise", global_position, 9.0)


func _update_hud() -> void:
	_hud.call("set_stats", health, ammo, reserve)


func _play(player: AudioStreamPlayer, stream: AudioStream) -> void:
	player.stream = stream
	player.play()


## Pistol handling sounds overlap, so the slide does not cut off the magazine.
func _play_pistol(stream: AudioStream) -> void:
	if not _pistol_audio.playing:
		_pistol_audio.play()
	(_pistol_audio.get_stream_playback() as AudioStreamPlaybackPolyphonic).play_stream(stream)


func _add_key(action: StringName, key: Key) -> void:
	if InputMap.has_action(action):
		return
	InputMap.add_action(action)
	var event := InputEventKey.new()
	event.physical_keycode = key
	InputMap.action_add_event(action, event)
