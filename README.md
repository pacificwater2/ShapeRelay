# ShapeRelay · 形桥

[English](README.en.md)

用 NVIDIA Omniverse 渲染和仿真 OpenUSD 场景。通过 MCP 让 AI 助手建模、调整机位、生成图像，或从命令行直接运行。几何建模由 Sculta 完成，全程无需 Blender。

https://github.com/user-attachments/assets/4221dbbd-d954-48b9-a06b-fcb731eaa4dd

ABB IRB 1600 从 A 台夹起 1.25 kg 工件，送到 B 台后松爪。右侧两个特写透过半透明外壳，同步展示传动轴和腕端齿轮。画面来自 OVPhysX 抓放轨迹，齿轮按运动学模型联动。

## NVIDIA Omniverse 如何驱动工作站

| 运行库 | 在工作站中的作用 |
| --- | --- |
| OVStage | 加载 OpenUSD 场景，根据动画时间或关节反馈更新零件姿态 |
| OVRTX | 渲染相机画面，叠加同一姿态下的外壳与内部结构，实现可调透视 |
| OVPhysX | 以 120 Hz 计算工件在重力、夹持接触和动静摩擦作用下的运动 |
| OVUI | 在 USD 查看器中检查场景层级、零件和属性 |

可以手动点动六个关节，也可以让本机虚拟 PLC 通过 Modbus TCP 指挥搬运。PLC 等到夹持反馈才抬升，等到工件落座才进入下一步。

<details>
<summary>查看虚拟 PLC 往返记录与工作站功能</summary>

![夹爪开度、夹持反馈与 J2 估算力矩](docs/cycle-zh.png)

横轴为仿真时间。绿色区间表示工件已夹持，橙线是 J2 估算力矩。自动回放与 PLC 控制相互独立，回放不会发出控制命令。

| 能做什么 | 怎么验证 |
| --- | --- |
| 虚拟 PLC 与 Modbus TCP | 单步、搬运一次或往返一次。监视心跳、命令应答、工件夹持和落座。可让另一个本机客户端接管指令写入 |
| 接触与摩擦 | OVPhysX 以 120 Hz 推进刚体仿真，夹爪和支承座与工件接触。观察合爪、抬升、搬运与松爪后的工件位置 |
| 力矩与传动 | 点动 J1–J6，查看估算关节力矩、电机转速、等效电流和功率，比较不同齿隙下的响应 |
| 碰撞与联锁 | 检查 58 对几何体，试验防护门、模拟急停、过载、超速、作业区越界和断线后的复位行为 |
| 零件与透视 | 浏览 24 个 STEP 实体和 724 件传动示意零件，选择关节、拖动分解滑杆、调节外壳透明度 |
| 记录与复测 | 保存姿态，按仿真步记录 CSV，重跑抓放、动力学、通信和传动试验 |

</details>

## 快速开始

### 渲染第一张图

准备 Windows x64、兼容的 NVIDIA RTX 显卡和驱动，并安装 uv。在仓库根目录打开 PowerShell，安装 OVStage、OVRTX 和 OVUI，然后渲染一个由 12 个零件组成的旋钮。

```powershell
.\setup.ps1
.\shaperelay.cmd make examples\dial.sculta --name dial
```

按终端输出的 `png` 路径打开 `model.png`。默认分辨率为 1280 × 960，首次渲染需要等待着色器初始化。

### 启动腕部传动演示

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

85 个示意零件按 10 秒周期联动。拖动旋转视角，滚轮缩放，空格暂停或继续。这个演示无需 ABB 原厂 CAD 文件。

要运行视频中的整机，先用 `.\setup.ps1 -Workcell` 加装 OVPhysX、CAD 工具和虚拟 PLC 依赖，再按页尾的工作站指南准备两份 ABB STEP 压缩包并构建场景。

<details>
<summary>启动虚拟 PLC 并执行一次往返搬运</summary>

完成整机构建后，关闭已运行的工作站，执行以下命令。等心跳更新后，依次点「使能」和「往返一次」。

```powershell
.\examples\abb-irb1600\Start-PLC.cmd
```

</details>

<a id="mcp"></a>
## 接入 AI 助手

用 `shaperelay.cmd mcp` 启动本地标准输入输出服务。使用 Codex 时，在仓库根目录注册一次即可。

```powershell
codex mcp add shaperelay -- "$PWD\.model-env\Scripts\python.exe" -X utf8 "$PWD\shaperelay\app.py" mcp
```

> 用 ShapeRelay 打开刚才的旋钮，把橙色指针改成蓝色，再旋转 45 度。保持相机和灯光不变，用 OVRTX 渲染第二版。

| 初始设计 | 同一机位下的修改版 |
| --- | --- |
| ![橙色指针](docs/dial.png) | ![蓝色指针](docs/blue.png) |

<details>
<summary>查看输出文件与打开 USD 场景</summary>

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

</details>

<details>
<summary>MCP 工具与渲染进程</summary>

| 工具 | 用途 |
| --- | --- |
| `sculta_spec` | 查询已安装版本的建模语法 |
| `model_render` | 执行完整脚本。设 `render=false` 可跳过渲染 |
| `model_source` | 按任务编号读回脚本和机位 |
| `release_gpu` | 立即释放空闲渲染进程 |

AI 编写 Sculta-Pipe 脚本，Sculta 导出 GLB，Python 写入以米为单位、Y 轴向上的 OpenUSD 场景。渲染进程串行处理任务，空闲 120 秒后退出。Sculta 脚本的文件导入功能已禁用，请只运行可信代码。

</details>

<details>
<summary>源码与本地测试</summary>

[场景加载](examples/abb-irb1600/rtx.py) · [相机渲染](shaperelay/worker.py) · [物理仿真](examples/abb-irb1600/physics.py) · [场景查看](shaperelay/app.py)

```powershell
.\.model-env\Scripts\python.exe -X utf8 shaperelay\test_mcp.py
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py --test
```

支持脚本建模、基础 PBR 材质、装配、渲染与工程仿真，尚未支持雕刻、角色绑定或复杂贴图网络。

</details>

机械臂内部结构和力矩参数用于教学。虚拟 PLC 只连接本机，未接入实体机器人或硬件 PLC。软件联锁不具备工业安全认证。

---

[安装指南](INSTALL.md) · [机械臂工作站](examples/abb-irb1600/README.md) · [虚拟 PLC](examples/abb-irb1600/PLC.md) · [测试记录](examples/abb-irb1600/README.md#tests) · [第三方许可](NOTICE.md)
