# ABB IRB 1600 · 腕部传动与整机仿真

**Wrist transmission and workcell simulation**

[项目首页 / ShapeRelay](../../README.md) · [传动参数与假设 / Transmission notes in Chinese](TRANSMISSION.html)

这个示例展示了 **NVIDIA Omniverse** 库如何配合工作。独立演示用 **OVStage** 读取 85 个零件的 OpenUSD 动画，**OVRTX** 根据当前机位渲染画面。完整工作站还用 **OVPhysX** 模拟夹爪抓取和松开工件时的接触。

This example combines **NVIDIA Omniverse** libraries. In the standalone demo, **OVStage** reads the OpenUSD animation for 85 parts and **OVRTX** renders the current camera view. The full workcell adds **OVPhysX** to simulate contact as the gripper picks up and releases a workpiece.

![腕部传动示意 · Standalone wrist](../../docs/wrist.png)

## 1. 独立腕部演示 · Standalone wrist

想直接看齿轮、带轮和传动轴怎么动，可以在支持动画的 OpenUSD 查看器中打开 [Wrist.usd](service/Wrist.usd)。也可以安装 [uv](https://docs.astral.sh/uv/)，在 Windows 的**仓库根目录**运行以下命令启动 RTX 交互演示。无需原厂 CAD 或 PLC。

To see the gears, pulleys and shafts in motion, open [Wrist.usd](service/Wrist.usd) in an animation-capable OpenUSD viewer. For the interactive RTX demo, install [uv](https://docs.astral.sh/uv/) and run these commands from the **repository root** on Windows. No vendor CAD or PLC is required.

```powershell
.\setup.ps1
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

启动后自动循环播放，每轮 10 秒。拖动旋转视角，滚轮缩放，空格暂停或继续，R 恢复初始机位。

The 10-second loop starts automatically. Drag to orbit, scroll to zoom, press Space to pause or resume, and press R to reset the camera.

[Sculta 源文件](service/Wrist.sculta)用各组的局部坐标定义了 85 个零件。要修改几何形状，请编辑 `wrist_model.py` 并执行下方命令，重新生成零件、分组表和含 1,201 个采样时刻的 USD 动画。

The [Sculta source](service/Wrist.sculta) defines 85 parts in their local group frames. Edit `wrist_model.py` and run the command below to rebuild the geometry, part map and USD animation with 1,201 time samples.

```powershell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py
```

总减速比取自 [Paes 等人的研究样机，表 1](https://lirias.kuleuven.be/retrieve/aeab1c07-6c27-4cd9-a20e-58fb4754f53e#page=2)。J5、J6 轴系的内部尺寸、齿数和耦合方式为教学假设，未经原厂标定。

The overall ratios come from the research arm in [Paes et al., Table 1](https://lirias.kuleuven.be/retrieve/aeab1c07-6c27-4cd9-a20e-58fb4754f53e#page=2). Dimensions, tooth counts and coupling in the J5 and J6 transmission are illustrative assumptions without OEM calibration.

## 2. 完整工作站 · Optional full workcell

[物理仿真](physics.py)每秒推进 120 个仿真步。程序通过 OVStage 更新夹爪的碰撞几何位置，OVPhysX 根据重力、接触和摩擦计算工件的位姿。腕部齿轮按[传动关系](transmission.py)联动，未求解逐齿接触。

The [physics simulation](physics.py) runs at 120 steps per simulated second. ShapeRelay updates the gripper collision shapes through OVStage. OVPhysX computes the workpiece pose under gravity, contact and friction. The wrist gears follow [kinematic relationships](transmission.py) without simulating individual tooth contacts.

从 [ABB CAD 目录](https://new.abb.com/products/robotics/nl/onze-robots/articulated-robots/irb-1600)获取 X-145 IRC5 原始压缩包，按下表重命名，放入 `examples/abb-irb1600/cad/`。零件拆分依赖特定 STEP 版本，导入器会校验文件摘要。

Obtain the X-145 IRC5 archives from the [ABB CAD catalog](https://new.abb.com/products/robotics/nl/onze-robots/articulated-robots/irb-1600). Rename the original ZIP files as shown and place them in `examples/abb-irb1600/cad/`. The importer verifies the archive digests because the split depends on these exact STEP revisions.

| ABB 编号 · ID | 本地文件 · Filename | 用途 · Purpose |
| --- | --- | --- |
| 9AKK107045A3820 | `3820.zip` | 整机 STEP 参考模型 · Complete STEP reference |
| 9AKK107045A3821 | `3821.zip` | 七个 STEP 运动组 · Seven STEP groups |

```powershell
.\setup.ps1 -Workcell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py --full
.\examples\abb-irb1600\Start-Demo.cmd
```

完整构建会重新生成并覆盖夹具、夹爪、[六组传动示意模型](service/BOM.csv)、碰撞几何、PhysX 场景和回放数据。如需生成 30 帧/秒的机位缓存，请先关闭查看器，再运行下方命令。

The full build replaces generated fixtures, the gripper, [six illustrative drives](service/BOM.csv), collision geometry, the PhysX scene and replay data. To generate optional 30 fps camera caches, close the viewer and run the following command.

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\demo_cache.py
```

| 界面 · Control | 功能 | Action |
| --- | --- | --- |
| 整机 | 查看完整机械臂 | Show the entire arm |
| 外壳透视 · X | 切换透视，拖动滑块调整透明度 | Toggle X-ray and adjust opacity with the slider |
| 空格 · Space | 暂停或继续回放 | Pause or resume playback |
| 高级控制 | 返回手动工作站 | Return to the manual station |
| 自动演示 | 开始循环回放 | Start the replay loop |

回放独立于工作站控制器。虚拟 PLC 的 Modbus TCP 服务只绑定本机回环地址。本示例不控制实体设备，不提供工业安全功能。

Replay is separate from the workcell controller. The virtual PLC's Modbus TCP server binds only to loopback. This example provides neither physical equipment control nor industrial safety functions.
