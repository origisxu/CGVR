using UnityEngine;
using UnityEngine.Rendering;

namespace StarHanoi
{
    [System.Serializable]
    public class WorldRefs
    {
        public Transform Root;
        public Camera Camera;
        public CameraRig Rig;
        public Transform Altar;
        public Transform DiskRoot;
        public Pillar[] Pillars;
        public Effects Effects;
        public Transform Banner;
        public Transform Gate;
        public Transform RelicAnchor;
    }

    /// <summary>
    /// 程序化搭建“星海庙宇”场景：星空穹顶、蓝色星球、浮空石台、庙宇列柱、
    /// 供桌、三根金柱、锦帘、星门、火盆、粒子与灯光。
    /// 所有模型均来自 Resources/Models（OBJ，由 Python / Blender 生成）。
    /// </summary>
    public static class WorldBuilder
    {
        public static WorldRefs Build(Transform owner)
        {
            var refs = new WorldRefs();

            var root = new GameObject("World").transform;
            root.SetParent(owner, false);
            refs.Root = root;

            ConfigureRenderSettings();

            // ---- 材质 -----------------------------------------------------
            var stone = MeshLibrary.Solid("stone", new Color(0.62f, 0.64f, 0.70f), "stone.png", 0.05f, 0.22f);
            var stoneDark = MeshLibrary.Solid("stoneDark", new Color(0.34f, 0.36f, 0.42f), "stone.png", 0.05f, 0.18f);
            var gold = MeshLibrary.Solid("gold", new Color(0.98f, 0.80f, 0.40f), "gold.png", 0.85f, 0.62f);
            var wood = MeshLibrary.Solid("wood", new Color(0.72f, 0.48f, 0.30f), "wood.png", 0.08f, 0.30f);
            var ringMat = MeshLibrary.Custom("PillarRing", "StarSea/Additive", new Color(1f, 0.78f, 0.32f), "glow.png", 1.6f);

            BuildSpace(refs, root);
            BuildTemple(refs, root, stone, stoneDark, gold, wood, ringMat);
            BuildPillars(refs, root, gold, ringMat);
            BuildBanner(refs, root);
            BuildGate(refs, root, stone);
            BuildBraziers(root, gold);
            BuildLights(root);

            // 玉盘根节点
            var diskRoot = new GameObject("Disks").transform;
            diskRoot.SetParent(root, false);
            refs.DiskRoot = diskRoot;

            BuildCamera(refs, owner);

            var fxGo = new GameObject("FX");
            var fx = fxGo.AddComponent<Effects>();
            refs.Effects = fx;
            var relicAnchor = new GameObject("RelicAnchor").transform;
            relicAnchor.SetParent(root, false);
            relicAnchor.position = new Vector3(0f, 1.1f, 1.2f);
            refs.RelicAnchor = relicAnchor;
            fx.Build(root, new Vector3(0f, 0.6f, 5f), relicAnchor.position);

            return refs;
        }

        private static void ConfigureRenderSettings()
        {
            RenderSettings.ambientMode = AmbientMode.Trilight;
            RenderSettings.ambientSkyColor = new Color(0.17f, 0.22f, 0.36f);
            RenderSettings.ambientEquatorColor = new Color(0.08f, 0.10f, 0.17f);
            RenderSettings.ambientGroundColor = new Color(0.02f, 0.025f, 0.04f);
            RenderSettings.ambientIntensity = 1f;
            RenderSettings.skybox = null;
            RenderSettings.fog = true;
            RenderSettings.fogMode = FogMode.ExponentialSquared;
            RenderSettings.fogDensity = 0.0075f;
            RenderSettings.fogColor = new Color(0.02f, 0.028f, 0.055f);

            QualitySettings.shadowDistance = 45f;
            QualitySettings.shadowResolution = ShadowResolution.High;
            QualitySettings.antiAliasing = 4;
            QualitySettings.vSyncCount = 1;
        }

        private static void BuildSpace(WorldRefs refs, Transform root)
        {
            var space = new GameObject("Space").transform;
            space.SetParent(root, false);

            var skyMat = MeshLibrary.Custom("SkyDome", "StarSea/SkyDome", Color.white, "nebula.png", 0.85f);
            var sky = MeshLibrary.Spawn("sphere60x40", space, skyMat, Vector3.zero,
                new Vector3(170f, 170f, 170f), castShadows: false, receiveShadows: false);
            if (sky != null) sky.name = "SkyDome";

            var planetMat = MeshLibrary.Solid("planet", Color.white, "planet_day.png", 0f, 0.25f,
                new Color(0.55f, 0.72f, 1f), 0.45f);
            var planet = MeshLibrary.Spawn("sphere120x60", space, planetMat,
                new Vector3(-26f, 17f, 50f), new Vector3(7.5f, 7.5f, 7.5f),
                castShadows: false, receiveShadows: false);
            if (planet != null)
            {
                planet.name = "Planet";
                planet.AddComponent<PlanetSpin>();
            }

            var atmoMat = MeshLibrary.Custom("Atmosphere", "StarSea/Atmosphere",
                new Color(0.35f, 0.62f, 1f), null, 1f, 1.8f);
            var atmo = MeshLibrary.Spawn("sphere120x60", space, atmoMat,
                new Vector3(-26f, 17f, 50f), new Vector3(7.9f, 7.9f, 7.9f),
                castShadows: false, receiveShadows: false);
            if (atmo != null)
            {
                atmo.name = "PlanetAtmosphere";
                var spin = atmo.AddComponent<PlanetSpin>();
                spin.Speed = 0f;
                spin.BobAmplitude = 0f;
            }
        }

        private static void BuildTemple(WorldRefs refs, Transform root, Material stone, Material stoneDark,
                                        Material gold, Material wood, Material ringMat)
        {
            var env = new GameObject("Temple").transform;
            env.SetParent(root, false);

            // 浮空石台（三层，由我们的圆柱面网格缩放而成）
            MeshLibrary.Spawn("cylinder64x8", env, stone, Vector3.zero, new Vector3(6.5f, 6.5f, 0.6f));
            MeshLibrary.Spawn("cylinder32x1", env, stoneDark, new Vector3(0f, -0.85f, 0f), new Vector3(5.3f, 5.3f, 1.1f));
            MeshLibrary.Spawn("cylinder32x1", env, stoneDark, new Vector3(0f, -2.15f, 0f), new Vector3(3.4f, 3.4f, 1.4f));

            // 供桌（Blender 模型）
            var altar = MeshLibrary.Spawn("Blender/altar", env, wood, new Vector3(0f, GameConfig.PlatformTopY, 0f),
                new Vector3(GameConfig.AltarScale, GameConfig.AltarScale, GameConfig.AltarScale));
            if (altar != null) refs.Altar = altar.transform;

            // 庙宇列柱：只放在后方，避免遮挡相机
            float[] angles = { 32f, 66f, 100f, 134f, 158f };
            foreach (float a in angles)
            {
                float rad = a * Mathf.Deg2Rad;
                Vector3 p = new Vector3(Mathf.Cos(rad) * 6.6f, GameConfig.PlatformTopY, Mathf.Sin(rad) * 6.6f);
                MeshLibrary.Spawn("cylinder32x1", env, stone, p + new Vector3(0f, 0f, 0f),
                    new Vector3(0.22f, 0.22f, 3.8f));
                MeshLibrary.Spawn("cylinder32x1", env, stone, p + new Vector3(0f, -0.05f, 0f),
                    new Vector3(0.36f, 0.36f, 0.32f));
                MeshLibrary.Spawn("cylinder32x1", env, stone, p + new Vector3(0f, 3.76f, 0f),
                    new Vector3(0.36f, 0.36f, 0.20f));
                MeshLibrary.Spawn("sphere30x20", env, gold, p + new Vector3(0f, 4.02f, 0f),
                    new Vector3(0.18f, 0.18f, 0.18f));
            }

            // 供桌前的两道栏杆
            for (int side = -1; side <= 1; side += 2)
            {
                for (int i = 0; i < 3; i++)
                {
                    Vector3 p = new Vector3(side * 2.4f, GameConfig.PlatformTopY, -1.55f + i * 1.1f);
                    MeshLibrary.Spawn("cylinder32x1", env, gold, p, new Vector3(0.05f, 0.05f, 0.55f));
                    MeshLibrary.Spawn("sphere30x20", env, gold, p + new Vector3(0f, 0.57f, 0f),
                        new Vector3(0.09f, 0.09f, 0.09f));
                }
            }
        }

        private static void BuildPillars(WorldRefs refs, Transform root, Material gold, Material ringMat)
        {
            refs.Pillars = new Pillar[GameConfig.PegCount];

            for (int i = 0; i < GameConfig.PegCount; i++)
            {
                var go = new GameObject($"Pillar_{i + 1}");
                go.transform.SetParent(root, false);
                go.transform.position = GameConfig.PegPosition(i);

                var pillar = go.AddComponent<Pillar>();
                pillar.Index = i;
                pillar.BaseColor = GameConfig.Gold;

                // 每根柱子使用独立材质，选中时只让当前柱发光
                var shaftMat = new Material(gold) { name = $"gold_pillar_{i}" };
                var shaft = MeshLibrary.Spawn("cylinder64x8", go.transform, shaftMat,
                    new Vector3(0f, 0.08f, 0f), new Vector3(0.095f, 0.095f, GameConfig.PegHeight));
                MeshLibrary.Spawn("cylinder32x1", go.transform, gold,
                    Vector3.zero, new Vector3(0.30f, 0.30f, 0.09f));
                MeshLibrary.Spawn("cylinder32x1", go.transform, gold,
                    new Vector3(0f, 2.66f, 0f), new Vector3(0.17f, 0.17f, 0.10f));
                MeshLibrary.Spawn("sphere30x20", go.transform, gold,
                    new Vector3(0f, 2.80f, 0f), new Vector3(0.14f, 0.14f, 0.14f));

                // 选中光晕：面向相机的叠加光斑（水平圆环从低角度看会退化成一条线）
                var ring = GameObject.CreatePrimitive(PrimitiveType.Quad);
                ring.name = "SelectGlow";
                var ringCollider = ring.GetComponent<Collider>();
                if (ringCollider != null) Object.Destroy(ringCollider);
                ring.transform.SetParent(go.transform, false);
                ring.transform.localPosition = new Vector3(0f, 1.35f, 0f);
                ring.transform.localScale = new Vector3(1.5f, 2.0f, 1f);
                var ringRenderer = ring.GetComponent<Renderer>();
                ringRenderer.sharedMaterial = ringMat;
                ringRenderer.shadowCastingMode = ShadowCastingMode.Off;
                ringRenderer.receiveShadows = false;
                ring.SetActive(false);

                var capsule = go.AddComponent<CapsuleCollider>();
                capsule.center = new Vector3(0f, 1.35f, 0f);
                capsule.height = 2.8f;
                capsule.radius = 0.24f;

                var anchor = new GameObject("LabelAnchor").transform;
                anchor.SetParent(go.transform, false);
                anchor.localPosition = new Vector3(0f, 2.95f, 0f);

                pillar.Shaft = shaft != null ? shaft.GetComponentInChildren<Renderer>() : null;
                pillar.Ring = ring != null ? ring.transform : null;
                pillar.LabelAnchor = anchor;
                refs.Pillars[i] = pillar;
            }
        }

        private static void BuildBanner(WorldRefs refs, Transform root)
        {
            var go = new GameObject("Banner");
            go.transform.SetParent(root, false);
            go.transform.position = new Vector3(0f, 5.00f, 1.35f);
            go.transform.rotation = Quaternion.Euler(0f, 180f, 0f);

            var mesh = CreateBannerMesh(2.4f, 1.85f, 26, 26);
            go.AddComponent<MeshFilter>().mesh = mesh;
            var mr = go.AddComponent<MeshRenderer>();
            var mat = MeshLibrary.Custom("Banner", "StarSea/UnlitDoubleSided", Color.white, "banner.png", 1.05f);
            mr.sharedMaterial = mat;
            mr.shadowCastingMode = ShadowCastingMode.Off;
            mr.receiveShadows = false;
            go.AddComponent<BannerWave>();
            refs.Banner = go.transform;

            // 挂帘的金色横杆
            var rod = MeshLibrary.Spawn("cylinder32x1", root, MeshLibrary.Solid("goldRod", GameConfig.Gold, "gold.png", 0.8f, 0.6f),
                new Vector3(0f, 6.88f, 1.35f), new Vector3(0.045f, 0.045f, 3.0f));
            if (rod != null)
            {
                rod.transform.localRotation = Quaternion.Euler(0f, 0f, 90f) * Quaternion.Euler(-90f, 0f, 0f);
            }
            for (int i = -1; i <= 1; i += 2)
            {
                MeshLibrary.Spawn("sphere30x20", root, MeshLibrary.Solid("goldRod", GameConfig.Gold, "gold.png", 0.8f, 0.6f),
                    new Vector3(i * 1.55f, 6.88f, 1.35f), new Vector3(0.14f, 0.14f, 0.14f));
            }
        }

        private static void BuildGate(WorldRefs refs, Transform root, Material stone)
        {
            var gateMat = MeshLibrary.Solid("gateStone", new Color(0.55f, 0.58f, 0.66f), "stone.png",
                0.1f, 0.35f, new Color(0.25f, 0.6f, 1f), 0.25f);
            var gate = MeshLibrary.Spawn("Blender/gate", root, gateMat,
                new Vector3(0f, GameConfig.PlatformTopY, 5.0f), new Vector3(1.5f, 1.5f, 1.5f));
            if (gate != null)
            {
                gate.name = "StarGate";
                refs.Gate = gate.transform;
            }
        }

        private static void BuildBraziers(Transform root, Material gold)
        {
            var flameMat = MeshLibrary.Custom("Flame", "StarSea/Additive", new Color(1f, 0.6f, 0.25f), "glow.png", 1.8f);
            Vector3[] points =
            {
                new Vector3(-3.0f, 0.6f, -1.7f),
                new Vector3(3.0f, 0.6f, -1.7f),
                new Vector3(-3.0f, 0.6f, 1.9f),
                new Vector3(3.0f, 0.6f, 1.9f),
            };
            foreach (var p in points)
            {
                MeshLibrary.Spawn("cylinder32x1", root, gold, p + new Vector3(0f, 0.28f, 0f),
                    new Vector3(0.16f, 0.16f, 0.30f));
                MeshLibrary.Spawn("cylinder32x1", root, gold, p + new Vector3(0f, 0.10f, 0f),
                    new Vector3(0.05f, 0.05f, 0.24f));
                var flame = MeshLibrary.Spawn("sphere30x20", root, flameMat, p + new Vector3(0f, 0.62f, 0f),
                    new Vector3(0.18f, 0.18f, 0.26f), castShadows: false, receiveShadows: false);
                if (flame != null)
                {
                    flame.name = "Flame";
                    var spin = flame.AddComponent<PlanetSpin>();
                    spin.Speed = 0f;
                    spin.BobAmplitude = 0.02f;
                    spin.BobSpeed = 4f;
                }
            }

            var lightGo = new GameObject("BrazierLights");
            lightGo.transform.SetParent(root, false);
            foreach (var p in new[] { points[0], points[1] })
            {
                var l = new GameObject("BrazierLight").AddComponent<Light>();
                l.transform.SetParent(lightGo.transform, false);
                l.transform.position = p + new Vector3(0f, 0.9f, 0f);
                l.type = LightType.Point;
                l.color = new Color(1f, 0.62f, 0.28f);
                l.intensity = 1.1f;
                l.range = 4.5f;
                l.shadows = LightShadows.None;
            }
        }

        private static void BuildLights(Transform root)
        {
            var lights = new GameObject("Lights").transform;
            lights.SetParent(root, false);

            var sunGo = new GameObject("Sun");
            sunGo.transform.SetParent(lights, false);
            sunGo.transform.rotation = Quaternion.Euler(46f, -34f, 0f);
            var sun = sunGo.AddComponent<Light>();
            sun.type = LightType.Directional;
            sun.color = new Color(1f, 0.93f, 0.80f);
            sun.intensity = 1.22f;
            sun.shadows = LightShadows.Soft;
            sun.shadowStrength = 0.85f;
            sun.shadowBias = 0.04f;
            sun.shadowNormalBias = 0.25f;

            var fillGo = new GameObject("Fill");
            fillGo.transform.SetParent(lights, false);
            fillGo.transform.rotation = Quaternion.Euler(18f, 145f, 0f);
            var fill = fillGo.AddComponent<Light>();
            fill.type = LightType.Directional;
            fill.color = new Color(0.42f, 0.58f, 1f);
            fill.intensity = 0.38f;
            fill.shadows = LightShadows.None;

            var altarLightGo = new GameObject("AltarGlow");
            altarLightGo.transform.SetParent(lights, false);
            altarLightGo.transform.position = new Vector3(0f, 3.3f, 0.8f);
            var altarLight = altarLightGo.AddComponent<Light>();
            altarLight.type = LightType.Point;
            altarLight.color = new Color(1f, 0.78f, 0.42f);
            altarLight.intensity = 1.9f;
            altarLight.range = 9f;
            altarLight.shadows = LightShadows.None;

            var gateLightGo = new GameObject("GateLight");
            gateLightGo.transform.SetParent(lights, false);
            gateLightGo.transform.position = new Vector3(0f, 2.5f, 4.8f);
            var gateLight = gateLightGo.AddComponent<Light>();
            gateLight.type = LightType.Point;
            gateLight.color = new Color(0.35f, 0.75f, 1f);
            gateLight.intensity = 1.3f;
            gateLight.range = 8f;
            gateLight.shadows = LightShadows.None;
        }

        private static void BuildCamera(WorldRefs refs, Transform owner)
        {
            var camGo = new GameObject("MainCamera");
            camGo.transform.SetParent(owner, false);
            camGo.tag = "MainCamera";

            var cam = camGo.AddComponent<Camera>();
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.01f, 0.015f, 0.03f);
            cam.fieldOfView = 50f;
            cam.nearClipPlane = 0.1f;
            cam.farClipPlane = 400f;
            cam.allowHDR = true;
            cam.allowMSAA = true;
            camGo.AddComponent<AudioListener>();

            var rig = camGo.AddComponent<CameraRig>();
            rig.Pivot = new Vector3(0f, 2.15f, 0f);
            rig.Yaw = 0f;
            rig.Pitch = 8f;
            rig.Distance = 10.6f;
            rig.Init(cam);

            refs.Camera = cam;
            refs.Rig = rig;
        }

        // ------------------------------------------------------------------
        public static DiskView CreateDisk(int size, int total, Transform parent, Material material, Material runeMaterial)
        {
            var go = new GameObject($"Disk_{size}");
            go.transform.SetParent(parent, false);

            var box = go.AddComponent<BoxCollider>();
            var view = go.AddComponent<DiskView>();

            var meshRoot = MeshLibrary.Spawn("Blender/disk", go.transform, material, Vector3.zero, Vector3.one);
            var rune = GameObject.CreatePrimitive(PrimitiveType.Quad);
            rune.name = "RuneGlow";
            rune.transform.SetParent(go.transform, false);
            var runeCollider = rune.GetComponent<Collider>();
            if (runeCollider != null) Object.Destroy(runeCollider);
            var runeRenderer = rune.GetComponent<Renderer>();
            runeRenderer.sharedMaterial = runeMaterial;
            runeRenderer.shadowCastingMode = ShadowCastingMode.Off;
            runeRenderer.receiveShadows = false;

            view.MeshRoot = meshRoot != null ? meshRoot.transform : go.transform;
            view.RuneRing = rune.transform;
            view.HitBox = box;
            view.Renderers = meshRoot != null ? meshRoot.GetComponentsInChildren<Renderer>() : new Renderer[0];
            view.Configure(size, total, 0, size - 1, material, runeMaterial);
            return view;
        }

        public static Material DiskMaterial(int size)
        {
            Color tint = GameConfig.DiskTint(size);
            return MeshLibrary.Solid($"disk_{size}", tint, "jade.png", 0.45f, 0.62f,
                new Color(tint.r * 0.25f, tint.g * 0.25f, tint.b * 0.25f, 1f));
        }

        public static Material RuneMaterial()
        {
            return MeshLibrary.Custom("Rune", "StarSea/Additive", new Color(0.55f, 1f, 0.85f), "rune.png", 1.4f);
        }

        // ------------------------------------------------------------------
        private static Mesh CreateBannerMesh(float width, float height, int segX, int segY)
        {
            int nx = segX + 1;
            int ny = segY + 1;
            var verts = new Vector3[nx * ny];
            var uvs = new Vector2[nx * ny];
            var tris = new int[segX * segY * 6];

            for (int j = 0; j < ny; j++)
            {
                float v = (float)j / segY;
                for (int i = 0; i < nx; i++)
                {
                    float u = (float)i / segX;
                    int idx = j * nx + i;
                    verts[idx] = new Vector3(-width * 0.5f + u * width, v * height, 0f);
                    uvs[idx] = new Vector2(1f - u, v);
                }
            }

            int t = 0;
            for (int j = 0; j < segY; j++)
            {
                for (int i = 0; i < segX; i++)
                {
                    int a = j * nx + i;
                    int b = a + 1;
                    int c = a + nx + 1;
                    int d = a + nx;
                    tris[t++] = a; tris[t++] = b; tris[t++] = d;
                    tris[t++] = b; tris[t++] = c; tris[t++] = d;
                }
            }

            var mesh = new Mesh { name = "BannerMesh" };
            mesh.vertices = verts;
            mesh.uv = uvs;
            mesh.triangles = tris;
            mesh.RecalculateNormals();
            mesh.RecalculateBounds();
            return mesh;
        }
    }
}
