class_name Hearing
extends Node
## What a gunshot in a closed space does to the player's senses, not to the character.
##
## Every sound except the shot itself runs through the "World" bus. An indoor shot muffles that
## bus, leaves the ears ringing and smears the picture for a moment. Shots close together add up.
## Aim, speed, health and the ghouls are never touched.

const RING: AudioStream = preload("res://assets/audio/player/ear_ringing.wav")
const SMEAR: Shader = preload("res://scripts/shot_smear.gdshader")
const BUS := &"World"
const OPEN_VOLUME := -4.0
const MUFFLED_VOLUME := -22.0
const OPEN_CUTOFF := 20000.0
const MUFFLED_CUTOFF := 450.0
const RING_VOLUME := -9.0
# How far one shot takes each sense, out of 1, and what is lost again per second.
const DEAFEN := 0.75
const HOLD := 0.35
const HEARING_RECOVERY := 0.3
const DAZE := 0.7
const SIGHT_RECOVERY := 1.4

## 0 is normal, 1 is as bad as it gets.
var deafness := 0.0
var daze := 0.0

var _hold := 0.0
var _bus := 0
var _filter: AudioEffectLowPassFilter
var _ring := AudioStreamPlayer.new()
var _picture := ColorRect.new()
var _material := ShaderMaterial.new()


func _ready() -> void:
	_bus = AudioServer.get_bus_index(BUS)
	_filter = AudioServer.get_bus_effect(_bus, 0)
	_ring.stream = RING
	add_child(_ring)
	# Below the HUD, so the crosshair and text stay sharp.
	var layer := CanvasLayer.new()
	layer.layer = 0
	add_child(layer)
	_material.shader = SMEAR
	_picture.material = _material
	_picture.set_anchors_preset(Control.PRESET_FULL_RECT)
	_picture.mouse_filter = Control.MOUSE_FILTER_IGNORE
	layer.add_child(_picture)
	_apply()


func blast() -> void:
	deafness = minf(1.0, deafness + DEAFEN)
	daze = minf(1.0, daze + DAZE)
	_hold = HOLD
	_apply()


func _process(delta: float) -> void:
	if deafness == 0.0 and daze == 0.0:
		return
	daze = maxf(0.0, daze - SIGHT_RECOVERY * delta)
	_hold -= delta
	if _hold <= 0.0:
		deafness = maxf(0.0, deafness - HEARING_RECOVERY * delta)
	_apply()


func _apply() -> void:
	AudioServer.set_bus_volume_db(_bus, lerpf(OPEN_VOLUME, MUFFLED_VOLUME, deafness))
	_filter.cutoff_hz = OPEN_CUTOFF * pow(MUFFLED_CUTOFF / OPEN_CUTOFF, sqrt(deafness))
	_ring.volume_db = RING_VOLUME + linear_to_db(maxf(deafness, 0.0001))
	if _ring.playing != (deafness > 0.0):
		_ring.playing = deafness > 0.0
	_picture.visible = daze > 0.0
	_material.set_shader_parameter(&"amount", daze * daze)
