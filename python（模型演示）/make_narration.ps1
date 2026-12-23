# make_narration.ps1 —— 使用 Windows SAPI 中文语音合成游戏旁白
#
# 用法： powershell -ExecutionPolicy Bypass -File make_narration.ps1

$ErrorActionPreference = "Stop"
Add-Type -AssemblyName System.Speech

$outDir = Join-Path $PSScriptRoot "..\unity\HanoiOfStars\Assets\Resources\Audio"
$outDir = [System.IO.Path]::GetFullPath($outDir)
New-Item -ItemType Directory -Force -Path $outDir | Out-Null

$synth = New-Object System.Speech.Synthesis.SpeechSynthesizer
$zh = $synth.GetInstalledVoices() | Where-Object { $_.VoiceInfo.Culture.Name -eq "zh-CN" } | Select-Object -First 1
if ($zh) {
    $synth.SelectVoice($zh.VoiceInfo.Name)
    Write-Host "使用语音: $($zh.VoiceInfo.Name)"
} else {
    Write-Warning "未找到中文语音，使用默认语音"
}

$fmt = New-Object System.Speech.AudioFormat.SpeechAudioFormatInfo(
    44100,
    [System.Speech.AudioFormat.AudioBitsPerSample]::Sixteen,
    [System.Speech.AudioFormat.AudioChannel]::Mono)

$synth.Rate = -2
$synth.Volume = 100

$intro = @"
浩瀚的太空中，漂浮着一座蓝色的星球。
我驾驶飞船远远望去，星球上有一处十分耀眼。
我飞向星球，穿过云海，逐渐看清：一座辉煌的庙宇，静静地矗立在星光之中。
我停在庙宇旁，走向最亮处。
一座仙桌上，摆着三根金柱。
这时，垂下一幅锦帘，上书汉诺塔三个大字，和夺宝的规则。
同时，一个深幽的声音在耳边响起：
旅人，将全部玉盘从最左金柱移至最右金柱。
每次只可移动一盘，大盘不可置于小盘之上。
完成试炼，星门将为你开启。
"@

$win = "玉盘归位，星门开启。你已通过试炼，愿星光指引你的归途。"

function Save-Speech([string]$text, [string]$file) {
    $path = Join-Path $outDir $file
    $synth.SetOutputToWaveFile($path, $fmt)
    $synth.Speak($text)
    $synth.SetOutputToNull()
    $len = (Get-Item $path).Length
    Write-Host ("[voice] {0,-24} {1:N1} KB" -f $file, ($len / 1024))
}

Save-Speech $intro "narration_intro.wav"
Save-Speech $win "narration_win.wav"
$synth.Dispose()
Write-Host "旁白生成完成 -> $outDir"
