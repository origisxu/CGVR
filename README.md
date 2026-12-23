# 图形学与虚拟现实课程实验 · CGVR-Lab

本仓库完成《图形学与虚拟现实》课程实验的全部任务（**不含 VR 部分**，按用户要求）：

* **任务 1**：用 Python 生成单位球面与圆柱面的 OBJ 网格（m×n 可调）；
* **任务 2~5**：用 PyOpenGL + GLUT 读取 OBJ，实现线框、消隐、光照、真实感渲染，
  以及键盘/鼠标交互（拾取、取点、变换、菜单、文本输入）；
* **任务 6**：为“星海汉诺塔”完善故事、场景、道具、角色与规则，并准备纹理/音效资产；
* **任务 7**：在 Unity 6.6 中实现可玩的 3D 汉诺塔游戏（桌面端，无 VR）。

实验报告由使用者自行撰写；本仓库提供**可运行的程序、生成的资产、截图与设计文档**。

---

## 一、目录结构

```
CGVR-Lab/
├── README.md                       本文件
├── docs/
│   ├── obj_format.md               OBJ 文件格式说明（任务 1）
│   ├── 游戏设计文档.md             故事/场景/道具/角色/规则/技术方案（任务 6）
│   └── 任务实现对照.md             任务 ↔ 代码 ↔ 验收结果
├── python/
│   ├── mesh_lib.py                 任务 1、2：sphere_mesh / cylindar_mesh / read_mesh
│   ├── gen_assets.py               生成 OBJ 并同步到 Unity
│   ├── textures.py                 程序化生成全部纹理
│   ├── audio.py                    程序化生成音乐与音效
│   ├── make_narration.ps1          Windows 中文语音合成旁白
│   ├── viewer.py                   任务 3~5：GLUT 渲染与交互
│   ├── tests/test_mesh_lib.py      12 个单元测试
│   ├── requirements.txt
│   ├── 启动GLUT演示.bat
│   ├── assets/
│   │   ├── obj/                    生成的 OBJ（sphere30x20 等）
│   │   └── textures/               生成的纹理
│   ├── bin/freeglut.dll            GLUT 运行库（conda-forge 构建，64 位）
│   └── shots/report/               渲染模式截图（1600×900）
├── blender/
│   └── build_assets.py             Blender 5.3 无界面建模脚本（玉盘/供桌/星门/宝珠）
└── unity/HanoiOfStars/             Unity 6000.6.10f1 工程
    ├── Assets/
    │   ├── Scenes/Main.unity       只有一个 GameRoot 的启动场景
    │   ├── Scripts/                19 个 C# 脚本（Core/World/UI/Interaction/Audio/Runtime）
    │   ├── Shaders/                4 个自定义着色器
    │   ├── Editor/                 导入规则、一键场景与构建
    │   └── Resources/              Models / Textures / Audio / Fonts / Materials
    ├── Build/StarHanoi.exe         已构建的 Windows 播放器
    └── shots/                      游戏截图（开场/对局/提示/暂停/规则/通关/星门）
```

---

## 二、Python 部分（任务 1~5）

### 2.1 环境

需要 Windows + 支持 OpenGL 3.2 以上的显卡（本项目在 RTX 4060 上验证）。
Python 3.12，依赖见 `python/requirements.txt`：

```
PyOpenGL==3.1.10
PyOpenGL_accelerate==3.1.10
numpy>=1.26
Pillow>=10
```

本仓库已经带好 `.venv`（若被清理，可按下面命令重建）：

```bat
cd python
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
```

GLUT 需要 `freeglut.dll`。本仓库提供 `python\bin\freeglut.dll`，`启动GLUT演示.bat`
会自动把它加入 `PATH`；也可以手动复制到 `.venv\Scripts\` 或系统 `PATH` 中。

### 2.2 生成网格与资产

```bat
cd python
.venv\Scripts\python.exe gen_assets.py        :: 生成 6 个 OBJ，并复制到 Unity
.venv\Scripts\python.exe textures.py          :: 生成 12 张纹理
.venv\Scripts\python.exe audio.py             :: 生成 7 个音效/环境音
powershell -ExecutionPolicy Bypass -File make_narration.ps1   :: 中文旁白
```

`gen_assets.py` 会打印每个网格的顶点数、面数、三角数、是否封闭、有向体积：

| 文件 | 顶点 | 面 | 三角形 | 封闭 | 有向体积 |
| --- | ---: | ---: | ---: | :---: | ---: |
| sphere30x20.obj | 651 | 600 | 1140 | ✓ | 4.132636 |
| sphere60x40.obj | 2501 | 2400 | 4680 | ✓ | 4.174694 |
| sphere120x60.obj | 7381 | 7200 | 14160 | ✓ | 4.184008 |
| cylinder32x1.obj | 68 | 96 | 128 | ✓ | 3.121445 |
| cylinder48x1.obj | 100 | 144 | 192 | ✓ | 3.132629 |
| cylinder64x8.obj | 587 | 640 | 1152 | ✓ | 3.136548 |

（球面体积理论值 4π/3 ≈ 4.18879，离散多面体内接于球，故略小；圆柱体积理论值 π ≈ 3.14159。）

### 2.3 运行 GLUT 演示（任务 2~5）

双击 `python\启动GLUT演示.bat`，或：

```bat
cd python
set PATH=%CD%\bin;%PATH%
.venv\Scripts\python.exe viewer.py
```

| 操作 | 功能 |
| --- | --- |
| 1~5 | 线框 / 线框消隐 / 平面着色 / 平滑着色 / 真实感 |
| 左键拖拽 | 旋转选中对象 |
| 中键拖拽 | 平移选中对象 |
| 滚轮 | 缩放选中对象；Ctrl+滚轮 = 相机远近 |
| Shift+左键 | 在物体表面取点，显示世界坐标 |
| 右键拖拽 | 轨道旋转相机 |
| 右键单击 / M | 打开/关闭渲染菜单 |
| Tab | 切换选中对象 |
| 方向键 / Shift+方向键 | 旋转 / 平移 |
| +/- | 缩放 |
| T | 键盘输入文本（重命名选中对象），Enter 确认，Esc 取消 |
| A | 自动旋转选中对象 |
| G | 地面网格开关 |
| P | 截图到 `python/shots/` |
| F1 | 系统复位（相机、对象、模式） |
| Esc | 退出 |

**批量生成报告插图**（1600×900）：

```bat
.venv\Scripts\python.exe viewer.py --batch shots\report
```

生成 8 张图：`mode1_wireframe.png`、`mode2_hidden_line.png`、`mode3_flat.png`、
`mode4_smooth.png`、`mode5_realistic.png`、`menu_panel.png`、`point_picking.png`、
`camera_front.png`，并可用 `--shot` 单帧输出。

### 2.4 单元测试与交互自检

```bat
.venv\Scripts\python.exe -m unittest discover -s tests -v
.venv\Scripts\python.exe viewer.py --selftest
```

测试覆盖：球面/圆柱面顶点与面数公式、半径、UV 范围、封闭性、欧拉示性数、
有向体积、OBJ 往返读写、负索引、多边形面、缺失文件等（12 项全部通过）。
`--selftest` 会实际打开窗口，验证射线拾取、表面取点、键盘改名、菜单切换、旋转/缩放，
并保存 `shots/selftest_interaction.png`。

---

## 三、Unity 部分（任务 6~7）

### 3.1 直接运行

双击：

```
unity\HanoiOfStars\Build\StarHanoi.exe
```

建议分辨率 1600×900 或更高。

### 3.2 在 Unity 中打开

1. 用 Unity Hub 打开 `unity\HanoiOfStars`，编辑器版本 **6000.6.10f1**；
2. 打开 `Assets/Scenes/Main.unity`，按 Play；
3. 场景中只有一个 `GameRoot`，所有内容由 `GameBootstrap` 在运行时构建。

编辑器菜单 **星海汉诺塔**：

* `0. 重建自定义材质`：根据 Shader 生成 `Resources/Materials/*.mat`；
* `1. 生成主场景`：重建 `Main.unity` 并加入 Build Settings；
* `2. 构建 Windows 播放器`：输出 `Build/StarHanoi.exe`；
* `3. 仅重新生成场景`。

命令行构建（已验证）：

```bat
"C:\Program Files\Unity\Hub\Editor\6000.6.10f1\Editor\Unity.exe" ^
  -batchmode -quit -projectPath "F:\woekplace\CGVR-Lab\unity\HanoiOfStars" ^
  -executeMethod StarHanoi.EditorTools.ProjectBuilder.SetupAndBuild ^
  -logFile "build.log"
```

### 3.3 操作

| 操作 | 效果 |
| --- | --- |
| 左键点击金柱/玉盘 | 选中；再次点击另一根金柱完成移动 |
| 右键拖拽 | 环绕观察 |
| 滚轮 | 缩放视角 |
| A / D | 左右环绕 |
| H | 提示下一步 |
| R | 重来本关 |
| Esc | 暂停 / 关闭规则 / 跳过开场 |
| Enter / Space | 开始试炼 / 下一关 |
| 1 / 2 / 3 | 选择甲/乙/丙柱 |
| F1 | 复位视角 |

### 3.4 关卡与规则

共 4 关：3、4、5、6 枚玉盘；最少步数 7 / 15 / 31 / 63。
每次只能移动柱子顶端的玉盘，大盘不能压小盘；全部移到最右柱即通关。
步数越少星级越高，最佳成绩本地保存。

### 3.5 自动演示与截图

构建产物支持自动演示（用于验收与报告配图）：

```bat
Build\StarHanoi.exe -capture "F:\...\unity\shots" -screen-width 1600 -screen-height 900 -screen-fullscreen 0
```

会依次截取：`01_intro`、`02_board`、`03_hint`、`04_pause`、`05_rules`、`06_win`、`07_gate`，
并自动求解第 1 关后退出。加 `-level 4` 可直接进入第 4 关。

---

## 四、任务完成情况

| 任务 | 内容 | 位置 | 状态 |
| --- | --- | --- | --- |
| 1 | 球面/圆柱面 OBJ | `python/mesh_lib.py`、`python/assets/obj` | ✅ |
| 2 | read_mesh | `python/mesh_lib.py` | ✅ |
| 3 | 线框/消隐/光照 | `python/viewer.py` 模式 1~4 | ✅ |
| 4 | 真实感绘制 | `python/viewer.py` 模式 5 | ✅ |
| 5 | 键鼠交互 | `python/viewer.py`、`--selftest` | ✅ |
| 6 | 故事/场景/道具/规则/资产 | `docs/游戏设计文档.md`、`assets` | ✅ |
| 7 | Unity 汉诺塔游戏 | `unity/HanoiOfStars` | ✅ |

详细对照与算法说明见 [`docs/任务实现对照.md`](docs/任务实现对照.md)，
实际运行记录见 [`docs/验收记录.md`](docs/验收记录.md)，
所有截图索引见 [`docs/截图索引.md`](docs/截图索引.md)。

---

## 五、说明

* 本实验**未包含 VR**（用户明确要求）；设计文档中保留了未来接入 XR 的扩展思路。
* 所有纹理、音效、模型均由仓库内脚本生成或 Blender 现场建模，未使用网络商业素材。
* 中文字体为 Noto Sans SC（SIL OFL 1.1）。
