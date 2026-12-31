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
func rounds() -> String: return "%s+%d spare %s loose %d%s" % [P.magazine, int(P.chambered), P.spares, P.loose, " open" if P._slide_locked else ""]
func set_rounds(magazine: int, chambered: bool) -> void:
	P.magazine = magazine; P.chambered = chambered; P._slide_locked = not chambered; P._shown[0] = magazine
func until_free() -> float:
	var t := 0
	while P._busy and t < 3000: t += 1; await physics_frame
	return snappedf(t / 60.0, 0.01)
func pull() -> void:      # the trigger; without a screen there is no captured mouse to click
	P._fire(); await physics_frame; await process_frame
var failed := 0
func expect(what: String, got: String, want: String) -> void:
	if got != want: failed += 1
	print("ok   " if got == want else "FAIL ", what, ": ", got, "" if got == want else "   wanted " + want)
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
		print("to bed ", await go(0.6, -6.3)); look(Vector3(1.4, 0.83, -7)); await wait(0.3); print("prompt ", prompt()); await tap("interact"); print("rounds ", rounds())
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
				if P.chambered: P._fire()
				elif not P._busy: await tap("reload")
			n += 1
		print("fight ", gs(), " hp ", P.health, " rounds ", rounds(), " frames ", n)
		await wait(2.0); P.health = mini(P.health, 60)
		print("to trolley ", await go(0, -14) and await go(-0.6, -15)); look(Vector3(-1.65, 0.93, -15)); await wait(0.3); print("prompt ", prompt()); await tap("interact"); print("hp ", P.health)
		print("to lab ", await go(0, -21) and await go(-4, -25.7, 20)); look(Vector3(-5.3, 0.9, -25.7)); await wait(0.3); print("prompt ", prompt()); await tap("interact"); print("rounds ", rounds())
	elif only == "film":   # -- film <outdir/> <0-2>: saves every frame of one reload; run with --fixed-fps 30
		var idx := int(OS.get_cmdline_user_args()[2]); P.position = Vector3(0, 0, -20.6); set_rounds(3 if idx == 0 else 0, idx == 0); P._empty_reloads = idx - 1
		for n in ["Ghoul", "Ghoul2"]: W.get_node(n).queue_free()
		await wait(0.7); P._hud.visible = false; P._reload()
		for i in 100:
			await shot("f%d_%03d" % [idx, i])
			if not P._busy: break
	elif only == "ammo":   # the rules of the pistol: chamber, magazines, loose rounds and the trigger
		for n in ["Ghoul", "Ghoul2"]: W.get_node(n).queue_free()
		var sk: Skeleton3D = P._skeleton; var sb := sk.find_bone("slide"); var rest := sk.get_bone_rest(sb).origin.y
		var slide := func() -> String: return "back" if sk.get_bone_pose_position(sb).y - rest < -0.03 else "forward"
		await wait(0.6); expect("start", rounds(), "6+1 spare [7, 7] loose 0")
		await tap("load_rounds"); expect("nothing to load", str(P._busy), "false")
		for i in 7: await pull(); await wait(0.3)
		expect("after 7 shots", rounds(), "0+0 spare [7, 7] loose 0 open"); expect("slide", slide.call(), "back")
		await pull(); expect("trigger with the slide back", str([P._striker_set, P._pistol_audio.playing]), "[true, false]")
		await wait(0.4); await tap("check_magazine"); await wait(1.0); expect("looking at an empty magazine", str([P._anim.current_animation, P._shown[0], slide.call()]), str(["mag_check", 0, "back"])); print("     took ", await until_free())
		await tap("reload"); print("     took ", await until_free()); await wait(0.1); expect("empty reload keeps the old magazine", rounds(), "6+1 spare [7, 0] loose 0"); expect("slide", slide.call(), "forward")
		await pull(); await wait(0.3); await tap("reload"); print("     tactical took ", await until_free()); expect("tactical reload keeps the old one", rounds(), "7+1 spare [0, 5] loose 0")
		await tap("reload"); expect("no fuller magazine", str(P._busy), "false")
		for i in 8: await pull(); await wait(0.3)
		await tap("reload"); print("     took ", await until_free()); expect("second empty reload", rounds(), "4+1 spare [0, 0] loose 0")
		for i in 5: await pull(); await wait(0.3)
		await tap("reload"); await until_free(); await wait(0.1); expect("empty magazine in, slide forward", rounds(), "0+0 spare [0, 0] loose 0"); expect("slide", slide.call(), "forward")
		P._pistol_audio.stop(); await pull(); expect("trigger clicks", str([P._striker_set, P._pistol_audio.playing]), "[false, true]")
		await wait(0.5); P._pistol_audio.stop(); await pull(); expect("then it is dead", str([P._striker_set, P._pistol_audio.playing]), "[false, false]")
		P.spares.assign([0])
		P.add_ammo(9); await wait(0.4); await tap("load_rounds"); await wait(0.2); expect("loading", str(P._anim.current_animation), "load_in"); print("     9 rounds took ", await until_free()); expect("7 in the spare, the pistol's own is left alone", rounds(), "0+0 spare [7] loose 2")
		await tap("load_rounds"); expect("spares full: nothing happens", str(P._busy) + " " + rounds(), "false 0+0 spare [7] loose 2")
		P.magazine = 2; P.loose = 0; P._shown[0] = 2
		await tap("reload"); print("     rack took ", await until_free()); expect("racked", rounds(), "1+1 spare [7] loose 0"); await pull(); await wait(0.3); expect("fires", rounds(), "0+1 spare [7] loose 0")
		P.add_ammo(7); P.spares.assign([0]); await tap("load_rounds"); await wait(3.0); await pull(); print("     stop took ", await until_free()); expect("stopped part way, nothing lost", str(P.spares[0] + P.loose) + " " + str(P.spares[0] in [2, 3]), "7 true")
		P.chambered = false; P.magazine = 0; P._shown[0] = 0; await tap("reload"); await until_free(); expect("tactical change with an empty chamber, then a rack", str([P.chambered, P._slide_locked, P.spares]), "[true, false, [0]]")
		P.magazine = 3; P.chambered = true; expect("indoors in the corridor", str(P.is_indoors()), "true"); await pull(); expect("indoor shot", str(P.SHOTS_INDOORS.has(P._shot_audio.stream)), "true"); await wait(0.4)
		P.magazine = 3; P._hearing.deafness = 0.0; P._hearing.daze = 0.0; P._hearing._apply(); var world := AudioServer.get_bus_index("World"); var filter: AudioEffectLowPassFilter = AudioServer.get_bus_effect(world, 0)
		expect("hearing is normal", str([AudioServer.get_bus_volume_db(world), roundi(filter.cutoff_hz), P._hearing._ring.playing]), "[-4.0, 20000, false]")
		var hp: int = P.health; await pull(); await process_frame; expect("indoor shot deafens", str([AudioServer.get_bus_volume_db(world) < -15.0, filter.cutoff_hz < 1500.0, P._hearing._ring.playing, P._hearing._picture.visible]), "[true, true, true, true]")
		await wait(5.0); expect("then it wears off, health untouched", str([AudioServer.get_bus_volume_db(world), roundi(filter.cutoff_hz), P._hearing._ring.playing, P._hearing._picture.visible, P.health == hp]), "[-4.0, 20000, false, false, true]")
		var home: Vector3 = P.global_position; P.global_position = Vector3(60, 0, 60); await physics_frame; expect("outdoors under the sky", str(P.is_indoors()), "false"); await pull(); expect("outdoor shot", str([P.SHOTS_OUTDOORS.has(P._shot_audio.stream), P._hearing.deafness]), "[true, 0.0]"); P.global_position = home
		print("AMMO TEST ", "PASSED" if failed == 0 else "FAILED %d" % failed)
	elif only == "door":
		await go(0, -5); P._fire(); print("rounds ", rounds())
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
					var q := k.split(":"); P.position = Vector3(0, 0, -20.6); set_rounds(3 if q[0] == "0" else 0, q[0] == "0"); P._empty_reloads = int(q[0]) - 1; await wait(0.7)
					if q[1] == "-1": await shot("r" + q[0] + "_empty")
					else:
						P._reload()
						for e in 100:
							if P._anim.current_animation_position >= float(q[1]): break
							await process_frame
						await shot("r" + q[0] + "_" + q[1])
				else: set_rounds(3, true); await tap("reload"); await wait(0.9); await shot("a" + k)
	quit()
func shot(n: String) -> void:
	await process_frame
	await process_frame
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(OS.get_cmdline_user_args()[1] + n + ".png"); print("shot ", n)
