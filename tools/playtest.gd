extends SceneTree
var W: Node; var P: CharacterBody3D; var cam: Camera3D
func _initialize() -> void:
	run.call_deferred()
func load_level() -> void:
	change_scene_to_file("res://scenes/test_corridor.tscn")
	await process_frame
	await process_frame
	await grab()
func grab() -> void:
	W = current_scene; P = W.get_node("Player"); cam = P.get_node("Head/Camera")
	await wait(0.6)
func wait(s: float) -> void:
	for i in int(s * 60): await physics_frame
func look(t: Vector3) -> void:
	var d := t - cam.global_position
	P.rotation.y = atan2(-d.x, -d.z); P.get_node("Head").rotation.x = atan2(d.y, Vector2(d.x, d.z).length())
func go(x: float, z: float, secs := 12.0) -> bool:
	for i in int(secs * 60):
		if Vector2(P.position.x - x, P.position.z - z).length() < 0.25: break
		look(Vector3(x, cam.global_position.y, z)); Input.action_press("move_forward"); await physics_frame
	Input.action_release("move_forward")
	return Vector2(P.position.x - x, P.position.z - z).length() < 0.4
func tap(a: String) -> void:
	var e := InputEventAction.new(); e.action = a; e.pressed = true; Input.parse_input_event(e)
	await physics_frame
	await process_frame
	var r := InputEventAction.new(); r.action = a; r.pressed = false; Input.parse_input_event(r)
	await physics_frame
func prompt() -> String: return P.get_node("HUD")._prompt.text
func msg() -> String: return P.get_node("HUD")._message.text
func gs() -> Array:
	var o := []
	for n in ["Ghoul", "Ghoul2"]:
		var g = W.get_node(n); o.append([g._state, g._health, g.global_position.snapped(Vector3.ONE * 0.1)])
	return o
func run() -> void:
	var only := OS.get_cmdline_user_args()[0]
	await load_level()
	print("start ", P.position, " floor ", P.is_on_floor(), " mouse ", Input.mouse_mode, " navpolys ", W.get_node("Level").navigation_mesh.get_polygon_count())
	if only == "fight":
		print("to bed ", await go(0.6, -6.3)); look(Vector3(1.4, 0.83, -7)); await wait(0.3); print("prompt ", prompt()); await tap("interact"); print("reserve ", P.reserve)
		print("to door ", await go(0, -10.6)); look(Vector3(0, 1.1, -12)); await wait(0.2); print("prompt ", prompt()); await tap("interact"); await wait(1.4); print("door ", W.get_node("Door")._open, " ", W.get_node("Door").rotation_degrees.y)
		var n := 0
		while n < 1800 and not P.dead:
			var best = null
			for m in ["Ghoul", "Ghoul2"]:
				var g = W.get_node(m)
				if g._state != 4 and (best == null or g.position.distance_to(P.position) < best.position.distance_to(P.position)): best = g
			if best == null: break
			look(best.global_position + Vector3.UP * 1.2); await physics_frame
			if n % 40 == 0 and best.position.distance_to(P.position) < 9:
				if P.ammo > 0: P._fire()
				else: await tap("reload")
			n += 1
		print("fight ", gs(), " hp ", P.health, " ammo ", P.ammo, "/", P.reserve, " frames ", n)
		await wait(2.0); P.health = mini(P.health, 60)
		print("to trolley ", await go(0, -14) and await go(-0.6, -15)); look(Vector3(-1.65, 0.93, -15)); await wait(0.3); print("prompt ", prompt()); await tap("interact"); print("hp ", P.health)
		print("to lab ", await go(0, -21) and await go(-4, -25.7, 20)); look(Vector3(-5.3, 0.9, -25.7)); await wait(0.3); print("prompt ", prompt()); await tap("interact"); print("reserve ", P.reserve)
	elif only == "film":   # -- film <outdir/> <0-2>: saves every frame of one reload; run with --fixed-fps 30
		var idx := int(OS.get_cmdline_user_args()[2]); P.position = Vector3(0, 0, -20.6); P.ammo = 3 if idx == 0 else 0; P._slide_locked = idx > 0; P._empty_reloads = idx - 1
		for n in ["Ghoul", "Ghoul2"]: W.get_node(n).queue_free()
		await wait(0.7); P._hud.visible = false; P._reload()
		for i in 100:
			await shot("f%d_%03d" % [idx, i])
			if not P._reloading: break
	elif only == "reload":
		for n in ["Ghoul", "Ghoul2"]: W.get_node(n).queue_free()
		P.reserve = 40; await wait(0.6)
		for shots in [3, 7, 7, 1]:
			for i in shots: P._fire(); await wait(0.3)
			await wait(0.4); var sk: Skeleton3D = P._skeleton; var b := sk.find_bone("slide")
			var held := sk.get_bone_pose_position(b).y - sk.get_bone_rest(b).origin.y
			var before := [P.ammo, P.reserve]; await tap("reload"); await wait(0.1); var c: String = P._anim.current_animation; var t := 0
			while P._reloading and t < 400: t += 1; await physics_frame
			await wait(0.2); print("fired ", shots, " had ", before, " slide ", snappedf(held, 0.001), " clip ", c, " took ", snappedf(t / 60.0 + 0.1, 0.01), " now ", P.ammo, "/", P.reserve, " slide ", snappedf(sk.get_bone_pose_position(b).y - sk.get_bone_rest(b).origin.y, 0.001), " anim ", P._anim.current_animation)
	elif only == "door":
		await go(0, -5); P._fire(); print("ammo ", P.ammo)
		var t := 0; var op := 0.0
		while t < 3000 and not P.dead:
			t += 1; await physics_frame
			if op == 0.0 and W.get_node("Door")._open: op = t / 60.0
			if t % 300 == 0: print(t / 60, "s ", gs())
		print("broken ", op, " dead ", P.dead, " at ", t / 60.0, " ", msg()); await wait(1.0); await tap("reload"); await process_frame; await process_frame; await grab(); print("restart hp ", P.health, " dead ", P.dead)
	elif only == "fuzz":
		for n in ["Ghoul", "Ghoul2"]: W.get_node(n).queue_free()
		W.get_node("Door").interact(P); await wait(2.0); var bad := 0; seed(1)
		for k in 500:
			P.rotation.y = randf() * TAU; Input.action_press("move_forward")
			if randf() < 0.5: Input.action_press("sprint")
			else: Input.action_release("sprint")
			if randf() < 0.3: Input.action_press("crouch")
			else: Input.action_release("crouch")
			await wait(0.5); var p := P.position
			if p.z > 0 or p.z < -32 or absf(p.x) > 6 or (p.z > -20 and absf(p.x) > 2) or absf(p.y) > 0.2: bad += 1
		print("fuzz bad ", bad, " end ", P.position)
	elif only == "shots":
		var k: String = OS.get_cmdline_user_args()[2]; var g = W.get_node("Ghoul"); var h: Node3D = P.get_node("Head")
		if k == "0": await shot("a0")
		else:
			W.get_node("Door").interact(P); W.get_node("Ghoul2").take_hit(999)
			if k == "1":
				P.position = Vector3(-0.2, 0, -10.6); g.position = Vector3(0.1, 0, -14.2); await wait(0.1); look(g.position + Vector3.UP * 1.3); await physics_frame; await tap("fire"); await shot("a1")
			else:
				g.take_hit(999); P.position = Vector3(0, 0, -20.6); P.rotation.y = 0.25; h.rotation.x = -0.08
				if k == "3": P.position = Vector3(0.8, 0, -14.6); P.rotation.y = 1.4; h.rotation.x = -0.35
				if k.contains(":"):
					var q := k.split(":"); P.position = Vector3(0, 0, -20.6); P.ammo = 3 if q[0] == "0" else 0; P._slide_locked = P.ammo == 0; P._empty_reloads = int(q[0]) - 1; await wait(0.7)
					if q[1] == "-1": await shot("r" + q[0] + "_empty")
					else:
						P._reload()
						for e in 100:
							if P._anim.current_animation_position >= float(q[1]): break
							await process_frame
						await shot("r" + q[0] + "_" + q[1])
				else: P.ammo = 3; await tap("reload"); await wait(0.9); await shot("a" + k)
	quit()
func shot(n: String) -> void:
	await process_frame
	await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(OS.get_cmdline_user_args()[1] + n + ".png"); print("shot ", n)
