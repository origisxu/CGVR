using System.Collections;
using UnityEngine;

namespace StarHanoi
{
    /// <summary>轨道相机：右键旋转、滚轮缩放、A/D/W/S 辅助，带开场运镜与受击震动。</summary>
    public class CameraRig : MonoBehaviour
    {
        public Camera Cam;
        public Vector3 Pivot = new Vector3(0f, 2.15f, 0f);
        public float Yaw = 0f;
        public float Pitch = 10f;
        public float Distance = 10.6f;
        public float MinDistance = 4.5f;
        public float MaxDistance = 15f;
        public bool InputEnabled = true;

        private float _shakeTime;
        private float _shakeAmp;
        private Vector3 _shakeOffset;

        public void Init(Camera cam)
        {
            Cam = cam;
            Apply();
        }

        private void Update()
        {
            if (InputEnabled)
            {
                HandleInput();
            }

            if (_shakeTime > 0f)
            {
                _shakeTime -= Time.deltaTime;
                _shakeOffset = Random.insideUnitSphere * _shakeAmp * Mathf.Clamp01(_shakeTime * 3f);
            }
            else
            {
                _shakeOffset = Vector3.zero;
            }

            Apply();
        }

        private void HandleInput()
        {
            if (Input.GetMouseButton(1))
            {
                Yaw += Input.GetAxis("Mouse X") * 4.5f;
                Pitch -= Input.GetAxis("Mouse Y") * 3.2f;
            }

            float scroll = Input.GetAxis("Mouse ScrollWheel");
            if (Mathf.Abs(scroll) > 0.0001f)
            {
                Distance = Mathf.Clamp(Distance - scroll * 4f, MinDistance, MaxDistance);
            }

            float dt = Time.unscaledDeltaTime;
            if (Input.GetKey(KeyCode.A)) Yaw -= 45f * dt;
            if (Input.GetKey(KeyCode.D)) Yaw += 45f * dt;
            if (Input.GetKey(KeyCode.W)) Distance = Mathf.Clamp(Distance - 3f * dt, MinDistance, MaxDistance);
            if (Input.GetKey(KeyCode.S)) Distance = Mathf.Clamp(Distance + 3f * dt, MinDistance, MaxDistance);

            Pitch = Mathf.Clamp(Pitch, 2f, 55f);
        }

        private void Apply()
        {
            if (Cam == null) return;
            Quaternion rot = Quaternion.Euler(Pitch, Yaw, 0f);
            Cam.transform.position = Pivot + rot * new Vector3(0f, 0f, -Distance) + _shakeOffset;
            Cam.transform.LookAt(Pivot + new Vector3(0f, 0.12f, 0f));
        }

        public void Shake(float amplitude = 0.10f, float duration = 0.30f)
        {
            _shakeAmp = amplitude;
            _shakeTime = duration;
        }

        public void SnapToGameplay()
        {
            Yaw = 0f;
            Pitch = 10f;
            Distance = 10.6f;
            Apply();
        }

        /// <summary>开场：从更高更远的位置缓缓推到供桌前。</summary>
        public IEnumerator IntroFlight()
        {
            InputEnabled = false;
            float t = 0f;
            const float duration = 3.6f;
            float yaw0 = -26f, pitch0 = 30f, dist0 = 15.0f;
            while (t < 1f)
            {
                t += Time.deltaTime / duration;
                float e = Mathf.SmoothStep(0f, 1f, Mathf.Clamp01(t));
                Yaw = Mathf.Lerp(yaw0, 0f, e);
                Pitch = Mathf.Lerp(pitch0, 10f, e);
                Distance = Mathf.Lerp(dist0, 10.6f, e);
                yield return null;
            }
            InputEnabled = true;
        }
    }
}
