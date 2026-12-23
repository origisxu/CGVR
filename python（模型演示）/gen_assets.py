"""
gen_assets.py —— 生成实验所需的 OBJ 网格资产

用法::

    python gen_assets.py            # 生成到 python/assets/obj，并同步到 Unity 工程
    python gen_assets.py --no-unity # 只生成到本地

生成清单
--------
* sphere30x20.obj    任务 1 示例（m=30, n=20）
* sphere60x40.obj    中等精度球面（GLUT 渲染 / 星球表面）
* sphere120x60.obj   高精度球面（Unity 远景星球）
* cylinder32x1.obj   圆柱面（32 段，单层高度）
* cylinder48x1.obj   圆柱面（48 段，单层高度）
* cylinder64x8.obj   圆柱面（64×8，多段高度，用于装饰柱）
"""

from __future__ import annotations

import argparse
import json
import os
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mesh_lib  # noqa: E402

HERE = os.path.dirname(os.path.abspath(__file__))
OUT_DIR = os.path.join(HERE, "assets", "obj")
UNITY_DIR = os.path.abspath(os.path.join(HERE, "..", "unity", "HanoiOfStars",
                                                 "Assets", "Resources", "Models"))

SPECS = [
    ("sphere", 30, 20),
    ("sphere", 60, 40),
    ("sphere", 120, 60),
    ("cylinder", 32, 1),
    ("cylinder", 48, 1),
    ("cylinder", 64, 8),
]


def main() -> int:
    ap = argparse.ArgumentParser(description="生成球面/圆柱面 OBJ 网格")
    ap.add_argument("--no-unity", action="store_true", help="不复制到 Unity 工程")
    args = ap.parse_args()

    os.makedirs(OUT_DIR, exist_ok=True)
    rows = []
    for kind, a, b in SPECS:
        if kind == "sphere":
            path, mesh = mesh_lib.sphere_mesh(a, b, out_dir=OUT_DIR, return_mesh=True)
        else:
            path, mesh = mesh_lib.cylindar_mesh(a, b, out_dir=OUT_DIR, return_mesh=True)

        st = mesh.stats()
        closed, bad = mesh_lib.check_closed(mesh)
        vol = mesh_lib.signed_volume(mesh)
        st.update(
            file=os.path.basename(path),
            bytes=os.path.getsize(path),
            closed=closed,
            boundary_edges=len(bad),
            signed_volume=round(vol, 6),
        )
        rows.append(st)
        print(f"[OK] {st['file']:<22} V={st['vertices']:5d} F={st['faces']:5d} "
              f"Tri={st['triangles']:6d} closed={closed} vol={vol:.6f}")

    with open(os.path.join(OUT_DIR, "mesh_stats.json"), "w", encoding="utf-8") as fp:
        json.dump(rows, fp, ensure_ascii=False, indent=2)

    if not args.no_unity:
        os.makedirs(UNITY_DIR, exist_ok=True)
        for st in rows:
            src = os.path.join(OUT_DIR, st["file"])
            dst = os.path.join(UNITY_DIR, st["file"])
            shutil.copy2(src, dst)
        print(f"\n已同步 {len(rows)} 个 OBJ 到 Unity: {UNITY_DIR}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
