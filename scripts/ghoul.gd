extends CharacterBody3D
## Basic ghoul: waits, spots or hears the player, hunts them, attacks, staggers and dies.

enum State { IDLE, CHASE, ATTACK, STAGGER, DEAD }

const SIGHT_RANGE := 16.0
const ATTACK_RANGE := 1.7
const LOSE_TIME := 6.0
const LAYER_WORLD := 1

const GROWLS: Array[AudioStream] = [
	preload("res://assets/audio/ghoul/zombie/zombie_1.wav"),
	preload("res://assets/audio/ghoul/zombie/zombie_3.wav"),
	preload("res://assets/audio/ghoul/zombie/zombie_5.wav"),
	preload("res://assets/audio/ghoul/zombie/zombie_8.wav"),
]
const SCREAM: AudioStream = preload("res://assets/audio/ghoul/zombie/zombie_12.wav")

@export var max_health := 100
@export var walk_speed := 1.1
@export var run_speed := 3.6
@export var damage := 20

var _state := State.IDLE
var _health := 100
var _gravity: float = ProjectSettings.get_setting("physics/3d/default_gravity")
var _player: Node3D
var _goal := Vector3.ZERO
var _sees_player := false
var _unseen_time := 0.0
var _growl_timer := 3.0
var _bang_timer := 0.0
var _stagger_timer := 0.0
var _anim: AnimationPlayer

@onready var _model: Node3D = $Model
@onready var _agent: NavigationAgent3D = $Agent
@onready var _voice: AudioStreamPlayer3D = $Voice
@onready var _collision: CollisionShape3D = $Collision


func _ready() -> void:
	add_to_group("ghouls")
	_health = max_health
	_goal = global_position
	var found := _model.find_children("*", "AnimationPlayer", true, false)
	if found.is_empty():
		push_warning("Ghoul model has no AnimationPlayer.")
	else:
		_anim = found[0] as AnimationPlayer
		_anim.deterministic = true
		for clip: String in ["idle", "walk", "run"]:
			if _anim.has_animation(clip):
				_anim.get_animation(clip).loop_mode = Animation.LOOP_LINEAR
	_play("idle")


func _physics_process(delta: float) -> void:
	if _state == State.DEAD:
		return
	if not is_on_floor():
		velocity.y -= _gravity * delta
	_bang_timer -= delta
	_stagger_timer -= delta
	_update_senses(delta)
	if _state == State.CHASE:
		_chase(delta)
	else:
		velocity.x = move_toward(velocity.x, 0.0, 14.0 * delta)
		velocity.z = move_toward(velocity.z, 0.0, 14.0 * delta)
	move_and_slide()
	_bang_doors()
	_growl_timer -= delta
	if _growl_timer <= 0.0:
		_growl_timer = randf_range(4.0, 9.0)
		_say(GROWLS[randi() % GROWLS.size()])


## Called through the "ghouls" group when the player shoots or sprints.
func hear_noise(source: Vector3, radius: float) -> void:
	if _state == State.DEAD or global_position.distance_to(source) > radius:
		return
	_goal = source
	_unseen_time = 0.0
	if _state == State.IDLE:
		_start_chase()


func take_hit(amount: int) -> void:
	if _state == State.DEAD:
		return
	_health -= amount
	if _health <= 0:
		_die()
		return
	if _player != null:
		_goal = _player.global_position
	_unseen_time = 0.0
	if _stagger_timer <= 0.0:
		_stagger_timer = 1.5
		_stagger()
	elif _state == State.IDLE:
		_start_chase()


func _update_senses(delta: float) -> void:
	if _player == null:
		_player = get_tree().get_first_node_in_group("player") as Node3D
		return
	_sees_player = not bool(_player.get("dead")) and _can_see(_player)
	if _sees_player:
		_unseen_time = 0.0
		_goal = _player.global_position
		if _state == State.IDLE:
			_start_chase()
	elif _state == State.CHASE:
		_unseen_time += delta
		if _unseen_time > LOSE_TIME:
			_state = State.IDLE
			_play("idle")


func _can_see(target: Node3D) -> bool:
	if global_position.distance_to(target.global_position) > SIGHT_RANGE:
		return false
	var eyes := global_position + Vector3.UP * 1.6
	var chest := target.global_position + Vector3.UP * 0.9
	if _state == State.IDLE and global_basis.z.dot((chest - eyes).normalized()) < 0.1:
		return false
	var query := PhysicsRayQueryParameters3D.create(eyes, chest, LAYER_WORLD)
	return get_world_3d().direct_space_state.intersect_ray(query).is_empty()


func _start_chase() -> void:
	_state = State.CHASE
	_say(SCREAM)


func _chase(delta: float) -> void:
	var to_player := _player.global_position - global_position if _player != null else Vector3.ZERO
	if _sees_player and to_player.length() < ATTACK_RANGE:
		_attack()
		return
	var next := _goal
	if _agent.target_position.distance_to(_goal) > 0.3:
		_agent.target_position = _goal
	var map := _agent.get_navigation_map()
	if NavigationServer3D.map_get_iteration_id(map) > 0 and not _agent.is_navigation_finished():
		next = _agent.get_next_path_position()
	var heading := next - global_position
	heading.y = 0.0
	if heading.length() < 0.25:
		velocity.x = 0.0
		velocity.z = 0.0
		_play("idle")
		return
	heading = heading.normalized()
	var speed := run_speed if _sees_player else walk_speed * 1.6
	velocity.x = move_toward(velocity.x, heading.x * speed, 10.0 * delta)
	velocity.z = move_toward(velocity.z, heading.z * speed, 10.0 * delta)
	_face(heading, delta)
	_play("run" if _sees_player else "walk")


func _attack() -> void:
	_state = State.ATTACK
	var clip: String = ["attack1_l", "attack1_r", "attack2"][randi() % 3]
	_play(clip, 1.5)
	_say(GROWLS[randi() % GROWLS.size()])
	await get_tree().create_timer(0.5).timeout
	if _state != State.ATTACK or not is_instance_valid(_player):
		return
	var offset := _player.global_position - global_position
	offset.y = 0.0
	if offset.length() < ATTACK_RANGE + 0.3 and global_basis.z.dot(offset.normalized()) > 0.3:
		_player.call("take_damage", damage)
	await get_tree().create_timer(0.6).timeout
	if _state == State.ATTACK:
		_state = State.CHASE


func _stagger() -> void:
	_state = State.STAGGER
	velocity = Vector3.ZERO
	_play("hurt", 1.8)
	await get_tree().create_timer(0.7).timeout
	if _state == State.STAGGER:
		_state = State.CHASE


func _die() -> void:
	_state = State.DEAD
	remove_from_group("ghouls")
	_collision.set_deferred("disabled", true)
	_say(GROWLS[0])
	var clip: String = ["dead1", "dead2", "dead3"][randi() % 3]
	_play(clip)


func _bang_doors() -> void:
	if _bang_timer > 0.0 or _state != State.CHASE:
		return
	for index in get_slide_collision_count():
		var other := get_slide_collision(index).get_collider()
		if other != null and other.has_method("ghoul_bang"):
			_bang_timer = 1.3
			_unseen_time = 0.0  # Keep going until the door gives way.
			_play("attack2", 1.5)
			other.call("ghoul_bang", self)
			return


func _face(direction: Vector3, delta: float) -> void:
	# The model looks along +Z.
	rotation.y = lerp_angle(rotation.y, atan2(direction.x, direction.z), minf(1.0, delta * 8.0))


func _play(clip: String, speed := 1.0) -> void:
	if _anim == null or not _anim.has_animation(clip):
		return
	var looping := clip in ["idle", "walk", "run"]
	if looping and _anim.current_animation == clip:
		return
	if looping and _bang_timer > 0.3:
		return
	if not looping:
		_anim.stop(true)
	_anim.play(clip, 0.15, speed)


func _say(stream: AudioStream) -> void:
	_voice.stream = stream
	_voice.pitch_scale = randf_range(0.85, 1.0)
	_voice.play()
