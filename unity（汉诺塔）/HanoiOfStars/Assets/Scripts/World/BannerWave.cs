using UnityEngine;

namespace StarHanoi
{
    /// <summary>锦帘的布料波动：用正弦扰动顶点，简单但足够营造绸缎感。</summary>
    [RequireComponent(typeof(MeshFilter))]
    public class BannerWave : MonoBehaviour
    {
        public float Amplitude = 0.06f;
        public float Speed = 1.15f;

        private Mesh _mesh;
        private Vector3[] _base;
        private float _height = 1f;

        private void Start()
        {
            _mesh = GetComponent<MeshFilter>().mesh;
            _base = _mesh.vertices;
            float maxY = 0f;
            float minY = 0f;
            foreach (var v in _base)
            {
                if (v.y > maxY) maxY = v.y;
                if (v.y < minY) minY = v.y;
            }
            _height = Mathf.Max(0.001f, maxY - minY);
        }

        private void Update()
        {
            if (_mesh == null || _base == null || _base.Length == 0) return;

            var verts = new Vector3[_base.Length];
            float t = Time.time * Speed;
            for (int i = 0; i < _base.Length; i++)
            {
                Vector3 p = _base[i];
                float weight = Mathf.Clamp01(p.y / _height);
                float sway = Mathf.Sin(t + p.x * 2.2f + p.y * 1.6f) * 0.7f
                             + Mathf.Sin(t * 1.7f + p.x * 4.3f) * 0.3f;
                p.z += sway * Amplitude * (0.25f + 0.75f * weight);
                p.x += Mathf.Sin(t * 0.8f + p.y * 1.1f) * Amplitude * 0.25f;
                verts[i] = p;
            }
            _mesh.vertices = verts;
        }
    }
}
