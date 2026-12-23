using UnityEngine;

namespace StarHanoi
{
    /// <summary>
    /// 运行时引导：搭建世界、界面、音频与各控制器，然后进入故事开场。
    /// 场景 Main 中只有一个 GameRoot 对象，整个游戏由代码构建，便于阅读与修改。
    /// </summary>
    public class GameBootstrap : MonoBehaviour
    {
        public WorldRefs World;
        public GameManager Manager;
        public UIManager UI;
        public AudioDirector Audio;

        private static string GetArg(string name)
        {
            string[] args = System.Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length - 1; i++)
                if (args[i] == name) return args[i + 1];
            return null;
        }

        private void Awake()
        {
            QualitySettings.vSyncCount = 1;
            Application.targetFrameRate = 60;
            Application.runInBackground = true;

            // 场景里为编辑器预览预留的相机会与运行时相机重复渲染，进入游戏时移除
            var preview = GameObject.Find("EditorPreviewCamera");
            if (preview != null) Destroy(preview);

            // 世界（相机、灯光、模型）
            World = WorldBuilder.Build(transform);

            // 界面
            var uiGo = new GameObject("UI");
            uiGo.transform.SetParent(transform, false);
            UI = uiGo.AddComponent<UIManager>();
            UI.Build();

            // 音频
            var audioGo = new GameObject("Audio");
            audioGo.transform.SetParent(transform, false);
            Audio = audioGo.AddComponent<AudioDirector>();
            Audio.Build();
            Audio.LoadSettings();
            UI.SetSoundLabels(Audio.MusicEnabled, Audio.SfxEnabled);

            // 游戏逻辑与输入
            var gmGo = new GameObject("GameManager");
            gmGo.transform.SetParent(transform, false);
            Manager = gmGo.AddComponent<GameManager>();
            Manager.Initialize(World, UI, Audio);

            var input = gmGo.AddComponent<GameInput>();
            input.Init(Manager, UI, World.Camera);

            // 调试/验收参数：-level 4 直接进入第 4 关
            string levelArg = GetArg("-level");
            if (int.TryParse(levelArg, out int level) && level >= 1 && level <= GameConfig.LevelDisks.Length)
            {
                Manager.StartLevel(level - 1);
            }

            // 集成自检（构建产物验收用）
            if (GetArg("-test") != null)
            {
                var test = gameObject.AddComponent<IntegrationTest>();
                test.Init(Manager, UI);
            }

            // 自动化截图（构建产物验收用）
            if (ScreenshotRunner.HasCaptureRequest)
            {
                var runner = gameObject.AddComponent<ScreenshotRunner>();
                runner.Init(Manager, UI);
            }
        }
    }
}
