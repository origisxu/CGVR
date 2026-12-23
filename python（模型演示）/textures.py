"""
textures.py —— 程序化生成实验所需的纹理素材

生成内容
--------
* planet_day.png      2048×1024  星球表面（海洋/大陆/极冠/云层）——球面贴图
* planet_clouds.png   2048×1024  云层灰度图（着色器中与地表混合）
* nebula.png          2048×1024  星空穹顶（万花筒式星空 + 星云）—— Unity 天穹
* stone.png           512×512    石台纹理
* gold.png            512×512    金柱纹理
* jade.png            512×512    玉盘纹理
* wood.png            512×512    供桌木纹
* rune.png            512×512    玉盘上的发光符文（自发光贴图）
* banner.png          1024×1024  锦帘（“汉诺塔”标题与规则）
* glow.png            256×256    径向渐变光斑（粒子/光晕）
* ui_panel.png        256×256    九宫格面板底图
* vignette.png        1024×576  暗角遮罩

所有纹理使用固定随机种子，可重复生成。

用法::

    python textures.py            # 生成并同步到 Unity 工程
    python textures.py --no-unity
"""

from __future__ import annotations

import argparse
import math
import os
import shutil

import numpy as np
from PIL import Image, ImageDraw, ImageFilter, ImageFont

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.join(HERE, "assets", "textures")
UNITY = os.path.abspath(os.path.join(HERE, "..", "unity", "HanoiOfStars", "Assets", "Resources", "Textures"))

FONT_BOLD = r"C:\Windows\Fonts\msyhbd.ttc"
FONT_REG = r"C:\Windows\Fonts\msyh.ttc"
FONT_FALLBACK = r"C:\Windows\Fonts\simhei.ttf"


# ---------------------------------------------------------------------------
# 噪声工具
# ---------------------------------------------------------------------------
def _value_noise(h: int, w: int, cells: int, seed: int) -> np.ndarray:
    """双线性插值的 value noise，返回 [0,1] 的 (h,w) 数组。"""
    rng = np.random.default_rng(seed)
    g = rng.random((cells + 1, 2 * cells + 1)).astype(np.float32)
    ys = np.linspace(0, cells, h, endpoint=False, dtype=np.float32)
    xs = np.linspace(0, 2 * cells, w, endpoint=False, dtype=np.float32)
    y0 = np.floor(ys).astype(int)
    x0 = np.floor(xs).astype(int)
    ty = (ys - y0)[:, None]
    tx = (xs - x0)[None, :]
    ty = ty * ty * (3 - 2 * ty)
    tx = tx * tx * (3 - 2 * tx)
    a = g[y0][:, x0]
    b = g[y0][:, x0 + 1]
    c = g[y0 + 1][:, x0]
    d = g[y0 + 1][:, x0 + 1]
    top = a + (b - a) * tx
    bot = c + (d - c) * tx
    return top + (bot - top) * ty


def fbm(h: int, w: int, octaves: int = 6, base_cells: int = 4, seed: int = 1,
        persistence: float = 0.55) -> np.ndarray:
    """分形布朗运动噪声，返回归一化到 [0,1] 的数组。"""
    out = np.zeros((h, w), dtype=np.float32)
    amp = 1.0
    total = 0.0
    cells = base_cells
    for o in range(octaves):
        out += amp * _value_noise(h, w, cells, seed + o * 131)
        total += amp
        amp *= persistence
        cells *= 2
    out /= total
    lo, hi = out.min(), out.max()
    return (out - lo) / max(hi - lo, 1e-6)


def _to_img(arr: np.ndarray) -> Image.Image:
    a = np.clip(arr, 0, 255).astype(np.uint8)
    return Image.fromarray(a, "RGB" if a.ndim == 3 else "L")


def _smoothstep(e0, e1, x):
    t = np.clip((x - e0) / (e1 - e0), 0, 1)
    return t * t * (3 - 2 * t)


# ---------------------------------------------------------------------------
# 星球
# ---------------------------------------------------------------------------
def make_planet(out_dir: str) -> None:
    W, H = 2048, 1024
    rng = np.random.default_rng(7)

    # 大陆：低频 fbm 阈值化；纬度方向做一点拉伸模拟极地收缩
    cont = fbm(H, W, octaves=7, base_cells=3, seed=11)
    detail = fbm(H, W, octaves=5, base_cells=12, seed=23)
    elev = cont * 0.78 + detail * 0.22
    lat = np.linspace(0, 1, H)[:, None]
    polar = np.exp(-((lat - 0.5) ** 2) / (2 * 0.36 ** 2))
    elev = elev * (0.55 + 0.45 * polar)

    sea = 0.50
    land = elev > sea
    depth = np.clip((sea - elev) / sea, 0, 1)
    height = np.clip((elev - sea) / (1 - sea), 0, 1)

    img = np.zeros((H, W, 3), dtype=np.float32)
    # 海洋：深蓝 -> 近岸青
    img[..., 0] = 4 + 18 * (1 - depth)
    img[..., 1] = 18 + 58 * (1 - depth)
    img[..., 2] = 52 + 92 * (1 - depth)
    # 陆地：沙滩 -> 草原 -> 森林 -> 高原 -> 雪
    land_col = np.zeros_like(img)
    land_col[..., 0] = 70 + 120 * height
    land_col[..., 1] = 96 + 70 * height
    land_col[..., 2] = 52 + 34 * height
    forest = _smoothstep(0.12, 0.45, height)[..., None]
    land_col = land_col * (1 - 0.35 * forest) + np.array([30, 62, 34], np.float32) * 0.35 * forest
    snow = _smoothstep(0.72, 0.9, height)[..., None]
    land_col = land_col * (1 - snow) + np.array([232, 238, 245], np.float32) * snow
    img = np.where(land[..., None], land_col, img)

    # 极冠
    ice = 0.9 * _smoothstep(0.86, 0.94, np.abs(lat - 0.5) * 2) * _smoothstep(0.35, 0.6, fbm(H, W, 4, 8, 31))
    ice = ice[..., None]
    img = img * (1 - ice) + np.array([236, 244, 252], np.float32) * ice

    # 大气散射：赤道偏亮一点
    img += (np.array([12, 24, 40], np.float32) * (1 - np.abs(lat - 0.5) * 1.2)[..., None]).clip(0)

    # 云层灰度
    cloud = fbm(H, W, octaves=6, base_cells=6, seed=41)
    cloud = _smoothstep(0.52, 0.78, cloud) * 0.92
    band = 0.65 + 0.35 * np.sin(lat * math.pi * 6.0) ** 2
    cloud = np.clip(cloud * band, 0, 0.92)
    clouds = (cloud * 255).astype(np.uint8)

    Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB").save(
        os.path.join(out_dir, "planet_day.png"))
    Image.fromarray(clouds, "L").convert("RGB").save(os.path.join(out_dir, "planet_clouds.png"))

    # 星空穹顶：黑底 + 星点 + 星云
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    neb = fbm(H, W, octaves=6, base_cells=3, seed=77)
    neb2 = fbm(H, W, octaves=5, base_cells=5, seed=91)
    dome = np.zeros((H, W, 3), dtype=np.float32)
    dome[..., 0] = 8 + 55 * neb ** 2.2 + 22 * neb2 ** 3
    dome[..., 1] = 6 + 28 * neb ** 2.4 + 40 * neb2 ** 3
    dome[..., 2] = 22 + 85 * neb ** 2.0 + 70 * neb2 ** 2.6
    # 银河带
    band = np.exp(-((yy / H - 0.52 + 0.06 * np.sin(xx / W * 6.28)) ** 2) / (2 * 0.055 ** 2))
    dome += band[..., None] * np.array([46, 52, 78], np.float32) * (0.4 + 0.6 * neb)[..., None]

    # 只保留极少量、极暗的星点作为纹理细节；真实星点由 Unity 粒子系统绘制，
    # 避免大球面放大贴图时出现方块状星星。
    stars = np.zeros((H, W), dtype=np.float32)
    for _ in range(320):
        x = rng.integers(0, W)
        y = rng.integers(0, H)
        b = rng.random() ** 3
        stars[y, x] += 0.25 + 0.35 * b
    stars = np.clip(stars, 0, 0.7)
    dome += stars[..., None] * np.array([200, 215, 245], np.float32)
    Image.fromarray(np.clip(dome, 0, 255).astype(np.uint8), "RGB").save(
        os.path.join(out_dir, "nebula.png"))


# ---------------------------------------------------------------------------
# 材质纹理
# ---------------------------------------------------------------------------
def make_stone(out_dir: str) -> None:
    W = H = 512
    n = fbm(H, W, 6, 4, 5)
    n2 = fbm(H, W, 4, 24, 6)
    v = 92 + 44 * n + 12 * n2
    rgb = np.stack([v * 0.98, v * 1.0, v * 1.08], axis=-1)
    # 裂纹
    crack = 1 - np.abs(fbm(H, W, 5, 8, 9) - 0.5) * 2
    crack = _smoothstep(0.93, 1.0, crack)
    rgb *= (1 - 0.45 * crack[..., None])
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, "stone.png"))


def make_gold(out_dir: str) -> None:
    W = H = 512
    base = fbm(H, W, 5, 12, 15)
    brushed = _value_noise(H, W, 48, 16)
    v = 0.72 + 0.28 * base
    rgb = np.stack([215 * v, 168 * v + 18 * brushed, 62 * v], axis=-1)
    # 横向高光条纹
    stripe = 0.5 + 0.5 * np.sin(np.linspace(0, 26 * math.pi, H))[:, None]
    rgb += (stripe * 22)[..., None]
    # 深色刻线
    line = 1 - np.abs(fbm(H, W, 4, 6, 18) - 0.5) * 2
    line = _smoothstep(0.95, 1.0, line)
    rgb *= (1 - 0.35 * line[..., None])
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, "gold.png"))


def make_jade(out_dir: str) -> None:
    W = H = 512
    n = fbm(H, W, 6, 5, 25)
    vein = 1 - np.abs(fbm(H, W, 5, 9, 26) - 0.5) * 2
    vein = _smoothstep(0.9, 1.0, vein)
    rgb = np.stack([42 + 26 * n, 132 + 58 * n, 108 + 42 * n], axis=-1)
    rgb = rgb * (1 - 0.3 * vein[..., None]) + np.array([200, 240, 220], np.float32) * 0.25 * vein[..., None]
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, "jade.png"))


def make_wood(out_dir: str) -> None:
    W = H = 512
    n = fbm(H, W, 4, 6, 35)
    grain = 0.5 + 0.5 * np.sin(np.linspace(0, 18 * math.pi, H))[:, None]
    v = 0.6 + 0.3 * n + 0.1 * grain
    rgb = np.stack([112 * v, 68 * v, 36 * v], axis=-1)
    Image.fromarray(np.clip(rgb, 0, 255).astype(np.uint8), "RGB").save(os.path.join(out_dir, "wood.png"))


def make_rune(out_dir: str) -> None:
    """玉盘顶面的发光符文（自发光贴图）。"""
    W = H = 512
    img = Image.new("RGB", (W, H), (0, 0, 0))
    d = ImageDraw.Draw(img)
    rng = np.random.default_rng(3)
    cx, cy = W // 2, H // 2
    d.ellipse([28, 28, W - 28, H - 28], outline=(40, 120, 100), width=6)
    d.ellipse([70, 70, W - 70, H - 70], outline=(30, 90, 80), width=3)
    for k in range(12):
        a0 = k * math.pi / 6
        a1 = a0 + math.pi / 6 - 0.06
        r = 196
        pts = []
        for t in np.linspace(a0, a1, 8):
            rr = r + rng.integers(-4, 5)
            pts.append((cx + rr * math.cos(t), cy + rr * math.sin(t)))
        d.line(pts, fill=(90, 220, 180), width=4)
    # 随机符文笔画
    for _ in range(40):
        a = rng.random() * math.tau
        r0 = 110 + rng.random() * 60
        x0 = cx + r0 * math.cos(a)
        y0 = cy + r0 * math.sin(a)
        n = rng.integers(2, 5)
        pts = [(x0, y0)]
        for _ in range(n):
            x0 += rng.normal(0, 12)
            y0 += rng.normal(0, 12)
            pts.append((x0, y0))
        d.line(pts, fill=(70, 200, 165), width=3)
    img = img.filter(ImageFilter.GaussianBlur(1.2))
    img.save(os.path.join(out_dir, "rune.png"))


def make_glow(out_dir: str) -> None:
    W = H = 256
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    r = np.sqrt((xx - W / 2) ** 2 + (yy - H / 2) ** 2) / (W / 2)
    a = np.clip(1 - r, 0, 1) ** 2.6
    rgb = np.stack([a * 255, a * 235, a * 190], axis=-1)
    Image.fromarray(rgb.astype(np.uint8), "RGB").save(os.path.join(out_dir, "glow.png"))


def make_panel(out_dir: str) -> None:
    W = H = 128
    img = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    d.rounded_rectangle([0, 0, W - 1, H - 1], radius=14, fill=(10, 16, 30, 225),
                        outline=(212, 175, 96, 255), width=2)
    img.save(os.path.join(out_dir, "ui_panel.png"))


def make_vignette(out_dir: str) -> None:
    W, H = 1024, 576
    yy, xx = np.mgrid[0:H, 0:W].astype(np.float32)
    nx = (xx - W / 2) / (W / 2)
    ny = (yy - H / 2) / (H / 2)
    r = np.sqrt(nx * nx + ny * ny)
    a = np.clip((r - 0.55) / 0.8, 0, 1) ** 2
    rgb = np.stack([np.zeros_like(a), np.zeros_like(a), np.zeros_like(a)], axis=-1)
    img = Image.fromarray(np.dstack([rgb, a * 255]).astype(np.uint8), "RGBA")
    img.save(os.path.join(out_dir, "vignette.png"))


def make_banner(out_dir: str) -> None:
    """锦帘：深红丝绢 + 金色云纹边框 + “汉诺塔”标题与规则。"""
    W, H = 1024, 1024
    rng = np.random.default_rng(9)
    base = fbm(H, W, 5, 6, 55)
    img = np.zeros((H, W, 3), dtype=np.float32)
    img[..., 0] = 110 + 40 * base
    img[..., 1] = 18 + 14 * base
    img[..., 2] = 26 + 16 * base
    # 织纹
    weave = (0.5 + 0.5 * np.sin(np.arange(W) * math.pi / 3))[None, :, None] * 10
    img += weave
    im = Image.fromarray(np.clip(img, 0, 255).astype(np.uint8), "RGB")
    d = ImageDraw.Draw(im)
    gold = (222, 184, 92)
    d.rectangle([22, 22, W - 22, H - 22], outline=gold, width=6)
    d.rectangle([40, 40, W - 40, H - 40], outline=(150, 110, 50), width=2)
    # 四角云纹
    for (cx, cy, sx, sy) in [(70, 70, 1, 1), (W - 70, 70, -1, 1), (70, H - 70, 1, -1), (W - 70, H - 70, -1, -1)]:
        for r in (26, 44, 62):
            d.arc([cx - r, cy - r, cx + r, cy + r], 0 if sx * sy > 0 else 180, 90 if sx * sy > 0 else 270,
                  fill=gold, width=3)
    def font(sz, bold=True):
        path = FONT_BOLD if bold else FONT_REG
        try:
            return ImageFont.truetype(path, sz, index=0)
        except Exception:
            return ImageFont.truetype(FONT_FALLBACK, sz)

    title = "汉 诺 塔"
    f1 = font(110)
    tw = d.textlength(title, font=f1)
    # 竖排标题改为横排大字 + 半透明描边
    for dx, dy in [(-3, 0), (3, 0), (0, -3), (0, 3)]:
        d.text(((W - tw) / 2 + dx, 120 + dy), title, font=f1, fill=(120, 70, 20))
    d.text(((W - tw) / 2, 120), title, font=f1, fill=gold)

    lines = [
        ("夺 宝 规 则", 46, True, 320),
        ("一、每次只可取一根金柱顶端的玉盘", 30, False, 420),
        ("二、大盘不可置于小盘之上", 30, False, 480),
        ("三、将全部玉盘移至最右金柱", 30, False, 540),
        ("四、步数愈少，评定愈高", 30, False, 600),
        ("—— 星海庙宇 · 守塔者留", 28, False, 700),
    ]
    for text, sz, bold, y in lines:
        f = font(sz, bold)
        w = d.textlength(text, font=f)
        x = (W - w) / 2
        if bold:
            d.text((x + 2, y + 2), text, font=f, fill=(90, 50, 10))
        d.text((x, y), text, font=f, fill=(238, 216, 158))
    # 底部流苏
    for i in range(0, W, 16):
        d.line([(i, H - 24), (i, H - 4)], fill=gold, width=2)
    im.filter(ImageFilter.GaussianBlur(0.6)).save(os.path.join(out_dir, "banner.png"))


# ---------------------------------------------------------------------------
def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--no-unity", action="store_true")
    args = ap.parse_args()
    os.makedirs(OUT, exist_ok=True)
    make_planet(OUT)
    make_stone(OUT)
    make_gold(OUT)
    make_jade(OUT)
    make_wood(OUT)
    make_rune(OUT)
    make_glow(OUT)
    make_panel(OUT)
    make_vignette(OUT)
    make_banner(OUT)
    names = sorted(f for f in os.listdir(OUT) if f.endswith(".png"))
    print(f"生成 {len(names)} 张纹理 -> {OUT}")
    for n in names:
        print(f"  {n:<22} {os.path.getsize(os.path.join(OUT, n)) / 1024:.1f} KB")
    if not args.no_unity:
        os.makedirs(UNITY, exist_ok=True)
        for n in names:
            shutil.copy2(os.path.join(OUT, n), os.path.join(UNITY, n))
        print(f"已同步到 Unity: {UNITY}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
