extends CharacterBody3D
## First-person player: movement, flashlight, pistol, interaction and health.
##
## The pistol works like a real one. Rounds live in magazines, one more sits in the chamber,
## and nothing on screen counts them: the player takes the magazine out and looks at it.
## Loose rounds have to be pressed into a magazine by hand before they can be fired.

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
# From one round to the next inside a magazine, in the space of its bones.
const ROUND_STEP := Vector3(0.0, -0.002817, -0.009391)
# Where the magazine model sits on the magazine bone.
const MAGAZINE_ON_BONE := Transform3D(
	Basis(Vector3.RIGHT, Vector3.BACK, Vector3.DOWN), Vector3(0.0, 0.023055, 0.10653)
)
const HIDDEN := Vector3.ONE * 0.0001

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
const PICK_UP: AudioStream = preload("res://assets/audio/pickups/loose_rounds.ogg")
# Seconds into each clip at which its sounds play.
const CUES := {
	&"reload_tactical": [[0.585, MAG_OUT], [1.48, MAG_IN]],
	&"reload_speed": [[0.295, MAG_OUT], [0.7, MAG_IN], [0.965, SLIDE_SOUND]],
	&"reload_slide_stop": [[0.225, MAG_OUT], [0.76, MAG_IN], [1.155, SLIDE_SOUND]],
	&"mag_check": [[0.325, MAG_OUT], [2.3, MAG_IN]],
	&"load_round": [[0.14, LOAD_ROUND]],
	&"rack": [[0.53, SLIDE_SOUND]],
}
# When an empty magazine drops out of the grip.
const DROP_TIME := {&"reload_speed": 0.3, &"reload_slide_stop": 0.24}
const RACK_RELEASE := 0.53
const LOAD_SWAP := 0.47
const LOADING_LIGHT_ANGLE := -0.5
const SPILL_ENERGY := 0.22
const CLICK_SOUND: AudioStream = preload("res://assets/audio/player/flashlight_click_1.wav")
const HURT_SOUND: AudioStream = preload("res://assets/audio/player/voice/owlish_gasp1.ogg")
const BULLET_HOLE: Texture2D = preload("res://assets/decals/bullet/bullet_hole.png")
const BULLET_HOLE_NORMAL: Texture2D = preload("res://assets/decals/bullet/bullet_hole_normal.png")
const BULLET_HOLE_ORM: Texture2D = preload("res://assets/decals/bullet/bullet_hole_orm.png")

var health := 100
## Rounds in the magazine that is in the pistol.
var magazine := MAG_SIZE - 1
## True when a round is in the chamber.
var chambered := true
## Rounds in each magazine carried on the belt.
var spares: Array[int] = [MAG_SIZE, MAG_SIZE]
## Rounds that are not in a magazine yet.
var loose := 0
var dead := false

var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _can_fire := true
# True while both hands are taken: reloading, looking, loading or racking.
var _busy := false
var _loading := false
var _stop_loading := false
# The striker is set when the slide moves, and one trigger pull spends it.
var _striker_set := true
# Rounds shown in the magazine in the pistol and in the one in the hand. -1 hides it.
var _shown: Array[int] = [MAG_SIZE - 1, MAG_SIZE]
var _magazine_bones: Array[Dictionary] = []
var _load_hint_shown := false
var _spill_light := OmniLight3D.new()
var _crouched := false
var _step_distance := 0.0
var _anim: AnimationPlayer
var _skeleton: Skeleton3D
var _lens: BaseMaterial3D
var _muzzle_bone := -1
var _slide_bone := -1
var _slide_locked := false
var _empty_reloads := 0
var _clip_id := 0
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
	_add_key("check_magazine", KEY_Q)
	_add_key("load_rounds", KEY_T)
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
	elif event.is_action_pressed("check_magazine"):
		_check_magazine()
	elif event.is_action_pressed("load_rounds"):
		_load_rounds()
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
	elif Input.is_action_pressed("sprint") and not _loading:
		speed = SPRINT_SPEED
	var target := direction * speed
	velocity.x = move_toward(velocity.x, target.x, ACCELERATION * speed * delta)
	velocity.z = move_toward(velocity.z, target.z, ACCELERATION * speed * delta)
	if _loading and Input.is_action_just_pressed("sprint"):
		_stop_loading = true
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
	loose += amount
	_play_pistol(PICK_UP)
	if not _load_hint_shown:
		_load_hint_shown = true
		_hud.call("show_message", "Loose rounds. Press T to load them into your magazines", 5.0)


func add_magazine(rounds: int) -> void:
	spares.append(rounds)
	_play_pistol(PICK_UP)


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
	if _loading:
		_stop_loading = true
	if not _can_fire or _busy:
		return
	if not chambered:
		# With the slide back the trigger is dead. With it forward the striker falls once.
		_play_clip(&"dry", 0.0)
		if _striker_set and not _slide_locked:
			_striker_set = false
			_play_pistol(DRY_FIRE)
		return
	_can_fire = false
	if magazine > 0:
		magazine -= 1
	else:
		chambered = false
		_slide_locked = true
	_shown[0] = magazine
	_shot_audio.pitch_scale = randf_range(0.96, 1.04)
	_play(_shot_audio, SHOTS[randi() % SHOTS.size()])
	_head.rotation.x = minf(1.45, _head.rotation.x + 0.018)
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


## Does what the pistol needs next: chamber a round, or change to the fullest magazine.
func _reload() -> void:
	if _loading:
		_stop_loading = true
	if _busy:
		return
	if not chambered and magazine > 0:
		_busy = true
		await _rack()
		_busy = false
		return
	var best := _fullest_spare(MAG_SIZE)
	if best < 0 or (spares[best] <= magazine and not _slide_locked):
		return
	_busy = true
	var fresh: int = spares.pop_at(best)
	_shown = [magazine, fresh]
	if _slide_locked:
		await _reload_empty(fresh)
	else:
		await _play_whole(&"reload_tactical", 0.08)
		spares.append(magazine)
		magazine = fresh
	if dead:
		return
	_shown[0] = magazine
	# The clip ends in the idle pose with the magazines swapped, so blending would show it.
	_play_now(&"idle")
	if not chambered and magazine > 0:
		await _rack()
	_busy = false


## The slide is back: the empty magazine drops, and the fresh one goes in before the slide closes.
func _reload_empty(fresh: int) -> void:
	# The two empty reloads take turns.
	var clip := &"reload_speed" if _empty_reloads % 2 == 0 else &"reload_slide_stop"
	_empty_reloads += 1
	_drop_magazine(DROP_TIME[clip], magazine)
	await _play_whole(clip, 0.08)
	magazine = fresh
	_close_slide()


func _drop_magazine(seconds: float, rounds: int) -> void:
	await get_tree().create_timer(seconds).timeout
	if dead:
		return
	var bone: int = _magazine_bones[0]["body"]
	var pose := _skeleton.global_transform * _skeleton.get_bone_global_pose(bone)
	_shown[0] = -1
	var dropped := DroppedMagazine.create(rounds)
	get_parent().add_child(dropped)
	dropped.global_transform = (pose * MAGAZINE_ON_BONE).orthonormalized()
	dropped.linear_velocity = velocity + Vector3.DOWN * 0.4
	dropped.angular_velocity = global_basis.x * 1.5


## The slide runs forward: it sets the striker and takes a round if the magazine has one.
func _close_slide() -> void:
	_slide_locked = false
	_striker_set = true
	if magazine > 0:
		magazine -= 1
		chambered = true
	_shown[0] = magazine


## Pulls the slide back over the top and lets it go.
func _rack() -> void:
	_play_clip(&"rack", 0.08)
	_play_cues(&"rack")
	await get_tree().create_timer(RACK_RELEASE).timeout
	if dead:
		return
	_close_slide()
	await get_tree().create_timer(_anim.get_animation(&"rack").length - RACK_RELEASE).timeout


## Takes the magazine out and turns it, so the player can count the rounds through its holes.
func _check_magazine() -> void:
	if _loading:
		_stop_loading = true
	if _busy:
		return
	_busy = true
	_shown[0] = magazine
	if _flashlight.visible:
		create_tween().tween_property(_spill_light, "light_energy", SPILL_ENERGY, 0.4)
	await _play_whole(&"mag_check", 0.08)
	create_tween().tween_property(_spill_light, "light_energy", 0.0, 0.3)
	_busy = false


## Presses loose rounds into magazines one at a time until none are left, all are full, or
## the player fires, sprints or presses a pistol key.
func _load_rounds() -> void:
	if _loading:
		_stop_loading = true
	if _busy or loose <= 0:
		return
	var target := _fullest_spare(MAG_SIZE - 1)
	var from_pistol := target < 0
	if from_pistol and magazine >= MAG_SIZE:
		return
	_busy = true
	_loading = true
	_stop_loading = false
	if from_pistol:
		_play_pistol(MAG_OUT)
	_shown = [-1 if from_pistol else magazine, magazine if from_pistol else spares[target]]
	_tilt_light(LOADING_LIGHT_ANGLE)
	await _play_whole(&"load_in", 0.08)
	while not dead and not _stop_loading and loose > 0:
		if _shown[1] == MAG_SIZE:
			# On to the next magazine. The one in the pistol comes last.
			target = -1 if from_pistol else _fullest_spare(MAG_SIZE - 1)
			if from_pistol or (target < 0 and magazine >= MAG_SIZE):
				break
			from_pistol = target < 0
			_play_now(&"load_next")
			await get_tree().create_timer(LOAD_SWAP).timeout
			_shown = [-1 if from_pistol else magazine, magazine if from_pistol else spares[target]]
			await get_tree().create_timer(
				_anim.get_animation(&"load_next").length - LOAD_SWAP
			).timeout
			continue
		await _play_whole(&"load_round", 0.0)
		if dead:
			return
		loose -= 1
		_shown[1] += 1
		if from_pistol:
			magazine = _shown[1]
		else:
			spares[target] = _shown[1]
	if dead:
		return
	_tilt_light(0.0)
	_play_now(&"load_out")
	await get_tree().create_timer(_anim.get_animation(&"load_out").length).timeout
	if dead:
		return
	if from_pistol:
		_play_pistol(MAG_IN)
	_shown[0] = magazine
	_loading = false
	_busy = false


## The spare with the most rounds, but no more than the limit. -1 when there is none.
func _fullest_spare(limit: int) -> int:
	var best := -1
	for i in spares.size():
		if spares[i] <= limit and (best < 0 or spares[i] > spares[best]):
			best = i
	return best


## The light is on the pistol, so it points down while the pistol is put away.
func _tilt_light(angle: float) -> void:
	create_tween().tween_property(_flashlight, "rotation:x", angle, 0.4).set_trans(Tween.TRANS_SINE)


func _play_whole(clip: StringName, blend: float) -> void:
	if blend > 0.0:
		_play_clip(clip, blend)
	else:
		_play_now(clip)
	_play_cues(clip)
	await get_tree().create_timer(_anim.get_animation(clip).length).timeout


## Starts a clip and poses the hands at once, so a changed round count never shows for a frame.
func _play_now(clip: StringName) -> void:
	_play_clip(clip, 0.0)
	_anim.advance(0.0)


func _play_cues(clip: StringName) -> void:
	_clip_id += 1
	if CUES.has(clip):
		for cue: Array in CUES[clip]:
			_play_cue(cue[0], cue[1], _clip_id)


func _play_cue(seconds: float, sound: AudioStream, id: int) -> void:
	await get_tree().create_timer(seconds).timeout
	if id == _clip_id and not dead:
		_play_pistol(sound)


## Runs after each animation step: holds the slide open and shows the rounds that are left.
func _finish_pose() -> void:
	if _slide_locked and not DROP_TIME.has(StringName(_anim.current_animation)):
		# After the last shot the slide stays back until something releases it.
		var open := _skeleton.get_bone_rest(_slide_bone).origin + Vector3.DOWN * SLIDE_LOCK
		open.y = minf(open.y, _skeleton.get_bone_pose_position(_slide_bone).y)
		_skeleton.set_bone_pose_position(_slide_bone, open)
	for i in 2:
		var bones := _magazine_bones[i]
		var count := _shown[i]
		_skeleton.set_bone_pose_scale(bones["body"], HIDDEN if count < 0 else Vector3.ONE)
		for k in MAG_SIZE:
			_skeleton.set_bone_pose_scale(bones["rounds"][k], Vector3.ONE if k < count else HIDDEN)
		var follower: int = bones["follower"]
		_skeleton.set_bone_pose_position(
			follower, _skeleton.get_bone_rest(follower).origin + ROUND_STEP * maxi(count, 0)
		)


func _setup_arms() -> void:
	# The hands, pistol and its light share one skeleton, so each clip moves them all.
	_anim = _weapon.find_children("*", "AnimationPlayer", true, false)[0]
	_skeleton = _weapon.find_children("*", "Skeleton3D", true, false)[0]
	_muzzle_bone = _skeleton.find_bone("muzzle")
	_slide_bone = _skeleton.find_bone("slide")
	for suffix: String in ["", "_2"]:
		var rounds: Array[int] = []
		for k in MAG_SIZE:
			rounds.append(_skeleton.find_bone("round%d%s" % [k + 1, suffix]))
		_magazine_bones.append({
			"body": _skeleton.find_bone("magazine" if suffix.is_empty() else "magazine2"),
			"follower": _skeleton.find_bone("follower" + suffix),
			"rounds": rounds,
		})
	_anim.mixer_applied.connect(_finish_pose)
	for clip: StringName in [&"idle", &"walk", &"sprint"]:
		_anim.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	_play_clip(&"draw", 0.0)


func _update_arms() -> void:
	var tip := _skeleton.get_bone_global_pose(_muzzle_bone).origin
	_muzzle.global_position = _skeleton.global_transform * tip
	var playing := StringName(_anim.current_animation)
	if _busy or (_anim.is_playing() and playing in [&"draw", &"fire", &"dry"]):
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
	# Stray light from the flashlight, to read the magazine by. It reaches only the held items.
	_spill_light.light_cull_mask = 2
	_spill_light.light_color = Color(1.0, 0.93, 0.8)
	_spill_light.light_energy = 0.0
	_spill_light.omni_range = 0.8
	_spill_light.position = Vector3(0.1, 0.06, -0.02)
	_camera.add_child(_spill_light)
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
	if not hit.is_empty():
		var collider: Node3D = hit["collider"]
		if collider.has_method("interact"):
			return collider
		to = hit["position"]
	# A magazine on the floor is small, so looking near it is enough.
	for magazine_on_floor: Node3D in get_tree().get_nodes_in_group(DroppedMagazine.GROUP):
		if magazine_on_floor.global_position.distance_to(to) < 0.35:
			return magazine_on_floor
	return null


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
		if Input.is_action_pressed("sprint") and not _crouched and not _loading:
			get_tree().call_group("ghouls", "hear_noise", global_position, 9.0)


func _update_hud() -> void:
	_hud.call("set_health", health)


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
