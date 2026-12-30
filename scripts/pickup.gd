extends StaticBody3D
## Ammo or medical pickup, collected with the interact key.

enum Kind { AMMO, HEALTH }

@export var kind := Kind.AMMO
@export var amount := 14


func get_prompt() -> String:
	return "Take pistol ammo" if kind == Kind.AMMO else "Use medical kit"


func interact(player: Node) -> void:
	if kind == Kind.AMMO:
		player.call("add_ammo", amount)
	else:
		if int(player.get("health")) >= 100:
			return
		player.call("heal", amount)
	queue_free()
