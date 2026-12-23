"""
mesh_lib.py —— 图形学与虚拟现实课程实验：球面 / 圆柱面离散化与 OBJ 网格读写
================================================================================

本模块完成实验任务 1 与任务 2：

* ``sphere_mesh(m, n)`` : 将单位球面（半径 1，球心原点）沿经度 m 等分、纬度 n 等分，
  生成三角/四边形网格并写成 OBJ 文件，文件名形如 ``sphere30x20.obj``。
* ``cylindar_mesh(segments, height_segments)`` : 将圆柱面（高 1、底面半径 1）离散成
  侧面四边形 + 上下底面三角形，写成 OBJ 文件。
* ``read_mesh(obj_name)`` : 读取 OBJ 文件，返回包含顶点 / 法向 / 纹理坐标 / 面片
  的 :class:`Mesh` 对象，供后面的 GLUT 渲染程序使用。

参数曲面约定（与实验指导书一致）
--------------------------------
球面采用球坐标参数化::

    x = sin(φ)·cos(θ)
    y = sin(φ)·sin(θ)
    z = cos(φ)
    θ ∈ [0, 2π)   （经度，m 等分，m 条经线）
    φ ∈ [0, π]    （纬度，n 等分，n-1 条纬线）

* 经线 θ = θ_i = 2πi/m, i = 0..m-1，每条经线都是半圆；
* 纬线 φ = φ_j = jπ/n, j = 1..n-1，每条纬线都是整圆；
* 北极 P1 = (0,0,1)、南极 P2 = (0,0,-1) 为奇异点，需专门处理；
* 南北极连线称为地轴。

坐标轴：本模块生成的 OBJ 保持数学上的 **Z 轴向上**（与公式一致）。Unity 使用 Y 轴
向上，工程中在载入后统一绕 X 轴旋转 -90°（见 Unity 工程 ``MeshLibrary.cs``）。

OBJ 文件格式说明见 ``docs/obj_format.md``。
"""

from __future__ import annotations

import math
import os
from dataclasses import dataclass, field
from typing import Iterable, List, Optional, Sequence, Tuple

import numpy as np


# ---------------------------------------------------------------------------
# 数据结构
# ---------------------------------------------------------------------------
@dataclass
class Mesh:
    """与渲染无关的三角形/多边形网格容器。

    Attributes
    ----------
    positions : (V, 3) float64       顶点坐标
    normals   : (V, 3) float64       顶点法向（可能与 positions 数量一致）
    texcoords : (T, 2) float64       纹理坐标
    faces     : list[tuple[int,...]] 面片，元素为顶点索引（0 基），可为三角形或四边形
    face_uvs  : list[tuple[int,...]] 与 faces 对应的纹理坐标索引（可为空）
    face_normals : list[tuple[int,...]] 与 faces 对应的法向索引（可为空）
    name      : str                  OBJ 中的对象名
    """

    positions: np.ndarray
    normals: np.ndarray = field(default_factory=lambda: np.zeros((0, 3)))
    texcoords: np.ndarray = field(default_factory=lambda: np.zeros((0, 2)))
    faces: List[Tuple[int, ...]] = field(default_factory=list)
    face_uvs: List[Tuple[int, ...]] = field(default_factory=list)
    face_normals: List[Tuple[int, ...]] = field(default_factory=list)
    name: str = "mesh"

    # -- 派生属性 ---------------------------------------------------------
    @property
    def vertex_count(self) -> int:
        return len(self.positions)

    @property
    def face_count(self) -> int:
        return len(self.faces)

    def triangles(self) -> List[Tuple[int, int, int]]:
        """把所有多边形面片三角化（扇形三角化），返回三角形索引列表。"""
        tris: List[Tuple[int, int, int]] = []
        for f in self.faces:
            for k in range(1, len(f) - 1):
                tris.append((f[0], f[k], f[k + 1]))
        return tris

    def triangle_array(self) -> np.ndarray:
        return np.asarray(self.triangles(), dtype=np.int64)

    def edges(self) -> set:
        """返回无向边集合（顶点索引对），用于统计欧拉示性数。"""
        es = set()
        for f in self.faces:
            for k in range(len(f)):
                a, b = f[k], f[(k + 1) % len(f)]
                es.add((a, b) if a < b else (b, a))
        return es

    def bounds(self) -> Tuple[np.ndarray, np.ndarray]:
        return self.positions.min(axis=0), self.positions.max(axis=0)

    def centered_unit(self) -> "Mesh":
        """把网格平移到包围盒中心并缩放到最长边为 1（用于统一显示）。"""
        lo, hi = self.bounds()
        m = self.clone()
        m.positions = (self.positions - (lo + hi) / 2.0) / max(hi - lo)
        return m

    def clone(self) -> "Mesh":
        return Mesh(
            positions=self.positions.copy(),
            normals=self.normals.copy(),
            texcoords=self.texcoords.copy(),
            faces=list(self.faces),
            face_uvs=list(self.face_uvs),
            face_normals=list(self.face_normals),
            name=self.name,
        )

    def stats(self) -> dict:
        v = self.vertex_count
        f = self.face_count
        tris = len(self.triangles())
        e = len(self.edges())
        return {
            "name": self.name,
            "vertices": v,
            "faces": f,
            "triangles": tris,
            "edges": e,
            "euler": v - e + f,
            "quads": sum(1 for x in self.faces if len(x) == 4),
            "tris_faces": sum(1 for x in self.faces if len(x) == 3),
        }


# ---------------------------------------------------------------------------
# OBJ 写出
# ---------------------------------------------------------------------------
def _fmt(x: float) -> str:
    """紧凑且稳定的浮点格式，避免 -0.0 与过长小数。"""
    if abs(x) < 1e-12:
        x = 0.0
    return f"{x:.7f}".rstrip("0").rstrip(".")


def write_obj(
    path: str,
    mesh: Mesh,
    header: Optional[Sequence[str]] = None,
    write_uv: bool = True,
    write_normals: bool = True,
) -> str:
    """把 :class:`Mesh` 写成 Wavefront OBJ 文件，返回绝对路径。

    写出 ``v`` / ``vt`` / ``vn`` / ``f v/vt/vn``，面片可为三角形或四边形。
    索引从 1 开始，逆时针为正面。
    """
    path = os.path.abspath(path)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    has_uv = (
        write_uv
        and len(mesh.texcoords) > 0
        and len(mesh.face_uvs) == len(mesh.faces)
        and all(len(u) == len(f) for u, f in zip(mesh.face_uvs, mesh.faces))
    )
    has_n = (
        write_normals
        and len(mesh.normals) > 0
        and len(mesh.face_normals) == len(mesh.faces)
        and all(len(n) == len(f) for n, f in zip(mesh.face_normals, mesh.faces))
    )

    with open(path, "w", encoding="utf-8", newline="\n") as fp:
        if header:
            for line in header:
                fp.write(f"# {line}\n")
        fp.write(f"o {mesh.name}\n")
        fp.write(f"# vertices: {mesh.vertex_count}, faces: {mesh.face_count}\n")

        for p in mesh.positions:
            fp.write(f"v {_fmt(p[0])} {_fmt(p[1])} {_fmt(p[2])}\n")
        if has_uv:
            for t in mesh.texcoords:
                fp.write(f"vt {_fmt(t[0])} {_fmt(t[1])}\n")
        if has_n:
            for n in mesh.normals:
                fp.write(f"vn {_fmt(n[0])} {_fmt(n[1])} {_fmt(n[2])}\n")

        for idx, f in enumerate(mesh.faces):
            parts = []
            for k, vi in enumerate(f):
                v_i = vi + 1
                if has_uv and has_n:
                    parts.append(f"{v_i}/{mesh.face_uvs[idx][k] + 1}/{mesh.face_normals[idx][k] + 1}")
                elif has_uv:
                    parts.append(f"{v_i}/{mesh.face_uvs[idx][k] + 1}")
                elif has_n:
                    parts.append(f"{v_i}//{mesh.face_normals[idx][k] + 1}")
                else:
                    parts.append(str(v_i))
            fp.write("f " + " ".join(parts) + "\n")
    return path


# ---------------------------------------------------------------------------
# 球面
# ---------------------------------------------------------------------------
def sphere_mesh(m: int, n: int, out_dir: str = ".", return_mesh: bool = False):
    """离散单位球面并输出 ``sphere{m}x{n}.obj``。

    离散方式
    --------
    * 经线 m 条：θ_i = 2πi/m，i = 0..m-1；为纹理接缝在 θ=2π 处复制一列顶点；
    * 纬线 n-1 条：φ_j = jπ/n，j = 1..n-1，形成 n-1 个纬线圈；
    * 除南北极外，相邻经线与纬线交点构成 (m×(n-1)) 个四边形；
    * 北极 / 南极分别与第一 / 最后一圈纬线构成三角形扇（每瓣一个三角形）；
    * 极点是奇异点：为避免纹理与法向在极点被“拉扯”，按经度复制 m+1 个极点顶点。

    顶点数 = (m+1)(n-1) + 2(m+1)；面数 = m(n-2) 个四边形 + 2m 个三角形。

    Parameters
    ----------
    m : 经度划分数（经线条数），>= 3
    n : 纬度划分数，>= 2
    out_dir : 输出目录
    return_mesh : 为 True 时同时返回 (path, Mesh)

    Returns
    -------
    str 或 (str, Mesh)
    """
    m = int(m)
    n = int(n)
    if m < 3:
        raise ValueError("m（经度份数）至少为 3")
    if n < 2:
        raise ValueError("n（纬度份数）至少为 2")

    cols = m + 1                       # 含接缝的顶点列数
    rings = n - 1                      # 纬线圈数
    ring_start = 0
    north_start = rings * cols
    south_start = north_start + cols
    vcount = south_start + cols

    positions = np.zeros((vcount, 3), dtype=np.float64)
    normals = np.zeros((vcount, 3), dtype=np.float64)
    texcoords = np.zeros((vcount, 2), dtype=np.float64)

    # --- 纬线圈顶点 -----------------------------------------------------
    for j in range(1, n):
        phi = j * math.pi / n
        sp, cp = math.sin(phi), math.cos(phi)
        base = ring_start + (j - 1) * cols
        for i in range(cols):
            theta = 2.0 * math.pi * i / m
            idx = base + i
            positions[idx] = (sp * math.cos(theta), sp * math.sin(theta), cp)
            normals[idx] = positions[idx]        # 单位球面：法向 = 位置
            texcoords[idx] = (i / m, 1.0 - j / n)

    # --- 北极 / 南极 -----------------------------------------------------
    for i in range(cols):
        u = i / m
        positions[north_start + i] = (0.0, 0.0, 1.0)
        normals[north_start + i] = (0.0, 0.0, 1.0)
        texcoords[north_start + i] = (u, 1.0)

        positions[south_start + i] = (0.0, 0.0, -1.0)
        normals[south_start + i] = (0.0, 0.0, -1.0)
        texcoords[south_start + i] = (u, 0.0)

    faces: List[Tuple[int, ...]] = []
    face_uvs: List[Tuple[int, ...]] = []
    face_normals: List[Tuple[int, ...]] = []

    # --- 中间四边形带（自北向南） ----------------------------------------
    for j in range(1, n - 1):
        upper = ring_start + (j - 1) * cols
        lower = ring_start + j * cols
        for i in range(m):
            f = (upper + i, lower + i, lower + i + 1, upper + i + 1)
            faces.append(f)
            face_uvs.append(f)
            face_normals.append(f)

    # --- 北极三角形扇：逆时针 (北极, 上圈 i, 上圈 i+1) -------------------
    first = ring_start
    for i in range(m):
        f = (north_start + i, first + i, first + i + 1)
        faces.append(f)
        face_uvs.append(f)
        face_normals.append(f)

    # --- 南极三角形扇：逆时针 (南极, 下圈 i+1, 下圈 i) -------------------
    last = ring_start + (rings - 1) * cols
    for i in range(m):
        f = (south_start + i, last + i + 1, last + i)
        faces.append(f)
        face_uvs.append(f)
        face_normals.append(f)

    mesh = Mesh(
        positions=positions,
        normals=normals,
        texcoords=texcoords,
        faces=faces,
        face_uvs=face_uvs,
        face_normals=face_normals,
        name="sphere",
    )

    path = os.path.join(out_dir, f"sphere{m}x{n}.obj")
    write_obj(
        path,
        mesh,
        header=[
            f"sphere{m}x{n}.obj - unit sphere (r=1, center=origin), generated by mesh_lib.sphere_mesh",
            "x = sin(phi)cos(theta), y = sin(phi)sin(theta), z = cos(phi)",
            f"theta: {m} divisions, phi: {n} divisions, Z-up",
        ],
    )
    return (path, mesh) if return_mesh else path


def sphere_grid(m: int, n: int) -> np.ndarray:
    """返回球面网格的“逻辑”顶点坐标数组（不含接缝/极点复制），形状 (n+1, m+1, 3)。

    第 0 行与第 n 行分别是北极与南极（整行坐标相同），第 m 列是第 0 列的接缝复制。
    该函数用于教学演示、统计与单元测试。
    """
    grid = np.zeros((n + 1, m + 1, 3), dtype=np.float64)
    for j in range(n + 1):
        phi = j * math.pi / n
        sp, cp = math.sin(phi), math.cos(phi)
        for i in range(m + 1):
            theta = 2.0 * math.pi * i / m
            grid[j, i] = (sp * math.cos(theta), sp * math.sin(theta), cp)
    return grid


# ---------------------------------------------------------------------------
# 圆柱面
# ---------------------------------------------------------------------------
def cylindar_mesh(
    segments: int = 32,
    height_segments: int = 1,
    radius: float = 1.0,
    height: float = 1.0,
    out_dir: str = ".",
    return_mesh: bool = False,
):
    """离散圆柱面（半径 radius、高 height，底面在 z=0，轴向 +Z），输出 OBJ。

    侧面：沿圆周 ``segments`` 等分、沿高度 ``height_segments`` 等分，得到若干四边形；
    上下底面：各用一个圆心顶点 + 三角形扇封口。
    纹理坐标：侧面 u 为圆周方向、v 为高度方向；底面/顶面采用平面投影。

    文件名：``cylinder{segments}x{height_segments}.obj``。

    注意：函数名 ``cylindar_mesh`` 沿用实验指导书中的拼写；同时提供别名
    :func:`cylinder_mesh`。
    """
    segments = int(segments)
    height_segments = int(height_segments)
    if segments < 3:
        raise ValueError("segments 至少为 3")
    if height_segments < 1:
        raise ValueError("height_segments 至少为 1")

    n_side = (height_segments + 1) * (segments + 1)   # 含接缝
    bottom_center = n_side
    top_center = bottom_center + 1
    vcount = top_center + 1

    positions = np.zeros((vcount, 3), dtype=np.float64)
    normals = np.zeros((vcount, 3), dtype=np.float64)
    texcoords = np.zeros((vcount, 2), dtype=np.float64)

    for h in range(height_segments + 1):
        z = height * h / height_segments
        v = h / height_segments
        base = h * (segments + 1)
        for i in range(segments + 1):
            theta = 2.0 * math.pi * i / segments
            c, s = math.cos(theta), math.sin(theta)
            idx = base + i
            positions[idx] = (radius * c, radius * s, z)
            normals[idx] = (c, s, 0.0)
            texcoords[idx] = (i / segments, v)

    positions[bottom_center] = (0, 0, 0)
    normals[bottom_center] = (0, 0, -1)
    texcoords[bottom_center] = (0.5, 0.5)
    positions[top_center] = (0, 0, height)
    normals[top_center] = (0, 0, 1)
    texcoords[top_center] = (0.5, 0.5)

    faces: List[Tuple[int, ...]] = []
    face_uvs: List[Tuple[int, ...]] = []
    face_normals: List[Tuple[int, ...]] = []

    def add(f):
        faces.append(f)
        face_uvs.append(f)
        face_normals.append(f)

    # 侧面四边形（外法向）
    for h in range(height_segments):
        lower = h * (segments + 1)
        upper = (h + 1) * (segments + 1)
        for i in range(segments):
            add((lower + i, lower + i + 1, upper + i + 1, upper + i))

    # 上底：顶圈 + 圆心（法向 +Z，逆时针）
    top_ring = height_segments * (segments + 1)
    for i in range(segments):
        add((top_center, top_ring + i, top_ring + i + 1))

    # 下底：底圈 + 圆心（法向 -Z，顺时针）
    for i in range(segments):
        add((bottom_center, i + 1, i))

    mesh = Mesh(
        positions=positions,
        normals=normals,
        texcoords=texcoords,
        faces=faces,
        face_uvs=face_uvs,
        face_normals=face_normals,
        name="cylinder",
    )
    path = os.path.join(out_dir, f"cylinder{segments}x{height_segments}.obj")
    write_obj(
        path,
        mesh,
        header=[
            f"cylinder{segments}x{height_segments}.obj - radius {radius}, height {height}, base at z=0, Z-up",
            "generated by mesh_lib.cylindar_mesh",
        ],
    )
    return (path, mesh) if return_mesh else path


cylinder_mesh = cylindar_mesh       # 正确拼写别名


# ---------------------------------------------------------------------------
# OBJ 读取
# ---------------------------------------------------------------------------
def read_mesh(obj_name: str, triangulate: bool = False, center: bool = True, scale: float = 1.0) -> Mesh:
    """读取 OBJ 模型文件（任务 2 的核心函数）。

    支持格式
    --------
    * ``v x y z [w]``、``vt u [v] [w]``、``vn x y z``；
    * 面片 ``f`` 的四种索引写法：``v``、``v/vt``、``v//vn``、``v/vt/vn``；
    * 负索引（相对当前顶点数）、多边形面片（自动扇形三角化可选）；
    * ``o`` / ``g`` / ``s`` / ``usemtl`` / ``mtllib`` / ``#`` 注释等行均安全跳过。

    Parameters
    ----------
    obj_name : OBJ 文件路径
    triangulate : 为 True 时把所有面片扇形三角化为三角形
    center : 为 True 时把模型平移到包围盒中心（便于渲染时统一观察）
    scale : 读入后统一缩放系数

    Returns
    -------
    Mesh
    """
    path = os.path.abspath(obj_name)
    if not os.path.isfile(path):
        raise FileNotFoundError(f"找不到 OBJ 文件: {path}")

    v: List[List[float]] = []
    vt: List[List[float]] = []
    vn: List[List[float]] = []
    faces: List[Tuple[int, ...]] = []
    fuv: List[Tuple[int, ...]] = []
    fn: List[Tuple[int, ...]] = []
    name = os.path.splitext(os.path.basename(path))[0]

    with open(path, "r", encoding="utf-8", errors="replace") as fp:
        for raw in fp:
            line = raw.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split()
            tag = parts[0]
            if tag == "v" and len(parts) >= 4:
                v.append([float(parts[1]), float(parts[2]), float(parts[3])])
            elif tag == "vt" and len(parts) >= 3:
                u = float(parts[1])
                vv = float(parts[2]) if len(parts) > 2 else 0.0
                vt.append([u, vv])
            elif tag == "vn" and len(parts) >= 4:
                vn.append([float(parts[1]), float(parts[2]), float(parts[3])])
            elif tag == "f" and len(parts) >= 4:
                fv: List[int] = []
                ft: List[int] = []
                fnn: List[int] = []
                ok = True
                for token in parts[1:]:
                    comps = token.split("/")
                    try:
                        vi = int(comps[0])
                        vi = vi - 1 if vi > 0 else len(v) + vi
                        fv.append(vi)
                        if len(comps) > 1 and comps[1]:
                            ti = int(comps[1])
                            ft.append(ti - 1 if ti > 0 else len(vt) + ti)
                        if len(comps) > 2 and comps[2]:
                            ni = int(comps[2])
                            fnn.append(ni - 1 if ni > 0 else len(vn) + ni)
                    except (ValueError, IndexError):
                        ok = False
                        break
                if not ok or len(fv) < 3:
                    continue
                faces.append(tuple(fv))
                # 始终保持 face_uvs / face_normals 与 faces 一一对应：
                # 缺失信息用空元组占位，渲染器据此判断该模型是否带 UV/法向。
                fuv.append(tuple(ft) if len(ft) == len(fv) else ())
                fn.append(tuple(fnn) if len(fnn) == len(fv) else ())
            elif tag in ("o", "g"):
                if tag == "o" and len(parts) > 1:
                    name = " ".join(parts[1:])

    if not v:
        raise ValueError(f"OBJ 文件中没有顶点数据: {path}")

    positions = np.asarray(v, dtype=np.float64)
    normals = np.asarray(vn, dtype=np.float64) if vn else np.zeros((0, 3))
    texcoords = np.asarray(vt, dtype=np.float64) if vt else np.zeros((0, 2))

    if not fuv:
        fuv = []
    if not fn:
        fn = []

    if triangulate:
        new_faces: List[Tuple[int, ...]] = []
        new_uv: List[Tuple[int, ...]] = []
        new_n: List[Tuple[int, ...]] = []
        for i, f in enumerate(faces):
            for k in range(1, len(f) - 1):
                new_faces.append((f[0], f[k], f[k + 1]))
                if i < len(fuv):
                    t = fuv[i]
                    new_uv.append((t[0], t[k], t[k + 1]))
                if i < len(fn):
                    nn = fn[i]
                    new_n.append((nn[0], nn[k], nn[k + 1]))
        faces, fuv, fn = new_faces, new_uv, new_n

    if scale != 1.0:
        positions = positions * float(scale)
    if center:
        lo, hi = positions.min(axis=0), positions.max(axis=0)
        positions = positions - (lo + hi) / 2.0

    return Mesh(
        positions=positions,
        normals=normals,
        texcoords=texcoords,
        faces=faces,
        face_uvs=fuv,
        face_normals=fn,
        name=name,
    )


# ---------------------------------------------------------------------------
# 几何辅助
# ---------------------------------------------------------------------------
def face_normals(mesh: Mesh) -> np.ndarray:
    """计算每个面片的单位法向（Newell 方法，支持非平面四边形）。"""
    out = np.zeros((len(mesh.faces), 3), dtype=np.float64)
    P = mesh.positions
    for i, f in enumerate(mesh.faces):
        n = np.zeros(3)
        for k in range(len(f)):
            a = P[f[k]]
            b = P[f[(k + 1) % len(f)]]
            n += np.array([(a[1] - b[1]) * (a[2] + b[2]),
                           (a[2] - b[2]) * (a[0] + b[0]),
                           (a[0] - b[0]) * (a[1] + b[1])])
        ln = np.linalg.norm(n)
        out[i] = n / ln if ln > 1e-12 else (0, 0, 1)
    return out


def vertex_normals(mesh: Mesh) -> np.ndarray:
    """按面积加权平均面法向，得到平滑的顶点法向。"""
    P = mesh.positions
    fn = face_normals(mesh)
    vn = np.zeros_like(P)
    for i, f in enumerate(mesh.faces):
        n = fn[i]
        for k in range(len(f)):
            vn[f[k]] += n
    ln = np.linalg.norm(vn, axis=1, keepdims=True)
    ln[ln < 1e-12] = 1.0
    return vn / ln


def signed_volume(mesh: Mesh) -> float:
    """由散度定理计算封闭网格的有向体积；正值表示面片朝外（逆时针）。"""
    P = mesh.positions
    vol = 0.0
    for a, b, c in mesh.triangles():
        vol += np.dot(P[a], np.cross(P[b], P[c])) / 6.0
    return float(vol)


def check_closed(mesh: Mesh) -> Tuple[bool, List[Tuple[int, int]]]:
    """检查网格是否封闭：每条无向边应恰好被两个面共享。

    返回 (是否封闭, 边界边列表)。注意极点/接缝处顶点被复制，需先按坐标焊接，
    因此这里先用 :func:`weld` 处理。
    """
    welded = weld(mesh)
    counts = {}
    for f in welded.faces:
        for k in range(len(f)):
            a, b = f[k], f[(k + 1) % len(f)]
            key = (a, b) if a < b else (b, a)
            counts[key] = counts.get(key, 0) + 1
    bad = [e for e, c in counts.items() if c != 2]
    return len(bad) == 0, bad


def weld(mesh: Mesh, tol: float = 1e-7) -> Mesh:
    """按坐标合并重复顶点（用于拓扑检查与统计）。"""
    mapping = {}
    new_pos: List[np.ndarray] = []
    index = []
    for p in mesh.positions:
        key = (round(p[0] / tol), round(p[1] / tol), round(p[2] / tol))
        if key not in mapping:
            mapping[key] = len(new_pos)
            new_pos.append(p)
        index.append(mapping[key])
    faces = [tuple(index[i] for i in f) for f in mesh.faces]
    # 去除退化面
    faces = [f for f in faces if len(set(f)) == len(f)]
    return Mesh(positions=np.asarray(new_pos, dtype=np.float64), faces=faces, name=mesh.name)


def load_texture(path: str) -> np.ndarray:
    """读取图片为 RGB numpy 数组（供渲染器上传纹理使用）。"""
    from PIL import Image

    img = Image.open(path).convert("RGB")
    return np.asarray(img, dtype=np.uint8)
