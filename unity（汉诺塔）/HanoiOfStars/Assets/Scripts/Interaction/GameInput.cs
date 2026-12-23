using UnityEngine;

namespace StarHanoi
{
    /// <summary>
    /// 鼠标/键盘交互：射线拾取金柱与玉盘、悬停高亮、点击选择与移动、快捷键。
    /// UI 使用 EventSystem，本类会避开指针位于 UI 上的点击。
    /// </summary>
    public class GameInput : MonoBehaviour
    {
        private GameManager _gm;
        private UIManager _ui;
        private Camera _cam;
        private int _hoverPeg = -1;

        public void Init(GameManager gm, UIManager ui, Camera cam)
        {
            _gm = gm;
            _ui = ui;
            _cam = cam;
        }

        private void Update()
        {
            if (_gm == null) return;

            HandleKeyboard();

            if (_gm.State != GameState.Playing)
            {
                ClearHover();
                return;
            }
            if (_ui != null && _ui.PointerOverUI())
            {
                ClearHover();
                return;
            }

            UpdateHover();
            if (Input.GetMouseButtonDown(0))
            {
                HandleClick();
            }
        }

        private void HandleKeyboard()
        {
            if (Input.GetKeyDown(KeyCode.Escape))
            {
                if (_ui != null && _ui.HelpVisible)
                {
                    _ui.ShowHelp(false);
                }
                else if (_gm.State == GameState.Intro)
                {
                    _gm.BeginPlay();
                }
                else
                {
                    _gm.TogglePause();
                }
            }

            if (Input.GetKeyDown(KeyCode.Return) || Input.GetKeyDown(KeyCode.Space))
            {
                if (_gm.State == GameState.Intro) _gm.BeginPlay();
                else if (_gm.State == GameState.Won) _gm.NextLevel();
            }

            if (Input.GetKeyDown(KeyCode.H)) _gm.ShowHint();
            if (Input.GetKeyDown(KeyCode.R)) _gm.RestartLevel();
            if (Input.GetKeyDown(KeyCode.F1)) _gm.ResetView();

            if (Input.GetKeyDown(KeyCode.Alpha1)) _gm.OnPillarClicked(0);
            if (Input.GetKeyDown(KeyCode.Alpha2)) _gm.OnPillarClicked(1);
            if (Input.GetKeyDown(KeyCode.Alpha3)) _gm.OnPillarClicked(2);
        }

        private void HandleClick()
        {
            Ray ray = _cam.ScreenPointToRay(Input.mousePosition);
            if (!Physics.Raycast(ray, out RaycastHit hit, 80f))
            {
                _gm.Deselect();
                return;
            }

            var disk = hit.collider.GetComponentInParent<DiskView>();
            if (disk != null)
            {
                _gm.OnPillarClicked(disk.PegIndex);
                return;
            }

            var pillar = hit.collider.GetComponentInParent<Pillar>();
            if (pillar != null)
            {
                _gm.OnPillarClicked(pillar.Index);
                return;
            }

            _gm.Deselect();
        }

        private void UpdateHover()
        {
            Ray ray = _cam.ScreenPointToRay(Input.mousePosition);
            if (!Physics.Raycast(ray, out RaycastHit hit, 80f))
            {
                ClearHover();
                return;
            }

            int peg = -1;
            DiskView disk = hit.collider.GetComponentInParent<DiskView>();
            if (disk != null) peg = disk.PegIndex;
            if (peg < 0)
            {
                Pillar pillar = hit.collider.GetComponentInParent<Pillar>();
                if (pillar != null) peg = pillar.Index;
            }

            if (peg != _hoverPeg)
            {
                ClearHover();
                _hoverPeg = peg;
                if (peg >= 0) _gm.World.Pillars[peg].SetHover(true);
            }

            // 玉盘悬停微微上浮
            foreach (var d in _gm.Disks)
            {
                bool on = peg >= 0 && d.PegIndex == peg && !d.IsMoving && d.Size == _gm.Model.TopDisk(peg);
                d.SetHover(on);
            }
        }

        private void ClearHover()
        {
            if (_hoverPeg >= 0 && _gm.World.Pillars != null)
            {
                _gm.World.Pillars[_hoverPeg].SetHover(false);
            }
            _hoverPeg = -1;
            if (_gm.Disks != null)
            {
                foreach (var d in _gm.Disks) d.SetHover(false);
            }
        }
    }
}
