# 第三方资源许可

本工程除以下第三方运行库与字体外，所有代码、模型、纹理、音效均由仓库内脚本生成。

## freeglut

* 文件：`python/bin/freeglut.dll`
* 来源：conda-forge `freeglut 3.2.2`（Windows x64 构建）
* 许可：freeglut / OpenGLUT 许可（MIT 风格），完整文本见 `python/bin/freeglut_LICENSE.txt`
* 用途：为 PyOpenGL 提供 GLUT 窗口与回调。

## Noto Sans SC

* 文件：`unity/HanoiOfStars/Assets/Resources/Fonts/NotoSansSC-Regular.otf`
* 来源：Google Noto Fonts / notofonts
* 许可：SIL Open Font License 1.1，完整文本见同目录 `OFL.txt`
* 用途：Unity 界面中文显示。

## Windows SAPI 中文语音

* 文件：`Assets/Resources/Audio/narration_intro.wav`、`narration_win.wav`
* 来源：Windows 系统 `Microsoft Huihui Desktop` 语音合成
* 用途：课程演示用的游戏旁白；不随工程再分发语音引擎。

## 其他

* Blender、Unity、Python、NumPy、Pillow、PyOpenGL 等工具各自遵循其原始许可；
* 本工程未使用网络下载的商业模型、贴图或音乐。
