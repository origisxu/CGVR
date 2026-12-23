"""
test_mesh_lib.py —— 任务 1/2 的单元测试

运行::

    .venv\\Scripts\\python.exe -m unittest discover -s tests -v
"""

from __future__ import annotations

import math
import os
import sys
import tempfile
import unittest

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
import mesh_lib  # noqa: E402


class TestSphereMesh(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mesh_test_")

    def test_counts_and_file_name(self):
        m, n = 30, 20
        path, mesh = mesh_lib.sphere_mesh(m, n, out_dir=self.tmp, return_mesh=True)
        self.assertTrue(path.endswith("sphere30x20.obj"))
        self.assertTrue(os.path.isfile(path))
        cols = m + 1
        self.assertEqual(mesh.vertex_count, (n - 1) * cols + 2 * cols)
        self.assertEqual(mesh.face_count, m * (n - 2) + 2 * m)
        self.assertEqual(len(mesh.triangles()), 2 * m * (n - 1))
        self.assertEqual(mesh.stats()["quads"], m * (n - 2))
        self.assertEqual(mesh.stats()["tris_faces"], 2 * m)

    def test_radius_and_axis(self):
        _, mesh = mesh_lib.sphere_mesh(24, 16, out_dir=self.tmp, return_mesh=True)
        r = np.linalg.norm(mesh.positions, axis=1)
        np.testing.assert_allclose(r, 1.0, atol=1e-9)
        # 极点
        north = mesh.positions[mesh.normals[:, 2] > 0.99]
        south = mesh.positions[mesh.normals[:, 2] < -0.99]
        np.testing.assert_allclose(north[:, 2], 1.0, atol=1e-9)
        np.testing.assert_allclose(south[:, 2], -1.0, atol=1e-9)
        np.testing.assert_allclose(north[:, :2], 0.0, atol=1e-9)

    def test_closed_and_outward(self):
        _, mesh = mesh_lib.sphere_mesh(30, 20, out_dir=self.tmp, return_mesh=True)
        closed, bad = mesh_lib.check_closed(mesh)
        self.assertTrue(closed, f"存在 {len(bad)} 条边界边")
        vol = mesh_lib.signed_volume(mesh)
        self.assertAlmostEqual(vol, 4.0 / 3.0 * math.pi, delta=0.08)  # 离散多面体内接于球，体积略小
        # 逻辑网格欧拉示性数 V-E+F=2
        welded = mesh_lib.weld(mesh)
        st = welded.stats()
        self.assertEqual(st["euler"], 2)

    def test_uv_range(self):
        _, mesh = mesh_lib.sphere_mesh(10, 8, out_dir=self.tmp, return_mesh=True)
        self.assertGreaterEqual(mesh.texcoords[:, 0].min(), 0.0)
        self.assertLessEqual(mesh.texcoords[:, 0].max(), 1.0 + 1e-12)
        self.assertGreaterEqual(mesh.texcoords[:, 1].min(), 0.0)
        self.assertLessEqual(mesh.texcoords[:, 1].max(), 1.0 + 1e-12)

    def test_invalid_params(self):
        with self.assertRaises(ValueError):
            mesh_lib.sphere_mesh(2, 5, out_dir=self.tmp)
        with self.assertRaises(ValueError):
            mesh_lib.sphere_mesh(8, 1, out_dir=self.tmp)


class TestCylinderMesh(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mesh_test_")

    def test_counts(self):
        seg, hs = 32, 1
        path, mesh = mesh_lib.cylindar_mesh(seg, hs, out_dir=self.tmp, return_mesh=True)
        self.assertTrue(path.endswith("cylinder32x1.obj"))
        self.assertEqual(mesh.vertex_count, (hs + 1) * (seg + 1) + 2)
        self.assertEqual(mesh.face_count, seg * hs + 2 * seg)
        self.assertEqual(len(mesh.triangles()), 2 * seg * hs + 2 * seg)

    def test_geometry(self):
        seg, hs = 48, 4
        _, mesh = mesh_lib.cylindar_mesh(seg, hs, out_dir=self.tmp, return_mesh=True)
        xy = np.linalg.norm(mesh.positions[: (hs + 1) * (seg + 1), :2], axis=1)
        np.testing.assert_allclose(xy, 1.0, atol=1e-9)
        z = mesh.positions[:, 2]
        self.assertAlmostEqual(z.min(), 0.0)
        self.assertAlmostEqual(z.max(), 1.0)
        closed, bad = mesh_lib.check_closed(mesh)
        self.assertTrue(closed, f"存在 {len(bad)} 条边界边")
        # 32 边形近似圆面积 π
        vol = mesh_lib.signed_volume(mesh)
        self.assertAlmostEqual(vol, seg / 2.0 * math.sin(2 * math.pi / seg), places=9)

    def test_alias(self):
        self.assertIs(mesh_lib.cylindar_mesh, mesh_lib.cylinder_mesh)


class TestReadMesh(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="mesh_read_")

    def test_roundtrip(self):
        path = mesh_lib.sphere_mesh(12, 8, out_dir=self.tmp)
        mesh = mesh_lib.read_mesh(path, center=False)
        self.assertEqual(mesh.vertex_count, (7) * 13 + 2 * 13)
        self.assertEqual(mesh.face_count, 12 * 6 + 24)
        self.assertEqual(len(mesh.normals), mesh.vertex_count)
        self.assertEqual(len(mesh.texcoords), mesh.vertex_count)
        self.assertEqual(len(mesh.face_uvs), mesh.face_count)
        self.assertEqual(len(mesh.face_normals), mesh.face_count)
        self.assertTrue(mesh.positions.min() >= -1.0001)
        self.assertTrue(mesh.positions.max() <= 1.0001)

    def test_triangulate_and_center(self):
        path = mesh_lib.cylindar_mesh(16, 2, out_dir=self.tmp)
        mesh = mesh_lib.read_mesh(path, triangulate=True, center=True)
        self.assertTrue(all(len(f) == 3 for f in mesh.faces))
        lo, hi = mesh.bounds()
        np.testing.assert_allclose((lo + hi) / 2, 0.0, atol=1e-9)

    def test_negative_indices_and_polygons(self):
        path = os.path.join(self.tmp, "neg.obj")
        with open(path, "w", encoding="utf-8") as fp:
            fp.write(
                "v 0 0 0\nv 1 0 0\nv 1 1 0\nv 0 1 0\n"
                "vt 0 0\nvt 1 0\nvt 1 1\nvt 0 1\n"
                "vn 0 0 1\n"
                "f -4/-4/1 -3/-3/1 -2/-2/1 -1/-1/1\n"
                "f 1 2 3\n"
            )
        mesh = mesh_lib.read_mesh(path, center=False)
        self.assertEqual(mesh.face_count, 2)
        self.assertEqual(mesh.faces[0], (0, 1, 2, 3))
        self.assertEqual(len(mesh.triangles()), 2 + 1)
        self.assertEqual(len(mesh.face_uvs), 2)
        self.assertEqual(len(mesh.face_normals), 2)

    def test_missing_file(self):
        with self.assertRaises(FileNotFoundError):
            mesh_lib.read_mesh(os.path.join(self.tmp, "nope.obj"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
