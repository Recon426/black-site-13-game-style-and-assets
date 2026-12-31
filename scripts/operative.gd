@tool
extends Node3D
## The full-body operative. Gear pieces are separate meshes: hide or swap any of them.

## Pistol in the hand instead of the holster.
@export var pistol_drawn := false:
	set(v): pistol_drawn = v; _show_pistol()
## Clip to loop on start, for example Stand, Idle, Walk, Pistol_Idle.
@export var start_clip := "Idle"

func _ready() -> void:
	_show_pistol()
	if not Engine.is_editor_hint(): play(start_clip)

func play(clip: String, blend := 0.2) -> void:
	var anim: AnimationPlayer = find_child("AnimationPlayer", true, false)
	if anim and anim.has_animation(clip): anim.play(clip, blend)

func _show_pistol() -> void:
	for m in find_children("Pistol_*", "MeshInstance3D", true, false):
		m.visible = (m.name == "Pistol_Hand") == pistol_drawn
