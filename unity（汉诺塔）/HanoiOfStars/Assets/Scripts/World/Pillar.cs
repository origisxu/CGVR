using UnityEngine;

namespace StarHanoi
{
    /// <summary>点击交互用的金柱：负责高亮光环与选中脉冲。</summary>
    public class Pillar : MonoBehaviour
    {
        public int Index;
        public Transform LabelAnchor;
        public Transform Ring;
        public Renderer Shaft;
        public Color BaseColor = GameConfig.Gold;

        private bool _hover;
        private bool _selected;
        private float _flashTime;

        public bool IsActive => _hover || _selected;

        public void SetHover(bool value) => _hover = value;
        public void SetSelected(bool value) => _selected = value;

        public void FlashInvalid()
        {
            _flashTime = 0.55f;
        }

        private void Update()
        {
            bool on = _hover || _selected;
            if (Ring != null)
            {
                if (!Ring.gameObject.activeSelf && on) Ring.gameObject.SetActive(true);
                if (Ring.gameObject.activeSelf && !on && _flashTime <= 0f) Ring.gameObject.SetActive(false);

                if (Ring.gameObject.activeSelf)
                {
                    float pulse = 0.92f + 0.10f * Mathf.Sin(Time.time * 4.5f);
                    float flash = _flashTime > 0f ? 1.35f : 1f;
                    Ring.localScale = new Vector3(1.5f * pulse * flash, 2.0f * pulse * flash, 1f);
                    var cam = Camera.main;
                    if (cam != null) Ring.rotation = cam.transform.rotation;   // 面向相机的光斑
                }
            }

            if (_flashTime > 0f)
            {
                _flashTime -= Time.deltaTime;
                if (Ring != null && !Ring.gameObject.activeSelf) Ring.gameObject.SetActive(true);
            }

            if (Shaft != null)
            {
                var mat = Shaft.sharedMaterial;
                if (mat != null && mat.HasProperty("_EmissionColor"))
                {
                    float e = on ? 0.45f : 0f;
                    mat.SetColor("_EmissionColor", GameConfig.Gold * e);
                }
            }
        }
    }
}
