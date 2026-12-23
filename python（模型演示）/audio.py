"""
audio.py —— 程序化生成 Unity 游戏音效与环境音乐

生成到 ``unity/HanoiOfStars/Assets/Resources/Audio/``：

* ambient_space.wav    45 秒太空氛围循环（低频铺底 + 高频闪烁）
* sfx_select.wav       选中玉盘
* sfx_move.wav         放置玉盘
* sfx_invalid.wav      非法移动
* sfx_win.wav          通关
* sfx_click.wav        界面点击
* sfx_gate.wav         星门开启

语音旁白由 make_narration.ps1 调用 Windows SAPI 合成。
"""

from __future__ import annotations

import math
import os
import wave

import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
OUT = os.path.abspath(os.path.join(HERE, "..", "unity", "HanoiOfStars",
                                   "Assets", "Resources", "Audio"))
SR = 44100
rng = np.random.default_rng(2026)


def save_wav(name: str, data: np.ndarray, sr: int = SR, stereo: bool = False) -> None:
    os.makedirs(OUT, exist_ok=True)
    data = np.clip(data, -1.0, 1.0)
    pcm = (data * 32767).astype(np.int16)
    path = os.path.join(OUT, name)
    with wave.open(path, "wb") as f:
        f.setnchannels(2 if stereo else 1)
        f.setsampwidth(2)
        f.setframerate(sr)
        if stereo:
            inter = np.empty(pcm.shape[0] * 2, dtype=np.int16)
            inter[0::2] = pcm
            inter[1::2] = pcm
            f.writeframes(inter.tobytes())
        else:
            f.writeframes(pcm.tobytes())
    print(f"[audio] {name:<22} {len(pcm)/sr:6.2f}s  {os.path.getsize(path)/1024:7.1f} KB")


def env_exp(n: int, attack: float = 0.005, decay: float = 0.25) -> np.ndarray:
    t = np.arange(n) / SR
    a = np.clip(t / max(attack, 1e-5), 0, 1)
    return a * np.exp(-t / max(decay, 1e-5))


def lowpass(x: np.ndarray, cutoff: float) -> np.ndarray:
    """一阶 IIR 低通。"""
    a = math.exp(-2 * math.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


# ---------------------------------------------------------------------------
def ambient() -> None:
    dur = 45.0
    n = int(SR * dur)
    t = np.arange(n) / SR

    # 三层低频铺底，缓慢起伏
    pad = np.zeros(n)
    for freq, amp, lfo in [(55.0, 0.16, 0.031), (82.5, 0.10, 0.043), (110.0, 0.07, 0.027)]:
        mod = 0.65 + 0.35 * np.sin(2 * math.pi * lfo * t + freq)
        pad += amp * mod * np.sin(2 * math.pi * freq * t)

    # 空灵闪烁：随机高频正弦 + 长衰减
    shimmer = np.zeros(n)
    for _ in range(90):
        start = int(rng.integers(0, n - SR))
        length = int(min(rng.integers(int(0.4 * SR), int(2.5 * SR)), n - start))
        if length < 16:
            continue
        tt = np.arange(length) / SR
        f = rng.uniform(700, 2400)
        e = np.exp(-tt / rng.uniform(0.4, 1.4)) * rng.uniform(0.01, 0.035)
        shimmer[start:start + length] += e * np.sin(2 * math.pi * f * tt)

    # 气流噪声（低通），做成立体声左右微差
    noise = lowpass(rng.normal(0, 1, n), 380) * 0.05
    noise *= 0.6 + 0.4 * np.sin(2 * math.pi * 0.013 * t)
    mix = pad + shimmer + noise

    # 慢速呼吸，避免循环接缝
    fade = np.minimum(1, np.minimum(t / 2.0, (dur - t) / 2.0))
    mix *= fade
    # 归一化
    mix = mix / max(1e-6, np.max(np.abs(mix))) * 0.65
    save_wav("ambient_space.wav", mix)


def sfx_select() -> None:
    n = int(0.22 * SR)
    t = np.arange(n) / SR
    tone = 0.45 * env_exp(n, 0.003, 0.08) * np.sin(2 * math.pi * 880 * t)
    tone += 0.20 * env_exp(n, 0.003, 0.05) * np.sin(2 * math.pi * 1320 * t)
    save_wav("sfx_select.wav", tone)


def sfx_move() -> None:
    n = int(0.35 * SR)
    t = np.arange(n) / SR
    # 玉盘落下的沉闷敲击 + 高频碎片
    click = env_exp(n, 0.001, 0.035) * lowpass(rng.normal(0, 1, n), 1800)
    body = 0.55 * env_exp(n, 0.002, 0.09) * np.sin(2 * math.pi * 220 * t)
    chime = 0.25 * env_exp(n, 0.002, 0.18) * np.sin(2 * math.pi * 660 * t)
    save_wav("sfx_move.wav", 0.5 * click + body + chime)


def sfx_invalid() -> None:
    n = int(0.45 * SR)
    t = np.arange(n) / SR
    buzz = 0.4 * env_exp(n, 0.01, 0.22) * np.sign(np.sin(2 * math.pi * 92 * t))
    buzz = lowpass(buzz, 900)
    sub = 0.35 * env_exp(n, 0.01, 0.2) * np.sin(2 * math.pi * 58 * t)
    save_wav("sfx_invalid.wav", 0.55 * buzz + sub)


def sfx_win() -> None:
    dur = 3.2
    n = int(dur * SR)
    out = np.zeros(n)
    notes = [(523.25, 0.0), (659.25, 0.18), (783.99, 0.36), (1046.5, 0.56), (1318.5, 0.80)]
    for f, start in notes:
        s = int(start * SR)
        length = n - s
        t = np.arange(length) / SR
        e = np.exp(-t / 1.1) * np.minimum(1, t / 0.006)
        out[s:] += 0.22 * e * (np.sin(2 * math.pi * f * t) + 0.4 * np.sin(2 * math.pi * f * 2 * t))
    # 光辉铺底
    t = np.arange(n) / SR
    out += 0.05 * np.exp(-t / 2.0) * np.sin(2 * math.pi * 261.63 * t)
    out /= max(1e-6, np.max(np.abs(out))) * 1.25
    save_wav("sfx_win.wav", out)


def sfx_click() -> None:
    n = int(0.12 * SR)
    t = np.arange(n) / SR
    click = env_exp(n, 0.001, 0.018) * rng.normal(0, 1, n)
    click = lowpass(click, 3000)
    tone = 0.25 * env_exp(n, 0.001, 0.03) * np.sin(2 * math.pi * 1200 * t)
    save_wav("sfx_click.wav", 0.5 * click + tone)


def sfx_gate() -> None:
    dur = 2.6
    n = int(dur * SR)
    t = np.arange(n) / SR
    sweep = np.sin(2 * math.pi * (120 + 380 * (t / dur) ** 1.7) * t)
    e = np.minimum(1, t / 0.8) * np.exp(-t / 1.6)
    shimmer = 0.2 * np.sin(2 * math.pi * 1760 * t) * np.exp(-t / 1.2)
    out = 0.35 * e * sweep + shimmer
    out /= max(1e-6, np.max(np.abs(out))) * 1.3
    save_wav("sfx_gate.wav", out)


if __name__ == "__main__":
    ambient()
    sfx_select()
    sfx_move()
    sfx_invalid()
    sfx_win()
    sfx_click()
    sfx_gate()
