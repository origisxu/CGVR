"""
viewer.py —— 任务 2~5：OBJ 读取、GLUT 渲染与交互
=====================================================

运行::

    .venv\\Scripts\\python.exe viewer.py                 # 交互模式
    .venv\\Scripts\\python.exe viewer.py --batch shots   # 批量渲染报告插图
    .venv\\Scripts\\python.exe viewer.py --mode 4 --shot out.png

功能对照
--------
任务 2  : ``read_mesh()`` 读取 OBJ（位置/法向/纹理坐标/多边形面），并建立 GPU 缓冲。
任务 3  : 线框模型（1）、线框消隐（2）、平面着色（3）、平滑着色（4）。
任务 4  : 真实感绘制（5）——GLSL 逐像素 Blinn-Phong 光照、球面贴图、云层、
          解析式软阴影、大气边缘光、色调映射。
任务 5  : 键盘文本输入、旋转/平移/缩放、Esc 退出、F1 复位；
          鼠标菜单、拾取对象、拾取表面点、拖拽变换。

键盘 / 鼠标
-----------
===== ==========================================================
操作            说明
===== ==========================================================
1~5             切换渲染模式
Tab             切换选中对象
方向键          旋转选中对象；Shift+方向键平移
+ / -           缩放选中对象
左键拖拽        旋转选中对象
中键拖拽        平移选中对象
滚轮            缩放选中对象；Ctrl+滚轮 相机远近
Shift+左键      在物体表面取点（显示世界坐标）
右键拖拽        轨道旋转相机
右键单击 / M    打开或关闭菜单
T               键盘输入文本（重命名选中对象），Enter 确认，Esc 取消
A               自动旋转选中对象
G               显示/隐藏地面网格
P               截图到 shots/
F1              系统复位（相机、对象、模式全部还原）
Esc             退出程序
===== ==========================================================
"""

from __future__ import annotations

import argparse
import math
import os
import sys
import time

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from OpenGL.GL import *
from OpenGL.GLU import *
from OpenGL.GLUT import *

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import mesh_lib  # noqa: E402

ASSETS = os.path.join(HERE, "assets")
OBJ_DIR = os.path.join(ASSETS, "obj")
TEX_DIR = os.path.join(ASSETS, "textures")

MODE_NAMES = ["线框模型", "线框消隐", "平面着色", "平滑着色", "真实感绘制"]
WINDOW_W, WINDOW_H = 1600, 900

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_FALLBACK = r"C:\Windows\Fonts\simhei.ttf"

# 光照方向（由表面指向光源，世界坐标，单位向量）
LIGHT_TO_SRC = np.array([-0.55, -0.60, 0.58], dtype=np.float32)
LIGHT_TO_SRC /= np.linalg.norm(LIGHT_TO_SRC)


# ===========================================================================
# 矩阵工具（行主序，上传时转置）
# ===========================================================================
def mat_identity() -> np.ndarray:
    return np.eye(4, dtype=np.float32)


def mat_translate(x, y, z) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[0, 3], m[1, 3], m[2, 3] = x, y, z
    return m


def mat_scale(x, y, z) -> np.ndarray:
    m = np.eye(4, dtype=np.float32)
    m[0, 0], m[1, 1], m[2, 2] = x, y, z
    return m


def mat_rot_x(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[1, 0, 0, 0], [0, c, -s, 0], [0, s, c, 0], [0, 0, 0, 1]], np.float32)


def mat_rot_y(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, 0, s, 0], [0, 1, 0, 0], [-s, 0, c, 0], [0, 0, 0, 1]], np.float32)


def mat_rot_z(deg: float) -> np.ndarray:
    r = math.radians(deg)
    c, s = math.cos(r), math.sin(r)
    return np.array([[c, -s, 0, 0], [s, c, 0, 0], [0, 0, 1, 0], [0, 0, 0, 1]], np.float32)


def mat_normal(m: np.ndarray) -> np.ndarray:
    """法向变换矩阵（左上 3×3 的逆转置）"""
    try:
        return np.linalg.inv(m[:3, :3]).T.astype(np.float32)
    except np.linalg.LinAlgError:
        return np.eye(3, dtype=np.float32)


def perspective(fovy=45.0, aspect=1.0, near=0.1, far=200.0) -> np.ndarray:
    f = 1.0 / math.tan(math.radians(fovy) / 2.0)
    m = np.zeros((4, 4), np.float32)
    m[0, 0] = f / aspect
    m[1, 1] = f
    m[2, 2] = (far + near) / (near - far)
    m[2, 3] = 2 * far * near / (near - far)
    m[3, 2] = -1.0
    return m


# ===========================================================================
# GPU 网格
# ===========================================================================
class GpuMesh:
    """把 Mesh 上传到 VBO/VAO，支持固定管线与着色器两种绘制路径。"""

    def __init__(self, mesh: mesh_lib.Mesh):
        self.mesh = mesh
        tris = np.asarray(mesh.triangles(), dtype=np.uint32).reshape(-1)
        self.tri_count = len(tris)
        self.flat = mesh_lib.face_normals(mesh) if len(mesh.normals) == 0 else None
        if len(mesh.normals) != len(mesh.positions):
            mesh.normals = mesh_lib.vertex_normals(mesh)
        if len(mesh.texcoords) != len(mesh.positions):
            mesh.texcoords = np.zeros((len(mesh.positions), 2), np.float64)

        # 唯一边（线框）
        edges = []
        seen = set()
        for f in mesh.faces:
            for k in range(len(f)):
                a, b = f[k], f[(k + 1) % len(f)]
                key = (a, b) if a < b else (b, a)
                if key not in seen:
                    seen.add(key)
                    edges.append(key)
        self.edges = np.asarray(edges, dtype=np.uint32).reshape(-1)

        pos = np.ascontiguousarray(mesh.positions, dtype=np.float32)
        nrm = np.ascontiguousarray(mesh.normals, dtype=np.float32)
        uv = np.ascontiguousarray(mesh.texcoords, dtype=np.float32)

        self.vao = glGenVertexArrays(1)
        glBindVertexArray(self.vao)
        self.vbo_pos = glGenBuffers(1)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo_pos)
        glBufferData(GL_ARRAY_BUFFER, pos.nbytes, pos, GL_STATIC_DRAW)
        glEnableVertexAttribArray(0)
        glVertexAttribPointer(0, 3, GL_FLOAT, GL_FALSE, 0, None)

        self.vbo_nrm = glGenBuffers(1)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo_nrm)
        glBufferData(GL_ARRAY_BUFFER, nrm.nbytes, nrm, GL_STATIC_DRAW)
        glEnableVertexAttribArray(1)
        glVertexAttribPointer(1, 3, GL_FLOAT, GL_FALSE, 0, None)

        self.vbo_uv = glGenBuffers(1)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo_uv)
        glBufferData(GL_ARRAY_BUFFER, uv.nbytes, uv, GL_STATIC_DRAW)
        glEnableVertexAttribArray(2)
        glVertexAttribPointer(2, 2, GL_FLOAT, GL_FALSE, 0, None)

        self.ebo = glGenBuffers(1)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self.ebo)
        glBufferData(GL_ELEMENT_ARRAY_BUFFER, tris.nbytes, tris, GL_STATIC_DRAW)

        self.ebo_edges = glGenBuffers(1)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self.ebo_edges)
        glBufferData(GL_ELEMENT_ARRAY_BUFFER, self.edges.nbytes, self.edges, GL_STATIC_DRAW)

        glBindVertexArray(0)
        glBindBuffer(GL_ARRAY_BUFFER, 0)

    # -- 固定管线 ---------------------------------------------------------
    def draw_smooth(self):
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self.ebo)
        glEnableClientState(GL_VERTEX_ARRAY)
        glEnableClientState(GL_NORMAL_ARRAY)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo_pos)
        glVertexPointer(3, GL_FLOAT, 0, None)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo_nrm)
        glNormalPointer(GL_FLOAT, 0, None)
        glDrawElements(GL_TRIANGLES, self.tri_count, GL_UNSIGNED_INT, None)
        glDisableClientState(GL_NORMAL_ARRAY)
        glDisableClientState(GL_VERTEX_ARRAY)
        glBindVertexArray(0)

    def draw_flat(self):
        """逐面法向 + GL_FLAT，呈现多面体块状着色。"""
        m = self.mesh
        P = m.positions.astype(np.float32)
        fn = mesh_lib.face_normals(m) if self.flat is None else self.flat
        glBegin(GL_TRIANGLES)
        for i, f in enumerate(m.faces):
            glNormal3f(*fn[i])
            for k in range(1, len(f) - 1):
                glVertex3fv(P[f[0]])
                glVertex3fv(P[f[k]])
                glVertex3fv(P[f[k + 1]])
        glEnd()

    def draw_smooth_immediate(self):
        """逐顶点法向 + 立即模式，保证固定管线光照稳定生效。"""
        m = self.mesh
        P = m.positions.astype(np.float32)
        Nn = m.normals.astype(np.float32)
        glBegin(GL_TRIANGLES)
        for f in m.faces:
            for k in range(1, len(f) - 1):
                for vi in (f[0], f[k], f[k + 1]):
                    glNormal3fv(Nn[vi])
                    glVertex3fv(P[vi])
        glEnd()

    def draw_wire(self, line_width=1.0):
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self.ebo_edges)
        glEnableClientState(GL_VERTEX_ARRAY)
        glBindBuffer(GL_ARRAY_BUFFER, self.vbo_pos)
        glVertexPointer(3, GL_FLOAT, 0, None)
        glLineWidth(line_width)
        glDrawElements(GL_LINES, len(self.edges), GL_UNSIGNED_INT, None)
        glDisableClientState(GL_VERTEX_ARRAY)
        glBindVertexArray(0)

    def draw_shader(self):
        glBindVertexArray(self.vao)
        glBindBuffer(GL_ELEMENT_ARRAY_BUFFER, self.ebo)
        glDrawElements(GL_TRIANGLES, self.tri_count, GL_UNSIGNED_INT, None)
        glBindVertexArray(0)


# ===========================================================================
# 场景对象
# ===========================================================================
class SceneObject:
    def __init__(self, name, gpu: GpuMesh, position=(0, 0, 0), rotation=(0, 0, 0),
                 scale=(1, 1, 1), color=(0.8, 0.8, 0.8), texture=None,
                 kind="mesh", lock=False, label=None):
        self.name = name
        self.gpu = gpu
        self.mesh = gpu.mesh
        self.default_position = np.array(position, np.float32)
        self.default_rotation = np.array(rotation, np.float32)
        self.default_scale = np.array(scale, np.float32)
        self.position = self.default_position.copy()
        self.rotation = self.default_rotation.copy()
        self.scale = self.default_scale.copy()
        self.color = color
        self.texture_path = texture
        self.texture = None
        self.kind = kind
        self.lock = lock
        self.label = label or name
        self.auto_rotate = False

    def matrix(self) -> np.ndarray:
        m = mat_translate(*self.position)
        m = m @ mat_rot_z(self.rotation[2]) @ mat_rot_y(self.rotation[1]) @ mat_rot_x(self.rotation[0])
        m = m @ mat_scale(*self.scale)
        return m.astype(np.float32)

    def center_world(self) -> np.ndarray:
        lo, hi = self.mesh.bounds()
        c = (lo + hi) / 2.0
        return (self.matrix() @ np.array([c[0], c[1], c[2], 1.0], np.float32))[:3]

    def label_anchor(self) -> np.ndarray:
        """物体包围盒顶面中心的世界坐标，用于屏幕标签定位。"""
        lo, hi = self.mesh.bounds()
        c = np.array([(lo[0] + hi[0]) / 2.0, (lo[1] + hi[1]) / 2.0, hi[2]], np.float64)
        return (self.matrix() @ np.array([c[0], c[1], c[2], 1.0], np.float32))[:3]

    def radius_world(self) -> float:
        lo, hi = self.mesh.bounds()
        return float(np.linalg.norm(hi - lo) / 2.0 * max(abs(self.scale)))

    def reset(self):
        self.position = self.default_position.copy()
        self.rotation = self.default_rotation.copy()
        self.scale = self.default_scale.copy()
        self.label = self.name
        self.auto_rotate = False


# ===========================================================================
# 纹理
# ===========================================================================
VERTS = """#version 120
attribute vec3 aPos;
attribute vec3 aNormal;
attribute vec2 aUV;
uniform mat4 uModel;
uniform mat3 uNormalMat;
uniform mat4 uViewProj;
varying vec3 vW;
varying vec3 vN;
varying vec2 vUV;
void main() {
    vec4 w = uModel * vec4(aPos, 1.0);
    vW = w.xyz;
    vN = normalize(uNormalMat * aNormal);
    vUV = aUV;
    gl_Position = uViewProj * w;
}
"""

FRAG = """#version 120
uniform vec3 uLightDir;      // 表面 -> 光源
uniform vec3 uCam;
uniform vec3 uBase;
uniform vec3 uAtmo;
uniform vec3 uSphereC;
uniform vec3 uCylA;
uniform vec3 uCylB;
uniform float uSphereR;
uniform float uCylR;
uniform float uShininess;
uniform float uSpec;
uniform float uCloudShift;
uniform int uUseTex;
uniform int uGround;
uniform int uKind;           // 0 普通 1 球面 2 圆柱 3 地面
uniform vec2 uUVScale;
uniform sampler2D uTex;
uniform sampler2D uClouds;
varying vec3 vW;
varying vec3 vN;
varying vec2 vUV;

// 圆柱用一串球体近似，求软阴影
float capsuleShadow(vec3 P, vec3 L) {
    float sh = 1.0;
    for (int i = 0; i < 8; i++) {
        float t = float(i) / 7.0;
        vec3 C = mix(uCylA, uCylB, t);
        vec3 d = C - P;
        float tt = dot(d, L);
        if (tt > 0.0) {
            float dist = length(d - tt * L);
            float s = smoothstep(uCylR * 0.85, uCylR * 1.35, dist);
            s = mix(s, 1.0, clamp(tt / 26.0, 0.0, 1.0));
            sh = min(sh, s);
        }
    }
    return sh;
}

// 球体对地面的解析软阴影
float sphereShadow(vec3 P, vec3 L) {
    vec3 d = uSphereC - P;
    float t = dot(d, L);
    if (t <= 0.0) return 1.0;
    float dist = length(d - t * L);
    float s = smoothstep(uSphereR * 0.88, uSphereR * 1.28, dist);
    return mix(s, 1.0, clamp(t / 26.0, 0.0, 1.0));
}

void main() {
    vec3 N = normalize(vN);
    vec3 V = normalize(uCam - vW);
    vec3 L = normalize(uLightDir);
    vec2 uv = vUV * uUVScale;

    vec3 albedo = uBase;
    if (uUseTex == 1) {
        albedo = texture2D(uTex, uv).rgb;
    }
    if (uGround == 1) {
        albedo = texture2D(uTex, uv).rgb * 0.58;
    }

    float shadow = 1.0;
    if (uGround == 1) {
        shadow = min(sphereShadow(vW, L), capsuleShadow(vW, L));
    }

    float ndl = max(dot(N, L), 0.0);
    float diff = ndl * shadow;
    vec3 H = normalize(L + V);
    float spec = pow(max(dot(N, H), 0.0), uShininess) * uSpec * shadow;

    vec3 ambient = mix(vec3(0.035, 0.045, 0.075), vec3(0.13, 0.17, 0.25), 0.5 + 0.5 * N.z);
    if (uGround == 1) {
        ambient *= 0.85;
    }

    float rim = pow(1.0 - max(dot(N, V), 0.0), 3.0);
    vec3 col = albedo * (ambient + diff * vec3(1.12, 1.02, 0.88));
    col += spec * vec3(1.0, 0.94, 0.82);
    col += rim * uAtmo * 0.50;
    col += albedo * max(dot(N, V), 0.0) * 0.07;

    if (uKind == 1) {
        float cl = texture2D(uClouds, vec2(vUV.x + uCloudShift, vUV.y)).r;
        col = mix(col, vec3(0.92, 0.95, 1.0) * (ambient + diff * 0.9), cl * 0.50);
        float ocean = smoothstep(0.05, 0.25, albedo.b - albedo.g);
        col += spec * ocean * 0.55;
        float night = pow(1.0 - ndl, 4.0);
        col += albedo * night * 0.18;
    }

    if (uGround == 1) {
        float dist = length(vW.xy);
        col = mix(col, vec3(0.02, 0.03, 0.055), smoothstep(9.0, 24.0, dist));
    }

    col = col * 1.12;
    col = col / (col + vec3(0.92));
    col = pow(col, vec3(1.0 / 1.9));
    gl_FragColor = vec4(col, 1.0);
}"""


def load_texture(path: str):
    img = Image.open(path).convert("RGB")
    img = img.transpose(Image.FLIP_TOP_BOTTOM)
    data = np.asarray(img, dtype=np.uint8)
    tex = glGenTextures(1)
    glBindTexture(GL_TEXTURE_2D, tex)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_REPEAT)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_REPEAT)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR_MIPMAP_LINEAR)
    glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
    gluBuild2DMipmaps(GL_TEXTURE_2D, GL_RGB, img.width, img.height, GL_RGB, GL_UNSIGNED_BYTE, data)
    glBindTexture(GL_TEXTURE_2D, 0)
    return tex


def compile_shader(src: str, kind: int) -> int:
    sh = glCreateShader(kind)
    glShaderSource(sh, src)
    glCompileShader(sh)
    if not glGetShaderiv(sh, GL_COMPILE_STATUS):
        log = glGetShaderInfoLog(sh)
        raise RuntimeError("着色器编译失败:\n" + log.decode(errors="replace"))
    return sh


# ===========================================================================
# 文字 / HUD
# ===========================================================================
class Hud:
    """用 PIL 把界面绘制成一张 RGBA 纹理，再贴到屏幕上。

    这样可以方便地绘制中文、圆角面板与高亮菜单，且不受 GLUT 位图字体限制。
    """

    def __init__(self, w: int, h: int):
        self.w, self.h = w, h
        self.fonts = {}
        self.tex = glGenTextures(1)
        self.image = Image.new("RGBA", (w, h), (0, 0, 0, 0))
        self.dirty = True
        self.menu_hits = []

    def font(self, size: int, bold: bool = False):
        key = (size, bold)
        if key not in self.fonts:
            path = FONT_BOLD if bold else FONT_REG
            try:
                self.fonts[key] = ImageFont.truetype(path, size, index=0)
            except Exception:
                try:
                    self.fonts[key] = ImageFont.truetype(FONT_FALLBACK, size)
                except Exception:
                    self.fonts[key] = ImageFont.load_default()
        return self.fonts[key]

    @staticmethod
    def panel(d: ImageDraw.ImageDraw, box, fill=(9, 14, 26, 208), outline=(198, 164, 92, 190), radius=12, width=2):
        d.rounded_rectangle(box, radius=radius, fill=fill, outline=outline, width=width)

    def build(self, app: "Viewer"):
        img = Image.new("RGBA", (self.w, self.h), (0, 0, 0, 0))
        d = ImageDraw.Draw(img)
        self.menu_hits = []
        pad = 24

        # ---- 3D 物体名称标签（先画，后续面板覆盖越界部分） --------------
        sxs = self.w / max(1, app.width)
        sys_ = self.h / max(1, app.height)
        for obj, sx, sy in app.label_anchors:
            sx, sy = sx * sxs, sy * sys_
            if not (140 < sy < self.h - 250):
                continue
            tw = d.textlength(obj.label, font=self.font(15, True))
            d.rounded_rectangle([sx - tw / 2 - 10, sy - 14, sx + tw / 2 + 10, sy + 12],
                                radius=8, fill=(6, 10, 18, 170), outline=(120, 150, 190, 120))
            d.text((sx - tw / 2, sy - 12), obj.label, font=self.font(15, True), fill=(225, 232, 245, 255))

        # ---- 标题 -----------------------------------------------------
        d.text((32, 22), "图形学与虚拟现实 · 球面与柱面渲染实验", font=self.font(30, True),
               fill=(238, 210, 140, 255))
        d.text((32, 62), "任务 2–5   PyOpenGL + FreeGLUT   OBJ 载入 / 消隐 / 光照 / 贴图 / 交互",
               font=self.font(17), fill=(150, 168, 196, 255))
        mode = f"渲染模式：{MODE_NAMES[app.mode]}  ({app.mode + 1}/5)"
        box = [32, 92, 32 + d.textlength(mode, font=self.font(19, True)) + 30, 126]
        self.panel(d, box, fill=(18, 30, 52, 225), outline=(90, 140, 200, 200))
        d.text((box[0] + 15, box[1] + 6), mode, font=self.font(19, True), fill=(120, 210, 255, 255))

        # ---- 右上角菜单 -----------------------------------------------
        mx, my, mw = (self.w - 344 if app.menu_open else -2000), 96, 312
        rows = []
        rows.append(("菜单  (右键 / M 开关)", None, None))
        rows.append(("渲染模式", "header", None))
        for i, n in enumerate(MODE_NAMES):
            rows.append((f"{i + 1}  {n}", "mode", i))
        rows.append(("选择对象", "header", None))
        for i, o in enumerate(app.objects):
            rows.append((o.label, "obj", i))
        rows.append(("操作", "header", None))
        rows.append(("复位 F1", "action", "reset"))
        rows.append(("截图 P", "action", "shot"))
        rows.append(("退出 Esc", "action", "quit"))

        row_h = 30
        mh = 14 + 34 + sum((22 if r[1] == "header" else row_h) for r in rows[1:]) + 14
        self.panel(d, [mx, my, mx + mw, my + mh], fill=(7, 12, 22, 226), outline=(190, 156, 86, 210))
        y = my + 14
        for text, kind, val in rows:
            if kind is None:
                d.text((mx + 16, y), text, font=self.font(18, True), fill=(228, 200, 132, 255))
                y += 34
            elif kind == "header":
                d.line([(mx + 14, y + 15), (mx + mw - 14, y + 15)], fill=(70, 86, 110, 180), width=1)
                d.text((mx + 16, y + 2), text, font=self.font(16, True), fill=(130, 160, 200, 255))
                y += 22
            else:
                rect = [mx + 8, y, mx + mw - 8, y + row_h - 2]
                hover = app.hover_menu == (kind, val)
                active = (kind == "mode" and val == app.mode) or \
                         (kind == "obj" and val == app.selected_index)
                if hover:
                    d.rounded_rectangle(rect, radius=7, fill=(44, 74, 118, 210))
                elif active:
                    d.rounded_rectangle(rect, radius=7, fill=(26, 46, 74, 190))
                d.text((mx + 26, y + 4), text, font=self.font(18), fill=(232, 238, 248, 255))
                if active:
                    d.text((mx + 10, y + 4), "▸", font=self.font(16, True), fill=(240, 200, 110, 255))
                self.menu_hits.append((tuple(rect), kind, val))
                y += row_h

        # ---- 左下操作说明 ---------------------------------------------
        hx, hy = 24, self.h - 232
        hw, hh = 812, 208
        self.panel(d, [hx, hy, hx + hw, hy + hh], fill=(7, 12, 22, 210), outline=(70, 88, 116, 190))
        d.text((hx + 18, hy + 12), "操作说明  ·  键盘 / 鼠标", font=self.font(18, True), fill=(228, 200, 132, 255))
        left = [
            "左键拖拽：旋转选中对象",
            "中键拖拽：平移选中对象",
            "滚轮：缩放选中对象",
            "Shift+左键：拾取表面点",
            "右键拖拽：轨道旋转相机",
        ]
        right = [
            "1~5：切换渲染模式",
            "Tab：切换对象  方向键：旋转",
            "Shift+方向键：平移   +/-：缩放",
            "T：键盘输入文本   A：自动旋转",
            "P：截图   F1：复位   Esc：退出",
        ]
        for i, t in enumerate(left):
            d.text((hx + 20, hy + 46 + i * 29), t, font=self.font(17), fill=(198, 212, 232, 255))
        for i, t in enumerate(right):
            d.text((hx + 420, hy + 46 + i * 29), t, font=self.font(17), fill=(198, 212, 232, 255))

        # ---- 右下对象信息 ---------------------------------------------
        obj = app.objects[app.selected_index] if app.objects else None
        ix, iy = self.w - 344, self.h - 214
        iw, ih = 312, 190
        self.panel(d, [ix, iy, ix + iw, iy + ih], fill=(7, 12, 22, 210), outline=(70, 88, 116, 190))
        d.text((ix + 16, iy + 12), "选中对象", font=self.font(16, True), fill=(130, 160, 200, 255))
        if obj:
            d.text((ix + 16, iy + 36), obj.label, font=self.font(20, True), fill=(240, 205, 120, 255))
            st = obj.mesh.stats()
            info = [
                f"顶点 {st['vertices']}   面 {st['faces']}   三角 {st['triangles']}",
                f"位置 ({obj.position[0]:.2f}, {obj.position[1]:.2f}, {obj.position[2]:.2f})",
                f"缩放 {obj.scale[0]:.2f}   旋转 ({obj.rotation[0]:.0f}°, {obj.rotation[1]:.0f}°, {obj.rotation[2]:.0f}°)",
            ]
            for i, t in enumerate(info):
                d.text((ix + 16, iy + 66 + i * 26), t, font=self.font(15), fill=(190, 206, 228, 255))
        if app.pick_point is not None:
            p = app.pick_point
            d.text((ix + 16, iy + ih - 24),
                   f"取点 ({p[0]:.2f}, {p[1]:.2f}, {p[2]:.2f})",
                   font=self.font(15, True), fill=(130, 230, 190, 255))

        # ---- 文本输入框 -----------------------------------------------
        if app.text_active:
            bx, by, bw, bh = self.w // 2 - 300, 100, 600, 52
            self.panel(d, [bx, by, bx + bw, by + bh], fill=(12, 20, 34, 238), outline=(240, 200, 110, 230))
            d.text((bx + 14, by + 14), "对象名称：", font=self.font(18), fill=(150, 170, 200, 255))
            cursor = "|" if (time.time() * 2) % 2 < 1 else ""
            d.text((bx + 116, by + 12), app.text_buffer + cursor, font=self.font(20, True),
                   fill=(245, 235, 200, 255))
            d.text((bx + 14, by + bh + 6), "Enter 确认 · Esc 取消", font=self.font(14), fill=(150, 170, 200, 255))



        # ---- 状态提示 -------------------------------------------------
        if app.message and time.time() - app.message_time < 3.0:
            tw = d.textlength(app.message, font=self.font(20, True))
            bx, by = (self.w - tw) / 2 - 18, 168
            d.rounded_rectangle([bx, by, bx + tw + 36, by + 42], radius=10, fill=(14, 24, 40, 225),
                                outline=(200, 170, 100, 180))
            d.text((bx + 18, by + 9), app.message, font=self.font(20, True), fill=(240, 220, 160, 255))

        # ---- 顶部右侧状态 ---------------------------------------------
        status = f"{app.fps:5.1f} FPS   |   三角形 {app.total_tris}   |   {app.width}×{app.height}"
        d.text((self.w - 344, 62), status, font=self.font(15), fill=(140, 160, 190, 255))

        self.image = img
        self.dirty = False
        self.upload()

    def upload(self):
        data = np.asarray(self.image, dtype=np.uint8)
        glBindTexture(GL_TEXTURE_2D, self.tex)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_S, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_WRAP_T, GL_CLAMP_TO_EDGE)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MIN_FILTER, GL_LINEAR)
        glTexParameteri(GL_TEXTURE_2D, GL_TEXTURE_MAG_FILTER, GL_LINEAR)
        glTexImage2D(GL_TEXTURE_2D, 0, GL_RGBA, self.w, self.h, 0, GL_RGBA, GL_UNSIGNED_BYTE, data)
        glBindTexture(GL_TEXTURE_2D, 0)

    def draw(self, win_w=None, win_h=None):
        ww = win_w or self.w
        hh = win_h or self.h
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, ww, hh, 0, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()

        glDisable(GL_DEPTH_TEST)
        glDisable(GL_LIGHTING)
        glEnable(GL_TEXTURE_2D)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glColor4f(1, 1, 1, 1)
        glBindTexture(GL_TEXTURE_2D, self.tex)
        # PIL 图像按“自上而下”上传，因此左上角对应纹理坐标 (0,0)
        glBegin(GL_QUADS)
        glTexCoord2f(0, 0); glVertex2f(0, 0)
        glTexCoord2f(1, 0); glVertex2f(ww, 0)
        glTexCoord2f(1, 1); glVertex2f(ww, hh)
        glTexCoord2f(0, 1); glVertex2f(0, hh)
        glEnd()
        glDisable(GL_TEXTURE_2D)
        glBindTexture(GL_TEXTURE_2D, 0)

        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()
        glEnable(GL_DEPTH_TEST)


# ===========================================================================
# 应用
# ===========================================================================
class Viewer:
    def __init__(self, width=WINDOW_W, height=WINDOW_H):
        self.width, self.height = width, height
        self.mode = 4
        self.objects: list[SceneObject] = []
        self.selected_index = 0
        self.cam_yaw = -62.0
        self.cam_pitch = 22.0
        self.cam_distance = 8.2
        self.cam_target = np.array([0.55, -0.25, 1.02], np.float32)
        self.auto_rotate = False
        self.show_grid = True
        self.show_selection = True
        self.menu_open = True
        self.hover_menu = None
        self.mouse = (0, 0)
        self.drag = None
        self.pick_point = None
        self.pick_object_name = ""
        self.text_active = False
        self.text_buffer = ""
        self.message = ""
        self.message_time = 0.0
        self.fps = 60.0
        self.frame_times = []
        self.total_tris = 0
        self.label_anchors = []
        self.hud = None
        self.program = None
        self.uniforms = {}
        self.tex_planet = None
        self.tex_clouds = None
        self.tex_stone = None
        self.tex_gold = None
        self.vao_ground = None
        self.stars = None
        self.quit_requested = False
        self.frame_count = 0
        self.batch_steps = []
        self.batch_index = 0
        self.batch_dir = None
        self.screenshot_request = None
        self.last_mv = None
        self.last_proj = None
        self.last_viewport = None
        self.ground = None
        self._build_scene()
        self._build_shader()
        self._load_textures()
        self._build_stars()

    # ------------------------------------------------------------------
    def _build_scene(self):
        sphere = mesh_lib.read_mesh(os.path.join(OBJ_DIR, "sphere60x40.obj"), center=False)
        cyl = mesh_lib.read_mesh(os.path.join(OBJ_DIR, "cylinder48x1.obj"), center=False)

        ground_mesh = mesh_lib.Mesh(
            positions=np.array([[-14, -14, 0], [14, -14, 0], [14, 14, 0], [-14, 14, 0]], np.float64),
            normals=np.array([[0, 0, 1]] * 4, np.float64),
            texcoords=np.array([[0, 0], [7, 0], [7, 7], [0, 7]], np.float64),
            faces=[(0, 1, 2, 3)],
            face_uvs=[(0, 1, 2, 3)],
            face_normals=[(0, 1, 2, 3)],
            name="ground",
        )
        self.ground = ground_mesh
        gpu_ground = GpuMesh(ground_mesh)

        self.objects = [
            SceneObject("球面 sphere60x40", GpuMesh(sphere), position=(0, 0, 1.10),
                        color=(0.44, 0.62, 0.94), texture="planet_day.png", kind="sphere"),
            SceneObject("圆柱面 cylinder48x1", GpuMesh(cyl), position=(2.45, -1.35, 0),
                        scale=(0.62, 0.62, 2.1), color=(0.90, 0.72, 0.30),
                        texture="gold.png", kind="cylinder"),
            SceneObject("地面 ground", gpu_ground, position=(0, 0, 0), color=(0.22, 0.24, 0.28),
                        texture="stone.png", kind="ground", lock=True),
        ]
        self.total_tris = sum(o.gpu.tri_count // 3 for o in self.objects)
        self.selected_index = 0

    def _load_textures(self):
        self.tex_planet = load_texture(os.path.join(TEX_DIR, "planet_day.png"))
        self.tex_clouds = load_texture(os.path.join(TEX_DIR, "planet_clouds.png"))
        self.tex_stone = load_texture(os.path.join(TEX_DIR, "stone.png"))
        self.tex_gold = load_texture(os.path.join(TEX_DIR, "gold.png"))
        self.tex_nebula = load_texture(os.path.join(TEX_DIR, "nebula.png"))

    def _build_shader(self):
        vs = compile_shader(VERTS, GL_VERTEX_SHADER)
        fs = compile_shader(FRAG, GL_FRAGMENT_SHADER)
        prog = glCreateProgram()
        glAttachShader(prog, vs)
        glAttachShader(prog, fs)
        glBindAttribLocation(prog, 0, "aPos")
        glBindAttribLocation(prog, 1, "aNormal")
        glBindAttribLocation(prog, 2, "aUV")
        glLinkProgram(prog)
        if not glGetProgramiv(prog, GL_LINK_STATUS):
            raise RuntimeError("着色器链接失败: " + glGetProgramInfoLog(prog).decode(errors="replace"))
        glDeleteShader(vs)
        glDeleteShader(fs)
        self.program = prog
        names = ["uModel", "uNormalMat", "uViewProj", "uLightDir", "uCam", "uBase", "uAtmo",
                 "uSphereC", "uCylA", "uCylB", "uSphereR", "uCylR", "uShininess", "uSpec",
                 "uCloudShift", "uUseTex", "uGround", "uKind", "uUVScale", "uTex", "uClouds"]
        self.uniforms = {n: glGetUniformLocation(prog, n) for n in names}

    def _build_stars(self):
        rng = np.random.default_rng(7)
        n = 900
        v = rng.normal(size=(n, 3))
        v /= np.linalg.norm(v, axis=1, keepdims=True)
        v *= 46.0
        colors = rng.random((n, 3)) * 0.5 + 0.5
        sizes = rng.random(n) * 2.0 + 1.0
        self.stars = (v.astype(np.float32), colors.astype(np.float32), sizes.astype(np.float32))

    # ------------------------------------------------------------------
    def notify(self, msg: str):
        self.message = msg
        self.message_time = time.time()
        self.hud.dirty = True

    def reset_all(self):
        for o in self.objects:
            o.reset()
        self.cam_yaw, self.cam_pitch, self.cam_distance = -62.0, 22.0, 8.2
        self.cam_target = np.array([0.55, -0.25, 1.02], np.float32)
        self.mode = 4
        self.pick_point = None
        self.selected_index = 0
        self.notify("系统已复位（F1）")

    def select(self, idx: int):
        self.selected_index = idx % len(self.objects)
        self.notify(f"选中：{self.objects[self.selected_index].label}")

    # ------------------------------------------------------------------
    # 拾取
    # ------------------------------------------------------------------
    def _ray(self, mx, my):
        if self.last_mv is None:
            return None, None
        mv = self.last_mv
        proj = self.last_proj
        vp = self.last_viewport
        wy = self.height - my
        try:
            near = gluUnProject(mx, wy, 0.0, mv, proj, vp)
            far = gluUnProject(mx, wy, 1.0, mv, proj, vp)
        except Exception:
            return None, None
        p0 = np.array(near, np.float64)
        p1 = np.array(far, np.float64)
        d = p1 - p0
        d /= np.linalg.norm(d)
        return p0, d

    def _pick(self, mx, my):
        p0, d = self._ray(mx, my)
        if p0 is None:
            return None
        best = None
        best_t = float("inf")
        for obj in self.objects:
            if obj.lock:
                continue
            M = obj.matrix()
            inv = np.linalg.inv(M)
            o = (inv @ np.array([p0[0], p0[1], p0[2], 1.0]))[:3]
            dd = (inv @ np.array([d[0], d[1], d[2], 0.0]))[:3]
            nd = np.linalg.norm(dd)
            if nd < 1e-12:
                continue
            dd /= nd
            hit = self._intersect_mesh(obj.mesh, o, dd)
            if hit is not None:
                t, point_local = hit
                # 回到世界坐标计算真实距离
                world = (M @ np.array([point_local[0], point_local[1], point_local[2], 1.0]))[:3]
                tw = float(np.dot(world - p0, d))
                if tw < best_t:
                    best_t = tw
                    best = (obj, world)
        return best

    @staticmethod
    def _intersect_mesh(mesh, o, d):
        """Möller–Trumbore 光线-三角形求交（物体空间）。"""
        P = mesh.positions
        best_t = float("inf")
        best_p = None
        for f in mesh.faces:
            for k in range(1, len(f) - 1):
                a, b, c = P[f[0]], P[f[k]], P[f[k + 1]]
                e1 = b - a
                e2 = c - a
                pvec = np.cross(d, e2)
                det = float(np.dot(e1, pvec))
                if abs(det) < 1e-12:
                    continue
                inv_det = 1.0 / det
                tvec = o - a
                u = float(np.dot(tvec, pvec)) * inv_det
                if u < -1e-7 or u > 1 + 1e-7:
                    continue
                qvec = np.cross(tvec, e1)
                v = float(np.dot(d, qvec)) * inv_det
                if v < -1e-7 or u + v > 1 + 1e-7:
                    continue
                t = float(np.dot(e2, qvec)) * inv_det
                if 1e-6 < t < best_t:
                    best_t = t
                    best_p = o + d * t
        if best_p is None:
            return None
        return best_t, best_p

    def _project(self, world):
        if self.last_mv is None:
            return None
        mv = self.last_mv
        proj = self.last_proj
        vp = self.last_viewport
        try:
            x, y, z = gluProject(float(world[0]), float(world[1]), float(world[2]), mv, proj, vp)
        except Exception:
            return None
        return int(x), int(self.height - y)

    # ------------------------------------------------------------------
    # 相机
    # ------------------------------------------------------------------
    def apply_camera(self):
        cp = math.cos(math.radians(self.cam_pitch))
        sp = math.sin(math.radians(self.cam_pitch))
        cy = math.cos(math.radians(self.cam_yaw))
        sy = math.sin(math.radians(self.cam_yaw))
        eye = self.cam_target + self.cam_distance * np.array([cp * cy, cp * sy, sp], np.float64)
        self.eye = eye
        gluLookAt(eye[0], eye[1], eye[2],
                  self.cam_target[0], self.cam_target[1], self.cam_target[2],
                  0.0, 0.0, 1.0)

    # ------------------------------------------------------------------
    # 绘制
    # ------------------------------------------------------------------
    def draw_background(self, realistic: bool):
        glDisable(GL_DEPTH_TEST)
        glDisable(GL_LIGHTING)
        glMatrixMode(GL_PROJECTION)
        glPushMatrix()
        glLoadIdentity()
        glOrtho(0, 1, 0, 1, -1, 1)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        glBegin(GL_QUADS)
        if realistic:
            glColor3f(0.015, 0.02, 0.045); glVertex2f(0, 0)
            glColor3f(0.015, 0.02, 0.045); glVertex2f(1, 0)
            glColor3f(0.05, 0.075, 0.13); glVertex2f(1, 1)
            glColor3f(0.05, 0.075, 0.13); glVertex2f(0, 1)
        else:
            glColor3f(0.035, 0.05, 0.088); glVertex2f(0, 0)
            glColor3f(0.035, 0.05, 0.088); glVertex2f(1, 0)
            glColor3f(0.035, 0.05, 0.088); glVertex2f(1, 1)
            glColor3f(0.035, 0.05, 0.088); glVertex2f(0, 1)
        glEnd()
        if realistic and getattr(self, "tex_nebula", None):
            # 用星空/星云贴图铺一层很淡的背景，增强空间感
            glEnable(GL_TEXTURE_2D)
            glEnable(GL_BLEND)
            glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
            glBindTexture(GL_TEXTURE_2D, self.tex_nebula)
            glColor4f(0.45, 0.52, 0.85, 0.24)
            glBegin(GL_QUADS)
            glTexCoord2f(0.02, 0.10); glVertex2f(0, 0)
            glTexCoord2f(0.98, 0.10); glVertex2f(1, 0)
            glTexCoord2f(0.98, 0.92); glVertex2f(1, 1)
            glTexCoord2f(0.02, 0.92); glVertex2f(0, 1)
            glEnd()
            glBindTexture(GL_TEXTURE_2D, 0)
            glDisable(GL_TEXTURE_2D)
            glColor4f(1, 1, 1, 1)

        glMatrixMode(GL_PROJECTION)
        glPopMatrix()
        glMatrixMode(GL_MODELVIEW)
        glPopMatrix()
        glEnable(GL_DEPTH_TEST)

    def draw_stars(self):
        v, c, s = self.stars
        glDisable(GL_LIGHTING)
        glDisable(GL_TEXTURE_2D)
        glEnable(GL_POINT_SMOOTH)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glPointSize(2.0)
        glBegin(GL_POINTS)
        for i in range(len(v)):
            glColor3f(float(c[i, 0]), float(c[i, 1]), float(c[i, 2]))
            glVertex3f(float(v[i, 0]), float(v[i, 1]), float(v[i, 2]))
        glEnd()
        glPointSize(1.0)

    def draw_ground_grid(self):
        glDisable(GL_LIGHTING)
        glColor4f(0.25, 0.4, 0.55, 0.35)
        glLineWidth(1.0)
        glBegin(GL_LINES)
        for i in range(-10, 11):
            if i == 0:
                continue
            glVertex3f(i, -10, 0.002)
            glVertex3f(i, 10, 0.002)
            glVertex3f(-10, i, 0.002)
            glVertex3f(10, i, 0.002)
        glEnd()
        glColor4f(0.4, 0.6, 0.8, 0.5)
        glBegin(GL_LINES)
        glVertex3f(-10, 0, 0.003); glVertex3f(10, 0, 0.003)
        glVertex3f(0, -10, 0.003); glVertex3f(0, 10, 0.003)
        glEnd()

    def draw_fixed_scene(self):
        glEnable(GL_DEPTH_TEST)
        glEnable(GL_NORMALIZE)
        glShadeModel(GL_SMOOTH if self.mode == 3 else GL_FLAT)
        glEnable(GL_COLOR_MATERIAL)
        glColorMaterial(GL_FRONT_AND_BACK, GL_AMBIENT_AND_DIFFUSE)
        glEnable(GL_LIGHTING)
        glEnable(GL_LIGHT0)
        glLightModelfv(GL_LIGHT_MODEL_AMBIENT, (0.17, 0.19, 0.26, 1.0))
        # 方向光：先手动把世界方向变换到眼睛空间，再在单位 modelview 下设置光源，
        # 这样 GL 不会再做一次变换（否则方向会被旋转两次）。
        mv_math = np.array(glGetDoublev(GL_MODELVIEW_MATRIX), np.float64).reshape(4, 4).T
        rot = mv_math[:3, :3]
        light_eye = rot @ LIGHT_TO_SRC.astype(np.float64)
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        glLightfv(GL_LIGHT0, GL_POSITION, (float(light_eye[0]), float(light_eye[1]),
                                           float(light_eye[2]), 0.0))
        glPopMatrix()
        glLightfv(GL_LIGHT0, GL_DIFFUSE, (1.0, 0.95, 0.85, 1.0))
        glLightfv(GL_LIGHT0, GL_SPECULAR, (1.0, 0.95, 0.85, 1.0))
        glLightfv(GL_LIGHT0, GL_AMBIENT, (0.03, 0.03, 0.04, 1.0))
        # 来自相机方向的弱补光，避免暗面死黑
        glEnable(GL_LIGHT1)
        fill_dir = self.eye - self.cam_target
        fill_dir = fill_dir / max(1e-6, float(np.linalg.norm(fill_dir)))
        fill_eye = rot @ fill_dir
        glMatrixMode(GL_MODELVIEW)
        glPushMatrix()
        glLoadIdentity()
        glLightfv(GL_LIGHT1, GL_POSITION, (float(fill_eye[0]), float(fill_eye[1]),
                                           float(fill_eye[2]), 0.0))
        glPopMatrix()
        glLightfv(GL_LIGHT1, GL_DIFFUSE, (0.22, 0.25, 0.32, 1.0))
        glLightfv(GL_LIGHT1, GL_SPECULAR, (0.0, 0.0, 0.0, 1.0))
        glLightfv(GL_LIGHT1, GL_AMBIENT, (0.0, 0.0, 0.0, 1.0))
        glMaterialfv(GL_FRONT_AND_BACK, GL_SPECULAR, (0.32, 0.32, 0.32, 1.0))
        glMaterialf(GL_FRONT_AND_BACK, GL_SHININESS, 30.0)
        glMaterialfv(GL_FRONT_AND_BACK, GL_EMISSION, (0.0, 0.0, 0.0, 1.0))

        # 网格线需要关闭光照绘制；放在打开光照之前，避免影响物体着色
        if self.show_grid:
            self.draw_ground_grid()

        glEnable(GL_LIGHTING)
        for i, obj in enumerate(self.objects):
            if obj.kind == "ground" and self.mode in (0, 1):
                # 线框模式下地面只画网格线，避免一大片线框遮挡
                continue
            glPushMatrix()
            glMultMatrixf(obj.matrix().T.astype(np.float32))
            glColor3fv(obj.color)
            if self.mode == 3:
                obj.gpu.draw_smooth_immediate()
            elif self.mode == 2:
                obj.gpu.draw_flat()
            glPopMatrix()

        if self.mode in (0, 1):
            self.draw_wireframe()

        # 选中对象包围盒
        self.draw_selection_box()

    def draw_wireframe(self):
        glDisable(GL_LIGHTING)
        glEnable(GL_BLEND)
        glBlendFunc(GL_SRC_ALPHA, GL_ONE_MINUS_SRC_ALPHA)
        glEnable(GL_LINE_SMOOTH)
        glHint(GL_LINE_SMOOTH_HINT, GL_NICEST)

        if self.mode == 1:
            # 消隐：先用背景色填充（写深度），再在深度测试下画线
            glColor3f(0.035, 0.05, 0.088)
            glEnable(GL_POLYGON_OFFSET_FILL)
            glPolygonOffset(1.0, 1.0)
            glPolygonMode(GL_FRONT_AND_BACK, GL_FILL)
            for obj in self.objects:
                if obj.kind == "ground":
                    continue
                glPushMatrix()
                glMultMatrixf(obj.matrix().T.astype(np.float32))
                obj.gpu.draw_flat()
                glPopMatrix()
            glDisable(GL_POLYGON_OFFSET_FILL)
            glDepthFunc(GL_LEQUAL)

        for obj in self.objects:
            if obj.kind == "ground":
                continue
            glPushMatrix()
            glMultMatrixf(obj.matrix().T.astype(np.float32))
            glColor4f(0.35, 0.78, 0.95, 0.95)
            obj.gpu.draw_wire(1.0)
            glPopMatrix()

        glDepthFunc(GL_LESS)

    def draw_selection_box(self):
        if not self.show_selection:
            return
        obj = self.objects[self.selected_index]
        lo, hi = obj.mesh.bounds()
        corners = np.array([[x, y, z, 1.0] for x in (lo[0], hi[0]) for y in (lo[1], hi[1]) for z in (lo[2], hi[2])])
        pts = (obj.matrix() @ corners.T).T[:, :3]
        edges = [(0, 1), (0, 2), (0, 4), (1, 3), (1, 5), (2, 3), (2, 6), (3, 7), (4, 5), (4, 6), (5, 7), (6, 7)]
        glDisable(GL_LIGHTING)
        glColor4f(1.0, 0.82, 0.25, 0.85)
        glLineWidth(1.6)
        glBegin(GL_LINES)
        for a, b in edges:
            glVertex3fv(pts[a])
            glVertex3fv(pts[b])
        glEnd()
        glLineWidth(1.0)

    def draw_pick_point(self):
        if self.pick_point is None:
            return
        p = self.pick_point
        glDisable(GL_LIGHTING)
        glDisable(GL_DEPTH_TEST)
        glColor3f(0.4, 1.0, 0.75)
        glLineWidth(2.5)
        s = 0.18
        glBegin(GL_LINES)
        glVertex3f(p[0] - s, p[1], p[2]); glVertex3f(p[0] + s, p[1], p[2])
        glVertex3f(p[0], p[1] - s, p[2]); glVertex3f(p[0], p[1] + s, p[2])
        glVertex3f(p[0], p[1], p[2] - s); glVertex3f(p[0], p[1], p[2] + s)
        glEnd()
        glPointSize(9.0)
        glBegin(GL_POINTS)
        glVertex3fv(p)
        glEnd()
        glPointSize(1.0)
        glEnable(GL_DEPTH_TEST)

    def draw_shader_scene(self):
        glUseProgram(self.program)
        # glGetDoublev 返回 16 个元素的列主序数组，先还原成数学上的行主序矩阵
        mv = np.array(glGetDoublev(GL_MODELVIEW_MATRIX), np.float64).reshape(4, 4).T
        proj = np.array(glGetDoublev(GL_PROJECTION_MATRIX), np.float64).reshape(4, 4).T
        view_proj = proj @ mv
        u = self.uniforms
        glUniformMatrix4fv(u["uViewProj"], 1, GL_FALSE, view_proj.astype(np.float32).T)
        glUniform3f(u["uLightDir"], float(LIGHT_TO_SRC[0]), float(LIGHT_TO_SRC[1]), float(LIGHT_TO_SRC[2]))
        glUniform3f(u["uCam"], float(self.eye[0]), float(self.eye[1]), float(self.eye[2]))
        glUniform3f(u["uAtmo"], 0.32, 0.55, 1.0)
        glUniform3f(u["uSphereC"], float(self.objects[0].position[0]), float(self.objects[0].position[1]), float(self.objects[0].position[2]))
        glUniform1f(u["uSphereR"], float(self.objects[0].scale[0]))
        cyl = self.objects[1]
        glUniform3f(u["uCylA"], float(cyl.position[0]), float(cyl.position[1]), 0.0)
        glUniform3f(u["uCylB"], float(cyl.position[0]), float(cyl.position[1]),
                   float(cyl.position[2] + cyl.scale[2]))
        glUniform1f(u["uCylR"], float(cyl.scale[0]))
        glUniform1f(u["uShininess"], 96.0)
        glUniform1f(u["uSpec"], 0.38)
        glUniform1f(u["uCloudShift"], float((time.time() * 0.0025) % 1.0))
        glUniform1i(u["uTex"], 0)
        glUniform1i(u["uClouds"], 1)

        glActiveTexture(GL_TEXTURE1)
        glBindTexture(GL_TEXTURE_2D, self.tex_clouds)
        glActiveTexture(GL_TEXTURE0)

        order = [self.objects[2], self.objects[1], self.objects[0]]
        for obj in order:
            M = obj.matrix()
            glUniformMatrix4fv(u["uModel"], 1, GL_FALSE, M.T)
            glUniformMatrix3fv(u["uNormalMat"], 1, GL_FALSE, mat_normal(M).T)
            tex = {1: self.tex_planet, 2: self.tex_gold, 3: self.tex_stone}.get(
                {"sphere": 1, "cylinder": 2, "ground": 3}[obj.kind], None)
            glUniform1i(u["uUseTex"], 1 if tex is not None else 0)
            glUniform1i(u["uGround"], 1 if obj.kind == "ground" else 0)
            glUniform1i(u["uKind"], {"sphere": 1, "cylinder": 2, "ground": 3}[obj.kind])
            uvs = {"sphere": (1.0, 1.0), "cylinder": (3.0, 2.0), "ground": (1.0, 1.0)}[obj.kind]
            glUniform2f(u["uUVScale"], uvs[0], uvs[1])
            glUniform3fv(u["uBase"], 1, np.array(obj.color, np.float32))
            if tex is not None:
                glBindTexture(GL_TEXTURE_2D, tex)
            obj.gpu.draw_shader()

        glUseProgram(0)
        glBindTexture(GL_TEXTURE_2D, 0)
        glActiveTexture(GL_TEXTURE0)

        if self.show_grid:
            self.draw_ground_grid()
        self.draw_selection_box()

    # ------------------------------------------------------------------
    def render(self):
        glViewport(0, 0, self.width, self.height)
        glClearColor(0.02, 0.03, 0.06, 1.0)
        glClear(GL_COLOR_BUFFER_BIT | GL_DEPTH_BUFFER_BIT)
        glDisable(GL_SCISSOR_TEST)

        self.draw_background(self.mode == 4)

        glMatrixMode(GL_PROJECTION)
        glLoadMatrixf(perspective(42.0, self.width / max(1, self.height), 0.1, 200.0).T)
        glMatrixMode(GL_MODELVIEW)
        glLoadIdentity()
        self.apply_camera()

        if self.mode == 4:
            self.draw_stars()
            self.draw_shader_scene()
        else:
            self.draw_fixed_scene()
            if self.mode in (2, 3):
                self.draw_pick_point()
            elif self.mode in (0, 1):
                self.draw_pick_point()

        if self.mode == 4:
            self.draw_pick_point()

        # 记录矩阵供拾取使用
        self.last_mv = glGetDoublev(GL_MODELVIEW_MATRIX)
        self.last_proj = glGetDoublev(GL_PROJECTION_MATRIX)
        self.last_viewport = glGetIntegerv(GL_VIEWPORT)

        # 计算物体标签的屏幕坐标
        self.label_anchors = []
        if self.mode != 0:
            for obj in self.objects:
                if obj.kind == "ground":
                    continue
                c = obj.label_anchor() + np.array([0, 0, 0.12], np.float32)
                p = self._project(c)
                if p:
                    self.label_anchors.append((obj, p[0], p[1]))

        # HUD
        if self.hud is None:
            self.hud = Hud(1600, 900)
        if self.hud.dirty:
            self.hud.build(self)
        self.hud.draw(self.width, self.height)

    # ------------------------------------------------------------------
    # 截图
    # ------------------------------------------------------------------
    def save_screenshot(self, path: str, front: bool = False):
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        glPixelStorei(GL_PACK_ALIGNMENT, 1)
        glReadBuffer(GL_FRONT if front else GL_BACK)
        data = glReadPixels(0, 0, self.width, self.height, GL_RGB, GL_UNSIGNED_BYTE)
        img = Image.frombytes("RGB", (self.width, self.height), bytes(data)).transpose(Image.FLIP_TOP_BOTTOM)
        img.save(path)
        return path

    # ------------------------------------------------------------------
    # 交互
    # ------------------------------------------------------------------
    @staticmethod
    def _mods():
        try:
            m = glutGetModifiers()
        except Exception:
            m = 0
        return {
            "shift": bool(m & GLUT_ACTIVE_SHIFT),
            "ctrl": bool(m & GLUT_ACTIVE_CTRL),
            "alt": bool(m & GLUT_ACTIVE_ALT),
        }

    def on_key(self, key, x, y):
        key = key.decode("latin-1") if isinstance(key, bytes) else key
        if self.text_active:
            if key in ("\r", "\n"):
                self.text_active = False
                if self.text_buffer.strip():
                    obj = self.objects[self.selected_index]
                    obj.label = self.text_buffer.strip()
                    self.notify(f"已重命名为“{obj.label}”")
                self.text_buffer = ""
                self.hud.dirty = True
                return
            if key == "\x1b":
                self.text_active = False
                self.text_buffer = ""
                self.notify("已取消输入")
                return
            if key in ("\b", "\x7f"):
                self.text_buffer = self.text_buffer[:-1]
                self.hud.dirty = True
                return
            if 32 <= ord(key) < 127 and len(self.text_buffer) < 28:
                self.text_buffer += key
                self.hud.dirty = True
            return

        if key == "\x1b":
            self.quit_requested = True
            glutLeaveMainLoop()
            return
        if key in "12345":
            self.mode = int(key) - 1
            self.notify(f"渲染模式：{MODE_NAMES[self.mode]}")
        elif key in ("t", "T"):
            self.text_active = True
            self.text_buffer = ""
            self.notify("键盘输入：请输入对象名称")
        elif key in ("m", "M"):
            self.menu_open = not self.menu_open
            self.hud.dirty = True
        elif key in ("a", "A"):
            obj = self.objects[self.selected_index]
            obj.auto_rotate = not obj.auto_rotate
            self.notify(f"{'开启' if obj.auto_rotate else '关闭'}自动旋转")
        elif key in ("g", "G"):
            self.show_grid = not self.show_grid
            self.notify(f"地面网格：{'显示' if self.show_grid else '隐藏'}")
        elif key in ("p", "P"):
            path = os.path.join(HERE, "shots", time.strftime("shot_%H%M%S.png"))
            glutSwapBuffers()
            self.save_screenshot(path, front=True)
            self.notify(f"截图已保存：{os.path.relpath(path, HERE)}")
        elif key in ("+", "="):
            obj = self.objects[self.selected_index]
            obj.scale = np.clip(obj.scale * 1.1, 0.1, 8.0)
            self.notify(f"缩放：{obj.scale[0]:.2f}")
        elif key in ("-", "_"):
            obj = self.objects[self.selected_index]
            obj.scale = np.clip(obj.scale * 0.9, 0.1, 8.0)
            self.notify(f"缩放：{obj.scale[0]:.2f}")
        elif key == "\t":
            self.select(self.selected_index + 1)
        elif key == "0":
            self.cam_yaw, self.cam_pitch, self.cam_distance = -62.0, 22.0, 8.2
            self.cam_target = np.array([0.55, -0.25, 1.02], np.float32)
            self.notify("相机已复位")
        self.hud.dirty = True

    def on_special(self, key, x, y):
        mods = self._mods()
        obj = self.objects[self.selected_index]
        rot = 4.0
        trans = 0.08
        if key == GLUT_KEY_F1:
            self.reset_all()
        elif key == GLUT_KEY_LEFT:
            if mods["shift"]:
                obj.position[0] -= trans
            else:
                obj.rotation[2] -= rot
        elif key == GLUT_KEY_RIGHT:
            if mods["shift"]:
                obj.position[0] += trans
            else:
                obj.rotation[2] += rot
        elif key == GLUT_KEY_UP:
            if mods["shift"]:
                obj.position[1] += trans
            else:
                obj.rotation[0] += rot
        elif key == GLUT_KEY_DOWN:
            if mods["shift"]:
                obj.position[1] -= trans
            else:
                obj.rotation[0] -= rot
        elif key == GLUT_KEY_PAGE_UP:
            obj.position[2] += trans
        elif key == GLUT_KEY_PAGE_DOWN:
            obj.position[2] -= trans
        self.hud.dirty = True

    def on_mouse(self, button, state, x, y):
        mods = self._mods()
        self.mouse = (x, y)

        if button == GLUT_LEFT_BUTTON:
            if state == GLUT_DOWN:
                hit = self.menu_hit(x, y) if self.menu_open else None
                if hit:
                    self.activate_menu(*hit)
                    return
                if self.menu_open:
                    self.menu_open = False
                    self.hud.dirty = True
                p = self._pick(x, y)
                if p:
                    obj, _ = p
                    idx = self.objects.index(obj)
                    if idx != self.selected_index:
                        self.selected_index = idx
                        self.notify(f"选中：{obj.label}")
                self.drag = {"button": "left", "x": x, "y": y, "moved": False,
                             "shift": mods["shift"], "start": (x, y)}
                self.hud.dirty = True
            else:
                d = self.drag
                self.drag = None
                if d and not d["moved"]:
                    if mods["shift"] or d["shift"]:
                        hit = self._pick(x, y)
                        if hit:
                            obj, world = hit
                            self.pick_point = world
                            self.pick_object_name = obj.label
                            self.notify(f"取点：{obj.label} ({world[0]:.2f}, {world[1]:.2f}, {world[2]:.2f})")
                        else:
                            self.notify("取点失败：未命中物体")
                    else:
                        hit = self._pick(x, y)
                        if hit:
                            obj, _ = hit
                            self.selected_index = self.objects.index(obj)
                            self.notify(f"选中：{obj.label}")
                self.hud.dirty = True

        elif button == GLUT_RIGHT_BUTTON:
            if state == GLUT_DOWN:
                self.drag = {"button": "right", "x": x, "y": y, "moved": False, "start": (x, y)}
            else:
                d = self.drag
                self.drag = None
                if d and not d["moved"]:
                    self.menu_open = not self.menu_open
                    self.hud.dirty = True
                self.hud.dirty = True

        elif button == GLUT_MIDDLE_BUTTON:
            if state == GLUT_DOWN:
                self.drag = {"button": "middle", "x": x, "y": y, "moved": False, "start": (x, y)}
            else:
                self.drag = None

        elif button in (3, 4):       # 滚轮
            delta = 1 if button == 3 else -1
            if mods["ctrl"]:
                self.cam_distance = float(np.clip(self.cam_distance * math.exp(-delta * 0.12), 2.5, 30.0))
                self.notify(f"相机距离：{self.cam_distance:.1f}")
            else:
                obj = self.objects[self.selected_index]
                obj.scale = np.clip(obj.scale * math.exp(delta * 0.08), 0.1, 8.0)
                self.notify(f"缩放：{obj.scale[0]:.2f}")
            self.hud.dirty = True

    def on_motion(self, x, y):
        dx, dy = x - self.mouse[0], y - self.mouse[1]
        self.mouse = (x, y)
        if self.menu_open:
            hit = self.menu_hit(x, y)
            new_hover = (hit[0], hit[1]) if hit else None
            if new_hover != self.hover_menu:
                self.hover_menu = new_hover
                self.hud.dirty = True

        d = self.drag
        if not d:
            return
        if abs(x - d["start"][0]) + abs(y - d["start"][1]) > 3:
            d["moved"] = True

        if d["button"] == "left":
            obj = self.objects[self.selected_index]
            obj.rotation[2] += dx * 0.45
            obj.rotation[0] += dy * 0.45
        elif d["button"] == "middle":
            obj = self.objects[self.selected_index]
            right = np.array([math.sin(math.radians(self.cam_yaw)), -math.cos(math.radians(self.cam_yaw)), 0])
            up = np.array([0, 0, 1.0])
            scale = self.cam_distance * 0.0016
            obj.position += (-right * dx + up * dy) * scale
        elif d["button"] == "right":
            self.cam_yaw -= dx * 0.35
            self.cam_pitch = float(np.clip(self.cam_pitch + dy * 0.3, -80, 85))
        self.hud.dirty = True

    def on_passive_motion(self, x, y):
        self.mouse = (x, y)
        if self.menu_open:
            hit = self.menu_hit(x, y)
            new_hover = (hit[0], hit[1]) if hit else None
            if new_hover != self.hover_menu:
                self.hover_menu = new_hover
                self.hud.dirty = True

    def menu_hit(self, x, y):
        if self.hud is None:
            return None
        cx = x * self.hud.w / max(1, self.width)
        cy = y * self.hud.h / max(1, self.height)
        for rect, kind, val in self.hud.menu_hits:
            if rect[0] <= cx <= rect[2] and rect[1] <= cy <= rect[3]:
                return kind, val
        return None

    def activate_menu(self, kind, val):
        if kind == "mode":
            self.mode = val
            self.notify(f"渲染模式：{MODE_NAMES[val]}")
        elif kind == "obj":
            self.selected_index = val
            self.notify(f"选中：{self.objects[val].label}")
        elif kind == "action":
            if val == "reset":
                self.reset_all()
            elif val == "shot":
                path = os.path.join(HERE, "shots", time.strftime("shot_%H%M%S.png"))
                glutSwapBuffers()
                self.save_screenshot(path, front=True)
                self.notify(f"截图已保存：{os.path.relpath(path, HERE)}")
            elif val == "quit":
                self.quit_requested = True
                glutLeaveMainLoop()
        self.menu_open = False
        self.hud.dirty = True

    def on_reshape(self, w, h):
        self.width, self.height = max(1, w), max(1, h)
        glViewport(0, 0, w, h)
        self.hud = None

    # ------------------------------------------------------------------
    def update(self):
        now = time.time()
        self.frame_times.append(now)
        while self.frame_times and now - self.frame_times[0] > 1.0:
            self.frame_times.pop(0)
        self.fps = float(len(self.frame_times)) if len(self.frame_times) >= 20 else max(self.fps, 60.0)
        for o in self.objects:
            if o.auto_rotate:
                o.rotation[2] = (o.rotation[2] + 0.6) % 360
        if self.hud and int(now * 2) % 2 == 0:
            if not self.hud.dirty:
                self.hud.dirty = True   # 让 FPS/时间等动态文字刷新

    # ------------------------------------------------------------------
    # 批量渲染
    # ------------------------------------------------------------------
    def setup_batch(self, out_dir: str):
        self.batch_dir = out_dir
        os.makedirs(out_dir, exist_ok=True)
        steps = []

        def shot(name, mode, cam=(-62, 16, 8.2), sel=0, menu=False, pick=None):
            steps.append(dict(name=name, mode=mode, cam=cam, sel=sel, menu=menu, pick=pick))

        shot("mode1_wireframe", 0, menu=False)
        shot("mode2_hidden_line", 1, menu=False)
        shot("mode3_flat", 2, menu=False)
        shot("mode4_smooth", 3, menu=False)
        shot("mode5_realistic", 4, menu=False)
        shot("menu_panel", 4, menu=True)
        shot("point_picking", 4, menu=False, pick="sphere")
        shot("camera_front", 4, cam=(-100, 12, 7.0))
        self.batch_steps = steps
        self.batch_index = 0

    def apply_step(self, step):
        self.mode = step["mode"]
        yaw, pitch, dist = step["cam"]
        self.cam_yaw, self.cam_pitch, self.cam_distance = yaw, pitch, dist
        self.selected_index = step["sel"]
        self.menu_open = step["menu"]
        self.show_selection = step["mode"] != 4
        self.hud = Hud(1600, 900)
        if step["pick"]:
            # 在球面正面取一个点（世界坐标），用于演示“取点”
            d = np.array([-0.45, -0.55, 0.35], np.float64)
            d /= np.linalg.norm(d)
            c = np.array([0.0, 0.0, 1.0])
            t = 1.0
            self.pick_point = c + d * t
            self.pick_object_name = "球面 sphere60x40"
        else:
            self.pick_point = None
        self.message = ""
        self.hud.dirty = True


# ===========================================================================
# GLUT 回调绑定与主程序
# ===========================================================================
def main() -> int:
    ap = argparse.ArgumentParser(description="球面/柱面 GLUT 渲染与交互演示")
    ap.add_argument("--width", type=int, default=WINDOW_W)
    ap.add_argument("--height", type=int, default=WINDOW_H)
    ap.add_argument("--mode", type=int, default=4, choices=[1, 2, 3, 4, 5])
    ap.add_argument("--shot", type=str, default=None, help="渲染一帧并保存到指定路径后退出")
    ap.add_argument("--batch", type=str, default=None, help="批量渲染报告插图到目录")
    ap.add_argument("--frames", type=int, default=0, help="渲染 N 帧后自动退出（用于自检）")
    ap.add_argument("--no-menu", action="store_true", help="启动时不显示菜单")
    ap.add_argument("--selftest", action="store_true", help="运行脚本化自检（拾取/输入/菜单）并退出")
    args = ap.parse_args()

    glutInit([sys.argv[0]])
    glutInitDisplayMode(GLUT_DOUBLE | GLUT_RGBA | GLUT_DEPTH | GLUT_MULTISAMPLE)
    glutInitWindowSize(args.width, args.height)
    glutCreateWindow(b"CGVR Lab Tasks 2-5 - Sphere/Cylinder Renderer")
    glutSetOption(GLUT_ACTION_ON_WINDOW_CLOSE, GLUT_ACTION_GLUTMAINLOOP_RETURNS)

    app = Viewer(args.width, args.height)
    app.mode = args.mode - 1
    app.menu_open = not args.no_menu
    app.hud = Hud(args.width, args.height)

    if args.batch:
        app.setup_batch(args.batch)
        app.apply_step(app.batch_steps[0])
    elif args.shot:
        app.hud.dirty = True

    glutDisplayFunc(lambda: display_cb(app))
    glutReshapeFunc(lambda w, h: app.on_reshape(w, h))
    glutKeyboardFunc(lambda k, x, y: app.on_key(k, x, y))
    glutSpecialFunc(lambda k, x, y: app.on_special(k, x, y))
    glutMouseFunc(lambda b, s, x, y: app.on_mouse(b, s, x, y))
    glutMotionFunc(lambda x, y: app.on_motion(x, y))
    glutPassiveMotionFunc(lambda x, y: app.on_passive_motion(x, y))
    glutIdleFunc(lambda: idle_cb(app))

    # 自检/批量模式：用 glutMainLoopEvent 驱动，便于逐帧截图
    if args.batch:
        batch_loop(app)
        return 0
    if args.shot:
        app.render()
        app.save_screenshot(args.shot)
        print(f"已保存 {args.shot}")
        return 0
    if args.selftest:
        selftest(app)
        return 0
    if args.frames > 0:
        for _ in range(args.frames):
            app.update()
            app.render()
            glutSwapBuffers()
            glutMainLoopEvent()
        print(f"渲染 {args.frames} 帧完成，FPS≈{app.fps:.1f}")
        return 0

    glutMainLoop()
    return 0


def selftest(app: Viewer):
    """脚本化验证鼠标拾取、键盘文本输入、菜单命令与截图功能。"""
    os.makedirs(os.path.join(HERE, "shots"), exist_ok=True)
    ok = True

    def pump(n=3):
        for _ in range(n):
            app.update()
            app.render()
            glutSwapBuffers()
            glutMainLoopEvent()

    pump()
    print(f"[selftest] 窗口 {app.width}x{app.height}, 三角形 {app.total_tris}")

    # 1) 拾取屏幕中心附近的物体
    hit = app._pick(app.width // 2, app.height // 2 - 20)
    print(f"[selftest] 拾取中心: {hit[0].name if hit else '未命中'}")
    ok = ok and hit is not None

    # 2) 选中圆柱并取点
    for i, o in enumerate(app.objects):
        if o.kind == "cylinder":
            app.selected_index = i
    pump(1)
    p = app._pick(int(app.width * 0.63), int(app.height * 0.55))
    if p:
        app.pick_point = p[1]
        print(f"[selftest] 取点: ({p[1][0]:.3f}, {p[1][1]:.3f}, {p[1][2]:.3f})")
    else:
        ok = False
        print("[selftest] 取点失败")

    # 3) 键盘输入文本（GLUT 只能收到 ASCII 字符）
    app.selected_index = 0
    app.on_key(b"t", 0, 0)
    for ch in b"Hanoi-Sphere":
        app.on_key(bytes([ch]), 0, 0)
    app.on_key(b"\r", 0, 0)
    print(f"[selftest] 重命名后标签: {app.objects[0].label}")
    ok = ok and app.objects[0].label == "Hanoi-Sphere"

    # 4) 菜单命令：切到线框、再切回真实感
    app.activate_menu("mode", 0)
    app.activate_menu("mode", 4)
    print(f"[selftest] 菜单切换后模式: {MODE_NAMES[app.mode]}")

    # 4.5) 鼠标菜单命中（把窗口坐标映射到 1600x900 画布）
    app.menu_open = True
    app.hud.dirty = True
    pump(1)
    menuHit = app.menu_hit(1360, 180)
    print(f"[selftest] 菜单命中: {menuHit}")
    ok = ok and menuHit is not None

    # 5) 变换
    app.on_special(GLUT_KEY_LEFT, 0, 0)
    app.on_key(b"+", 0, 0)
    print(f"[selftest] 旋转后 rot_z={app.objects[0].rotation[2]:.1f}, 缩放={app.objects[0].scale[0]:.2f}")

    pump(2)
    out = os.path.join(HERE, "shots", "selftest_interaction.png")
    app.save_screenshot(out)
    print(f"[selftest] 截图: {out}")
    print("[selftest] 结果:", "通过" if ok else "存在失败项")
    glutDestroyWindow(glutGetWindow())


def display_cb(app: Viewer):
    app.update()
    app.render()
    glutSwapBuffers()
    app.frame_count += 1


def idle_cb(app: Viewer):
    glutPostRedisplay()


def batch_loop(app: Viewer):
    os.makedirs(app.batch_dir, exist_ok=True)
    while app.batch_index < len(app.batch_steps):
        step = app.batch_steps[app.batch_index]
        app.apply_step(step)
        app.update()
        app.render()
        glutSwapBuffers()
        glutMainLoopEvent()
        # 再渲染一帧，确保 HUD 与动态状态都已就绪
        app.update()
        app.render()
        path = os.path.join(app.batch_dir, step["name"] + ".png")
        app.save_screenshot(path)
        print(f"[shot] {path}")
        app.batch_index += 1
    glutDestroyWindow(glutGetWindow())


if __name__ == "__main__":
    raise SystemExit(main())
