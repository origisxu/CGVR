"""
build_assets.py —— 用 Blender 生成汉诺塔场景的装饰性模型

运行（无界面）::

    "F:\\blender\\blender.exe" -b -P blender/build_assets.py

输出到 Unity 工程 ``Assets/Resources/Models/Blender/``：

* disk.obj      玉盘（带孔圆环，UV 完整，用于贴符文/发光）
* altar.obj     三层供桌（带倒角）
* gate.obj      星门（双柱 + 半圆拱）
* relic.obj     宝珠（低多边形宝石）

坐标约定：导出时保持 Blender 的 Z-up（up_axis='Z'），与 mesh_lib 生成的
OBJ 一致；Unity 侧统一绕 X 轴旋转 -90° 转成 Y-up。
"""

import math
import os
import sys

import bpy
import bmesh
from mathutils import Vector

OUT = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                   "..", "unity", "HanoiOfStars",
                                   "Assets", "Resources", "Models", "Blender"))
os.makedirs(OUT, exist_ok=True)


def reset_scene():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.unit_settings.system = 'METRIC'


def select_only(objs):
    bpy.ops.object.select_all(action='DESELECT')
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]


def join(objs, name):
    select_only(objs)
    if len(objs) > 1:
        bpy.ops.object.join()
    obj = bpy.context.view_layer.objects.active
    obj.name = name
    obj.data.name = name
    return obj


def apply_modifier(obj, mod):
    bpy.context.view_layer.objects.active = obj
    bpy.ops.object.modifier_apply(modifier=mod.name)


def add_bevel(obj, width=0.03, segments=2):
    mod = obj.modifiers.new("Bevel", 'BEVEL')
    mod.width = width
    mod.segments = segments
    mod.limit_method = 'ANGLE'
    mod.angle_limit = math.radians(30)
    apply_modifier(obj, mod)


def shade_smooth(obj, angle=40):
    mesh = obj.data
    for p in mesh.polygons:
        p.use_smooth = True
    mod = obj.modifiers.new("EdgeSplit", 'EDGE_SPLIT')
    mod.split_angle = math.radians(angle)
    apply_modifier(obj, mod)


def export(obj, filename):
    select_only([obj])
    path = os.path.join(OUT, filename)
    bpy.ops.wm.obj_export(
        filepath=path,
        export_selected_objects=True,
        apply_modifiers=True,
        export_uv=True,
        export_normals=True,
        export_materials=False,
        forward_axis='Y',
        up_axis='Z',
        export_triangulated_mesh=False,
    )
    size = os.path.getsize(path)
    print(f"[blender] {filename:<12} {len(obj.data.vertices):5d} verts  {size/1024:8.1f} KB")


# ---------------------------------------------------------------------------
def make_disk():
    """带孔玉盘：环面压扁，外径 1，内孔约 0.45，厚度约 0.2。"""
    reset_scene()
    bpy.ops.mesh.primitive_torus_add(
        major_radius=0.72, minor_radius=0.20,
        major_segments=64, minor_segments=20,
        location=(0, 0, 0),
    )
    obj = bpy.context.object
    obj.name = "Disk"
    obj.scale = (1.0, 1.0, 0.55)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    # 顶面稍削平，便于放置玉盘
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(obj.data)
    for v in bm.verts:
        if v.co.z > 0.075:
            v.co.z = 0.075
        elif v.co.z < -0.075:
            v.co.z = -0.075
    bmesh.update_edit_mesh(obj.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    add_bevel(obj, width=0.012, segments=2)
    shade_smooth(obj, 45)
    export(obj, "disk.obj")


def make_altar():
    """三层供桌：底座圆柱、桌面长方体、四角小柱。"""
    reset_scene()
    parts = []
    bpy.ops.mesh.primitive_cylinder_add(vertices=64, radius=1.55, depth=0.22, location=(0, 0, 0.11))
    parts.append(bpy.context.object)

    bpy.ops.mesh.primitive_cylinder_add(vertices=48, radius=1.15, depth=0.24, location=(0, 0, 0.33))
    parts.append(bpy.context.object)

    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.62))
    top = bpy.context.object
    top.scale = (3.8, 2.2, 0.36)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    parts.append(top)

    for sx in (-1, 1):
        for sy in (-1, 1):
            bpy.ops.mesh.primitive_cylinder_add(
                vertices=20, radius=0.10, depth=0.55,
                location=(sx * 1.65, sy * 0.88, 0.30))
            parts.append(bpy.context.object)
            bpy.ops.mesh.primitive_uv_sphere_add(
                segments=20, ring_count=12, radius=0.13,
                location=(sx * 1.65, sy * 0.88, 0.60))
            parts.append(bpy.context.object)

    # 桌面边缘线脚
    bpy.ops.mesh.primitive_cube_add(size=1, location=(0, 0, 0.83))
    rim = bpy.context.object
    rim.scale = (4.0, 2.4, 0.05)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    parts.append(rim)

    obj = join(parts, "Altar")
    add_bevel(obj, width=0.025, segments=2)
    shade_smooth(obj, 35)
    export(obj, "altar.obj")


def make_gate():
    """星门：两根方柱 + 半圆拱 + 基座。"""
    reset_scene()
    parts = []

    # 半圆拱：整环后删掉下半部分
    bpy.ops.mesh.primitive_torus_add(
        major_radius=1.75, minor_radius=0.17,
        major_segments=72, minor_segments=16,
        location=(0, 0, 1.9), rotation=(math.radians(90), 0, 0))
    arch = bpy.context.object
    bpy.ops.object.mode_set(mode='EDIT')
    bm = bmesh.from_edit_mesh(arch.data)
    doomed = [v for v in bm.verts if v.co.y < -0.01]
    bmesh.ops.delete(bm, geom=doomed, context='VERTS')
    bmesh.update_edit_mesh(arch.data)
    bpy.ops.object.mode_set(mode='OBJECT')
    parts.append(arch)

    for sx in (-1, 1):
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=24, radius=0.20, depth=1.9,
            location=(sx * 1.75, 0, 0.95))
        parts.append(bpy.context.object)
        bpy.ops.mesh.primitive_cube_add(size=1, location=(sx * 1.75, 0, 0.18))
        base = bpy.context.object
        base.scale = (0.62, 0.62, 0.36)
        bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
        parts.append(base)
        # 柱头
        bpy.ops.mesh.primitive_cylinder_add(
            vertices=24, radius=0.30, depth=0.14,
            location=(sx * 1.75, 0, 1.85))
        parts.append(bpy.context.object)

    obj = join(parts, "Gate")
    add_bevel(obj, width=0.02, segments=2)
    shade_smooth(obj, 40)
    export(obj, "gate.obj")


def make_relic():
    """宝珠：二十面体压扁 + 平滑。"""
    reset_scene()
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=0.5, location=(0, 0, 0))
    obj = bpy.context.object
    obj.name = "Relic"
    obj.scale = (1.0, 1.0, 1.35)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    shade_smooth(obj, 60)
    export(obj, "relic.obj")


if __name__ == "__main__":
    make_disk()
    make_altar()
    make_gate()
    make_relic()
    print(f"[blender] done -> {OUT}")
