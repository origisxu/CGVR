using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace StarHanoi
{
    public enum GameState { Intro, Playing, Paused, Won }

    /// <summary>
    /// 游戏主控：状态机、关卡流程、汉诺塔规则裁决、移动动画、计分与存档。
    /// </summary>
    public class GameManager : MonoBehaviour
    {
        public WorldRefs World;
        public UIManager UI;
        public AudioDirector Audio;

        public GameState State { get; private set; } = GameState.Intro;
        public HanoiModel Model { get; private set; }
        public int LevelIndex { get; private set; }
        public int Moves { get; private set; }
        public float Elapsed { get; private set; }
        public int SelectedPeg { get; private set; } = -1;
        public bool Busy { get; private set; }
        public IReadOnlyList<DiskView> Disks => _disks;

        private readonly List<DiskView> _disks = new List<DiskView>();
        private Coroutine _introRoutine;
        private float _uiTimer;
        private Material _runeMaterial;

        public void Initialize(WorldRefs world, UIManager ui, AudioDirector audio)
        {
            World = world;
            UI = ui;
            Audio = audio;
            _runeMaterial = WorldBuilder.RuneMaterial();

            UI.SetPillarAnchors(new[]
            {
                World.Pillars[0].LabelAnchor,
                World.Pillars[1].LabelAnchor,
                World.Pillars[2].LabelAnchor,
            }, World.Camera);

            BindUI();
            BuildLevel(0);
            ShowIntro();
        }

        private void BindUI()
        {
            UI.OnStart += BeginPlay;
            UI.OnSkipStory += BeginPlay;
            UI.OnRestart += RestartLevel;
            UI.OnHint += ShowHint;
            UI.OnPause += TogglePause;
            UI.OnResume += Resume;
            UI.OnNext += NextLevel;
            UI.OnQuit += QuitGame;
            UI.OnTitle += BackToTitle;
            UI.OnToggleMusic += ToggleMusic;
            UI.OnToggleSfx += ToggleSfx;
        }

        private void Update()
        {
            if (State == GameState.Playing)
            {
                Elapsed += Time.deltaTime;
            }

            _uiTimer -= Time.deltaTime;
            if (_uiTimer <= 0f)
            {
                _uiTimer = 0.1f;
                RefreshHud();
            }
            UI.Tick();
        }

        // ------------------------------------------------------------------
        private void RefreshHud()
        {
            if (Model == null) return;
            UI.Refresh(LevelIndex, Model.DiskCount, Moves, Model.MinMoves,
                ScoreStore.GetBest(LevelIndex), Elapsed);
        }

        private void ShowIntro()
        {
            State = GameState.Intro;
            UI.SetCurrentLevel(0);
            UI.ShowPause(false);
            UI.HideWin();          // 先恢复 HUD 组，再由 ShowIntro 隐藏
            UI.ShowIntro(true);
            Audio.StopNarration();
            Audio.PlayNarration(false);
            if (_introRoutine != null) StopCoroutine(_introRoutine);
            _introRoutine = StartCoroutine(World.Rig.IntroFlight());
        }

        public void BeginPlay()
        {
            if (State != GameState.Intro) return;
            if (_introRoutine != null)
            {
                StopCoroutine(_introRoutine);
                _introRoutine = null;
            }
            World.Rig.InputEnabled = true;
            World.Rig.SnapToGameplay();
            State = GameState.Playing;
            Audio.StopNarration();
            UI.ShowIntro(false);
            UI.ShowPause(false);
            UI.HideWin();
            Audio.PlayClick();
            UI.Toast("点击金柱或玉盘选择；再次点击目标金柱完成移动");
            RefreshHud();
        }

        // ------------------------------------------------------------------
        public void BuildLevel(int level)
        {
            LevelIndex = Mathf.Clamp(level, 0, GameConfig.LevelDisks.Length - 1);
            Model = new HanoiModel(GameConfig.LevelDisks[LevelIndex]);
            Moves = 0;
            Elapsed = 0f;
            SelectedPeg = -1;
            Busy = false;
            HintFrom = HintTo = -1;

            foreach (var d in _disks)
            {
                if (d != null) Destroy(d.gameObject);
            }
            _disks.Clear();

            int n = Model.DiskCount;
            for (int size = 1; size <= n; size++)
            {
                var mat = WorldBuilder.DiskMaterial(size);
                var disk = WorldBuilder.CreateDisk(size, n, World.DiskRoot, mat, _runeMaterial);
                disk.transform.position = GameConfig.DiskRestPosition(0, n - size);
                disk.PegIndex = 0;
                disk.StackIndex = n - size;
                _disks.Add(disk);
            }

            UpdatePegCounts();
            UpdatePillarSelection();
            if (World.Effects != null) World.Effects.ResetEffects();
            UI.SetCurrentLevel(LevelIndex);
            UI.HideWin();
            UI.SetPegCounts(new[] { Model.Count(0), Model.Count(1), Model.Count(2) });
            RefreshHud();
        }

        public int HintFrom { get; private set; } = -1;
        public int HintTo { get; private set; } = -1;

        private void UpdatePegCounts()
        {
            UI.SetPegCounts(new[] { Model.Count(0), Model.Count(1), Model.Count(2) });
        }

        private void UpdatePillarSelection()
        {
            for (int i = 0; i < World.Pillars.Length; i++)
            {
                World.Pillars[i].SetSelected(i == SelectedPeg);
            }
        }

        // ------------------------------------------------------------------
        public void OnPillarClicked(int peg)
        {
            if (State != GameState.Playing || Busy) return;
            if (peg < 0 || peg >= GameConfig.PegCount) return;

            if (SelectedPeg < 0)
            {
                if (Model.Count(peg) == 0)
                {
                    Audio.PlayInvalid();
                    World.Rig.Shake(0.05f, 0.18f);
                    UI.Toast($"{GameConfig.PegNames[peg]} 上没有玉盘");
                    return;
                }
                SelectedPeg = peg;
                UpdatePillarSelection();
                Audio.PlaySelect();
                UI.Toast($"已选中 {GameConfig.PegNames[peg]} · 顶端玉盘 {Model.TopDisk(peg)} 号");
            }
            else if (SelectedPeg == peg)
            {
                SelectedPeg = -1;
                UpdatePillarSelection();
                UI.Toast("已取消选择");
            }
            else
            {
                int from = SelectedPeg;
                SelectedPeg = -1;
                UpdatePillarSelection();
                RequestMove(from, peg);
            }
        }

        public void Deselect()
        {
            if (SelectedPeg < 0) return;
            SelectedPeg = -1;
            UpdatePillarSelection();
        }

        public void RequestMove(int from, int to)
        {
            if (State != GameState.Playing || Busy) return;
            if (from == to) return;

            if (!Model.CanMove(from, to))
            {
                InvalidMove(from, to);
                return;
            }

            int diskSize = Model.TopDisk(from);
            Model.TryMove(from, to);
            int stack = Model.Count(to) - 1;
            var view = _disks.Find(d => d.Size == diskSize);
            if (view == null)
            {
                Debug.LogWarning($"[GameManager] 找不到玉盘 {diskSize} 的视图");
                Busy = false;
                Moves++;
                UpdatePegCounts();
                RefreshHud();
                if (Model.IsSolved) Win();
                return;
            }

            Busy = true;
            SelectedPeg = -1;
            UpdatePillarSelection();
            StartCoroutine(MoveRoutine(view, from, to, stack));
        }

        private IEnumerator MoveRoutine(DiskView view, int from, int to, int stack)
        {
            Vector3 target = GameConfig.DiskRestPosition(to, stack);
            yield return view.AnimateMove(target, to, stack, 0.42f);

            Audio.PlayMove();
            Moves++;
            Busy = false;
            HintFrom = HintTo = -1;
            UpdatePegCounts();
            RefreshHud();

            if (Model.IsSolved)
            {
                Win();
            }
        }

        private void InvalidMove(int from, int to)
        {
            Audio.PlayInvalid();
            World.Rig.Shake(0.14f, 0.32f);
            UI.Toast("无法移动：" + Model.WhyCannotMove(from, to));
            World.Pillars[from].FlashInvalid();
            World.Pillars[to].FlashInvalid();
        }

        // ------------------------------------------------------------------
        public void ShowHint()
        {
            if (State != GameState.Playing || Busy) return;
            var solution = Model.SolveFromCurrent();
            if (solution.Count == 0) return;

            var move = solution[0];
            HintFrom = move.From;
            HintTo = move.To;
            SelectedPeg = move.From;
            UpdatePillarSelection();
            Audio.PlaySelect();
            UI.Toast($"提示：把 {GameConfig.PegNames[move.From]} 顶端的玉盘移到 {GameConfig.PegNames[move.To]}");
        }

        public void ApplyHint()
        {
            if (HintFrom < 0 || HintTo < 0) return;
            int from = HintFrom, to = HintTo;
            HintFrom = HintTo = -1;
            RequestMove(from, to);
        }

        // ------------------------------------------------------------------
        private void Win()
        {
            State = GameState.Won;
            Busy = false;
            SelectedPeg = -1;
            UpdatePillarSelection();

            bool record = ScoreStore.Submit(LevelIndex, Moves);
            int best = ScoreStore.GetBest(LevelIndex);
            int stars = GameConfig.Stars(Moves, Model.DiskCount);

            Audio.PlayWin();
            Audio.PlayNarration(true);
            World.Rig.Shake(0.08f, 0.4f);

            if (World.Effects != null)
            {
                World.Effects.PlayWin(World.Pillars[2].transform.position + Vector3.up * 1.6f);
            }

            UI.ShowWin(stars, Moves, best, Elapsed, LevelIndex,
                LevelIndex + 1 < GameConfig.LevelDisks.Length);
            if (record) UI.Toast("新纪录！");
        }

        // ------------------------------------------------------------------
        public void StartLevel(int level)
        {
            StopAllCoroutines();
            _introRoutine = null;
            BuildLevel(level);
            State = GameState.Playing;
            UI.ShowIntro(false);
            UI.ShowPause(false);
            UI.HideWin();
            World.Rig.InputEnabled = true;
            World.Rig.SnapToGameplay();
            Audio.StopNarration();
            Audio.PlayClick();
            UI.Toast($"第 {level + 1} 关 · {GameConfig.LevelTitles[level]}");
        }

        public void RestartLevel()
        {
            if (State == GameState.Intro)
            {
                BeginPlay();
                return;
            }
            StartLevel(LevelIndex);
        }

        public void NextLevel()
        {
            if (State == GameState.Won)
            {
                if (LevelIndex + 1 < GameConfig.LevelDisks.Length)
                {
                    StartLevel(LevelIndex + 1);
                }
                else
                {
                    BackToTitle();
                }
            }
            else
            {
                StartLevel(Mathf.Min(LevelIndex + 1, GameConfig.LevelDisks.Length - 1));
            }
        }

        public void BackToTitle()
        {
            StopAllCoroutines();
            _introRoutine = null;
            BuildLevel(0);
            UI.HideWin();
            UI.ShowPause(false);
            ShowIntro();
        }

        public void TogglePause()
        {
            if (State == GameState.Playing)
            {
                State = GameState.Paused;
                Audio.PlayClick();
                UI.ShowPause(true);
            }
            else if (State == GameState.Paused)
            {
                Resume();
            }
        }

        public void Resume()
        {
            if (State != GameState.Paused) return;
            State = GameState.Playing;
            UI.ShowPause(false);
            Audio.PlayClick();
        }

        public void ResetView()
        {
            World.Rig.SnapToGameplay();
        }

        public void ToggleMusic()
        {
            Audio.SetMusicEnabled(!Audio.MusicEnabled);
            UI.SetSoundLabels(Audio.MusicEnabled, Audio.SfxEnabled);
            UI.Toast(Audio.MusicEnabled ? "音乐已开启" : "音乐已关闭");
        }

        public void ToggleSfx()
        {
            Audio.SetSfxEnabled(!Audio.SfxEnabled);
            UI.SetSoundLabels(Audio.MusicEnabled, Audio.SfxEnabled);
            Audio.PlayClick();
            UI.Toast(Audio.SfxEnabled ? "音效已开启" : "音效已关闭");
        }

        public void QuitGame()
        {
#if UNITY_EDITOR
            UnityEditor.EditorApplication.isPlaying = false;
#else
            Application.Quit();
#endif
        }
    }
}
