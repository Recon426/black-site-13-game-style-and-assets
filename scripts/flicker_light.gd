extends OmniLight3D
## Failing fluorescent tube: steady, with short bursts of flicker.

@export var steady_min := 0.6
@export var steady_max := 4.0

var _base_energy := 1.0
var _timer := 1.0
var _flickers := 0


func _ready() -> void:
	_base_energy = light_energy
	_timer = randf_range(steady_min, steady_max)


func _process(delta: float) -> void:
	_timer -= delta
	if _timer > 0.0:
		return
	if _flickers <= 0:
		_flickers = randi_range(2, 5) * 2
	_flickers -= 1
	light_energy = _base_energy * randf_range(0.0, 0.25) if _flickers % 2 == 1 else _base_energy
	_timer = randf_range(0.03, 0.12) if _flickers > 0 else randf_range(steady_min, steady_max)
