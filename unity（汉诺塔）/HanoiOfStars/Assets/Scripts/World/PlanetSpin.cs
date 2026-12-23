using UnityEngine;

namespace StarHanoi
{
    /// <summary>让远景星球缓慢自转并轻微起伏。</summary>
    public class PlanetSpin : MonoBehaviour
    {
        public float Speed = 2.5f;
        public float BobAmplitude = 0.6f;
        public float BobSpeed = 0.25f;

        private Vector3 _start;
        private float _phase;

        private void Start()
        {
            _start = transform.position;
            _phase = Random.value * 6f;
        }

        private void Update()
        {
            transform.Rotate(Vector3.up, Speed * Time.deltaTime, Space.World);
            transform.position = _start + Vector3.up * (Mathf.Sin(Time.time * BobSpeed + _phase) * BobAmplitude);
        }
    }
}
