"""Blender（背景実行）でショートアニメ1話を描画する。
使い方: blender -b --python anime/episode.py -- <キャラ.vrm> <台本.json> <出力フォルダ>
台本.json: {"fps":15, "shots":[{"t0":0,"t1":3.2,"cam":"mid"|"close"|"wide","expr":"normal","look":[x,y],"motion":"idle"|"nod"|"tilt"|"bounce"|"droop","ahoge":"normal"|"droop"|"boing"}],
            "mouth":[0..1 のフレームごとの口の開き], "blinks":[秒,...]}
"""
import bpy, sys, os, json, math, random
from mathutils import Vector, Euler, Quaternion

argv = sys.argv[sys.argv.index("--") + 1:]
VRM, SCRIPT, OUT = argv[0], argv[1], argv[2]
S = json.load(open(SCRIPT, encoding="utf-8"))
FPS = S.get("fps", 15)
os.makedirs(OUT, exist_ok=True)

import addon_utils
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
addon_utils.enable("bl_ext.user_default.vrm", default_set=True)
assert bpy.ops.import_scene.vrm(filepath=os.path.abspath(VRM)) == {"FINISHED"}
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
ext = arm.data.vrm_addon_extension

# ---- 人型ボーン名 → Blender のボーン名
HB = {}
try:
    for hb in ext.vrm0.human_bones if hasattr(ext.vrm0, "human_bones") else ext.vrm0.humanoid.human_bones:
        if hb.node.bone_name:
            HB[hb.bone] = hb.node.bone_name
except Exception as e:
    print("humanoid map fail", e)
if not HB:
    for b in arm.data.bones:
        HB[b.name.lower()] = b.name
print("bones:", {k: HB[k] for k in list(HB)[:60]})


def pb(name):
    n = HB.get(name)
    return arm.pose.bones.get(n) if n else None


# ---- 表情（VRM0 のブレンドシェイプグループ → シェイプキー）
GROUPS = {}
try:
    for g in ext.vrm0.blend_shape_master.blend_shape_groups:
        key = (g.preset_name if g.preset_name not in ("", "unknown") else g.name).lower()
        GROUPS[key] = [(b.mesh.mesh_object_name, b.index, b.weight) for b in g.binds]
except Exception as e:
    print("blendshape map fail", e)
if not any(GROUPS.values()):   # VRM 1.0 の場合
    try:
        ex = ext.vrm1.expressions
        for nm in ("happy", "angry", "sad", "relaxed", "surprised", "aa", "ih", "ou", "ee", "oh", "blink"):
            e_ = getattr(ex.preset, nm, None)
            if e_ is None:
                continue
            key = {"happy": "joy", "sad": "sorrow", "relaxed": "fun", "aa": "a", "ih": "i", "ou": "u", "ee": "e", "oh": "o"}.get(nm, nm)
            GROUPS[key] = [(b.node.mesh_object_name, b.index, b.weight) for b in e_.morph_target_binds]
    except Exception as e:
        print("vrm1 expressions fail", e)
print("expressions:", list(GROUPS))
ALL_KEYS = set()
for v in GROUPS.values():
    for m, k, w in v:
        ALL_KEYS.add((m, k))


def set_expr(weights, frame):
    """weights: {"blink":1, "a":0.5, "joy":1 ...} をそのフレームにキー打ち"""
    vals = {}
    for name, w in weights.items():
        for m, k, bw in GROUPS.get(name, []):
            vals[(m, k)] = min(1.0, vals.get((m, k), 0) + w * (bw if bw <= 1 else bw / 100))
    for (m, k) in ALL_KEYS:
        ob = bpy.data.objects.get(m)
        if not ob or not ob.data.shape_keys:
            continue
        kb = ob.data.shape_keys.key_blocks.get(k)
        if kb is None:
            continue
        kb.value = vals.get((m, k), 0.0)
        kb.keyframe_insert("value", frame=frame)


EXPR = {
    "normal": {}, "smile": {"joy": 0.8}, "happy": {"fun": 1.0}, "surprise": {"surprised": 1.0},
    "sad": {"sorrow": 0.9}, "angry": {"angry": 0.8}, "think": {"sorrow": 0.25}, "blank": {"surprised": 0.25},
}
VOWELS = ["a", "i", "u", "e", "o"]

# ---- ポーズ（Tポーズ → 腕を下ろす）
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")
for p in arm.pose.bones:
    p.rotation_mode = "XYZ"


def rot(name, x=0, y=0, z=0, frame=None):
    b = pb(name)
    if not b:
        return
    b.rotation_euler = Euler((math.radians(x), math.radians(y), math.radians(z)), "XYZ")
    if frame is not None:
        b.keyframe_insert("rotation_euler", frame=frame)


# 腕を下ろす角度は骨の向きで変わるので、手先が下に来る回転を探す
def arm_down(side):
    up, lo = pb(f"{side}UpperArm"), pb(f"{side}LowerArm")
    if not up:
        return (0, 0, 0)
    best, bestv = None, 1e9
    bpy.context.view_layer.update()
    for ax in range(3):
        for sgn in (1, -1):
            r = [0, 0, 0]
            r[ax] = sgn * 70
            up.rotation_euler = Euler([math.radians(v) for v in r])
            bpy.context.view_layer.update()
            hand = arm.matrix_world @ (lo.tail if lo else up.tail)
            sh = arm.matrix_world @ up.head
            v = (hand - sh).normalized()
            score = v.z  # 下向きほど小さい
            if score < bestv:
                best, bestv = r, score
    up.rotation_euler = Euler((0, 0, 0))
    print("arm down", side, best, bestv)
    return tuple(best)


ARM = {"left": arm_down("left"), "right": arm_down("right")}

# ---- アホ毛（細い1本を頭のてっぺんに立てる）
head_b = pb("head")
bpy.ops.object.mode_set(mode="OBJECT")
bpy.context.view_layer.update()
head_w = arm.matrix_world @ head_b.head
# VRoid のアホ毛（髪メッシュのてっぺんにある小さな塊）をすべて消す
import bmesh
for ob in [o for o in bpy.data.objects if o.type == "MESH" and "hair" in o.name.lower()]:
    bm = bmesh.new(); bm.from_mesh(ob.data); bm.verts.ensure_lookup_table()
    mw = ob.matrix_world
    zmax = max((mw @ v.co).z for v in bm.verts)
    seen, parts = set(), []
    for v0 in bm.verts:
        if v0.index in seen:
            continue
        comp, stack = [], [v0]
        seen.add(v0.index)
        while stack:
            v = stack.pop(); comp.append(v)
            for e in v.link_edges:
                o2 = e.other_vert(v)
                if o2.index not in seen:
                    seen.add(o2.index); stack.append(o2)
        parts.append(comp)
    kill = []
    for comp in parts:
        ws = [mw @ v.co for v in comp]
        zs = [w.z for w in ws]
        if len(comp) < 600 and min(zs) > zmax - 0.09 and (max(zs) - min(zs)) < 0.09 \
                and abs(sum(w.x for w in ws) / len(ws) - head_w.x) < 0.08:
            kill += comp
    if kill:
        bmesh.ops.delete(bm, geom=kill, context="VERTS")
        bm.to_mesh(ob.data)
    print("removed vroid ahoge verts", len(kill), "parts", len(parts))
    bm.free()
bpy.context.view_layer.update()
head_top_z = max((ob.matrix_world @ Vector(v.co)).z for ob in bpy.data.objects if ob.type == "MESH" for v in ob.data.vertices
                 if abs((ob.matrix_world @ Vector(v.co)).x - head_w.x) < 0.05 and abs((ob.matrix_world @ Vector(v.co)).y - head_w.y) < 0.12)
print("head top", head_top_z)
curve = bpy.data.curves.new("ahoge", "CURVE")
curve.dimensions = "3D"
curve.bevel_depth = 0.0038
curve.bevel_resolution = 2
sp = curve.splines.new("BEZIER")
sp.bezier_points.add(3)
L = float(S.get("ahoge_len", 0.085))
pts = [(0, 0.0, -0.012), (0.007, 0.002, L * 0.4), (0.004, -0.012, L * 0.82), (-0.02, -0.032, L)]   # 細く立って、先がくるっと曲がる
for bp_, co in zip(sp.bezier_points, pts):
    bp_.co = co
    bp_.handle_left_type = bp_.handle_right_type = "AUTO"
taper = bpy.data.curves.new("ahoge_taper", "CURVE")
tsp = taper.splines.new("BEZIER")
tsp.bezier_points.add(1)
tsp.bezier_points[0].co = (0, 1, 0)
tsp.bezier_points[1].co = (1, 0.15, 0)
for p in tsp.bezier_points:
    p.handle_left_type = p.handle_right_type = "VECTOR"
taper_ob = bpy.data.objects.new("ahoge_taper", taper)
bpy.context.scene.collection.objects.link(taper_ob)
taper_ob.hide_render = True
curve.taper_object = taper_ob
ahoge = bpy.data.objects.new("ahoge", curve)
bpy.context.scene.collection.objects.link(ahoge)
ahoge.location = (head_w.x, head_w.y - 0.005, head_top_z - 0.004)
# 髪の色・質感をまねる
hair_mat = None
for ob in bpy.data.objects:
    if ob.type == "MESH" and "hair" in ob.name.lower() and ob.data.materials:
        hair_mat = ob.data.materials[0]
        break
if hair_mat:
    ahoge.data.materials.append(hair_mat)
else:
    m = bpy.data.materials.new("ahoge")
    m.diffuse_color = (0.85, 0.86, 0.9, 1)
    ahoge.data.materials.append(m)
# 頭のボーンについていく（Child Of）
ahoge.rotation_mode = "XYZ"
con = ahoge.constraints.new("CHILD_OF")
con.target = arm
con.subtarget = head_b.name
bpy.context.view_layer.update()
con.inverse_matrix = (arm.matrix_world @ head_b.matrix).inverted()
AHOGE_BASE = Euler((0, 0, 0))

# ---- 背景（やわらかい部屋）
sc = bpy.context.scene


def mat(name, col, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = col
    b.inputs["Roughness"].default_value = 0.9
    if emit:
        b.inputs["Emission Color"].default_value = col
        b.inputs["Emission Strength"].default_value = emit
    return m


bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
bpy.context.object.data.materials.append(mat("floor", (0.86, 0.78, 0.7, 1)))
bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 1.6, 3), rotation=(math.radians(90), 0, 0))
bpy.context.object.data.materials.append(mat("wall", (0.97, 0.93, 0.9, 1)))
bpy.ops.mesh.primitive_plane_add(size=1, location=(0.75, 1.58, 1.75), rotation=(math.radians(90), 0, 0))
bpy.context.object.scale = (0.9, 1.1, 1)
bpy.context.object.data.materials.append(mat("window", (0.7, 0.85, 1.0, 1), emit=1.2))
# テーブルとおにぎり
TABLE_Z = round(head_w.z * 0.53, 3)
bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.42, TABLE_Z - 0.03))
bpy.context.object.scale = (0.9, 0.42, 0.03)
bpy.context.object.data.materials.append(mat("table", (0.72, 0.52, 0.36, 1)))
if S.get("onigiri", True):
    bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=0.075, depth=0.04, location=(0.0, -0.33, TABLE_Z + 0.065),
                                        rotation=(math.radians(90), 0, math.radians(0)))
    oni = bpy.context.object
    oni.rotation_euler = (math.radians(90), math.radians(30), 0)
    bpy.ops.object.modifier_add(type="BEVEL")
    oni.modifiers["Bevel"].width = 0.012
    oni.modifiers["Bevel"].segments = 3
    oni.data.materials.append(mat("rice", (0.98, 0.98, 0.96, 1)))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0.0, -0.352, TABLE_Z + 0.04))
    nori = bpy.context.object
    nori.scale = (0.045, 0.004, 0.04)
    nori.data.materials.append(mat("nori", (0.08, 0.12, 0.08, 1)))
    NORI = nori
else:
    NORI = None

# ---- ライトとワールド
sc.world = bpy.data.worlds.new("w")
sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.95, 0.92, 0.95, 1)
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.8
bpy.ops.object.light_add(type="SUN", location=(2, -3, 4))
sun = bpy.context.object
sun.data.energy = 2.2
sun.rotation_euler = (math.radians(50), math.radians(10), math.radians(25))

# ---- カメラ
bpy.ops.object.camera_add()
cam = bpy.context.object
sc.camera = cam
hz = head_w.z + 0.08
CAMS = {  # (位置, 注視点, 焦点距離) 頭の高さ基準
    "wide": ((0.0, -2.5, hz - 0.25), (0, 0, hz - 0.45), 35),
    "mid": ((0.0, -1.45, hz - 0.08), (0, 0, hz - 0.22), 45),
    "close": ((0.0, -0.85, hz + 0.02), (0, 0, hz - 0.04), 50),
    "table": ((0.1, -1.75, (hz + TABLE_Z) / 2 + 0.08), (0, -0.1, (hz + TABLE_Z) / 2 + 0.02), 40),
}


def aim(loc, tgt, lens, frame):
    cam.location = loc
    d = Vector(tgt) - Vector(loc)
    cam.rotation_euler = d.to_track_quat("-Z", "Y").to_euler()
    cam.data.lens = lens
    cam.keyframe_insert("location", frame=frame)
    cam.keyframe_insert("rotation_euler", frame=frame)
    cam.data.keyframe_insert("lens", frame=frame)


# ---- 描画設定（速さ重視）
sc.render.engine = "BLENDER_EEVEE_NEXT"
sc.eevee.taa_render_samples = int(S.get("samples", 4))
try:
    sc.eevee.use_shadows = True
    sc.eevee.shadow_ray_count = 1
    sc.eevee.shadow_step_count = 2
except Exception:
    pass
sc.render.resolution_x, sc.render.resolution_y = S.get("size", [1080, 1920])
sc.render.fps = FPS
sc.view_settings.view_transform = "Standard"
sc.render.image_settings.file_format = "PNG"

# ---- タイムライン
mouth = S.get("mouth", [])
N = len(mouth) if mouth else int(S["shots"][-1]["t1"] * FPS)
sc.frame_start, sc.frame_end = 1, N
blinks = S.get("blinks", [])
bpy.context.view_layer.objects.active = arm
bpy.ops.object.mode_set(mode="POSE")


def shot_at(t):
    for s in S["shots"]:
        if s["t0"] <= t < s["t1"]:
            return s
    return S["shots"][-1]


rng = random.Random(1)
prev_cam = None
for f in range(1, N + 1):
    t = (f - 1) / FPS
    s = shot_at(t)
    st = t - s["t0"]
    # カメラ（カットが変わった時だけ）
    if s.get("cam") != prev_cam or s.get("cam_move"):
        loc, tgt, lens = CAMS.get(s.get("cam", "mid"))
        if s.get("cam_move") == "push":
            k = min(1, st / max(0.1, s["t1"] - s["t0"]))
            loc = (loc[0], loc[1] + 0.25 * k, loc[2])
        aim(loc, tgt, lens, f)
        if s.get("cam") != prev_cam:
            for fc in (cam.animation_data.action.fcurves if cam.animation_data else []):
                for kp in fc.keyframe_points:
                    if int(kp.co[0]) == f:
                        kp.interpolation = "CONSTANT"
        prev_cam = s.get("cam")
    # 体の動き
    m = s.get("motion", "idle")
    breath = math.sin(t * 2.0) * 1.2
    look = s.get("look", [0, 0])
    hx, hy, hz = look[1] * 12, 0, look[0] * 18
    sx = 0
    if m == "nod":
        hx += math.sin(min(1, st / 0.5) * math.pi) * 12
    elif m == "tilt":
        hy += 12 * min(1, st / 0.3)
    elif m == "bounce":
        sx = abs(math.sin(st * 9)) * 4
        hx -= abs(math.sin(st * 9)) * 4
    elif m == "droop":
        hx += 14 * min(1, st / 0.6)
    elif m == "shake":
        hz += math.sin(st * 18) * 10 * max(0, 1 - st)
    hz += math.sin(t * 0.9) * 2.5
    rot("spine", breath * 0.4 + sx, 0, 0, f)
    rot("chest", breath * 0.6, 0, 0, f)
    rot("neck", hx * 0.4, hz * 0.3, hy * 0.4, f)
    rot("head", hx * 0.6, hz * 0.7, hy * 0.6, f)
    for side, sg in (("left", 1), ("right", -1)):
        a = ARM[side]
        sway = math.sin(t * 2.0 + sg) * 2
        rot(f"{side}UpperArm", a[0] + sway * (a[0] != 0), a[1] + sway * (a[1] != 0), a[2] + sway * (a[2] != 0), f)
        rot(f"{side}LowerArm", 0, 0, 0, f)
    # 表情・まばたき・口パク
    w = dict(EXPR.get(s.get("expr", "normal"), {}))
    if any(0 <= t - b < 0.15 for b in blinks) and "joy" not in w and "fun" not in w:
        w["blink"] = 1.0
    mo = mouth[f - 1] if f - 1 < len(mouth) else 0
    if mo > 0.08:
        w[VOWELS[(f // 2) % 5] if mo > 0.35 else "u"] = min(0.75, 0.25 + mo * 0.6)
    set_expr(w, f)
    # アホ毛
    ah = s.get("ahoge", "normal")
    ax = math.sin(t * 3.1) * 4 + (abs(math.sin(st * 9)) * 10 if m == "bounce" else 0)
    ay = 0
    if ah == "droop":
        ay += 115 * min(1, st / 0.5)
    elif ah == "boing":
        ax += math.sin(st * 22) * 25 * max(0, 1 - st * 1.5)
    elif ah == "question":
        ay += 35 * min(1, st / 0.3)
    ahoge.rotation_euler = Euler((math.radians(ax), math.radians(ay), 0))
    ahoge.keyframe_insert("rotation_euler", frame=f)
    # のり（はがれる演出）
    if NORI and S.get("nori_off_at") is not None:
        NORI.hide_render = t >= S["nori_off_at"]
        NORI.keyframe_insert("hide_render", frame=f)

bpy.ops.object.mode_set(mode="OBJECT")
sc.render.filepath = os.path.join(OUT, "f_")
only = os.environ.get("ONLY_FRAMES")
if only:
    for fr in [int(x) for x in only.split(",")]:
        sc.frame_set(fr)
        sc.render.filepath = os.path.join(OUT, f"f_{fr:04d}.png")
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
print("done", N, "frames")
