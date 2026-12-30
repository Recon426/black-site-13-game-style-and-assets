extends CanvasLayer
## Minimal HUD, built in code: crosshair, health, ammo, prompts and messages.

const CROSSHAIR: Texture2D = preload("res://assets/ui/crosshairs/crosshair_001.png")

var _health := Label.new()
var _ammo := Label.new()
var _prompt := Label.new()
var _message := Label.new()
var _damage := ColorRect.new()
var _message_id := 0


func _init() -> void:
	_damage.color = Color(0.5, 0.0, 0.0, 0.0)
	_damage.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(_damage)
	_damage.set_anchors_and_offsets_preset(Control.PRESET_FULL_RECT)

	var crosshair := TextureRect.new()
	crosshair.texture = CROSSHAIR
	crosshair.expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	crosshair.stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	crosshair.modulate = Color(1.0, 1.0, 1.0, 0.45)
	crosshair.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(crosshair)
	_place(crosshair, Vector2(0.5, 0.5), Rect2(-12, -12, 24, 24))

	_add_label(_health, Vector2(0.0, 1.0), Rect2(32, -72, 300, 40), 26)
	_add_label(_ammo, Vector2(1.0, 1.0), Rect2(-332, -72, 300, 40), 26)
	_ammo.horizontal_alignment = HORIZONTAL_ALIGNMENT_RIGHT
	_add_label(_prompt, Vector2(0.5, 0.5), Rect2(-300, 60, 600, 40), 22)
	_prompt.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_add_label(_message, Vector2(0.5, 0.25), Rect2(-500, 0, 1000, 120), 26)
	_message.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER


func _ready() -> void:
	show_message(
		"WASD move   Shift sprint   Ctrl crouch   F flashlight\n"
		+ "Left mouse fire   R reload   E interact   Esc free mouse",
		9.0
	)


func set_stats(health: int, ammo: int, reserve: int) -> void:
	_health.text = "HEALTH  %d" % health
	_ammo.text = "%d / %d" % [ammo, reserve]


func set_prompt(text: String) -> void:
	_prompt.text = text


## Shows a message. A duration of zero keeps it on screen.
func show_message(text: String, seconds: float) -> void:
	_message_id += 1
	var id := _message_id
	_message.text = text
	if seconds <= 0.0:
		return
	await get_tree().create_timer(seconds).timeout
	if id == _message_id:
		_message.text = ""


func flash_damage() -> void:
	_damage.color.a = 0.45
	create_tween().tween_property(_damage, "color:a", 0.0, 0.5)


func _add_label(label: Label, anchor: Vector2, rect: Rect2, font_size: int) -> void:
	label.add_theme_font_size_override("font_size", font_size)
	label.add_theme_color_override("font_outline_color", Color(0.0, 0.0, 0.0, 0.8))
	label.add_theme_constant_override("outline_size", 6)
	label.mouse_filter = Control.MOUSE_FILTER_IGNORE
	add_child(label)
	_place(label, anchor, rect)


func _place(control: Control, anchor: Vector2, rect: Rect2) -> void:
	control.anchor_left = anchor.x
	control.anchor_right = anchor.x
	control.anchor_top = anchor.y
	control.anchor_bottom = anchor.y
	control.offset_left = rect.position.x
	control.offset_top = rect.position.y
	control.offset_right = rect.end.x
	control.offset_bottom = rect.end.y
