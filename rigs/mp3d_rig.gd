# Vision-judge render rig for the 3D template (local only). The template's arena, textures and robot; the
# setting (outdoor / indoor / underground / water) and light are drawn around it, like the P2 bridge drew rooms.
extends Node3D

var jobs: Array = []
var log_path := ""
var robot_h := 1.3
var robot: PackedScene
var tex_dark: Texture2D
var tex_orange: Texture2D

func _ready() -> void:
	var args := OS.get_cmdline_user_args()
	for line in FileAccess.get_file_as_string(args[0]).split("\n"):
		if line.strip_edges() != "": jobs.append(JSON.parse_string(line))
	log_path = args[1]
	robot = load("res://assets/characters/player/3DGodotRobot.glb")
	tex_dark = load("res://assets/environment/textures/prototype_dark.png")
	tex_orange = load("res://assets/environment/textures/prototype_orange.png")
	var probe: Node3D = robot.instantiate()
	add_child(probe)
	var top := 0.0
	for m in probe.find_children("*", "MeshInstance3D", true, false):
		var mi := m as MeshInstance3D
		var bb := mi.global_transform * mi.get_aabb()
		top = max(top, bb.end.y)
	robot_h = top if top > 0.3 else 1.3
	probe.queue_free()
	print("robot height ", robot_h)
	_run()

func _mat(tex: Texture2D, tint: Color) -> StandardMaterial3D:
	var m := StandardMaterial3D.new()
	m.albedo_texture = tex; m.albedo_color = tint; m.uv1_triplanar = true; m.texture_filter = BaseMaterial3D.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	m.roughness = 0.85
	return m

func _box(parent: Node, size: Vector3, pos: Vector3, mat: Material) -> void:
	var mi := MeshInstance3D.new()
	var b := BoxMesh.new(); b.size = size; b.material = mat
	mi.mesh = b; mi.position = pos
	parent.add_child(mi)

func _enclose(root: Node3D, center: Vector3, mat_wall: Material, mat_ceil: Material, h: float) -> void:
	var s := 34.0
	_box(root, Vector3(s * 2, 0.5, s * 2), center + Vector3(0, h, 0), mat_ceil)
	for d in [Vector3(1, 0, 0), Vector3(-1, 0, 0), Vector3(0, 0, 1), Vector3(0, 0, -1)]:
		var sz := Vector3(0.6, h, s * 2) if d.x != 0 else Vector3(s * 2, h, 0.6)
		_box(root, sz, center + d * s + Vector3(0, h / 2, 0), mat_wall)

func _build(j: Dictionary, cam: Camera3D) -> Node3D:
	var root := Node3D.new()
	add_child(root)
	var arena: Node3D = (load("res://scenes/level/arena.tscn") as PackedScene).instantiate()
	root.add_child(arena)
	var env := Environment.new()
	var we := WorldEnvironment.new(); we.environment = env
	root.add_child(we)
	var lit: bool = j.lit
	var setting: String = j.setting
	var center := Vector3(cam.position.x, 0, cam.position.z)
	env.tonemap_mode = Environment.TONE_MAPPER_FILMIC
	if setting == "outdoor" or setting == "water":
		var sky := Sky.new(); var sm := ProceduralSkyMaterial.new()
		if lit:
			sm.sky_top_color = Color(0.22, 0.46, 0.72); sm.sky_horizon_color = Color(0.66, 0.8, 0.92)
		else:
			sm.sky_top_color = Color(0.01, 0.015, 0.04); sm.sky_horizon_color = Color(0.04, 0.05, 0.09); sm.ground_horizon_color = Color(0.03, 0.03, 0.05); sm.ground_bottom_color = Color(0.01, 0.01, 0.02)
			sm.sky_energy_multiplier = 1.0
		sky.sky_material = sm; env.sky = sky
		env.background_mode = Environment.BG_SKY
		env.ambient_light_source = Environment.AMBIENT_SOURCE_SKY
		env.ambient_light_energy = 1.0 if lit else 0.5
		var sun := DirectionalLight3D.new()
		sun.rotation_degrees = Vector3(-50, j.sun, 0)
		sun.light_energy = 1.15 if lit else 0.5
		sun.light_color = Color(1, 0.94, 0.84) if lit else Color(0.5, 0.6, 1)
		root.add_child(sun)
		if setting == "water":
			var wm := StandardMaterial3D.new()
			wm.albedo_color = Color(0.12, 0.38, 0.55, 0.88); wm.transparency = BaseMaterial3D.TRANSPARENCY_ALPHA
			wm.metallic = 0.2; wm.roughness = 0.08
			_box(root, Vector3(100, 0.05, 100), Vector3(0, 0.35, 0), wm)
	else:
		env.background_mode = Environment.BG_COLOR
		env.ambient_light_source = Environment.AMBIENT_SOURCE_COLOR
		var h := 8.0
		var lc: Color
		if setting == "indoor":
			env.background_color = Color(0.1, 0.08, 0.06)
			env.ambient_light_color = Color(1, 0.9, 0.75); env.ambient_light_energy = 0.7 if lit else 0.2
			_enclose(root, center, _mat(tex_orange, Color(1, 0.95, 0.85)), _mat(tex_dark, Color(1, 1, 1)), h)
			lc = Color(1, 0.85, 0.6)
		else:  # underground: rock vault, earthy (ceiling well above the camera)
			h = 8.0
			env.background_color = Color(0.03, 0.02, 0.015)
			env.ambient_light_color = Color(0.6, 0.45, 0.3); env.ambient_light_energy = 0.7 if lit else 0.4
			var rock := _mat(tex_dark, Color(0.45, 0.32, 0.22))
			_enclose(root, center, rock, rock, h)
			for k in 10:  # rock pillars along the walls only, so they never hide a visitor
				var a := k * TAU / 10
				_box(root, Vector3(2.0, h, 2.0), center + Vector3(cos(a), 0, sin(a)) * 31 + Vector3(0, h / 2, 0), rock)
			lc = Color(1, 0.6, 0.3)
			env.fog_enabled = true; env.fog_light_color = Color(0.1, 0.07, 0.05); env.fog_density = 0.01
		for k in 6:
			var om := OmniLight3D.new()
			om.position = center + Vector3(cos(k * 1.05) * 12, h - 1.0, sin(k * 1.05) * 12)
			om.omni_range = 22; om.light_color = lc
			om.light_energy = 2.5 if lit else 0.0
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
		var gy := 0.0
		var drawn := []
		for v in j.draw:
			var o := cam.project_ray_origin(Vector2(v.sx, v.sy) * size)
			var d := cam.project_ray_normal(Vector2(v.sx, v.sy) * size)
			if d.y >= -0.01: continue
			var t := (gy - o.y) / d.y
			var p := o + d * t
			var r: Node3D = robot.instantiate()
			r.position = p
			r.rotation.y = randf() * TAU if v.get("spin", true) else yaw
			root.add_child(r)
			if v.get("tag", "") != "":
				var lab := Label3D.new()
				lab.text = v.tag; lab.billboard = BaseMaterial3D.BILLBOARD_ENABLED
				lab.pixel_size = 0.006; lab.font_size = 48; lab.outline_size = 10
				lab.no_depth_test = true
				lab.position = p + Vector3(0, robot_h + 0.3, 0)
				root.add_child(lab)
			var feet := cam.unproject_position(p)
			var head := cam.unproject_position(p + Vector3(0, robot_h, 0))
			var e := {"name": v.name, "sx": feet.x / size.x, "sy": feet.y / size.y, "figure": [feet.x / size.x, (feet.y + head.y) / 2 / size.y], "head": [head.x / size.x, head.y / size.y]}
			if v.get("tag", "") != "":
				var tp := cam.unproject_position(p + Vector3(0, robot_h + 0.3, 0))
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
