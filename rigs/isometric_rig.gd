# Vision-judge render rig for the Godot isometric demo (local only, not committed to the demo). The demo's own
# dungeon (always underground) and goblin art; light is the demo's CanvasModulate + point lights, turned up (lit)
# or down (dark). Visitors are goblins with a name tag. Logs what it drew and where, measured from the scene.
extends Node2D

var jobs: Array = []
var log_path := ""
var frames: SpriteFrames
var rects := {}

func _used(anim: String) -> Rect2i:
	if not rects.has(anim): rects[anim] = frames.get_frame_texture(anim, 0).get_image().get_used_rect()
	return rects[anim]
const ANIMS := ["front_idle", "45front_left_idle", "45front_right_idle", "side_left_idle", "side_right_idle"]

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	for line in FileAccess.get_file_as_string(args[0]).split("\n"):
		if line.strip_edges() != "": jobs.append(JSON.parse_string(line))
	log_path = args[1]
	var g: Node = (load("res://player/goblin.tscn") as PackedScene).instantiate()
	frames = (g.get_node("Sprite2D") as AnimatedSprite2D).sprite_frames
	g.free()
	_run()

func _has_tile(layers: Array, p: Vector2) -> bool:
	for n in layers:
		var tl := n as TileMapLayer
		if tl.get_cell_source_id(tl.local_to_map(tl.to_local(p))) != -1: return true
	return false

func _coverage(layers: Array, c: Vector2, view: Vector2) -> float:
	var hit := 0
	for i in 12:
		for k in 7:
			if _has_tile(layers, c - view / 2 + Vector2((i + 0.5) / 12.0 * view.x, (k + 0.5) / 7.0 * view.y)): hit += 1
	return hit / 84.0

func _pick_camera(floor_l: TileMapLayer, layers: Array, f: float, zoom: float, size: Vector2) -> Array:
	var cells := floor_l.get_used_cells()
	cells.sort()
	var bestc := Vector2.ZERO
	var bestcov := -1.0
	var z := zoom
	for attempt in 5:
		for t in 40:
			var idx := int(fposmod(f + t * 0.6180339, 1.0) * cells.size()) % cells.size()
			var c := floor_l.to_global(floor_l.map_to_local(cells[idx]))
			var cov := _coverage(layers, c, size / z)
			if cov > bestcov: bestcov = cov; bestc = c
			if cov >= 0.97: return [bestc, z, bestcov]
		z = min(z * 1.2, 3.5)
	return [bestc, z, bestcov]

func _screen(n: CanvasItem, size: Vector2) -> Vector2:
	return n.get_global_transform_with_canvas().origin / size

func _run() -> void:
	var lf := FileAccess.open(log_path, FileAccess.WRITE)
	var vp := get_viewport()
	var size := Vector2(vp.get_visible_rect().size)
	# one dungeon for all frames (it is static); per frame only the light, the crows and the camera change
	var map: Node2D = (load("res://dungeon.tscn") as PackedScene).instantiate()
	add_child(map)
	map.get_node("Walls/Goblin").free()  # the demo's own player: our visitors and "(you)" replace it
	var floor_l: TileMapLayer = map.get_node("Floor/Layer0")
	var layers := [floor_l, map.get_node("Walls/TileMapLayer")]
	var lights := map.find_children("*", "PointLight2D", true, false)
	var energy := {}
	for l in lights: energy[l] = (l as PointLight2D).energy
	for j in jobs:
		var pick := _pick_camera(floor_l, layers, float(j.cam[0]), float(j.zoom), size)
		var c: Vector2 = pick[0]
		var zoom: float = pick[1]
		var cam := Camera2D.new()
		cam.position = c; cam.zoom = Vector2(zoom, zoom)
		add_child(cam); cam.make_current()
		var lit: bool = j.lit
		(map.get_node("CanvasModulate") as CanvasModulate).color = Color(1.0, 1.0, 1.0) if lit else Color(0.17, 0.21, 0.36)
		for l in lights:
			(l as PointLight2D).energy = energy[l] * (1.3 if lit else 0.35)
		await get_tree().process_frame
		var clear: Array = j.get("clear", [])
		var npcs := []
		for n in map.get_node("Crows").get_children():
			(n as CanvasItem).visible = true
			var sp2 := _screen(n, size)
			var near := false
			for q in clear:
				if sp2.distance_to(Vector2(q[0], q[1])) < 0.14: near = true
			if near: (n as CanvasItem).visible = false
			elif sp2.x > -0.05 and sp2.x < 1.05 and sp2.y > -0.05 and sp2.y < 1.05: npcs.append({"sx": sp2.x, "sy": sp2.y})
		var figs := []
		var rng := RandomNumberGenerator.new(); rng.seed = hash(j.id)
		for v in j.draw:
			var sp := AnimatedSprite2D.new()
			sp.sprite_frames = frames
			sp.animation = ANIMS[rng.randi() % ANIMS.size()]
			var tint: Array = v.get("tint", [1, 1, 1])
			sp.self_modulate = Color(tint[0], tint[1], tint[2])
			# feet (bottom of the visible pixels) exactly on the spot
			var t0 := frames.get_frame_texture(sp.animation, 0)
			var ur0 := _used(sp.animation)
			sp.position = c + (Vector2(v.sx, v.sy) * size - size / 2) / zoom - Vector2(0, ur0.end.y - t0.get_size().y / 2)
			sp.z_index = 50
			add_child(sp)
			var lab: Label = null
			if v.get("tag", "") != "":
				lab = Label.new(); lab.text = v.tag
				lab.add_theme_font_size_override("font_size", 12)
				lab.add_theme_color_override("font_color", Color.WHITE)
				lab.add_theme_color_override("font_outline_color", Color.BLACK)
				lab.add_theme_constant_override("outline_size", 4)
				lab.z_index = 60
				sp.add_child(lab)
			figs.append([v, sp, lab])
		await get_tree().process_frame
		var drawn := []
		for f in figs:
			var v = f[0]
			var sp: AnimatedSprite2D = f[1]
			var lab: Label = f[2]
			var tex := sp.sprite_frames.get_frame_texture(sp.animation, 0)
			var h := tex.get_size().y
			var ur := _used(sp.animation)
			var top := ur.position.y - h / 2
			var bot := ur.end.y - h / 2
			var feet := (sp.get_global_transform_with_canvas() * Vector2(0, bot)) / size
			var mid := (sp.get_global_transform_with_canvas() * Vector2(0, (top + bot) / 2)) / size
			var e := {"name": v.name, "sx": feet.x, "sy": feet.y, "figure": [mid.x, mid.y]}
			if lab:
				lab.reset_size()
				lab.position = Vector2(-lab.size.x / 2, top - lab.size.y)
				await get_tree().process_frame
				var tc := (lab.get_global_transform_with_canvas() * (lab.size / 2)) / size
				e["tag"] = [tc.x, tc.y]
			drawn.append(e)
		for _i in 3:
			await RenderingServer.frame_post_draw
		vp.get_texture().get_image().save_png(j.out)
		lf.store_line(JSON.stringify({"id": j.id, "drawn": drawn, "npcs": npcs, "zoom": zoom, "coverage": pick[2]}))
		lf.flush()
		for f in figs: f[1].queue_free()
		cam.queue_free()
		await get_tree().process_frame
	lf.close()
	get_tree().quit()
