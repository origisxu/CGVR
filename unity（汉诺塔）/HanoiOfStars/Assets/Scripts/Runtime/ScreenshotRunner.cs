using System.Collections;
using System.IO;
using UnityEngine;

namespace StarHanoi
{
    /// <summary>
    /// 构建产物自动演示：按顺序播放开场、对局、提示、暂停、规则、通关，
    /// 并逐张截图，方便没有交互条件时检查画面与流程。
    ///
    /// 启动参数： StarHanoi.exe -capture "F:\...\shots" -screen-width 1600 -screen-height 900
    /// </summary>
    public class ScreenshotRunner : MonoBehaviour
    {
        private GameManager _gm;
        private UIManager _ui;
        private string _dir;

        public static bool HasCaptureRequest => GetArg("-capture") != null;

        public void Init(GameManager gm, UIManager ui)
        {
            _gm = gm;
            _ui = ui;
            _dir = GetArg("-capture");
            StartCoroutine(Run());
        }

        private static string GetArg(string name)
        {
            string[] args = System.Environment.GetCommandLineArgs();
            for (int i = 0; i < args.Length - 1; i++)
            {
                if (args[i] == name) return args[i + 1];
            }
            return null;
        }

        private IEnumerator Run()
        {
            Directory.CreateDirectory(_dir);
            Application.runInBackground = true;
            Screen.SetResolution(1600, 900, false);
            Debug.Log($"[ScreenshotRunner] 开始自动演示，输出目录 {_dir}");

            yield return Wait(2.4f);
            yield return Capture("01_intro");

            _gm.BeginPlay();
            yield return Wait(1.4f);
            yield return Capture("02_board");

            _gm.ShowHint();
            yield return Wait(0.9f);
            yield return Capture("03_hint");

            _gm.TogglePause();
            yield return Wait(0.7f);
            yield return Capture("04_pause");
            _gm.Resume();

            _ui.ShowHelp(true);
            yield return Wait(0.7f);
            yield return Capture("05_rules");
            _ui.ShowHelp(false);

            // 自动求解 3 盘关卡
            var solution = _gm.Model.SolveFromCurrent();
            Debug.Log($"[ScreenshotRunner] 求解 {solution.Count} 步，状态 {_gm.State}");
            int index = 0;
            foreach (var move in solution)
            {
                Debug.Log($"[ScreenshotRunner] 第 {index++} 步 {move.From}->{move.To}, state={_gm.State}, busy={_gm.Busy}");
                _gm.RequestMove(move.From, move.To);
                float t = 0f;
                while (_gm.Busy && t < 4f)
                {
                    t += Time.deltaTime;
                    yield return null;
                }
                yield return Wait(0.12f);
            }

            float waitWin = 0f;
            while (_gm.State != GameState.Won && waitWin < 6f)
            {
                waitWin += Time.deltaTime;
                yield return null;
            }
            Debug.Log($"[ScreenshotRunner] 结束: state={_gm.State}, moves={_gm.Moves}, solved={_gm.Model.IsSolved}");
            yield return Wait(2.6f);
            yield return Capture("06_win");

            _ui.HideWin();
            yield return Wait(1.2f);
            yield return Capture("07_gate");

            yield return Wait(1.0f);
            Application.Quit();
        }

        private static IEnumerator Wait(float seconds)
        {
            yield return new WaitForSeconds(seconds);
        }

        private static IEnumerator Capture(string name)
        {
            string path = Path.Combine(GetArg("-capture"), name + ".png");
            ScreenCapture.CaptureScreenshot(path);
            yield return new WaitForEndOfFrame();
            Debug.Log($"[ScreenshotRunner] 已保存 {path}");
        }
    }
}
