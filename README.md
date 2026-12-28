# ShapeRelay · 形桥

[English](README.en.md)

用 NVIDIA Omniverse 渲染和仿真 OpenUSD 场景。通过 MCP 让 AI 助手建模、调整机位、生成图像，或从命令行直接运行。几何建模由 Sculta 完成，全程无需 Blender。

## Watchmaker S3 原生精密机械表

[![Watchmaker S3 实际 5 秒动态预览（640 × 360，12 fps）](examples/watchmaker/previews/Watchmaker-S3-5s-preview.gif)](examples/watchmaker/previews/Watchmaker-S3-1080p24-5s.mp4)

[观看／下载原始 1080p24 五秒影片（MP4）](examples/watchmaker/previews/Watchmaker-S3-1080p24-5s.mp4)

表壳车削零件由 Sculta 构建，精密机芯以程序化 OpenUSD 几何和机构动画重建，使用原生 OVRTX PathTracing 渲染，不使用 Blender 或 Cycles。实测 1080p 与 4K 均为五秒／120 帧。 [复现步骤、源与真实基准](examples/watchmaker/README.md)。独立改编，不包含官方原片或音频。

## ABB IRB 1600 机械臂演示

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

## 安装与首次渲染

在 Windows x64 上准备兼容的 NVIDIA RTX 显卡和驱动。安装脚本用 uv 创建 Python 3.13 环境，分别管理建模、渲染和 CAD 依赖。无需启动 Omniverse Kit。完整工作站的 OVPhysX 还需要 CPU 支持 AVX。

如果没有 uv，在 PowerShell 中运行下面这条命令，然后重新打开终端。

```powershell
winget install --id=astral-sh.uv -e
```

用 Git 下载项目。如果已有源码，直接在仓库根目录运行最后两行。后续命令也都在这个目录执行。

```powershell
git clone https://github.com/pacificwater2/ShapeRelay.git
Set-Location ShapeRelay
.\setup.ps1
.\shaperelay.cmd make examples\dial.sculta --name dial
```

打开终端 `png` 字段给出的 `model.png`，应能看到由 12 个零件组成的旋钮，分辨率为 1280 × 960。首次渲染需要等待着色器初始化。

每次建模都会在 `_output/shaperelay/<job>/` 保留脚本、几何体、材质、机位和结果。用终端返回的任务编号替换 `<job>`，即可用 OVUI 查看带灯光和相机的场景。

```powershell
.\shaperelay.cmd view "_output\shaperelay\<job>\model.usd"
```

<a id="mcp"></a>

## 接入 AI 助手

ShapeRelay 通过 MCP 在本地接收建模和渲染请求。使用 Codex 时，在仓库根目录注册一次。随后将示例中的 `<job>` 换成上一步的任务编号。

```powershell
codex mcp add shaperelay -- "$PWD\.model-env\Scripts\python.exe" -X utf8 "$PWD\shaperelay\app.py" mcp
```

> 用 ShapeRelay 按任务编号 `<job>` 读回旋钮脚本和机位，把橙色指针改成蓝色，再旋转 45 度。保持相机和灯光不变，用 OVRTX 渲染第二版。

| 初始设计 | 同一机位下的修改版 |
| --- | --- |
| ![橙色指针](docs/dial.png) | ![蓝色指针](docs/blue.png) |

用 `sculta_spec` 查询建模语法，`model_render` 执行脚本并渲染，`model_source` 按任务编号取回脚本与机位。渲染进程空闲 120 秒后退出，也可用 `release_gpu` 立即释放。请只运行可信脚本。

## ABB IRB 1600 机械臂工作站

### 先看腕部传动

关闭查看器后运行下方命令。独立腕部使用 85 个示意零件，无需下载 ABB 图纸。电机、带轮、同轴传动轴和锥齿轮每 10 秒循环一次。拖动旋转视角，滚轮缩放，空格暂停或继续，R 恢复机位。

```powershell
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py
```

<a id="build"></a>

### 构建整机并手动操控

先关闭腕部演示。完整工作站需要另行取得两份 ABB CAD 文件。请从 [ABB CAD 目录](https://new.abb.com/products/robotics/nl/onze-robots/articulated-robots/irb-1600)取得 X-145 IRC5 原始压缩包，按下表重命名，放入 `examples/abb-irb1600/cad/`。导入器依赖指定 STEP 版本，会校验压缩包的 SHA-256。构建会覆盖先前生成的场景与回放数据。

| ABB 编号 | 文件名 | 用途 |
| --- | --- | --- |
| 9AKK107045A3820 | `3820.zip` | 整机 STEP，用于核对实体 |
| 9AKK107045A3821 | `3821.zip` | 底座与六组运动件 |

```powershell
.\setup.ps1 -Workcell
.\.model-env\Scripts\python.exe -X utf8 examples\abb-irb1600\build.py --full
.\examples\abb-irb1600\Start-IRB1600.cmd
```

`-Workcell` 会加装 OVPhysX、CAD 导入工具和 Modbus TCP 依赖。启动后整机自动回放 1,200 个预录姿态。空格暂停，X 切换透视，拖动时间轴定位。回放不会发送 PLC 指令。点「高级控制」进入手动模式。

- 「零件浏览」按底座和六轴查看 24 个原厂 STEP 实体。另有 724 件示意零件目录。85 件腕部模型提供另一种传动视图，不能把三组数量相加当作原厂物料清单。
- 在整机上点关节，依次看电机、转子、齿轮和前轴承。拖动拆开比例或调节整机透明度。OVRTX 从同一机位渲染外壳和内部两层，改变透明度不会改变碰撞几何。
- 手动模式使能后，拖动 J1–J6 滑杆或工具中心标记，控制夹爪和工位动作。保存姿态会在 `examples/abb-irb1600/saved/` 写入 JSON 和 USD。

启动脚本都在 `examples/abb-irb1600/`。换模式前先关闭当前窗口。`Start-Demo.cmd` 从腕部回放开始，`Start-Parts.cmd` 打开 CAD 浏览器，`Start-Drives.cmd` 打开传动目录。

### 夹爪接触与摩擦

`physics.py` 在独立进程里用 OVStage 写入左右指爪、两处托唇和掌部共五个运动学碰撞体的姿态。OVPhysX 每步计算工件的自由运动、接触与摩擦，再把位置和朝向返回工作站。工件没有固定在夹爪上，托唇也能承重，不能把抬升成功全部归因于摩擦。

| 仿真参数 | 当前设定 |
| --- | --- |
| 工件 | 边长 128 mm 的立方体，1.25 kg |
| 积分步长与重力 | 1/120 s，沿负 Z 方向 9.81 m/s² |
| 接触材质 | 静摩擦系数 0.85，动摩擦系数 0.75，恢复系数 0 |
| 夹爪与工位 | 开度 132–228 mm，A、B 相距 1,040 mm |
| 工件中心高度 | 落座约 200 mm，抬升后约 467 mm |

夹持反馈是派生信号。开度小于 148 mm 且工件中心距工具中心小于 16 mm 时为真。松开后，工件中心距工位参考点小于 6 mm 才判为落座。没有使用实体传感器。

### 关节力矩与传动

在监控面板选中关节，点「− τ」或「+ τ」观察扰动和回位。驱动模型考虑重力、惯量、速度耦合、折算转子惯量和关节黏性摩擦。夹持时将工件近似为刚性附载。`lab.json` 的质量、质心、惯量和跳闸阈值均为试验估算。

传动模型把关节量换算为电机角度、转速、力矩、等效电流与机械功率。J1–J6 总减速比依次为 130、130、104、60.1、66.8、64.1，来自 [Paes 等人的样机，表 1](https://lirias.kuleuven.be/retrieve/aeab1c07-6c27-4cd9-a20e-58fb4754f53e#page=2)。J5 外管、J6 内轴、2∶1 带传动、锥齿轮换向和耦合方向为示意假设。未验证原厂齿数、内部尺寸或逐齿接触。

「齿隙试验」冻结其他轴，比较零齿隙与可调间隙下的双惯量响应，可调刚度并导出 CSV。本次默认空载 J5 算例的传递力矩峰值从零间隙的约 0.71 N·m 变为 4 角分时的约 2.67 N·m。试验独立于主工作站，不回写关节。

### 碰撞与仿真联锁

网格检查先筛选包围盒，再用 FCL 检查 58 对几何体的离散三角面相交。部分关节接缝、固定连接及预期接触已排除。它能发现折臂时的自碰撞及工具与工作台干涉，仍可能漏过采样点之间的接触。

监控器检查关节限位、关节与工具中心速度、作业区、过载和无效反馈。可试 25% 限速、碰撞自检、模拟过载、防护门和 F12 急停。故障锁存后清除原因，再安全复位、使能并重新下达指令。软件没有模拟真实制动距离，也不具备工业安全功能。

## 虚拟 PLC 与 Modbus TCP

虚拟 PLC 用 Python 编写，在独立线程中通过本机 TCP 连接读取反馈、发送命令。工作站负责运动、联锁和物理仿真。整个过程无需实体 PLC、西门子固件、PLCSIM 或 TIA 工程。

### 让工件从 A 到 B 再返回

完成整机构建，关闭当前工作站，运行下面的命令。等右侧显示在线、心跳开始变化后再操作。

```powershell
.\examples\abb-irb1600\Start-PLC.cmd
```

1. 点右上角「使能」，再点「往返一次」。启动或使能本身不会开始搬运。
2. 从初始姿态，按顺序执行 A 台抓取 → 去 B → 放下 → B 台抓取 → 去 A → 放下。若夹爪已合拢或不在起始工位，程序会先张开或归位。
3. 工件每次正确落座，累计搬运加一。回到 A 后应显示两次，夹持为否，工件在 A。用「搬运一次」只跑单程，或按空格逐步执行。每一步都等前一步结束。

![一次实测的虚拟 PLC 仿真往返](docs/cycle-zh.png)

这次测试的最后三个应答字为 `[6, 2, 4]`，依次表示第六条命令、已完成、放下。工件中心回读为 `[520.0, -480.0, 200.0] mm`。绿色区间表示已夹持，橙线是 J2 估算力矩。曲线来自工作站逐步日志，采样密度高于 PLC 面板刷新率。它展示仿真估算值，未连接实机传感器。

### 停止、断线与恢复

- 「PLC 停止」通过 Modbus 发送命令 7。Esc 从工作站本地停止并切换会话。F12 锁存模拟急停。
- 已使能时点「断线测试」。心跳超过 1.5 秒未变化，工作站在下一次轮询锁存超时，清空动作并撤销使能。指令等待过久也会触发超时。
- 选择「重新连接」，解除急停或关闭防护门，按「安全复位」→「使能」。确认没有自动续跑。若工件位置异常，可重置场景，再发新指令。
- 这些时间参数受系统调度和渲染影响。联锁仅用于仿真，不能承担实体设备的安全控制。

### 用同一台电脑上的客户端接管

关闭旧实例，双击 `Start-PLC-External.cmd`。内置 PLC 只读，不再生成心跳，写入权由同机客户端取得。先送心跳，再从工作站本地使能。设备只绑定回环地址。连接所有权和会话号用于避免误操作，不提供身份认证。

| 配置 | 数值 |
| --- | --- |
| 地址与单元号 | `127.0.0.1:1502`，单元号 `1` |
| 内置扫描 | 标称 50 ms，界面约每 200 ms 刷新 |
| FC03 | 从偏移 100 读 32 个保持寄存器 |
| FC16（0x10） | 从偏移 0 一次写入全部 4 个字。拒绝单字写入 |
| 写入权 | 一个活跃写连接，其他连接可以读取 |

### 保持寄存器与命令握手

每个字占 16 位。代码使用从 0 开始的偏移。带符号的遥测量先按补码解释，再除以 10。

| 地址 | 偏移 | PLC 方向 | 信号 |
| --- | --- | --- | --- |
| 40001 | 0 | 写 | 回填 40102 当前会话号 |
| 40002 | 1 | 写 | 每扫描更新的心跳，1–65535 循环 |
| 40003 | 2 | 写 | 命令序号，纯心跳为 0 |
| 40004 | 3 | 写 | 0 心跳，1 去 A，2 去 B，3 抓取，4 放下，5 张开，6 合爪，7 停止 |
| 40101 | 100 | 读 | 站号标识 `0x1600` |
| 40102 | 101 | 读 | 当前会话号 |
| 40103 | 102 | 读 | 运动许可，1 为允许 |
| 40104 | 103 | 读 | 心跳回显 |
| 40105–40107 | 104–106 | 读 | 应答序号、状态、命令码。状态 0 空闲、1 执行中、2 结束、3 拒绝 |
| 40108–40111 | 107–110 | 读 | 联锁故障、急停、防护门开启、夹持。各一字，1 为真 |
| 40112–40113 | 111–112 | 读 | 夹爪所在工位和工件落座位置。0 无、1 A、2 B |
| 40114 | 113 | 读 | 夹爪开度，0.1 mm |
| 40115–40117 | 114–116 | 读 | 工具中心 XYZ，有符号，0.1 mm |
| 40118–40123 | 117–122 | 读 | J1–J6 角度，有符号，0.1° |
| 40124–40129 | 123–128 | 读 | J1–J6 估算力矩，有符号，0.1 N·m |
| 40130–40132 | 129–131 | 读 | 工件中心 XYZ，有符号，0.1 mm |

1. 读反馈并核对标识。使能变化、停止或联锁可能更新会话号。会话变更时丢弃旧请求，重新同步。未使能也发送 `[当前会话, 新心跳, 0, 0]`。
2. 有许可且空闲时写 `[当前会话, 新心跳, 新序号, 命令码]`。新序号为上次应答序号加一，65535 后回到 1。相同序号与命令不会重复执行。忙时仅接受新的停止动作。
3. FC16 成功表示报文被接收。继续发纯心跳，等应答序号和命令码匹配且状态为 2，再核对夹持、工位或落座。若状态为 3、许可丢失或反馈不符，应终止顺序。内置 PLC 等待单条命令超过 60 秒会请求停止。

<a id="tests"></a>

## 测试记录与复测

默认 RTX 安装可检查 MCP 渲染和独立腕部。

```powershell
.\.model-env\Scripts\python.exe -X utf8 shaperelay\test_mcp.py
.\.venv\Scripts\python.exe -X utf8 examples\abb-irb1600\wrist_demo.py --test
```

完整构建后关闭工作站，从仓库根目录依次运行。以下结果来自本机仿真，不能当作实机精度或性能数据。

```powershell
$cell = 'examples\abb-irb1600'
.\.venv\Scripts\python.exe -X utf8 "$cell\plc_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\plc_gui_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\lab_test.py"
.\.venv\Scripts\python.exe -X utf8 "$cell\transmission_test.py"
.\.model-env\Scripts\python.exe -X utf8 "$cell\verify.py"
```

| 测试 | 本机仿真已通过的检查 |
| --- | --- |
| `plc_test.py` | 真实回环 TCP、六条指令往返、单步、停止、拒绝重复执行、断线锁存、复位后等待新请求 |
| `plc_gui_test.py` | RTX 界面往返、断线、复位、使能、切回手动 |
| `lab_test.py` | 40 组动力学交叉核验、58 对碰撞几何、1,842 步往返、六轴力矩点动、故障注入及 25% 限速搬运 |
| `transmission_test.py` | 齿隙模型步频对照、256 组腕部姿态的跨组干涉检查 |
| `verify.py` | 抓放轨迹与 ROS-Industrial 关节坐标交叉核验，三个生成场景的依赖检查 |

每次运行在 `examples/abb-irb1600/logs/` 写入事件与逐步数据。复现图表时，把下方路径换成 `plc_test.py` 产生的那份日志。图中的 PLC 运行含指令之间的等待，和连续执行的 1,842 步基准轨迹略有不同。

```powershell
.\.venv\Scripts\python.exe -X utf8 "$cell\plot_cycle.py" "$cell\logs\<timestamp>.csv"
```

### 检查依赖与排查安装问题

默认安装使用 OVStage `0.4.0.1794520352`、OVRTX `0.7.0.1794596436` 和 OVUI 组件 `0.3.1`。如果 RTX 初始化失败，先用 `nvidia-smi` 核对显卡和驱动，再查看错误提示中的 `rtx.log`。

完整工作站还需要 OVPhysX `0.8.1.45833638316` 和 `physx-usd-schemas` `25.11.2.72696984`。缺少场景定义时重新运行 `.\setup.ps1 -Workcell`。下载中断后可重跑原安装命令。

```powershell
uv pip check --python .\.model-env\Scripts\python.exe
uv pip check --python .\.venv\Scripts\python.exe
```

## 第三方来源与许可

ShapeRelay 是独立项目。文中引用 ABB、NVIDIA、Blender 与 Sculta 的名称，用于说明产品和示例，不代表上述厂商或项目提供背书。

- 安装脚本单独下载 Sculta 0.4.7。仓库没有打包 Sculta 可执行文件。
- OpenUSD、OVStage、OVRTX、OVPhysX、OVUI 及其他依赖各自适用原有条款。仓库不含 NVIDIA 运行库。
- 关节坐标核验使用 ROS-Industrial 的 `abb_irb1600_support` Xacro 文件，遵循 Apache 2.0 许可。作者为 Ahmed Abdelmawgoud、Austin Deric 和 Levi Armstrong。原许可证和署名保留在 `examples/abb-irb1600/source/`，未打包 ROS 网格。
- 仓库不含 ABB CAD 压缩包、拆分出的实体、由原厂 CAD 生成的整机网格或渲染缓存。请另行取得 CAD 并遵守供应商条款。独立腕部是为示例自行创建的 Sculta 示意模型。

ShapeRelay 原创代码暂未指定通用许可证。
