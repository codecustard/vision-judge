# Vision-judge render rig for Kenney's Starter Kit 3D Platformer (local only, not committed to the kit). The kit's
# own meshes (CC0) build each setting: outdoor / water (grass platforms, its sky; water between platforms),
# indoor (platform floor, brick walls, ceiling), underground (the same pieces in earth tones, pillars, fog).
# Visitors are the kit's character with a name tag. Logs what it drew and where, measured from the scene.
extends Node3D

var jobs: Array = []
var log_path := ""
var char_h := 1.1
var M := {}

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	for line in FileAccess.get_file_as_string(args[0]).split("\n"):
		if line.strip_edges() != "": jobs.append(JSON.parse_string(line))
	log_path = args[1]
	for n in ["character", "platform-large", "platform-grass-large-round", "brick", "grass", "grass-small", "cloud", "flag", "coin", "block-coin"]:
		M[n] = load("res://models/%s.glb" % n)
	_run()

func _put(root: Node, name: String, pos: Vector3, scale := 1.0, yaw := 0.0, tint := Color(1, 1, 1)) -> Node3D:
	var s: Node3D = (M[name] as PackedScene).instantiate()
	s.position = pos; s.scale = Vector3.ONE * scale; s.rotation.y = yaw
	root.add_child(s)
	if tint != Color(1, 1, 1):
		for m in s.find_children("*", "MeshInstance3D", true, false):
			var mi := m as MeshInstance3D
			for k in mi.mesh.get_surface_count():
				var base := mi.mesh.surface_get_material(k)
				if base is StandardMaterial3D:
					var mat := (base as StandardMaterial3D).duplicate() as StandardMaterial3D
					mat.albedo_color = mat.albedo_color * tint
					mi.set_surface_override_material(k, mat)
	return s

func _box(parent: Node, size: Vector3, pos: Vector3, col: Color) -> void:
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new(); b.size = size
	var m := StandardMaterial3D.new(); m.albedo_color = col; m.roughness = 0.9
	b.material = m; mi.mesh = b; mi.position = pos
	parent.add_child(mi)

func _floor(root: Node3D, c: Vector3, piece: String, tint: Color, r: int, rng: RandomNumberGenerator) -> void:
	for i in range(-r, r + 1):
		for k in range(-r, r + 1):
			_put(root, piece, Vector3(c.x + i * 5.0, -0.55, c.z + k * 5.0), 1.0, rng.randi_range(0, 3) * PI / 2, tint)

func _walls(root: Node3D, c: Vector3, half: float, h: float, tint: Color) -> void:
	var b := 2.25  # brick scaled x3
	var n := int(half * 2 / b) + 1
	for row in int(ceil(h / b)):
		for t in n:
			var u := -half + t * b
			for p in [Vector3(u, row * b, -half), Vector3(u, row * b, half), Vector3(-half, row * b, u), Vector3(half, row * b, u)]:
				_put(root, "brick", c + p, 3.0, 0.0, tint)

func _build(j: Dictionary, cam: Camera3D) -> Node3D:
	var root := Node3D.new()
	add_child(root)
	var rng := RandomNumberGenerator.new(); rng.seed = hash(j.id)
	var env := Environment.new()
	var we := WorldEnvironment.new(); we.environment = env
	root.add_child(we)
	var lit: bool = j.lit
	var setting: String = j.setting
	var c := Vector3(cam.position.x, 0, cam.position.z)
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	if setting == "outdoor" or setting == "water":
		var sky := Sky.new()
		if lit:
			var pm := PanoramaSkyMaterial.new(); pm.panorama = load("res://sprites/skybox.png")
			sky.sky_material = pm
		else:
			var sm := ProceduralSkyMaterial.new()
			sm.sky_top_color = Color(0.02, 0.02, 0.06); sm.sky_horizon_color = Color(0.06, 0.06, 0.12)
			sm.ground_horizon_color = Color(0.04, 0.04, 0.07); sm.ground_bottom_color = Color(0.02, 0.02, 0.03)
			sky.sky_material = sm
		env.sky = sky
		env.background_mode = Environment.BG_SKY
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		env.ambient_light_color = Color(0.81, 0.84, 1.0) if lit else Color(0.35, 0.4, 0.7)
		env.ambient_light_energy = 0.9 if lit else 0.55
		var sun := DirectionalLight3D.new()
		sun.rotation_degrees = Vector3(-55, j.sun, 0)
		sun.light_energy = 1.1 if lit else 0.35
		sun.light_color = Color(1, 0.96, 0.88) if lit else Color(0.55, 0.62, 1)
		root.add_child(sun)
		if setting == "water":
			var wm := StandardMaterial3D.new()
			wm.albedo_color = Color(0.2, 0.55, 0.85) if lit else Color(0.08, 0.18, 0.35)
			wm.metallic = 0.1; wm.roughness = 0.15
			var mi := MeshInstance3D.new(); var pl := PlaneMesh.new(); pl.size = Vector2(160, 160); pl.material = wm
			mi.mesh = pl; mi.position = Vector3(c.x, -0.35, c.z); root.add_child(mi)
			# islands: round grass platforms with water between them
			for i in range(-7, 8):
				for k in range(-7, 8):
					if rng.randf() < 0.55:
						_put(root, "platform-grass-large-round", Vector3(c.x + i * 6.5, -0.5, c.z + k * 6.5), 1.0, rng.randf() * TAU)
		else:
			_box(root, Vector3(160, 0.2, 160), Vector3(c.x, -0.62, c.z), Color(0.36, 0.7, 0.42) if lit else Color(0.12, 0.22, 0.16))
			_floor(root, c, "platform-grass-large-round", Color(1, 1, 1), 7, rng)
		for t in 40:  # grass tufts, flags, coins, floating clouds
			var p := c + Vector3(rng.randf_range(-30, 30), 0, rng.randf_range(-30, 30))
			_put(root, ["grass", "grass-small", "grass", "flag", "coin"][t % 5], p + Vector3(0, 0.6 if t % 5 == 4 else 0.0, 0), 1.5, rng.randf() * TAU)
		for t in 14:
			_put(root, "cloud", c + Vector3(rng.randf_range(-40, 40), rng.randf_range(9, 16), rng.randf_range(-40, 40)), rng.randf_range(2.5, 5.0), rng.randf() * TAU)
	else:
		env.background_mode = Environment.BG_COLOR
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		var h := 9.0
		var lc: Color
		if setting == "indoor":
			env.background_color = Color(0.12, 0.1, 0.08)
			env.ambient_light_color = Color(1, 0.92, 0.8); env.ambient_light_energy = 0.75 if lit else 0.22
			_floor(root, c, "platform-large", Color(1, 1, 1), 5, rng)
			_walls(root, c, 24.0, h, Color(1, 1, 1))
			_box(root, Vector3(52, 0.4, 52), c + Vector3(0, h, 0), Color(0.55, 0.4, 0.3))
			for t in 10:
				var p := c + Vector3(rng.randf_range(-20, 20), 0, rng.randf_range(-20, 20))
				_put(root, "block-coin", p + Vector3(0, 0, 0), 1.0, rng.randf() * TAU)
			lc = Color(1, 0.88, 0.65)
		else:  # underground: earth-tone pieces, rock pillars, fog
			env.background_color = Color(0.04, 0.03, 0.02)
			env.ambient_light_color = Color(0.65, 0.5, 0.35); env.ambient_light_energy = 0.75 if lit else 0.62
			var earth := Color(0.55, 0.42, 0.32)
			_floor(root, c, "platform-large", earth, 5, rng)
			_walls(root, c, 24.0, h, earth * 0.8)
			_box(root, Vector3(52, 0.4, 52), c + Vector3(0, h, 0), Color(0.22, 0.16, 0.12))
			for k in 10:
				var a := k * TAU / 10
				for row in 4:
					_put(root, "brick", c + Vector3(cos(a), 0, sin(a)) * 21.5 + Vector3(0, row * 2.25, 0), 3.0, 0.0, earth * 0.7)
			lc = Color(1, 0.62, 0.32)
			env.fog_enabled = true; env.fog_light_color = Color(0.12, 0.08, 0.05); env.fog_density = 0.01
		for k in 6:
			var om := OmniLight3D.new()
			om.position = c + Vector3(cos(k * 1.05) * 11, h - 1.5, sin(k * 1.05) * 11)
			om.omni_range = 22; om.light_color = lc
			om.light_energy = 2.4 if lit else 0.0
			root.add_child(om)
	return root

func _run() -> void:
	var lf := FileAccess.open(log_path, FileAccess.WRITE)
	var vp := get_viewport()
	var size := Vector2(vp.get_visible_rect().size)
	for j in jobs:
		var cam := Camera3D.new()
		cam.fov = 60
		var yaw := deg_to_rad(float(j.yaw))
		var pos := Vector3(j.cx, 0, j.cz)
		cam.position = pos + Vector3(sin(yaw), 0, cos(yaw)) * float(j.dist) + Vector3(0, float(j.height), 0)
		add_child(cam)
		cam.look_at(pos + Vector3(0, 0.5, 0))
		cam.make_current()
		var root := _build(j, cam)
		var drawn := []
		for v in j.draw:
			var o := cam.project_ray_origin(Vector2(v.sx, v.sy) * size)
			var d := cam.project_ray_normal(Vector2(v.sx, v.sy) * size)
			if d.y >= -0.01: continue
			var p := o + d * ((0.0 - o.y) / d.y)
			var tint: Array = v.get("tint", [1, 1, 1])
			var ch := _put(root, "character", p, 1.0, randf() * TAU if v.get("spin", true) else yaw, Color(tint[0], tint[1], tint[2]))
			if v.get("tag", "") != "":
				var lab := Label3D.new()
				lab.text = v.tag; lab.billboard = BaseMaterial3D.BILLBOARD_ENABLED
				lab.pixel_size = 0.006; lab.font_size = 48; lab.outline_size = 10
				lab.no_depth_test = true
				lab.position = p + Vector3(0, char_h + 0.3, 0)
				root.add_child(lab)
			var feet := cam.unproject_position(p)
			var head := cam.unproject_position(p + Vector3(0, char_h, 0))
			var e := {"name": v.name, "sx": feet.x / size.x, "sy": feet.y / size.y, "figure": [feet.x / size.x, (feet.y + head.y) / 2 / size.y], "head": [head.x / size.x, head.y / size.y]}
			if v.get("tag", "") != "":
				var tp := cam.unproject_position(p + Vector3(0, char_h + 0.3, 0))
				e["tag"] = [tp.x / size.x, tp.y / size.y]
			drawn.append(e)
		for _i in 4:
			await RenderingServer.frame_post_draw
		vp.get_texture().get_image().save_png(j.out)
		lf.store_line(JSON.stringify({"id": j.id, "drawn": drawn}))
		lf.flush()
		root.queue_free(); cam.queue_free()
		await get_tree().process_frame
	lf.close()
	get_tree().quit()
