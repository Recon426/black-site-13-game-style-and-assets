extends Node3D
## Bakes the ghouls' navigation mesh and starts the ambience.

const NAV_CELL := 0.1

@onready var _region: NavigationRegion3D = $Level
@onready var _ambience: AudioStreamPlayer = $Ambience


func _ready() -> void:
	# The map's cell size must match the mesh, or Godot reports an error.
	var map := get_world_3d().navigation_map
	NavigationServer3D.map_set_cell_size(map, NAV_CELL)
	NavigationServer3D.map_set_cell_height(map, NAV_CELL)
	_region.bake_navigation_mesh(false)
	# Each light hangs just under its lamp, whose housing would black out the ceiling.
	for lamp: Node in $Lights.find_children("Lamp*", "Node3D", false, false):
		for node: Node in lamp.find_children("*", "MeshInstance3D", true, false):
			(node as MeshInstance3D).cast_shadow = GeometryInstance3D.SHADOW_CASTING_SETTING_OFF
	var stream := _ambience.stream as AudioStreamOggVorbis
	if stream != null:
		stream.loop = true
	_ambience.play()
