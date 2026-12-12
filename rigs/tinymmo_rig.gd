# Vision-judge render rig (local only, not committed to the game). Reads a jobs JSONL, renders each frame
# with the game's own maps and character art, writes PNGs + a draw log (what was drawn where).
extends Node2D

var jobs: Array = []
var log_path := ""
var font: Font

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	var jp := args[0]
	log_path = args[1]
	for line in FileAccess.get_file_as_string(jp).split("\n"):
		if line.strip_edges() != "":
			jobs.append(JSON.parse_string(line))
	_run()

func _used_rect(root: Node) -> Rect2:
	var r := Rect2()
	var first := true
	for n in root.find_children("*", "TileMapLayer", true, false):
		var tl := n as TileMapLayer
		var ur := tl.get_used_rect()
		if ur.size.x <= 0: continue
		var ts := Vector2(tl.tile_set.tile_size) if tl.tile_set else Vector2(16, 16)
		var a := tl.to_global(Vector2(ur.position) * ts)
		var b := tl.to_global(Vector2(ur.end) * ts)
		var rr := Rect2(a, b - a).abs()
		r = rr if first else r.merge(rr)
		first = false
	return r

func _cell_center(root: Node, f: float) -> Vector2:
	# camera on a used cell of the biggest layer (f in 0..1 picks which), so frames show the map, not the void
	var best: TileMapLayer = null
	var bestn := 0
	for n in root.find_children("*", "TileMapLayer", true, false):
		var k: int = (n as TileMapLayer).get_used_cells().size()
		if k > bestn: bestn = k; best = n
	if best == null: return Vector2.ZERO
	var cells := best.get_used_cells()
	cells.sort()
	var cell: Vector2i = cells[int(f * cells.size()) % cells.size()]
	return best.to_global(best.map_to_local(cell))

func _run() -> void:
	var lf := FileAccess.open(log_path, FileAccess.WRITE)
	var vp := get_viewport()
	var size := Vector2(vp.get_visible_rect().size)
	var cache := {}
	for j in jobs:
		var map: Node2D = (load(j.map) as PackedScene).instantiate()
		add_child(map)
		var zoom: float = j.zoom
		var c := _cell_center(map, j.cam[0])
		var cam := Camera2D.new()
		cam.position = c
		cam.zoom = Vector2(zoom, zoom)
		add_child(cam)
		cam.make_current()
		# lighting: one CanvasModulate decides lit/dark
		for cm in map.find_children("*", "CanvasModulate", true, false):
			cm.queue_free()
		var mod := CanvasModulate.new()
		mod.color = Color(j.tint[0], j.tint[1], j.tint[2])
		add_child(mod)
		var drawn := []
		var extra := []
		for v in j.draw:
			var sp := AnimatedSprite2D.new()
			if not cache.has(v.look): cache[v.look] = load(v.look)
			sp.sprite_frames = cache[v.look]
			sp.animation = &"idle"
			sp.frame = int(v.get("frame", 0)) % max(1, sp.sprite_frames.get_frame_count(&"idle"))
			sp.flip_h = v.get("flip", false)
			var world := c + (Vector2(v.sx, v.sy) * size - size / 2) / zoom
			sp.position = world
			sp.z_index = 50
			add_child(sp)
			extra.append(sp)
			if v.get("tag", "") != "":
				var lab := Label.new()
				lab.text = v.tag
				lab.add_theme_font_size_override("font_size", 6)
				lab.add_theme_color_override("font_color", Color.WHITE)
				lab.add_theme_color_override("font_outline_color", Color.BLACK)
				lab.add_theme_constant_override("outline_size", 2)
				lab.z_index = 60
				lab.position = world + Vector2(-lab.get_minimum_size().x / 2, -24)
				add_child(lab)
				extra.append(lab)
			drawn.append({"name": v.name, "sx": v.sx, "sy": v.sy})
		for _i in 3:
			await RenderingServer.frame_post_draw
		vp.get_texture().get_image().save_png(j.out)
		lf.store_line(JSON.stringify({"id": j.id, "drawn": drawn, "map": j.map, "tint": j.tint}))
		lf.flush()
		for e in extra: e.queue_free()
		mod.queue_free(); cam.queue_free(); map.queue_free()
		await get_tree().process_frame
	lf.close()
	get_tree().quit()
