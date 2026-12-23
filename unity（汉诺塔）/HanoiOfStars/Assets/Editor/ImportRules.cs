using UnityEditor;
using UnityEngine;

namespace StarHanoi.EditorTools
{
    /// <summary>
    /// 资源导入规则：统一 OBJ 网格与纹理的设置，保证运行时行为可预测。
    /// </summary>
    public class ImportRules : AssetPostprocessor
    {
        void OnPreprocessTexture()
        {
            if (!assetPath.Replace('\\', '/').Contains("/Resources/Textures/"))
                return;

            var ti = (TextureImporter)assetImporter;
            ti.textureType = TextureImporterType.Default;
            ti.sRGBTexture = true;
            ti.mipmapEnabled = true;
            ti.isReadable = false;
            ti.maxTextureSize = 2048;
            ti.textureCompression = TextureImporterCompression.CompressedHQ;
            ti.filterMode = FilterMode.Trilinear;
            ti.anisoLevel = 4;
            ti.wrapMode = TextureWrapMode.Repeat;

            // 锦帘、面板、光斑需要 Clamp，避免边缘出现接缝
            string file = System.IO.Path.GetFileName(assetPath).ToLowerInvariant();
            if (file.Contains("banner") || file.Contains("panel") || file.Contains("vignette") ||
                file.Contains("glow") || file.Contains("rune") || file.Contains("planet_clouds"))
            {
                ti.wrapMode = TextureWrapMode.Clamp;
            }
            if (file.Contains("glow") || file.Contains("rune"))
            {
                ti.alphaIsTransparency = true;
            }
        }

        void OnPreprocessModel()
        {
            if (!assetPath.Replace('\\', '/').Contains("/Resources/Models/"))
                return;

            var mi = (ModelImporter)assetImporter;
            mi.importAnimation = false;
            mi.importBlendShapes = false;
            mi.importCameras = false;
            mi.importLights = false;
            mi.addCollider = false;
            mi.isReadable = true;            // 允许运行时修改顶点（锦帘波动）
            mi.meshCompression = ModelImporterMeshCompression.Off;
            mi.globalScale = 1f;
            mi.animationType = ModelImporterAnimationType.None;
            mi.weldVertices = false;         // 保留 UV 接缝
        }

        void OnPreprocessAudio()
        {
            if (!assetPath.Replace('\\', '/').Contains("/Resources/Audio/"))
                return;

            var ai = (AudioImporter)assetImporter;
            ai.forceToMono = false;
            ai.loadInBackground = true;
            var settings = ai.defaultSampleSettings;
            settings.loadType = assetPath.Contains("ambient") || assetPath.Contains("narration")
                ? AudioClipLoadType.Streaming
                : AudioClipLoadType.DecompressOnLoad;
            settings.compressionFormat = AudioCompressionFormat.Vorbis;
            settings.quality = 0.8f;
            ai.defaultSampleSettings = settings;
        }
    }
}
