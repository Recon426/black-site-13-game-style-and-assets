class_name DroppedMagazine
extends RigidBody3D
## A pistol magazine that fell to the floor. The player can pick it up again.

const MODEL: PackedScene = preload("res://assets/player/pistol/duty_pistol/duty_pistol_magazine.glb")
const LAND: AudioStream = preload("res://assets/audio/facility/impacts_misc/a_metal_03.ogg")
const GROUP := &"dropped_magazines"
## From one round to the next inside the magazine, in the model's own space.
const ROUND_STEP := Vector3(0.0, -0.00939, 0.00282)

var rounds := 0

var _audio := AudioStreamPlayer3D.new()
var _landed := false


static func create(round_count: int) -> DroppedMagazine:
	var magazine := DroppedMagazine.new()
	magazine.rounds = round_count
	return magazine


func _ready() -> void:
	add_to_group(GROUP)
	# Walls and floors stop it; the player and the ghouls walk past it.
	collision_layer = 0
	collision_mask = 1
	mass = 0.1
	angular_damp = 2.0
	contact_monitor = true
	max_contacts_reported = 1
	continuous_cd = true
	var model := MODEL.instantiate()
	add_child(model)
	for i in range(rounds, 7):
		(model.find_child("Round%d" % (i + 1), true, false) as Node3D).visible = false
	(model.find_child("Follower", true, false) as Node3D).position += ROUND_STEP * rounds
	var box := BoxShape3D.new()
	box.size = Vector3(0.028, 0.108, 0.036)
	var shape := CollisionShape3D.new()
	shape.shape = box
	shape.position = Vector3(0.0, -0.053, 0.012)
	shape.rotation.x = deg_to_rad(-16.7)
	add_child(shape)
	_audio.stream = LAND
	_audio.volume_db = -10.0
	add_child(_audio)
	body_entered.connect(_on_body_entered)


func get_prompt() -> String:
	return "Pick up magazine"


func interact(player: Node) -> void:
	player.call("add_magazine", rounds)
	queue_free()


func _on_body_entered(_body: Node) -> void:
	if not _landed:
		_landed = true
		_audio.play()
