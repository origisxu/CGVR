using System.Collections.Generic;
using UnityEngine;
using UnityEngine.Rendering;

namespace StarHanoi
{
    /// <summary>
    /// 资源与材质工具：从 Resources 载入 OBJ / 纹理，统一把 OBJ 的 Z-up 转成
    /// Unity 的 Y-up（绕 X 轴 -90°），并创建 Standard / 自定义着色器材质。
    /// </summary>
    public static class MeshLibrary
    {
        private static readonly Dictionary<string, Material> MaterialCache = new Dictionary<string, Material>();
        private static readonly Dictionary<string, GameObject> PrefabCache = new Dictionary<string, GameObject>();
        private static Font _font;

        public static Font UIFont
        {
            get
            {
                if (_font == null)
                {
                    _font = Resources.Load<Font>("Fonts/NotoSansSC-Regular");
                    if (_font == null)
                    {
                        Debug.LogError("[MeshLibrary] 找不到中文字体 Resources/Fonts/NotoSansSC-Regular");
                    }
                }
                return _font;
            }
        }

        public static Texture2D Tex(string name)
        {
            if (string.IsNullOrEmpty(name)) return null;
            // Resources.Load 的路径不能带扩展名
            string key = name;
            int dot = key.LastIndexOf('.');
            if (dot > 0) key = key.Substring(0, dot);
            var t = Resources.Load<Texture2D>("Textures/" + key);
            if (t == null)
            {
                Debug.LogWarning($"[MeshLibrary] 找不到纹理 Textures/{key}");
            }
            return t;
        }

        public static GameObject LoadModel(string path)
        {
            if (PrefabCache.TryGetValue(path, out var cached)) return cached;
            var prefab = Resources.Load<GameObject>("Models/" + path);
            if (prefab == null)
            {
                Debug.LogError($"[MeshLibrary] 找不到模型 Models/{path}");
                return null;
            }
            PrefabCache[path] = prefab;
            return prefab;
        }

        /// <summary>创建一个 Standard 材质（带缓存）。</summary>
        public static Material Solid(string key, Color color, string texture = null,
                                     float metallic = 0f, float smoothness = 0.35f,
                                     Color? emission = null, float emissionIntensity = 1f)
        {
            if (MaterialCache.TryGetValue(key, out var m)) return m;

            m = new Material(Shader.Find("Standard")) { name = key };
            m.SetColor("_Color", color);
            m.SetFloat("_Metallic", metallic);
            m.SetFloat("_Glossiness", smoothness);
            if (!string.IsNullOrEmpty(texture))
            {
                var t = Tex(texture);
                if (t != null) m.mainTexture = t;
            }
            if (emission.HasValue)
            {
                m.EnableKeyword("_EMISSION");
                m.SetColor("_EmissionColor", emission.Value * emissionIntensity);
                m.globalIlluminationFlags = MaterialGlobalIlluminationFlags.RealtimeEmissive;
            }
            MaterialCache[key] = m;
            return m;
        }

        /// <summary>创建一个自定义着色器材质（带缓存）。</summary>
        public static Material Custom(string key, string shaderName, Color color,
                                      string texture = null, float brightness = 1f, float extra = 1f)
        {
            if (MaterialCache.TryGetValue(key, out var m)) return m;

            // 优先使用编辑器中预建的材质资产：这样自定义 Shader 一定会被打进包，
            // 运行时 Shader.Find 也不会因剔除而失败。
            var asset = Resources.Load<Material>("Materials/" + key);
            if (asset != null)
            {
                m = new Material(asset) { name = key };
            }
            else
            {
                var shader = Shader.Find(shaderName);
                if (shader == null)
                {
                    Debug.LogError($"[MeshLibrary] 找不到着色器 {shaderName}");
                    shader = Shader.Find("Standard");
                }
                m = new Material(shader) { name = key };
            }
            if (m.HasProperty("_Color")) m.SetColor("_Color", color);
            if (m.HasProperty("_Tint")) m.SetColor("_Tint", color);
            if (m.HasProperty("_Intensity")) m.SetFloat("_Intensity", brightness);
            if (m.HasProperty("_Brightness")) m.SetFloat("_Brightness", brightness);
            if (m.HasProperty("_Strength")) m.SetFloat("_Strength", extra);
            if (!string.IsNullOrEmpty(texture))
            {
                var t = Tex(texture);
                if (t != null) m.mainTexture = t;
            }
            MaterialCache[key] = m;
            return m;
        }

        /// <summary>
        /// 实例化一个 OBJ 网格到父节点下。OBJ 为 Z-up，这里统一旋转 -90° 转 Y-up。
        /// localScale 在旋转前的局部坐标中指定：x/y 为径向，z 为高度。
        /// </summary>
        public static GameObject Spawn(string path, Transform parent, Material material,
                                       Vector3 localPosition, Vector3 localScale,
                                       bool castShadows = true, bool receiveShadows = true)
        {
            var prefab = LoadModel(path);
            if (prefab == null) return null;

            var go = Object.Instantiate(prefab, parent);
            go.name = System.IO.Path.GetFileNameWithoutExtension(path);
            go.transform.localPosition = localPosition;
            go.transform.localRotation = Quaternion.Euler(-90f, 0f, 0f);
            go.transform.localScale = localScale;

            foreach (var r in go.GetComponentsInChildren<Renderer>())
            {
                r.sharedMaterial = material;
                r.shadowCastingMode = castShadows ? ShadowCastingMode.On : ShadowCastingMode.Off;
                r.receiveShadows = receiveShadows;
            }
            foreach (var c in go.GetComponentsInChildren<Collider>())
            {
                Object.Destroy(c);
            }
            return go;
        }
    }
}
