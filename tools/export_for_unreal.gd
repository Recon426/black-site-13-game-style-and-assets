extends SceneTree
## Writes unreal/level.json: every placed object in the test corridor, for rebuilding it elsewhere.
## Run: godot --headless --path . --script res://tools/export_for_unreal.gd
## Transforms are world space, metres, Y up, right-handed: the same space as the glTF files.

const SCENE := "res://scenes/test_corridor.tscn"
var _out: Array[Dictionary] = []


func _initialize() -> void:
	var level: Node = (load(SCENE) as PackedScene).instantiate()
	_walk(level, level, Transform3D.IDENTITY)
	var file := FileAccess.open("res://unreal/level.json", FileAccess.WRITE)
	file.store_string(JSON.stringify({"source": SCENE, "nodes": _out}, "\t") + "\n")
	print("NODES ", _out.size())
	level.free()
	quit()


func _walk(node: Node, level: Node, parent: Transform3D) -> void:
	var world := parent
	if node is Node3D:
		world = parent * (node as Node3D).transform
	var row := {"path": str(level.get_path_to(node)), "type": node.get_class()}
	if node is Node3D:
		var b := world.basis
		row["position"] = _v(world.origin)
		row["basis_x"] = _v(b.x)
		row["basis_y"] = _v(b.y)
		row["basis_z"] = _v(b.z)
	if node != level and not node.scene_file_path.is_empty():
		row["scene"] = node.scene_file_path.trim_prefix("res://")
	var props := {}
	for p: Dictionary in node.get_property_list():
		var key: String = p["name"]
		if not (int(p["usage"]) & PROPERTY_USAGE_STORAGE) or key in ["transform", "script"]:
			continue
		var value: Variant = node.get(key)
		if value == ClassDB.class_get_property_default_value(node.get_class(), key):
			continue
		props[key] = _plain(value)
	var script := node.get_script() as Script
	if script:
		row["script"] = script.resource_path.trim_prefix("res://")
	if not props.is_empty():
		row["properties"] = props
	_out.append(row)
	if node != level and not node.scene_file_path.is_empty():
		return  # The scene or model named above holds the rest.
	for child in node.get_children():
		_walk(child, level, world)


func _plain(value: Variant) -> Variant:
	if value is Vector3:
		return _v(value)
	if value is Color:
		return [value.r, value.g, value.b, value.a]
	if value is Resource:
		if value.resource_path.begins_with("res://") and not "::" in value.resource_path:
			return value.resource_path.trim_prefix("res://")
		var inner := {"type": value.get_class()}
		for p: Dictionary in value.get_property_list():
			var key: String = p["name"]
			if not (int(p["usage"]) & PROPERTY_USAGE_STORAGE) or key in ["script", "resource_path"]:
				continue
			var v: Variant = value.get(key)
			if v != ClassDB.class_get_property_default_value(value.get_class(), key):
				inner[key] = _plain(v)
		return inner
	if value is bool or value is int or value is float or value is String:
		return value
	return str(value)


func _v(v: Vector3) -> Array:
	return [snappedf(v.x, 0.00001), snappedf(v.y, 0.00001), snappedf(v.z, 0.00001)]
