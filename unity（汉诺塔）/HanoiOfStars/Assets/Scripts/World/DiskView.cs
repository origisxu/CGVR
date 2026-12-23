using System.Collections;
using UnityEngine;

namespace StarHanoi
{
    /// <summary>
    /// 玉盘的可视表示：负责摆放、悬停高亮与飞行动画。
    /// 外层 GameObject 不旋转（便于计算位置），内部网格绕 X 轴 -90° 从 Z-up 转为 Y-up。
    /// </summary>
    public class DiskView : MonoBehaviour
    {
        public int Size;             // 1 最小
        public int PegIndex;
        public int StackIndex;
        public bool IsMoving;

        public Transform MeshRoot;
        public Transform RuneRing;
        public BoxCollider HitBox;
        public Renderer[] Renderers;

        private Vector3 _restScale;
        private float _hoverAmount;

        public void Configure(int size, int total, int peg, int stack, Material material, Material runeMaterial)
        {
            Size = size;
            PegIndex = peg;
            StackIndex = stack;

            float r = GameConfig.DiskRadius(size, total);
            MeshRoot.localScale = new Vector3(r, r, 1.2f);
            _restScale = MeshRoot.localScale;

            foreach (var rd in Renderers)
            {
                rd.sharedMaterial = material;
            }

            if (RuneRing != null)
            {
                RuneRing.localPosition = new Vector3(0f, 0.095f, 0f);
                RuneRing.localRotation = Quaternion.Euler(90f, 0f, 0f);
                RuneRing.localScale = new Vector3(1.75f * r, 1.75f * r, 1f);
                var rr = RuneRing.GetComponent<Renderer>();
                if (rr != null) rr.sharedMaterial = runeMaterial;
            }

            if (HitBox != null)
            {
                HitBox.center = new Vector3(0f, 0.09f, 0f);
                HitBox.size = new Vector3(1.9f * r, 0.22f, 1.9f * r);
            }

            transform.position = GameConfig.DiskRestPosition(peg, stack);
            transform.rotation = Quaternion.identity;
        }

        public void PlaceInstant(int peg, int stack)
        {
            PegIndex = peg;
            StackIndex = stack;
            transform.position = GameConfig.DiskRestPosition(peg, stack);
            transform.rotation = Quaternion.identity;
        }

        public void SetTarget(int peg, int stack)
        {
            PegIndex = peg;
            StackIndex = stack;
        }

        private void Update()
        {
            if (IsMoving) return;

            // 悬停时轻微上浮，提供反馈
            float targetY = GameConfig.DiskRestPosition(PegIndex, StackIndex).y + _hoverAmount * 0.06f;
            var p = transform.position;
            p.y = Mathf.Lerp(p.y, targetY, Time.deltaTime * 12f);
            transform.position = p;

            if (MeshRoot != null)
            {
                float s = 1f + _hoverAmount * 0.03f;
                MeshRoot.localScale = new Vector3(_restScale.x * s, _restScale.y * s, _restScale.z);
            }
        }

        public void SetHover(bool value)
        {
            _hoverAmount = value ? 1f : 0f;
        }

        public IEnumerator AnimateMove(Vector3 target, int newPeg, int newStack, float duration = 0.5f)
        {
            IsMoving = true;
            if (HitBox != null) HitBox.enabled = false;

            Vector3 start = transform.position;
            float t = 0f;
            float arc = 0.85f + 0.15f * (Size - 1);
            while (t < 1f)
            {
                t += Time.deltaTime / Mathf.Max(0.05f, duration);
                float e = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(t));
                Vector3 p = Vector3.Lerp(start, target, e);
                p.y += Mathf.Sin(Mathf.Clamp01(t) * Mathf.PI) * arc;
                transform.position = p;
                transform.Rotate(0f, 220f * Time.deltaTime / Mathf.Max(0.05f, duration), 0f, Space.World);
                yield return null;
            }

            transform.position = target;
            transform.rotation = Quaternion.Euler(0f, transform.eulerAngles.y, 0f);
            PegIndex = newPeg;
            StackIndex = newStack;
            IsMoving = false;
            if (HitBox != null) HitBox.enabled = true;
        }
    }
}
