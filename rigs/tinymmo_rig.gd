# Vision-judge render rig v2 (local only, not committed to the game). Reads a jobs JSONL, renders each frame
# with the game's own maps and character art, writes PNGs + a draw log of what was drawn where, measured from
# the rendered scene (figures, name tags, NPCs, how much of the view the map covers).
extends Node2D

var jobs: Array = []
var log_path := ""

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	for line in FileAccess.get_file_as_string(args[0]).split("\n"):
		if line.strip_edges() != "":
			jobs.append(JSON.parse_string(line))
	log_path = args[1]
	_run()

func _layers(root: Node) -> Array:
	return root.find_children("*", "TileMapLayer", true, false)

func _has_tile(layers: Array, p: Vector2) -> bool:
	for n in layers:
		var tl := n as TileMapLayer
		if tl.get_cell_source_id(tl.local_to_map(tl.to_local(p))) != -1:
			return true
	return false

func _coverage(layers: Array, c: Vector2, view: Vector2) -> float:
	# share of an 12x7 grid of points in the view that land on a tile
	var hit := 0
	for i in 12:
		for k in 7:
			var p := c - view / 2 + Vector2((i + 0.5) / 12.0 * view.x, (k + 0.5) / 7.0 * view.y)
			if _has_tile(layers, p): hit += 1
	return hit / 84.0

func _pick_camera(layers: Array, f: float, zoom: float, size: Vector2) -> Array:
	# deterministic search over used cells for a view that is (almost) all map; zoom in on small maps
	var best: TileMapLayer = null
	var bestn := 0
	for n in layers:
		var k: int = (n as TileMapLayer).get_used_cells().size()
		if k > bestn: bestn = k; best = n
	var cells := best.get_used_cells()
	cells.sort()
	var bestc := Vector2.ZERO
	var bestcov := -1.0
	var z := zoom
	for attempt in 5:
		for t in 40:
			var idx := int(fposmod(f + t * 0.6180339, 1.0) * cells.size()) % cells.size()
			var c := best.to_global(best.map_to_local(cells[idx]))
			var cov := _coverage(layers, c, size / z)
			if cov > bestcov: bestcov = cov; bestc = c
			if cov >= 0.97: return [bestc, z, bestcov]
		z = min(z * 1.25, 4.5)
	return [bestc, z, bestcov]

func _screen(n: CanvasItem, size: Vector2) -> Vector2:
	return n.get_global_transform_with_canvas().origin / size

func _run() -> void:
	var lf := FileAccess.open(log_path, FileAccess.WRITE)
	var vp := get_viewport()
	var size := Vector2(vp.get_visible_rect().size)
	var cache := {}
	for j in jobs:
		var map: Node2D = (load(j.map) as PackedScene).instantiate()
		add_child(map)
		var layers := _layers(map)
		var pick := _pick_camera(layers, float(j.cam[0]), float(j.zoom), size)
		var c: Vector2 = pick[0]
		var zoom: float = pick[1]
		var cam := Camera2D.new()
		cam.position = c
		cam.zoom = Vector2(zoom, zoom)
		add_child(cam)
		cam.make_current()
		for cm in map.find_children("*", "CanvasModulate", true, false):
			cm.queue_free()
		var mod := CanvasModulate.new()
		mod.color = Color(j.tint[0], j.tint[1], j.tint[2])
		add_child(mod)
		await get_tree().process_frame
		# the map's own characters: remove any standing near a spot the note names; log the rest
		var clear: Array = j.get("clear", [])
		var npcs := []
		for n in map.find_children("*", "Node2D", true, false):
			var sc = n.get_script()
			if sc == null or not (sc as Script).resource_path.contains("/characters/"): continue
			var sp2 := _screen(n, size)
			var near := false
			for q in clear:
				if sp2.distance_to(Vector2(q[0], q[1])) < 0.17: near = true
			if near: n.queue_free()
			elif sp2.x > -0.05 and sp2.x < 1.05 and sp2.y > -0.05 and sp2.y < 1.05:
				npcs.append({"sx": sp2.x, "sy": sp2.y})
		var extra := []
		var figs := []
		for v in j.draw:
			var sp := AnimatedSprite2D.new()
			if not cache.has(v.look): cache[v.look] = load(v.look)
			sp.sprite_frames = cache[v.look]
			sp.animation = &"idle"
			sp.frame = int(v.get("frame", 0)) % max(1, sp.sprite_frames.get_frame_count(&"idle"))
			sp.flip_h = v.get("flip", false)
			sp.position = c + (Vector2(v.sx, v.sy) * size - size / 2) / zoom
			sp.z_index = 50
			add_child(sp)
			extra.append(sp)
			var lab: Label = null
			if v.get("tag", "") != "":
				# the tag is the sprite's child: always centred just above its figure
				lab = Label.new()
				lab.text = v.tag
				lab.add_theme_font_size_override("font_size", 8)
				lab.add_theme_color_override("font_color", Color.WHITE)
				lab.add_theme_color_override("font_outline_color", Color.BLACK)
				lab.add_theme_constant_override("outline_size", 3)
				lab.z_index = 60
				sp.add_child(lab)
			figs.append([v, sp, lab])
		await get_tree().process_frame
		var drawn := []
		for f in figs:
			var v = f[0]
			var sp: AnimatedSprite2D = f[1]
			var lab: Label = f[2]
			var tex := sp.sprite_frames.get_frame_texture(sp.animation, sp.frame)
			var h := tex.get_size().y if tex else 32.0
			var top := -h / 2  # top of the visible (non-transparent) pixels, in the sprite's own coordinates
			if tex:
				var ur := tex.get_image().get_used_rect()
				if ur.size.y > 0: top = ur.position.y - h / 2
			var e := {"name": v.name, "sx": v.sx, "sy": v.sy, "figure": [_screen(sp, size).x, _screen(sp, size).y]}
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
		lf.store_line(JSON.stringify({"id": j.id, "drawn": drawn, "npcs": npcs, "map": j.map, "tint": j.tint, "zoom": zoom, "coverage": pick[2]}))
		lf.flush()
		for e in extra: e.queue_free()
		mod.queue_free(); cam.queue_free(); map.queue_free()
		await get_tree().process_frame
	lf.close()
	get_tree().quit()
