extends AnimatableBody3D
## Hinged door that swings away from whoever opens it. The player uses it;
## ghouls break it open after a few hits.

const OPEN_ANGLE := deg_to_rad(100.0)
const HITS_TO_BREAK := 4

const OPEN_SOUND: AudioStream = preload("res://assets/audio/facility/doors/a_door_open.ogg")
const CLOSE_SOUND: AudioStream = preload("res://assets/audio/facility/doors/a_door_close_01.ogg")
const BANG_SOUND: AudioStream = preload("res://assets/audio/facility/doors/a_slam_01.ogg")

var _open := false
var _hits := 0
var _tween: Tween

@onready var _collision: CollisionShape3D = $Collision
@onready var _audio: AudioStreamPlayer3D = $Audio


func get_prompt() -> String:
	return "Close door" if _open else "Open door"


func interact(player: Node3D) -> void:
	if _tween != null and _tween.is_running():
		return
	var angle := 0.0 if _open else _angle_away_from(player)
	_swing(angle, 1.1, CLOSE_SOUND if _open else OPEN_SOUND)


func ghoul_bang(ghoul: Node3D) -> void:
	if _open:
		return
	_hits += 1
	if _hits >= HITS_TO_BREAK:
		_hits = 0
		_swing(_angle_away_from(ghoul), 0.25, BANG_SOUND)
	else:
		_play(BANG_SOUND)


func _angle_away_from(opener: Node3D) -> float:
	var frame := get_parent() as Node3D
	var side := frame.to_local(opener.global_position).z - position.z
	return OPEN_ANGLE if side > 0.0 else -OPEN_ANGLE


func _swing(angle: float, seconds: float, sound: AudioStream) -> void:
	_open = not is_zero_approx(angle)
	_play(sound)
	if _tween != null:
		_tween.kill()
	# No collision while moving, so the door cannot trap or launch anyone.
	_collision.disabled = true
	_tween = create_tween().set_process_mode(Tween.TWEEN_PROCESS_PHYSICS)
	_tween.set_trans(Tween.TRANS_SINE)
	_tween.tween_property(self, "rotation:y", angle, seconds)
	_tween.tween_callback(func() -> void: _collision.disabled = false)


func _play(sound: AudioStream) -> void:
	_audio.stream = sound
	_audio.play()
