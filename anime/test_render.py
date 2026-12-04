"""Blender（背景実行）で VRM を読み込んで1枚描画するテスト"""
import bpy, sys, os, math
argv = sys.argv[sys.argv.index("--") + 1:]
vrm, out = argv[0], argv[1]
import addon_utils
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)
for mod in ("bl_ext.user_default.vrm",):
    try:
        addon_utils.enable(mod, default_set=True)
    except Exception as e:
        print("enable fail", mod, e)
print("ops:", [o for o in dir(bpy.ops.import_scene) if "vrm" in o.lower()])
print("import:", bpy.ops.import_scene.vrm(filepath=os.path.abspath(vrm)))
print("objects:", [(o.name, o.type) for o in bpy.data.objects])
arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
print("armature", arm.name, "bones", len(arm.data.bones))
# カメラ
bpy.ops.object.camera_add(location=(0, -1.6, 1.35), rotation=(math.radians(90), 0, 0))
cam = bpy.context.object
cam.data.lens = 50
bpy.context.scene.camera = cam
bpy.ops.object.light_add(type="SUN", location=(1, -2, 3))
bpy.context.object.data.energy = 3
sc = bpy.context.scene
sc.render.engine = os.environ.get("ENGINE", "BLENDER_EEVEE_NEXT")
sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
sc.render.film_transparent = False
sc.world = bpy.data.worlds.new("w"); sc.world.use_nodes = True
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.95, 0.93, 0.96, 1)
sc.render.filepath = out
bpy.ops.render.render(write_still=True)
print("rendered", out)
