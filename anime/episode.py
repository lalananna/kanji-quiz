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
AHOGE_MAT = bpy.data.materials.new("ahoge")
AHOGE_MAT.use_nodes = True
_b = AHOGE_MAT.node_tree.nodes["Principled BSDF"]
_b.inputs["Base Color"].default_value = (0.86, 0.87, 0.92, 1)
_b.inputs["Roughness"].default_value = 0.5
_b.inputs["Emission Color"].default_value = (1.0, 0.85, 0.35, 1)
_b.inputs["Emission Strength"].default_value = 0.0
AHOGE_EMIT = _b.inputs["Emission Strength"]
ahoge.data.materials.append(AHOGE_MAT)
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


def box(name, loc, dims, col, emit=0.0, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.scale = dims
    o.data.materials.append(mat(name, col, emit))
    return o


TABLE_Z = round(head_w.z * 0.53, 3)
SCENE = S.get("scene", "room")
SKY_EMIT = None
UFO = None
MW_EMIT = None
STARS = []
MW = (0.66, -0.02, TABLE_Z)   # 電子レンジの位置（台の上）
UFO_SHAPE = next((x["ufo_shape"] for x in S["shots"] if x.get("ufo_shape") in ("alarm", "charger", "remote", "trash_can", "gift_box", "big")), "microwave")
UFO_GLOW = []
BAG = None
BOX = None
REMOTE_SWAP = []   # (台の上のリモコン, アホ毛の上のリモコン)
PROP_CAM = {}   # 小物名 → obj カメラ
PROPS = {x.get("prop") for x in S["shots"]}
CLOCK = None


def make_clock(name, c, R):
    """目覚まし時計（文字盤が手前 -y を向く）。部品のリストを返す。"""
    cx, cy, cz = c
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(radius=R, depth=0.45 * R, location=(cx, cy, cz), rotation=(math.radians(90), 0, 0))
    o = bpy.context.object; o.data.materials.append(mat(name + "_body", (0.95, 0.3, 0.32, 1))); parts.append(o)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.84 * R, depth=0.02 * R, location=(cx, cy - 0.235 * R, cz), rotation=(math.radians(90), 0, 0))
    o = bpy.context.object; o.data.materials.append(mat(name + "_face", (1, 0.99, 0.94, 1), emit=0.4)); parts.append(o)
    for k in range(12):
        a = k * math.pi / 6
        parts.append(box(f"{name}_tick{k}", (cx + 0.7 * R * math.sin(a), cy - 0.25 * R, cz + 0.7 * R * math.cos(a)), (0.05 * R, 0.01 * R, 0.1 * R), (0.2, 0.2, 0.25, 1), rot=(0, a, 0)))
    parts.append(box(name + "_hh", (cx + 0.12 * R, cy - 0.26 * R, cz + 0.12 * R), (0.07 * R, 0.01 * R, 0.4 * R), (0.15, 0.15, 0.2, 1), rot=(0, math.radians(45), 0)))
    parts.append(box(name + "_mh", (cx - 0.05 * R, cy - 0.27 * R, cz + 0.28 * R), (0.05 * R, 0.01 * R, 0.6 * R), (0.15, 0.15, 0.2, 1), rot=(0, math.radians(-10), 0)))
    for sx in (-1, 1):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.36 * R, location=(cx + sx * 0.55 * R, cy, cz + 0.92 * R))
        o = bpy.context.object; o.scale = (1, 1, 0.8); o.data.materials.append(mat(name + "_bell", (1.0, 0.8, 0.3, 1), emit=0.2)); parts.append(o)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.09 * R, depth=0.3 * R, location=(cx + sx * 0.55 * R, cy, cz - 1.0 * R))
        o = bpy.context.object; o.data.materials.append(mat(name + "_leg", (0.3, 0.3, 0.35, 1))); parts.append(o)
    parts.append(box(name + "_hammer", (cx, cy, cz + 1.12 * R), (0.08 * R, 0.08 * R, 0.25 * R), (0.3, 0.3, 0.35, 1)))
    return parts


def make_phone(name, c, H, low=True):
    """スマホ（画面が -y 向き、電池マーク付き）"""
    cx, cy, cz = c
    parts = [box(name + "_body", c, (0.5 * H, 0.06 * H, H), (0.2, 0.22, 0.3, 1))]
    parts.append(box(name + "_scr", (cx, cy - 0.031 * H, cz), (0.44 * H, 0.005 * H, 0.9 * H), (0.1, 0.12, 0.2, 1), emit=0.6))
    parts.append(box(name + "_bat", (cx, cy - 0.036 * H, cz + 0.05 * H), (0.26 * H, 0.004 * H, 0.13 * H), (1, 1, 1, 1), emit=2.0))
    parts.append(box(name + "_batin", (cx, cy - 0.04 * H, cz + 0.05 * H), (0.22 * H, 0.004 * H, 0.09 * H), (0.1, 0.12, 0.2, 1), emit=0.6))
    parts.append(box(name + "_low", (cx - 0.075 * H, cy - 0.06 * H, cz + 0.05 * H), (0.06 * H, 0.01 * H, 0.09 * H), (1, 0.15, 0.15, 1), emit=6.0))
    parts.append(box(name + "_tip", (cx + 0.145 * H, cy - 0.036 * H, cz + 0.05 * H), (0.03 * H, 0.004 * H, 0.06 * H), (1, 1, 1, 1), emit=2.0))
    return parts


def make_charger(name, c, R):
    """充電器（ACアダプタ型）。プラグの刃が下向き、ケーブルが上へ"""
    cx, cy, cz = c
    parts = [box(name + "_body", c, (1.3 * R, 1.0 * R, 1.2 * R), (0.97, 0.97, 0.98, 1), emit=0.5)]
    for sx in (-1, 1):
        parts.append(box(f"{name}_pin{sx}", (cx + sx * 0.25 * R, cy, cz - 0.85 * R), (0.1 * R, 0.25 * R, 0.5 * R), (0.85, 0.75, 0.4, 1), emit=0.6))
    parts.append(box(name + "_led", (cx + 0.4 * R, cy - 0.51 * R, cz + 0.35 * R), (0.12 * R, 0.02 * R, 0.12 * R), (0.3, 1, 0.5, 1), emit=6))
    parts.append(box(name + "_bolt", (cx, cy - 0.51 * R, cz), (0.12 * R, 0.02 * R, 0.55 * R), (1, 0.85, 0.2, 1), emit=3, rot=(0, math.radians(20), 0)))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.12 * R, depth=3.0 * R, location=(cx, cy, cz + 2.1 * R))
    o = bpy.context.object; o.data.materials.append(mat(name + "_cable", (0.95, 0.95, 0.96, 1))); parts.append(o)
    return parts


def make_remote(name, c, H):
    """エアコンのリモコン（ボタン面が -y 向き、縦長）"""
    cx, cy, cz = c
    parts = [box(name + "_body", c, (0.32 * H, 0.1 * H, H), (0.93, 0.93, 0.95, 1), emit=0.15)]
    parts.append(box(name + "_lcd", (cx, cy - 0.052 * H, cz + 0.3 * H), (0.24 * H, 0.01 * H, 0.16 * H), (0.5, 0.75, 0.9, 1), emit=1.5))
    parts.append(box(name + "_pwr", (cx, cy - 0.055 * H, cz + 0.1 * H), (0.12 * H, 0.02 * H, 0.07 * H), (1, 0.3, 0.3, 1), emit=1.5))
    for k, col in enumerate(((1, 0.55, 0.3, 1), (0.35, 0.6, 1, 1))):
        parts.append(box(f"{name}_ud{k}", (cx, cy - 0.055 * H, cz - 0.08 * H - k * 0.12 * H), (0.16 * H, 0.02 * H, 0.08 * H), col, emit=1.0))
    for k in range(3):
        parts.append(box(f"{name}_b{k}", (cx + (k - 1) * 0.09 * H, cy - 0.055 * H, cz - 0.38 * H), (0.06 * H, 0.02 * H, 0.05 * H), (0.6, 0.6, 0.65, 1)))
    return parts


def make_trash_can(name, c, R):
    cx, cy, cz = c
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(radius=R, depth=1.6 * R, location=c)
    o = bpy.context.object; o.data.materials.append(mat(name + "_body", (0.45, 0.68, 0.55, 1), emit=0.3)); parts.append(o)
    bpy.ops.mesh.primitive_cylinder_add(radius=1.08 * R, depth=0.18 * R, location=(cx, cy, cz + 0.88 * R))
    o = bpy.context.object; o.data.materials.append(mat(name + "_lid", (0.35, 0.55, 0.45, 1), emit=0.3)); parts.append(o)
    parts.append(box(name + "_handle", (cx, cy, cz + 1.05 * R), (0.5 * R, 0.12 * R, 0.12 * R), (0.3, 0.45, 0.38, 1)))
    for k in range(3):
        parts.append(box(f"{name}_rib{k}", (cx + (k - 1) * 0.4 * R, cy - 0.98 * R, cz), (0.08 * R, 0.04 * R, 1.3 * R), (0.38, 0.6, 0.48, 1)))
    return parts


def make_bag(name, c, R):
    cx, cy, cz = c
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R, location=c)
    o = bpy.context.object; o.scale = (1.0, 0.9, 1.05)
    o.data.materials.append(mat(name + "_bag", (0.92, 0.93, 0.97, 1), emit=0.1))
    parts = [o]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.22 * R, location=(cx, cy, cz + 1.0 * R))
    o = bpy.context.object; o.data.materials.append(mat(name + "_knot", (0.92, 0.93, 0.97, 1))); parts.append(o)
    for sx in (-1, 1):
        parts.append(box(f"{name}_ear{sx}", (cx + sx * 0.22 * R, cy, cz + 1.22 * R), (0.25 * R, 0.08 * R, 0.35 * R), (0.92, 0.93, 0.97, 1), rot=(0, sx * 0.5, 0)))
    return parts


def make_gift(name, c, R, lid=True):
    cx, cy, cz = c
    parts = [box(name + "_box", c, (2 * R, 2 * R, 2 * R), (0.98, 0.55, 0.7, 1), emit=0.1)]
    if lid:
        parts.append(box(name + "_lid", (cx, cy, cz + 1.02 * R), (2.1 * R, 2.1 * R, 0.3 * R), (0.98, 0.6, 0.75, 1)))
        parts.append(box(name + "_rv", (cx, cy, cz + 0.05 * R), (0.35 * R, 2.12 * R, 2.2 * R), (1.0, 0.85, 0.3, 1), emit=0.3))
        parts.append(box(name + "_rh", (cx, cy, cz + 0.05 * R), (2.12 * R, 0.35 * R, 2.2 * R), (1.0, 0.85, 0.3, 1), emit=0.3))
        for sx in (-1, 1):
            bpy.ops.mesh.primitive_uv_sphere_add(radius=0.4 * R, location=(cx + sx * 0.35 * R, cy, cz + 1.35 * R))
            o = bpy.context.object; o.scale = (1, 0.5, 0.7); o.data.materials.append(mat(name + "_bow", (1.0, 0.85, 0.3, 1), emit=0.3)); parts.append(o)
    return parts


def make_key(name, c, R):
    cx, cy, cz = c
    bpy.ops.mesh.primitive_torus_add(major_radius=0.35 * R, minor_radius=0.1 * R, location=(cx - 0.6 * R, cy, cz), rotation=(math.radians(90), 0, 0))
    o = bpy.context.object; o.data.materials.append(mat(name + "_gold", (1.0, 0.8, 0.3, 1), emit=1.0))
    parts = [o]
    parts.append(box(name + "_shaft", (cx + 0.15 * R, cy, cz), (1.1 * R, 0.1 * R, 0.14 * R), (1.0, 0.8, 0.3, 1), emit=1.0))
    for k in range(2):
        parts.append(box(f"{name}_t{k}", (cx + (0.45 + k * 0.22) * R, cy, cz - 0.15 * R), (0.1 * R, 0.1 * R, 0.18 * R), (1.0, 0.8, 0.3, 1), emit=1.0))
    parts.append(box(name + "_tag", (cx - 0.6 * R, cy - 0.01 * R, cz - 0.6 * R), (0.5 * R, 0.04 * R, 0.4 * R), (0.55, 0.8, 1.0, 1), emit=0.8))
    return parts


def make_saucer(name, c, R):
    cx, cy, cz = c
    bpy.ops.mesh.primitive_uv_sphere_add(radius=R, location=c)
    o = bpy.context.object; o.scale = (1, 1, 0.28); o.data.materials.append(mat(name + "_hull", (0.78, 0.8, 0.88, 1), emit=0.3))
    parts = [o]
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.45 * R, location=(cx, cy, cz + 0.18 * R))
    o = bpy.context.object; o.data.materials.append(mat(name + "_dome", (0.55, 0.95, 1.0, 1), emit=2.0)); parts.append(o)
    for k in range(10):
        a = k * math.pi / 5
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.07 * R, location=(cx + 0.85 * R * math.cos(a), cy + 0.85 * R * math.sin(a), cz))
        o = bpy.context.object; o.data.materials.append(mat(name + "_lamp", (1.0, 0.85, 0.4, 1), emit=6)); parts.append(o)
    return parts


def group(name, parts, loc):
    bpy.ops.object.empty_add(location=loc)
    e = bpy.context.object
    e.name = name
    for o in parts:
        o.parent = e
        o.matrix_parent_inverse = e.matrix_world.inverted()
    e.rotation_mode = "XYZ"
    return e
if SCENE == "room2":
    # 床・ラグ
    box("floor", (0, 0, -0.01), (14, 14, 0.02), (0.62, 0.42, 0.28, 1))
    bpy.ops.mesh.primitive_cylinder_add(radius=0.9, depth=0.01, location=(-0.1, -0.2, 0.006))
    bpy.context.object.data.materials.append(mat("rug", (0.98, 0.72, 0.78, 1)))
    # 窓のある壁（窓の穴の外に空と宇宙船）
    WC = (0.62, 0.82, 0.78, 1)
    wy = 1.6
    x0, x1, z0, z1 = -0.15, 1.55, 0.95, 2.35
    box("wall_l", ((x0 - 7) / 2, wy, 3), (7 + x0, 0.06, 6), WC)
    box("wall_r", ((x1 + 7) / 2, wy, 3), (7 - x1, 0.06, 6), WC)
    box("wall_b", ((x0 + x1) / 2, wy, z0 / 2), (x1 - x0, 0.06, z0), WC)
    box("wall_t", ((x0 + x1) / 2, wy, (z1 + 6) / 2), (x1 - x0, 0.06, 6 - z1), WC)
    FR = (1, 1, 1, 1)
    for nm, loc, dims in (("fr_l", (x0, wy - 0.04, (z0 + z1) / 2), (0.06, 0.08, z1 - z0 + 0.06)),
                          ("fr_r", (x1, wy - 0.04, (z0 + z1) / 2), (0.06, 0.08, z1 - z0 + 0.06)),
                          ("fr_b", ((x0 + x1) / 2, wy - 0.04, z0), (x1 - x0 + 0.06, 0.1, 0.06)),
                          ("fr_t", ((x0 + x1) / 2, wy - 0.04, z1), (x1 - x0 + 0.06, 0.08, 0.06)),
                          ("fr_m", ((x0 + x1) / 2, wy - 0.04, (z0 + z1) / 2), (0.035, 0.06, z1 - z0))):
        box(nm, loc, dims, FR)
    # カーテン（ひだ付き）
    for side, cx in ((-1, x0 - 0.28), (1, x1 + 0.28)):
        for k in range(5):
            box(f"curtain{side}{k}", (cx + (k - 2) * 0.09, wy - 0.12 - (k % 2) * 0.04, 1.55), (0.09, 0.04, 2.0), (0.55, 0.72, 0.95, 1))
    # 空（あとで宇宙の色に変わる）
    bpy.ops.mesh.primitive_plane_add(size=40, location=(0.7, 9, 3), rotation=(math.radians(90), 0, 0))
    sky_m = mat("sky", (0.55, 0.80, 1.0, 1), emit=1.0)
    bpy.context.object.data.materials.append(sky_m)
    SKY_EMIT = sky_m.node_tree.nodes["Principled BSDF"].inputs["Emission Color"]
    SKY_BASE = sky_m.node_tree.nodes["Principled BSDF"].inputs["Base Color"]
    for k in range(6):   # 雲
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.5 + (k % 3) * 0.2, location=(-1.5 + k * 0.8, 8.5, 1.6 + (k % 2) * 1.2))
        c = bpy.context.object
        c.scale = (1.6, 0.3, 0.6)
        c.data.materials.append(mat("cloud", (1, 1, 1, 1), emit=1.2))
        STARS.append((c, False))
    rs = random.Random(5)
    for k in range(60):  # 星（宇宙のときだけ）
        bpy.ops.mesh.primitive_ico_sphere_add(radius=rs.uniform(0.02, 0.05), location=(rs.uniform(-3, 4.5), 8.8, rs.uniform(0.4, 5)))
        st_ = bpy.context.object
        st_.data.materials.append(mat("star", (1, 1, 0.85, 1), emit=6))
        STARS.append((st_, True))
    # 巨大なレンジ型の宇宙船
    UFO_PARTS = []
    UFO_POS = (2.0, 4.6, 2.05)
    if UFO_SHAPE == "alarm":
        UFO_PARTS += make_clock("ufoclock", UFO_POS, 1.0)
    if UFO_SHAPE == "remote":
        UFO_PARTS += make_remote("uforem", UFO_POS, 2.4)
    if UFO_SHAPE == "trash_can":
        UFO_PARTS += make_trash_can("ufotc", UFO_POS, 0.9)
    if UFO_SHAPE == "gift_box":
        UFO_PARTS += make_gift("ufogift", UFO_POS, 0.75)
    if UFO_SHAPE == "big":
        UFO_PARTS += make_saucer("ufosc", UFO_POS, 1.6)
    if UFO_SHAPE == "charger":
        UFO_PARTS += make_charger("ufochg", UFO_POS, 1.0)
    UFO_PARTS.append(box("ufo", UFO_POS, (2.4, 1.5, 1.4), (0.92, 0.35, 0.38, 1)))
    UFO_PARTS.append(box("ufo_handle", (UFO_POS[0] + 0.52, UFO_POS[1] - 0.8, UFO_POS[2]), (0.06, 0.08, 0.9), (0.9, 0.9, 0.92, 1)))
    UFO_PARTS.append(box("ufo_win", (UFO_POS[0] - 0.3, UFO_POS[1] - 0.76, UFO_POS[2]), (1.4, 0.02, 0.95), (1.0, 0.7, 0.3, 1), emit=5))
    UFO_PARTS.append(box("ufo_panel", (UFO_POS[0] + 0.95, UFO_POS[1] - 0.76, UFO_POS[2]), (0.45, 0.02, 1.1), (0.25, 0.27, 0.3, 1)))
    for k in range(3):
        UFO_PARTS.append(box(f"ufo_btn{k}", (UFO_POS[0] + 0.95, UFO_POS[1] - 0.78, UFO_POS[2] + 0.35 - k * 0.3), (0.2, 0.02, 0.12), (0.4, 1.0, 0.6, 1), emit=3))
    bpy.ops.mesh.primitive_cone_add(radius1=1.3, radius2=0.5, depth=2.0, location=(UFO_POS[0], UFO_POS[1], UFO_POS[2] - 1.7))
    beam = bpy.context.object
    bm_ = mat("ufo_beam", (0.6, 1.0, 0.9, 1), emit=2.5)
    beam.data.materials.append(bm_)
    UFO_PARTS.append(beam)
    UFO_GLOW.append(beam)
    bpy.ops.mesh.primitive_torus_add(major_radius=1.1, minor_radius=0.07, location=(UFO_POS[0], UFO_POS[1], UFO_POS[2] - 0.75))
    ring = bpy.context.object
    ring.data.materials.append(mat("ufo_ring", (0.5, 0.9, 1.0, 1), emit=5))
    UFO_PARTS.append(ring)
    UFO_GLOW.append(ring)
    if UFO_SHAPE != "microwave":
        keep = []
        for o in UFO_PARTS:
            if o.name.startswith(("ufo_handle", "ufo_win", "ufo_panel", "ufo_btn")) or o.name == "ufo":
                bpy.data.objects.remove(o, do_unlink=True)
            else:
                keep.append(o)
        UFO_PARTS = keep
    bpy.ops.object.empty_add(location=UFO_POS)
    UFO = bpy.context.object
    UFO.rotation_mode = "XYZ"
    if UFO_SHAPE == "big":
        UFO.scale = (1.0, 1.0, 1.0)
    for o in UFO_PARTS:
        o.parent = UFO
        o.matrix_parent_inverse = UFO.matrix_world.inverted()
    if UFO_SHAPE != "big":
        UFO.scale = (0.8, 0.8, 0.8)
    UFO_Z0 = UFO_POS[2]
    # 棚・本・植物・ポスター
    box("shelf", (-1.05, 1.35, 0.55), (0.7, 0.3, 1.1), (0.72, 0.52, 0.38, 1))
    for k, col in enumerate(((0.9, 0.35, 0.4, 1), (0.35, 0.55, 0.9, 1), (0.98, 0.8, 0.3, 1), (0.45, 0.75, 0.5, 1), (0.7, 0.5, 0.85, 1))):
        box(f"book{k}", (-1.3 + k * 0.11, 1.32, 1.22), (0.08, 0.22, 0.24 - (k % 2) * 0.04), col)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.13, depth=0.28, location=(-0.55, 1.3, 0.14))
    bpy.context.object.data.materials.append(mat("pot", (0.85, 0.5, 0.35, 1)))
    for k in range(4):
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.16, location=(-0.55 + (k - 1.5) * 0.08, 1.3, 0.42 + (k % 2) * 0.12))
        bpy.context.object.data.materials.append(mat("leaf", (0.35, 0.7, 0.4, 1)))
    box("poster", (-1.0, wy - 0.04, 1.85), (0.5, 0.01, 0.65), (0.25, 0.22, 0.45, 1))
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.12, location=(-1.0, wy - 0.06, 1.9))
    bpy.context.object.data.materials.append(mat("poster_planet", (1.0, 0.75, 0.3, 1), emit=0.5))
    # 電子レンジと台
    box("cab", (MW[0], MW[1], TABLE_Z / 2), (0.55, 0.42, TABLE_Z), (0.78, 0.6, 0.44, 1))
    mz = TABLE_Z + 0.15
    box("mw", (MW[0], MW[1], mz), (0.48, 0.36, 0.29), (0.92, 0.35, 0.38, 1))
    box("mw_handle", (MW[0] + 0.1, MW[1] - 0.19, mz), (0.015, 0.02, 0.18), (0.9, 0.9, 0.92, 1))
    mw_win = box("mw_win", (MW[0] - 0.06, MW[1] - 0.181, mz), (0.28, 0.005, 0.19), (0.2, 0.15, 0.12, 1), emit=0.0)
    mw_win.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Color"].default_value = (1.0, 0.65, 0.25, 1)
    MW_EMIT = mw_win.data.materials[0].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    box("mw_panel", (MW[0] + 0.17, MW[1] - 0.181, mz), (0.1, 0.005, 0.24), (0.3, 0.3, 0.32, 1))
    for k in range(3):
        box(f"mw_btn{k}", (MW[0] + 0.17, MW[1] - 0.186, mz + 0.07 - k * 0.06), (0.06, 0.005, 0.03), (0.4, 1.0, 0.6, 1), emit=2)
    MW_TOP = mz + 0.145
    if any(p and p.startswith("alarm") for p in PROPS):
        CC = (MW[0] - 0.1, MW[1] - 0.03, MW_TOP + 0.085)
        CLOCK = group("clock", make_clock("clock", CC, 0.06), CC)
        PROP_CAM["alarm"] = ((CC[0] + 0.13, CC[1] - 0.5, CC[2] + 0.07), (CC[0] + 0.02, CC[1], CC[2] - 0.01), 45)
    if any(p and p.startswith("remote") for p in PROPS):
        RC = (MW[0] - 0.12, MW[1] - 0.06, MW_TOP + 0.045)
        rem_cab = group("remote_cab", make_remote("remcab", RC, 0.09), RC)
        rem_cab.rotation_euler.x = math.radians(-15)
        HC = (head_w.x - 0.02, head_w.y - 0.037, head_top_z - 0.004 + L + 0.043)
        rem_head = group("remote_head", make_remote("remhead", HC, 0.09), HC)
        rem_head.rotation_euler = (0, math.radians(8), 0)
        bpy.context.view_layer.update()
        cn = rem_head.constraints.new("CHILD_OF")
        cn.target = arm
        cn.subtarget = head_b.name
        bpy.context.view_layer.update()
        cn.inverse_matrix = (arm.matrix_world @ head_b.matrix).inverted()
        REMOTE_SWAP.append((rem_cab, rem_head))
        PROP_CAM["remote_on_ahoge"] = ((HC[0] + 0.05, HC[1] - 0.75, HC[2] - 0.02), (HC[0], HC[1], HC[2] - 0.05), 40)
        PROP_CAM["remote"] = ((RC[0] + 0.1, RC[1] - 0.42, RC[2] + 0.08), (RC[0], RC[1], RC[2]), 50)
    FL = (0.4, -0.32)   # 床に置く小物の位置（ポラの右前）

    def floor_cam(x, y, z):
        return ((x + 0.15, y - 0.62, z + 0.28), (x, y, z), 40)
    if "trash_bag" in PROPS:
        BAG_Z = 0.15
        BAG = group("bag", make_bag("bag", (FL[0], FL[1], BAG_Z), 0.13), (FL[0], FL[1], BAG_Z))
        PROP_CAM["trash_bag"] = floor_cam(FL[0], FL[1], 0.16)
    if any(p and p.startswith("gift_box") for p in PROPS) or S.get("box_on_shelf"):
        BOX_FLOOR = (FL[0], FL[1], 0.1)
        BOX_SHELF = (-0.77, 1.3, 1.17)
        BOX = group("gift", make_gift("gift", BOX_FLOOR, 0.1), BOX_FLOOR)
        PROP_CAM["gift_box_on_shelf"] = ((-0.6, 0.62, 1.4), BOX_SHELF, 40)
        PROP_CAM["gift_box"] = floor_cam(FL[0], FL[1], 0.12)
    if "key_in_box" in PROPS:
        KB = (FL[0], FL[1], 0.1)
        group("openbox", make_gift("openbox", KB, 0.1, lid=False), KB)
        kg = group("key", make_key("key", (KB[0], KB[1] - 0.02, 0.24), 0.07), (KB[0], KB[1] - 0.02, 0.24))
        kg.rotation_euler.y = math.radians(-20)
        PROP_CAM["key_in_box"] = ((KB[0] + 0.1, KB[1] - 0.5, 0.42), (KB[0], KB[1], 0.2), 40)
    if "souvenirs" in PROPS:
        sx0 = FL[0] - 0.12
        cl = group("sv_clock", make_clock("svclock", (sx0, FL[1], 0.075), 0.05), (sx0, FL[1], 0.075))
        group("sv_remote", make_remote("svrem", (sx0 + 0.13, FL[1], 0.045), 0.09), (sx0 + 0.13, FL[1], 0.045))
        group("sv_phone", make_phone("svph", (sx0 + 0.24, FL[1], 0.065), 0.13), (sx0 + 0.24, FL[1], 0.065))
        PROP_CAM["souvenirs"] = ((sx0 + 0.15, FL[1] - 0.6, 0.3), (sx0 + 0.12, FL[1], 0.07), 40)
    if any(p and p.startswith("phone") for p in PROPS):
        PC = (MW[0] - 0.1, MW[1] - 0.04, MW_TOP + 0.07)
        group("phone", make_phone("phone", PC, 0.13), PC).rotation_euler.x = math.radians(-12)
        PROP_CAM["phone"] = ((PC[0] + 0.08, PC[1] - 0.42, PC[2] + 0.05), (PC[0], PC[1], PC[2]), 50)
else:
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 0, 0))
    bpy.context.object.data.materials.append(mat("floor", (0.86, 0.78, 0.7, 1)))
    bpy.ops.mesh.primitive_plane_add(size=12, location=(0, 1.6, 3), rotation=(math.radians(90), 0, 0))
    bpy.context.object.data.materials.append(mat("wall", (0.97, 0.93, 0.9, 1)))
    bpy.ops.mesh.primitive_plane_add(size=1, location=(0.75, 1.58, 1.75), rotation=(math.radians(90), 0, 0))
    bpy.context.object.scale = (0.9, 1.1, 1)
    bpy.context.object.data.materials.append(mat("window", (0.7, 0.85, 1.0, 1), emit=1.2))
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, -0.42, TABLE_Z - 0.03))
    bpy.context.object.scale = (0.9, 0.42, 0.03)
    bpy.context.object.data.materials.append(mat("table", (0.72, 0.52, 0.36, 1)))
    MW_TOP = TABLE_Z
if SCENE != "room2" and S.get("onigiri", True):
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
sc.world.node_tree.nodes["Background"].inputs[1].default_value = 0.45
bpy.ops.object.light_add(type="SUN", location=(2, -3, 4))
sun = bpy.context.object
sun.data.energy = 1.7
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
    "obj": ((MW[0] + 0.32, MW[1] - 0.72, MW_TOP + 0.08), (MW[0], MW[1], MW_TOP - 0.14), 40),
    "low": ((0.15, -0.95, 0.75), (0.2, 0.3, hz + 0.02), 26),
    "lowufo": ((-0.9, -1.2, 0.72), (0.9, 1.6, 1.8), 24),
}
for _k, _v in PROP_CAM.items():
    CAMS["obj_" + _k] = _v
if SCENE == "room2":
    CAMS["wide"] = ((-0.55, -2.7, hz - 0.3), (0.35, 0.6, hz - 0.3), 30)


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
arm.rotation_mode = "XYZ"
POS0 = Vector(arm.location)
ROT0 = arm.rotation_euler.z
prev_pos = [0, 0, 0]
cur_shot = None
prev_sky = S["shots"][0].get("sky", "day")   # 1カット目が宇宙なら最初から宇宙
EXPR.update({"laugh": {"joy": 1.0, "a": 0.6}, "jito": {"blink": 0.55}, "serious": {"angry": 0.3}})
for f in range(1, N + 1):
    t = (f - 1) / FPS
    s = shot_at(t)
    st = t - s["t0"]
    if s is not cur_shot:
        if cur_shot is not None:
            prev_pos = cur_shot.get("pos", prev_pos)
            prev_sky = cur_shot.get("sky", "day")
        cur_shot = s
    # 立ち位置・向き（カットの最初の 0.5 秒で移動）
    tgt = s.get("pos", prev_pos)
    k = min(1, st / 0.5) if "pos" in s else 1
    k = k * k * (3 - 2 * k)
    px = prev_pos[0] + (tgt[0] - prev_pos[0]) * k
    py = prev_pos[1] + (tgt[1] - prev_pos[1]) * k
    pr = prev_pos[2] + (tgt[2] - prev_pos[2]) * k
    arm.location = POS0 + Vector((px, py, 0))
    arm.rotation_euler.z = ROT0 + math.radians(pr)
    arm.keyframe_insert("location", frame=f)
    arm.keyframe_insert("rotation_euler", frame=f)
    # 小道具・空・宇宙船
    if MW_EMIT is not None:
        MW_EMIT.default_value = (4.0 + 2 * math.sin(st * 20)) if s.get("mw") == "glow" else 0.25
        MW_EMIT.keyframe_insert("default_value", frame=f)
    if SKY_EMIT is not None:
        space = s.get("sky") == "space"
        kk = (1 if prev_sky == "space" else min(1, st / 0.8)) if space else 0
        day, night = (0.55, 0.80, 1.0, 1), (0.12, 0.05, 0.3, 1)
        col = tuple(day[i] + (night[i] - day[i]) * kk for i in range(4))
        SKY_EMIT.default_value = col
        SKY_EMIT.keyframe_insert("default_value", frame=f)
        SKY_BASE.default_value = col
        SKY_BASE.keyframe_insert("default_value", frame=f)
        for ob_, is_star in STARS:
            ob_.hide_render = (not space) if is_star else (space and kk > 0.5)
            ob_.keyframe_insert("hide_render", frame=f)
    if UFO is not None:
        u0, u1 = s.get("ufo", [0, 0])
        prog = u0 + (u1 - u0) * min(1, st / max(0.1, (s["t1"] - s["t0"]) * 0.75))
        prog = 1 - (1 - prog) ** 3
        UFO.location.z = UFO_Z0 + (1 - prog) * 7.0 + (math.sin(t * 2.5) * 0.05 if prog > 0 else 0)
        UFO.keyframe_insert("location", frame=f)
        ringing = any(k_ == "bigring" and 0 <= st - o_ < 2.6 for k_, o_ in s.get("sfx", []))
        UFO.rotation_euler.y = 0.07 * math.sin(t * 45) if ringing else 0.0
        UFO.keyframe_insert("rotation_euler", frame=f)
    if UFO_GLOW:
        off = s.get("ufo_light") == "off"
        for o_ in UFO_GLOW:
            o_.hide_render = off
            o_.keyframe_insert("hide_render", frame=f)
    if BAG is not None:
        bm = s.get("bag")
        dur_ = max(0.1, s["t1"] - s["t0"])
        z = 0.15
        if bm == "up":
            z += 3.2 * min(1, max(0, (st - 0.6) / (dur_ * 0.7))) ** 2
        elif bm == "drop":
            z += 2.0 * max(0, 1 - st / 0.45) ** 2
        BAG.location.z = z
        BAG.keyframe_insert("location", frame=f)
        for o_ in [BAG] + list(BAG.children):
            o_.hide_render = bm == "gone"
            o_.keyframe_insert("hide_render", frame=f)
    if BOX is not None:
        if s.get("prop") == "gift_box_on_shelf" or s.get("box") == "shelf":
            BOX_STATE = "shelf"
        elif s.get("prop") == "gift_box" and globals().get("BOX_STATE") != "shelf":
            BOX_STATE = "floor"
        BOX_STATE = globals().get("BOX_STATE", "shelf" if S.get("box_on_shelf") else "floor")
        BOX.location = BOX_SHELF if BOX_STATE == "shelf" else BOX_FLOOR
        BOX.keyframe_insert("location", frame=f)
    for rc_, rh_ in REMOTE_SWAP:
        on_head = s.get("prop") == "remote_on_ahoge"
        for grp_, hide_ in ((rc_, on_head), (rh_, not on_head)):
            for o_ in [grp_] + list(grp_.children):
                o_.hide_render = hide_
                o_.keyframe_insert("hide_render", frame=f)
    if CLOCK is not None:
        ringing = any(k_ == "ring" and 0 <= st - o_ < 1.6 for k_, o_ in s.get("sfx", []))
        CLOCK.rotation_euler.y = 0.12 * math.sin(t * 70) if ringing else 0.0
        CLOCK.keyframe_insert("rotation_euler", frame=f)
    AHOGE_EMIT.default_value = (5.0 + 3 * math.sin(t * 12)) if s.get("glow") else 0.0
    AHOGE_EMIT.keyframe_insert("default_value", frame=f)
    # カメラ（カットが変わった時だけ）
    if True:
        cname = s.get("cam", "mid")
        if cname == "obj" and s.get("prop"):
            pk = next((k_ for k_ in PROP_CAM if str(s["prop"]).startswith(k_)), None)
            if pk:
                cname = "obj_" + pk
        loc, tgt, lens = CAMS.get(cname)
        if s.get("cam", "mid") in ("close", "mid", "low"):
            loc = (loc[0] + px, loc[1] + py, loc[2])
            tgt = (tgt[0] + px, tgt[1] + py, tgt[2])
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
    az = 0
    if ah == "pin":
        ax = 0
    elif ah == "spin":
        az = st * 900
        ax = 12
    ahoge.rotation_euler = Euler((math.radians(ax), math.radians(ay), math.radians(az)))
    ahoge.keyframe_insert("rotation_euler", frame=f)
    # のり（はがれる演出）
    if NORI and S.get("nori_off_at") is not None:
        NORI.hide_render = t >= S["nori_off_at"]
        NORI.keyframe_insert("hide_render", frame=f)

bpy.ops.object.mode_set(mode="OBJECT")
sc.render.filepath = os.path.join(OUT, "f_")
only = os.environ.get("ONLY_FRAMES")
if only:
    def tok(x):   # "s8.9" = 8番目のカットの90%の位置
        if x.startswith("s"):
            i, fr_ = x[1:].split(".")
            sh = S["shots"][int(i) - 1]
            return int((sh["t0"] + (sh["t1"] - sh["t0"]) * float("0." + fr_)) * FPS) + 1
        return int(x)
    for fr in [tok(x) for x in only.split(",")]:
        sc.frame_set(fr)
        sc.render.filepath = os.path.join(OUT, f"f_{fr:04d}.png")
        bpy.ops.render.render(write_still=True)
else:
    bpy.ops.render.render(animation=True)
print("done", N, "frames")
