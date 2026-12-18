# ShapeRelay · 形桥

**简体中文** · [English](README.en.md)　｜　[机械臂工作站](examples/abb-irb1600/) · [虚拟 PLC 手册](examples/abb-irb1600/PLC.md) · [接入 AI 助手](#mcp) · [Omniverse 安装指南](INSTALL.md)

**用 Sculta 建模，用 [NVIDIA Omniverse](https://github.com/NVIDIA-Omniverse) 渲染和仿真。** ShapeRelay 让 AI 助手通过 MCP 创建、修改和渲染 3D 模型。也可以从命令行直接运行脚本，在本地生成可编辑的 OpenUSD 场景，全程无需 Blender。

从一个旋钮开始，试试让 AI 改变指针角度和颜色。再打开 [ABB IRB 1600 工程示例](examples/abb-irb1600/)，看虚拟 PLC 如何通过 **Modbus TCP** 指挥六轴机械臂，等夹持和落座反馈确认后再执行下一步。

[![ABB IRB 1600 从 A 台搬运到 B 台，右侧同步显示半透明外壳下的传动轴和齿轮](docs/irb1600-cover.jpg)](https://raw.githubusercontent.com/pacificwater2/ShapeRelay/main/docs/irb1600-transfer.mp4)

**[观看或下载 9 秒视频](https://raw.githubusercontent.com/pacificwater2/ShapeRelay/main/docs/irb1600-transfer.mp4)** · 1080p · 30 fps · 8.8 MB

左侧是机械臂从 A 台抓起 1.25 kg 工件、送到 B 台并松爪的全过程。右侧透过半透明外壳，同步观察电机、传动轴和腕端齿轮。

| 初版 | 保留机位，修改指针 |
| --- | --- |
| ![橙色指针](docs/dial.png) | ![蓝色指针](docs/blue.png) |

两张图来自[同一个由 12 个零件组成的旋钮](examples/dial.sculta)。每次调用都保留源脚本、机位和输出文件，可以随时读回旧版继续修改。

## NVIDIA Omniverse 在哪里用到

| 库 | 在 ShapeRelay 中的用途 | 调用位置 |
| --- | --- | --- |
| [**OVStage**](https://github.com/NVIDIA-Omniverse/ovstage) | 加载 OpenUSD 场景，按动画时间或关节反馈更新零件姿态 | [rtx.py](examples/abb-irb1600/rtx.py) |
| [**OVRTX**](https://github.com/NVIDIA-Omniverse/ovrtx) | 从场景相机渲染 PNG 和交互画面。工作站将同一姿态的外壳与内部画面叠加，实现可调透视 | [worker.py](shaperelay/worker.py) |
| [**OVPhysX**](https://nvidia-omniverse.github.io/PhysX/ovphysx/latest/ovphysx_overview.html) | 在完整工作站中计算工件受重力、接触、静摩擦和动摩擦影响后的运动 | [physics.py](examples/abb-irb1600/physics.py) |
| [**OVUI**](https://github.com/NVIDIA-Omniverse/ovui) | 通过 `shaperelay.cmd view` 打开 USD 查看器，检查场景层级和属性 | [app.py](shaperelay/app.py) |

## 工程示例 · ABB IRB 1600

**独立腕部演示**包含 85 个示意零件。安装 RTX 环境即可观察电机、带轮、同轴传动轴及腕端齿轮的联动。10 秒自动循环，支持暂停、旋转和缩放。无需原厂 CAD 或 PLC。

**完整工作站**使用另行取得的 ABB STEP 文件。可以手动操控六轴，也可以接入本机虚拟 PLC，观察一块 1.25 kg 工件从 A 台送往 B 台再返回的全过程。

| 能做什么 | 怎么验证 |
| --- | --- |
| [虚拟 PLC 与 Modbus TCP](examples/abb-irb1600/PLC.md) | 单步、搬运一次或往返一次。监视心跳、命令应答、工件夹持和落座。可让另一个本机客户端接管指令写入 |
| [接触与摩擦](examples/abb-irb1600/README.md#physics) | OVPhysX 以 120 Hz 推进刚体仿真，夹爪和支承座与工件接触。观察合爪、抬升、搬运与松爪后的工件位置 |
| [力矩与传动](examples/abb-irb1600/README.md#drives) | 点动 J1–J6，查看估算关节力矩、电机转速、等效电流和功率，比较不同齿隙下的响应 |
| [碰撞与联锁](examples/abb-irb1600/README.md#checks) | 检查 58 对几何体，试验防护门、模拟急停、过载、超速、作业区越界和断线后的复位行为 |
| [零件与透视](examples/abb-irb1600/README.md#explore) | 浏览 24 个 STEP 实体和 724 件传动示意零件，选择关节、拖动分解滑杆、调节外壳透明度 |
| [记录与复测](examples/abb-irb1600/README.md#tests) | 保存姿态，按仿真步记录 CSV，重跑抓放、动力学、通信和传动试验 |

[![虚拟 PLC 往返记录，夹爪开度、夹持反馈与 J2 估算力矩](docs/cycle-zh.png)](examples/abb-irb1600/PLC.md)

一次实际运行的仿真日志。绿色区间表示工件被判定为已夹持，橙线是 J2 估算力矩。横轴是仿真时间。完整工作站的自动回放与 PLC 控制相互独立，回放不会发出控制命令。

## 快速开始

**[安装指南](INSTALL.md)** · 只导出 USD 选 `-ModelOnly`。默认安装包含 OVStage、OVRTX 和 OVUI 查看器。使用 `-Workcell` 还会装好 OVPhysX、PhysX 场景定义、CAD 工具和虚拟 PLC 依赖。

目前在 Windows x64 上测试。安装 [uv](https://docs.astral.sh/uv/)，在仓库根目录打开 PowerShell。安装脚本使用 Python 3.13，下载并校验 [Sculta 0.4.7](https://github.com/wrong-nebula/sculta/releases/tag/v0.4.7)，将建模和渲染依赖装入不同虚拟环境。

**只生成模型，无需 RTX**

```powershell
.\setup.ps1 -ModelOnly
.\shaperelay.cmd make examples\dial.sculta --name dial --usd-only
```

**渲染旋钮并启动腕部演示**

需要兼容的 NVIDIA RTX 显卡。首次安装会下载较大的运行库，第一次渲染需要等待着色器初始化。

```powershell
.\setup.ps1
.\shaperelay.cmd make examples\dial.sculta --name dial --width 1440 --height 1080 --azimuth 18 --elevation 39 --zoom 1.22 --steps 36
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

**运行虚拟 PLC** 需要先按[工作站说明](examples/abb-irb1600/README.md#build)完成整机构建。关闭已有工作站，运行下面的命令。等心跳更新后点「使能」→「往返一次」。

```powershell
.\examples\abb-irb1600\Start-PLC.cmd
```

### 输出与查看

每个建模任务都会打印 JSON，在 `_output/shaperelay/<job>/` 下保留一份独立结果。将 `<job>` 替换为任务编号。

| 文件 | 用途 |
| --- | --- |
| `model.sculta` | 继续修改的建模脚本 |
| `asset.usd` | 可引入其他场景的模型与材质 |
| `model.usd` | 带灯光和相机的场景 |
| `model.png` | 启用 RTX 渲染时的预览 |
| `model.glb`、`result.json` | 中间网格、尺寸、机位和任务记录 |

```powershell
.\shaperelay.cmd view "_output\shaperelay\<job>\model.usd"
```

<a id="mcp"></a>
## 接入 AI 助手

用 `shaperelay.cmd mcp` 启动本地标准输入输出服务。若使用 Codex，只需在仓库根目录注册一次。

```powershell
codex mcp add shaperelay -- "$PWD\.model-env\Scripts\python.exe" -X utf8 "$PWD\shaperelay\app.py" mcp
```

> 用 ShapeRelay 做一个直径 60 mm 的铝合金旋钮，加一条蓝色指针。渲染俯视图，再把指针旋转 45 度，用相同机位渲染第二版。

| 工具 | 用途 |
| --- | --- |
| `sculta_spec` | 查询已安装版本的建模语法 |
| `model_render` | 执行完整脚本。设 `render=false` 可跳过渲染 |
| `model_source` | 按任务编号读回脚本和机位 |
| `release_gpu` | 立即释放空闲渲染进程 |

AI 编写 Sculta-Pipe 脚本，Sculta 导出 GLB，Python 写入以米为单位、Y 轴向上的 OpenUSD 场景。渲染进程串行处理任务，空闲 120 秒后退出。Sculta 脚本的文件导入功能已禁用，请只运行可信代码。

## 测试与适用范围

```powershell
.\.model-env\Scripts\python.exe -X utf8 shaperelay\test_mcp.py
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py --test
```

本项目覆盖脚本建模、基础 PBR 材质、装配、渲染与工程仿真，尚未支持雕刻、角色绑定或复杂贴图网络。机械臂内部结构和力矩参数用于教学。虚拟 PLC 只连接本机，未接入实体机器人或硬件 PLC。软件联锁不具备工业安全认证。

[工作站测试记录](examples/abb-irb1600/README.md#tests) · [第三方来源与许可](NOTICE.md)
