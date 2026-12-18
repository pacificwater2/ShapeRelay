# ShapeRelay · 形桥

**用 [NVIDIA Omniverse](https://github.com/NVIDIA-Omniverse) 和 Sculta 在本地建模、渲染与仿真。**<br>
**Model, render and simulate locally with NVIDIA Omniverse and Sculta.**

[纯中文说明](README.zh-CN.md) · [机械臂示例 / Robot demo](examples/abb-irb1600/) · [MCP 接入 / MCP setup](#mcp)

给 AI 助手一句指令，或在命令行运行脚本，ShapeRelay 就能用 Sculta 建模、生成可编辑的 OpenUSD 场景，再用 NVIDIA Omniverse 库渲染。AI 助手通过 MCP 调用这些功能，全程无需 Blender。

Describe a part to an AI agent over MCP or run a script from the command line. ShapeRelay builds geometry with Sculta, creates an editable OpenUSD scene and renders it with NVIDIA Omniverse libraries. No Blender installation is required.

## NVIDIA Omniverse 库 · Libraries in use

| 库 · Library | 在 ShapeRelay 中的用途 | Role in ShapeRelay | 代码 · Code |
| --- | --- | --- | --- |
| [**OVStage**](https://github.com/NVIDIA-Omniverse/ovstage) | 加载 OpenUSD 场景，按时间更新腕部零件的姿态。 | Loads OpenUSD scenes and updates wrist part transforms as the animation plays. | [`rtx.py`](examples/abb-irb1600/rtx.py) |
| [**OVRTX**](https://github.com/NVIDIA-Omniverse/ovrtx) | 从场景相机渲染 PNG 预览和交互画面。 | Renders PNG previews and interactive views from the scene camera. | [`worker.py`](shaperelay/worker.py) |
| [**OVPhysX**](https://nvidia-omniverse.github.io/PhysX/ovphysx/latest/ovphysx_overview.html) | 在 ABB 完整工作站中模拟工件的重力、接触和摩擦。 | Simulates gravity, contact and friction on the workpiece in the full ABB workcell. | [`physics.py`](examples/abb-irb1600/physics.py) |
| [**OVUI**](https://github.com/NVIDIA-Omniverse/ovui) | 通过 `shaperelay.cmd view` 打开 USD 查看器，检查场景层级和属性。 | Opens the USD viewer with `shaperelay.cmd view` to inspect the scene hierarchy and properties. | [`app.py`](shaperelay/app.py) |

## 从脚本到渲染图 · From script to render

| 初版 · Original | 修改指针后 · Revised pointer |
| --- | --- |
| ![橙色指针 · Orange pointer](docs/dial.png) | ![蓝色指针 · Blue pointer](docs/blue.png) |

两张图来自[同一个由 12 个零件组成的旋钮](examples/dial.sculta)。AI 助手可以读回第一版脚本，改变指针的角度和颜色，再用原机位渲染。两版脚本都会保留。

Both renders use [the same 12-part dial](examples/dial.sculta). An agent can retrieve the first script, change the pointer angle and color, then render again from the same camera. Both scripts remain available for editing.

## 快速开始 · Quick start

在 Windows x64 上安装 [uv](https://docs.astral.sh/uv/)，从仓库根目录打开 PowerShell。安装脚本使用 Python 3.13，下载并校验 [Sculta 0.4.7](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.7)，再将依赖安装到本地虚拟环境。

On Windows x64, install [uv](https://docs.astral.sh/uv/) and open PowerShell at the repository root. Setup uses Python 3.13, verifies the Sculta 0.4.7 download and installs dependencies in local virtual environments.

**只生成模型，无需 RTX · Model only, no RTX required**

```powershell
.\setup.ps1 -ModelOnly
.\shaperelay.cmd make examples\dial.sculta --name dial --usd-only
```

**生成模型和 RTX 预览 · Model and render with RTX**

需要兼容的 NVIDIA RTX 显卡。首次安装会下载较大的运行库，首次渲染还需要等待着色器初始化。

Use a compatible NVIDIA RTX GPU. The runtime downloads are large, and the first render may take longer while shaders initialize.

```powershell
.\setup.ps1
.\shaperelay.cmd make examples\dial.sculta --name dial --width 1440 --height 1080 --azimuth 18 --elevation 39 --zoom 1.22 --steps 36
```

每次运行都会打印 JSON，并在 `_output/shaperelay/` 下创建独立目录。<br>
Each run prints JSON and creates its own folder under `_output/shaperelay/`.

| 文件 · File | 用途 | Purpose |
| --- | --- | --- |
| `model.sculta` | 修改建模脚本 | Edit the source script |
| `asset.usd` | 将零件引入其他场景 | Reference the asset in another scene |
| `model.usd` | 打开带相机和灯光的场景 | Open the scene with camera and lighting |
| `model.png` | 查看启用渲染时生成的图片 | Inspect the preview when rendering is enabled |
| `model.glb` · `result.json` | 复用网格，查看任务记录 | Reuse the mesh and inspect job metadata |

**用 OVUI 查看场景 · Inspect the scene with OVUI**

安装 RTX 环境后，将 `<job>` 换成命令输出中的任务编号。<br>
After installing the RTX environment, replace `<job>` with the job ID from the command output.

```powershell
.\shaperelay.cmd view "_output\shaperelay\<job>\model.usd"
```

<a id="mcp"></a>
## 接入 AI 助手 · Connect an AI agent

通过 `shaperelay.cmd mcp` 启动本地服务。使用 Codex 时，在仓库根目录运行一次以下命令即可注册。<br>
Start the local server with `shaperelay.cmd mcp`. For Codex, register the entry point once from the repository root.

```powershell
codex mcp add shaperelay -- "$PWD\.model-env\Scripts\python.exe" -X utf8 "$PWD\shaperelay\app.py" mcp
```

> 用 ShapeRelay 做一个直径 60 mm 的铝合金旋钮，加一条蓝色指针。渲染俯视图，再把指针旋转 45 度，用相同机位渲染第二版。
>
> Use ShapeRelay to make a 60 mm aluminum knob with a blue pointer. Render it from above. Then rotate the pointer 45 degrees and render a second version from the same camera.

| 工具 · Tool | 用途 | Purpose |
| --- | --- | --- |
| `sculta_spec` | 查询本机建模语法 | Read the installed modeling grammar |
| `model_render` | 执行完整脚本，设 `render=false` 可跳过渲染 | Build a script and optionally skip rendering with `render=false` |
| `model_source` | 按任务编号读取脚本和机位 | Retrieve source and camera settings by job ID |
| `release_gpu` | 立即关闭空闲的渲染进程 | Shut down the idle renderer immediately |

AI 编写 Sculta-Pipe 脚本，Sculta 导出 GLB，Python 创建以米为单位、Y 轴向上的 OpenUSD 场景。加载 OVStage 和 OVRTX 的独立渲染进程按顺序处理渲染请求，空闲 120 秒后退出。MCP 使用本地标准输入输出。脚本的文件导入功能已禁用，请只运行可信代码。

The agent writes Sculta-Pipe scripts. Sculta exports GLB and Python creates Y-up OpenUSD scenes in meters. A separate worker running OVStage and OVRTX renders one job at a time and exits after 120 idle seconds. MCP uses local stdio. Sculta file imports are disabled. Run only trusted code.

## 工程示例 · ABB IRB 1600

[![腕部传动示意 · Wrist transmission study](docs/wrist.png)](examples/abb-irb1600/)

[机械臂示例](examples/abb-irb1600/)包含一个独立建模的 85 件腕部传动机构。独立演示只需 OVStage 和 OVRTX，无需 OVPhysX 或原厂 CAD。安装 RTX 环境后，用下方命令即可观看 10 秒循环动画，随时暂停、旋转或缩放。

The [robot demo](examples/abb-irb1600/) includes an independently modeled wrist with 85 parts. The standalone demo uses OVStage and OVRTX without OVPhysX or vendor CAD. After installing the RTX environment, run the command below to start a 10-second loop. Pause, orbit or zoom at any time.

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

完整工作站需另行获取 CAD 文件，支持外壳透视、手动关节控制、OVPhysX 抓放仿真和本地 Modbus TCP 仿真。内部传动结构与耦合关系为教学示意，项目不提供实机控制。

The optional full workcell requires separately obtained CAD files. It adds X-ray views, joint controls, OVPhysX pick-and-place simulation and local Modbus TCP simulation. Transmission geometry and coupling are illustrative. The project provides no hardware control.

## 功能范围与测试 · Scope and tests

目前覆盖脚本建模、基础 PBR 材质、场景装配和渲染。尚未支持雕刻、角色绑定或复杂贴图网络。仅在 Windows x64 上测试过。

ShapeRelay covers scripted modeling, basic PBR materials, scene assembly and rendering. Sculpting, character rigging and complex texture networks are outside its scope. Only Windows x64 has been tested.

```powershell
.\.model-env\Scripts\python.exe -X utf8 shaperelay\test_mcp.py
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py --test
```

[第三方来源与许可说明 · Third-party notices](NOTICE.md)
