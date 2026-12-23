using System.Collections;
using System.Collections.Generic;
using UnityEngine;

namespace StarHanoi
{
    /// <summary>音频总控：环境音乐、音效、旁白与音量开关。</summary>
    public class AudioDirector : MonoBehaviour
    {
        private AudioSource _music;
        private AudioSource _sfx;
        private AudioSource _voice;
        private readonly Dictionary<string, AudioClip> _cache = new Dictionary<string, AudioClip>();

        public bool MusicEnabled { get; private set; } = true;
        public bool SfxEnabled { get; private set; } = true;

        private const float MusicVolume = 0.30f;
        private Coroutine _duckRoutine;

        public void Build()
        {
            _music = gameObject.AddComponent<AudioSource>();
            _music.loop = true;
            _music.playOnAwake = false;
            _music.spatialBlend = 0f;
            _music.volume = MusicVolume;

            _sfx = gameObject.AddComponent<AudioSource>();
            _sfx.loop = false;
            _sfx.playOnAwake = false;
            _sfx.spatialBlend = 0f;
            _sfx.volume = 0.9f;

            _voice = gameObject.AddComponent<AudioSource>();
            _voice.loop = false;
            _voice.playOnAwake = false;
            _voice.spatialBlend = 0f;
            _voice.volume = 1f;

            _music.clip = Clip("ambient_space");
            if (_music.clip != null)
            {
                _music.Play();
            }
        }

        public AudioClip Clip(string name)
        {
            if (_cache.TryGetValue(name, out var clip)) return clip;
            clip = Resources.Load<AudioClip>("Audio/" + name);
            if (clip == null)
            {
                Debug.LogWarning($"[AudioDirector] 找不到音频 Audio/{name}");
            }
            _cache[name] = clip;
            return clip;
        }

        public void PlaySfx(string name, float volume = 1f)
        {
            if (!SfxEnabled) return;
            var clip = Clip(name);
            if (clip != null) _sfx.PlayOneShot(clip, volume);
        }

        public void PlaySelect() => PlaySfx("sfx_select", 0.75f);
        public void PlayMove() => PlaySfx("sfx_move", 0.9f);
        public void PlayInvalid() => PlaySfx("sfx_invalid", 0.85f);
        public void PlayWin() => PlaySfx("sfx_win", 1f);
        public void PlayClick() => PlaySfx("sfx_click", 0.6f);
        public void PlayGate() => PlaySfx("sfx_gate", 0.8f);

        public void PlayNarration(bool win)
        {
            var clip = Clip(win ? "narration_win" : "narration_intro");
            if (clip == null) return;
            _voice.Stop();
            _voice.clip = clip;
            _voice.Play();
            if (_duckRoutine != null) StopCoroutine(_duckRoutine);
            _duckRoutine = StartCoroutine(Duck(clip.length));
        }

        public void StopNarration()
        {
            if (_voice != null) _voice.Stop();
            if (_duckRoutine != null)
            {
                StopCoroutine(_duckRoutine);
                _duckRoutine = null;
            }
            if (_music != null && MusicEnabled) _music.volume = MusicVolume;
        }

        private IEnumerator Duck(float duration)
        {
            if (_music == null) yield break;
            float original = MusicEnabled ? MusicVolume : 0f;
            float t = 0f;
            while (t < 0.6f)
            {
                t += Time.unscaledDeltaTime;
                _music.volume = Mathf.Lerp(original, original * 0.28f, t / 0.6f);
                yield return null;
            }
            _music.volume = original * 0.28f;

            yield return new WaitForSecondsRealtime(Mathf.Max(0.1f, duration - 1.2f));

            t = 0f;
            while (t < 1.4f)
            {
                t += Time.unscaledDeltaTime;
                _music.volume = Mathf.Lerp(original * 0.28f, original, t / 1.4f);
                yield return null;
            }
            _music.volume = original;
            _duckRoutine = null;
        }

        public void SetMusicEnabled(bool enabled)
        {
            MusicEnabled = enabled;
            if (_music != null)
            {
                _music.volume = enabled ? MusicVolume : 0f;
                if (!enabled) _music.Pause();
                else if (!_music.isPlaying) _music.Play();
            }
            PlayerPrefs.SetInt("StarHanoi.Music", enabled ? 1 : 0);
        }

        public void SetSfxEnabled(bool enabled)
        {
            SfxEnabled = enabled;
            if (_sfx != null) _sfx.mute = !enabled;
            PlayerPrefs.SetInt("StarHanoi.Sfx", enabled ? 1 : 0);
        }

        public void LoadSettings()
        {
            SetMusicEnabled(PlayerPrefs.GetInt("StarHanoi.Music", 1) == 1);
            SetSfxEnabled(PlayerPrefs.GetInt("StarHanoi.Sfx", 1) == 1);
        }
    }
}
