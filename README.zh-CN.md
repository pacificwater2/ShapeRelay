# ShapeRelay · 形桥

[English](README.md) · [ABB IRB 1600 工程示例](examples/abb-irb1600/)

**用 [NVIDIA Omniverse](https://github.com/NVIDIA-Omniverse) 和 Sculta 在本地建模、渲染与仿真。**

给 AI 助手一句指令，或在命令行运行脚本，ShapeRelay 就能用 Sculta 建模、生成可编辑的 OpenUSD 场景，再用 NVIDIA Omniverse 库渲染。AI 助手通过 MCP 调用这些功能，全程无需 Blender。

## NVIDIA Omniverse 库

| 库 | 在 ShapeRelay 中的用途 | 调用位置 |
| --- | --- | --- |
| [**OVStage**](https://github.com/NVIDIA-Omniverse/ovstage) | 加载 OpenUSD 场景，按时间更新腕部零件的姿态。 | [`rtx.py`](examples/abb-irb1600/rtx.py) |
| [**OVRTX**](https://github.com/NVIDIA-Omniverse/ovrtx) | 从场景相机渲染 PNG 预览和交互画面。 | [`worker.py`](shaperelay/worker.py) |
| [**OVPhysX**](https://nvidia-omniverse.github.io/PhysX/ovphysx/latest/ovphysx_overview.html) | 在 ABB 完整工作站中模拟工件的重力、接触和摩擦。 | [`physics.py`](examples/abb-irb1600/physics.py) |
| [**OVUI**](https://github.com/NVIDIA-Omniverse/ovui) | 通过 `shaperelay.cmd view` 打开 USD 查看器，检查场景层级和属性。 | [`app.py`](shaperelay/app.py) |

## 从脚本到渲染图

| 第一版 | 修改指针角度和颜色 |
| --- | --- |
| ![橙色指针](docs/dial.png) | ![蓝色指针](docs/blue.png) |

## 快速体验

在 Windows x64 安装 [uv](https://docs.astral.sh/uv/)，然后从仓库根目录打开 PowerShell。只生成模型时运行以下命令。

```powershell
.\setup.ps1 -ModelOnly
.\shaperelay.cmd make examples\dial.sculta --name dial --usd-only
```

如果电脑有兼容的 NVIDIA RTX 显卡，可安装渲染环境。初次下载体积较大。

```powershell
.\setup.ps1
.\shaperelay.cmd make examples\dial.sculta --name dial --width 1440 --height 1080 --azimuth 18 --elevation 39 --zoom 1.22 --steps 36
```

结果保存在 `_output/shaperelay/<任务编号>/`。其中 `asset.usd` 是可复用的零件，`model.usd` 包含相机和灯光，`model.sculta` 可以继续修改，`model.png` 是渲染结果。每次修改都会另存一版。

**用 OVUI 查看场景**

安装 RTX 环境后，将 `<job>` 换成命令输出中的任务编号。

```powershell
.\shaperelay.cmd view "_output\shaperelay\<job>\model.usd"
```

## 让 Codex 调用

```powershell
codex mcp add shaperelay -- "$PWD\.model-env\Scripts\python.exe" -X utf8 "$PWD\shaperelay\app.py" mcp
```

> 用 ShapeRelay 做一个直径 60 mm 的铝合金旋钮，加一条蓝色指针。渲染俯视图，再把指针转 45 度，用相同机位渲染第二版。

MCP 使用标准输入输出。建模和渲染使用独立的 Python 环境，渲染进程空闲 120 秒后自动释放。没有 RTX 时，告诉 AI 将 `render` 设为 `false`。主要功能是参数化建模、装配和基础 PBR 渲染，尚未实现复杂贴图、雕刻和角色绑定。

## 机械臂示例

![腕部轴系](docs/wrist.png)

安装渲染环境后，运行下面的命令即可看到 85 个示意零件组成的腕部轴系自动播放。鼠标拖动旋转，滚轮缩放，空格暂停。独立演示使用 OVStage 和 OVRTX，无需 OVPhysX 或原厂 CAD。

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

[完整工作站的构建说明](examples/abb-irb1600/)包含透视、手动关节操作、OVPhysX 抓放仿真和虚拟 PLC。内部齿轮与耦合关系为教学假设，不能用于实机控制。[第三方来源](NOTICE.md)
