using System;
using System.Collections;
using UnityEngine;
using UnityEngine.EventSystems;
using UnityEngine.UI;

namespace StarHanoi
{
    /// <summary>
    /// 全部界面由代码构建：HUD、故事开场、暂停、规则、通关面板，以及跟随金柱的世界标签。
    /// 中文字体来自 Resources/Fonts/NotoSansSC-Regular.otf（OFL 授权）。
    /// </summary>
    public class UIManager : MonoBehaviour
    {
        public event Action OnStart;
        public event Action OnSkipStory;
        public event Action OnRestart;
        public event Action OnHint;
        public event Action OnPause;
        public event Action OnResume;
        public event Action OnNext;
        public event Action OnQuit;
        public event Action OnTitle;
        public event Action OnToggleMusic;
        public event Action OnToggleSfx;

        public Canvas Canvas;
        public bool IntroVisible => _introGroup != null && _introGroup.alpha > 0.5f;
        public bool PauseVisible => _pauseGroup != null && _pauseGroup.alpha > 0.5f;
        public bool WinVisible => _winGroup != null && _winGroup.alpha > 0.5f;
        public bool HelpVisible => _helpGroup != null && _helpGroup.alpha > 0.5f;

        private CanvasGroup _hudGroup, _introGroup, _pauseGroup, _winGroup, _helpGroup, _toastGroup;
        private Text _levelText, _subText, _movesText, _timeText, _bestText, _roundText;
        private Text _toastText, _introStory, _winTitle, _winStars, _winStats, _pauseBest;
        private Text _musicText, _sfxText, _nextText;
        private Text[] _pillarLabels;
        private Transform[] _pillarAnchors;
        private int[] _pegCounts = new int[3];
        private Camera _camera;

        private int _lastMoves = -1;
        private int _lastSeconds = -1;
        private int _lastBest = -1;
        private Coroutine _toastRoutine;
        private bool _built;

        private static readonly Color CardFill = new Color(0.035f, 0.055f, 0.095f, 0.78f);
        private static readonly Color CardFillSolid = new Color(0.03f, 0.045f, 0.08f, 0.97f);

        public void Build()
        {
            if (_built) return;
            _built = true;

            // ---- Canvas ---------------------------------------------------
            var canvasGo = new GameObject("Canvas", typeof(Canvas), typeof(CanvasScaler), typeof(GraphicRaycaster));
            canvasGo.transform.SetParent(transform, false);
            Canvas = canvasGo.GetComponent<Canvas>();
            Canvas.renderMode = RenderMode.ScreenSpaceOverlay;
            Canvas.sortingOrder = 10;

            var scaler = canvasGo.GetComponent<CanvasScaler>();
            scaler.uiScaleMode = CanvasScaler.ScaleMode.ScaleWithScreenSize;
            scaler.referenceResolution = new Vector2(1920f, 1080f);
            scaler.screenMatchMode = CanvasScaler.ScreenMatchMode.MatchWidthOrHeight;
            scaler.matchWidthOrHeight = 0.5f;

            if (FindAnyObjectByType<EventSystem>() == null)
            {
                var es = new GameObject("EventSystem", typeof(EventSystem), typeof(StandaloneInputModule));
                es.transform.SetParent(transform, false);
            }

            BuildHud();
            BuildIntro();
            BuildPause();
            BuildHelp();
            BuildWin();

            SetSoundLabels(true, true);
        }

        // ------------------------------------------------------------------
        private void BuildHud()
        {
            _hudGroup = UIStyle.Group(Canvas.transform, "HUD");
            var hud = _hudGroup.transform;
            UIStyle.SetGroup(_hudGroup, true);

            // 左上：关卡信息
            UIStyle.Panel(hud, "LevelCard", new Vector2(0f, 1f), new Vector2(0f, 1f),
                new Vector2(26f, -26f), new Vector2(440f, 122f), CardFill);
            _levelText = UIStyle.Label(hud, "LevelText", "第 1 关 · 初试 · 三星", 26, GameConfig.Gold,
                TextAnchor.UpperLeft, new Vector2(0f, 1f), new Vector2(0f, 1f),
                new Vector2(44f, -38f), new Vector2(400f, 38f), true);
            _subText = UIStyle.Label(hud, "SubText", "玉盘 3 · 最少 7 步", 19, GameConfig.Muted,
                TextAnchor.UpperLeft, new Vector2(0f, 1f), new Vector2(0f, 1f),
                new Vector2(44f, -86f), new Vector2(400f, 30f));

            // 顶部中央：标题
            // 顶部中央的章节文字由关卡卡片与场景中的锦帘承担，避免与横杆重叠
            _roundText = null;

            // 右上：步数 / 时间 / 最佳
            UIStyle.Panel(hud, "StatsCard", new Vector2(1f, 1f), new Vector2(1f, 1f),
                new Vector2(-26f, -26f), new Vector2(340f, 134f), CardFill);
            _movesText = UIStyle.Label(hud, "Moves", "步数 0 / 7", 28, GameConfig.Paper, TextAnchor.UpperRight,
                new Vector2(1f, 1f), new Vector2(1f, 1f), new Vector2(-44f, -36f), new Vector2(300f, 42f), true);
            _timeText = UIStyle.Label(hud, "Time", "时间 00:00", 19, GameConfig.Muted, TextAnchor.UpperRight,
                new Vector2(1f, 1f), new Vector2(1f, 1f), new Vector2(-44f, -82f), new Vector2(300f, 28f));
            _bestText = UIStyle.Label(hud, "Best", "最佳 —", 17, new Color(0.55f, 0.65f, 0.8f),
                TextAnchor.UpperRight, new Vector2(1f, 1f), new Vector2(1f, 1f),
                new Vector2(-44f, -108f), new Vector2(300f, 24f));

            // 左下：操作提示
            UIStyle.Panel(hud, "HelpCard", new Vector2(0f, 0f), new Vector2(0f, 0f),
                new Vector2(26f, 26f), new Vector2(540f, 118f), new Color(0.03f, 0.05f, 0.09f, 0.66f));
            UIStyle.Label(hud, "HelpText",
                "左键：选择金柱 / 玉盘        右键拖拽：旋转视角\n" +
                "滚轮：缩放        A / D：环绕        R：重来\n" +
                "目标：把全部玉盘移到最右金柱，大盘不可压小盘",
                16, new Color(0.68f, 0.75f, 0.86f), TextAnchor.UpperLeft,
                new Vector2(0f, 0f), new Vector2(0f, 0f), new Vector2(44f, 92f), new Vector2(500f, 94f), false, 1.45f);

            // 底部按钮
            UIStyle.Button(hud, "HintButton", "提示  H", new Vector2(0.5f, 0f), new Vector2(0.5f, 0f),
                new Vector2(-176f, 32f), new Vector2(156f, 56f), () => OnHint?.Invoke(), true);
            UIStyle.Button(hud, "RestartButton", "重来  R", new Vector2(0.5f, 0f), new Vector2(0.5f, 0f),
                new Vector2(0f, 32f), new Vector2(156f, 56f), () => OnRestart?.Invoke(), false);
            UIStyle.Button(hud, "MenuButton", "菜单  Esc", new Vector2(0.5f, 0f), new Vector2(0.5f, 0f),
                new Vector2(176f, 32f), new Vector2(156f, 56f), () => OnPause?.Invoke(), false);

            // 提示条
            var toastRt = UIStyle.Rect(hud, "Toast", new Vector2(0.5f, 0f), new Vector2(0.5f, 0f),
                new Vector2(0f, 190f), new Vector2(900f, 48f));
            _toastText = toastRt.gameObject.AddComponent<Text>();
            _toastText.font = MeshLibrary.UIFont;
            _toastText.fontSize = 23;
            _toastText.fontStyle = FontStyle.Bold;
            _toastText.color = new Color(1f, 0.88f, 0.55f);
            _toastText.alignment = TextAnchor.MiddleCenter;
            _toastText.raycastTarget = false;
            var toastOutline = toastRt.gameObject.AddComponent<Outline>();
            toastOutline.effectColor = new Color(0f, 0f, 0f, 0.8f);
            toastOutline.effectDistance = new Vector2(1.5f, -1.5f);
            _toastGroup = toastRt.gameObject.AddComponent<CanvasGroup>();
            _toastGroup.alpha = 0f;
            _toastGroup.blocksRaycasts = false;
            _toastGroup.interactable = false;

            // 金柱标签
            _pillarLabels = new Text[GameConfig.PegCount];
            for (int i = 0; i < GameConfig.PegCount; i++)
            {
                var label = UIStyle.Label(hud, $"PillarLabel_{i}", GameConfig.PegNames[i], 20, GameConfig.Gold,
                    TextAnchor.MiddleCenter, new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                    Vector2.zero, new Vector2(240f, 32f), true);
                label.gameObject.SetActive(false);
                _pillarLabels[i] = label;
            }
        }

        // ------------------------------------------------------------------
        private void BuildIntro()
        {
            _introGroup = UIStyle.Group(Canvas.transform, "Intro");
            var root = _introGroup.transform;

            var bg = UIStyle.Stretch(root, "Bg").gameObject.AddComponent<Image>();
            bg.color = new Color(0.008f, 0.012f, 0.026f, 0.91f);
            bg.raycastTarget = true;

            if (UIStyle.Vignette != null)
            {
                var vig = UIStyle.Stretch(root, "Vignette").gameObject.AddComponent<Image>();
                vig.sprite = UIStyle.Vignette;
                vig.color = new Color(1f, 1f, 1f, 0.75f);
                vig.raycastTarget = false;
            }

            UIStyle.Label(root, "Title", "星 海 汉 诺 塔", 78, GameConfig.Gold, TextAnchor.UpperLeft,
                new Vector2(0f, 0.5f), new Vector2(0f, 0.5f), new Vector2(112f, 300f), new Vector2(1000f, 100f), true);
            UIStyle.Label(root, "Subtitle", "STAR HANOI   ·   第一章   ·   星海庙宇", 21,
                new Color(0.58f, 0.68f, 0.84f), TextAnchor.UpperLeft,
                new Vector2(0f, 0.5f), new Vector2(0f, 0.5f), new Vector2(114f, 228f), new Vector2(900f, 32f));

            UIStyle.Panel(root, "Divider", new Vector2(0f, 0.5f), new Vector2(0f, 0.5f),
                new Vector2(112f, 196f), new Vector2(150f, 3f), new Color(0.95f, 0.78f, 0.42f, 0.9f), false);

            _introStory = UIStyle.Label(root, "Story",
                "浩瀚的星海中，一颗蓝色星球静静旋转。\n" +
                "星球之上，一座辉煌的庙宇矗立在星光里，三根金柱托起沉睡的玉盘。\n\n" +
                "锦帘垂落，夺宝规则浮现——\n" +
                "每次只可取一根金柱顶端的玉盘；\n" +
                "大盘不可置于小盘之上；\n" +
                "将全部玉盘移至最右金柱，星门便会开启。\n\n" +
                "守塔者的声音在殿中回响：\n" +
                "「旅人，证明你的智慧，星门为你而开。」",
                20, new Color(0.82f, 0.87f, 0.94f), TextAnchor.UpperLeft,
                new Vector2(0f, 0.5f), new Vector2(0f, 0.5f), new Vector2(114f, 5f), new Vector2(900f, 350f),
                false, 1.35f);

            UIStyle.Button(root, "StartButton", "开始试炼", new Vector2(0f, 0.5f), new Vector2(0f, 0.5f),
                new Vector2(114f, -262f), new Vector2(238f, 64f), () => OnStart?.Invoke(), true);
            UIStyle.Button(root, "SkipButton", "跳过故事", new Vector2(0f, 0.5f), new Vector2(0f, 0.5f),
                new Vector2(372f, -262f), new Vector2(178f, 56f), () => OnSkipStory?.Invoke(), false);
            UIStyle.Label(root, "Hint", "Enter 开始  ·  Esc 跳过", 15, new Color(0.5f, 0.58f, 0.7f),
                TextAnchor.UpperLeft, new Vector2(0f, 0.5f), new Vector2(0f, 0.5f),
                new Vector2(114f, -322f), new Vector2(500f, 26f));

            // 右侧锦帘图案
            var bannerSprite = UIStyle.TexSprite("banner");
            if (bannerSprite != null)
            {
                var art = UIStyle.Rect(root, "BannerArt", new Vector2(1f, 0.5f), new Vector2(1f, 0.5f),
                    new Vector2(-96f, 20f), new Vector2(540f, 540f));
                var img = art.gameObject.AddComponent<Image>();
                img.sprite = bannerSprite;
                img.preserveAspect = true;
                img.color = new Color(1f, 1f, 1f, 0.92f);
                img.raycastTarget = false;
                art.localRotation = Quaternion.Euler(0f, 0f, -2f);
                var ol = art.gameObject.AddComponent<Outline>();
                ol.effectColor = new Color(0.95f, 0.78f, 0.42f, 0.35f);
                ol.effectDistance = new Vector2(4f, -4f);
            }

            UIStyle.SetGroup(_introGroup, false);
        }

        // ------------------------------------------------------------------
        private void BuildPause()
        {
            _pauseGroup = UIStyle.Group(Canvas.transform, "Pause");
            var root = _pauseGroup.transform;

            var bg = UIStyle.Stretch(root, "Bg").gameObject.AddComponent<Image>();
            bg.color = new Color(0.005f, 0.01f, 0.02f, 0.72f);
            bg.raycastTarget = true;

            UIStyle.Panel(root, "Card", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                Vector2.zero, new Vector2(700f, 720f), CardFillSolid);

            UIStyle.Label(root, "Title", "暂  停", 46, GameConfig.Gold, TextAnchor.MiddleCenter,
                new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 292f), new Vector2(600f, 60f), true);
            _pauseBest = UIStyle.Label(root, "Best", "本关最佳 —", 18, GameConfig.Muted, TextAnchor.MiddleCenter,
                new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 244f), new Vector2(600f, 28f));

            UIStyle.Button(root, "Resume", "继续试炼", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(0f, 168f), new Vector2(360f, 58f), () => OnResume?.Invoke(), true);
            UIStyle.Button(root, "Restart", "重来本关", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(0f, 96f), new Vector2(360f, 54f), () => OnRestart?.Invoke(), false);
            UIStyle.Button(root, "Help", "夺宝规则 / 操作", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(0f, 28f), new Vector2(360f, 54f), () => ShowHelp(true), false);

            var musicBtn = UIStyle.Button(root, "Music", "音乐：开", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(-94f, -42f), new Vector2(172f, 50f), () => OnToggleMusic?.Invoke(), false);
            _musicText = musicBtn.GetComponentInChildren<Text>();
            var sfxBtn = UIStyle.Button(root, "Sfx", "音效：开", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(94f, -42f), new Vector2(172f, 50f), () => OnToggleSfx?.Invoke(), false);
            _sfxText = sfxBtn.GetComponentInChildren<Text>();

            UIStyle.Button(root, "Title", "返回开场", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(0f, -112f), new Vector2(360f, 50f), () => OnTitle?.Invoke(), false);
            UIStyle.Button(root, "Quit", "退出游戏", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(0f, -184f), new Vector2(360f, 50f), () => OnQuit?.Invoke(), false);

            UIStyle.Label(root, "Tip", "提示：右键拖拽可以自由观察庙宇；滚轮缩放视角。", 15,
                new Color(0.5f, 0.58f, 0.7f), TextAnchor.MiddleCenter,
                new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, -266f), new Vector2(620f, 26f));

            UIStyle.SetGroup(_pauseGroup, false);
        }

        // ------------------------------------------------------------------
        private void BuildHelp()
        {
            _helpGroup = UIStyle.Group(Canvas.transform, "Help");
            var root = _helpGroup.transform;

            var bg = UIStyle.Stretch(root, "Bg").gameObject.AddComponent<Image>();
            bg.color = new Color(0.005f, 0.01f, 0.02f, 0.78f);
            bg.raycastTarget = true;

            UIStyle.Panel(root, "Card", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                Vector2.zero, new Vector2(1120f, 800f), CardFillSolid);

            UIStyle.Label(root, "Title", "夺宝规则", 44, GameConfig.Gold, TextAnchor.MiddleCenter,
                new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 330f), new Vector2(600f, 56f), true);

            UIStyle.Label(root, "Body",
                "<b>一、</b>每次只可取一根金柱顶端的玉盘。\n" +
                "<b>二、</b>大盘不可置于小盘之上。\n" +
                "<b>三、</b>将全部玉盘从最左金柱移至最右金柱，即通过本关。\n" +
                "<b>四、</b>步数越少，星级越高；最少步数为 2ⁿ − 1。\n\n" +
                "<b>操作</b>\n" +
                "左键点击金柱或玉盘：第一次选中来源柱，第二次点击目标柱完成移动。\n" +
                "右键拖拽：环绕观察；滚轮：拉近拉远；A / D：左右环绕。\n" +
                "H：提示下一步；R：重来本关；Esc：暂停；F1：复位视角。",
                23, new Color(0.84f, 0.88f, 0.95f), TextAnchor.UpperLeft,
                new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 30f), new Vector2(1010f, 520f),
                false, 1.7f);

            UIStyle.Button(root, "Close", "返回", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(0f, -334f), new Vector2(220f, 58f), () => ShowHelp(false), true);

            UIStyle.SetGroup(_helpGroup, false);
        }

        // ------------------------------------------------------------------
        private void BuildWin()
        {
            _winGroup = UIStyle.Group(Canvas.transform, "Win");
            var root = _winGroup.transform;

            var bg = UIStyle.Stretch(root, "Bg").gameObject.AddComponent<Image>();
            bg.color = new Color(0.004f, 0.009f, 0.02f, 0.64f);
            bg.raycastTarget = true;

            UIStyle.Panel(root, "Card", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                Vector2.zero, new Vector2(920f, 700f), CardFillSolid);

            _winTitle = UIStyle.Label(root, "Title", "星 门 开 启", 58, GameConfig.Gold, TextAnchor.MiddleCenter,
                new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 268f), new Vector2(700f, 72f), true);
            _winStars = UIStyle.Label(root, "Stars", "★ ★ ★", 56, new Color(1f, 0.86f, 0.42f), TextAnchor.MiddleCenter,
                new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 186f), new Vector2(600f, 68f), true);
            _winStats = UIStyle.Label(root, "Stats", "", 24, GameConfig.Paper, TextAnchor.UpperCenter,
                new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, 56f), new Vector2(760f, 150f), false, 1.6f);

            var nextButton = UIStyle.Button(root, "Next", "下一关", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(-140f, -220f), new Vector2(238f, 62f), () => OnNext?.Invoke(), true);
            _nextText = nextButton.GetComponentInChildren<Text>();
            UIStyle.Button(root, "Replay", "再试一次", new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f),
                new Vector2(126f, -220f), new Vector2(200f, 56f), () => OnRestart?.Invoke(), false);

            UIStyle.Label(root, "Tip", "玉盘归位，星门为你开启。", 18, GameConfig.Muted, TextAnchor.MiddleCenter,
                new Vector2(0.5f, 0.5f), new Vector2(0.5f, 0.5f), new Vector2(0f, -294f), new Vector2(700f, 28f));

            UIStyle.SetGroup(_winGroup, false);
        }

        // ------------------------------------------------------------------
        public void SetPillarAnchors(Transform[] anchors, Camera cam)
        {
            _pillarAnchors = anchors;
            _camera = cam;
        }

        public void SetPegCounts(int[] counts)
        {
            _pegCounts = counts;
        }

        public void Tick()
        {
            if (_pillarAnchors == null || _camera == null || _pillarLabels == null) return;

            for (int i = 0; i < _pillarLabels.Length && i < _pillarAnchors.Length; i++)
            {
                var anchor = _pillarAnchors[i];
                if (anchor == null) continue;
                Vector3 screen = _camera.WorldToScreenPoint(anchor.position);
                bool visible = screen.z > 0f && screen.x > 40f && screen.x < Screen.width - 40f &&
                               screen.y > 80f && screen.y < Screen.height - 40f;
                var label = _pillarLabels[i];
                label.gameObject.SetActive(visible);
                if (!visible) continue;

                var rt = label.rectTransform;
                rt.position = new Vector3(screen.x, screen.y + 18f, 0f);
                label.text = $"{GameConfig.PegNames[i]}   ×{_pegCounts[i]}";
                label.color = _pegCounts[i] > 0 ? GameConfig.Gold : new Color(0.55f, 0.6f, 0.7f);
            }
        }

        // ------------------------------------------------------------------
        public void Refresh(int level, int disks, int moves, int minMoves, int best, float seconds)
        {
            if (_levelText != null)
            {
                _levelText.text = $"第 {level + 1} 关 · {GameConfig.LevelTitles[level]}";
            }
            if (_subText != null)
            {
                _subText.text = $"玉盘 {disks} · 最少 {minMoves} 步";
            }
            if (_roundText != null)
            {
                _roundText.text = $"STAR HANOI · 第 {level + 1} / {GameConfig.LevelDisks.Length} 章";
            }

            int s = Mathf.FloorToInt(seconds);
            if (_movesText != null)
            {
                _movesText.text = $"步数 {moves} / {minMoves}";
            }
            if (_timeText != null)
            {
                _timeText.text = $"时间 {s / 60:00}:{s % 60:00}";
            }
            if (_bestText != null)
            {
                _bestText.text = best > 0 ? $"最佳 {best} 步" : "最佳 —";
            }

            _lastMoves = moves;
            _lastSeconds = s;
            _lastBest = best;
        }

        public void ShowIntro(bool visible)
        {
            UIStyle.SetGroup(_introGroup, visible);
            UIStyle.SetGroup(_hudGroup, !visible);
            if (visible) UIStyle.SetGroup(_winGroup, false);
        }

        public void ShowPause(bool visible)
        {
            UIStyle.SetGroup(_pauseGroup, visible);
            if (visible)
            {
                int level = Mathf.Clamp(FindLevel(), 0, GameConfig.LevelDisks.Length - 1);
                int best = ScoreStore.GetBest(level);
                if (_pauseBest != null)
                {
                    _pauseBest.text = best > 0 ? $"本关最佳 {best} 步" : "本关最佳 —";
                }
            }
        }

        private int _currentLevel;

        public void SetCurrentLevel(int level) => _currentLevel = level;
        private int FindLevel() => _currentLevel;

        public void ShowHelp(bool visible)
        {
            UIStyle.SetGroup(_helpGroup, visible);
        }

        public void ShowWin(int stars, int moves, int best, float seconds, int level, bool hasNext)
        {
            UIStyle.SetGroup(_winGroup, true);
            int s = Mathf.FloorToInt(seconds);
            if (_winTitle != null) _winTitle.text = hasNext ? "星 门 开 启" : "试 炼 完 成";
            if (_nextText != null) _nextText.text = hasNext ? "下一关" : "返回开场";
            if (_winStars != null)
            {
                string starText = new string('★', Mathf.Clamp(stars, 1, 3)) +
                                  new string('☆', 3 - Mathf.Clamp(stars, 1, 3));
                _winStars.text = string.Join(" ", starText.ToCharArray());
            }
            if (_winStats != null)
            {
                _winStats.text =
                    $"步数  <b>{moves}</b>      最少 {GameConfig.MinMoves(GameConfig.LevelDisks[level])} 步      用时 {s / 60:00}:{s % 60:00}\n" +
                    (best > 0 ? $"历史最佳  <b>{best}</b> 步" : "首次通关，已记录最佳成绩");
            }
            UIStyle.SetGroup(_hudGroup, false);
        }

        public void HideWin()
        {
            UIStyle.SetGroup(_winGroup, false);
            UIStyle.SetGroup(_hudGroup, true);
        }

        public void Toast(string message, float duration = 2.2f)
        {
            if (_toastText == null) return;
            _toastText.text = message;
            if (_toastRoutine != null) StopCoroutine(_toastRoutine);
            _toastRoutine = StartCoroutine(ToastRoutine(duration));
        }

        private IEnumerator ToastRoutine(float duration)
        {
            if (_toastGroup == null) yield break;
            _toastGroup.alpha = 1f;
            yield return new WaitForSecondsRealtime(duration);
            float t = 0f;
            while (t < 0.45f)
            {
                t += Time.unscaledDeltaTime;
                _toastGroup.alpha = 1f - t / 0.45f;
                yield return null;
            }
            _toastGroup.alpha = 0f;
            _toastRoutine = null;
        }

        public void SetSoundLabels(bool music, bool sfx)
        {
            if (_musicText != null) _musicText.text = music ? "音乐：开" : "音乐：关";
            if (_sfxText != null) _sfxText.text = sfx ? "音效：开" : "音效：关";
        }

        public void FlashHud()
        {
            // 预留：受击/错误时 HUD 轻微闪烁
        }

        public bool PointerOverUI()
        {
            return EventSystem.current != null && EventSystem.current.IsPointerOverGameObject();
        }
    }
}
