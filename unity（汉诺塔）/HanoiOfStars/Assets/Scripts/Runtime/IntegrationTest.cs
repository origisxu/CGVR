using System.Collections;
using UnityEngine;
using UnityEngine.UI;

namespace StarHanoi
{
    /// <summary>
    /// 构建产物集成自检（-test 参数触发）：
    /// 1) 从相机向三根金柱屏幕位置发射射线，验证拾取命中正确的柱/盘；
    /// 2) 通过 UI 按钮的 onClick 事件验证界面事件链；
    /// 3) 验证选中、合法移动、非法操作、暂停/恢复。
    /// 结果写入 Player.log，供自动化验收。
    /// </summary>
    public class IntegrationTest : MonoBehaviour
    {
        private GameManager _gm;
        private UIManager _ui;
        private int _pass;
        private int _fail;

        public void Init(GameManager gm, UIManager ui)
        {
            _gm = gm;
            _ui = ui;
            StartCoroutine(Run());
        }

        private void Check(bool ok, string name, string detail = "")
        {
            if (ok) _pass++;
            else _fail++;
            Debug.Log($"[IT] {(ok ? "PASS" : "FAIL")} {name} {detail}");
        }

        private IEnumerator Run()
        {
            yield return new WaitForSeconds(1.8f);
            _gm.BeginPlay();
            yield return new WaitForSeconds(0.6f);

            // 1. 三根金柱的屏幕射线拾取
            for (int i = 0; i < GameConfig.PegCount; i++)
            {
                Vector3 world = _gm.World.Pillars[i].transform.position + Vector3.up * 1.4f;
                Vector3 screen = _gm.World.Camera.WorldToScreenPoint(world);
                bool hitOk = false;
                if (screen.z > 0f)
                {
                    Ray ray = _gm.World.Camera.ScreenPointToRay(screen);
                    if (Physics.Raycast(ray, out RaycastHit hit, 80f))
                    {
                        var disk = hit.collider.GetComponentInParent<DiskView>();
                        var pillar = hit.collider.GetComponentInParent<Pillar>();
                        int index = disk != null ? disk.PegIndex : (pillar != null ? pillar.Index : -1);
                        hitOk = index == i;
                        Check(hitOk, $"RaycastPillar{i}", $"hit={hit.collider.name}, index={index}");
                    }
                }
                if (!hitOk) Check(false, $"RaycastPillar{i}", "未命中");
            }

            // 2. UI 提示按钮事件
            var hintGo = GameObject.Find("HintButton");
            var hintBtn = hintGo != null ? hintGo.GetComponent<Button>() : null;
            Check(hintBtn != null, "FindHintButton");
            if (hintBtn != null)
            {
                hintBtn.onClick.Invoke();
                yield return null;
                Check(_gm.SelectedPeg == 0, "HintSelectsSource", $"selected={_gm.SelectedPeg}");
            }

            // 3. 选中 / 移动
            _gm.Deselect();
            _gm.OnPillarClicked(0);
            Check(_gm.SelectedPeg == 0, "SelectPegA", $"selected={_gm.SelectedPeg}");
            _gm.OnPillarClicked(2);
            yield return new WaitForSeconds(1.0f);
            Check(_gm.Moves == 1, "MoveCount", $"moves={_gm.Moves}");
            Check(_gm.Model.Count(2) == 1, "DiskOnPegC", $"count={_gm.Model.Count(2)}");

            // 4. 非法选择空柱
            _gm.OnPillarClicked(1);
            Check(_gm.SelectedPeg == -1, "EmptyPegRejected", $"selected={_gm.SelectedPeg}");

            // 5. 暂停 / 恢复
            _gm.TogglePause();
            Check(_gm.State == GameState.Paused, "Pause", $"state={_gm.State}");
            _gm.Resume();
            Check(_gm.State == GameState.Playing, "Resume", $"state={_gm.State}");

            // 6. 星级计算
            Check(GameConfig.Stars(7, 3) == 3 && GameConfig.Stars(8, 3) == 2 && GameConfig.Stars(12, 3) == 1,
                "StarRating");

            Debug.Log($"[IT] RESULT pass={_pass} fail={_fail}");
            yield return new WaitForSeconds(0.5f);
            Application.Quit();
        }
    }
}
