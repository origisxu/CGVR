using System.Collections;
using UnityEngine;
using UnityEngine.Rendering;

namespace StarHanoi
{
    /// <summary>粒子、宝珠、星门光柱等特效。</summary>
    public class Effects : MonoBehaviour
    {
        public ParticleSystem Fireflies;
        public ParticleSystem WinBurst;
        public ParticleSystem GateMotes;
        public GameObject Relic;
        public Light RelicLight;
        public GameObject GateBeam;
        public Transform GateGlow;

        private Material _glowMat;
        private Material _beamMat;

        public void Build(Transform parent, Vector3 gatePosition, Vector3 relicPosition)
        {
            transform.SetParent(parent, false);
            transform.position = Vector3.zero;

            _glowMat = MeshLibrary.Custom("Glow", "StarSea/Additive", new Color(1f, 0.85f, 0.55f, 1f), "glow.png", 1.3f);
            _beamMat = MeshLibrary.Custom("Beam", "StarSea/Additive", new Color(0.75f, 0.9f, 1f, 1f), "glow.png", 0.8f);

            CreateStarField(parent);
            Fireflies = CreateParticles("Fireflies", parent, _glowMat, 260, 5f, 11f, 0.035f, 0.11f,
                new Color(0.65f, 1f, 0.72f, 0.95f), new Color(1f, 0.85f, 0.45f, 0.95f),
                7f, 3.4f, new Vector3(0f, 2.0f, 0.4f), 1.6f);
            Fireflies.transform.localPosition = new Vector3(0f, 2.0f, 0.4f);

            GateMotes = CreateParticles("GateMotes", parent, _glowMat, 180, 4f, 8f, 0.04f, 0.12f,
                new Color(0.55f, 0.9f, 1f, 0.9f), new Color(0.8f, 0.7f, 1f, 0.9f),
                5f, 1.6f, gatePosition + new Vector3(0f, 1.6f, 0f), 2.0f);

            // 通关爆发
            var burstGo = new GameObject("WinBurst");
            burstGo.transform.SetParent(parent, false);
            WinBurst = burstGo.AddComponent<ParticleSystem>();
            var main = WinBurst.main;
            main.loop = false;
            main.playOnAwake = false;
            main.duration = 2f;
            main.startLifetime = new ParticleSystem.MinMaxCurve(1.2f, 2.8f);
            main.startSpeed = new ParticleSystem.MinMaxCurve(2.5f, 7.5f);
            main.startSize = new ParticleSystem.MinMaxCurve(0.08f, 0.24f);
            main.startColor = new ParticleSystem.MinMaxGradient(new Color(1f, 0.9f, 0.55f, 1f),
                                                                new Color(0.55f, 0.95f, 1f, 1f));
            main.maxParticles = 600;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.gravityModifier = 0.15f;
            var emission = WinBurst.emission;
            emission.enabled = false;
            var shape = WinBurst.shape;
            shape.shapeType = ParticleSystemShapeType.Sphere;
            shape.radius = 0.25f;
            var burstRenderer = WinBurst.GetComponent<ParticleSystemRenderer>();
            burstRenderer.material = _glowMat;
            burstRenderer.renderMode = ParticleSystemRenderMode.Billboard;
            burstRenderer.shadowCastingMode = ShadowCastingMode.Off;
            burstRenderer.receiveShadows = false;

            // 宝珠（胜利后出现）
            var relicMat = MeshLibrary.Solid("relic", new Color(0.55f, 1f, 0.85f, 1f), null,
                0.1f, 0.9f, new Color(0.4f, 1f, 0.8f, 1f), 3.2f);
            Relic = MeshLibrary.Spawn("Blender/relic", parent, relicMat,
                relicPosition + new Vector3(0f, 1.55f, 0f), new Vector3(0.42f, 0.42f, 0.42f),
                castShadows: false, receiveShadows: false);
            if (Relic != null)
            {
                Relic.name = "Relic";
                var spin = Relic.AddComponent<PlanetSpin>();
                spin.Speed = 35f;
                spin.BobAmplitude = 0.18f;
                spin.BobSpeed = 1.4f;
                Relic.SetActive(false);
            }

            var lightGo = new GameObject("RelicLight");
            lightGo.transform.SetParent(parent, false);
            lightGo.transform.position = relicPosition + new Vector3(0f, 2.2f, 0f);
            RelicLight = lightGo.AddComponent<Light>();
            RelicLight.type = LightType.Point;
            RelicLight.color = new Color(0.45f, 1f, 0.8f);
            RelicLight.range = 9f;
            RelicLight.intensity = 0f;
            RelicLight.shadows = LightShadows.None;

            // 星门光柱
            GateBeam = MeshLibrary.Spawn("cylinder48x1", parent, _beamMat,
                gatePosition, new Vector3(0.62f, 0.62f, 6.5f),
                castShadows: false, receiveShadows: false);
            if (GateBeam != null)
            {
                GateBeam.name = "GateBeam";
                GateBeam.SetActive(false);
            }

            // 星门光晕
            var glow = MeshLibrary.Spawn("sphere30x20", parent, _beamMat,
                gatePosition + new Vector3(0f, 2.0f, 0f), new Vector3(0.85f, 0.85f, 0.85f),
                castShadows: false, receiveShadows: false);
            if (glow != null)
            {
                glow.name = "GateGlow";
                GateGlow = glow.transform;
                glow.SetActive(false);
            }
        }

        private static ParticleSystem CreateParticles(string name, Transform parent, Material mat,
                                                     int maxParticles, float lifeMin, float lifeMax,
                                                     float sizeMin, float sizeMax,
                                                     Color colorA, Color colorB, float rate,
                                                     float radius, Vector3 position, float noiseStrength)
        {
            var go = new GameObject(name);
            go.transform.SetParent(parent, false);
            go.transform.position = position;

            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = true;
            main.prewarm = true;
            main.startLifetime = new ParticleSystem.MinMaxCurve(lifeMin, lifeMax);
            main.startSpeed = new ParticleSystem.MinMaxCurve(0.02f, 0.15f);
            main.startSize = new ParticleSystem.MinMaxCurve(sizeMin, sizeMax);
            main.startColor = new ParticleSystem.MinMaxGradient(colorA, colorB);
            main.maxParticles = maxParticles;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.gravityModifier = 0f;

            var emission = ps.emission;
            emission.rateOverTime = rate;

            var shape = ps.shape;
            shape.shapeType = ParticleSystemShapeType.Sphere;
            shape.radius = radius;

            var noise = ps.noise;
            noise.enabled = true;
            noise.strength = noiseStrength;
            noise.frequency = 0.25f;

            var r = go.GetComponent<ParticleSystemRenderer>();
            r.material = mat;
            r.renderMode = ParticleSystemRenderMode.Billboard;
            r.shadowCastingMode = ShadowCastingMode.Off;
            r.receiveShadows = false;

            ps.Play();
            return ps;
        }

        public void PlayWin(Vector3 position)
        {
            if (WinBurst != null)
            {
                WinBurst.transform.position = position + new Vector3(0f, 1.2f, 0f);
                WinBurst.Emit(320);
            }
            if (Relic != null)
            {
                Relic.SetActive(true);
                Relic.transform.localScale = Vector3.zero;
                StartCoroutine(PopRelic());
            }
            if (RelicLight != null) StartCoroutine(FadeLight(RelicLight, 0f, 3.2f, 1.2f));
            if (GateBeam != null) StartCoroutine(BeamRoutine());
            if (GateGlow != null)
            {
                GateGlow.gameObject.SetActive(true);
                GateGlow.localScale = Vector3.zero;
                StartCoroutine(PopGlow());
            }
        }

        private void CreateStarField(Transform parent)
        {
            var go = new GameObject("StarField");
            go.transform.SetParent(parent, false);
            var ps = go.AddComponent<ParticleSystem>();
            var main = ps.main;
            main.loop = false;
            main.playOnAwake = false;
            main.startLifetime = 9999f;
            main.startSpeed = 0f;
            main.startSize = new ParticleSystem.MinMaxCurve(0.35f, 1.8f);
            main.startColor = new ParticleSystem.MinMaxGradient(new Color(0.75f, 0.85f, 1f, 1f),
                                                               new Color(1f, 0.88f, 0.62f, 1f));
            main.maxParticles = 1600;
            main.simulationSpace = ParticleSystemSimulationSpace.World;
            main.cullingMode = ParticleSystemCullingMode.AlwaysSimulate;

            var emission = ps.emission;
            emission.enabled = false;
            var shape = ps.shape;
            shape.shapeType = ParticleSystemShapeType.Sphere;
            shape.radius = 150f;

            var starMat = MeshLibrary.Custom("StarGlow", "StarSea/Additive",
                new Color(0.85f, 0.92f, 1f, 1f), "glow.png", 1.15f);
            var r = go.GetComponent<ParticleSystemRenderer>();
            r.material = starMat;
            r.renderMode = ParticleSystemRenderMode.Billboard;
            r.shadowCastingMode = ShadowCastingMode.Off;
            r.receiveShadows = false;
            r.localBounds = new Bounds(Vector3.zero, Vector3.one * 360f);
            ps.Emit(1200);
        }

        private IEnumerator PopRelic()
        {
            float t = 0f;
            while (t < 1f)
            {
                t += Time.deltaTime / 0.9f;
                float e = Mathf.Sin(Mathf.Clamp01(t) * Mathf.PI * 0.5f);
                Relic.transform.localScale = Vector3.one * (0.42f * e);
                yield return null;
            }
            Relic.transform.localScale = Vector3.one * 0.42f;
        }

        private IEnumerator PopGlow()
        {
            float t = 0f;
            while (t < 1f)
            {
                t += Time.deltaTime / 1.2f;
                float e = Mathf.SmoothStep(0f, 1f, t);
                GateGlow.localScale = Vector3.one * (0.85f * e);
                yield return null;
            }
        }

        private IEnumerator BeamRoutine()
        {
            GateBeam.SetActive(true);
            float t = 0f;
            while (t < 1f)
            {
                t += Time.deltaTime / 1.0f;
                float y = Mathf.SmoothStep(0f, 1f, t);
                GateBeam.transform.localScale = new Vector3(0.62f, 0.62f, 6.5f * y);
                yield return null;
            }
        }

        private IEnumerator FadeLight(Light light, float from, float to, float duration)
        {
            float t = 0f;
            while (t < 1f)
            {
                t += Time.deltaTime / duration;
                light.intensity = Mathf.Lerp(from, to, Mathf.SmoothStep(0f, 1f, t));
                yield return null;
            }
            light.intensity = to;
        }

        public void ResetEffects()
        {
            if (Relic != null) Relic.SetActive(false);
            if (RelicLight != null) RelicLight.intensity = 0f;
            if (GateBeam != null) GateBeam.SetActive(false);
            if (GateGlow != null) GateGlow.gameObject.SetActive(false);
        }
    }
}
