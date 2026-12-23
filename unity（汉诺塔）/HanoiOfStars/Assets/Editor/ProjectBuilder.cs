using System;
using System.IO;
using UnityEditor;
using UnityEditor.Build.Reporting;
using UnityEditor.SceneManagement;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace StarHanoi.EditorTools
{
    /// <summary>
    /// 一键生成主场景并构建 Windows 播放器。
    /// 批处理：
    /// Unity.exe -batchmode -quit -projectPath &lt;工程&gt; \
    ///   -executeMethod StarHanoi.EditorTools.ProjectBuilder.SetupAndBuild -logFile build.log
    /// </summary>
    public static class ProjectBuilder
    {
        public const string ScenePath = "Assets/Scenes/Main.unity";
        public const string BuildPath = "Build/StarHanoi.exe";

        [MenuItem("星海汉诺塔/1. 生成主场景", false, 1)]
        public static void CreateScene()
        {
            Directory.CreateDirectory("Assets/Scenes");

            // 空场景 + 一个引导对象，所有内容由 GameBootstrap 在运行时构建
            var scene = EditorSceneManager.NewScene(NewSceneSetup.EmptyScene, NewSceneMode.Single);
            var root = new GameObject("GameRoot");
            root.AddComponent<GameBootstrap>();

            // 方便在编辑器中预览：放一台默认相机（运行时 GameBootstrap 会创建自己的相机）
            var camGo = new GameObject("EditorPreviewCamera");
            var cam = camGo.AddComponent<Camera>();
            cam.transform.position = new Vector3(0f, 2.7f, -8.5f);
            cam.transform.LookAt(new Vector3(0f, 1.7f, 0f));
            cam.clearFlags = CameraClearFlags.SolidColor;
            cam.backgroundColor = new Color(0.02f, 0.03f, 0.06f);

            EditorSceneManager.SaveScene(scene, ScenePath);
            EditorBuildSettings.scenes = new[] { new EditorBuildSettingsScene(ScenePath, true) };
            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log($"[ProjectBuilder] 主场景已生成: {ScenePath}");
        }

        [MenuItem("星海汉诺塔/2. 构建 Windows 播放器", false, 2)]
        public static void BuildPlayer()
        {
            Directory.CreateDirectory("Build");
            if (!File.Exists(ScenePath))
            {
                CreateScene();
            }

            var options = new BuildPlayerOptions
            {
                scenes = new[] { ScenePath },
                locationPathName = BuildPath,
                target = BuildTarget.StandaloneWindows64,
                options = BuildOptions.None,
            };

            BuildReport report = BuildPipeline.BuildPlayer(options);
            var summary = report.summary;
            Debug.Log($"[ProjectBuilder] 构建结果: {summary.result}, 大小: {summary.totalSize / (1024f * 1024f):F1} MB, " +
                      $"错误: {summary.totalErrors}, 警告: {summary.totalWarnings}");

            if (summary.result != BuildResult.Succeeded)
            {
                throw new Exception($"构建失败: {summary.result}");
            }
        }

        /// <summary>批处理入口：生成场景 + 构建播放器。</summary>
        public static void SetupAndBuild()
        {
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);
            EnsurePlayerSettings();
            EnsureMaterials();
            CreateScene();
            BuildPlayer();
        }

        [MenuItem("星海汉诺塔/0. 应用播放器设置", false, 0)]
        public static void EnsurePlayerSettings()
        {
            PlayerSettings.productName = "StarHanoi";
            PlayerSettings.companyName = "CGVR-Lab";
            PlayerSettings.defaultScreenWidth = 1600;
            PlayerSettings.defaultScreenHeight = 900;
            PlayerSettings.fullScreenMode = FullScreenMode.Windowed;
            PlayerSettings.resizableWindow = true;
            PlayerSettings.runInBackground = true;
            PlayerSettings.defaultIsNativeResolution = false;
            Debug.Log("[ProjectBuilder] 播放器设置已应用：1600x900 窗口模式");
        }

        [MenuItem("星海汉诺塔/0.1 重建自定义材质", false, 1)]
        public static void EnsureMaterials()
        {
            System.IO.Directory.CreateDirectory("Assets/Resources/Materials");
            AssetDatabase.Refresh(ImportAssetOptions.ForceSynchronousImport);

            MakeMaterial("SkyDome", "StarSea/SkyDome", "Assets/Resources/Textures/nebula.png",
                Color.white, 0.9f, 1f);
            MakeMaterial("Banner", "StarSea/UnlitDoubleSided", "Assets/Resources/Textures/banner.png",
                Color.white, 1.05f, 1f);
            MakeMaterial("Glow", "StarSea/Additive", "Assets/Resources/Textures/glow.png",
                new Color(1f, 0.85f, 0.55f, 1f), 1.3f, 1f);
            MakeMaterial("Rune", "StarSea/Additive", "Assets/Resources/Textures/rune.png",
                new Color(0.55f, 1f, 0.85f, 1f), 1.4f, 1f);
            MakeMaterial("Beam", "StarSea/Additive", "Assets/Resources/Textures/glow.png",
                new Color(0.75f, 0.9f, 1f, 1f), 0.8f, 1f);
            MakeMaterial("Atmosphere", "StarSea/Atmosphere", null,
                new Color(0.35f, 0.62f, 1f, 1f), 1f, 1.8f);

            AssetDatabase.SaveAssets();
            AssetDatabase.Refresh();
            Debug.Log("[ProjectBuilder] 自定义材质资产已生成");
        }

        private static void MakeMaterial(string name, string shaderName, string texturePath,
                                         Color color, float brightness, float strength)
        {
            string path = $"Assets/Resources/Materials/{name}.mat";
            AssetDatabase.DeleteAsset(path);

            var shader = Shader.Find(shaderName);
            if (shader == null)
            {
                Debug.LogError($"[ProjectBuilder] 找不到着色器 {shaderName}");
                return;
            }
            var mat = new Material(shader) { name = name };
            if (!string.IsNullOrEmpty(texturePath))
            {
                var tex = AssetDatabase.LoadAssetAtPath<Texture2D>(texturePath);
                if (tex != null) mat.mainTexture = tex;
            }
            if (mat.HasProperty("_Color")) mat.SetColor("_Color", color);
            if (mat.HasProperty("_Tint")) mat.SetColor("_Tint", color);
            if (mat.HasProperty("_Brightness")) mat.SetFloat("_Brightness", brightness);
            if (mat.HasProperty("_Intensity")) mat.SetFloat("_Intensity", brightness);
            if (mat.HasProperty("_Strength")) mat.SetFloat("_Strength", strength);
            AssetDatabase.CreateAsset(mat, path);
        }

        [MenuItem("星海汉诺塔/3. 仅重新生成场景", false, 3)]
        public static void RecreateSceneOnly()
        {
            CreateScene();
            Debug.Log("[ProjectBuilder] 场景重建完成");
        }
    }
}
